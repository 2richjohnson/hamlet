"""Operate window: the sysop chatting on fldigi and JS8 channels from the console."""
import asyncio

from fastapi.testclient import TestClient

from hamlet.web.api import create_app
from test_keyboard_station import kb, make  # noqa: F401  (fixture)
from test_station import until


async def test_free_text_cq_goes_out_as_typed_with_our_call(kb):
    h, fake, rig = kb
    ok, why = await h.station.operate_send("psk", "", "CQ CQ CQ")
    assert ok, why
    await until(lambda: fake.sent, timeout=10)
    assert fake.sent[0] == "CQ CQ CQ de W4ERJ"
    await until(lambda: rig.cmds and rig.cmds[-1].startswith("T 0"), timeout=5)
    assert any(c.startswith("T 1") for c in rig.cmds)
    assert h.station.guard.state() == "attended"   # typing in the Operate window = at the console


async def test_addressed_text_is_framed(kb):
    h, fake, rig = kb
    ok, _ = await h.station.operate_send("psk", "k1abc", "GM NICE SIGNAL")
    assert ok
    await until(lambda: fake.sent, timeout=10)
    assert fake.sent[0].startswith("K1ABC DE W4ERJ") and "GM NICE SIGNAL" in fake.sent[0]


async def test_refused_when_the_radio_is_elsewhere(kb):
    h, fake, rig = kb
    h.station.guard.actual_mhz = lambda ch: 14.105
    ok, why = await h.station.operate_send("psk", "", "CQ")
    assert not ok and "14.1050" in why
    await asyncio.sleep(0.3)
    assert fake.sent == []


async def test_received_text_is_kept_for_the_window(kb):
    h, fake, rig = kb
    fake.hear("CQ CQ de N3XYZ N3XYZ pse K ")
    await until(lambda: "N3XYZ" in h.station.kb_text.get("psk", ""), timeout=10)


async def test_stop_aborts_and_drops_ptt(kb):
    h, fake, rig = kb
    calls = []
    async def off():
        calls.append("T 0")
    h.station.rig_ptt_off = off
    await h.station.operate_stop("psk")
    assert calls == ["T 0"]


def test_api_rejects_vara_and_packet(tmp_path):
    from hamlet.app import build
    from hamlet.config import load_config
    from test_station import SITE
    (tmp_path / "hamlet.toml").write_text('''[station]
call = "W4ERJ"
[[channel]]
key = "pkt"
name = "Packet"
kind = "packet"
port = 1
call = "W4ERJ-7"
''')
    (tmp_path / "site.txt").write_text(SITE)
    h = build(load_config(tmp_path / "hamlet.toml"), data_dir=tmp_path)
    c = TestClient(create_app(h))
    r = c.get("/api/operate/pkt")
    assert r.status_code == 400 and "Terminal" in r.json()["detail"]
    assert c.get("/api/operate/nope").status_code == 404
