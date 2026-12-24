"""The package helper: lets the console install the system packages HAMLET's helper programs need, with a button.

apt needs root, and HAMLET never asks for or handles your password. Instead, once, at a terminal:

    hamlet setup packages

puts a small root-owned script at /usr/local/sbin/hamlet-pkg and one sudoers line that lets your user run that script,
and only that script, without a password. The script takes only a bundle name (jf8call, jf8call-build, xara, fldigi)
and installs that bundle's fixed list of Debian packages; it accepts nothing else, so it can't be used to run other
commands as root. `hamlet setup packages --remove` takes both away again.

Without the helper the console shows the `sudo apt install ...` command to run over SSH, as before.
"""
from __future__ import annotations

import getpass
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .helpers import JF8CALL_RUNTIME, XARA_RUNTIME

HELPER = "/usr/local/sbin/hamlet-pkg"
SUDOERS = "/etc/sudoers.d/hamlet-pkg"
VERSION = 1  # bump when BUNDLES change, so the console can say "run hamlet setup packages again"

BUNDLES: dict[str, tuple[str, ...]] = {
    "jf8call": JF8CALL_RUNTIME,  # run the ready-made JF8Call
    "jf8call-build": ("git", "cmake", "ninja-build", "g++", "qt6-base-dev", "qt6-websockets-dev", "libhamlib-dev",
                      "portaudio19-dev"),  # build JF8Call from source (no ready-made copy for this computer)
    "xara": XARA_RUNTIME,
    "fldigi": ("fldigi", "xvfb"),  # HAMLET runs fldigi on an invisible display
}
DESCRIBE = {"jf8call": "JF8Call's libraries", "jf8call-build": "the packages for building JF8Call",
            "xara": "XARA's sound library", "fldigi": "fldigi and an invisible display for it"}


def script_text() -> str:
    cases = "\n".join(f'  {b}) PKGS="{" ".join(p)}" ;;' for b, p in BUNDLES.items())
    names = "|".join(BUNDLES)
    return f"""#!/bin/sh
# HAMLET package helper v{VERSION}: installs one of a few FIXED package bundles for HAMLET's helper programs.
# Written by `hamlet setup packages`; removed by `hamlet setup packages --remove`. It takes only a bundle name.
set -eu
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export DEBIAN_FRONTEND=noninteractive
case "${{1:-}}" in
  --check) echo "hamlet-pkg {VERSION}"; exit 0 ;;
{cases}
  *) echo "usage: hamlet-pkg --check|{names}" >&2; exit 2 ;;
esac
[ $# -eq 1 ] || {{ echo "hamlet-pkg: one bundle name only" >&2; exit 2; }}
echo "Installing: $PKGS"
apt-get update -q || echo "apt-get update failed; trying with the package lists already here"
apt-get install -y -q $PKGS
echo "hamlet-pkg: done"
"""


def sudoers_text(user: str) -> str:
    if not user or any(c in user for c in " \t\n,:=\\#!()") or user == "root":
        raise ValueError(f"not a usable user name for sudoers: {user!r}")
    return (f"# HAMLET: let {user} run the package helper (fixed bundles only) without a password.\n"
            f"# Remove with: hamlet setup packages --remove\n"
            f"{user} ALL=(root) NOPASSWD: {HELPER}\n")


def sudo_command(pkgs) -> str:
    return "sudo apt install -y " + " ".join(pkgs) if pkgs else ""


# ------------------------------------------------------------------ is it there?
def available(run=subprocess.run) -> dict:
    """{'ok': bool, 'version': int, 'why': str}: can the console install packages by itself?"""
    if sys.platform != "linux":
        return {"ok": False, "version": 0, "why": "not Linux"}
    if not os.path.isfile(HELPER):
        return {"ok": False, "version": 0, "why": "not set up (hamlet setup packages)"}
    try:
        r = run(["sudo", "-n", HELPER, "--check"], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError) as e:
        return {"ok": False, "version": 0, "why": f"sudo: {e}"}
    if r.returncode != 0:
        return {"ok": False, "version": 0, "why": "sudo won't run it without a password (hamlet setup packages)"}
    try:
        v = int((r.stdout or "").split()[-1])
    except (ValueError, IndexError):
        v = 0
    if v < VERSION:
        return {"ok": False, "version": v, "why": "it's an older version: run hamlet setup packages again"}
    return {"ok": True, "version": v, "why": ""}


