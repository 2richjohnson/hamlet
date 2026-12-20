"""CW identification sent by HAMLET itself (§97.119): a Morse tone played into the radio's audio with PTT keyed.

Used where a modem doesn't identify often enough on its own: XARA sends its CW ID only when a VARA session
ends, but a session longer than 10 minutes needs one at least every 10 minutes. A CW tone on USB is a
CW signal on the air (dial + tone), so the ID lands inside the channel's own passband.
"""
from __future__ import annotations

import asyncio
import math
import re
import struct

MORSE = {
    "A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.", "G": "--.", "H": "....", "I": "..",
    "J": ".---", "K": "-.-", "L": ".-..", "M": "--", "N": "-.", "O": "---", "P": ".--.", "Q": "--.-", "R": ".-.",
    "S": "...", "T": "-", "U": "..-", "V": "...-", "W": ".--", "X": "-..-", "Y": "-.--", "Z": "--..",
    "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-", "5": ".....", "6": "-....",
    "7": "--...", "8": "---..", "9": "----.", "/": "-..-.",
}


def elements(text: str) -> list[tuple[bool, int]]:
    """Text -> (key down?, length in dit units). Dit 1, dah 3; gaps 1 / 3 (letters) / 7 (words)."""
    out: list[tuple[bool, int]] = []
    for wi, word in enumerate(text.upper().split()):
        if wi:
            out.append((False, 7))
        letters = [MORSE[c] for c in word if c in MORSE]
        for li, code in enumerate(letters):
            if li:
                out.append((False, 3))
            for ei, sym in enumerate(code):
                if ei:
                    out.append((False, 1))
                out.append((True, 1 if sym == "." else 3))
    return out


def cw_pcm(text: str, wpm: float = 20, tone: float = 1500.0, rate: int = 48000, level: float = 0.3,
           ramp_ms: float = 5.0) -> bytes:
    """16-bit mono PCM of `text` in Morse, with raised-cosine edges so the keying doesn't click."""
    dit = int(rate * 1.2 / wpm)  # PARIS timing: one dit = 1.2 / wpm seconds
    ramp = max(1, int(rate * ramp_ms / 1000))
    amp = int(32767 * level)
    pre = [0] * int(rate * 0.15)  # let the transmitter settle after PTT
    samples: list[int] = list(pre)
    n = len(samples)
    for down, units in elements(text):
        length = units * dit
        if not down:
            samples.extend([0] * length)
        else:
            for i in range(length):
                env = 1.0
                if i < ramp:
                    env = 0.5 - 0.5 * math.cos(math.pi * i / ramp)
                elif i >= length - ramp:
                    env = 0.5 - 0.5 * math.cos(math.pi * (length - i) / ramp)
                samples.append(int(amp * env * math.sin(2 * math.pi * tone * (n + i) / rate)))
        n += length
    samples.extend([0] * int(rate * 0.1))
    return struct.pack(f"<{len(samples)}h", *samples)


def duration(text: str, wpm: float = 20) -> float:
    return sum(u for _, u in elements(text)) * 1.2 / wpm


class RigctldPtt:
    """Key the transmitter through rigctld (the same way Direwolf and XARA do)."""

    def __init__(self, host: str = "127.0.0.1", port: int = 4532):
        self.host, self.port = host, port

    async def _cmd(self, line: str) -> str:
        r, w = await asyncio.wait_for(asyncio.open_connection(self.host, self.port), 3)
        try:
            w.write((line + "\n").encode())
            await w.drain()
            return (await asyncio.wait_for(r.readline(), 3)).decode().strip()
        finally:
            w.close()

    async def key(self, on: bool) -> None:
        reply = await self._cmd(f"T {1 if on else 0}")
        if reply and not reply.startswith("RPRT 0"):
            raise OSError(f"rigctld PTT {'on' if on else 'off'}: {reply}")


def ptt_for(ptt: str):
    """A channel's PTT setting -> something HAMLET can key itself (None = not possible)."""
    m = re.match(r"^(?:RIG\s+\d+\s+|rigctld:?)([\w.\-]+)?(?::(\d+))?\s*$", (ptt or "").strip(), re.I)
    if m:
        host = m[1] or "127.0.0.1"
        return RigctldPtt("127.0.0.1" if host.lower() == "localhost" else host, int(m[2] or 4532))
    return None


async def aplay(device: str, pcm: bytes, rate: int = 48000) -> None:
    p = await asyncio.create_subprocess_exec("aplay", "-q", "-D", device, "-f", "S16_LE", "-r", str(rate), "-c", "1",
                                             "-t", "raw", stdin=asyncio.subprocess.PIPE,
                                             stderr=asyncio.subprocess.PIPE)
    _, err = await p.communicate(pcm)
    if p.returncode:
        raise OSError(f"aplay {device}: {err.decode(errors='replace').strip()[:200]}")


async def send_id(text: str, device: str, ptt, play=aplay, wpm: float = 20, tone: float = 1500.0) -> None:
    """Key up, play the CW, always unkey (even if playback fails)."""
    pcm = cw_pcm(text, wpm=wpm, tone=tone)
    await ptt.key(True)
    try:
        await play(device, pcm)
    finally:
        await ptt.key(False)
