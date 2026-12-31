"""hamlet command line.

    hamlet init [--data DIR]          write example hamlet.toml + site.txt
    hamlet run  [--data DIR] [--sim]  start the station and the sysop console
    hamlet --sim                      shortcut: run in simulator mode (no radio needed)
    hamlet direwolf-conf              print a direwolf.conf matching hamlet.toml
    hamlet setup [--dry-run]          Linux: config + background services, then finish in the browser
    hamlet upgrade [--to X] [--check] newest HAMLET from PyPI: back up, install, restart, roll back if it fails
    hamlet install jf8call|xara       JF8Call (headless JS8) / XARA (VARA HF): ready-made where there is a copy for
                                      this computer (a Pi on Pi OS 64-bit), else JF8Call is built (--build forces it)
    hamlet setup packages [--remove]  once: let the console install the system packages these need (asks sudo once)
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

from . import __version__

EXAMPLES = Path(__file__).parent / "examples"


def default_data() -> Path:
    from .hostos import data_dir
    return data_dir()


def cmd_init(data: Path, force: bool = False) -> None:
    data.mkdir(parents=True, exist_ok=True)
    for name in ("hamlet.toml", "site.txt"):
        dst = data / name
        if dst.exists() and not force:
            print(f"kept existing {dst}")
            continue
        shutil.copy(EXAMPLES / name, dst)
        print(f"wrote {dst}")
    print(f"\nEdit {data / 'hamlet.toml'} (callsign!), then: hamlet run   (or hamlet run --sim)")


def file_log(data: Path) -> Path:
    """HAMLET's own log, kept beside hamlet.toml: hamlet.log, 1 MB x 3 (the Pi's user journal isn't kept, so without
    this an error or a connect that went wrong leaves no trace). Warnings from everything, plus HAMLET's own notes."""
    import logging
    from logging.handlers import RotatingFileHandler
    path = data / "hamlet.log"
    root = logging.getLogger()
    if not any(getattr(h, "baseFilename", None) == str(path) for h in root.handlers):
        fh = RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)sZ %(levelname)s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S"))
        fh.formatter.converter = __import__("time").gmtime
        root.addHandler(fh)
        root.setLevel(logging.WARNING)
        logging.getLogger("hamlet").setLevel(logging.INFO)
    return path


def cmd_run(data: Path, sim: bool, host: str | None, port: int | None, open_browser: bool = False) -> None:
    import uvicorn

    from .app import build
    from .config import load_config
    from .web.api import create_app

    if not (data / "hamlet.toml").exists():
        if not sim:
            sys.exit(f"No {data / 'hamlet.toml'}. Run `hamlet init` first (or try `hamlet --sim`).")
        cmd_init(data)
    cfg = load_config(data / "hamlet.toml")
    file_log(data)
    dw = js8 = None
    if sim:
        from .sim.fakedw import FakeDirewolf
        cfg.sim = True
        dw = FakeDirewolf(sim_nodes={"K4NOD-7": "K4NOD-7 sim node. Cmds: ? B. Try connecting from here to another node!"})
        if any(c.kind == "js8" for c in cfg.channels):
            from .sim.fakejs8 import FakeJS8Call
            js8 = FakeJS8Call()
    h = build(cfg, data)
    if dw is not None:
        orig_start = h.station.start

        async def start_after_fake():  # the fakes pick free ports; point the station at them
            cfg.tnc_host, cfg.kiss_port, cfg.agw_port = "127.0.0.1", dw.kiss_port, dw.agw_port
            if js8 is not None:
                await js8.start()
                js8.listeners.append(lambda ev: h.bus.publish("sim", port="js8", src="", dst="", **ev))
                for c in cfg.channels:
                    if c.kind == "js8":
                        c.host, c.api_port, c.driver = "127.0.0.1", js8.port, "js8call"
            await orig_start()
        h.station.start = start_after_fake
    app = create_app(h, dw=dw, start_station=True, js8=js8)
    host, port = host or cfg.web_host, port or cfg.web_port
    url = f"http://{'localhost' if host in ('0.0.0.0', '::') else host}:{port}"
    print(f"HAMLET {__version__}  {cfg.call}  console: {url}"
          + ("   [SIMULATOR]" if sim else f"   TNC {cfg.tnc_host} KISS:{cfg.kiss_port} AGW:{cfg.agw_port}"), flush=True)
    if open_browser:
        import threading
        import webbrowser
        threading.Timer(2.0, webbrowser.open, (url,)).start()
    server = uvicorn.Server(uvicorn.Config(app, host=host, port=port, log_level="warning"))
    app.state.server = server
    server.run()
    if getattr(app.state, "restart_requested", False):  # settings applied: start again with the new hamlet.toml
        print("HAMLET: restarting with new settings...", flush=True)
        cmd_run(data, sim, host, port, open_browser=False)


