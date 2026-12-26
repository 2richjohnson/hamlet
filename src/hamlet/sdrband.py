"""Talk to an SDR monitor Pi's sdrmulti about its band: "!band" (where are you?) and "!band 40" (go there).

The monitor is the host:port in a receive-only channel's `monitor = "tcp://host:port/name"`. Receive only.
"""
import asyncio
import json
import socket
from urllib.parse import urlparse


def monitor_of(ch) -> tuple[str, str] | None:
    """(\"host:port\", receiver name) for a channel fed by an SDR monitor, else None."""
    m = getattr(ch, "monitor", "") or ""
    if not m.startswith("tcp://") or not getattr(ch, "receive_only", False):
        return None
    u = urlparse(m)
    return (f"{u.hostname}:{u.port}", u.path.strip("/")) if u.hostname and u.port else None


def _ask(mon: str, line: str, timeout: float = 8.0) -> dict:
    host, port = mon.rsplit(":", 1)
    with socket.create_connection((host, int(port)), timeout) as s:
        s.settimeout(timeout)
        s.sendall(line.encode() + b"\n")
        data = b""
        while not data.endswith(b"\n"):
            c = s.recv(4096)
            if not c:
                break
            data += c
    return json.loads(data or b"{}")


async def ask(mon: str, line: str) -> dict:
    return await asyncio.to_thread(_ask, mon, line)
