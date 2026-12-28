"""Built-in process supervisor: HAMLET starts, watches and restarts its helper programs itself.

Used where there's no systemd (Windows, macOS) or when [system] manage = "supervisor".
Which programs run comes from configuration:
  - direwolf  when there are radio channels    (path from [programs] direwolf, or found automatically)
  - rigctld   when [rig] has model + device
  - jf8call   when a js8 channel uses driver = "jf8call" and the program is found
  - fldigi    one per keyboard channel (driver = "fldigi"), on an invisible display where there's xvfb-run
  - anything listed as [programs.<name>] with path (and optional args): your own helpers
"""
from __future__ import annotations

import asyncio
import contextlib
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from .config import Config
from .hostos import IS_WINDOWS, find_program


@dataclass
class Program:
    name: str
    cmd: list[str]
    cwd: str | None = None
    proc: object = None
    task: object = None
    started: float = 0.0
    restarts: int = 0
    last_exit: int | None = None
    log: list[str] = field(default_factory=list)  # last lines of output, for the console

    def status(self) -> dict:
        running = self.proc is not None and self.proc.returncode is None
        return {"name": self.name, "running": running, "since": self.started if running else None,
                "restarts": self.restarts, "last_exit": self.last_exit, "cmd": self.cmd, "log": self.log[-20:]}


def xara_ptt(ptt: str) -> str | None:
    """A channel's PTT (Direwolf style) as XARA's --ptt: 'RIG 2 host:port' -> rigctld:host:port,
    '<dev> RTS' -> rts:<dev>, '<dev> DTR' -> dtr:<dev>. XARA's own forms pass through. None = no PTT."""
    p = (ptt or "").strip()
    if not p:
        return None
    if re.match(r"^(rigctld|rts:|dtr:|cm108:|vox$|trusdx)", p):
        return p
    m = re.match(r"^RIG\s+\d+\s+(\S+?)(?::(\d+))?$", p, re.I)
    if m:
        host = "127.0.0.1" if m[1].lower() == "localhost" else m[1]  # rigctld listens on IPv4; localhost may be ::1
        return f"rigctld:{host}:{m[2] or 4532}"
    m = re.match(r"^(\S+)\s+(-?)(RTS|DTR)\b", p, re.I)
    if m and not m[2]:
        return f"{m[3].lower()}:{m[1]}"
    raise ValueError(f"PTT '{p}' can't be used for XARA: use 'RIG 2 localhost:4532' (rigctld), '<port> RTS', or "
                     "XARA's own form (rts:DEV, dtr:DEV, cm108:DEV, rigctld:HOST:PORT)")


def xara_args(cfg: Config, ch) -> list[str]:
    """XARA's command line for a vara channel, from its configuration."""
    from .audio_share import device_for, shared
    from .hostos import is_alsa_name
    kp = ch.kiss_port or (ch.api_port or 8300) - 200  # VarAC beacons go out as KISS broadcasts
    args = ["--call", ch.call, "--addr", "127.0.0.1", "--port", str(ch.api_port or 8300), "--kiss-port", str(kp)]
    args += ["--hf", str(ch.bw)] if ch.band == "hf" else ["--fm", "narrow"]
    if ch.audio:
        dev = device_for(ch) if (shared(cfg) and is_alsa_name(ch.audio)) else ch.audio
        if is_alsa_name(ch.audio):
            args += ["--audio", "alsa"]
        args += ["--capture", dev, "--playback", dev]
    ptt = xara_ptt(ch.ptt)
    if ptt and not ch.receive_only and not cfg.listen_only:
        args += ["--radio", "--ptt", ptt]
    return args


