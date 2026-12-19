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
    return Hamlet(cfg, data_dir, store, engine, bus, station, heard)