def _windowless_logging(data: Path) -> None:
    """HAMLET.exe has no console: send output to <data>/logs/hamlet.log (rotated by size)."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    logs = data / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    log = logs / "hamlet.log"
    if log.exists() and log.stat().st_size > 2_000_000:
        log.replace(logs / "hamlet.log.1")
    f = open(log, "a", buffering=1, encoding="utf-8", errors="replace")
    sys.stdout = sys.stderr = f


def _port_in_use(port: int) -> bool:
    import socket
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def cmd_stop(data: Path) -> int:
    """Ask a running HAMLET (this machine) to shut down cleanly."""
    import json
    import urllib.request
    port = 8090
    try:
        from .config import load_config
        port = load_config(data / "hamlet.toml").web_port
    except Exception:
        pass
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/shutdown", data=b"{}", method="POST",
                                     headers={"content-type": "application/json"})
        urllib.request.urlopen(req, timeout=5)
        print("HAMLET is stopping.")
        return 0
    except Exception as e:
        print(f"HAMLET doesn't seem to be running on port {port} ({e}).")
        return 1


def cmd_install(name: str, data: Path, check: bool = False, log: Path | None = None, build: bool = False) -> int:
    from . import helpers as H
    from . import jf8install as j
    from . import pkghelper as P
    pre = None if build else H.prebuilt(name)
    have = H.find(name)
    if name == "xara" and pre is None:
        print("There's no ready-made XARA for this computer (it's for a Pi on Raspberry Pi OS / Debian 13, 64-bit).\n"
              "Build it from https://github.com/NR5P/xara (cargo build --release --no-default-features --features alsa)"
              " and put the program in ~/bin/xara.")
        return 1
    need = list(pre.runtime) if pre else list(j.APT)
    miss = H.missing_packages(need)
    if check:
        print(f"{name}: {have or 'not installed'}")
        print("ready-made copy for this computer: " + (f"{pre.version} ({pre.size / H.MB:.1f} MB)" if pre
                                                       else "none (JF8Call will be built from source)"))
        print("system packages: " + ("all there" if not miss else "missing: " + " ".join(miss)))
        if miss:
            print("  " + P.sudo_command(miss))
        print(f"free space: {H.free_mb(Path.home())} MB (needs about {pre.need_mb if pre else H.BUILD_NEED_MB} MB)")
        return 0
    out = open(log, "a", encoding="utf-8") if log else None

    def say(line):
        print(line, flush=True)
        if out:
            out.write(line + "\n")
            out.flush()
    try:
        if pre:
            path = H.install_prebuilt(pre, data, log=say)
        else:
            path = j.install(data, log=say)
    except (H.HelperError, j.InstallError) as e:
        say(f"Not installed: {e}")
        return 1
    left = H.missing_packages(need)
    if left:
        say(f"{name} is in {path}, but it needs system packages first: {P.sudo_command(left)}")
    what = "JS8" if name == "jf8call" else "VARA HF"
    say(f"{name} is in {path}. Add a {what} radio in the console (Radios \u2192 Add a radio) and press Apply.")
    return 0


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="hamlet", description="HAMLET: every station is a hamlet.")
    ap.add_argument("--version", action="version", version=__version__)
    ap.add_argument("--sim", action="store_true", help="run in simulator mode (no radio)")
    ap.add_argument("--data", type=Path, default=None, help=f"data dir (default {default_data()})")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("init", help="write example config + site")
    p.add_argument("--data", type=Path, default=None)
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("run", help="run the station + console")
    p.add_argument("--data", type=Path, default=None)
    p.add_argument("--sim", action="store_true")
    p.add_argument("--host")
    p.add_argument("--port", type=int)
    p.add_argument("--open", action="store_true", help="open the console in a browser")
    sub.add_parser("stop", help="stop a running HAMLET on this machine")
    p = sub.add_parser("setup", help="set this machine up as a station (Linux: user services), then use the browser")
    p.add_argument("what", nargs="?", choices=["packages"],
                   help="packages: once, let the console install the system packages its helper programs need")
    p.add_argument("--remove", action="store_true", help="with packages: take the package helper away again")
    p.add_argument("--data", type=Path, default=None)
    p.add_argument("--dry-run", action="store_true", help="show what would be written, change nothing")
    p.add_argument("--programs", type=Path, default=None, help="folder with direwolf/rigctld (Windows installer)")
    p = sub.add_parser("direwolf-conf", help="print a direwolf.conf for this station")
    p.add_argument("--data", type=Path, default=None)
    p = sub.add_parser("upgrade", help="install the newest HAMLET (backs up, restarts, rolls back if it fails)")
    p.add_argument("--data", type=Path, default=None)
    p.add_argument("--to", metavar="VERSION", help="install this version instead (also for going back)")
    p.add_argument("--check", action="store_true", help="only say whether a newer version is out")
    p.add_argument("-y", "--yes", action="store_true", help="don't ask before upgrading")
    p.add_argument("--now", action="store_true", help="don't wait for the radio to be idle")
    p.add_argument("--log", type=Path, default=None, help=argparse.SUPPRESS)  # set by the console's Upgrade now
    p = sub.add_parser("install", help="install a helper program HAMLET can run (jf8call: headless JS8; xara: VARA HF)")
    p.add_argument("program", choices=["jf8call", "xara"])
    p.add_argument("--data", type=Path, default=None)
    p.add_argument("--check", action="store_true", help="only say what's installed and what's missing")
    p.add_argument("--build", action="store_true", help="jf8call: build from source even if a ready-made copy exists")
    p.add_argument("--log", type=Path, default=None, help=argparse.SUPPRESS)  # set by the console's Install button
    p = sub.add_parser("install-packages", help=argparse.SUPPRESS)  # what the console's package install runs
    p.add_argument("bundle")
    p.add_argument("--data", type=Path, default=None)
    if argv is None and len(sys.argv) == 1 and getattr(sys, "frozen", False):
        argv = ["run", "--open"]  # double-clicked HAMLET.exe: start the station and open the console
    a = ap.parse_args(argv)
    data = (a.data or default_data()).expanduser()
    if a.cmd == "init":
        cmd_init(data, a.force)
    elif a.cmd == "stop":
        sys.exit(cmd_stop(data))
    elif a.cmd == "setup" and a.what == "packages":
        from .pkghelper import setup as pkg_setup
        sys.exit(pkg_setup(remove=a.remove))
    elif a.cmd == "setup":
        from .hostos import IS_MAC, IS_WINDOWS
        if IS_WINDOWS or IS_MAC:
            from .setupcmd import setup_portable
            setup_portable(data, programs=a.programs, dry_run=a.dry_run)
        else:
            from .setupcmd import Setup
            Setup(data, dry_run=a.dry_run).run()
    elif a.cmd == "upgrade":
        from .updates import cmd_upgrade
        sys.exit(cmd_upgrade(data, a.to, a.yes, a.check, a.now, log=a.log))
    elif a.cmd == "install":
        sys.exit(cmd_install(a.program, data, a.check, a.log, a.build))
    elif a.cmd == "install-packages":
        from .pkghelper import run_bundle
        sys.exit(run_bundle(data, a.bundle))
    elif a.cmd == "direwolf-conf":
        from .config import load_config
        from .direwolf import direwolf_confs
        confs = direwolf_confs(load_config(data / "hamlet.toml"))
        for p, text in confs:  # one Direwolf, or (when HAMLET runs them) one per radio
            print((f"# ===== {p}\n" if len(confs) > 1 else "") + text)
    elif a.cmd == "run" or a.sim:
        sim = a.sim or getattr(a, "sim", False)
        if a.sim and a.cmd is None and a.data is None:
            data = default_data().with_name("hamlet-sim")
        _windowless_logging(data)
        port_guess = getattr(a, "port", None)
        if not sim and port_guess is None and (data / "hamlet.toml").exists():
            try:
                from .config import load_config
                port_guess = load_config(data / "hamlet.toml").web_port
            except Exception:
                port_guess = None
        if not sim and getattr(a, "open", False) and _port_in_use(port_guess or 8090):
            import webbrowser  # already running (e.g. started at login): just open the console
            webbrowser.open(f"http://localhost:{port_guess or 8090}")
            return
        if not sim and not (data / "hamlet.toml").exists():
            from .hostos import IS_MAC, IS_WINDOWS
            if IS_WINDOWS or IS_MAC:  # first run of the packaged app: write a starter config
                from .setupcmd import setup_portable
                setup_portable(data)
        cmd_run(data, sim, getattr(a, "host", None), getattr(a, "port", None), open_browser=getattr(a, "open", False))
    else:
        ap.print_help()


if __name__ == "__main__":  # pragma: no cover
    main()
