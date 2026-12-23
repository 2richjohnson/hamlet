"""HF packet from the SDR monitor Pi: a receive-only packet mode whose Direwolf runs on another computer.

HAMLET reads its KISS port and treats what it hears like any packet mode's frames (monitor, heard list, map), but
never transmits through it, never answers on it, and leaves the station's own Direwolf setup untouched.
"""
import asyncio

import pytest

from hamlet.app import build
from hamlet.config import load_config
from hamlet.sim.fakedw import FakeDirewolf

CFG = """
[station]
call = "W4ERJ"
grid = "EM93"

[tnc]
host = "127.0.0.1"
kiss_port = {kiss}
agw_port = {agw}

[[channel]]
key = "pkt"
name = "Packet 145.010"
kind = "packet"
port = 1
call = "W4ERJ-7"

[[channel]]
key = "pktsdr"
name = "HF packet 20 m (SDR monitor)"
kind = "packet"
port = 16
call = "W4ERJ-7"
freq = "14.105 LSB"
modem = 300
host = "127.0.0.1"
api_port = {rkiss}
remote = true
receive_only = true
"""


async def until(pred, timeout=5.0):
    t = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < t:
        if pred():
            return True
        await asyncio.sleep(0.02)
    raise AssertionError("condition not met in time")


@pytest.fixture
async def rig(tmp_path):
    local, monitor = FakeDirewolf(), FakeDirewolf()
    await local.start()
    await monitor.start()
    (tmp_path / "hamlet.toml").write_text(CFG.format(kiss=local.kiss_port, agw=local.agw_port, rkiss=monitor.kiss_port))
    (tmp_path / "site.txt").write_text("=== root\nW4ERJ hamlet\n")
    cfg = load_config(tmp_path / "hamlet.toml")
    h = build(cfg, data_dir=tmp_path)
    await h.station.start()
    await until(lambda: h.station.kiss_up and h.station.remote_kiss.get("pktsdr"), timeout=15)
    yield h, local, monitor
    await h.station.stop()
    await local.stop()
    await monitor.stop()


def test_remote_packet_mode_is_not_a_local_direwolf_mode(tmp_path):
    from hamlet.config import parse_config
    c = parse_config(CFG.format(kiss=8001, agw=8000, rkiss=9001), tmp_path / "hamlet.toml")
    sdr = c.channel("pktsdr")
    assert sdr.remote and not sdr.uses_direwolf
    assert [ch.key for _, g in c.dw_channels() for ch in g] == ["pkt"]  # the local Direwolf config doesn't change


async def test_heard_on_the_monitor_shows_up_and_is_never_answered(rig):
    h, local, monitor = rig
    await monitor.rx_raw(0, "K1ABC-7", "W4ERJ-7", b"hello from 20 m")
    await monitor.rx_raw(0, "N0XYZ", "HAMLET", b"HELLO")  # would get a reply on a normal packet mode
    await until(lambda: any(r["call"] == "K1ABC-7" and r["channel"] == "pktsdr" for r in h.station.store.heard()))
    await asyncio.sleep(1.0)
    assert monitor.tx == [] and local.tx == []  # nothing transmitted anywhere


async def test_status_reports_the_remote_kiss_link(rig):
    h, _, monitor = rig
    assert h.station.status()["remote_kiss"]["pktsdr"] is True
    await monitor.stop()
    await until(lambda: h.station.status()["remote_kiss"]["pktsdr"] is False)
