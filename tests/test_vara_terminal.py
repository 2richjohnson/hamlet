"""VARA in the Terminal (Rich, 2026-12-28: "add some vara specific chat or connect or other commands to the terminal").

Connect at a narrower bandwidth for this one call (VarAC stations mostly run 500 Hz), Abort, the link's state while
connected (S/N, speed, bytes still to send), and the CQ from the Terminal. Wider than the mode's own bandwidth is
refused: the compliance guard judges the band segment from the mode's bandwidth, so that must stay the widest.
"""
import asyncio

import pytest

from test_station import _next, until
from test_vara import make, st  # noqa: F401  (fixture)


async def test_connect_at_500_then_back_to_the_modes_bandwidth(st):
    h, dw, vara = st
    h.station.guard.activity()
    q = h.bus.subscribe()
    await h.station.term_connect(12, "K4VAC", bw=500)
    await asyncio.wait_for(_next(q, "term", "CONNECTED"), 3)
    i = vara.cmds.index("CONNECT W4ERJ K4VAC")
    assert "BW500" in vara.cmds[:i]
    assert h.station.vara_state["vara"]["bw_now"] == 500
    await h.station.term_close("K4VAC")
    await asyncio.wait_for(_next(q, "term", "DISCONNECTED"), 3)
    await until(lambda: "BW2300" in vara.cmds[i:])
    assert h.station.vara_state["vara"]["bw_now"] == 2300


async def test_bandwidth_back_after_no_answer(st):
    h, dw, vara = st
    h.station.guard.activity()
    vara.answer_calls = False
    q = h.bus.subscribe()
    await h.station.term_connect(12, "K4GONE", bw=500)
    await asyncio.wait_for(_next(q, "term", "No answer"), 3)
    i = vara.cmds.index("CONNECT W4ERJ K4GONE")
    await until(lambda: "BW2300" in vara.cmds[i:])


async def test_wider_than_the_mode_is_refused(st):
    h, dw, vara = st
    h.station.guard.activity()
    with pytest.raises(ValueError, match="Radios"):
        await h.station.term_connect(12, "K4VAC", bw=2750)
    with pytest.raises(ValueError, match="500, 2300 or 2750"):
        await h.station.term_connect(12, "K4VAC", bw=1000)
    assert not any(c.startswith("CONNECT ") for c in vara.cmds)


async def test_bandwidth_is_vara_only(st):
    h, dw, vara = st
    with pytest.raises(ValueError, match="VARA"):
        await h.station.term_connect(2, "K4PKT", bw=500)


async def test_abort_drops_the_link_at_once(st):
    h, dw, vara = st
    h.station.guard.activity()
    q = h.bus.subscribe()
    await h.station.term_connect(12, "K4BBS")
    await asyncio.wait_for(_next(q, "term", "CONNECTED"), 3)
    await h.station.term_close("K4BBS", abort=True)
    await asyncio.wait_for(_next(q, "term", "DISCONNECTED"), 3)
    assert "ABORT" in vara.cmds and "DISCONNECT" not in vara.cmds


async def test_link_state_while_connected(st):
    h, dw, vara = st
    h.station.guard.activity()
    q = h.bus.subscribe()
    await h.station.term_connect(12, "K4BBS")
    await asyncio.wait_for(_next(q, "term", "CONNECTED"), 3)
    vara._say("SN -4.5")
    vara._say("BITRATE (3) 1219 bps")
    await until(lambda: h.station.vara_state["vara"].get("sn") == -4.5)
    await h.station.term_send("K4BBS", "L")
    await until(lambda: "buffer" in h.station.vara_state["vara"])
    s = h.station.status()["vara"]["vara"]
    assert s["remote"] == "K4BBS" and "1219" in s["bitrate"]


def test_api_takes_the_bandwidth():
    from hamlet.web.api import ConnectReq
    assert ConnectReq(port=12, call="K4VAC", bw=500).bw == 500
    assert ConnectReq(port=12, call="K4VAC").bw is None
