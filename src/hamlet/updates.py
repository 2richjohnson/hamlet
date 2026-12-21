"""Software updates: tell the sysop a new HAMLET is out, and upgrade safely when he asks.

Two parts:

* ``UpdateChecker`` runs inside the station. Once a day it asks PyPI for the newest version number and GitHub
  for that release's notes, and the console shows "0.4.1 available". It never installs anything: the control
  operator decides when the software that keys his transmitter changes.
* ``upgrade()`` is the ``hamlet upgrade`` command. It backs up hamlet.toml and the message store, waits until the
  station is quiet (no transmission, no one connected), installs the new version from PyPI into the same Python
  that runs HAMLET, restarts the user service, checks the console answers as the new version, and puts the old
  version back if it doesn't.

Only version numbers and release notes are fetched; nothing about the station is sent.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import __version__

PACKAGE = "hamlet-radio"
REPO = "2richjohnson/hamlet"
PYPI_JSON = f"https://pypi.org/pypi/{PACKAGE}/json"
GH_RELEASE = f"https://api.github.com/repos/{REPO}/releases/tags/v{{v}}"
RELEASES_PAGE = f"https://github.com/{REPO}/releases"
INDEX = "https://pypi.org/simple"  # straight from PyPI: piwheels and pip's cache can lag a new release
DAY, RETRY = 24 * 3600, 3600


# ------------------------------------------------------------------ versions
def vkey(v: str) -> tuple:
    """Sort key for versions like 0.4.1, 0.5.0rc1 (a pre-release sorts before its release)."""
    m = re.match(r"^\s*v?(\d+(?:\.\d+)*)(?:[.-]?(a|b|rc|dev)(\d*))?", str(v or ""))
    if not m:
        return ((0,), -1, 0)
    nums = tuple(int(x) for x in m.group(1).split("."))
    nums = nums + (0,) * (3 - len(nums))
    pre = {"dev": -4, "a": -3, "b": -2, "rc": -1}.get(m.group(2) or "", 0)
    return (nums, pre, int(m.group(3) or 0))


def newer(a: str, b: str) -> bool:
    """True if version a is newer than b."""
    return vkey(a) > vkey(b)


# ------------------------------------------------------------------ fetching
def http_json(url: str, timeout: float = 15) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": f"hamlet/{__version__}", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (fixed https URLs)
        return json.loads(r.read().decode("utf-8"))


def todo_line(notes: str) -> str:
    """The release notes' "What you need to do" section, as one short paragraph."""
    m = re.search(r"^#+\s*What you need to do\s*$(.*?)(?=^#+\s|\Z)", notes or "", re.M | re.S | re.I)
    if not m:
        return ""
    lines = [re.sub(r"^\s*[-*]\s*", "", x).strip() for x in m.group(1).strip().splitlines()]
    return " ".join(x for x in lines if x and not x.startswith("```"))


def latest_release(fetch=http_json) -> dict:
    """Newest version on PyPI, plus its GitHub release notes when they can be fetched."""
    info = fetch(PYPI_JSON)
    latest = info["info"]["version"]
    out = {"latest": latest, "released": "", "notes": "", "url": f"{RELEASES_PAGE}/tag/v{latest}", "windows": "",
           "on_pypi": sorted(info.get("releases", {}), key=vkey)}
    files = info.get("releases", {}).get(latest) or info.get("urls") or []
    if files:
        out["released"] = (files[0].get("upload_time_iso_8601") or files[0].get("upload_time") or "")[:10]
    try:
        gh = fetch(GH_RELEASE.format(v=latest))
        out["notes"] = gh.get("body") or ""
        out["url"] = gh.get("html_url") or out["url"]
        out["windows"] = next((a["browser_download_url"] for a in gh.get("assets", [])
                               if a.get("name", "").endswith("-windows-setup.exe")), "")
    except Exception:  # noqa: BLE001 (notes are a nice-to-have; the version number is what matters)
        pass
    out["todo"] = todo_line(out["notes"])
    return out


