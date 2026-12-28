"""Two log/label fixes (Rich, 2026-12-28).

1. VARA's BITRATE report after our own CQ showed as "RX VARA>W4ERJ BITRATE (1) 18 bps TX", which reads like a station
   heard. It's the modem saying how fast it sent (or is receiving): label it that way.
2. A scheduled beacon the guard refused (radio on another mode) was still logged "scheduled beacon sent".
"""
import asyncio
import time

from test_station import _next, rig, until  # noqa: F401  (fixture)
from test_vara import st  # noqa: F401  (fixture)
from hamlet.station import bitrate_words


async def _mon(q, contains):
    while True:
        e = await q.get()
        if e["type"] == "monitor" and contains in e.get("info", ""):
            return e


def test_bitrate_words():
    assert bitrate_words("BITRATE (1)  18 bps TX") == ("tx", "VARA sent at speed level 1, 18 bps")
    assert bitrate_words("BITRATE (4)  1200 bps RX") == ("rx", "VARA receiving at speed level 4, 1200 bps")
    assert bitrate_words("BITRATE (3) 1219 bps") == ("", "VARA link at speed level 3, 1219 bps")
    assert bitrate_words("BITRATE odd") == ("", "BITRATE odd")


async def test_bitrate_after_our_cq_is_shown_as_ours(st):
    h, dw, vara = st
    h.station.guard.activity()
    q = h.bus.subscribe()
    vara._say("BITRATE (1)  18 bps TX")
    e = await asyncio.wait_for(_mon(q, "speed level 1"), 3)
    assert e["dir"] == "tx" and e["src"] == "W4ERJ" and e["dst"] == "VARA"
    assert e["info"] == "VARA sent at speed level 1, 18 bps"


async def test_bitrate_in_a_session_names_the_other_station(st):
    h, dw, vara = st
    h.station.guard.activity()
    q = h.bus.subscribe()
    await h.station.term_connect(12, "K4BBS")
    await asyncio.wait_for(_next(q, "term", "CONNECTED"), 3)
    vara._say("BITRATE (4)  1200 bps RX")
    e = await asyncio.wait_for(_mon(q, "speed level 4"), 3)
    assert e["dir"] == "rx" and e["src"] == "K4BBS" and e["dst"] == "W4ERJ"


async def test_refused_scheduled_beacon_is_not_logged_as_sent(rig):
    h, dw = rig
    st = h.station
    h.cfg.listen_only = False
    real = st._allowed
    st._allowed = lambda ch, kind, payload: False if ch.key == "pkt" else real(ch, kind, payload)
    now = time.time()
    st._next_beacon["pkt"] = now - 1
    await st._beacon_tick(now)
    rows = [r for r in h.store.recent_log(20) if r["channel"] == "pkt"]
    assert not any(r["text"] == "scheduled beacon sent" for r in rows)
    assert st._next_beacon["pkt"] > now + 60  # still waits a full interval: no retry every minute


async def test_sent_scheduled_beacon_is_logged(rig):
    h, dw = rig
    st = h.station
    now = time.time()
    st._next_beacon["pkt"] = now - 1
    await st._beacon_tick(now)
    await until(lambda: any(f.dst == "BEACON" for _, f in dw.tx))
    assert any(r["channel"] == "pkt" and r["text"] == "scheduled beacon sent" for r in h.store.recent_log(20))
