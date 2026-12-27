"""Radio setup helpers for the Radios tab: find the radio (port, speed, model), the usual frequencies for each mode
with the guard's verdict, and a WSJT-X-style Tune for checking push-to-talk, audio, power and SWR.

Detect sends the CAT command ``ID;`` (Yaesu, Kenwood and Elecraft answer ``ID0761;`` etc.) on each likely port at each
speed, and asks Hamlib's ``rigctl`` for the frequency when the model is something else (Icom...). rigctld is paused
while it runs, because it holds the CAT port. Opening a serial port can pulse RTS/DTR, which some interfaces use for
push-to-talk, so ports a channel keys with (and the second port of a dual-port USB cable) are left alone.
"""
from __future__ import annotations

import asyncio
import contextlib
import math
import os
import re
import shutil
import time
from dataclasses import dataclass, field

from .config import Channel
from .guard import Guard

BAUD_ORDER = (38400, 4800, 9600, 19200, 57600, 115200)  # 38400 first: what HAMLET suggests; 4800 is many radios' default

# Yaesu's answer to ID; -> (Hamlib model, name). From Hamlib's rigs/yaesu/newcat.h (nc_rigid_e) and riglist.h.
YAESU_IDS = {
    241: (1027, "FT-450"), 244: (1046, "FT-450D"), 310: (1028, "FT-950"), 135: (1036, "FT-891"),
    570: (1035, "FT-991"), 670: (1035, "FT-991A"), 251: (1029, "FT-2000"), 252: (1029, "FT-2000D"),
    583: (1034, "FTDX-1200"), 761: (1042, "FTDX-10"), 101: (1030, "FTDX-9000D"), 102: (1030, "FTDX-9000 Contest"),
    103: (1030, "FTDX-9000MP"), 362: (1032, "FTDX-5000"), 462: (1037, "FTDX-3000"), 681: (1040, "FTDX-101D"),
    682: (1044, "FTDX-101MP"), 800: (1049, "FT-710"),
}

# The usual frequencies per "Add a radio" kind (North America): (band, dial MHz, sideband, note, ticked by default).
BANDPLAN = {
    "hf": [("40 m", 7.104, "LSB", "Net 40", True), ("30 m", 10.144, "LSB", "Net 30", True),
           ("20 m", 14.105, "LSB", "Net 105", True)],
    "vara": [("40 m", 7.105, "USB", "VarAC calling", True), ("20 m", 14.105, "USB", "VarAC calling", True)],
    "fldigi": [("80 m", 3.580, "USB", "", False), ("40 m", 7.070, "USB", "", True), ("30 m", 10.142, "USB", "", False),
               ("20 m", 14.070, "USB", "", True), ("17 m", 18.100, "USB", "", False), ("15 m", 21.070, "USB", "", False),
               ("10 m", 28.120, "USB", "", False)],
    "js8": [("80 m", 3.578, "USB", "", False), ("40 m", 7.078, "USB", "", True), ("30 m", 10.130, "USB", "", False),
            ("20 m", 14.078, "USB", "", True), ("17 m", 18.104, "USB", "", False), ("15 m", 21.078, "USB", "", False),
            ("10 m", 28.078, "USB", "", False)],
    "aprs": [("2 m", 144.390, "", "APRS, North America", True)],
    "vhf": [("2 m", 145.010, "", "", True), ("2 m", 145.050, "", "", False)],
}
ADD_TO_KIND = {"js8": ("js8", 0), "hf": ("packet", 300), "vara": ("vara", 0), "fldigi": ("keyboard", 0), "aprs": ("aprs", 1200),
               "vhf": ("packet", 1200)}


# ------------------------------------------------------------------ band plan + rules
def rules_for(add_kind: str, freqs: list[str], preset: str = "psk31", bw: int = 2300) -> list[dict]:
    """The guard's verdict for an unprompted transmission on each frequency: may it run unattended?"""
    kind, modem = ADD_TO_KIND.get(add_kind, ("packet", 1200))
    g, out = Guard(), []
    for f in freqs:
        ch = Channel(key="x", name="x", kind=kind, port=0, call="N0CALL", freq=f, modem=modem or 1200, bw=bw,
                     preset=preset if kind == "keyboard" else "")
        ok, rule = g._rule(ch, "beacon", "unattended")
        out.append({"freq": f, "auto": ok, "rule": rule})
    return out


