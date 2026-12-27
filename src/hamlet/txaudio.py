"""Transmit audio: the Pi's playback level into each radio, adjustable from the console (to-do 46).

One knob per radio (its sound card's playback volume), so every mode on that radio moves together. Linux/ALSA only:
read and set with amixer. The level is saved as [radios.<key>] tx_db in hamlet.toml and put back when HAMLET
starts, so a reboot or a re-plugged sound card doesn't quietly undo it.

ALC hints are rough: rigctld reports ALC as 0..1 and radios scale it differently. For digital modes the goal is
little or no ALC action at full set power; lower the audio until ALC is low, and stop before the power falls.
"""
from __future__ import annotations

import asyncio
import re
import shutil
import subprocess
from dataclasses import dataclass

ALC_OK, ALC_HIGH = 0.15, 0.40     # rough guide (FT-991A via rigctld): below OK = clean, above HIGH = turn it down
STEP_MIN_DB, FLOOR_DB = 0.5, -60.0


@dataclass
class Control:
    numid: int
    name: str
    values: int        # channels (1 mono, 2 stereo)
    vmin: int
    vmax: int
    db_min: float
    db_max: float
    value: int

    @property
    def db(self) -> float:
        if self.vmax == self.vmin:
            return self.db_max
        return round(self.db_min + (self.value - self.vmin) / (self.vmax - self.vmin) * (self.db_max - self.db_min), 2)

    @property
    def step_db(self) -> float:
        return (self.db_max - self.db_min) / max(1, self.vmax - self.vmin)

    def raw_for(self, db: float) -> int:
        db = max(self.db_min, min(self.db_max, db))
        return round(self.vmin + (db - self.db_min) / (self.db_max - self.db_min) * (self.vmax - self.vmin))


def parse_contents(text: str) -> list[Control]:
    """`amixer -c CARD contents` -> its playback volume controls with a dB range."""
    out = []
    for block in re.split(r"(?m)^(?=numid=)", text):
        m = re.match(r"numid=(\d+),iface=MIXER,name='([^']*Playback Volume)'", block)
        if not m:
            continue
        t = re.search(r"type=INTEGER,access=\S*,values=(\d+),min=(-?\d+),max=(-?\d+)", block)
        v = re.search(r": values=([-\d,]+)", block)
        if not t or not v:
            continue
        vmin, vmax = int(t[2]), int(t[3])
        mm = re.search(r"dBminmax-min=(-?[\d.]+)dB,max=(-?[\d.]+)dB", block)
        sc = re.search(r"dBscale-min=(-?[\d.]+)dB,step=(-?[\d.]+)dB", block)
        if mm:
            lo, hi = float(mm[1]), float(mm[2])
        elif sc:
            lo = float(sc[1])
            hi = lo + float(sc[2]) * (vmax - vmin)
        else:
            continue  # no dB scale: can't offer dB steps
        out.append(Control(int(m[1]), m[2], int(t[1]), vmin, vmax, lo, hi, int(v[1].split(",")[0])))
    return out


def pick(ctrls: list[Control]) -> list[Control]:
    """The controls that set what goes to the radio: 'PCM' if there is one, else the first playback control (all of its
    indexes: the AIOC has 'AIOC Audio Out Volume' 0 and 1)."""
    if not ctrls:
        return []
    pcm = [c for c in ctrls if c.name == "PCM Playback Volume"]
    if pcm:
        return pcm
    return [c for c in ctrls if c.name == ctrls[0].name]


def _run(args: list[str]) -> str:
    return subprocess.run(args, capture_output=True, text=True, timeout=5, check=True).stdout


class TxAudio:
    """Read/set a sound card's playback level in dB. `runner` is swappable for tests."""

    def __init__(self, runner=_run):
        self.run = runner

    @staticmethod
    def available() -> tuple[bool, str]:
        from .hostos import IS_MAC, IS_WINDOWS
        if IS_WINDOWS or IS_MAC:
            return False, "only on Linux for now (set the level in the computer's sound settings)"
        if not shutil.which("amixer"):
            return False, "amixer isn't installed (sudo apt install alsa-utils)"
        return True, ""

    def controls(self, card: str) -> list[Control]:
        return pick(parse_contents(self.run(["amixer", "-c", card, "contents"])))

    def read(self, card: str) -> dict:
        cs = self.controls(card)
        if not cs:
            return {"card": card, "ok": False, "why": f"sound card {card} has no playback level with a dB scale"}
        c = cs[0]
        return {"card": card, "ok": True, "control": c.name.replace(" Playback Volume", ""), "db": c.db,
                "db_min": c.db_min, "db_max": c.db_max, "step": round(c.step_db, 2)}

    def set_db(self, card: str, db: float) -> dict:
        cs = self.controls(card)
        if not cs:
            return {"card": card, "ok": False, "why": f"sound card {card} has no playback level with a dB scale"}
        db = max(FLOOR_DB, float(db))
        for c in cs:
            raw = c.raw_for(db)
            self.run(["amixer", "-q", "-c", card, "cset", f"numid={c.numid}", ",".join([str(raw)] * c.values)])
        return self.read(card)


