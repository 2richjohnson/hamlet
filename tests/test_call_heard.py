"""CALL finds JS8 stations HAMLET heard working someone else, not only those who called us.

Rich, 2026-12-25: "CALL K0TFW" from APRS answered "not there" while the 991 was decoding K0TFW on JS8 and the map
showed him. The map records every JS8 decode, but the heard list CALL uses only took stations addressed to us.
"""
import pytest

from hamlet.app import build
from hamlet.config import load_config
from hamlet.sim.fakejf8 import FakeJF8Call
from test_links import CFG, SITE, until

SDR = """
[[channel]]
key = "js8sdr"
name = "SDR JS8"
kind = "js8"
driver = "jf8call"
url = "{url}"
receive_only = true
"""


async def _rig(tmp_path, extra=""):
    fake = FakeJF8Call()
    await fake.start()
    (tmp_path / "site.txt").write_text(SITE)
    (tmp_path / "hamlet.toml").write_text(CFG.format(driver="jf8call", url=fake.url, port=0) + extra.format(url=fake.url))
    h = build(load_config(tmp_path / "hamlet.toml"), data_dir=tmp_path)
    h.station.guard.state = lambda: "unattended"
    await h.station.start()
    await until(lambda: h.station.js8_up)
    return h, fake


@pytest.fixture
async def rig(tmp_path):
    h, fake = await _rig(tmp_path)
    yield h, fake
    await h.station.stop()
    await fake.stop()


async def test_a_js8_station_working_someone_else_is_heard(rig):
    h, fake = rig
    await fake.decoded("K0TFW", "KX4ZZZ", "SNR -05")
    await until(lambda: h.store.last_heard("K0TFW"))
    assert h.store.last_heard("K0TFW")["channel"] == "js8"


async def test_a_js8_heartbeat_is_heard(rig):
    h, fake = rig
    await fake.decoded("K0TFW", "@HB", "HEARTBEAT EM29", type_name="Heartbeat")
    await until(lambda: h.store.last_heard("K0TFW"))


async def test_call_finds_him_on_js8(rig):
    h, fake = rig
    await fake.decoded("K0TFW", "KX4ZZZ", "SNR -05")
    await until(lambda: h.store.last_heard("K0TFW"))
    w = h.station._call_locate("K0TFW", "aprs")
    assert w.how == "js8" and w.channel == "js8" and w.dest == "K0TFW"


async def test_heard_only_on_the_sdr_is_called_from_the_radio_that_can_transmit(tmp_path):
    h, fake = await _rig(tmp_path, SDR)
    try:
        h.store.saw("K0TFW", "js8")
        h.store._q("UPDATE heard SET ts = ts - 600 WHERE call='K0TFW'")  # the radio heard him 10 min ago ...
        h.store.saw("K0TFW", "js8sdr")                                  # ... the SDR just now
        w = h.station._call_locate("K0TFW", "aprs")
        assert w.how == "js8" and w.channel == "js8"
    finally:
        await h.station.stop()
        await fake.stop()


async def test_the_map_counts_too(rig):
    """Stations the map heard (before HAMLET kept JS8 hearings for CALL) are found as well."""
    h, fake = rig
    h.station.heard.observe_js8("js8", "K0TFW", "EN35", -11, "SNR -05")
    assert h.store.last_heard("K0TFW") is None
    w = h.station._call_locate("K0TFW", "aprs")
    assert w.how == "js8" and w.channel == "js8" and w.dest == "K0TFW"
