"""Compliance guard: the one gate every transmission passes through.

Control state (Part 97 §97.109): *attended* while the sysop is at the console (activity within the idle
timeout, and the browser's heartbeat alive), otherwise *unattended* (automatic control).
Losing the console link drops attended-only transmissions well inside the 3 minutes of §97.213(b).

Request kinds: reply (answering a station that queried us), unprompted (forwarding, notices, relays),
beacon, sysop (typed by the operator at the console).
"""
from __future__ import annotations

import collections
import re
import time
from dataclasses import dataclass

# §97.221(b): HF segments where automatically controlled digital stations may operate (MHz)
AUTO_SEGMENTS = [(3.585, 3.600), (7.100, 7.105), (10.140, 10.150), (14.0950, 14.0995), (14.1005, 14.112),
                 (18.105, 18.110), (21.090, 21.100), (24.925, 24.930), (28.120, 28.189)]
HF_MAX_MHZ = 30.0
HB_GRACE_S = 90  # control-link loss cutoff (must be < 180 s, §97.213(b))
MAX_AUTO_BW_HZ = 500  # §97.221(c)
KIND_BW = {"js8": 50, "aprs": 3000}


def mhz(freq: str) -> float | None:
    m = re.search(r"\d+(?:\.\d+)?", freq or "")
    return float(m.group()) if m else None


def in_auto_segment(f: float) -> bool:
    return any(lo <= f <= hi for lo, hi in AUTO_SEGMENTS)


def _bandwidth(ch) -> int:
    if ch.kind == "vara":
        return ch.bw
    if ch.kind == "keyboard":
        from .keyboard import MODES
        return MODES[ch.preset].bw if ch.preset in MODES else 3000
    if ch.kind in KIND_BW:
        return KIND_BW[ch.kind]
    return 500 if getattr(ch, "modem", 1200) == 300 else 3000


def span(ch, dial: float) -> tuple[float, float]:
    """Frequencies the signal occupies (MHz). Wide sound-card modes sit around 1500 Hz audio, above the dial
    on USB and below it on LSB; narrow ones are treated as the dial frequency."""
    bw = _bandwidth(ch)
    if ch.kind not in ("vara", "keyboard"):
        return dial, dial
    centre = getattr(ch, "carrier", 1500) if ch.kind == "keyboard" else 1500
    lo, hi = (centre - bw / 2) / 1e6, (centre + bw / 2) / 1e6
    near = ch.freq_near(dial) if hasattr(ch, "freq_near") else None
    side = near[1] if near else ("LSB" if "LSB" in (ch.freq or "").upper() else "USB")
    return (dial - hi, dial - lo) if side == "LSB" else (dial + lo, dial + hi)


def plain_text(payload: bytes) -> bool:
    return all(b in (9, 10, 13) or 32 <= b < 127 or b >= 128 for b in payload)


@dataclass
class Decision:
    allow: bool
    rule: str
    state: str


