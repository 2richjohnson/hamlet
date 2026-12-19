"""Minimal AX.25 UI-frame encode/decode (for KISS). Connected mode is left to the TNC (AGW)."""
from __future__ import annotations

from dataclasses import dataclass, field

UI_CONTROL = 0x03
NO_L3_PID = 0xF0


@dataclass
class Frame:
    src: str
    dst: str
    path: list[str] = field(default_factory=list)
    info: bytes = b""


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
    out += bytes([UI_CONTROL, NO_L3_PID]) + f.info
    return bytes(out)


def _call(chunk: bytes) -> tuple[str, int]:
    base = "".join(chr(b >> 1) for b in chunk[:6]).strip()
    ssid = (chunk[6] >> 1) & 0x0F
    return (f"{base}-{ssid}" if ssid else base), chunk[6]


def decode(raw: bytes) -> Frame:
    calls: list[str] = []
    i = 0
    while True:
        if i + 7 > len(raw):
            raise ValueError("truncated address field")
        call, b = _call(raw[i:i + 7])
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
    info = raw[i + 2:] if len(raw) >= i + 2 else b""
    return Frame(src=calls[1], dst=calls[0], path=calls[2:], info=info)
