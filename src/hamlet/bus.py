"""Tiny in-process pub/sub that feeds the console's WebSocket."""
from __future__ import annotations

import asyncio
import collections
import time


class Bus:
    EPHEMERAL = {"heard", "keyboard_rx"}  # high-rate nudges for live views; not kept in history
    def __init__(self, history: int = 500):
        self._subs: set[asyncio.Queue] = set()
        self.history: collections.deque = collections.deque(maxlen=history)
        self.taps: list = []  # plain callbacks that see every event (the map's "talking now" record)

    def publish(self, type_: str, **kw) -> dict:
        ev = {"type": type_, "ts": time.time(), **kw}
        if type_ not in self.EPHEMERAL:
            self.history.append(ev)
        for tap in self.taps:
            try:
                tap(ev)
            except Exception:  # a tap must never break publishing
                pass
        for q in list(self._subs):
            try:
                q.put_nowait(ev)
            except asyncio.QueueFull:
                pass
        return ev

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=1000)
        self._subs.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._subs.discard(q)
