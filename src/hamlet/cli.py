"""hamlet command line.

    hamlet init [--data DIR]          write example hamlet.toml + site.txt
    hamlet run  [--data DIR] [--sim]  start the station and the sysop console
    hamlet --sim                      shortcut: run in simulator mode (no radio needed)
    hamlet direwolf-conf              print a direwolf.conf matching hamlet.toml
    hamlet setup [--dry-run]          Linux: config + background services, then finish in the browser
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
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return Path(base) / "hamlet"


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


def cmd_run(data: Path, sim: bool, host: str | None, port: int | None) -> None:
    import uvicorn

    from .app import build
    from .config import load_config
    from .web.api import create_app

    if not (data / "hamlet.toml").exists():
        if not sim:
            sys.exit(f"No {data / 'hamlet.toml'}. Run `hamlet init` first (or try `hamlet --sim`).")
        cmd_init(data)
    cfg = load_config(data / "hamlet.toml")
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
    print(f"HAMLET {__version__}  {cfg.call}  console: http://{'localhost' if host in ('0.0.0.0', '::') else host}:{port}"
          + ("   [SIMULATOR]" if sim else f"   TNC {cfg.tnc_host} KISS:{cfg.kiss_port} AGW:{cfg.agw_port}"), flush=True)
    uvicorn.run(app, host=host, port=port, log_level="warning")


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
    p = sub.add_parser("setup", help="set this machine up as a station (Linux: user services), then use the browser")
    p.add_argument("--data", type=Path, default=None)
    p.add_argument("--dry-run", action="store_true", help="show what would be written, change nothing")
    p = sub.add_parser("direwolf-conf", help="print a direwolf.conf for this station")
    p.add_argument("--data", type=Path, default=None)
    a = ap.parse_args(argv)
    data = (a.data or default_data()).expanduser()
    if a.cmd == "init":
        cmd_init(data, a.force)
    elif a.cmd == "setup":
        from .setupcmd import Setup
        Setup(data, dry_run=a.dry_run).run()
    elif a.cmd == "direwolf-conf":
        from .config import load_config
        from .direwolf import direwolf_conf
        print(direwolf_conf(load_config(data / "hamlet.toml")))
    elif a.cmd == "run" or a.sim:
        sim = a.sim or getattr(a, "sim", False)
        if a.sim and a.cmd is None and a.data is None:
            data = default_data().with_name("hamlet-sim")
        cmd_run(data, sim, getattr(a, "host", None), getattr(a, "port", None))
    else:
        ap.print_help()


if __name__ == "__main__":  # pragma: no cover
    main()
