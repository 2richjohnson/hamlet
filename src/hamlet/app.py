"""Wire the pieces together."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .bus import Bus
from .config import Config
from .engine import Engine
from .heardmap import HeardMap
from .lookup import Lookup
from .site import Site, parse_site
from .station import Station
from .store import Store


@dataclass
class Hamlet:
    cfg: Config
    data_dir: Path
    store: Store
    engine: Engine
    bus: Bus
    station: Station
    heard: HeardMap
    rig: object = None
    supervisor: object = None
    winlink: object = None
    updates: object = None
    netmap: object = None
    txaudio: object = None  # txaudio.TxAudio: the Pi's playback level into each radio

    @property
    def site_path(self) -> Path:
        p = Path(self.cfg.site_file)
        return p if p.is_absolute() else self.data_dir / p

    def guard_state(self) -> str:
        return self.station.guard.state()

    def site_text(self) -> str:
        return self.site_path.read_text()

    def save_site(self, text: str) -> Site:
        site = parse_site(text)  # raises SiteError: nothing saved
        tmp = self.site_path.with_suffix(".tmp")
        tmp.write_text(text)
        tmp.replace(self.site_path)
        self.engine.site = site
        self.bus.publish("site", text="site.txt saved")
        return site


def build(cfg: Config, data_dir: str | Path) -> Hamlet:
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    store = Store(data_dir / "hamlet.db")
    site_path = Path(cfg.site_file)
    site_path = site_path if site_path.is_absolute() else data_dir / site_path
    engine = Engine(cfg.call, parse_site(site_path.read_text()), store)
    bus = Bus()
    heard = HeardMap(store, home=cfg.home())
    station = Station(cfg, engine, store, bus, heard)
    station.lookup = Lookup(store)
    store.net_for = station.net_of
    heard.net_for = station.net_of
    rig = None
    if cfg.rig and not cfg.sim:
        from .rig import Rig
        r = cfg.rig
        rig = Rig(r.get("host", "127.0.0.1"), int(r.get("port", 4532)), float(r.get("max_watts", 100)),
                  r.get("name", "Radio"), r.get("channel", ""), bus, presets=r.get("presets"))
        from .audio_share import card_of

        def on_rig(ch, cfg=cfg) -> bool:  # the rig's channel, or another channel on the same radio (sound card)
            if getattr(ch, "remote", False):  # its program and radio are on another computer (SDR monitor)
                return False
            if ch.key == rig.channel or ch.kind in ("js8", "keyboard"):  # JS8/fldigi programs use the station's rig too
                return True
            try:
                rc = cfg.channel(rig.channel)
            except KeyError:
                return False
            return bool(ch.audio and rc.audio and (card_of(ch.audio) or ch.audio) == (card_of(rc.audio) or rc.audio))
        rig.on_rig = on_rig
        station.guard.actual_mhz = lambda ch: rig.actual_mhz() if on_rig(ch) else None
        station.actual_mode = lambda ch: rig.actual_mode() if on_rig(ch) else None
        station.rig_ptt_off = lambda: rig._cmd("T 0")
    heard.mode_of = {c.key: c.mode for c in cfg.channels}
    heard.band_of = {c.key: ("js8" if c.kind == "js8" else c.band) for c in cfg.channels}
    heard.mine = {c.call.upper() for c in cfg.channels} | {cfg.call.upper()}
    heard.sessions = lambda: [{"call": c, "channel": s.channel, "since": getattr(s, "since", None)}
                              for c, s in list(station.sessions.items())]
    bus.taps.append(heard.on_event)
    from .winlink import Winlink
    wl = dict(cfg.winlink)
    if cfg.sim and wl:  # the simulator never talks to the real Winlink: a fake Pat in the data folder
        import sys
        from .sim import fakepat
        wl.update(pat=f"{sys.executable} {fakepat.__file__}", config=str(data_dir / "sim-pat" / "config.json"),
                  mbox=str(data_dir / "sim-pat" / "mailbox"))
    winlink = Winlink(wl, store, cfg.call, cfg.grid, bus=bus)
    from .updates import UpdateChecker
    updates = UpdateChecker(data_dir, cfg.console)
    from .netmap import MapReporter
    netmap = MapReporter(cfg, data_dir, rig=rig, sim=cfg.sim)
    return Hamlet(cfg, data_dir, store, engine, bus, station, heard, rig, winlink=winlink, updates=updates, netmap=netmap)
