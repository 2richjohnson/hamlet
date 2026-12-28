"""VARA host interface: HAMLET drives a VARA-compatible modem (XARA, VARA HF/FM, or anything else speaking the
same TCP protocol) the way Winlink clients do.

Two TCP connections to the modem: commands on <port> (text lines ending in CR) and data on <port>+1 (raw
bytes of the connected session). HAMLET sends MYCALL, BW, LISTEN ON/OFF, CONNECT, DISCONNECT; the modem
reports CONNECTED, DISCONNECTED, PTT, BUSY, BUFFER, SN, BITRATE...

The modem keys the radio itself (ACKs, retries), so HAMLET's control is *whether it answers* (LISTEN) and
*whether it calls* (CONNECT); the compliance guard decides both.
"""
from __future__ import annotations

import asyncio
import contextlib
import re
from dataclasses import dataclass, field


@dataclass
class VaraEvent:
    kind: str  # up | down | connected | disconnected | data | ptt | busy | buffer | pending | cancelpending | sn | bitrate | line
    text: str = ""
    caller: str = ""
    answerer: str = ""
    data: bytes = b""
    on: bool = False
    value: float = 0.0
    width: str = ""


def parse(line: str) -> VaraEvent:
    """One line from the modem's command port."""
    u = line.strip()
    w = u.split()
    head = w[0].upper() if w else ""
    if head == "CONNECTED" and len(w) >= 3:
        rest = w[3:]
        width = rest[-1] if rest and (rest[-1].isdigit() or rest[-1] in ("NARROW", "WIDE")) else ""
        return VaraEvent("connected", u, caller=w[1].upper(), answerer=w[2].upper(), width=width)
    if head == "DISCONNECTED":
        return VaraEvent("disconnected", u)
    if head in ("PTT", "BUSY") and len(w) >= 2:
        return VaraEvent(head.lower(), u, on=w[1].upper() == "ON")
    if head == "BUFFER" and len(w) >= 2 and w[1].isdigit():
        return VaraEvent("buffer", u, value=int(w[1]))
    if head == "SN" and len(w) >= 2:
        with contextlib.suppress(ValueError):
            return VaraEvent("sn", u, value=float(w[1]))
    if head in ("PENDING", "CANCELPENDING"):
        return VaraEvent(head.lower(), u)
    if head == "BITRATE":
        m = re.search(r"(\d+)\s*bps", u)
        return VaraEvent("bitrate", u, value=float(m[1]) if m else 0.0)
    return VaraEvent("line", u)


# VarAC conventions (VarAC's own docs; HTCommander's write-up of the advanced beacon)
VARAC_CALLING_MHZ = (3.595, 7.105, 10.133, 14.105, 18.106, 21.105, 24.927, 28.105, 50.330)
VARAC_SLOT_KHZ, VARAC_SLOTS = 0.75, 5  # ten slots, five each side of the calling frequency, 750 Hz apart


def on_varac_calling(mhz: float | None) -> bool:
    """On a VarAC calling frequency or one of its slots, where VarAC asks for 500 Hz."""
    if mhz is None:
        return False
    return any(abs(mhz - f) <= (VARAC_SLOTS * VARAC_SLOT_KHZ + 0.2) / 1000 for f in VARAC_CALLING_MHZ)


def varac_beacon_payload(call: str, grid: str) -> bytes:
    """VarAC's advanced beacon: '2', '1' (every one heard on 20 m, 2026-12-28, says 21), status '@' (no services
    claimed), 6-char grid, callsign, 20 bytes."""
    g = (grid or "").strip()
    if len(g) < 4:
        raise ValueError("a VarAC beacon needs your grid ([station] grid, e.g. EM93cs)")
    g6 = g[:4].upper() + (g[4:6].lower() if len(g) >= 6 else "ll")  # 4 characters: the middle of the square
    body = f"21@{g6}{call.upper().split('-')[0][:7]}"
    return body.ljust(20).encode("ascii")


def kiss_frame(cmd: int, payload: bytes, port: int = 0) -> bytes:
    esc = payload.replace(b"\xdb", b"\xdb\xdd").replace(b"\xc0", b"\xdb\xdc")
    return b"\xc0" + bytes([(port << 4) | cmd]) + esc + b"\xc0"


