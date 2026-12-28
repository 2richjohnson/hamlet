"""Conversation hold: scheduled beacons wait while their channel is in conversation (to-do 58).

Rich, 2026-12-28: the HAMLET advert went out in the middle of his APRS chat; "especially with my own chatting or
terminal communication". The station tells this class when a channel carries conversation (`touch`) and what keeps it
busy right now (`active`: an open session, a message waiting for its ack...). Politeness, not law: the guard still
decides what may be sent; this only decides when a *scheduled* beacon is worth sending.
"""
from __future__ import annotations

import time

DEFAULT_QUIET_S = 180.0          # APRS, packet, VARA, keyboard modes: 3 quiet minutes
QUIET_S = {"js8": 90.0}          # JS8: a few 15 s cycles
CAP_S = 3600.0                   # held for an hour: then the next quiet minute will do
CAP_QUIET_S = 60.0


class ConversationHold:
    def __init__(self, now=time.time):
        self.now = now
        self.last: dict[str, float] = {}    # channel -> last conversation traffic
        self.why: dict[str, str] = {}       # channel -> what that traffic was ("W4ERJ-9 -> KM4PHT-5")
        self.held: dict[str, float] = {}    # channel -> since when its due beacon has been waiting
        self.reason: dict[str, str] = {}    # channel -> why it's waiting (shown on the Dashboard)

    def touch(self, key: str, why: str) -> None:
        self.last[key], self.why[key] = self.now(), why

    def busy(self, key: str, kind: str, active: str | None = None, now: float | None = None) -> str | None:
        """Why this channel is in conversation, or None when it's quiet."""
        if active:
            return active
        now = self.now() if now is None else now
        t = self.last.get(key)
        long_held = key in self.held and now - self.held[key] >= CAP_S
        quiet = CAP_QUIET_S if long_held else QUIET_S.get(kind, DEFAULT_QUIET_S)
        if t is not None and now - t < quiet:
            return self.why.get(key) or "conversation"
        return None

    def decide(self, key: str, kind: str, active: str | None = None, now: float | None = None) -> tuple[str, str]:
        """For a beacon that's due: ("send", ""), ("hold", why), or ("later", "") when a held slot is skipped and
        the interval should start again from the end of the conversation."""
        now = self.now() if now is None else now
        why = self.busy(key, kind, active, now)
        if why:
            self.held.setdefault(key, now)
            self.reason[key] = why
            return "hold", why
        since = self.held.pop(key, None)
        self.reason.pop(key, None)
        if since is not None and now - since < CAP_S:
            return "later", ""
        return "send", ""

    def held_reason(self, key: str) -> str | None:
        return self.reason.get(key)
