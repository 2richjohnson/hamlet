"""Minimal AX.25 UI-frame encode/decode (for KISS). Connected mode is left to the TNC (AGW)."""
from __future__ import annotations

import re

from dataclasses import dataclass, field

UI_CONTROL = 0x03
NO_L3_PID = 0xF0

_U_NAMES = {0x2F: "SABM", 0x6F: "SABME", 0x43: "DISC", 0x63: "UA", 0x0F: "DM", 0x87: "FRMR", 0x03: "", 0xAF: "XID",
            0xE3: "TEST"}


def frame_label(control: int, cmd: bool | None = None) -> str:
    """A short plain label for a connected-mode frame, for the Monitor ("" for UI frames). Modulo-8 control.
    The P/F bit reads "poll" on a command (answer me now) and "final" on a response (this is my answer)."""
    pf = (" · poll" if cmd else " · final" if cmd is False else " · P/F") if control & 0x10 else ""
    if control & 0x01 == 0:  # I-frame: the text itself
        return f"text #{(control >> 1) & 7}"
    nr = (control >> 5) & 7
    if control & 0x03 == 0x01:  # S-frames
        kind = (control >> 2) & 3
        return {0: f"RR ack, wants #{nr}", 1: f"RNR busy, wants #{nr}", 2: f"REJ resend from #{nr}",
                3: f"SREJ #{nr}"}[kind] + pf
    name = _U_NAMES.get(control & 0xEF, f"U {control:#04x}")
    return {"SABM": "SABM connect", "SABME": "SABME connect", "DISC": "DISC disconnect", "UA": "UA ok",
            "DM": "DM not connected", "FRMR": "FRMR frame error"}.get(name, name)


@dataclass
class Frame:
    src: str
    dst: str
    path: list[str] = field(default_factory=list)
    info: bytes = b""
    pid: int | None = NO_L3_PID
    control: int = UI_CONTROL
    cmd: bool | None = None  # AX.25 v2 command (True) or response (False), from the C bits; None if unknown

    @property
    def is_ui(self) -> bool:
        return self.control & 0xEF == UI_CONTROL

    @property
    def direct(self) -> bool:
        """Heard straight from the source (no digipeater has repeated it)."""
        return not any(p.endswith("*") for p in self.path)

    @property
    def heard_from(self) -> str:
        """The station whose transmission we actually received: the last used digi, else the source."""
        used = [p for p in self.path if p.endswith("*")]
        return used[-1].rstrip("*") if used else self.src


def _split(call: str) -> tuple[str, int, bool]:
    used = call.endswith("*")
    call = call.rstrip("*").upper()
    base, _, ssid = call.partition("-")
    if not base or len(base) > 6 or not base.isalnum():
        raise ValueError(f"bad callsign {call!r}")
    n = int(ssid) if ssid else 0
    if not 0 <= n <= 15:
        raise ValueError(f"bad SSID in {call!r}")
    return base, n, used


def _addr(call: str, last: bool, hbit: bool = False, cbit: bool = False) -> bytes:
    base, ssid, used = _split(call)
    out = bytes((ord(c) << 1) for c in base.ljust(6))
    b = 0x60 | (ssid << 1) | (1 if last else 0)
    if hbit or used or cbit:
        b |= 0x80
    return out + bytes([b])


def encode(f: Frame) -> bytes:
    calls = [f.dst, f.src, *f.path]
    out = bytearray()
    for i, c in enumerate(calls):
        out += _addr(c, last=(i == len(calls) - 1), cbit=(i == 0))
    out += bytes([f.control]) + (bytes([f.pid]) if f.pid is not None else b"") + f.info
    return bytes(out)


def _call(chunk: bytes) -> tuple[str, int]:
    base = "".join(chr(b >> 1) for b in chunk[:6]).rstrip()
    if not re.fullmatch(r"[A-Z0-9]{0,6}", base):  # AX.25: upper-case letters and digits, space padded (some real
        # stations send a blank destination: VA2PGN-4's igate beacon, an APRS tracker).
        raise ValueError(f"not a callsign: {base!r}")  # Static that passed the checksum lands here (~660/day on 300 bd)
    ssid = (chunk[6] >> 1) & 0x0F
    return (f"{base}-{ssid}" if ssid else base), chunk[6]


def decode(raw: bytes) -> Frame:
    calls: list[str] = []
    cbits: list[int] = []
    i = 0
    while True:
        if i + 7 > len(raw):
            raise ValueError("truncated address field")
        call, b = _call(raw[i:i + 7])
        cbits.append(b & 0x80)
        if len(calls) >= 2 and b & 0x80:
            call += "*"
        calls.append(call)
        i += 7
        if b & 1:
            break
        if len(calls) > 10:
            raise ValueError("too many addresses")
    if len(calls) < 2:
        raise ValueError("need source and destination")
    control = raw[i] if len(raw) > i else 0
    has_pid = (control & 0x01) == 0 or (control & 0xEF) == UI_CONTROL  # I-frames and UI-frames carry a PID
    if has_pid and len(raw) > i + 1:
        pid, info = raw[i + 1], raw[i + 2:]
    else:
        pid, info = None, b""
    cmd = True if cbits[0] and not cbits[1] else False if cbits[1] and not cbits[0] else None
    return Frame(src=calls[1], dst=calls[0], path=calls[2:], info=info, pid=pid, control=control, cmd=cmd)