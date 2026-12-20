"""JS8Call as a modem: its TCP JSON API (default :2442), one JSON object per line.

hamlet only uses the API; JS8Call itself (running under a virtual display, like DigiPi) does the radio work.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

EOM = "\u2662"  # JS8Call's end-of-message diamond


@dataclass
class Directed:
    frm: str
    to: str
    cmd: str
    text: str
    grid: str = ""
    snr: int | None = None


def parse_directed(p: dict) -> Directed:
    frm = str(p.get("FROM", "")).upper().strip()
    to = str(p.get("TO", "")).upper().strip()
    cmd = str(p.get("CMD", "")).strip().upper()
    text = str(p.get("TEXT", "")).replace(EOM, " ").strip().upper()
    if frm and text.startswith(frm + ":"):
        text = text[len(frm) + 1:].strip()
    if to and text.split(" ", 1)[0] == to:
        text = text[len(to):].strip()
    if cmd and text.startswith(cmd):
        text = text[len(cmd):].strip()
    snr = p.get("SNR")
    return Directed(frm, to, cmd, " ".join(text.split()), str(p.get("GRID", "")).strip(),
                    int(snr) if isinstance(snr, (int, float)) else None)


def api_msg(type_: str, value: str = "", **params) -> bytes:
    return (json.dumps({"type": type_, "value": value, "params": params}) + "\n").encode()


# Standard JS8 dial frequencies (MHz, USB). HAMLET only transmits JS8 with the radio on one of them.
JS8_DIALS = (1.842, 3.578, 7.078, 10.130, 14.078, 18.104, 21.078, 24.922, 28.078, 50.318)


def on_js8_dial(mhz: float, tol: float = 0.003) -> bool:
    return any(abs(mhz - d) <= tol for d in JS8_DIALS)
