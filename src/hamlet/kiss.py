"""KISS framing (as spoken by Direwolf on TCP :8001, Mobilinkd/TH-D74 over BT serial, etc.)."""
from __future__ import annotations

FEND, FESC, TFEND, TFESC = 0xC0, 0xDB, 0xDC, 0xDD


def kiss_wrap(payload: bytes, port: int = 0) -> bytes:
    body = bytearray([(port & 0x0F) << 4])  # command 0 = data frame
    for b in payload:
        if b == FEND:
            body += bytes([FESC, TFEND])
        elif b == FESC:
            body += bytes([FESC, TFESC])
        else:
            body.append(b)
    return bytes([FEND]) + bytes(body) + bytes([FEND])


class KissDecoder:
    """Feed arbitrary byte chunks; get back complete (port, payload) data frames."""

    def __init__(self) -> None:
        self._buf = bytearray()

    def feed(self, data: bytes) -> list[tuple[int, bytes]]:
        out: list[tuple[int, bytes]] = []
        for b in data:
            if b == FEND:
                if self._buf:
                    frame = self._unescape(bytes(self._buf))
                    self._buf.clear()
                    if frame and frame[0] & 0x0F == 0:
                        out.append((frame[0] >> 4, frame[1:]))
            else:
                self._buf.append(b)
        return out

    @staticmethod
    def _unescape(data: bytes) -> bytes:
        out = bytearray()
        esc = False
        for b in data:
            if esc:
                out.append(FEND if b == TFEND else FESC if b == TFESC else b)
                esc = False
            elif b == FESC:
                esc = True
            else:
                out.append(b)
        return bytes(out)
