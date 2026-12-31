"""hamlet.toml loader. One file describes the station; Direwolf's config can be generated from it."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover  (py<3.11)
    import tomli as tomllib  # type: ignore

MIN_BEACON_MIN = 10  # quiet by default: never faster than every 10 minutes


class ConfigError(ValueError):
    pass


KINDS = ("aprs", "packet", "js8", "vara", "keyboard")
DIREWOLF_KINDS = ("aprs", "packet")  # channels Direwolf runs (the others have their own modem program)


@dataclass
class DwInstance:
    """One Direwolf process: its ports, its config file and service name, and HAMLET channel n -> its wire channel."""
    index: int
    kiss_port: int
    agw_port: int
    conf: Path
    unit: str
    local: dict[int, int]
    groups: list  # [(HAMLET's Direwolf channel number, [the modes on it])]


@dataclass
class Channel:
    key: str
    name: str
    kind: str  # "aprs" | "packet" | "js8" | "vara" | "keyboard" (fldigi modes)
    port: int
    call: str
    path: list[str] = field(default_factory=list)
    status: str = ""
    status_every: float = 0  # minutes, APRS status (">" frame)
    status_more: list = field(default_factory=list)  # more status texts: sent in turn with `status`
    beacon: str = ""
    beacon_every: float = 0  # minutes, plain AX.25 UI to BEACON (only where that's local custom)
    beacon_more: list = field(default_factory=list)  # more beacon texts: sent in turn with `beacon`
    paclen: int = 128
    freq: str = ""
    modem: int = 1200  # Direwolf MODEM: 1200 (VHF AFSK), 300 (HF packet), 9600
    audio: str = ""  # Direwolf ADEVICE, e.g. plughw:1,0
    ptt: str = ""  # Direwolf PTT, e.g. "/dev/ttyACM0 DTR -RTS" or "CM108"
    host: str = "127.0.0.1"  # js8: where JS8Call's API is
    api_port: int = 0  # js8: program's API port (0 = the profile's default, e.g. 2442 for JS8Call)
    driver: str = "js8call"  # js8: link profile name (profiles/<driver>.toml; yours in <data>/profiles/ win)
    receive_only: bool = False  # this channel never transmits (and asks its program not to either)
    url: str = ""  # js8: websocket URL override (e.g. ws://127.0.0.1:2102 for JF8Call)
    bw: int = 2300  # vara: HF bandwidth 500 | 2300 | 2750 (Hz)
    preset: str = ""  # keyboard: which mode (psk31, olivia-8-250, rtty45...: hamlet.keyboard.MODES)
    carrier: int = 1500  # keyboard: audio offset (Hz) the mode sits at above the dial
    width: int = 0  # the radio's filter width (Hz) that Go sets for this mode; 0 = the mode's default
    rsid: bool = False  # keyboard, receive-only: let fldigi follow RSID bursts to other formats of the same mode
    kiss_port: int = 0  # vara: the modem's KISS port for broadcasts (default command port - 200: 8300 -> 8100)
    varac_every: float = 0  # vara: VarAC beacon every N minutes (0 = off, else 15+), attended only
    monitor: str = ""  # waterfall/🔊 audio from another computer: "tcp://host:port/name" (SDR monitor Pi)
    force_remote: bool = False  # remote = true: treat as another computer's even at a local address (SSH tunnel, tests)

    @property
    def remote(self) -> bool:
        """Its program runs on another computer (e.g. an SDR monitor Pi): HAMLET only talks to it over the network,
        never starts it, writes its settings, or counts it as one of this station's radios."""
        from urllib.parse import urlparse
        if self.force_remote:
            return True
        h = (urlparse(self.url).hostname if self.url else self.host) or ""
        return h.lower() not in ("", "127.0.0.1", "localhost", "::1")

    @property
    def freqs(self) -> list[tuple[float, str]]:
        """Every frequency this channel works on: freq may list several, e.g. "7.105 USB, 14.105 USB".
        Each is (MHz, "USB" | "LSB" | "")."""
        out = []
        for part in re.split(r"[,;|]", self.freq or ""):
            m = re.search(r"\d+(?:\.\d+)?", part)
            if m:
                side = next((sb for sb in ("USB", "LSB") if sb in part.upper()), "")
                out.append((float(m.group()), side))
        return out

    def freq_near(self, mhz: float | None) -> tuple[float, str] | None:
        """The configured frequency closest to where the radio is (the first one if that's unknown)."""
        fs = self.freqs
        if not fs:
            return None
        if mhz is None:
            return fs[0]
        return min(fs, key=lambda f: abs(f[0] - mhz))

    @property
    def uses_direwolf(self) -> bool:
        """Runs in this station's own Direwolf (a remote packet mode's Direwolf is on its own computer)."""
        return self.kind in DIREWOLF_KINDS and not self.remote

    @property
    def band(self) -> str:
        """aprs | packet | hf: used by the heard map's live windows and layers."""
        if self.kind == "js8":
            return "hf"
        if self.kind in ("vara", "keyboard"):
            m = re.search(r"\d+(?:\.\d+)?", self.freq or "")
            return "hf" if not m or float(m.group()) < 30 else "packet"
        return "aprs" if self.kind == "aprs" else ("hf" if self.modem == 300 else "packet")

    @property
    def mode(self) -> str:
        """What a station heard on this channel was using, in words."""
        if self.kind == "aprs":
            return "APRS 1200"
        if self.kind == "js8":
            return "JS8"
        if self.kind == "vara":
            return f"VARA HF {self.bw}" if self.band == "hf" else "VARA FM"
        if self.kind == "keyboard":
            from .keyboard import MODES
            return MODES[self.preset].label if self.preset in MODES else "Keyboard"
        return {300: "HF packet 300", 1200: "Packet 1200", 9600: "Packet 9600"}.get(self.modem, f"Packet {self.modem}")

    @property
    def tier(self) -> str:
        if self.kind == "keyboard":
            from .keyboard import MODES
            return MODES[self.preset].tier if self.preset in MODES else "aprs"
        return "menu" if self.kind in ("packet", "vara") else "aprs"


