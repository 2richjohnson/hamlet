"""Message links: HAMLET <-> a keyboard/directed-text program (JS8Call, JF8Call, ...) through a *profile*.

A profile (TOML) says how to connect (tcp-jsonl or websocket), how to recognise incoming events and
where their fields are, and what JSON to send to transmit. HAMLET's core only ever sees `TextEvent`s
and calls `send()` / `heartbeat()`. Adding a program with a similar API = writing a profile, no code.
Spec: docs/interfaces.md.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

BUILTIN = Path(__file__).parent / "profiles"
KINDS = {"directed", "spot", "frame", "tx_started", "tx_finished", "error", "status"}  # frame: one piece of a longer message (display only)
TRANSPORTS = {"tcp-jsonl", "websocket"}
JS8_CMDS = {"MSG", "SNR?", "GRID?", "INFO?", "STATUS?", "HEARING?", "QUERY", "ACK", "NACK", "HEARTBEAT", "SNR",
            "GRID", "INFO", "STATUS", "AGN?", "QSL?", "QSL", "CMD", "NO", "YES", "73", "RR", "SK", "@HB", "HB", "CQ"}
GRID_RE = re.compile(r"\b([A-R]{2}\d{2}(?:[A-X]{2})?)\b", re.I)


class ProfileError(ValueError):
    pass


@dataclass
class TextEvent:
    kind: str  # directed | spot | frame | tx_started | tx_finished | error | status
    frm: str = ""
    to: str = ""
    cmd: str = ""
    text: str = ""
    grid: str = ""
    snr: int | None = None
    audio_hz: float | None = None
    at_form: bool = False  # the query came as "@SNR?" (JF8Call's own form), not JS8Call's "SNR?"
    raw: dict = field(default_factory=dict)


@dataclass
class Profile:
    name: str
    family: str
    transport: str
    events: list[dict]
    commands: dict
    url: str = ""
    port: int = 0
    strip: list[str] = field(default_factory=list)
    app_acks_msg: bool = True
    app_answers: str = "all"  # which SNR?/GRID?/... queries the program answers itself: all | at-form | none
    on_connect: dict = field(default_factory=dict)  # command name -> {on} value sent after connecting
    source: str = ""


def load_profile(name: str, extra_dirs: tuple | list = ()) -> Profile:
    """Find `<name>.toml` in the user's profile dirs first (so they can override), then the built-in ones."""
    for d in [*extra_dirs, BUILTIN]:
        p = Path(d) / f"{name}.toml"
        if p.exists():
            return parse_profile(p.read_text(), str(p))
    raise ProfileError(f"no link profile '{name}' (looked in {', '.join(str(d) for d in [*extra_dirs, BUILTIN])})")


def parse_profile(text: str, source: str = "") -> Profile:
    d = tomllib.loads(text)
    if d.get("transport") not in TRANSPORTS:
        raise ProfileError(f"{source}: transport must be one of {sorted(TRANSPORTS)}")
    if "send" not in d.get("commands", {}):
        raise ProfileError(f"{source}: [commands] needs at least `send`")
    for i, e in enumerate(d.get("event", [])):
        if e.get("kind") not in KINDS or not isinstance(e.get("when", {}), dict):
            raise ProfileError(f"{source}: event #{i + 1}: kind must be one of {sorted(KINDS)}")
    return Profile(name=d.get("name", source), family=d.get("family", "message"), transport=d["transport"],
                   events=d.get("event", []), commands=d["commands"], url=d.get("url", ""),
                   port=int(d.get("port", 0)), strip=list(d.get("strip", [])),
                   app_acks_msg=bool(d.get("app_acks_msg", True)), app_answers=str(d.get("app_answers", "all")),
                   on_connect=dict(d.get("on_connect", {})),
                   source=source)


def dig(obj, path: str):
    for part in path.split("."):
        if isinstance(obj, dict) and part in obj:
            obj = obj[part]
        else:
            return None
    return obj


def render(template, values: dict):
    """Fill {placeholders}. A string that is exactly "{name}" takes the value with its type (bools stay bools)."""
    if isinstance(template, dict):
        return {k: render(v, values) for k, v in template.items()}
    if isinstance(template, list):
        return [render(v, values) for v in template]
    if isinstance(template, str):
        m = re.fullmatch(r"\{(\w+)\}", template)
        if m and m[1] in values:
            return values[m[1]]
        return template.format_map(values)
    return template