def bandplan() -> dict:
    return {k: [{"band": b, "mhz": f, "side": s, "note": n, "on": on} for b, f, s, n, on in v] for k, v in BANDPLAN.items()}


# ------------------------------------------------------------------ detect
@dataclass
class Port:
    device: str
    label: str
    skip: str = ""  # why it isn't tried


def radio_ports(ports: list[dict]) -> list[dict]:
    """Serial ports a radio could be on: leaves out a PC's built-in UARTs (/dev/ttyS0...), which are never USB CAT."""
    return [p for p in ports if not re.fullmatch(r"/dev/ttyS\d+", p["device"])]


def candidate_ports(ports: list[dict], channels: list[Channel]) -> list[Port]:
    """Which serial ports to try. Leaves alone the ones a channel keys with, and port 1 of a dual-port cable
    (the Yaesu/CP2105 "Standard" port, used for RTS/DTR push-to-talk)."""
    ptt = " ".join(c.ptt for c in channels if c.ptt)
    ptt_real = {os.path.realpath(t) for t in ptt.split() if t.startswith("/dev/")}
    out = []
    devs = [p["device"] for p in ports]
    for p in ports:
        d = p["device"]
        why = ""
        if d in ptt or os.path.realpath(d) in ptt_real:
            why = "used for push-to-talk"
        m = re.search(r"-if0*([1-9])(-port\d+)?$", d)
        if not why and m and any(x == d[:m.start()] + "-if00" + (m[2] or "") for x in devs):
            why = "second port of a dual-port cable (usually push-to-talk)"
        out.append(Port(d, p.get("label") or d, why))
    return out


def probe_id(device: str, baud: int, timeout: float = 0.5, serial_mod=None, rts: bool = False) -> str | None:
    """Send ID; and return the ID00nn answer (Yaesu/Kenwood/Elecraft), or None. RTS/DTR held low, or raised the way
    rigctld opens a port (radios with "CAT RTS" on ignore CAT without RTS)."""
    if serial_mod is None:
        import serial as serial_mod
    s = serial_mod.Serial()
    s.port, s.baudrate, s.timeout, s.write_timeout = device, baud, timeout, 1
    s.bytesize, s.parity, s.stopbits = 8, "N", 2  # 2 stop bits suit radios set to 1 or 2
    s.dtr = s.rts = rts
    try:
        s.open()
    except Exception:  # noqa: BLE001 (busy, gone, no permission)
        return None
    try:
        time.sleep(0.05)  # let the line settle after opening
        s.reset_input_buffer()
        s.write(b"ID;")  # exactly this: a leading ";" makes an FT-991A answer "?;" and drop the ID
        buf = b""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            buf += s.read(32)
            m = re.search(rb"ID(\d{3,4});", buf)
            if m:
                return m[1].decode()
        return None
    except Exception:  # noqa: BLE001
        return None
    finally:
        with contextlib.suppress(Exception):
            s.close()


