"""JF8Call (headless JS8) for stations without a screen: build it on this computer from known-good sources, write its
settings and its user service.

JF8Call (N0GQ, GPL-3.0) has no ready-made downloads, so `hamlet install jf8call` (or the console's Install button)
clones the two repositories at the commits HAMLET was tested with and builds them. That takes a few minutes on a
Pi 4. The build needs system packages, which need sudo: the console can't install those, so it shows the one command
to run over SSH.

HAMLET writes only its own keys into ~/.jf8call/settings.json (callsign, grid, sound card, radio through rigctld,
heartbeats off) and keeps everything else JF8Call saved there.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

# Tested together on a Pi 4 (Debian 13 trixie, arm64). Bump both only after a real decode/transmit check.
PINS = [
    ("gfsk8-modem-clean", "https://github.com/jfrancis42/gfsk8-modem-clean", "bd6457e0bd4c3a10e74d1c1aaa5e86f67565168a"),
    ("jf8call", "https://github.com/jfrancis42/jf8call", "9f47f0477fad92454cdc55f626ca6dc16560ef9d"),
]
VERSION = "0.6.6-ALPHA"
# Fixes the pinned sources need to build on Qt 6.8 (Debian 13): (repo, file, line to add at the top if missing)
PATCHES = [("jf8call", "src/mainwindow.cpp", "#include <QJsonDocument>")]
APT = ["git", "cmake", "ninja-build", "g++", "qt6-base-dev", "qt6-websockets-dev", "libhamlib-dev", "portaudio19-dev"]
UNIT = "jf8call"


def settings_path(home: Path | None = None) -> Path:
    return (home or Path.home()) / ".jf8call" / "settings.json"


def find(cfg=None) -> str | None:
    """Where JF8Call is: [programs] jf8call, then PATH, ~/.local/bin, ~/bin."""
    p = (getattr(cfg, "programs", None) or {}).get("jf8call") if cfg is not None else None
    p = p.get("path") if isinstance(p, dict) else p
    for c in [p, shutil.which("jf8call"), str(Path.home() / ".local/bin/jf8call"), str(Path.home() / "bin/jf8call")]:
        if c and os.path.isfile(os.path.expanduser(c)) and os.access(os.path.expanduser(c), os.X_OK):
            return os.path.expanduser(c)
    return None


def missing_packages(run=subprocess.run) -> list[str]:
    if shutil.which("dpkg-query") is None:
        return []  # not Debian: we can't tell; the build will say what's missing
    out = []
    for pkg in APT:
        r = run(["dpkg-query", "-W", "-f=${Status}", pkg], capture_output=True, text=True)
        if r.returncode != 0 or "install ok installed" not in (r.stdout or ""):
            out.append(pkg)
    return out


def sudo_command(pkgs: list[str]) -> str:
    return "sudo apt install -y " + " ".join(pkgs) if pkgs else ""


def merge_settings(existing: str, cfg, ch, audio: str) -> str:
    """HAMLET's keys in JF8Call's settings.json; everything else JF8Call saved is kept."""
    try:
        d = json.loads(existing) if existing.strip() else {}
    except ValueError:
        d = {}
    may_tx = not (cfg.listen_only or ch.receive_only)
    d.update({"callsign": cfg.call, "grid": (cfg.grid or "")[:4], "heartbeatEnabled": False, "autoReply": True,
              "txEnabled": may_tx, "pskReporterEnabled": d.get("pskReporterEnabled", False)})
    if audio:
        d.update({"audioInputName": audio, "audioOutputName": audio})
    if cfg.rig:  # key and tune through HAMLET's rigctld (Hamlib model 2 = NET rigctl), shared with Direwolf/XARA
        d.update({"rigModel": 2, "rigPort": f"127.0.0.1:{int(cfg.rig.get('port', 4532))}", "pttType": 1})
    return json.dumps(d, indent=4, sort_keys=True) + "\n"


def unit_text(exe: str) -> str:
    home = str(Path.home())
    exe = "%h" + exe[len(home):] if exe.startswith(home + "/") else exe
    return f"""[Unit]
Description=JF8Call headless (JS8) for HAMLET
After=sound.target rigctld.service

[Service]
Environment=QT_QPA_PLATFORM=offscreen
ExecStart={exe} --headless
Restart=always
RestartSec=5
TimeoutStopSec=5

