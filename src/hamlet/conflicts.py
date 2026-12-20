"""Someone's own fldigi or JS8Call running beside HAMLET's: spot it, and close it when the operator asks.

HAMLET runs one copy of each helper program. A second copy (the user's desktop fldigi, a JS8Call window while HAMLET
uses JF8Call) fights it for the radio, the sound card and, for fldigi, the control port, and HAMLET may end up driving
the wrong one. We never close anything by ourselves: the console shows what we found and offers a button.

Closing is gentle (SIGTERM / taskkill without /F, which lets the program save its settings) and aimed at one process
id that we re-check just before, so a recycled pid can't make us close something else.
"""
from __future__ import annotations

import asyncio
import json
import os
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"


@dataclass
class Proc:
    pid: int
    name: str      # executable name, lower case, without .exe
    cmdline: str


def _base(name: str) -> str:
    n = Path(name.replace("\\", "/")).name.lower()
    return n[:-4] if n.endswith(".exe") else n


def _norm(path_or_cmdline: str) -> str:
    """Compare paths the way Windows does: either slash, any case, quotes ignored."""
    return path_or_cmdline.replace("\\", "/").replace('"', "").lower()


def list_procs() -> list[Proc]:
    """Running processes: (pid, executable name, command line). Best effort; empty if we can't tell."""
    out: list[Proc] = []
    try:
        if IS_WINDOWS:
            ps = ["powershell", "-NoProfile", "-Command",
                  "Get-CimInstance Win32_Process | Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Compress"]
            raw = subprocess.run(ps, capture_output=True, text=True, timeout=20,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
            rows = json.loads(raw or "[]")
            for r in rows if isinstance(rows, list) else [rows]:
                out.append(Proc(int(r["ProcessId"]), _base(r.get("Name") or ""), r.get("CommandLine") or ""))
        elif Path("/proc").is_dir():
            for d in Path("/proc").iterdir():
                if not d.name.isdigit():
                    continue
                try:
                    args = (d / "cmdline").read_bytes().split(b"\0")
                    comm = (d / "comm").read_text().strip()
                except OSError:
                    continue
                exe = _base(args[0].decode(errors="replace")) if args and args[0] else comm.lower()
                out.append(Proc(int(d.name), exe or comm.lower(), " ".join(a.decode(errors="replace") for a in args if a)))
        else:  # macOS and friends
            raw = subprocess.run(["ps", "-axo", "pid=,comm=,args="], capture_output=True, text=True, timeout=10).stdout
            for line in raw.splitlines():
                parts = line.split(None, 2)
                if len(parts) >= 2 and parts[0].isdigit():
                    out.append(Proc(int(parts[0]), _base(parts[1]), parts[2] if len(parts) > 2 else parts[1]))
    except Exception:
        return []
    me = os.getpid()
    return [p for p in out if p.pid != me]


def find(cfg, procs: list[Proc]) -> list[dict]:
    """Copies of fldigi / JS8Call that aren't HAMLET's and get in its way."""
    from .keyboard import fldigi_config_dir
    found = []
    fl = [c for c in cfg.channels if c.kind == "keyboard" and c.driver == "fldigi"]
    if fl:
        ours = [_norm(str(fldigi_config_dir(cfg, c))) for c in fl]
        for p in procs:
            if p.name == "fldigi" and not any(o in _norm(p.cmdline) for o in ours):
                ch = fl[0]
                found.append({"id": f"fldigi:{p.pid}", "program": "fldigi", "pid": p.pid, "channel": ch.key,
                              "cmdline": p.cmdline[:200],
                              "text": f"Your own fldigi is running (process {p.pid}). It competes with HAMLET's fldigi for "
                                      f"the radio, the sound card and the control port, so HAMLET's “{ch.name}” channel "
                                      "may not work, or may end up changing your fldigi's settings."})
    js = [c for c in cfg.channels if c.kind == "js8" and c.driver == "jf8call"]
    if js:
        for p in procs:
            if p.name in ("js8call", "js8call-improved"):
                ch = js[0]
                found.append({"id": f"js8call:{p.pid}", "program": "JS8Call", "pid": p.pid, "channel": ch.key,
                              "cmdline": p.cmdline[:200],
                              "text": f"JS8Call is running (process {p.pid}) while HAMLET's “{ch.name}” channel uses "
                                      "JF8Call. Both would decode and transmit on the same radio. Close JS8Call and let "
                                      "HAMLET's JF8Call take over, or switch the channel to JS8Call in Radios."})
    return found


def _ask_to_close(pid: int, force: bool) -> None:
    if IS_WINDOWS:
        cmd = ["taskkill", "/PID", str(pid)] + (["/F"] if force else [])
        subprocess.run(cmd, capture_output=True, timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    else:
        os.kill(pid, signal.SIGKILL if force else signal.SIGTERM)


def helper_name(cfg, conflict: dict) -> str:
    """HAMLET's own program that the closed one was competing with."""
    return f"fldigi-{conflict['channel']}" if conflict["program"] == "fldigi" else "jf8call"


async def close(cfg, conflict_id: str, force: bool = False, wait_s: float = 12, procs=None,
                ask=None) -> tuple[bool, str]:
    """Close one program we reported. Re-checks the pid is still that program first."""
    procs, ask = procs or (lambda: list_procs()), ask or (lambda pid, f: _ask_to_close(pid, f))
    current = {c["id"]: c for c in find(cfg, await asyncio.to_thread(procs))}
    c = current.get(conflict_id)
    if c is None:
        return True, "it's no longer running"
    name = "fldigi" if c["program"] == "fldigi" else next(
        (p.name for p in await asyncio.to_thread(procs) if p.pid == c["pid"]), "js8call")
    try:
        await asyncio.to_thread(ask, c["pid"], force)
    except ProcessLookupError:
        return True, "it had already closed"
    except PermissionError:
        return False, f"not allowed to close process {c['pid']} (it belongs to another user)"
    t = time.monotonic()
    while time.monotonic() - t < wait_s:
        await asyncio.sleep(0.5)
        if not any(p.pid == c["pid"] and p.name == name for p in await asyncio.to_thread(procs)):
            return True, f"{c['program']} closed"
    return False, (f"{c['program']} is still running: it may be asking to save something on its screen. "
                   "Close it there, or press Force close.")
