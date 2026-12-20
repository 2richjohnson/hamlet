"""JS8Call as a modem: hamlet <-> JS8Call TCP JSON API, tested against a fake JS8Call."""
import asyncio

import pytest

from hamlet.app import build
from hamlet.config import parse_config
from hamlet.js8 import parse_directed
from hamlet.sim.fakejs8 import FakeJS8Call
from test_station import until

CFG = """
[station]
call = "W4ERJ"
grid = "EM93"

[tnc]
host = "127.0.0.1"
kiss_port = 1
agw_port = 1

[[channel]]
key = "js8"
name = "JS8 20m"
kind = "js8"
call = "W4ERJ"
freq = "14.078"
host = "127.0.0.1"
api_port = {port}
"""
SITE = "=== root\nW4ERJ hamlet: 1=News\nWelcome.\n=> 1 news News\n=== news\nNEWS: quiet. 0=Menu\n"


def test_parse_directed_free_text():
    d = parse_directed({"FROM": "K4ABC", "TO": "W4ERJ", "CMD": " ", "TEXT": "K4ABC: W4ERJ MENU \u2662 "})
    assert (d.frm, d.to, d.cmd, d.text) == ("K4ABC", "W4ERJ", "", "MENU")


def test_parse_directed_js8_msg_with_to():
    d = parse_directed({"FROM": "K4ABC", "TO": "W4ERJ", "CMD": " MSG", "TEXT": "K4ABC: W4ERJ MSG TO:N0XYZ SEE YOU SUNDAY \u2662"})
    assert d.cmd == "MSG" and d.text == "TO:N0XYZ SEE YOU SUNDAY"


@pytest.fixture
async def js8rig(tmp_path):
    fake = FakeJS8Call()
    await fake.start()
    (tmp_path / "site.txt").write_text(SITE)
    cfg = parse_config(CFG.format(port=fake.port))
    h = build(cfg, tmp_path)
    await h.station.start()
    await until(lambda: h.station.js8_up, timeout=15)
    yield h, fake
    await h.station.stop()
    await fake.stop()


async def test_directed_query_gets_card_reply(js8rig):
    h, fake = js8rig
    await fake.directed("K4ABC", "W4ERJ", "MENU")
    await until(lambda: fake.sent)
    assert fake.sent[0] == "K4ABC W4ERJ HAMLET 1-NEWS"  # JS8 has no : or = (its alphabet), so they're adapted


async def test_numbered_choice_over_js8(js8rig):
    h, fake = js8rig
    await fake.directed("K4ABC", "W4ERJ", "1")
    await until(lambda: fake.sent)
    assert fake.sent[0].startswith("K4ABC NEWS QUIET")


async def test_js8_msg_is_stored_without_extra_reply(js8rig):
    h, fake = js8rig
    await fake.directed("K4ABC", "W4ERJ", "TO:N0XYZ SEE YOU SUNDAY", cmd="MSG")
    await fake.directed("K4ABC", "W4ERJ", "HELLO RICH", cmd="MSG")
    await until(lambda: len(h.store.all_messages()) == 2)
    assert h.store.inbox("N0XYZ")[0]["text"] == "SEE YOU SUNDAY" and h.store.inbox("N0XYZ")[0]["via"] == "js8"
    assert h.store.inbox("W4ERJ")[0]["text"] == "HELLO RICH"
    await asyncio.sleep(0.3)
    assert fake.sent == []  # JS8Call's own ACK covers it; save airtime


async def test_ignores_js8_native_commands_groups_and_others(js8rig):
    h, fake = js8rig
    await fake.directed("K4ABC", "W4ERJ", "", cmd="SNR?")
    await fake.directed("K4ABC", "W4ERJ", "", cmd="HEARTBEAT")
    await fake.directed("K4ABC", "@ALLCALL", "MENU")
    await fake.directed("K4ABC", "N0XYZ", "MENU")
    await asyncio.sleep(0.4)
    assert fake.sent == []


async def test_spots_land_on_heard_map(js8rig):
    h, fake = js8rig
    await fake.spot("W8NHF", "EN81", snr=-12)
    await until(lambda: any(s["call"] == "W8NHF" for s in h.heard.snapshot(6)["stations"]))
    s = next(s for s in h.heard.snapshot(6)["stations"] if s["call"] == "W8NHF")
    assert s["type"] == "js8" and s["grid"] == "EN81" and s["direct"] and s["lat"] == 41.5


async def test_sysop_can_send_js8_message(js8rig):
    h, fake = js8rig
    route = await h.station.send_message("K4ABC", "Sked 2100Z?", route="js8")
    assert route == "js8"
    await until(lambda: fake.sent)
    assert fake.sent[0] == "K4ABC SKED 2100Z?"



async def test_operate_window_sends_allcall_and_directed(js8rig):
    h, fake = js8rig
    ok, why = await h.station.operate_send("js8", "", "cq cq em93")
    assert ok, why
    await until(lambda: fake.sent)
    assert fake.sent[-1] == "@ALLCALL CQ CQ EM93"
    ok, _ = await h.station.operate_send("js8", "k4abc", "gm")
    await until(lambda: len(fake.sent) >= 2)
    assert ok and fake.sent[-1] == "K4ABC GM"
    assert h.station.guard.state() == "attended"
    h.station.guard.actual_mhz = lambda ch: 7.105
    ok, why = await h.station.operate_send("js8", "", "CQ")
    assert not ok and "not a JS8 frequency" in why
