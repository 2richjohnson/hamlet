"""Alternating beacons: a mode's beacon can hold a few texts, sent in turn.

Rich, 2026-12-25: "is it possible to alternate beacon messages? I'm thinking i'd like one that says 'Check out HAMLET
multimode at w4erj.com'". The first text stays in `status` (APRS) / `beacon` (packet); the others go in
`status_more` / `beacon_more`, so older hamlet.toml files keep working. The console's Beacon box takes one per line.
"""
from fastapi.testclient import TestClient

from hamlet.config import parse_config as load_config_text
from hamlet.web.api import create_app
from test_station import CFG, rig, until  # noqa: F401  (fixture)

AD = "Check out HAMLET multimode at w4erj.com"


def statuses(dw):
    return [f.info[1:].decode() for _, f in dw.tx if f.info.startswith(b">")]


def test_config_reads_the_extra_texts():
    cfg = load_config_text(CFG.format(kiss=1, agw=2).replace(
        "status_every = 30", f'status_every = 30\nstatus_more = ["{AD}"]'))
    assert cfg.channel("aprs").status_more == [AD]


async def test_status_beacons_take_turns(rig):
    h, dw = rig
    ch = h.cfg.channel("aprs")
    first = ch.status
    ch.status_more = [AD]
    for n in (1, 2, 3):
        await h.station.beacon_now("aprs")
        await until(lambda: len(statuses(dw)) >= n)
    assert statuses(dw) == [first, AD, first]


async def test_one_text_is_sent_every_time(rig):
    h, dw = rig
    for n in (1, 2):
        await h.station.beacon_now("aprs")
        await until(lambda: len(statuses(dw)) >= n)
    assert len(set(statuses(dw))) == 1


def test_console_saves_one_text_per_line(rig):
    h, dw = rig
    c = TestClient(create_app(h))
    r = c.put("/api/channel/aprs/beacon", json={"text": f"HAMLET W4ERJ-10: msg ?=menu\n{AD}\n\n", "every": 30})
    assert r.status_code == 200, r.text
    ch = h.cfg.channel("aprs")
    assert ch.status == "HAMLET W4ERJ-10: msg ?=menu" and ch.status_more == [AD]
    toml = h.cfg.path.read_text()
    assert f'status_more = ["{AD}"]' in toml
    assert c.get("/api/state").json()["channels"][0]["status_more"] == [AD]
    # back to one text: the extras are cleared
    assert c.put("/api/channel/aprs/beacon", json={"text": "only one", "every": 30}).status_code == 200
    assert h.cfg.channel("aprs").status_more == [] and "status_more = []" in h.cfg.path.read_text()


def test_each_line_is_checked(rig):
    h, dw = rig
    c = TestClient(create_app(h))
    r = c.put("/api/channel/aprs/beacon", json={"text": "fine\n" + "x" * 63, "every": 30})
    assert r.status_code == 400 and "62" in r.text
    r = c.put("/api/channel/aprs/beacon", json={"text": "\n".join(f"text {i}" for i in range(6)), "every": 30})
    assert r.status_code == 400 and "5" in r.text