def programs_for(cfg: Config) -> list[Program]:
    """The helper programs this station needs, built from its configuration."""
    pcfg = cfg.programs or {}
    extra = [Path(p) for p in (cfg.system.get("programs_dir"),) if p]

    def path_of(name: str) -> str | None:
        v = pcfg.get(name)
        p = (v.get("path") if isinstance(v, dict) else v) or None
        return p or find_program(name, extra)

    out: list[Program] = []
    if any(c.kind in ("aprs", "packet") for c in cfg.channels):
        exe = path_of("direwolf")
        if exe:
            for d in cfg.dw_instances():  # one Direwolf, or one per radio
                out.append(Program(d.unit, [exe, "-t", "0", "-c", str(d.conf)], cwd=str(d.conf.parent)))
    r = cfg.rig
    if r.get("model") and r.get("device"):
        exe = path_of("rigctld")
        if exe:
            cmd = [exe, "-m", str(int(r["model"])), "-r", str(r["device"]), "-s", str(int(r.get("baud", 38400))),
                   "-T", "127.0.0.1", "-t", str(int(r.get("port", 4532)))]
            if r.get("options"):
                cmd += ["-C", str(r["options"])]
            out.append(Program("rigctld", cmd))
    local = [c for c in cfg.channels if not c.remote]  # remote modes' programs run on their own computer
    if any(c.kind == "js8" and c.driver == "jf8call" for c in local):
        exe = path_of("jf8call")
        if exe:
            out.append(Program("jf8call", [exe, "--headless"]))
    for ch in local:
        if ch.kind == "vara" and ch.driver == "xara":
            exe = path_of("xara")
            if exe:
                out.append(Program(f"xara-{ch.key}", [exe, *xara_args(cfg, ch)]))
    for ch in local:
        if ch.kind == "keyboard" and ch.driver == "fldigi":
            exe = path_of("fldigi")
            if exe:
                from .keyboard import fldigi_cmd, fldigi_config_dir, fldigi_device, merge_fldigi_defaults
                d = fldigi_config_dir(cfg, ch)
                with contextlib.suppress(OSError):  # its settings: our call, sound device, no first-run wizard
                    d.mkdir(parents=True, exist_ok=True)
                    f = d / "fldigi_def.xml"
                    f.write_text(merge_fldigi_defaults(f.read_text() if f.exists() else "", ch.call,
                                                       fldigi_device(cfg, ch), rsid=ch.rsid))
                xvfb = None if IS_WINDOWS else find_program("xvfb-run", extra)
                out.append(Program(f"fldigi-{ch.key}", fldigi_cmd(cfg, ch, exe, xvfb)))
    known = {p.name for p in out}
    for name, v in pcfg.items():  # your own helpers: [programs.<name>] path = "...", args = [...]
        if isinstance(v, dict) and name not in known and v.get("path") and v.get("start", True):
            out.append(Program(name, [v["path"], *map(str, v.get("args", []))], cwd=v.get("cwd")))
    return out


class Supervisor:
    def __init__(self, programs: list[Program], bus=None, backoff=(2, 5, 15, 30, 60)):
        self.programs = {p.name: p for p in programs}
        self.bus, self.backoff = bus, backoff
        self._stopping = False

    async def _run(self, p: Program) -> None:
        delay_i = 0
        while not self._stopping:
            flags = subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0
            try:
                p.proc = await asyncio.create_subprocess_exec(
                    *p.cmd, cwd=p.cwd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
                    stdin=asyncio.subprocess.DEVNULL, creationflags=flags)
            except OSError as e:
                p.last_exit = -1
                self._note(p, f"could not start: {e}")
                await asyncio.sleep(self.backoff[-1])
                continue
            p.started = time.time()
            self._event(p, "started")
            while line := await p.proc.stdout.readline():
                self._note(p, line.decode(errors="replace").rstrip())
            p.last_exit = await p.proc.wait()
            if self._stopping:
                break
            ran = time.time() - p.started
            delay_i = 0 if ran > 60 else min(delay_i + 1, len(self.backoff) - 1)
            p.restarts += 1
            self._event(p, f"exited ({p.last_exit}); restarting in {self.backoff[delay_i]} s")
            await asyncio.sleep(self.backoff[delay_i])

    def _note(self, p: Program, line: str) -> None:
        p.log.append(line)
        del p.log[:-200]

    def _event(self, p: Program, what: str) -> None:
        if self.bus:
            self.bus.publish("program", name=p.name, text=f"{p.name} {what}")

    def start(self) -> None:
        self._stopping = False
        for p in self.programs.values():
            p.task = asyncio.create_task(self._run(p))

    async def stop(self, name: str | None = None) -> None:
        targets = [self.programs[name]] if name else list(self.programs.values())
        if name is None:
            self._stopping = True
        for p in targets:
            if p.task:
                p.task.cancel()
            if p.proc is not None and p.proc.returncode is None:
                with contextlib.suppress(ProcessLookupError):
                    p.proc.terminate()
                try:
                    await asyncio.wait_for(p.proc.wait(), 5)
                except asyncio.TimeoutError:
                    with contextlib.suppress(ProcessLookupError):
                        p.proc.kill()
            if p.task:
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await p.task
            p.task = None

    async def restart(self, name: str) -> None:
        p = self.programs[name]
        await self.stop(name)
        p.task = asyncio.create_task(self._run(p))

    def running(self, name: str) -> bool:
        p = self.programs.get(name)
        return bool(p and p.proc is not None and p.proc.returncode is None)

    def status(self) -> list[dict]:
        return [p.status() for p in self.programs.values()]