def radio_cards(cfg) -> dict[str, dict]:
    """Console radio key -> {name, card} for radios with a local ALSA sound card that can transmit."""
    from .audio_share import card_of
    from .onair import radios
    out = {}
    for r in radios(cfg):
        if all(c.receive_only for c in r.channels):
            continue
        cards = {cc[0] for c in r.channels if c.audio and (cc := card_of(c.audio))}
        if len(cards) == 1:
            out[r.key] = {"name": r.name, "card": cards.pop()}
    return out


def hint(alc: float | None, watts: float | None, watts_set: float | None) -> str:
    """A plain next step from one set of meter readings (rough: see the module note)."""
    if alc is None:
        return ""
    if alc > ALC_HIGH:
        return "ALC high: lower the audio"
    if watts_set and watts is not None and watts < 0.85 * watts_set:
        return "power below the setting: raise the audio a step (or check SWR)"
    if alc > ALC_OK:
        return "a little ALC: one more step down is cleaner"
    return "good: little or no ALC"


def save_db(cfg, radio: str, db: float) -> None:
    """Remember a radio's level: [radios.<radio>] tx_db in hamlet.toml (and in memory)."""
    if cfg.path is not None:
        from .config_edit import set_table_fields
        new = set_table_fields(cfg.path.read_text(encoding="utf-8"), f"radios.{radio}", {"tx_db": db})
        tmp = cfg.path.with_suffix(".tmp")
        tmp.write_text(new, encoding="utf-8")
        tmp.replace(cfg.path)
    cfg.radios.setdefault(radio, {})["tx_db"] = db


def radio_of_channel(cfg, ch) -> tuple[str, str] | None:
    """(console radio key, sound card) for the radio a channel is on."""
    from .audio_share import card_of
    cc = card_of(ch.audio or "")
    if not cc:
        return None
    for key, r in radio_cards(cfg).items():
        if r["card"] == cc[0]:
            return key, r["card"]
    return None


class AutoLevel:
    """During Tune: step the audio down 1 dB at a time while ALC is above ALC_OK, at most once a second; stop when
    ALC is clean, or step back up once and stop if the power falls below 85 % of the setting. Bounded: 15 steps."""
    MAX_STEPS = 15

    def __init__(self, ta: TxAudio, card: str, watts_set: float | None):
        self.ta, self.card, self.watts_set = ta, card, watts_set
        self.steps, self.done, self.last, self.db, self.why = 0, False, 0.0, None, ""

    def feed(self, now: float, alc: float | None, watts: float | None) -> None:
        if self.done or alc is None or now - self.last < 1.0:
            return
        if self.steps and self.watts_set and watts is not None and watts < 0.85 * self.watts_set:
            self.db = self.ta.set_db(self.card, self.ta.read(self.card)["db"] + 1).get("db")
            self.done, self.why = True, "power started to drop: went back up one step"
        elif alc <= ALC_OK:
            self.done, self.why = True, "ALC is clean"
        elif self.steps >= self.MAX_STEPS:
            self.done, self.why = True, f"stopped after {self.MAX_STEPS} steps: check the radio's own data gain"
        else:
            cur = self.ta.read(self.card)["db"]
            if cur - 1 < FLOOR_DB:
                self.done, self.why = True, "at the lowest level"
                return
            self.db = self.ta.set_db(self.card, cur - 1).get("db")
            self.steps += 1
        self.last = now

    def view(self) -> dict:
        return {"steps": self.steps, "db": self.db, "done": self.done, "why": self.why}


async def apply_saved(cfg, ta: TxAudio | None = None, log=None) -> None:
    """At start: put back each radio's saved tx_db."""
    ok, _ = TxAudio.available()
    if not ok:
        return
    ta = ta or TxAudio()
    for key, r in radio_cards(cfg).items():
        db = (cfg.radios.get(key) or {}).get("tx_db")
        if db is None:
            continue
        try:
            res = await asyncio.to_thread(ta.set_db, r["card"], float(db))
            if log:
                log(f"Transmit audio for {r['name']}: {res.get('db')} dB (saved setting)")
        except Exception as e:  # noqa: BLE001  (a missing card mustn't stop the station)
            if log:
                log(f"Transmit audio for {r['name']}: couldn't set {db} dB ({e})")
