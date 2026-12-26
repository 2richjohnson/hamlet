"""Keyboard modes (PSK31, Olivia, RTTY, MFSK, THOR...) through fldigi's XML-RPC API.

fldigi is a desktop program, so HAMLET runs it on an invisible display (`xvfb-run`) and drives it only
through its API. The user never opens fldigi: a channel picks a *preset* (`psk31`, `olivia-8-250`...), and
HAMLET sets the modem, audio offset, RSID and squelch itself when it connects. One mode per channel.

Framing on free-text modes follows the ham convention fldigi itself uses (`<MYCALL> de <CALL>`):

    W4ERJ DE K1ABC MENU K        ->  K1ABC asks W4ERJ for "MENU"
    W4ERJ W4ERJ DE K1ABC K1ABC 1 KN

An over ends with K / KN / BK / SK / AR, or when the text stops for `idle_s`. HAMLET answers
`K1ABC DE W4ERJ <reply> K1ABC DE W4ERJ K` (identified at both ends, §97.119).

HAMLET keys the radio itself (rigctld), around fldigi's transmission, so the compliance guard stays the
only way anything goes out. The profile (profiles/fldigi.toml) names fldigi's methods and modem names.
Spec: docs/interfaces.md (keyboard links).
"""
from __future__ import annotations

import asyncio
import contextlib
import re
import time
import tomllib
import xmlrpc.client
from dataclasses import dataclass, field
from pathlib import Path

BUILTIN = Path(__file__).parent / "profiles"


@dataclass(frozen=True)
class Mode:
    label: str  # what people call it
    bw: int  # occupied bandwidth (Hz), for the guard
    tier: str  # how much text a reply gets: "menu" (fast modes) or "aprs" (short card, slow modes)
    cps: float  # roughly how many characters a second it sends (for TX timeouts)
    rx_only: bool = False  # HAMLET only listens on it (an SDR monitor): never offered or accepted for sending


# The presets HAMLET offers. Bandwidths are the commonly quoted occupied widths.
MODES = {
    "psk31": Mode("PSK31", 100, "menu", 5),
    "psk63": Mode("PSK63", 200, "menu", 10),
    "olivia-8-250": Mode("Olivia 8/250", 250, "aprs", 1.5),
    "olivia-16-500": Mode("Olivia 16/500", 500, "aprs", 2),
    "rtty45": Mode("RTTY 45", 250, "menu", 6),
    "mfsk16": Mode("MFSK16", 320, "menu", 5),
    "thor16": Mode("THOR16", 360, "menu", 5),
    "cw": Mode("CW", 150, "menu", 4, rx_only=True),  # decode only: one signal at the carrier, fldigi's CW decoder
}
OVER_END = r"(?:K|KN|BK|SK|AR|<KN>|<SK>|<AR>)"
CALL = r"[A-Z0-9]{1,3}[0-9][A-Z0-9]{0,3}[A-Z](?:/[A-Z0-9]{1,4})?"


class ProfileError(ValueError):
    pass


@dataclass
class KeyboardProfile:
    name: str
    url: str
    methods: dict
    modes: dict  # preset -> fldigi modem name candidates
    end_tx: str = "^r"  # appended to the text: fldigi returns to receive when it reaches this
    source: str = ""


def load_profile(name: str = "fldigi", extra_dirs: tuple | list = ()) -> KeyboardProfile:
    for d in [*extra_dirs, BUILTIN]:
        p = Path(d) / f"{name}.toml"
        if p.exists():
            d = tomllib.loads(p.read_text())
            if d.get("family") != "keyboard" or d.get("transport") != "xmlrpc":
                raise ProfileError(f"{p}: needs family = \"keyboard\" and transport = \"xmlrpc\"")
            need = {"rx", "add_tx", "clear_tx", "tx", "abort", "trx_state", "modem_names", "set_modem"}
            missing = need - set(d.get("methods", {}))
            if missing:
                raise ProfileError(f"{p}: [methods] is missing {', '.join(sorted(missing))}")
            return KeyboardProfile(d.get("name", name), d.get("url", "http://127.0.0.1:7362/"), d["methods"],
                                   {k: list(v) if isinstance(v, list) else [v] for k, v in d.get("modes", {}).items()},
                                   d.get("end_tx", "^r"), str(p))
    raise ProfileError(f"no keyboard profile '{name}'")


