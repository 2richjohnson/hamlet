"""Helper programs without compiling: ready-made JF8Call and XARA, the system packages they need, free-space checks.

HAMLET publishes ready-made copies of the helper programs it runs on a Raspberry Pi (JF8Call for JS8, XARA for VARA
HF) in a GitHub release of its own repository, built from the same pinned sources HAMLET tests with. Installing one is
a download of a few megabytes, checked against the SHA-256 written here, instead of a build that needs a gigabyte of
build packages and many minutes. Other computers (or a Pi on another OS release) still build JF8Call from source.

The programs need some system libraries. Those come from apt, which needs root: see pkghelper.py for the one-time
setup that lets the console install them with a button, and for the command shown when that setup wasn't done.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import time
from dataclasses import dataclass, field
from pathlib import Path

RELEASE = "https://github.com/2richjohnson/hamlet/releases/download/helpers-1"
MB = 1024 * 1024
BUILD_NEED_MB = 1500  # building JF8Call: build packages (~700 MB installed) + sources and build tree + headroom


@dataclass(frozen=True)
class Prebuilt:
    name: str          # program: jf8call, xara
    version: str
    platform: str      # platform_tag() it runs on
    file: str          # asset in the release
    sha256: str
    size: int          # bytes of the download
    member: str        # the program inside the archive
    runtime: tuple = field(default=())  # Debian packages it needs at run time
    licence: str = ""

    @property
    def url(self) -> str:
        return f"{RELEASE}/{self.file}"

    @property
    def need_mb(self) -> int:  # the download, the unpacked program, and room to spare
        return int(self.size * 4 / MB) + 50


JF8CALL_RUNTIME = ("libqt6core6t64", "libqt6gui6", "libqt6widgets6", "libqt6network6", "libqt6websockets6",
                   "libqt6sql6", "libqt6dbus6", "libportaudio2", "libhamlib4t64")
XARA_RUNTIME = ("libasound2t64",)

CATALOG: dict[str, list[Prebuilt]] = {
    "jf8call": [Prebuilt("jf8call", "0.6.6-ALPHA", "debian13-arm64", "jf8call-0.6.6-ALPHA-debian13-arm64.tar.gz",
                         "64bb9b74250e428b94453753c794a6d339902f41d6054433b6d4ca0aa4fca08e", 7247216,
                         "jf8call/jf8call", JF8CALL_RUNTIME, "GPL-3.0-or-later (source in the same release)")],
    "xara": [Prebuilt("xara", "0.1.2", "debian13-arm64", "xara-0.1.2-debian13-arm64.tar.gz",
                      "91c258737c5007891d331d720b08d29731ab92683b0e90b2c952c177ed900e9d", 1747213,
                      "xara/xara", XARA_RUNTIME, "MIT")],
}
DEST = {"jf8call": ".local/bin/jf8call", "xara": "bin/xara"}  # where HAMLET looks first (see find())


class HelperError(RuntimeError):
    pass


# ------------------------------------------------------------------ this computer
def platform_tag(os_release: Path = Path("/etc/os-release"), machine: str | None = None) -> str | None:
    """'debian13-arm64' on Raspberry Pi OS / Debian 13 on a 64-bit Pi; None where there's no ready-made copy."""
    if sys.platform != "linux" and machine is None:
        return None
    try:
        kv = dict(line.split("=", 1) for line in os_release.read_text().splitlines() if "=" in line)
    except OSError:
        return None
    kv = {k: v.strip().strip('"') for k, v in kv.items()}
    debian = kv.get("ID") in ("debian", "raspbian") or "debian" in kv.get("ID_LIKE", "").split()
    if kv.get("ID") == "ubuntu":
        debian = False  # different library names and versions
    arch = {"aarch64": "arm64", "arm64": "arm64", "x86_64": "amd64", "amd64": "amd64"}.get(
        (machine or platform.machine()).lower())
    if not debian or not arch or not kv.get("VERSION_ID"):
        return None
    return f"debian{kv['VERSION_ID'].split('.')[0]}-{arch}"


def prebuilt(name: str, tag: str | None = None) -> Prebuilt | None:
    tag = platform_tag() if tag is None else tag
    return next((p for p in CATALOG.get(name, []) if p.platform == tag), None)