@dataclass
class VaraLink:
    host: str
    port: int
    mycall: str
    bw: int = 2300  # HF bandwidth; 0 = don't send (VARA FM)
    on_event: object = None  # callable(VaraEvent)
    kiss_port: int = 0  # the modem's KISS port: unconnected broadcasts (VarAC beacons); 0 = none
    up: bool = False
    listening: bool | None = None
    connected: str = ""  # remote call while a session is up
    buffer: int = 0
    _cw: object = None
    _dw: object = None
    _want_listen: bool = False
    log: list = field(default_factory=list)

    def _emit(self, ev: VaraEvent) -> None:
        if self.on_event:
            try:
                self.on_event(ev)
            except Exception as e:  # a bug in HAMLET's handler must not drop the modem link
                import sys
                print(f"vara: event handler failed on {ev.kind}: {e!r}", file=sys.stderr)

    def cmd(self, text: str) -> None:
        if self._cw is not None:
            self.log.append(">" + text)
            del self.log[:-100]
            self._cw.write((text + "\r").encode("ascii", "replace"))

    def send(self, data: bytes) -> bool:
        if self._dw is None or not self.connected:
            return False
        self._dw.write(data)
        self.buffer += len(data)
        return True

    def listen(self, on: bool) -> None:
        """Answer incoming calls or not. Sent only when it changes (and again after a reconnect)."""
        self._want_listen = on
        if self.up and self.listening != on:
            self.listening = on
            self.cmd("LISTEN ON" if on else "LISTEN OFF")

    def connect(self, remote: str) -> None:
        self.cmd(f"CONNECT {self.mycall} {remote.upper()}")

    async def kiss_send(self, cmd: int, payload: bytes) -> None:
        """One KISS frame to the modem's KISS port (sent as a VARA broadcast)."""
        if not self.kiss_port:
            raise OSError("this VARA modem has no KISS port")
        _, w = await asyncio.wait_for(asyncio.open_connection(self.host, self.kiss_port), 5)
        try:
            w.write(kiss_frame(cmd, payload))
            await w.drain()
            await asyncio.sleep(0.2)
        finally:
            w.close()

    def disconnect(self, abort: bool = False) -> None:
        self.cmd("ABORT" if abort else "DISCONNECT")

    async def _read_cmd(self, r) -> None:
        buf = b""
        while chunk := await r.read(1024):
            buf += chunk
            *lines, buf = buf.replace(b"\n", b"\r").split(b"\r")
            for ln in lines:
                if not ln.strip():
                    continue
                ev = parse(ln.decode("ascii", "replace"))
                self.log.append("<" + ev.text)
                del self.log[:-100]
                if ev.kind == "connected":
                    self.connected = ev.answerer if ev.caller == self.mycall else ev.caller
                    self.buffer = 0
                elif ev.kind == "disconnected":
                    self.connected, self.buffer = "", 0
                elif ev.kind == "buffer":
                    self.buffer = int(ev.value)
                self._emit(ev)

    async def _read_data(self, r) -> None:
        while chunk := await r.read(4096):
            self._emit(VaraEvent("data", data=chunk))

    async def run(self, retry_s: float = 5) -> None:
        while True:
            cw = dw = None
            try:
                cr, cw = await asyncio.open_connection(self.host, self.port)
                dr, dw = await asyncio.open_connection(self.host, self.port + 1)
                self._cw, self._dw, self.up, self.listening = cw, dw, True, None
                self.cmd(f"MYCALL {self.mycall}")
                if self.bw:
                    self.cmd(f"BW{self.bw}")
                self.cmd("CWID ON")  # identify in CW at the end of each session (§97.119)
                self.cmd("LISTEN OFF")  # until the guard says otherwise
                self.listening = False
                self._emit(VaraEvent("up", f"modem at {self.host}:{self.port}"))
                self.listen(self._want_listen)
                tasks = [asyncio.create_task(self._read_cmd(cr)), asyncio.create_task(self._read_data(dr))]
                done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for t in pending:
                    t.cancel()
            except OSError:
                pass
            finally:
                was_up = self.up
                self.up, self._cw, self._dw, self.connected, self.listening = False, None, None, "", None
                for w in (cw, dw):
                    if w is not None:
                        w.close()
                if was_up:
                    self._emit(VaraEvent("down", "modem link lost"))
            await asyncio.sleep(retry_s)
