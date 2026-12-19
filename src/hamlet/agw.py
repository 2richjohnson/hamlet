"""AGWPE TCP API framing (Direwolf :8000). Used for *connected* AX.25 sessions,
which Direwolf runs for us (SABM/UA, retries, PACLEN segmentation)."""
from __future__ import annotations

import struct
from dataclasses import dataclass

HDR = struct.Struct("<B3xcxBx10s10sII")  # 36 bytes


@dataclass
class AgwFrame:
    kind: str
    port: int = 0
    call_from: str = ""
    call_to: str = ""
    data: bytes = b""
    pid: int = 0


def _c(s: str) -> bytes:
    return s.upper().encode("ascii")[:9].ljust(10, b"\0")


def pack(f: AgwFrame) -> bytes:
    return HDR.pack(f.port, f.kind.encode("ascii"), f.pid, _c(f.call_from), _c(f.call_to), len(f.data), 0) + f.data


class AgwDecoder:
    def __init__(self) -> None:
        self._buf = bytearray()

    def feed(self, data: bytes) -> list[AgwFrame]:
        self._buf += data
        out: list[AgwFrame] = []
        while len(self._buf) >= HDR.size:
            port, kind, pid, cf, ct, n, _ = HDR.unpack_from(self._buf)
            if len(self._buf) < HDR.size + n:
                break
            body = bytes(self._buf[HDR.size:HDR.size + n])
            del self._buf[:HDR.size + n]
            dec = lambda b: b.split(b"\0")[0].decode("ascii", "replace").strip()  # noqa: E731
            out.append(AgwFrame(kind.decode("ascii", "replace"), port, dec(cf), dec(ct), body, pid))
        return out