class Guard:
    def __init__(self, idle_minutes: float = 10, now=time.time, listen_only: bool = False):
        self.idle_s = idle_minutes * 60
        self.listen_only = listen_only
        self.now = now
        self._activity = 0.0
        self._hb = 0.0
        self.audit: collections.deque = collections.deque(maxlen=500)
        self.on_audit = None  # optional callback(dict)
        self.actual_mhz = lambda ch: None  # radio's real frequency (rigctld), when known
        self.inactive: dict[str, str] = {}  # channel key -> why it's off: its radio is on another mode (onair.py)

    # --- control state
    def activity(self) -> None:
        self._activity = self._hb = self.now()

    def heartbeat(self, active: bool = False) -> None:
        self._hb = self.now()
        if active:
            self._activity = self._hb

    def release(self) -> None:
        """Sysop says 'I'm leaving'."""
        self._activity = self._hb = 0.0

    def state(self) -> str:
        t = self.now()
        if self._activity and t - self._activity <= self.idle_s and t - self._hb <= HB_GRACE_S:
            return "attended"
        return "unattended"

    def idle_lapsed(self) -> bool:
        """No click or keypress at the console for the whole idle time (or the sysop said 'I'm leaving')."""
        return not self._activity or self.now() - self._activity > self.idle_s

    def lapse_in(self) -> float:
        """Seconds until attendance lapses (0 if unattended)."""
        if self.state() != "attended":
            return 0.0
        return max(0.0, self._activity + self.idle_s - self.now())  # heartbeats renew the link part automatically

    # --- the gate
    def _rule(self, ch, kind: str, state: str) -> tuple[bool, str]:
        if kind == "sysop" or state == "attended":
            return True, "attended (local/remote control, §97.109)"
        real = self.actual_mhz(ch)
        near = ch.freq_near(real) if hasattr(ch, "freq_near") else None
        want = near[0] if near else mhz(ch.freq)
        f = real if real is not None else want
        if real is not None and want is not None and abs(real - want) > 0.002 and kind != "reply":
            return False, (f"radio is on {real:.4f} MHz, not on this mode's {want:g} MHz: "
                           "unattended beacons/sends held until it's back (replies still allowed)")
        if f is None:
            if ch.band == "hf":
                return (kind == "reply" and _bandwidth(ch) <= MAX_AUTO_BW_HZ,
                        "HF frequency unknown: treated as outside §97.221(b) segments")
            return True, "assumed VHF/UHF (no frequency set)"
        if f > HF_MAX_MHZ:
            return True, "VHF/UHF: automatic control allowed"
        lo, hi = span(ch, f)
        if in_auto_segment(lo) and in_auto_segment(hi) and any(a <= lo and hi <= b for a, b in AUTO_SEGMENTS):
            return True, (f"{f:g} MHz inside §97.221(b) auto-control segment" if lo == hi else
                          f"{lo:.4f}-{hi:.4f} MHz inside a §97.221(b) auto-control segment")
        if kind == "reply" and _bandwidth(ch) <= MAX_AUTO_BW_HZ:
            return True, f"{f:g} MHz: reply to interrogation, ≤500 Hz (§97.221(c))"
        where = f"{f:g} MHz" if lo == hi else f"{lo:.4f}-{hi:.4f} MHz ({_bandwidth(ch)} Hz wide)"
        return False, (f"{where} is outside the §97.221(b) segments: unattended stations may only reply, "
                       "≤500 Hz wide (§97.221(c))")

    def evaluate(self, ch, kind: str, payload: bytes | None = None) -> Decision:
        """The decision check() would make, without touching attendance or the audit log."""
        state = self.state()
        ok, rule = self._decide(ch, kind, payload, state)
        return Decision(ok, rule, state)

    def _decide(self, ch, kind, payload, state) -> tuple[bool, str]:
        if self.listen_only:
            return False, "listen-only station ([station] listen_only = true)"
        if getattr(ch, "receive_only", False):
            return False, f"receive-only mode ({ch.key}: receive_only = true)"
        if kind != "test" and getattr(ch, "key", None) in self.inactive:  # Tune is about the radio, not a mode
            return False, f"{self.inactive[ch.key]} (Dashboard): this mode is off"
        if payload is not None and not plain_text(payload):
            return False, "not plain text (§97.113(a)(4))"
        return self._rule(ch, kind, state)

    def check(self, ch, kind: str, payload: bytes | None = None) -> Decision:
        if kind == "sysop":
            self.activity()
        state = self.state()
        ok, rule = self._decide(ch, kind, payload, state)
        entry = {"ts": self.now(), "channel": ch.key, "kind": kind, "state": state,
                 "result": "sent" if ok else "refused", "rule": rule}
        if not ok or kind != "reply":
            self.audit.append(entry)
            if self.on_audit:
                self.on_audit(entry)
        return Decision(ok, rule, state)