def free_mb(path: Path) -> int:
    """Free space where `path` is (or would be), in MB."""
    p = Path(path).expanduser()
    while not p.exists() and p != p.parent:
        p = p.parent
    return int(shutil.disk_usage(p).free / MB)


def space_problem(path: Path, need_mb: int, what: str) -> str:
    """'' if there's room, else what to tell the ham."""
    have = free_mb(path)
    if have >= need_mb:
        return ""
    return (f"Not enough free space for {what}: it needs about {need_mb} MB and this computer has {have} MB free. "
            "Free some space (sudo apt clean; remove old files), or use a bigger card: 32 GB or more is recommended.")


def missing_packages(pkgs, run=subprocess.run) -> list[str]:
    if shutil.which("dpkg-query") is None:
        return []  # not Debian: we can't tell
    out = []
    for pkg in pkgs:
        r = run(["dpkg-query", "-W", "-f=${Status}", pkg], capture_output=True, text=True)
        if r.returncode != 0 or "install ok installed" not in (r.stdout or ""):
            out.append(pkg)
    return out


def missing_libs(exe: str, run=subprocess.run) -> list[str]:
    """Shared libraries the program can't find (ldd 'not found')."""
    try:
        r = run(["ldd", exe], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return []
    return [ln.split()[0] for ln in (r.stdout or "").splitlines() if "not found" in ln]


def find(name: str, cfg=None) -> str | None:
    """Where the program is: [programs] in hamlet.toml, then PATH, ~/.local/bin, ~/bin."""
    p = (getattr(cfg, "programs", None) or {}).get(name) if cfg is not None else None
    p = p.get("path") if isinstance(p, dict) else p
    home = Path.home()
    for c in [p, shutil.which(name), str(home / ".local/bin" / name), str(home / "bin" / name)]:
        if c and os.path.isfile(os.path.expanduser(c)) and os.access(os.path.expanduser(c), os.X_OK):
            return os.path.expanduser(c)
    return None


# ------------------------------------------------------------------ progress (the console follows this file)
def state_file(data: Path, name: str) -> Path:
    return Path(data) / f"{name}-install.json"


def progress(data: Path, name: str) -> dict:
    try:
        return json.loads(state_file(data, name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"state": "idle"}


def _marker(data: Path, name: str, version: str, log=print):
    t0 = time.time()

    def mark(state, step="", **kw):
        st = {"state": state, "step": step, "started": t0, "updated": time.time(), "version": version, **kw}
        f = state_file(data, name)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(st), encoding="utf-8")
        log(f"[{state}] {step}")
    return mark


# ------------------------------------------------------------------ download and install
def _urlopen(url: str):
    import urllib.request
    from . import __version__
    req = urllib.request.Request(url, headers={"User-Agent": f"HAMLET/{__version__}"})
    return urllib.request.urlopen(req, timeout=60)


def install_prebuilt(p: Prebuilt, data: Path, dest: Path | None = None, fetch=_urlopen, log=print,
                     run=subprocess.run) -> str:
    """Download the ready-made program, check its SHA-256, put it in place. Returns its path."""
    data = Path(data)
    dest = Path(dest) if dest else Path.home() / DEST[p.name]
    mark = _marker(data, p.name, p.version, log)
    work = data / "build"
    part = work / (p.file + ".part")
    try:
        why = space_problem(dest.parent, p.need_mb, f"{p.name} {p.version}")
        if why:
            raise HelperError(why)
        work.mkdir(parents=True, exist_ok=True)
        mark("running", f"downloading {p.name} {p.version} ({p.size / MB:.1f} MB)")
        h, got = hashlib.sha256(), 0
        try:
            with fetch(p.url) as r, open(part, "wb") as f:
                while chunk := r.read(256 * 1024):
                    f.write(chunk)
                    h.update(chunk)
                    got += len(chunk)
        except OSError as e:
            raise HelperError(f"couldn't download {p.url}: {e}") from e
        if h.hexdigest() != p.sha256:
            raise HelperError(f"the download doesn't match the expected SHA-256 ({got} bytes): nothing was installed")
        mark("running", "unpacking")
        with tarfile.open(part, "r:gz") as tf:
            m = tf.getmember(p.member)
            if not m.isfile():
                raise HelperError(f"{p.member} isn't in the download")
            src = tf.extractfile(m)
            if src is None:
                raise HelperError(f"{p.member} isn't in the download")
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_name(dest.name + ".new")
            with open(tmp, "wb") as out:
                shutil.copyfileobj(src, out)
            tmp.chmod(0o755)
            tmp.replace(dest)
        part.unlink(missing_ok=True)
        libs = missing_libs(str(dest), run)
        need = missing_packages(p.runtime, run)
        extra = (f" It still needs system packages: {' '.join(need)}" if need
                 else f" It can't find: {' '.join(libs)}" if libs else "")
        mark("done", f"{p.name} {p.version} installed{'.' if not extra else '.' + extra}", path=str(dest),
             missing=need)
        return str(dest)
    except (HelperError, tarfile.TarError, KeyError) as e:
        part.unlink(missing_ok=True)
        mark("failed", str(e) if isinstance(e, HelperError) else f"the download is damaged: {e}")
        raise HelperError(str(e)) from e


def start_background(data: Path, name: str, run=subprocess.run) -> dict:
    """Run `hamlet install NAME` as its own user unit, so it isn't cut off if HAMLET restarts meanwhile."""
    if not shutil.which("systemd-run"):
        raise HelperError(f"systemd-run not found: run `hamlet install {name}` in a terminal instead")
    st = progress(data, name)
    if st.get("state") == "running" and time.time() - st.get("updated", 0) < 1200:
        return st
    log = Path(data) / f"{name}-install.log"
    cmd = ["systemd-run", "--user", "--unit", f"hamlet-install-{name}", "--collect", "--same-dir",
           sys.executable, "-m", "hamlet", "install", name, "--data", str(data), "--log", str(log)]
    r = run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise HelperError(f"couldn't start the install: {(r.stderr or r.stdout).strip()[:300]}")
    state_file(data, name).write_text(json.dumps({"state": "running", "step": "starting", "started": time.time(),
                                                  "updated": time.time()}), encoding="utf-8")
    return progress(data, name)


# ------------------------------------------------------------------ what the console shows (and does)
LABEL = {"jf8call": "JF8Call", "xara": "XARA", "fldigi": "fldigi"}
PROGRAMS = tuple(LABEL)


def bundle_for(name: str, pre: Prebuilt | None) -> str:
    return "jf8call" if name == "jf8call" and pre else "jf8call-build" if name == "jf8call" else name


def status(name: str, data: Path, cfg=None, can: bool = True, tag: str | None = None, run=subprocess.run,
           helper: dict | None = None) -> dict:
    """Everything the console needs to show one helper program's install state and offer the next step."""
    from . import jf8install as J
    from . import pkghelper as P
    if name not in PROGRAMS:
        raise ValueError(name)
    pre = prebuilt(name, tag) if name != "fldigi" else None
    bundle = bundle_for(name, pre)
    if name == "fldigi":
        have = shutil.which("fldigi") if shutil.which("xvfb-run") else None
    else:
        have = find(name, cfg)
    need = P.BUNDLES[bundle]
    miss = missing_packages(need, run) if can else []
    if name == "jf8call" and have and not pre:  # built here: the build packages aren't needed to run it
        miss = []
    prog = progress(data, name) if name != "fldigi" else {"state": "idle"}
    if name == "jf8call" and prog.get("state") == "idle":
        prog = J.progress(data)
    need_mb = pre.need_mb if pre else (BUILD_NEED_MB if name == "jf8call" else 300)
    how = ("download" if pre else "build" if name == "jf8call" else "packages" if name == "fldigi" else "none")
    helper = helper if helper is not None else (P.available(run) if can and miss else {"ok": False, "why": ""})
    return {
        "name": name, "label": LABEL[name], "installed": have, "can_install": can, "how": how,
        "version": pre.version if pre else (J.VERSION if name == "jf8call" else ""),
        "size_mb": round(pre.size / MB, 1) if pre else 0, "licence": pre.licence if pre else "",
        "bundle": bundle, "missing": miss, "sudo": P.sudo_command(miss),
        "helper": helper, "setup_command": "hamlet setup packages",
        "free_mb": free_mb(Path.home()) if can else 0, "need_mb": need_mb,
        "space": space_problem(Path.home(), need_mb, f"installing {LABEL[name]}") if can and not have else "",
        "progress": prog, "packages": P.progress(data, bundle),
        "log": P.log_tail(data, bundle) if P.progress(data, bundle).get("state") == "failed" else [],
    }

