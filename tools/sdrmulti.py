#!/usr/bin/env python3
"""One SDR stream -> several USB receivers (receive only), each into its own ALSA loopback subdevice.

    sdrmulti.py --center 14090000 --rx js8=14078000@0 --rx psk=14070000@1 --rx vara=14105000@2

Each --rx is name=dial_Hz@loopback_subdevice. Every receiver is a USB radio with a ~3 kHz filter
(dial+50 .. dial+3150 Hz), slow AGC, 48 kHz stereo S16 out (the same audio in both channels), played into
hw:Loopback,0,<sub>; programs read it from hw:Loopback,1,<sub>. Nothing here can transmit.
"""
import argparse, signal, subprocess, sys, time
import numpy as np
import SoapySDR
from SoapySDR import SOAPY_SDR_RX, SOAPY_SDR_CF32
from numpy.lib.stride_tricks import sliding_window_view
from scipy.signal import firwin, lfilter

ap = argparse.ArgumentParser()
ap.add_argument("--center", type=float, required=True, help="SDR centre frequency, Hz (keep it out of every passband)")
ap.add_argument("--rx", action="append", required=True, help="name=dial_Hz@subdevice[:lsb]")
ap.add_argument("--rate", type=float, default=192000)
ap.add_argument("--lna", default="4", help="RSP1A RF gain select 0-9")
ap.add_argument("--gain", default="agc", help="'agc' or IF gain reduction dB (20-59)")
ap.add_argument("--level", action="store_true", help="print levels to stderr every 10 s")
ap.add_argument("--wide", action="append", default=[], help="name=dial_Hz: a ~22 kHz wide USB receiver (dial+300 .."
                " dial+22300 Hz) for skimmers, served only on the tap port as 48 kHz S16 mono (no loopback)")
ap.add_argument("--band", action="append", default=[], help="NAME=CENTRE_Hz:rx=dial_Hz,...: a band preset. Receivers"
                " missing from a preset are silent on that band. The first is the default; '!band NAME' on the tap port"
                " retunes live, '!band' says where it is")
ap.add_argument("--band-file", default="~/.config/sdrmulti-band", help="remembers the band across restarts")
ap.add_argument("--monitors", action="append", default=[], help="NAME=unit,unit,...@band,band,...: a set of decoder"
                " programs (systemd --user units) and the bands they listen on. The first set is the default. '!monitors NAME'"
                " stops the other sets' units, starts these and moves to one of their bands (receive only: nothing transmits)")
ap.add_argument("--monitors-file", default="~/.config/sdrmulti-monitors", help="remembers the set and rotation")
ap.add_argument("--feed", action="append", default=[], help="NAME=PATH: '!feed NAME' on the tap port streams lines added to"
                " PATH (a decoder's log, e.g. xara-monitor --json), each JSON line tagged with the band it was heard on")
ap.add_argument("--tap-port", type=int, default=0, help="serve each receiver's audio (8 kHz S16 mono) on this TCP port:"
                " a client sends the receiver's name and a newline, then reads raw audio (HAMLET's waterfall and 🔊)")
a = ap.parse_args()
FS_ = a.rate


def check_rx(name, dial, lsb, center):
    """Why this USB/LSB receiver can't sit at `dial` with the SDR at `center` (None = fine)."""
    sgn = -1 if lsb else 1
    if abs(dial + sgn * 1600 - center) > FS_ / 2 - 8000:
        return f"{name}: {dial/1e6:.4f} MHz is outside the SDR span around {center/1e6:.4f}"
    lo, hi = (dial - 3500, dial + 2000) if lsb else (dial - 2000, dial + 3500)
    if lo < center < hi:
        return f"{name}: the SDR centre (DC spike) falls inside this receiver's passband"
    return None


def check_wide(name, dial, center, span=22000.0):
    lo, hi = dial, dial + 300 + span + 300
    if not (center < lo or center > hi):
        return f"{name}: the SDR centre (DC spike) falls inside this wide receiver"
    if max(abs(lo - center), abs(hi - center)) > FS_ / 2 - 2000:
        return f"{name}: {lo/1e6:.4f}-{hi/1e6:.4f} MHz is outside the SDR span around {center/1e6:.4f}"
    return None


