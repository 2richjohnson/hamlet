"""NET/ROM routing broadcasts ("NODES", PID 0xCF): a node announcing the nodes it can reach."""
from __future__ import annotations

from dataclasses import dataclass, field

NETROM_PID = 0xCF


def _call(b: bytes) -> str:
    base = "".join(chr(x >> 1) for x in b[:6]).strip()
    ssid = (b[6] >> 1) & 0x0F
    return f"{base}-{ssid}" if ssid else base


@dataclass
class Nodes:
    alias: str
    routes: list[tuple[str, str, str, int]] = field(default_factory=list)  # (dest, alias, via neighbour, quality)


def parse_nodes(info: bytes) -> Nodes | None:
    if len(info) < 7 or info[0] != 0xFF:
        return None
    n = Nodes(info[1:7].decode("ascii", "replace").strip())
    body = info[7:]
    for i in range(0, len(body) - 20, 21):
        e = body[i:i + 21]
        n.routes.append((_call(e[0:7]), e[7:13].decode("ascii", "replace").strip(), _call(e[13:20]), e[20]))
    return n