async def probe_rigctl(model: int, device: str, baud: int, exe: str = "rigctl", timeout: float = 4) -> float | None:
    """Ask Hamlib for the frequency (radios that don't speak ID;, e.g. Icom CI-V). MHz or None."""
    try:
        p = await asyncio.create_subprocess_exec(exe, "-m", str(model), "-r", device, "-s", str(baud),
                                                 "--set-conf=timeout=700,retry=0", "f",
                                                 stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    except OSError:
        return None
    try:
        out, _ = await asyncio.wait_for(p.communicate(), timeout)
    except asyncio.TimeoutError:
        with contextlib.suppress(ProcessLookupError):
            p.kill()
        return None
    m = re.match(rb"\s*(\d{6,})", out or b"")
    return int(m[1]) / 1e6 if p.returncode == 0 and m else None


def name_for_id(rid: str) -> tuple[int | None, str]:
    n = int(rid)
    if n in YAESU_IDS:
        return YAESU_IDS[n]
    return None, f"a radio that answered ID{rid}; (Kenwood/Elecraft style): pick its model in the list"


async def detect(ports: list[Port], model: int = 0, bauds=BAUD_ORDER, probe=probe_id, rigctl=probe_rigctl,
                 progress=None, current: str = "") -> dict:
    """Try each port at each speed, RTS low then raised (raised first on the port rigctld already uses, which it
    opens that way). The first answer wins."""
    tries = []
    for p in ports:
        if p.skip:
            continue
        order = (True, False) if current and os.path.realpath(p.device) == os.path.realpath(current) else (False, True)
        tries += [(p, b, rts) for rts in order for b in bauds]
    for i, (p, b, rts) in enumerate(tries):
        if progress:
            progress(i, len(tries), p.label, b)
        rid = await asyncio.to_thread(probe, p.device, b, rts=rts)
        if rid:
            m, name = name_for_id(rid)
            return {"found": True, "device": p.device, "label": p.label, "baud": b, "id": rid, "rts": rts,
                    "model": m or model or None, "name": name,
                    "how": f"answered ID{rid};" + (" with RTS raised (its CAT RTS menu is on)" if rts else "")}
        if model >= 3000 and not rts:  # Icom and others don't answer ID; ask Hamlib with the chosen model
            mhz = await rigctl(model, p.device, b)
            if mhz:
                return {"found": True, "device": p.device, "label": p.label, "baud": b, "model": model,
                        "name": "", "mhz": mhz, "how": f"Hamlib model {model} read {mhz:.4f} MHz"}
    return {"found": False, "tried": len(tries), "skipped": [{"device": p.device, "why": p.skip} for p in ports if p.skip]}


# ------------------------------------------------------------------ tune
TONE_LEVEL = 0.9  # about as loud as Direwolf's AFSK (its gen_packets output peaks at full scale), so Tune drives the
                  # radio like packet does and the transmit audio it finds suits the modes. It was 0.3 (~10 dB less).


def tone_pcm(seconds: float, tone: float = 1500.0, rate: int = 48000, level: float = TONE_LEVEL,
             ramp_ms: float = 10) -> bytes:
    n, ramp, amp = int(rate * seconds), max(1, int(rate * ramp_ms / 1000)), int(32767 * level)
    out = bytearray()
    for i in range(n):
        env = 1.0
        if i < ramp:
            env = 0.5 - 0.5 * math.cos(math.pi * i / ramp)
        elif i >= n - ramp:
            env = 0.5 - 0.5 * math.cos(math.pi * (n - i) / ramp)
        out += int(amp * env * math.sin(2 * math.pi * tone * i / rate)).to_bytes(2, "little", signed=True)
    return bytes(out)


class TuneError(RuntimeError):
    pass


@dataclass
class Tuner:
    """One Tune at a time: key, steady tone, live meters, stop on request / after LIMIT s / attendance lapse,
    then always unkey, CW ID and put the power back."""
    h: object
    limit: float = 15
    player: str = "aplay"
    state: dict = field(default_factory=lambda: {"on": False})
    _stop: asyncio.Event | None = None
    _task: asyncio.Task | None = None
    _auto: object = None          # txaudio.AutoLevel while an Auto Tune runs
    _auto_radio: str = ""
    _auto_from: float | None = None

    def status(self) -> dict:
        st = dict(self.state)
        if st.get("on"):
            st["seconds"] = round(time.time() - st["started"], 1)
        return st

    def channel(self) -> Channel:
        h = self.h
        if h.rig is None:
            raise TuneError("the simulator never transmits" if getattr(h.cfg, "sim", False)
                            else "radio control (CAT) isn't running: set it up and press Apply first")
        key = h.rig.channel or ""
        try:
            return h.cfg.channel(key)
        except KeyError:
            raise TuneError("radio control isn't linked to a channel (Radio control → Serves channel)")

    async def start(self, watts: float | None = None, auto: bool = False) -> dict:
        from .cwid import ptt_for
        h = self.h
        if self.state.get("on"):
            return self.status()
        if h.cfg.listen_only:
            raise TuneError("this station is listen-only (Radios → Station → Transmit enabled)")
        g = h.station.guard
        g.activity()
        if g.state() != "attended":
            raise TuneError("Tune needs you at the console")
        ch = self.channel()
        ptt = ptt_for(ch.ptt)
        if ptt is None:
            raise TuneError(f"{ch.name}: Tune keys through CAT; set its push-to-talk to RIG 2 localhost:4532")
        if os.name == "nt" or not shutil.which(self.player):
            raise TuneError("Tune plays its tone with aplay (Linux); not available on this computer yet")
        st = await h.rig.refresh()
        if st.get("ptt"):
            raise TuneError("the radio is already transmitting")
        d = g.check(ch, "test", None)
        if not d.allow:
            raise TuneError(d.rule)
        from .audio_share import device_for, shared
        from .hostos import is_alsa_name
        dev = device_for(ch) if shared(h.cfg) and is_alsa_name(ch.audio) else ch.audio
        prev = st.get("power_set_w")
        if watts:
            await h.rig.set_power(min(float(watts), h.rig.max_watts))
        try:
            await ptt.key(True)
        except Exception as e:  # noqa: BLE001
            with contextlib.suppress(Exception):
                await ptt.key(False)
            if watts and prev:
                with contextlib.suppress(Exception):
                    await h.rig.set_power(prev)
            raise TuneError(f"couldn't key the radio: {e}")
        self._auto = None
        if auto:  # step the transmit audio down while ALC shows (only with a local ALSA card that has a dB scale)
            from .txaudio import AutoLevel, TxAudio, radio_of_channel
            ok, why = TxAudio.available()
            rc = radio_of_channel(h.cfg, ch)
            if not ok or rc is None:
                raise TuneError(f"Auto audio isn't available here: {why or 'this radio has no ALSA sound card'}")
            if getattr(h, "txaudio", None) is None:
                h.txaudio = TxAudio()
            self._auto = AutoLevel(h.txaudio, rc[1], watts or prev)
            self._auto_radio = rc[0]
            self._auto_from = (await asyncio.to_thread(h.txaudio.read, rc[1])).get("db")
        self._stop = asyncio.Event()
        self.state = {"on": True, "started": time.time(), "channel": ch.key, "mhz": st.get("freq", 0) / 1e6,
                      "mode": st.get("mode"), "watts_set": watts or prev, "limit": self.limit, "error": "",
                      "meters": {}}
        self._task = asyncio.create_task(self._run(ch, ptt, dev, prev, bool(watts)))
        h.store.log(ch.key, "test", f"Tune on {self.state['mhz']:.4f} MHz at {self.state['watts_set']} W")
        return self.status()

    async def stop(self) -> dict:
        if self._stop is not None:
            self._stop.set()
        if self._task is not None:
            with contextlib.suppress(Exception):
                await self._task
        return self.status()

    async def _run(self, ch, ptt, dev, prev, restore) -> None:
        h, why, peak = self.h, "stopped", {}
        proc = None
        try:
            proc = await asyncio.create_subprocess_exec(
                self.player, "-q", "-D", dev, "-f", "S16_LE", "-r", "48000", "-c", "1", "-t", "raw",
                stdin=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            t0 = time.time()
            # Feed the tone in the background. Awaiting the drain here blocked for nearly the whole tone (aplay only
            # takes it as fast as it plays), so the meter loop below started at the 15-second limit and read nothing.
            pcm = tone_pcm(self.limit + 1)

            async def feed():
                with contextlib.suppress(Exception):
                    proc.stdin.write(pcm)
                    await proc.stdin.drain()
                with contextlib.suppress(Exception):
                    proc.stdin.close()
            feeder = asyncio.create_task(feed())
            while True:
                with contextlib.suppress(asyncio.TimeoutError):
                    await asyncio.wait_for(self._stop.wait(), 0.5)
                if self._stop.is_set():
                    break
                if time.time() - t0 >= self.limit:
                    why = "15-second limit"
                    break
                if h.station.guard.state() != "attended":
                    why = "you left the console"
                    break
                if proc.returncode is not None:
                    if proc.returncode == 0 and time.time() - t0 >= self.limit - 2:
                        why = "15-second limit"  # the tone simply ran out at the end: not an error
                        break
                    err = (await proc.stderr.read()).decode(errors="replace").strip()[:200]
                    raise TuneError(f"the tone stopped: {err or 'aplay ended'}")
                m = {}
                with contextlib.suppress(Exception):
                    st = await h.rig.refresh()
                    m = {k: st.get(k) for k in ("watts", "swr", "alc")}
                    self.state["meters"] = m
                    for k, v in m.items():
                        if v is not None:
                            peak[k] = max(peak.get(k, 0), v)
                if self._auto is not None:
                    await asyncio.to_thread(self._auto.feed, time.time(), m.get("alc"), m.get("watts"), m.get("swr"))
                    self.state["auto"] = self._auto.view()
        except Exception as e:  # noqa: BLE001
            self.state["error"] = str(e)
            why = "error"
        finally:
            if "feeder" in locals() and not feeder.done():
                feeder.cancel()
            if proc is not None and proc.returncode is None:
                with contextlib.suppress(ProcessLookupError):
                    proc.kill()
            with contextlib.suppress(Exception):
                await ptt.key(False)
        idd = ""
        try:
            await h.station.cw_sender(ch, h.cfg.call)
            idd = h.cfg.call
        except Exception as e:  # noqa: BLE001
            self.state["error"] = self.state["error"] or f"CW ID failed: {e}"
        if restore and prev:
            with contextlib.suppress(Exception):
                await h.rig.set_power(prev)
        if self._auto is not None and self._auto.db is not None:  # keep what Auto found
            from .txaudio import save_db
            with contextlib.suppress(Exception):
                save_db(h.cfg, self._auto_radio, self._auto.db)
            h.store.log("system", "txaudio", f"Auto audio during Tune: {self._auto_from} -> {self._auto.db} dB "
                        f"({self._auto.why or 'Tune ended first'})")
            h.bus.publish("txaudio", radio=self._auto_radio, db=self._auto.db,
                          text=f"transmit audio {self._auto.db} dB (Auto)")
        self.state.update(on=False, ended=time.time(), why=why, peak=peak, id=idd)
        err = f": {self.state['error']}" if self.state.get("error") else ""
        auto = ""
        if self._auto is not None:
            a = self._auto.view()
            auto = f"; Auto audio {a['steps']} step(s){', now ' + str(a['db']) + ' dB' if a['db'] is not None else ''}" \
                   f" ({a['why'] or 'Tune ended first'})"
        h.store.log(ch.key, "test", f"Tune ended ({why}{err}); set {self.state.get('watts_set')} W; peak "
                    + ", ".join(f"{k} {v:g}" for k, v in peak.items()) + f"{auto}; CW ID {idd or 'failed'}")


# ------------------------------------------------------------------ pausing rigctld
class RigctldPause:
    """Stop rigctld while Detect owns the serial port, then start it again (systemd user service or supervisor)."""

    def __init__(self, cfg, supervisor=None, sysops=None):
        from .radios import SystemOps
        self.cfg, self.supervisor, self.sys = cfg, supervisor, sysops or SystemOps()
        self.was = False

    async def __aenter__(self):
        if self.supervisor is not None and "rigctld" in getattr(self.supervisor, "programs", {}):
            self.was = self.supervisor.running("rigctld")
            await self.supervisor.stop("rigctld")
        elif self.cfg.system.get("manage") == "systemd-user":
            rc, out = await self.sys.run("systemctl", "--user", "is-active", "rigctld")
            self.was = out.strip() == "active"
            if self.was:  # rigctld can sit on SIGTERM for systemd's whole stop timeout: ask, then insist
                await self.sys.run("systemctl", "--user", "stop", "--no-block", "rigctld")
                await asyncio.sleep(1)
                await self.sys.run("systemctl", "--user", "kill", "--signal=SIGKILL", "rigctld")
                for _ in range(20):
                    _, st = await self.sys.run("systemctl", "--user", "is-active", "rigctld")
                    if st.strip() not in ("active", "deactivating"):
                        break
                    await asyncio.sleep(0.25)
        await asyncio.sleep(0.3)
        return self

    async def __aexit__(self, *exc):
        if not self.was:
            return
        if self.supervisor is not None and "rigctld" in getattr(self.supervisor, "programs", {}):
            await self.supervisor.restart("rigctld")
        else:
            await self.sys.run("systemctl", "--user", "start", "rigctld")


def device_lists(serial: list[dict], audio: list[dict]) -> dict:
    """Friendlier labels for the dropdowns: CP2105 port 0/1 says which is CAT on a Yaesu."""
    out = []
    for p in serial:
        lab, d = p.get("label") or p["device"], p["device"]
        if re.search(r"(?i)cp210[0-9]", d + lab):
            m = re.search(r"-if0*(\d)", d)
            if m:
                lab += " · " + ("port 0 (Enhanced: CAT on Yaesu)" if m[1] == "0" else "port 1 (Standard: PTT on Yaesu)")
        out.append({"device": d, "label": lab})
    return {"serial": out, "audio": audio}
