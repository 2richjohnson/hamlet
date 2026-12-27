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


def verdict(alc: float | None, watts: float | None, watts_set: float | None, swr: float | None = None) -> dict:
    """One finished transmission -> {level, text, step}: what to do with the audio, in dB (0 = leave it).
    The same scale as hint() and Auto audio (ALC_OK / ALC_HIGH); `step` is a suggestion, never applied by itself."""
    if alc is None:
        return {"level": "none", "text": "no meter reading", "step": 0}
    if swr is not None and swr > 2.5:
        return {"level": "swr", "text": f"SWR {swr:.1f}: fix the antenna match first (audio can't)", "step": 0}
    if alc > ALC_HIGH:
        step = -3 if alc > 0.7 else -2 if alc > 0.55 else -1
        return {"level": "hot", "text": f"too hot: lower {-step} dB", "step": step}
    if watts_set and watts is not None and 0 < watts < 0.85 * watts_set:
        step = 2 if watts < 0.5 * watts_set else 1
        return {"level": "quiet", "text": f"too quiet ({watts:.0f} of {watts_set:.0f} W): raise {step} dB", "step": step}
    if alc > ALC_OK:
        return {"level": "little", "text": "a little ALC: 1 dB lower is cleaner", "step": -1}
    return {"level": "good", "text": "good: little or no ALC", "step": 0}


class TxLog:
    """The last transmissions per radio, each with its verdict and the mode it was on (for 'is it one mode or all?').
    Optional auto-lower: after HOT_RUN hot transmissions in a row, 1 dB down (never up; at most CAP_DB an hour)."""
    KEEP, HOT_RUN, CAP_DB = 12, 3, 6.0

    def __init__(self):
        self.rows: dict[str, list[dict]] = {}
        self.hot: dict[str, int] = {}
        self.lowered: dict[str, list[tuple[float, float]]] = {}  # radio -> [(when, dB)] auto steps

    def add(self, radio: str, label: str, tx: dict, watts_set: float | None, db: float | None, now: float) -> dict:
        v = verdict(tx.get("alc"), tx.get("watts"), watts_set, tx.get("swr"))
        row = {"ts": now, "mode": label, "watts": tx.get("watts"), "swr": tx.get("swr"), "alc": tx.get("alc"),
               "set_w": watts_set, "db": db, **v}
        self.rows.setdefault(radio, []).insert(0, row)
        del self.rows[radio][self.KEEP:]
        self.hot[radio] = self.hot.get(radio, 0) + 1 if v["level"] == "hot" else 0
        return row

    def per_mode(self, radio: str) -> list[dict]:
        seen, out = set(), []
        for r in self.rows.get(radio, []):
            if r["mode"] not in seen:
                seen.add(r["mode"])
                out.append(r)
        return out

    def auto_step(self, radio: str, now: float) -> float:
        """dB to lower now (0 = not yet / capped), for a radio with auto-lower on. Call after add()."""
        if self.hot.get(radio, 0) < self.HOT_RUN:
            return 0.0
        recent = [(t, d) for t, d in self.lowered.get(radio, []) if now - t < 3600]
        if sum(d for _, d in recent) + 1 > self.CAP_DB:
            return 0.0
        self.hot[radio] = 0
        self.lowered[radio] = recent + [(now, 1.0)]
        return 1.0