# ------------------------------------------------------------------ how this copy was installed
def install_method() -> dict:
    """How this HAMLET was installed, so the console can show the right way to upgrade it."""
    exe = Path(sys.executable)
    if getattr(sys, "frozen", False):
        return {"kind": "windows", "label": "the Windows installer", "command": "", "python": ""}
    if _editable():
        return {"kind": "dev", "label": "a source checkout (pip -e)", "command": "git pull", "python": str(exe)}
    prefix = Path(sys.prefix)
    if "pipx" in prefix.parts and "venvs" in prefix.parts:
        kind, label = "pipx", "pipx"
    elif sys.prefix != sys.base_prefix:
        kind, label = "venv", f"pip in {_tilde(prefix)}"
    else:
        kind, label = "pip", "pip"
    script = exe.parent / ("hamlet.exe" if os.name == "nt" else "hamlet")
    on_path = shutil.which("hamlet")
    cmd = "hamlet upgrade" if on_path and Path(on_path).resolve() == script.resolve() else f"{_tilde(script)} upgrade"
    return {"kind": kind, "label": label, "command": cmd, "python": str(exe), "service": service_name() or ""}


def _editable() -> bool:
    try:
        from importlib.metadata import distribution
        d = distribution(PACKAGE).read_text("direct_url.json")
        return bool(d and json.loads(d).get("dir_info", {}).get("editable"))
    except Exception:  # noqa: BLE001
        return False


def _tilde(p: Path) -> str:
    home = str(Path.home())
    s = str(p)
    return "~" + s[len(home):] if s.startswith(home + os.sep) else s


def service_name() -> str | None:
    """'hamlet' when HAMLET runs as a systemd user service here (the Pi set-up), else None."""
    if sys.platform != "linux" or not shutil.which("systemctl"):
        return None
    try:
        r = subprocess.run(["systemctl", "--user", "is-active", "hamlet"], capture_output=True, text=True, timeout=10)
        return "hamlet" if r.stdout.strip() in ("active", "activating", "reloading") else None
    except (OSError, subprocess.SubprocessError):
        return None


# ------------------------------------------------------------------ the daily check (inside the station)
@dataclass
class UpdateChecker:
    data_dir: Path
    console: dict = field(default_factory=dict)  # hamlet.toml [console]: update_check, update_skip
    fetch: Any = http_json
    now: Any = time.time
    current: str = __version__
    _last: dict = field(default_factory=dict)
    _task: Any = None

    def __post_init__(self):
        self.cache = Path(self.data_dir) / "update-check.json"
        try:
            self._last = json.loads(self.cache.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self._last = {}

    @property
    def enabled(self) -> bool:
        return bool(self.console.get("update_check", True))

    def due(self) -> bool:
        if not self.enabled:
            return False
        t = self._last.get("checked_at")
        if t is None:
            return True
        wait = DAY if self._last.get("ok") else RETRY
        return self.now() - t >= wait

    async def check(self) -> dict:
        """Ask PyPI/GitHub now. Never raises: an offline station just shows "couldn't check"."""
        try:
            r = await asyncio.to_thread(latest_release, self.fetch)
            self._last = {**r, "ok": True, "error": "", "checked_at": self.now()}
        except Exception as e:  # noqa: BLE001
            self._last = {**{k: v for k, v in self._last.items() if k not in ("ok", "error")},
                          "ok": False, "error": _why(e), "checked_at": self.now()}
        try:
            tmp = self.cache.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._last), encoding="utf-8")
            tmp.replace(self.cache)
        except OSError:
            pass
        return self.status(full=True)

    def status(self, full: bool = False) -> dict:
        L = self._last
        latest = L.get("latest") or ""
        avail = bool(latest) and newer(latest, self.current)
        skip = str(self.console.get("update_skip", "") or "")
        s = {"current": self.current, "latest": latest, "available": avail,
             "show": avail and self.enabled and not (skip and not newer(latest, skip)),
             "enabled": self.enabled, "skip": skip, "ok": L.get("ok"), "error": L.get("error", ""),
             "checked_at": L.get("checked_at"), "released": L.get("released", "")}
        if full:
            s.update(notes=L.get("notes", ""), todo=L.get("todo", ""), url=L.get("url", RELEASES_PAGE),
                     windows=L.get("windows", ""), method=install_method())
        return s

    def start(self) -> None:
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass

    async def _loop(self) -> None:
        await asyncio.sleep(60)  # let the station come up first
        while True:
            if self.due():
                await self.check()
            await asyncio.sleep(600)


def _why(e: Exception) -> str:
    s = str(getattr(e, "reason", "") or e) or type(e).__name__
    if "Name or service not known" in s or "getaddrinfo" in s or "Temporary failure" in s or "nodename" in s:
        return "no internet"
    return s[:120]