def _norm(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def pick_modem(candidates: list[str], available: list[str]) -> str | None:
    """fldigi's own spelling of a mode, whatever version it is ("OLIVIA-8/250", "OL 8-250"...)."""
    by_norm = {_norm(a): a for a in available}
    for c in candidates:
        if _norm(c) in by_norm:
            return by_norm[_norm(c)]
    return None


@dataclass
class Over:
    frm: str
    text: str


class Framer:
    """Turns fldigi's received character stream into overs addressed to `mycall`."""

    def __init__(self, mycall: str, idle_s: float = 6.0, now=time.monotonic):
        base = re.escape(mycall.split("-")[0].upper())
        self.idle_s, self.now = idle_s, now
        self.buf = ""
        self._last = 0.0
        self._head = re.compile(rf"(?:\b{base}\b\s*)+\bDE\s+({CALL})\b(?:\s+\1\b)*", re.I)
        self._end = re.compile(rf"\s{OVER_END}(?=\s|$)", re.I)

    def feed(self, chars: str) -> list[Over]:
        if chars:
            self.buf = (self.buf + chars.replace("\r", "\n"))[-4000:]
            self._last = self.now()
        return self._take(idle=False)

    def tick(self) -> list[Over]:
        """Call regularly: an over with no K at the end still counts once the text has stopped."""
        if self.buf and self.now() - self._last >= self.idle_s:
            return self._take(idle=True)
        return []

    def _take(self, idle: bool) -> list[Over]:
        out = []
        while True:
            m = self._head.search(self.buf)
            if not m:
                self.buf = self.buf[-80:]  # keep a tail: a header may be half-received
                return out
            rest = self.buf[m.end():]
            nxt = self._head.search(rest)
            end = self._end.search(rest[:nxt.start()] if nxt else rest)
            if end:
                body, used = rest[:end.start()], m.end() + end.end()
            elif nxt:
                body, used = rest[:nxt.start()], m.end() + nxt.start()
            elif idle:
                body, used = rest, len(self.buf)
            else:
                self.buf = self.buf[m.start():]
                return out
            text = " ".join(body.upper().split())
            text = re.sub(rf"(?:\b{CALL}\s+DE\s+{CALL}\s*)+$", "", text).strip()  # "... W4ERJ DE K1ABC" sign-off
            self.buf = self.buf[used:]
            if text:
                out.append(Over(m.group(1).upper(), text))


class HeardScanner:
    """Who is transmitting in a keyboard-mode stream: the call after DE ("K5US DE N0AN" -> N0AN, working K5US).
    For the map and CALL only, never answered. `repeat` (CW): a call counts only once seen twice, noise makes calls."""

    _pat = re.compile(rf"(?:\b({CALL})\s+)?\bDE\s+({CALL})\b", re.I)
    _cw = re.compile(rf"(?:\b({CALL})\s+)?\bDE\s*({CALL})\b", re.I)  # CW often runs DE into the call: "DEW2WJ"

    def __init__(self, repeat: bool = False):
        self.repeat, self.tail, self.seen = repeat, "", {}
        self.context: dict[str, str] = {}  # call -> the decoded line it was found in (for Monitor)

    def _ctx(self, work: str, a: int, b: int) -> str:
        lo = max(work.rfind("\n", 0, a) + 1, a - 60)
        hi = work.find("\n", b)
        hi = min(hi if hi >= 0 else len(work), b + 60)
        return " ".join(work[lo:hi].split())

    def feed(self, chars: str) -> list[tuple[str, str]]:
        buf = (self.tail + chars.replace("\r", "\n"))
        cut = max(buf.rfind(" "), buf.rfind("\n"), 0)  # only whole words: the rest may be half-received
        hang = re.search(r"(\S+\s+)?\bDE\s*$", buf[:cut], re.I)  # "... K5US DE" with the call still to come
        if hang:
            cut = hang.start()
        work, self.tail = buf[:cut], buf[cut:][-80:]
        out = []
        for m in (self._cw if self.repeat else self._pat).finditer(work):
            frm, to = m.group(2).upper(), (m.group(1) or "").upper()
            self.context[frm] = self._ctx(work, m.start(), m.end())
            if to in ("CQ", "DE") or not re.search(r"\d", to):
                to = ""
            if self.repeat:
                self.seen[frm] = self.seen.get(frm, 0) + 1 + len(re.findall(rf"\b{re.escape(frm)}\b", work[m.end():m.end() + 20], re.I))
                if self.seen[frm] < 2:
                    continue
            if (frm, to) not in out:
                out.append((frm, to))
        if len(self.seen) > 500:
            self.seen.clear()
        if len(self.context) > 200:
            self.context = {k: v for k, v in self.context.items() if k in dict(out)}
        return out


def frame_reply(to: str, mycall: str, text: str) -> str:
    body = "\n".join(ln.rstrip() for ln in text.upper().splitlines() if ln.strip())
    return f"{to} DE {mycall}\n{body}\n{to} DE {mycall} K\n"


class KeyboardLink:
    """One fldigi. Polls received text, applies the channel's preset on connect, sends overs on request."""

    def __init__(self, profile: KeyboardProfile, preset: str, mycall: str, on_over, url: str = "",
                 carrier: int = 1500, on_state=None, on_rx=None, poll_s: float = 0.5, idle_s: float = 6.0,
                 proxy_factory=None, on_backlog=None, rsid: bool = False, on_detect=None):
        if preset not in MODES:
            raise ValueError(f"unknown keyboard preset {preset!r} (one of {', '.join(MODES)})")
        self.p, self.preset, self.carrier = profile, preset, carrier
        self.url = url or profile.url
        self.on_over, self.on_state, self.on_rx = on_over, on_state, on_rx
        self.on_backlog = on_backlog  # gets fldigi's recent receive window on connect: for display only
        # RSID (listen-only channels): fldigi follows a sender's RSID burst to his format and offset. We show it,
        # undo a jump to another mode family, and go home to the preset after a quiet spell.
        self.rsid, self.on_detect = rsid, on_detect
        self.detected: dict | None = None  # {"modem", "carrier", "ts"} while fldigi sits on an RSID-detected format
        self.rsid_poll_s, self.rsid_home_s = 5.0, 15 * 60
        self._rsid_t, self._last_rx = 0.0, time.monotonic()
        self.poll_s = poll_s
        self.framer = Framer(mycall, idle_s)
        self.up = False
        self.modem = ""  # fldigi's name for the preset's mode, once connected
        self.error = ""
        self.transmitting = False
        self._lock = asyncio.Lock()
        self._proxy_factory = proxy_factory or (lambda url: xmlrpc.client.ServerProxy(url, allow_none=True))
        self._task = None

    async def call(self, name: str, *args):
        """One XML-RPC call by the profile's method name (runs in a thread: the stdlib client blocks)."""
        method = self.p.methods[name]

        def go():  # a fresh proxy per call: the stdlib client keeps one HTTP connection and isn't thread-safe
            fn = self._proxy_factory(self.url)
            for part in method.split("."):
                fn = getattr(fn, part)
            return fn(*args)
        return await asyncio.wait_for(asyncio.to_thread(go), 10)

    async def _connect(self) -> None:
        names = await self.call("modem_names")
        modem = pick_modem(self.p.modes.get(self.preset, []), list(names))
        if not modem:
            raise ProfileError(f"fldigi has no mode for preset {self.preset} (looked for "
                               f"{', '.join(self.p.modes.get(self.preset, [])) or 'nothing in the profile'})")
        await self.call("set_modem", modem)
        self.detected = None
        for name, args in (("set_carrier", (int(self.carrier),)), ("set_rsid", (bool(self.rsid),)), ("set_txid", (False,)),
                           ("set_squelch", (True,)), ("set_afc", (True,))):  # AFC: callers a little off still decode
            if name in self.p.methods:
                with contextlib.suppress(Exception):
                    await self.call(name, *args)
        if self.on_backlog and {"rx_length", "rx_text"} <= set(self.p.methods):
            with contextlib.suppress(Exception):  # display only: never framed into overs, never answered
                n = int(await self.call("rx_length"))
                b = await self.call("rx_text", max(0, n - 4000), min(n, 4000))
                b = getattr(b, "data", b)
                self.on_backlog(b.decode("utf-8", "replace") if isinstance(b, bytes) else str(b))
        await self.call("rx")  # throw away whatever was received before we were here
        self.modem, self.error = modem, ""
        self._state(True)

    @property
    def family(self) -> str:
        return re.match(r"[A-Z]+", MODES[self.preset].label.upper()).group(0)  # OLIVIA, PSK, RTTY, MFSK, THOR, CW

    async def _go_home(self) -> None:
        await self.call("set_modem", self.modem)
        await self.call("set_carrier", int(self.carrier))
        self.detected = None

    async def _rsid_check(self) -> None:
        if "modem_name" not in self.p.methods:
            return
        name = str(await self.call("modem_name"))
        car = int(await self.call("modem_carrier")) if "modem_carrier" in self.p.methods else self.carrier
        if name == self.modem:
            if self.detected and self.detected["modem"] != name:
                self.detected = None
            return
        if self.family not in _norm(name):  # e.g. a PSK31 RSID heard by the Olivia decoder: not this channel's job
            await self._go_home()
            if self.on_detect:
                self.on_detect(None, f"RSID switched fldigi to {name}: put back on {self.modem}")
            return
        if self.detected is None or self.detected["modem"] != name or self.detected["carrier"] != car:
            self.detected = {"modem": name, "carrier": car, "ts": time.time()}
            self._last_rx = time.monotonic()
            if self.on_detect:
                self.on_detect(self.detected, f"RSID: {name} at {car} Hz")
        elif time.monotonic() - self._last_rx > self.rsid_home_s:  # quiet: back to the preset and its offset
            await self._go_home()
            if self.on_detect:
                self.on_detect(None, f"RSID: quiet, back to {self.modem} at {self.carrier} Hz")

    def _state(self, up: bool) -> None:
        if up != self.up:
            self.up = up
            if self.on_state:
                self.on_state(up)

    async def run(self) -> None:
        while True:
            try:
                await self._connect()
                while True:
                    if not self.transmitting:
                        data = await self.call("rx")
                        chars = bytes(data.data if hasattr(data, "data") else data or b"").decode("utf-8", "replace")
                        if chars:
                            self._last_rx = time.monotonic()
                        if chars and self.on_rx:
                            self.on_rx(chars)
                        if self.rsid and time.monotonic() - self._rsid_t >= self.rsid_poll_s:
                            self._rsid_t = time.monotonic()
                            await self._rsid_check()
                        for over in self.framer.feed(chars) + self.framer.tick():
                            self.on_over(over)
                    await asyncio.sleep(self.poll_s)
            except asyncio.CancelledError:
                raise
            except ProfileError as e:
                self.error = str(e)
            except Exception as e:  # fldigi not running yet, restarting, or a strange reply
                self.error = f"fldigi not reachable: {type(e).__name__}"
            self._state(False)
            await asyncio.sleep(5)

    async def send(self, text: str, ptt=None, max_s: float | None = None) -> None:
        """Transmit one over. `ptt` (with async key(on)) keys the radio around it; always unkeyed after."""
        if not self.up:
            raise OSError("fldigi not connected")
        mode = MODES[self.preset]
        max_s = max_s or 20 + len(text) / mode.cps * 1.5
        async with self._lock:
            self.transmitting = True
            try:
                await self.call("clear_tx")
                await self.call("add_tx", text + self.p.end_tx)
                if ptt:
                    await ptt.key(True)
                try:
                    await self.call("tx")
                    t0 = time.monotonic()
                    await asyncio.sleep(1)
                    while str(await self.call("trx_state")).upper() != "RX":
                        if time.monotonic() - t0 > max_s:
                            await self.call("abort")
                            raise TimeoutError(f"fldigi was still transmitting after {max_s:.0f} s: aborted")
                        await asyncio.sleep(0.5)
                finally:
                    if ptt:
                        await ptt.key(False)
                await self.call("rx")  # our own echo isn't a caller
            finally:
                self.transmitting = False

    def start(self) -> None:
        self._task = asyncio.create_task(self.run())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self._task


def fldigi_defaults(call: str, device: str = "", xmlrpc_port: int = 7362) -> str:
    """A minimal fldigi_def.xml so fldigi starts without its first-run wizard, on the right sound device.
    Anything not listed keeps fldigi's own default."""
    def esc(s: str) -> str:
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    audio = (f"<AUDIOIO>1</AUDIOIO>\n<PORTINDEVICE>{esc(device)}</PORTINDEVICE>\n<PORTININDEX>-1</PORTININDEX>\n"
             f"<PORTOUTDEVICE>{esc(device)}</PORTOUTDEVICE>\n<PORTOUTINDEX>-1</PORTOUTINDEX>\n") if device else ""
    return (f"<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<FLDIGI_DEFS>\n<MYCALL>{esc(call)}</MYCALL>\n{audio}"
            "<CONFIRMEXIT>0</CONFIRMEXIT>\n<SAVECONFIG>0</SAVECONFIG>\n<RSIDWIDESEARCH>0</RSIDWIDESEARCH>\n"
            "<TRANSMITRSID>0</TRANSMITRSID>\n</FLDIGI_DEFS>\n")


def merge_fldigi_defaults(existing: str, call: str, device: str = "", rsid: bool = False) -> str:
    """Set HAMLET's keys in an fldigi_def.xml, keeping everything else fldigi saved there.
    `rsid` (listen-only): search the whole passband for RSID bursts, and never pop up fldigi's RSID warning
    (it would sit unseen on the invisible display)."""
    want = {"MYCALL": call, "CONFIRMEXIT": "0", "SAVECONFIG": "0", "RSIDWIDESEARCH": "1" if rsid else "0",
            "TRANSMITRSID": "0"}
    if rsid:
        want["DISABLE_RSID_WARNING_DIALOG_BOX"] = "1"
    if device:
        want.update({"AUDIOIO": "1", "PORTINDEVICE": device, "PORTININDEX": "-1",
                     "PORTOUTDEVICE": device, "PORTOUTINDEX": "-1"})
    out = existing if "<FLDIGI_DEFS>" in existing else fldigi_defaults(call, device)
    for tag, val in want.items():
        v = val.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if re.search(rf"<{tag}>.*?</{tag}>", out, re.S):
            out = re.sub(rf"<{tag}>.*?</{tag}>", lambda _m: f"<{tag}>{v}</{tag}>", out, count=1, flags=re.S)
        else:
            out = out.replace("</FLDIGI_DEFS>", f"<{tag}>{v}</{tag}>\n</FLDIGI_DEFS>")
    return out


def fldigi_config_dir(cfg, ch) -> Path:
    base = cfg.path.parent if cfg.path else Path.home() / ".local/share/hamlet"
    return base / f"fldigi-{ch.key}"


def fldigi_device(cfg, ch) -> str:
    from .audio_share import device_for, shared
    from .hostos import is_alsa_name
    if not ch.audio:
        return ""
    return device_for(ch) if (shared(cfg) and is_alsa_name(ch.audio)) else ch.audio


def fldigi_cmd(cfg, ch, exe: str = "fldigi", xvfb: str | None = "xvfb-run") -> list[str]:
    """fldigi for one keyboard channel: its own config dir and API port, on an invisible display."""
    cmd = [exe, "--config-dir", str(fldigi_config_dir(cfg, ch)), "--xmlrpc-server-port", str(ch.api_port or 7362)]
    return [xvfb, "-a", *cmd] if xvfb else cmd
