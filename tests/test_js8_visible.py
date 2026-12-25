"""'Be visible on JS8 while I'm at the console' (Rich, 2026-12-25).

Nobody sends SNR? to a station they don't know is on, and in JS8 they find out from its heartbeat. With
`[switchboard] js8_visible = true` and the sysop attended, HAMLET:
- sends a heartbeat every `js8_hb_min` minutes (default 30) on each JS8 mode that can transmit;
- acknowledges other stations' heartbeats ("HEARTBEAT SNR -11"), one per station per 10 min, never while
  directed traffic is on the band, never acks of acks or relayed heartbeats.
Unattended (or switched off) it does neither: an unattended answer to an automatic heartbeat isn't a reply to a
person (§97.221(c)). Directed SNR?/GRID?... are answered either way, as before.
"""
import asyncio
import time

from fastapi.testclient import TestClient

from hamlet.web.api import create_app
from test_js8_autoreply import jf8  # noqa: F401  (fixture)
from test_links import until


def hbs(fake):
    return [m for m in fake.cmds if m.get("cmd") == "tx.hb"]


def on(h, attended=True):
    h.cfg.switchboard["js8_visible"] = True
    h.station.guard.state = (lambda: "attended") if attended else (lambda: "unattended")


async def test_heartbeat_every_half_hour_while_attended(jf8):
    h, fake = jf8
    on(h)
    t = time.time()
    h.station.js8_visible_tick(t)
    await until(lambda: hbs(fake))
    h.station.js8_visible_tick(t + 29 * 60)
    await asyncio.sleep(0.3)
    assert len(hbs(fake)) == 1
    h.station.js8_visible_tick(t + 31 * 60)
    await until(lambda: len(hbs(fake)) == 2)
    assert any(r["kind"] == "auto" and "heartbeat" in r["text"] for r in h.store.recent_log(20))


async def test_no_heartbeat_unattended_or_switched_off(jf8):
    h, fake = jf8
    on(h, attended=False)
    h.station.js8_visible_tick(time.time())
    h.cfg.switchboard["js8_visible"] = False
    h.station.guard.state = lambda: "attended"
    h.station.js8_visible_tick(time.time() + 3600)
    await asyncio.sleep(0.3)
    assert hbs(fake) == []


async def test_heartbeats_are_acknowledged_while_attended(jf8):
    h, fake = jf8
    on(h)
    await fake.decoded("K0TFW", "@HB", "HEARTBEAT EN35", type_name="Heartbeat", snr=-11)
    await until(lambda: fake.sent_text())
    assert fake.sent_text() == ["K0TFW HEARTBEAT SNR -11"]
    await fake.decoded("K0TFW", "@HB", "HEARTBEAT EN35", type_name="Heartbeat", snr=-9)  # again, 10 min rule
    await asyncio.sleep(0.4)
    assert len(fake.sent_text()) == 1


async def test_no_ack_unattended_or_off(jf8):
    h, fake = jf8
    on(h, attended=False)
    await fake.decoded("K0TFW", "@HB", "HEARTBEAT EN35", type_name="Heartbeat")
    h.cfg.switchboard["js8_visible"] = False
    h.station.guard.state = lambda: "attended"
    await fake.decoded("N5ATK", "@HB", "HEARTBEAT EM12", type_name="Heartbeat")
    await asyncio.sleep(0.4)
    assert fake.sent_text() == []


async def test_acks_and_relays_are_not_acknowledged(jf8):
    h, fake = jf8
    on(h)
    await fake.decoded("KI6HQT", "K0TFW", "HEARTBEAT SNR -21", type_name="Heartbeat")
    await fake.decoded("VE6JXN", "@HB", "HEARTBEAT EM29 >K1ABC", type_name="Heartbeat")
    await asyncio.sleep(0.4)
    assert fake.sent_text() == []


async def test_not_while_a_directed_message_is_coming_in(jf8):
    h, fake = jf8
    on(h)
    await fake.decoded("N0XYZ", "KX4ZZZ", "GE OM HOW COPY")
    await fake.decoded("K0TFW", "@HB", "HEARTBEAT EN35", type_name="Heartbeat")
    await asyncio.sleep(0.4)
    assert fake.sent_text() == []


def test_switchboard_switch(jf8):
    h, fake = jf8
    c = TestClient(create_app(h))
    s = c.get("/api/switchboard").json()["settings"]
    assert s["js8_visible"] is False and s["js8_hb_min"] == 30
    assert c.put("/api/switchboard/settings", json={"js8_visible": True}).status_code == 200
    assert h.cfg.switchboard["js8_visible"] is True and "js8_visible = true" in h.cfg.path.read_text()