class AutoLevel:
    """During Tune, find the audio level for this radio, one step at most once a second (bounded: 15 steps).

    - ALC above ALC_OK: step down 1 dB until it's clean. If the power then falls below 85 % of the setting, go back
      up one step and stop.
    - ALC clean but power below 85 % of the setting: step up (2 dB while under half power, else 1 dB), at most
      MAX_RAISE dB in one Tune; as soon as ALC shows, go back down one step and stop.
    - SWR above SWR_STOP: stop and change nothing more. A mismatched antenna makes the radio cut its power (Yaesu
      shows that on the ALC meter), and no audio level fixes that.
    A 0 W reading is skipped (the meter often reads 0 between samples)."""
    MAX_STEPS, MAX_RAISE, SWR_STOP = 15, 12.0, 2.5

    def __init__(self, ta: TxAudio, card: str, watts_set: float | None):
        self.ta, self.card, self.watts_set = ta, card, watts_set
        self.steps, self.done, self.last, self.db, self.why = 0, False, 0.0, None, ""
        self.went_up = self.went_down = False
        self.raised = 0.0

    def _step(self, d: float) -> None:
        cur = self.ta.read(self.card)["db"]
        self.db = self.ta.set_db(self.card, max(FLOOR_DB, cur + d)).get("db")
        self.steps += 1

    def _stop(self, why: str) -> None:
        self.done, self.why = True, why

    def feed(self, now: float, alc: float | None, watts: float | None, swr: float | None = None) -> None:
        if self.done or alc is None or now - self.last < 1.0 or not watts:
            return
        self.last = now
        if swr is not None and swr > self.SWR_STOP:
            return self._stop(f"SWR {swr:.1f}: the radio is cutting its power for the mismatch; fix the antenna "
                              "match first (audio can't fix this)")
        if self.steps >= self.MAX_STEPS:
            return self._stop(f"stopped after {self.MAX_STEPS} steps: check the radio's own data gain")
        low = bool(self.watts_set) and watts < 0.85 * self.watts_set
        if alc > ALC_OK:
            if self.went_up:
                self._step(-1)
                return self._stop("ALC started: went back down one step")
            self.went_down = True
            return self._step(-1)
        if self.went_down:
            if low:
                self._step(+1)
                return self._stop("power started to drop: went back up one step")
            return self._stop("ALC is clean")
        if low:
            if self.raised >= self.MAX_RAISE:
                return self._stop(f"raised {self.MAX_RAISE:g} dB and the power is still low: check the radio's "
                                  "data gain, the sound-card cable, or SWR")
            d = 2.0 if watts < 0.5 * self.watts_set else 1.0
            self.went_up = True
            self.raised += d
            return self._step(+d)
        return self._stop("power at the setting with clean ALC")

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


async def watch_saved(cfg, ta: TxAudio | None = None, log=None, busy=lambda: False, every: float = 20.0,
                      publish=None) -> None:
    """Keep each radio at its saved tx_db. Turning a radio off and on re-plugs its USB sound card, and Linux then puts
    back its own old level (the FT-991A came back at -26 dB instead of the saved -32). Checks every `every`
    seconds; never while `busy()` (transmitting, or a Tune is setting the level)."""
    ok, _ = TxAudio.available()
    if not ok:
        return
    ta = ta or TxAudio()
    while True:
        await asyncio.sleep(every)
        await check_saved(cfg, ta, log, busy, publish)


async def check_saved(cfg, ta: TxAudio, log=None, busy=lambda: False, publish=None) -> list[str]:
    fixed = []
    if busy():
        return fixed
    for key, r in radio_cards(cfg).items():
        want = (cfg.radios.get(key) or {}).get("tx_db")
        if want is None:
            continue
        try:
            cur = await asyncio.to_thread(ta.read, r["card"])
            if not cur.get("ok") or abs(cur["db"] - float(want)) < 0.6 or busy():
                continue
            res = await asyncio.to_thread(ta.set_db, r["card"], float(want))
            name = (cfg.radios.get(key) or {}).get("name") or r["name"]
            fixed.append(key)
            if log:
                log(f"Transmit audio for {name} was {cur['db']} dB (radio turned off and on?): put back the saved "
                    f"{res.get('db')} dB")
            if publish:
                publish("txaudio", radio=key, db=res.get("db"), text=f"{name} transmit audio restored to {res.get('db')} dB")
        except Exception:  # noqa: BLE001  (card unplugged right now: try again next time)
            continue
    return fixed