[Install]
WantedBy=default.target
"""


# ------------------------------------------------------------------ the build
class InstallError(RuntimeError):
    pass


def state_file(data: Path) -> Path:
    return data / "jf8call-install.json"


def progress(data: Path) -> dict:
    try:
        return json.loads(state_file(data).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"state": "idle"}


def install(data: Path, dest: Path | None = None, run=subprocess.run, log=print, jobs: int = 3) -> str:
    """Clone the pinned sources, build, copy the program to ~/.local/bin/jf8call. Returns its path."""
    data = Path(data)
    src = data / "build" / "jf8call-src"
    dest = dest or Path.home() / ".local/bin/jf8call"
    t0 = time.time()

    def mark(state, step="", **kw):
        st = {"state": state, "step": step, "started": t0, "updated": time.time(), "version": VERSION, **kw}
        state_file(data).parent.mkdir(parents=True, exist_ok=True)
        state_file(data).write_text(json.dumps(st), encoding="utf-8")
        log(f"[{state}] {step}")

    def sh(cmd, cwd=None, step=""):
        r = run(cmd, cwd=cwd, capture_output=True, text=True)
        if r.returncode != 0:
            tail = "\n".join(((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-12:])
            raise InstallError(f"{step or cmd[0]} failed:\n{tail}")
        return r

    try:
        from .helpers import BUILD_NEED_MB, space_problem
        why = space_problem(data, BUILD_NEED_MB, "building JF8Call")
        if why:
            raise InstallError(why)
        miss = missing_packages(run)
        if miss:
            raise InstallError("system packages missing; run this once, then try again:\n  " + sudo_command(miss))
        src.mkdir(parents=True, exist_ok=True)
        for name, url, sha in PINS:
            mark("running", f"getting {name}")
            d = src / name
            if not (d / ".git").is_dir():
                sh(["git", "clone", "-q", url, str(d)], step=f"downloading {name}")
            else:
                sh(["git", "-C", str(d), "fetch", "-q", "origin"], step=f"updating {name}")
            sh(["git", "-C", str(d), "checkout", "-q", "--force", sha], step=f"checking out {name} {sha[:7]}")
            for repo, rel, line in PATCHES:
                f = d / rel
                if repo == name and f.is_file():
                    text = f.read_text(encoding="utf-8")
                    if line not in text:  # after the SPDX line, like the copy W4ERJ's station runs
                        first, _, rest = text.partition("\n")
                        f.write_text(first + "\n" + line + "\n" + rest, encoding="utf-8")
        nice = ["nice", "-n", "19"] if shutil.which("nice") else []
        g = src / "gfsk8-modem-clean"
        mark("running", "building the JS8 modem library (about 2 minutes on a Pi 4)")
        sh(nice + ["cmake", "-S", str(g), "-B", str(g / "build"), "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release"], step="configuring gfsk8")
        sh(nice + ["cmake", "--build", str(g / "build"), "-j", str(jobs)], step="building gfsk8")
        j = src / "jf8call"
        mark("running", "building JF8Call (about 4 minutes on a Pi 4)")
        none = str(src / "none")
        sh(nice + ["cmake", "-S", str(j), "-B", str(j / "build"), "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
                   f"-DGFSK8MODEM_DIR={g}", f"-DOLIVIA_MODEM_DIR={none}", f"-DPSK_MODEM_DIR={none}"], step="configuring JF8Call")
        sh(nice + ["cmake", "--build", str(j / "build"), "-j", str(jobs)], step="building JF8Call")
        built = j / "build" / "jf8call"
        if not built.is_file():
            raise InstallError("the build finished but jf8call wasn't made")
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".new")
        shutil.copy2(built, tmp)
        tmp.chmod(0o755)
        tmp.replace(dest)
        mark("done", f"JF8Call {VERSION} installed in {round(time.time() - t0)} s", path=str(dest))
        return str(dest)
    except InstallError as e:
        mark("failed", str(e))
        raise


def start_background(data: Path, run=subprocess.run) -> dict:
    """Run the build as its own user unit, so it isn't cut off if HAMLET restarts meanwhile."""
    if not shutil.which("systemd-run"):
        raise InstallError("systemd-run not found: run `hamlet install jf8call` in a terminal instead")
    st = progress(data)
    if st.get("state") == "running" and time.time() - st.get("updated", 0) < 1200:
        return st
    log = Path(data) / "jf8call-install.log"
    cmd = ["systemd-run", "--user", "--unit", "hamlet-install-jf8call", "--collect", "--same-dir",
           sys.executable, "-m", "hamlet", "install", "jf8call", "--data", str(data), "--log", str(log)]
    r = run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise InstallError(f"couldn't start the build: {(r.stderr or r.stdout).strip()[:300]}")
    state_file(data).write_text(json.dumps({"state": "running", "step": "starting", "started": time.time(),
                                            "updated": time.time(), "version": VERSION}), encoding="utf-8")
    return progress(data)
