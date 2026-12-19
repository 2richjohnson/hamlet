"""APRS position decoding (uncompressed, compressed, Mic-E) and Maidenhead helpers."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class Position:
    lat: float
    lon: float
    table: str = "/"
    code: str = "."
    comment: str = ""


_UNC = re.compile(r"^(\d{2})([\d ]{2}\.[\d ]{2})([NS])(.)(\d{3})([\d ]{2}\.[\d ]{2})([EW])(.)(.*)$", re.S)


def _uncompressed(s: str) -> Position | None:
    m = _UNC.match(s)
    if not m:
        return None
    lat = int(m[1]) + float(m[2].replace(" ", "0")) / 60
    lon = int(m[5]) + float(m[6].replace(" ", "0")) / 60
    lat = -lat if m[3] == "S" else lat
    lon = -lon if m[7] == "W" else lon
    if abs(lat) > 90 or abs(lon) > 180:
        return None
    return Position(lat, lon, m[4], m[8], m[9].strip())


def _b91(s: str) -> int:
    v = 0
    for c in s:
        v = v * 91 + ord(c) - 33
    return v


def _compressed(s: str) -> Position | None:
    if len(s) < 13 or not all(33 <= ord(c) <= 123 for c in s[1:9]):
        return None
    table = s[0]
    if not (table in "/\\" or table.isupper() or "a" <= table <= "j"):
        return None
    lat = 90 - _b91(s[1:5]) / 380926
    lon = -180 + _b91(s[5:9]) / 190463
    if abs(lat) > 90 or abs(lon) > 180:
        return None
    if "a" <= table <= "j":
        table = "\\"
    return Position(lat, lon, table, s[9], s[13:].strip())


def _mic_e(dest: str, info: bytes) -> Position | None:
    d = dest.split("-")[0]
    if len(d) != 6 or len(info) < 9:
        return None
    digits = []
    for c in d:
        if c.isdigit():
            digits.append(int(c))
        elif "A" <= c <= "J":
            digits.append(ord(c) - 65)
        elif "P" <= c <= "Y":
            digits.append(ord(c) - 80)
        elif c in "KLZ":
            digits.append(0)  # position ambiguity
        else:
            return None
    lat = digits[0] * 10 + digits[1] + (digits[2] * 10 + digits[3] + (digits[4] * 10 + digits[5]) / 100) / 60
    north = "P" <= d[3] <= "Z"
    offset = 100 if "P" <= d[4] <= "Z" else 0
    west = "P" <= d[5] <= "Z"
    deg = info[1] - 28 + offset
    if 180 <= deg <= 189:
        deg -= 80
    elif 190 <= deg <= 199:
        deg -= 190
    mins = info[2] - 28
    if mins >= 60:
        mins -= 60
    hund = info[3] - 28
    lon = deg + (mins + hund / 100) / 60
    if not (0 <= lat <= 90 and 0 <= lon <= 180):
        return None
    return Position(lat if north else -lat, -lon if west else lon, chr(info[8]), chr(info[7]),
                    info[9:].decode("ascii", "replace").strip())


def parse_position(src: str, dest: str, info: bytes) -> Position | None:
    if not info:
        return None
    t = chr(info[0])
    if t in "`'\x1c\x1d":
        return _mic_e(dest, info)
    s = info.decode("latin-1")
    if t in "!=":
        body = s[1:]
    elif t in "/@":
        body = s[8:]
    else:
        return None
    if body[:1].isdigit():
        return _uncompressed(body)
    return _compressed(body)


_GRID = re.compile(r"(?<![A-Za-z0-9])([A-R]{2}[0-9]{2}(?:[a-xA-X]{2})?)(?![A-Za-z0-9])")


def find_grid(text: str) -> str | None:
    m = _GRID.search(text or "")
    return m[1][:4] + m[1][4:].lower() if m else None


def grid_to_latlon(grid: str) -> tuple[float, float]:
    """Centre of a 4- or 6-character Maidenhead locator."""
    g = grid.strip()
    lon = -180 + (ord(g[0].upper()) - 65) * 20 + int(g[2]) * 2
    lat = -90 + (ord(g[1].upper()) - 65) * 10 + int(g[3])
    if len(g) >= 6:
        lon += (ord(g[4].lower()) - 97) * (2 / 24) + 1 / 24
        lat += (ord(g[5].lower()) - 97) * (1 / 24) + 1 / 48
    else:
        lon += 1
        lat += 0.5
    return round(lat, 4), round(lon, 4)