@dataclass
class Config:
    call: str
    grid: str = ""
    sysop: str = ""
    lat: float | None = None
    lon: float | None = None
    listen_only: bool = False  # M1: receive and map, never transmit
    lookup_auto: bool = True  # look up grids of unplaced stations online (HamDB/callook) when internet is there
    tnc_host: str = "127.0.0.1"
    kiss_port: int = 8001
    agw_port: int = 8000
    web_host: str = "0.0.0.0"
    web_port: int = 8090
    web_password: str = ""
    site_file: str = "site.txt"
    channels: list[Channel] = field(default_factory=list)
    retry_schedule: list[float] = field(default_factory=lambda: [30, 60, 120, 240])
    live_window_min: float = 60
    attend_minutes: float = 10  # console inactivity before the station counts as unattended
    mail_aprs: str = "live"  # live: short msgs (<=67) delivered over APRS, longer ones get a notice; notice; off
    rig: dict = field(default_factory=dict)
    system: dict = field(default_factory=dict)
    console: dict = field(default_factory=dict)
    switchboard: dict = field(default_factory=dict)  # [switchboard] relay = true|false (relay chat; off by default)
    radios: dict = field(default_factory=dict)  # [radios.<key>] name = "...": what the console calls each radio (onair.py)
    map: dict = field(default_factory=dict)  # [map]: the w4erj.com network map (netmap.py): enabled, grid6
    winlink: dict = field(default_factory=dict)  # [winlink]: the last hop to the sysop through Pat (winlink.py)  # [console]: start_tab = "flow" (Workflow; the tab the console opens on)
    programs: dict = field(default_factory=dict)  # [programs]: helper program paths for the supervisor  # [system]: manage = "systemd-user", direwolf_conf = path  # [rig]: rigctld host/port, channel it serves, max_watts, name
    path: Path | None = None
    sim: bool = False

    def channel(self, key: str) -> Channel:
        for c in self.channels:
            if c.key == key:
                return c
        raise KeyError(key)

    def home(self) -> tuple[float, float] | None:
        if self.lat is not None and self.lon is not None:
            return float(self.lat), float(self.lon)
        if len(self.grid) >= 4:
            from .aprs_pos import grid_to_latlon
            return grid_to_latlon(self.grid)
        return None

    def by_port(self, port: int) -> Channel | None:
        return next((c for c in self.channels if c.port == port), None)

    # ------------------------------------------------------------ Direwolf channels: one per radio (sound card)
    # A radio's packet/APRS modes share ONE Direwolf channel (they use the same sound card, and the radio runs one
    # mode at a time). Inside HAMLET every mode keeps its own `port`; the station translates at the KISS/AGW wire:
    # HAMLET port -> dw_port(ch) going out, Direwolf channel -> the radio's mode that's on the air coming in.
    def dw_groups(self) -> list[list[Channel]]:
        """Direwolf modes grouped by radio (sound card), ordered by their lowest port."""
        from .audio_share import card_of
        groups: dict[object, list[Channel]] = {}
        for c in sorted((c for c in self.channels if c.uses_direwolf), key=lambda c: c.port):
            k = card_of(c.audio) or (c.audio.strip().lower() if c.audio.strip() else "key:" + c.key)
            groups.setdefault(k, []).append(c)
        return list(groups.values())

    def dw_channels(self) -> list[tuple[int, list[Channel]]]:
        """(Direwolf channel number, the modes on it). The number is the group's lowest port, so a station with one
        mode per sound card keeps the numbers it always had; compacted to 0, 2, 4 when that doesn't fit Direwolf
        (1.7 has 3 sound cards: channels 0-5)."""
        gs = self.dw_groups()
        nums = [g[0].port for g in gs]
        if any(n > 5 for n in nums):  # Direwolf 1.7: channels 0-5
            nums = [2 * i for i in range(len(gs))]
        return list(zip(nums, gs))

    def dw_port(self, ch: Channel) -> int:
        for n, g in self.dw_channels():
            if ch in g:
                return n
        return ch.port

    # ------------------------------------------------------------ Direwolf instances: one process per radio
    # When HAMLET runs Direwolf (manage = systemd-user / supervisor) and there are several radios, each radio gets its
    # own Direwolf process, so one radio's missing sound card can't take the others off the air. Inside HAMLET the
    # Direwolf channel numbers above stay as they are; only the wire changes: instance i listens on KISS/AGW ports
    # +10*i and calls its one radio channel 0. A hand-run Direwolf (not managed) stays one process for everything.
    def dw_split(self) -> bool:
        return (self.system.get("manage") in ("systemd-user", "supervisor") and len(self.dw_groups()) > 1
                and bool(self.system.get("direwolf_per_radio", True)))

    def dw_instances(self) -> list[DwInstance]:
        base = Path(self.system.get("direwolf_conf", "~/direwolf.conf")).expanduser()
        chans = self.dw_channels()
        if not self.dw_split():
            return [DwInstance(0, self.kiss_port, self.agw_port, base, "direwolf", {n: n for n, _ in chans}, chans)]
        return [DwInstance(i, self.kiss_port + 10 * i, self.agw_port + 10 * i,
                           base if i == 0 else base.with_name(f"{base.stem}-{i}{base.suffix}"),
                           "direwolf" if i == 0 else f"direwolf-{i}", {n: 0}, [(n, g)])
                for i, (n, g) in enumerate(chans)]

    def dw_wire(self, n: int) -> tuple[int, int]:
        """HAMLET's Direwolf channel n -> (instance index, the channel number on that instance's wire)."""
        for d in self.dw_instances():
            if n in d.local:
                return d.index, d.local[n]
        return 0, n

    def dw_unwire(self, index: int, local: int) -> int:
        """A channel number heard on instance `index` -> HAMLET's Direwolf channel number."""
        for d in self.dw_instances():
            if d.index == index:
                return next((n for n, m in d.local.items() if m == local), local)
        return local

    def from_dw(self, n: int, active=None) -> Channel | None:
        """The mode a frame on Direwolf channel n belongs to: the one its radio is on (active(ch) is True), else the
        first. None if Direwolf has no such channel."""
        for m, g in self.dw_channels():
            if m == n:
                return next((c for c in g if active and active(c)), g[0])
        return None