# ------------------------------------------------------------------ hamlet upgrade
class UpgradeError(RuntimeError):
    pass


def busy_reason(st: dict) -> str:
    """Why now is a bad moment to restart, from /api/state: transmitting or someone connected."""
    rig = st.get("rig") or {}
    if isinstance(rig, dict) and (rig.get("ptt") or (rig.get("state") or {}).get("ptt")):
        return "the radio is transmitting"
    ss = st.get("status") or {}
    if ss.get("sessions"):
        return f"{ss['sessions'][0].get('call', 'someone')} is connected"
    for v in (ss.get("vara") or {}).values():
        if isinstance(v, dict) and (v.get("remote") or v.get("connected")):
            return f"VARA session with {v.get('remote') or 'a station'}"
    for v in (ss.get("keyboard") or {}).values():
        if isinstance(v, dict) and v.get("tx"):
            return "fldigi is transmitting"
    return ""


def backup(data: Path, current: str, now=time.time, keep: int = 5) -> Path:
    """Copy hamlet.toml and a consistent snapshot of the message store into <data>/backups/<version>-<stamp>/."""
    stamp = time.strftime("%Y%m%d-%H%MZ", time.gmtime(now()))
    dst = data / "backups" / f"{current}-{stamp}"
    dst.mkdir(parents=True, exist_ok=True)
    for name in ("hamlet.toml", "site.txt"):
        if (data / name).exists():
            shutil.copy2(data / name, dst / name)
    db = data / "hamlet.db"
    if db.exists():
        src, out = sqlite3.connect(str(db)), sqlite3.connect(str(dst / "hamlet.db"))
        try:
            src.backup(out)
        finally:
            out.close()
            src.close()
    olds = sorted((p for p in (data / "backups").iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime)
    for p in olds[:-keep]:
        shutil.rmtree(p, ignore_errors=True)
    return dst


@dataclass
class Upgrader:
    """The steps of `hamlet upgrade`, with every outside effect swappable for tests."""
    data: Path
    out: Any = print
    ask: Any = input
    run: Any = subprocess.run
    fetch: Any = http_json
    sleep: Any = time.sleep
    now: Any = time.time
    python: str = sys.executable
    current: str = __version__
    service: str | None = None
    console: Any = None  # callable() -> /api/state dict, or None when HAMLET isn't answering
    state_file: Path | None = None  # <data>/upgrade-state.json when the console started us (it follows this)

    def mark(self, state: str, **kw) -> None:
        if self.state_file is None:
            return
        try:
            old = json.loads(self.state_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            old = {}
        new = {**old, **kw, "state": state, "at": self.now()}
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(new), encoding="utf-8")
        tmp.replace(self.state_file)

    def pip_install(self, version: str) -> None:
        cmd = [self.python, "-m", "pip", "install", "--upgrade", "--no-cache-dir", "--index-url", INDEX,
               f"{PACKAGE}=={version}"]
        last = ""
        for attempt in range(3):  # a release can take a minute or two to show up in PyPI's index
            r = self.run(cmd, capture_output=True, text=True)
            if r.returncode == 0:
                return
            last = (r.stderr or r.stdout or "").strip().splitlines()[-1:] or [""]
            last = last[0]
            if "No matching distribution" not in last or attempt == 2:
                break
            self.out(f"  PyPI doesn't list {version} yet; trying again in 60 s")
            self.sleep(60)
        raise UpgradeError(f"pip couldn't install {PACKAGE} {version}: {last}")

    def installed(self) -> str:
        r = self.run([self.python, "-c", "import hamlet; print(hamlet.__version__)"], capture_output=True, text=True)
        return (r.stdout or "").strip()

    def restart(self) -> None:
        r = self.run(["systemctl", "--user", "restart", self.service], capture_output=True, text=True)
        if r.returncode != 0:
            raise UpgradeError(f"couldn't restart the {self.service} service: {(r.stderr or '').strip()}")

    def answers_as(self, version: str, wait_s: float = 90) -> bool:
        t0 = self.now()
        while self.now() - t0 < wait_s:
            st = self.console() if self.console else None
            if st and st.get("version") == version:
                return True
            self.sleep(3)
        return False

    def wait_quiet(self, wait_s: float = 600) -> None:
        if not self.console:
            return
        t0, said = self.now(), ""
        while True:
            st = self.console()
            why = busy_reason(st) if st else ""
            if not why:
                self.out("Waiting for a quiet moment: radio idle, no one connected")
                return
            if self.now() - t0 >= wait_s:
                raise UpgradeError(f"still busy after {int(wait_s // 60)} min ({why}); nothing was changed. "
                                   "Try again later, or add --now to go ahead anyway")
            if why != said:
                self.out(f"Waiting for a quiet moment: {why} ...")
                said = why
            self.sleep(5)

    def __call__(self, to: str | None = None, yes: bool = False, check: bool = False, now: bool = False) -> int:
        self.mark("running", target=to or "", started=self.now(), current=self.current)
        try:
            rc = self._upgrade(to=to, yes=yes, check=check, now=now)
        except Exception as e:
            self.out(f"Stopped: {e}")
            self.mark("failed", rc=1, error=str(e))
            raise
        self.mark({0: "done", 2: "rolled_back"}.get(rc, "failed"), rc=rc)
        return rc

    def _upgrade(self, to: str | None = None, yes: bool = False, check: bool = False, now: bool = False) -> int:
        m = install_method()
        if m["kind"] == "windows":
            rel = latest_release(self.fetch)
            url = rel["windows"] or rel["url"]
            if not newer(rel["latest"], self.current) and not to:
                self.out(f"HAMLET {self.current} is the newest version.")
                return 0
            self.out(f"HAMLET {rel['latest']} is available. On Windows, run the new installer over this one:\n  {url}")
            if not check:
                import webbrowser
                webbrowser.open(url)
            return 0
        if m["kind"] == "dev":
            self.out("This HAMLET runs from a source checkout: update it with git pull, not hamlet upgrade.")
            return 1
        rel = latest_release(self.fetch)
        target = to or rel["latest"]
        self.out(f"HAMLET {self.current} is installed. Newest on PyPI: {rel['latest']}")
        if to and to not in rel["on_pypi"]:
            raise UpgradeError(f"{to} isn't on PyPI (versions: {', '.join(rel['on_pypi'][-6:])})")
        if not to and not newer(target, self.current):
            self.out("You're up to date.")
            return 0
        if rel.get("todo") and target == rel["latest"]:
            self.out(f"  What you need to do: {rel['todo']}")
        self.out(f"  Release notes: {rel['url']}")
        if check:
            return 0
        can_roll_back = self.current in rel["on_pypi"]
        if not can_roll_back:
            self.out(f"  Note: {self.current} isn't on PyPI, so it can't be put back automatically if {target} fails.")
        what = "Downgrade" if newer(self.current, target) else "Reinstall" if target == self.current else "Upgrade"
        restart = f" and restart the {self.service} service" if self.service else ""
        if not yes:
            try:
                a = self.ask(f"{what} {self.current} → {target}{restart}? [y/N] ")
            except EOFError:
                a = ""
            if a.strip().lower() not in ("y", "yes"):
                self.out("Nothing changed.")
                return 1
        dst = backup(self.data, self.current, now=self.now)
        self.out(f"Backed up hamlet.toml and the message store → {_tilde(dst)}")
        if self.service and not now:
            self.wait_quiet()
        self.out(f"Installing {PACKAGE} {target} from PyPI ...")
        self.pip_install(target)
        got = self.installed()
        if got != target:
            raise UpgradeError(f"pip finished but HAMLET reports {got or 'nothing'}, not {target}")
        if not self.service:
            self.out(f"Installed {target}. Restart HAMLET to use it (stop it and start it again).")
            return 0
        self.out(f"Restarting the {self.service} service ...")
        self.restart()
        if self.answers_as(target):
            self.out(f"Upgraded to {target}: the console answers as {target}.")
            self.out(f"  If anything looks wrong: {m['command'].replace(' upgrade', '')} upgrade --to {self.current}")
            return 0
        self.out(f"HAMLET {target} didn't come back within 90 s.")
        if not can_roll_back:
            raise UpgradeError(f"can't put {self.current} back automatically; your backup is in {_tilde(dst)}")
        self.out(f"Putting {self.current} back ...")
        self.pip_install(self.current)
        if (dst / "hamlet.toml").exists():
            shutil.copy2(dst / "hamlet.toml", self.data / "hamlet.toml")
        self.restart()
        ok = self.answers_as(self.current)
        self.out(f"Back on {self.current}" + (" and running." if ok else ", but the console isn't answering yet: "
                                               f"check `journalctl --user -u {self.service}`."))
        return 2


def local_console(data: Path):
    """A function returning this machine's /api/state, or None when HAMLET isn't answering."""
    def get():
        try:
            from .config import load_config
            cfg = load_config(data / "hamlet.toml")
            req = urllib.request.Request(f"http://127.0.0.1:{cfg.web_port}/api/state")
            if cfg.web_password:
                tok = base64.b64encode(f"sysop:{cfg.web_password}".encode()).decode()
                req.add_header("Authorization", f"Basic {tok}")
            with urllib.request.urlopen(req, timeout=5) as r:  # noqa: S310 (localhost)
                return json.loads(r.read().decode("utf-8"))
        except Exception:  # noqa: BLE001
            return None
    return get


def cmd_upgrade(data: Path, to: str | None, yes: bool, check: bool, now: bool, log: Path | None = None) -> int:
    svc = service_name()
    out = print
    if log is not None:  # started from the console: it shows this file as the upgrade runs
        log.parent.mkdir(parents=True, exist_ok=True)
        fh = open(log, "a", encoding="utf-8", buffering=1)  # noqa: SIM115 (open for the life of the command)

        def out(s: str) -> None:
            print(s)
            fh.write(time.strftime("%H:%M:%SZ ", time.gmtime()) + s + "\n")
    up = Upgrader(data=data, service=svc, console=local_console(data) if svc else None, out=out,
                  state_file=data / "upgrade-state.json" if log is not None else None)
    try:
        return up(to=to, yes=yes, check=check, now=now)
    except UpgradeError as e:
        print(f"hamlet upgrade: {e}", file=sys.stderr)
        return 1
    except OSError as e:
        print(f"hamlet upgrade: couldn't reach PyPI ({_why(e)}). Nothing changed.", file=sys.stderr)
        return 1


# ------------------------------------------------------------------ "Upgrade now" in the console
UNIT = "hamlet-upgrade"


def launch_from_console(data: Path, target: str, run=subprocess.run, python: str = sys.executable) -> None:
    """Start `hamlet upgrade --to TARGET -y` as its own systemd user unit.

    A child of the hamlet service would be killed when the upgrade restarts that service (KillMode=control-group),
    so the upgrade runs outside it and the console follows <data>/upgrade.log and upgrade-state.json.
    """
    log, st = data / "upgrade.log", data / "upgrade-state.json"
    log.write_text("", encoding="utf-8")
    st.write_text(json.dumps({"state": "starting", "target": target, "current": __version__, "at": time.time(),
                              "started": time.time()}), encoding="utf-8")
    cmd = ["systemd-run", "--user", "--unit", UNIT, "--collect", "--quiet",
           python, "-m", "hamlet", "upgrade", "--data", str(data), "--to", target, "-y", "--log", str(log)]
    r = run(cmd, capture_output=True, text=True, timeout=20)
    if r.returncode != 0:
        why = (r.stderr or r.stdout or "").strip().splitlines()[-1:] or ["systemd-run failed"]
        st.write_text(json.dumps({"state": "failed", "target": target, "error": why[0], "at": time.time()}), encoding="utf-8")
        raise UpgradeError(why[0])


def unit_active(run=subprocess.run) -> bool:
    try:
        r = run(["systemctl", "--user", "is-active", UNIT], capture_output=True, text=True, timeout=10)
        return r.stdout.strip() in ("active", "activating")
    except (OSError, subprocess.SubprocessError):
        return False


def progress(data: Path, run=subprocess.run, lines: int = 80) -> dict:
    """What the console shows while an upgrade it started is running (and after HAMLET comes back)."""
    try:
        st = json.loads((data / "upgrade-state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"state": "none", "log": []}
    try:
        log = (data / "upgrade.log").read_text(encoding="utf-8").splitlines()[-lines:]
    except OSError:
        log = []
    if st.get("state") in ("starting", "running") and not unit_active(run) and time.time() - st.get("at", 0) > 30:
        st["state"] = "failed"  # the unit is gone without a result
        st.setdefault("error", "the upgrade stopped without finishing; see journalctl --user -u hamlet-upgrade")
    return {**st, "log": log}