# ------------------------------------------------------------------ one-time setup at a terminal
def setup(remove: bool = False, run=subprocess.run, out=print, user: str | None = None) -> int:
    """`hamlet setup packages`: install (or --remove) the helper and its sudoers line. Asks for the password via sudo."""
    if sys.platform != "linux" or not shutil.which("sudo"):
        out("This is for Linux computers with sudo (like a Raspberry Pi).")
        return 1
    if os.geteuid() == 0:
        out("Run this as your normal user (not with sudo): it asks for your password itself.")
        return 1
    if remove:
        r = run(["sudo", "rm", "-f", SUDOERS, HELPER])
        out("Package helper removed." if r.returncode == 0 else "Couldn't remove it (see above).")
        return r.returncode
    user = user or getpass.getuser()
    with tempfile.TemporaryDirectory() as d:
        s, u = Path(d) / "hamlet-pkg", Path(d) / "sudoers"
        s.write_text(script_text(), encoding="utf-8")
        u.write_text(sudoers_text(user), encoding="utf-8")
        out(f"This lets HAMLET install these package bundles from the console: {', '.join(BUNDLES)}.")
        out("sudo will ask for your password once.")
        steps = [["sudo", "visudo", "-c", "-q", "-f", str(u)],
                 ["sudo", "install", "-o", "root", "-g", "root", "-m", "0755", str(s), HELPER],
                 ["sudo", "install", "-o", "root", "-g", "root", "-m", "0440", str(u), SUDOERS]]
        for cmd in steps:
            r = run(cmd)
            if r.returncode != 0:
                out(f"Stopped: {' '.join(cmd[1:3])} failed; nothing more was changed.")
                return 1
    a = available(run)
    out("Done: the console's Install buttons can now add the packages they need." if a["ok"]
        else f"Installed, but the check failed: {a['why']}")
    return 0 if a["ok"] else 1


# ------------------------------------------------------------------ from the console
def state_file(data: Path, bundle: str) -> Path:
    return Path(data) / f"packages-{bundle}.json"


def progress(data: Path, bundle: str) -> dict:
    try:
        return json.loads(state_file(data, bundle).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"state": "idle"}


def start_background(data: Path, bundle: str, run=subprocess.run) -> dict:
    """Install a bundle through the helper, as its own user unit (apt can take minutes)."""
    if bundle not in BUNDLES:
        raise ValueError(f"unknown bundle {bundle!r}")
    st = progress(data, bundle)
    if st.get("state") == "running" and time.time() - st.get("updated", 0) < 1800:
        return st
    cmd = ["systemd-run", "--user", "--unit", f"hamlet-packages-{bundle}", "--collect", "--same-dir",
           sys.executable, "-m", "hamlet", "install-packages", bundle, "--data", str(data)]
    r = run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"couldn't start the package install: {(r.stderr or r.stdout).strip()[:300]}")
    _mark(data, bundle, "running", f"installing {DESCRIBE[bundle]}")
    return progress(data, bundle)


def _mark(data: Path, bundle: str, state: str, step: str) -> None:
    f = state_file(data, bundle)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"state": state, "step": step, "updated": time.time()}), encoding="utf-8")


def run_bundle(data: Path, bundle: str, run=subprocess.run) -> int:
    """What the background unit runs: the helper, its output to packages-BUNDLE.log, the result to the state file."""
    if bundle not in BUNDLES:
        raise ValueError(f"unknown bundle {bundle!r}")
    log = Path(data) / f"packages-{bundle}.log"
    _mark(data, bundle, "running", f"installing {DESCRIBE[bundle]}")
    with open(log, "a", encoding="utf-8") as out:
        out.write(f"--- {time.strftime('%Y-%m-%d %H:%M:%S')} {HELPER} {bundle}\n")
        out.flush()
        r = run(["sudo", "-n", HELPER, bundle], stdout=out, stderr=subprocess.STDOUT)
    if r.returncode == 0:
        _mark(data, bundle, "done", f"{DESCRIBE[bundle]} installed")
    else:
        tail = log_tail(data, bundle, 3)
        _mark(data, bundle, "failed", "apt stopped: " + (" / ".join(tail) or f"exit {r.returncode}"))
    return r.returncode


def log_tail(data: Path, bundle: str, lines: int = 12) -> list[str]:
    try:
        return (Path(data) / f"packages-{bundle}.log").read_text(errors="replace").splitlines()[-lines:]
    except OSError:
        return []
