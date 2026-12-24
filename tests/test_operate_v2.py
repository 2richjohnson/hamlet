"""Operate v2 (one pane per radio) and the read-only Switchboard.

- APRS joins Operate: the sysop messages a station straight from its radio's pane (kind "sysop", retried until
  acked like every APRS message), and STOP TX on that pane cancels what's still queued on it.
- The Switchboard shows what HAMLET is doing for others: CALLs in progress, today's calls, auto-replies and mail.
- The Operate layout (side by side / one radio at a time) is a console setting kept in hamlet.toml.
"""
import asyncio

from fastapi.testclient import TestClient

from hamlet.web.api import create_app
from test_station import aprs_msgs_to, rig, until  # noqa: F401  (fixture)


async def test_aprs_message_from_operate_is_sent_and_retried(rig):
    h, dw = rig
    ok, why = await h.station.operate_send("aprs", "k4lmn-9", "Here. Sat 0800 at the usual?")
    assert ok, why
    await until(lambda: aprs_msgs_to(dw, "K4LMN-9"))
    _, f = aprs_msgs_to(dw, "K4LMN-9")[0]
    assert b"Here. Sat 0800 at the usual?{" in f.info and f.src == "W4ERJ-10"
    assert h.station.guard.state() == "attended"  # typing in Operate = at the console


async def test_aprs_needs_a_station(rig):
    h, dw = rig
    ok, why = await h.station.operate_send("aprs", "", "CQ")
    assert not ok and "station" in why
    await asyncio.sleep(0.2)
    assert not aprs_msgs_to(dw, "")


async def test_long_aprs_text_is_split_into_messages(rig):
    h, dw = rig
    ok, _ = await h.station.operate_send("aprs", "K4LMN-9", "word " * 30)
    assert ok
    assert sum(len(q) for q in h.station.outbox.values()) >= 2


async def test_stop_on_the_aprs_pane_cancels_what_is_queued(rig):
    h, dw = rig
    h.cfg.retry_schedule = [30, 30]  # keep them queued
    await h.station.operate_send("aprs", "K4LMN-9", "one")
    await h.station.operate_send("aprs", "K4LMN-9", "two")
    q = h.bus.subscribe()
    await h.station.operate_stop("aprs")
    assert not any(m.channel.key == "aprs" for d in h.station.outbox.values() for m in d)
    evs = [q.get_nowait() for _ in range(q.qsize())]
    assert any(e["type"] == "aprs_failed" and e.get("reason") == "cancelled from Operate" for e in evs)


def test_api_operate_allows_aprs_and_switchboard(rig):
    h, dw = rig
    c = TestClient(create_app(h))
    r = c.get("/api/operate/aprs")
    assert r.status_code == 200 and r.json()["kind"] == "aprs"
    assert c.get("/api/operate/pkt").status_code == 400  # packet stays in Terminal
    h.store.log("call", "call", "CALL N0XYZ from K1ABC: aprs APRS 144.390")
    h.store.log("js8", "auto", "W4ERJ -> KD4AAA: SNR -12 dB (JF8Call auto-reply)")
    h.store.log("aprs", "beacon", "scheduled beacon sent")  # not Switchboard business
    h.store.add_message("KD4AAA", "W4ERJ", "hi rich", "js8")
    sb = c.get("/api/switchboard").json()
    kinds = [t["what"] for t in sb["today"]]
    assert "CALL" in kinds and "Auto-reply" in kinds and "Message" in kinds and "beacon" not in str(sb["today"])
    assert sb["live"] == [] and sb["settings"]["calls_per_hour"] == 3
    call = next(t for t in sb["today"] if t["what"] == "CALL")
    assert call["detail"] == "K1ABC called N0XYZ" and call["result"] == "asked him on APRS 144.390"
    msg = next(t for t in sb["today"] if t["what"] == "Message")
    assert "KD4AAA" in msg["detail"] and msg["result"] == "held"


def test_call_log_lines_read_in_plain_words():
    from hamlet.web.api import _call_words
    assert _call_words("CALL KD4AAA from K4LMN-9: js8 JS8 7.078 attended (local/remote control, §97.109)") == \
        ("K4LMN-9 called KD4AAA", "asked him on JS8 7.078")
    assert _call_words("CALL KD4AAA from K4LMN-9: js8 JS8 7.078 7.078 MHz is outside the segments")[1] == "asked him on JS8 7.078"
    assert _call_words("CALL KD4AAA from K4LMN-9: held JS8 7.078 7.078 MHz is outside")[1] == \
        "waiting for you (Needs you): he was heard on JS8 7.078"
    assert _call_words("CALL W2CCC from K4LMN-9: none") == ("K4LMN-9 called W2CCC", "not heard here: offered to take a message")
    assert _call_words("CALL W2CCC from K4LMN-9: here APRS 144.390") == ("K4LMN-9 called W2CCC", "on the same mode: told to call him direct")
    assert _call_words("CALL W2CCC from K4LMN-9: far JS8 7.078 not heard lately")[1] == "last heard on JS8 7.078, not lately: offered a message"
    assert _call_words("KD4AAA said yes to K4LMN-9") == ("KD4AAA said yes to K4LMN-9", "")
    assert _call_words("no answer from KD4AAA for K4LMN-9 (timed out)") == ("no answer from KD4AAA for K4LMN-9", "timed out")


def test_switchboard_lists_calls_in_progress(rig):
    h, dw = rig
    h.station.calls.locate = lambda target, ch: __import__("hamlet.calls", fromlist=["Where"]).Where(
        "aprs", "APRS 144.390", 0, True, channel="aprs", dest="N0XYZ-7")
    h.station.calls.probe = lambda w, text, on_fail=None: True
    h.station.calls.request("K1ABC-7", "N0XYZ", "aprs")
    live = TestClient(create_app(h)).get("/api/switchboard").json()["live"]
    assert live and live[0]["caller"] == "K1ABC-7" and live[0]["target"] == "N0XYZ"


def test_operate_layout_is_a_console_setting(rig):
    h, dw = rig
    c = TestClient(create_app(h))
    assert c.put("/api/console", json={"op_layout": "one"}).status_code == 200
    assert 'op_layout = "one"' in h.cfg.path.read_text()
    assert c.get("/api/state").json()["console"]["op_layout"] == "one"
    assert c.put("/api/console", json={"op_layout": "grid"}).status_code == 400
    assert c.get("/api/state").json()["console"]["op_listen"] is True  # listen-only panes shown by default
    assert c.put("/api/console", json={"op_listen": False}).status_code == 200
    assert "op_listen = false" in h.cfg.path.read_text() and c.get("/api/state").json()["console"]["op_listen"] is False
