"""Simulated 'scenery' for --sim: made-up stations around the hamlet so the heard map has something on it.

All callsigns and positions here are fictional sim data, placed relative to the hamlet's own location.
"""
from __future__ import annotations

import asyncio
import random

from ..ax25 import _addr
from ..config import Config


def _pos(lat: float, lon: float, table: str, code: str) -> str:
    def dm(v: float, w: int, pos: str, neg: str) -> str:
        a = abs(v)
        d = int(a)
        return f"{d:0{w}d}{(a - d) * 60:05.2f}{pos if v >= 0 else neg}"
    return f"{dm(lat, 2, 'N', 'S')}{table}{dm(lon, 3, 'E', 'W')}{code}"


def _mic_e(lat: float, lon: float, code: str = ">", table: str = "/") -> tuple[str, bytes]:
    """Encode a Mic-E position (N/W hemisphere, lon 10-99 degrees, 'off duty')."""
    a = abs(lat)
    d = int(a)
    m = (a - d) * 60
    digits = f"{d:02d}{int(m):02d}{round((m - int(m)) * 100):02d}"
    dest = "".join(chr(ord("P") + int(c)) for c in digits[:3])  # message bits: standard 1s
    dest += chr(ord("P") + int(digits[3]))  # North
    dest += digits[4]  # no longitude offset
    dest += chr(ord("P") + int(digits[5]))  # West
    lo = abs(lon)
    ld = int(lo)
    lm = (lo - ld) * 60
    info = bytes([0x60, ld + 28, int(lm) + 28, round((lm - int(lm)) * 100) + 28, 108, 28, 28,
                  ord(code), ord(table)]) + b"Sim mobile"
    return dest, info


def _nodes(alias: str, routes: list[tuple[str, str, str]]) -> bytes:
    body = b"\xff" + alias.ljust(6).encode()
    for dest, dalias, via in routes:
        body += _addr(dest, False)[:7] + dalias.ljust(6).encode() + _addr(via, False)[:7] + bytes([192])
    return body


def scenery(cfg: Config) -> list[tuple]:
    """(port, src, dst, info, path, pid, control) frames describing the simulated neighbourhood."""
    home = cfg.home() or (33.83, -81.80)
    lat, lon = home
    aprs = next((c.port for c in cfg.channels if c.band == "aprs"), None)
    pkt = next((c.port for c in cfg.channels if c.band == "packet"), None)
    hf = next((c.port for c in cfg.channels if c.band == "hf"), None)
    via = ["N4DGI-2*", "WIDE2*"]
    out: list[tuple] = []
    if aprs is not None:
        mdest, minfo = _mic_e(lat + 0.06, lon + 0.11)
        out += [
            (aprs, "N4DGI-2", "APRS", ("!" + _pos(lat + 0.10, lon + 0.08, "/", "#") + "Sim digi, 8 mi").encode(), [], 0xF0, 3),
            (aprs, "K4ABC-9", mdest, minfo, via, 0xF0, 3),
            (aprs, "KD4HOM", "APRS", ("=" + _pos(lat - 0.02, lon + 0.03, "/", "-") + "Sim home station").encode(), [], 0xF0, 3),
            (aprs, "KJ4WX-13", "APRS", ("@191200z" + _pos(lat + 0.18, lon + 0.25, "/", "_") + "Sim WX").encode(), via, 0xF0, 3),
            (aprs, "W4IGT-10", "APRS", ("!" + _pos(lat + 0.03, lon - 0.06, "\\", "&") + "Sim iGate").encode(), [], 0xF0, 3),
            (aprs, "N4NOD-9", "APRS", ("!" + _pos(lat + 0.05, lon - 0.10, "/", "-") + "Sim node owner").encode(), via, 0xF0, 3),
            (aprs, "W4XYZ-10", "APRS", b">EM94ab/-Hamlet W4XYZ-10 (sim): msg ? for menu", via, 0xF0, 3),
        ]
    if pkt is not None:
        out += [
            (pkt, "N4NOD-7", "NODES", _nodes("JOHNST", [("W4CAE-7", "COLA", "N4NOD-7"),
                                                       ("K4AIK-7", "AIKEN", "W4CAE-7")]), [], 0xCF, 3),
            (pkt, "N4NOD-7", "ID", b"Network node (JOHNST) sim", [], 0xF0, 3),
            (pkt, "N4NOD-1", "MAIL", b"N4NOD-1 PBBS (sim): Mail for KD4HOM", [], 0xF0, 3),
            (pkt, "KN4RMS-10", "ID", b"KN4RMS-10 Winlink RMS Packet 145.010 EM93 (sim)", [], 0xF0, 3),
            (pkt, "KD4HOM", "N4NOD-7", b"BBS\r", [], 0xF0, 0x00),
        ]
    if hf is not None:
        out += [
            (hf, "W8NHF-7", "BEACON", b"Network 105: W8NHF-7/N EN81 (sim)", [], 0xF0, 3),
            (hf, "K1NHF-7", "BEACON", b"Network 105: K1NHF-7/N FN42 (sim)", [], 0xF0, 3),
            (hf, "VE1HF-7", "BEACON", b"Network 105: VE1HF-7/N FN84 (sim)", [], 0xF0, 3),
            (hf, "KC4NHF-1", "BEACON", b"Network 105: KC4NHF-1/B EM95 PBBS (sim)", [], 0xF0, 3),
        ]
    return out


JS8_SPOTS = [("KB8JSA", "EN91", -14), ("N2JSB", "FN20", -8), ("K5JSC", "EM12", -19), ("W4JSD", "EM84", -3)]


async def run_scenery(dw, cfg: Config, every: float = 120.0, js8=None) -> None:
    frames = scenery(cfg)
    await asyncio.sleep(3)
    if js8 is not None:
        for call, grid, snr in JS8_SPOTS:
            await js8.spot(call, grid, snr)
    for f in frames:
        await dw.rx_raw(f[0], f[1], f[2], f[3], f[4], pid=f[5], control=f[6])
        await asyncio.sleep(0.2)
    while True:
        await asyncio.sleep(every)
        for f in random.sample(frames, k=max(1, len(frames) // 2)):
            await dw.rx_raw(f[0], f[1], f[2], f[3], f[4], pid=f[5], control=f[6])
            await asyncio.sleep(0.5)
        if js8 is not None:
            call, grid, snr = random.choice(JS8_SPOTS)
            await js8.spot(call, grid, snr + random.randint(-3, 3))