BANDS = {}  # name -> (centre, {rx name: dial})
for spec in a.band:
    try:
        bname, rest = spec.split("=", 1)
        centre, _, rxs_ = rest.partition(":")
        BANDS[bname] = (float(centre), {k: float(v) for k, v in (x.split("=") for x in rxs_.split(",") if x)})
    except ValueError:
        sys.exit(f"--band {spec}: want NAME=CENTRE:rx=dial,...")

FS, DEC = a.rate, int(a.rate // 48000)
assert FS == DEC * 48000, "rate must be a multiple of 48 kHz"
AF = 48000.0
h_dec = firwin(31 * DEC, 6000, fs=FS).astype(np.complex64)[::-1].copy()  # anti-alias for /DEC (reversed for dot)
h_ssb = firwin(255, 1550, fs=AF)                                         # +-1.55 kHz around dial+1.6 kHz


class Taps:
    """Listeners for receiver audio. Each gets its own bounded queue; a slow one loses audio, never stalls the SDR."""
    def __init__(self):
        import threading
        self.lock, self.clients = threading.Lock(), []  # (name, queue)

    def serve(self, port):
        import queue, socketserver, threading
        taps = self

        class H(socketserver.BaseRequestHandler):
            def handle(self):
                self.request.settimeout(10)
                name = b""
                while not name.endswith(b"\n") and len(name) < 64:
                    c = self.request.recv(1)
                    if not c:
                        return
                    name += c
                name = name.strip().decode(errors="replace")
                if name.startswith("!feed"):  # follow a decoder's log
                    try:
                        self.request.settimeout(None)
                        feed(name[1:].split()[1:2], self.request.sendall)
                    except OSError:
                        pass
                    return
                if name.startswith("!"):  # a control line, not a listener
                    import json as _j
                    self.request.sendall((_j.dumps(control(name[1:])) + "\n").encode())
                    return
                q = queue.Queue(maxsize=50)
                with taps.lock:
                    taps.clients.append((name, q))
                try:
                    self.request.settimeout(None)
                    while True:
                        self.request.sendall(q.get())
                except OSError:
                    pass
                finally:
                    with taps.lock:
                        taps.clients = [x for x in taps.clients if x[1] is not q]

        class S(socketserver.ThreadingTCPServer):
            allow_reuse_address, daemon_threads = True, True

        srv = S(("0.0.0.0", port), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()

    def wanted(self, name):
        with self.lock:
            return any(n == name for n, _ in self.clients)

    def send(self, name, data):
        import queue
        with self.lock:
            qs = [q for n, q in self.clients if n == name]
        for q in qs:
            try:
                q.put_nowait(data)
            except queue.Full:
                pass


TAPS = Taps()


class Rx:
    on = True

    def tune(self, dial, center):
        """Retune (dial None = silent on this band: keeps feeding its program silence)."""
        self.on = dial is not None
        if self.on:
            self.dial = float(dial)
            self.w = -2 * np.pi * (self.dial + self.sgn * 1600 - center) / FS
            self.agc = 0.05

    def __init__(self, spec):
        name, rest = spec.split("=")
        dial, sub = rest.split("@")
        sub, _, side = sub.partition(":")
        self.name, self.dial, self.sub = name, float(dial), int(sub)
        self.lsb = side.lower() == "lsb"   # LSB: audio = dial - RF (HF packet's Net 105 is 14.105 LSB)
        self.sgn = -1 if self.lsb else 1
        self.w = -2 * np.pi * (self.dial + self.sgn * 1600 - a.center) / FS  # dial +-1.6 kHz -> 0 Hz
        self.ph = 0.0
        self.buf = np.zeros(0, np.complex64)
        self.zi = np.zeros(len(h_ssb) - 1, np.complex128)
        self.ph_out = 0.0
        self.agc, self.pk = 0.05, 0.0
        self.p = subprocess.Popen(["aplay", "-q", "-D", f"hw:Loopback,0,{self.sub}", "-r", "48000", "-f", "S16_LE",
                                   "-c", "2", "-t", "raw"], stdin=subprocess.PIPE)
        why = None if BANDS else check_rx(name, self.dial, self.lsb, a.center)
        if why:
            sys.exit(why)

    def feed(self, x):
        if not self.on:  # silent on this band: its program still gets (quiet) audio, at the same pace
            n = len(x) // DEC
            try:
                self.p.stdin.write(np.zeros(n * 2, "<i2").tobytes())
            except BrokenPipeError:
                sys.exit(f"{self.name}: aplay stopped")
            self.pk = 0.0
            return
        n = np.arange(len(x))
        y = x * np.exp(1j * (self.ph + self.w * n)).astype(np.complex64)
        self.ph = (self.ph + self.w * len(x)) % (2 * np.pi)
        b = np.concatenate([self.buf, y])
        L = len(h_dec)
        if len(b) < L:
            self.buf = b
            return
        win = sliding_window_view(b, L)[::DEC]          # one window per output sample
        d = win @ h_dec                                  # decimated to 48 kHz
        self.buf = b[len(win) * DEC:]                    # next window starts here
        z, self.zi = lfilter(h_ssb, 1.0, d, zi=self.zi)  # keep dial+50..+3150 Hz
        m = np.arange(len(z))
        wo = self.sgn * 2 * np.pi * 1600 / AF  # LSB: back to -1.6 kHz, so the real part is the mirrored audio
        audio = np.real(z * np.exp(1j * (self.ph_out + wo * m)))
        self.ph_out = (self.ph_out + wo * len(z)) % (2 * np.pi)
        self.pk = float(np.percentile(np.abs(audio), 99)) if len(audio) else 0.0
        self.agc = 0.98 * self.agc + 0.02 * max(self.pk, 1e-7)
        pcm = np.clip(audio * (0.25 / self.agc) * 32767, -32767, 32767).astype("<i2")
        if TAPS.wanted(self.name):  # 48 kHz -> 8 kHz: the audio is already filtered below 3.2 kHz
            self.tap_phase = getattr(self, "tap_phase", 0)
            TAPS.send(self.name, pcm[self.tap_phase::6].tobytes())
            self.tap_phase = (self.tap_phase - len(pcm)) % 6
        try:
            self.p.stdin.write(np.repeat(pcm, 2).tobytes())
        except BrokenPipeError:
            sys.exit(f"{self.name}: aplay stopped")


class WideRx:
    """A wide USB receiver (e.g. the whole CW segment) for a skimmer: dial+300 .. dial+22300 Hz as 48 kHz real audio.
    Only fed to tap clients that asked for it, so it costs nothing when nobody listens."""
    SPAN = 22000.0
    h = firwin(127 * DEC // 2 * 2 + 1, SPAN / 2 + 300, fs=FS).astype(np.complex64)[::-1].copy()

    on = True

    def tune(self, dial, center):
        self.on = dial is not None
        if self.on:
            self.dial = float(dial)
            self.w = -2 * np.pi * (self.dial + 300 + self.SPAN / 2 - center) / FS

    def __init__(self, spec):
        name, dial = spec.split("=")
        self.name, self.dial = name, float(dial)
        mid = self.dial + 300 + self.SPAN / 2
        self.w = -2 * np.pi * (mid - a.center) / FS          # middle of the slice -> 0 Hz
        self.wo = 2 * np.pi * (300 + self.SPAN / 2) / AF     # back up to audio dial+300 .. dial+22300
        self.ph = self.ph_out = 0.0
        self.buf = np.zeros(0, np.complex64)
        self.agc, self.pk = 0.05, 0.0
        why = None if BANDS else check_wide(name, self.dial, a.center, self.SPAN)
        if why:
            sys.exit(why)

    def feed(self, x):
        if not self.on or not TAPS.wanted(self.name):
            return
        n = np.arange(len(x))
        y = x * np.exp(1j * (self.ph + self.w * n)).astype(np.complex64)
        self.ph = (self.ph + self.w * len(x)) % (2 * np.pi)
        b = np.concatenate([self.buf, y])
        L = len(self.h)
        if len(b) < L:
            self.buf = b
            return
        win = sliding_window_view(b, L)[::DEC]
        d = win @ self.h
        self.buf = b[len(win) * DEC:]
        m = np.arange(len(d))
        audio = np.real(d * np.exp(1j * (self.ph_out + self.wo * m)))
        self.ph_out = (self.ph_out + self.wo * len(d)) % (2 * np.pi)
        self.pk = float(np.percentile(np.abs(audio), 99)) if len(audio) else 0.0
        self.agc = 0.995 * self.agc + 0.005 * max(self.pk, 1e-7)  # slow: one loud CW signal mustn't pump the rest
        TAPS.send(self.name, np.clip(audio * (0.2 / self.agc) * 32767, -32767, 32767).astype("<i2").tobytes())


rxs = [Rx(s) for s in a.rx] + [WideRx(s) for s in a.wide]
BY = {r.name: r for r in rxs}
for bname, (centre, dials) in BANDS.items():  # every preset must work before we start
    for n, d in dials.items():
        if n not in BY:
            sys.exit(f"--band {bname}: no receiver called {n}")
    for r in rxs:
        if r.name in dials:
            why = check_wide(r.name, dials[r.name], centre) if isinstance(r, WideRx) else check_rx(r.name, dials[r.name], r.lsb, centre)
            if why:
                sys.exit(f"--band {bname}: {why}")
BAND_FILE = __import__("os").path.expanduser(a.band_file)
BAND, PENDING = None, None
if BANDS:
    try:
        saved = open(BAND_FILE).read().strip()
    except OSError:
        saved = ""
    BAND = saved if saved in BANDS else next(iter(BANDS))
    a.center = BANDS[BAND][0]
    for r in rxs:
        r.tune(BANDS[BAND][1].get(r.name), a.center)


# --- monitor sets: which decoder programs run (e.g. all modes, or VARA only), and on which bands
SETS = {}  # name -> (units, bands)
for spec in a.monitors:
    try:
        sname, rest = spec.split("=", 1)
        units, _, bl = rest.partition("@")
        SETS[sname] = ([u for u in units.split(",") if u], [b for b in bl.split(",") if b] or [])
    except ValueError:
        sys.exit(f"--monitors {spec}: want NAME=unit,unit@band,band")
for sname, (_, bl) in SETS.items():
    for b in bl:
        if b not in BANDS:
            sys.exit(f"--monitors {sname}: no band {b} (have {', '.join(BANDS) or 'none'})")
MON_FILE = __import__("os").path.expanduser(a.monitors_file)
MON = {"set": next(iter(SETS), None), "rotate": 0, "last": {}}
try:
    import json as _json
    MON.update({k: v for k, v in _json.load(open(MON_FILE)).items() if k in MON})
    if MON["set"] not in SETS:
        MON["set"] = next(iter(SETS), None)
except (OSError, ValueError):
    pass
ROT = {"t": time.time()}  # when the band last changed (rotation counts from here)
FEEDS = dict(x.split("=", 1) for x in a.feed)


def set_bands(name=None):
    """The bands a monitor set listens on (no sets: every band)."""
    name = name or MON["set"]
    if not SETS:
        return list(BANDS)
    return SETS[name][1] or [b for b in BANDS if not any(b in bl for n, (_, bl) in SETS.items() if n != name)]


def mon_save():
    import json, os
    try:
        os.makedirs(os.path.dirname(MON_FILE), exist_ok=True)
        open(MON_FILE, "w").write(json.dumps(MON) + "\n")
    except OSError as e:
        print(f"monitors file: {e}", file=sys.stderr)


def systemctl(verb, units):
    if not units:
        return ""
    try:
        r = subprocess.run(["systemctl", "--user", verb, *units], capture_output=True, text=True, timeout=60)
        return "" if r.returncode == 0 else (r.stderr.strip() or f"systemctl {verb} failed")
    except (OSError, subprocess.TimeoutExpired) as e:
        return str(e)


def apply_set(name):
    """Stop the other sets' programs, start this one's. Returns an error, or ''."""
    keep = set(SETS[name][0])
    stop = sorted({u for n, (us, _) in SETS.items() if n != name for u in us} - keep)
    err = systemctl("stop", stop)
    return systemctl("start", SETS[name][0]) or err


def state():
    st = {"ok": True, "band": BAND, "bands": set_bands() if BANDS else [], "center": int(a.center),
          "rx": {r.name: (int(r.dial) if r.on else None) for r in rxs}}
    if SETS:
        st.update({"monitors": MON["set"], "monitor_sets": list(SETS), "rotate": MON["rotate"],
                   "feeds": list(FEEDS), "next_rotate": int(ROT["t"] + MON["rotate"] * 60) if MON["rotate"] else None})
    return st


def retune(want):
    global PENDING
    PENDING = want
    t = time.time() + 5
    while PENDING is not None and time.time() < t:
        time.sleep(0.05)
    return BAND == want


def control(line):
    """'band' -> where we are; 'band 40' -> retune there (applied by the main loop between blocks);
    'monitors NAME' -> switch decoder set; 'rotate MIN' -> cycle the set's bands every MIN minutes (0 = stop)."""
    words = line.split()
    if not words or words[0] not in ("band", "monitors", "rotate"):
        return {"ok": False, "error": f"unknown command {line!r}"}
    if words[0] == "rotate":
        if not SETS:
            return {"ok": False, "error": "no monitor sets here (--monitors)"}
        try:
            m = int(words[1]) if len(words) > 1 else 0
        except ValueError:
            return {"ok": False, "error": "rotate wants minutes (0 = off)"}
        if m and not 5 <= m <= 240:
            return {"ok": False, "error": "rotate every 5-240 minutes, or 0 for off"}
        MON["rotate"], ROT["t"] = m, time.time()
        mon_save()
        return state()
    if words[0] == "monitors":
        if len(words) == 1:
            return state()
        want = words[1]
        if want not in SETS:
            return {"ok": False, "error": f"no monitor set {want} here (have {', '.join(SETS) or 'none'})"}
        if BAND:
            MON["last"][MON["set"]] = BAND
        err = apply_set(want)
        MON["set"], MON["rotate"] = want, 0 if want != MON["set"] else MON["rotate"]
        bands = set_bands(want)
        num = "".join(ch for ch in (BAND or "") if ch.isdigit())
        target = MON["last"].get(want) if MON["last"].get(want) in bands else next(
            (b for b in bands if "".join(ch for ch in b if ch.isdigit()) == num), bands[0] if bands else None)
        mon_save()
        if target and target != BAND and not retune(target):
            return {"ok": False, "error": "the SDR didn't retune"}
        ROT["t"] = time.time()
        return dict(state(), warning=err) if err else state()
    if len(words) == 1:
        return state()
    want = words[1]
    if want not in BANDS:
        return {"ok": False, "error": f"no band {want} here (have {', '.join(BANDS) or 'none'})"}
    if SETS and want not in set_bands():
        other = next((n for n in SETS if want in set_bands(n)), "?")
        return {"ok": False, "error": f"band {want} belongs to the '{other}' monitors: switch to them first"}
    ROT["t"] = time.time()
    return state() if retune(want) else {"ok": False, "error": "the SDR didn't retune"}


def feed(names, send):
    """Follow a decoder log (like tail -F), sending each new line; JSON lines get the band they were heard on."""
    import json, os
    path = os.path.expanduser(FEEDS.get(names[0], "")) if names else ""
    if not path:
        send((json.dumps({"ok": False, "error": f"no feed {names[0] if names else ''} (have {', '.join(FEEDS) or 'none'})"}) + "\n").encode())
        return
    f, pos, ino, first = None, 0, None, True
    send((json.dumps({"ok": True, "feed": names[0], "band": BAND}) + "\n").encode())
    last_ping = time.time()
    while True:
        try:
            stt = os.stat(path)
            if f is None or stt.st_ino != ino or stt.st_size < pos:
                if f:
                    f.close()
                f, ino = open(path, "rb"), stt.st_ino
                pos = stt.st_size if first else 0  # new lines only; a new or truncated file from its start
                first = False
                f.seek(pos)
        except OSError:
            first = False
            time.sleep(1)
            continue
        line = f.readline()
        if not line or not line.endswith(b"\n"):
            f.seek(pos)
            if time.time() - last_ping > 30:  # keepalive: notices a client that went away
                send(b"\n")
                last_ping = time.time()
            time.sleep(0.5)
            continue
        pos = f.tell()
        out = line.rstrip(b"\n")
        try:
            rec = json.loads(out)
            if isinstance(rec, dict):
                rec["band"] = BAND
                out = json.dumps(rec).encode()
        except ValueError:
            pass
        send(out + b"\n")


def rotate_loop():
    while True:
        time.sleep(2)
        if not MON["rotate"] or PENDING is not None:
            continue
        if time.time() - ROT["t"] < MON["rotate"] * 60:
            continue
        bands = set_bands()
        if len(bands) > 1:
            nxt = bands[(bands.index(BAND) + 1) % len(bands)] if BAND in bands else bands[0]
            print(f"rotate: {BAND} -> {nxt}", file=sys.stderr, flush=True)
            retune(nxt)
        ROT["t"] = time.time()


def apply_band(want):
    global BAND
    centre, dials = BANDS[want]
    dev.setFrequency(SOAPY_SDR_RX, 0, centre)
    a.center = centre
    for r in rxs:
        r.tune(dials.get(r.name), centre)
    BAND = want
    try:
        import os
        os.makedirs(os.path.dirname(BAND_FILE), exist_ok=True)
        open(BAND_FILE, "w").write(want + "\n")
    except OSError as e:
        print(f"band file: {e}", file=sys.stderr)
    print(f"band {want}: centre {centre/1e6:.4f} MHz", file=sys.stderr, flush=True)
if SETS:
    import threading
    if BAND not in set_bands() and set_bands():  # the saved band belongs to another set
        BAND = set_bands()[0]
        a.center = BANDS[BAND][0]
        for r in rxs:
            r.tune(BANDS[BAND][1].get(r.name), a.center)
    threading.Thread(target=lambda: print(f"monitors {MON['set']}: " + (apply_set(MON["set"]) or "running"),
                                          file=sys.stderr, flush=True), daemon=True).start()
    threading.Thread(target=rotate_loop, daemon=True).start()
if a.tap_port:
    TAPS.serve(a.tap_port)
dev = SoapySDR.Device("driver=sdrplay")
dev.setSampleRate(SOAPY_SDR_RX, 0, FS)
dev.setBandwidth(SOAPY_SDR_RX, 0, 200e3)
dev.setFrequency(SOAPY_SDR_RX, 0, a.center)
dev.writeSetting("rfgain_sel", a.lna)
if a.gain == "agc":
    dev.setGainMode(SOAPY_SDR_RX, 0, True)
else:
    dev.setGainMode(SOAPY_SDR_RX, 0, False)
    dev.setGain(SOAPY_SDR_RX, 0, "IFGR", float(a.gain))
st = dev.setupStream(SOAPY_SDR_RX, SOAPY_SDR_CF32)
dev.activateStream(st)
running = True
signal.signal(signal.SIGTERM, lambda *_: globals().__setitem__("running", False))
N = 16384
buf = np.empty(N, np.complex64)
last, got, t0 = time.time(), 0, time.time()
BLOCK = int(FS * 0.085)          # the driver hands over ~640 samples at a time: process ~85 ms at once
pend, npend = [], 0
try:
    while running:
        r = dev.readStream(st, [buf], N, timeoutUs=1000000)
        if r.ret <= 0:
            continue
        pend.append(buf[: r.ret].copy())
        npend += r.ret
        got += r.ret
        if npend < BLOCK:
            continue
        x = np.concatenate(pend)
        pend, npend = [], 0
        if PENDING is not None:
            apply_band(PENDING)
            PENDING = None
            continue  # this block was taken at the old frequency
        for rx in rxs:
            rx.feed(x)
        if a.level and time.time() - last > 10:
            last = time.time()
            print(f"in {got/(last-t0)/1e3:.1f} kS/s  " + "  ".join(f"{r.name} p99 {r.pk:.1e}" for r in rxs),
                  file=sys.stderr, flush=True)
finally:
    dev.deactivateStream(st)
    dev.closeStream(st)
    for rx in rxs:
        if hasattr(rx, "p"):
            rx.p.stdin.close()