_CALL = re.compile(r"^[A-Z0-9]{3,6}(-([0-9]|1[0-5]))?$")


def parse_config(text: str, path: Path | None = None) -> Config:
    d = tomllib.loads(text)
    st, tnc, web = d.get("station", {}), d.get("tnc", {}), d.get("web", {})
    if "call" not in st:
        raise ConfigError("[station] call is required")
    cfg = Config(
        call=st["call"].upper(), grid=st.get("grid", ""), sysop=st.get("sysop", ""),
        lat=st.get("lat"), lon=st.get("lon"), listen_only=bool(st.get("listen_only", False)),
        tnc_host=tnc.get("host", "127.0.0.1"), kiss_port=int(tnc.get("kiss_port", 8001)),
        agw_port=int(tnc.get("agw_port", 8000)),
        web_host=web.get("host", "0.0.0.0"), web_port=int(web.get("port", 8090)),
        web_password=web.get("password", ""), site_file=st.get("site", "site.txt"), path=path,
        attend_minutes=float(web.get("attend_minutes", 10)),
        lookup_auto=bool(d.get("lookup", {}).get("auto", True)), mail_aprs=d.get("mail", {}).get("aprs", "live"),
        rig=dict(d.get("rig", {})), system=dict(d.get("system", {})),
        programs=dict(d.get("programs", {})), console=dict(d.get("console", {})), switchboard=dict(d.get("switchboard", {})), winlink=dict(d.get("winlink", {})), map=dict(d.get("map", {})), radios=dict(d.get("radios", {})))
    if cfg.mail_aprs not in ("live", "notice", "off"):
        raise ConfigError('[mail] aprs must be "live", "notice" or "off"')
    seen = set()
    for c in d.get("channel", []):
        ch = Channel(key=c["key"], name=c.get("name", c["key"]), kind=c.get("kind", "packet"),
                     port=int(c.get("port", 0)), call=c.get("call", cfg.call).upper(),
                     path=[p.upper() for p in c.get("path", [])], status=c.get("status", ""),
                     status_every=float(c.get("status_every", 0)), beacon=c.get("beacon", ""),
                     beacon_every=float(c.get("beacon_every", 0)), paclen=int(c.get("paclen", 128)),
                     status_more=[str(x) for x in c.get("status_more", [])], beacon_more=[str(x) for x in c.get("beacon_more", [])],
                     freq=c.get("freq", ""), modem=int(c.get("modem", 1200)),
                     audio=c.get("audio", ""), ptt=c.get("ptt", ""),
                     host=c.get("host", "127.0.0.1"), api_port=int(c.get("api_port", 0)),
                     driver=c.get("driver", "js8call"), url=c.get("url", ""),
                     receive_only=bool(c.get("receive_only", False)), bw=int(c.get("bw", 2300)),
                     preset=str(c.get("preset", "")).lower(), carrier=int(c.get("carrier", 1500)), width=int(c.get("width", 0)),
                     rsid=bool(c.get("rsid", False)), kiss_port=int(c.get("kiss_port", 0)),
                     varac_every=float(c.get("varac_every", 0)),
                     monitor=str(c.get("monitor", "")), force_remote=bool(c.get("remote", False)))
        if ch.width and not 200 <= ch.width <= 4000:
            raise ConfigError(f"channel {ch.key}: width = {ch.width}: the radio's filter width is 200-4000 Hz "
                              "(0 = the mode's default)")
        if ch.kind == "vara":
            if "driver" not in c:
                ch.driver = "xara"
            if not ch.api_port:
                ch.api_port = 8300
            if not ch.kiss_port:
                ch.kiss_port = ch.api_port - 200
            if ch.varac_every and ch.varac_every < 15:
                raise ConfigError(f"channel {ch.key}: varac_every = {ch.varac_every:g}: VarAC beacons at most every 15 "
                                  "minutes (0 = off)")
            if ch.driver == "monitor" and not (ch.receive_only and ch.monitor.startswith("tcp://")):
                raise ConfigError(f"channel {ch.key}: driver = \"monitor\" is an SDR monitor's VARA listener: it needs "
                                  "receive_only = true and monitor = \"tcp://host:port/vara\"")
        if ch.kind == "keyboard":
            from .keyboard import MODES
            if "driver" not in c:
                ch.driver = "fldigi"
            if not ch.api_port:
                ch.api_port = 7362
            if ch.preset not in MODES:
                raise ConfigError(f"channel {ch.key}: preset must be one of {', '.join(MODES)}")
            if MODES[ch.preset].rx_only and not ch.receive_only:
                raise ConfigError(f"channel {ch.key}: {MODES[ch.preset].label} is listen-only in HAMLET "
                                  f"(set receive_only = true)")
            if ch.rsid and not ch.receive_only:
                raise ConfigError(f"channel {ch.key}: rsid = true is for listen-only channels (set receive_only = true): "
                                  "RSID retunes fldigi, which mustn't happen under a transmitting channel")
            if not 200 <= ch.carrier <= 2800:
                raise ConfigError(f"channel {ch.key}: carrier (audio offset) must be 200-2800 Hz")
        if ch.kind not in KINDS:
            raise ConfigError(f"channel {ch.key}: kind must be one of {', '.join(KINDS)}")
        if ch.kind == "vara" and ch.bw not in (500, 2300, 2750):
            raise ConfigError(f"channel {ch.key}: bw must be 500, 2300 or 2750")
        if not _CALL.match(ch.call):
            raise ConfigError(f"channel {ch.key}: bad call {ch.call}")
        for every in (ch.status_every, ch.beacon_every):
            if every and every < MIN_BEACON_MIN:
                raise ConfigError(f"channel {ch.key}: beacons no faster than every {MIN_BEACON_MIN} min")
        if ch.key in seen:
            raise ConfigError(f"duplicate channel key {ch.key}")
        seen.add(ch.key)
        cfg.channels.append(ch)
    return cfg


def load_config(path: str | Path) -> Config:
    p = Path(path)
    return parse_config(p.read_text(), p)