def normalize(p: Profile, m: dict) -> TextEvent | None:
    for rule in p.events:
        if all(dig(m, k) == v for k, v in rule.get("when", {}).items()):
            f = {k: dig(m, v) for k, v in rule.get("fields", {}).items()}
            ev = TextEvent(rule["kind"], raw=m)
            ev.frm = str(f.get("from") or "").upper().strip()
            ev.to = str(f.get("to") or "").upper().strip()
            ev.cmd = str(f.get("cmd") or "").upper().strip()
            text = str(f.get("text") or "")
            for s in p.strip:
                text = text.replace(s, " ")
            text = " ".join(text.split())
            if ev.kind != "error":
                text = text.upper()
                if ev.frm and text.startswith(ev.frm + ":"):  # "W4ABC: W4ERJ MSG ..." (JS8Call echoes the header)
                    text = text[len(ev.frm) + 1:].strip()
                if ev.to and text.split(" ", 1)[0] == ev.to:
                    text = text[len(ev.to):].strip()
                first = text.split(" ", 1)[0] if text else ""
                if not ev.cmd and first.startswith("@") and first[1:] in JS8_CMDS:  # JF8Call writes "@SNR?"
                    text, first = text[1:], first[1:]
                    ev.at_form = True
                if not ev.cmd and first in JS8_CMDS:
                    ev.cmd = first
                if ev.cmd and text.startswith(ev.cmd):
                    text = text[len(ev.cmd):].strip()
            ev.text = text
            g = str(f.get("grid") or "").strip()
            if not g and ev.kind == "spot":
                gm = GRID_RE.search(text)
                g = gm[1] if gm else ""
            ev.grid = g[:2].upper() + g[2:4] + g[4:].lower() if g else ""
            snr = f.get("snr")
            ev.snr = int(snr) if isinstance(snr, (int, float)) else None
            hz = f.get("audio_hz")
            ev.audio_hz = float(hz) if isinstance(hz, (int, float)) else None
            return ev
    return None


class MessageLink:
    """One connection to one program. Reconnects forever; hands TextEvents to `on_event`."""

    def __init__(self, profile: Profile, on_event, host: str = "127.0.0.1", port: int = 0, url: str = "",
                 on_state=None, receive_only: bool = False):
        self.receive_only = receive_only
        self.p, self.on_event, self.on_state = profile, on_event, on_state
        self.host, self.port = host, port or profile.port
        self.url = url or profile.url
        if not url and self.url and host not in ("", "127.0.0.1", "localhost", "::1"):
            # the profile's URL is for a program on this computer: point it at the mode's own host (and port)
            from urllib.parse import urlparse
            u = urlparse(self.url)
            self.url = u._replace(netloc=f"{host}:{port or u.port or profile.port}").geturl()
        self.up = False
        self._send = None
        self._task = None

    async def _tcp(self) -> None:
        r, w = await asyncio.open_connection(self.host, self.port)
        self._send = lambda obj: w.write((json.dumps(obj) + "\n").encode())
        self._state(True)
        try:
            while line := await r.readline():
                self._incoming(line)
        finally:
            w.close()

    async def _ws(self) -> None:
        from websockets.asyncio.client import connect
        async with connect(self.url, open_timeout=5, ping_interval=20) as ws:
            loop = asyncio.get_running_loop()
            self._send = lambda obj: loop.create_task(ws.send(json.dumps(obj)))
            self._state(True)
            async for msg in ws:
                if isinstance(msg, str):
                    self._incoming(msg)

    def _incoming(self, raw) -> None:
        try:
            m = json.loads(raw)
        except ValueError:
            return
        if not isinstance(m, dict):
            return
        try:
            ev = normalize(self.p, m)
        except Exception as e:  # a strange message must never kill the link
            ev = TextEvent("error", text=f"{self.p.name}: could not read message: {e!r}")
        if ev is not None:
            try:
                self.on_event(ev)
            except Exception as e:  # HAMLET's own handling failed: report it, keep the link (spec 2.5)
                import sys
                print(f"hamlet: {self.p.name} event handler failed: {e!r}", file=sys.stderr, flush=True)

    def _state(self, up: bool) -> None:
        if up and not self.up:
            for name, on in self.p.on_connect.items():  # e.g. app's own heartbeat off: HAMLET's guard decides
                self.command(name, on=False if self.receive_only else on)  # receive-only: everything automatic off
        if up != self.up:
            self.up = up
            if self.on_state:
                self.on_state(up)

    async def run(self) -> None:
        while True:
            try:
                await (self._tcp() if self.p.transport == "tcp-jsonl" else self._ws())
            except (OSError, asyncio.TimeoutError, ConnectionError):
                pass
            except Exception as e:  # websockets raises its own types on handshake/close
                if type(e).__module__.startswith("websockets"):
                    pass
                else:
                    raise
            finally:
                self._send = None
                self._state(False)
            await asyncio.sleep(5)

    def command(self, name: str, **values) -> bool:
        tpl = self.p.commands.get(name)
        if tpl is None or self._send is None:
            return False
        self._send(render(tpl, values))
        return True

    def start(self) -> None:
        self._task = asyncio.create_task(self.run())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self._task
