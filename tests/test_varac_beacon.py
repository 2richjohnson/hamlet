"""VarAC beacons and 500 Hz on VarAC calling frequencies (Rich, 2026-12-28: "do item 1 and 500hz fix").

A VarAC *advanced beacon* is a 20-byte KISS frame, command 2, sent through the VARA modem's KISS port as an
unconnected broadcast: '2', '0', a status letter ('@' + service bits; '@' = none claimed), a 6-character grid, the
callsign, space padded. VarAC stations list it under "last heard beacons". VarAC's code of behaviour: 500 Hz on the
calling frequencies and their slots (5 each side, 750 Hz apart), beacons no more often than every 15 minutes and only
after 30 s of clear frequency. Rich's rule: no automatic VARA transmissions while unattended. Like a CQ, a CW ID follows.
"""
import asyncio
import time

import pytest

from hamlet.app import build
from hamlet.config import ConfigError, load_config, parse_config
from hamlet.sim.fakedw import FakeDirewolf
from hamlet.sim.fakevara import FakeVara
from hamlet.vara import kiss_frame, on_varac_calling, varac_beacon_payload
from test_station import SITE, until
from test_vara import CFG


def test_payload():
    p = varac_beacon_payload("W4ERJ", "EM93cs")
    assert p == b"20@EM93csW4ERJ      " and len(p) == 20
    assert varac_beacon_payload("w4erj", "em93") == b"20@EM93llW4ERJ      "  # 4-char grid: middle of the square
    with pytest.raises(ValueError):
        varac_beacon_payload("W4ERJ", "")


def test_kiss_frame_escapes():
    assert kiss_frame(2, b"A\xc0B\xdbC") == b"\xc0\x02A\xdb\xdcB\xdb\xddC\xc0"


def test_calling_frequencies_and_slots():
    assert on_varac_calling(14.105) and on_varac_calling(7.105) and on_varac_calling(3.595)
    assert on_varac_calling(14.10875)  # slot +5
    assert on_varac_calling(14.10125)  # slot -5
    assert not on_varac_calling(14.110) and not on_varac_calling(7.078) and not on_varac_calling(None)


def test_config():
    base = CFG.format(kiss=1, agw=2, vport=8300, freq="14.105 USB", bw=2300, extra="")
    ch = parse_config(base).channel("vara")
    assert ch.kiss_port == 8100 and ch.varac_every == 0
    assert parse_config(base.replace("api_port = 8300", "api_port = 8300\nvarac_every = 30")).channel("vara").varac_every == 30
    with pytest.raises(ConfigError, match="15"):
        parse_config(base.replace("api_port = 8300", "api_port = 8300\nvarac_every = 5"))


def test_xara_opens_its_kiss_port():
    from hamlet.supervisor import xara_args
    cfg = parse_config(CFG.format(kiss=1, agw=2, vport=8300, freq="14.105 USB", bw=2300, extra=""))
    a = xara_args(cfg, cfg.channel("vara"))
    assert a[a.index("--kiss-port") + 1] == "8100"


async def make(tmp_path, freq="14.105 USB", extra_ch=""):
    dw, vara = FakeDirewolf(), FakeVara()
    await dw.start()
    await vara.start()
    text = CFG.format(kiss=dw.kiss_port, agw=dw.agw_port, vport=vara.port, freq=freq, bw=2300, extra="")
    text = text.replace(f"api_port = {vara.port}", f"api_port = {vara.port}\nkiss_port = {vara.kiss_port}{extra_ch}")
    (tmp_path / "hamlet.toml").write_text(text)
    (tmp_path / "site.txt").write_text(SITE)
    h = build(load_config(tmp_path / "hamlet.toml"), data_dir=tmp_path)
    h.station.vara_check_s = 0.05
    h.station.id_grace_s = 0
    await h.station.start()
    await until(lambda: h.station.agw_up and h.station.vara["vara"].up, timeout=10)
    return h, dw, vara


@pytest.fixture
async def vb(tmp_path):
    h, dw, vara = await make(tmp_path)
    yield h, dw, vara
    await h.station.stop()
    await dw.stop()
    await vara.stop()


async def test_manual_beacon_goes_at_500_on_the_calling_frequency(vb):
    h, dw, vara = vb
    h.station.guard.activity()
    ok, why = await h.station.varac_beacon(h.cfg.channel("vara"), manual=True)
    assert ok, why
    await until(lambda: vara.kiss)
    cmd, payload = vara.kiss[0]
    assert cmd == 2 and payload == b"20@EM93llW4ERJ      "
    i = vara.cmds.index("BW500")
    await until(lambda: "BW2300" in vara.cmds[i:])  # back to the mode's bandwidth after PTT off
    assert any(r["kind"] == "beacon" and "VarAC beacon" in r["text"] for r in h.store.recent_log(20))


async def test_cq_on_the_calling_frequency_is_500(vb):
    h, dw, vara = vb
    h.station.guard.activity()
    await h.station.beacon_now("vara", manual=True)
    await until(lambda: any(c.startswith("CQFRAME") for c in vara.cmds))
    assert "CQFRAME W4ERJ 500" in vara.cmds


async def test_cq_off_the_calling_frequency_keeps_the_modes_bandwidth(tmp_path):
    h, dw, vara = await make(tmp_path, freq="14.090 USB")  # a 2300 Hz spot off the VarAC slots
    try:
        h.station.guard.activity()
        await h.station.beacon_now("vara", manual=True)
        await until(lambda: any(c.startswith("CQFRAME") for c in vara.cmds))
        assert "CQFRAME W4ERJ 2300" in vara.cmds
    finally:
        await h.station.stop()
        await dw.stop()
        await vara.stop()


async def test_busy_frequency_refuses(vb):
    h, dw, vara = vb
    h.station.guard.activity()
    vara._say("BUSY ON")
    await until(lambda: h.station.vara_state["vara"].get("busy"))
    ok, why = await h.station.varac_beacon(h.cfg.channel("vara"), manual=True)
    assert not ok and "busy" in why
    assert not vara.kiss


async def test_scheduled_only_attended_clear_and_every_15_min(tmp_path):
    h, dw, vara = await make(tmp_path, extra_ch="\nvarac_every = 15")
    st = h.station
    try:
        now = time.time()
        st.guard.release()
        await st._varac_tick(now)
        assert not vara.kiss  # unattended: never
        st.guard.activity()
        st._vara_busy_at["vara"] = time.time() - 10
        await st._varac_tick(time.time())
        assert not vara.kiss  # frequency used 10 s ago: wait for 30 s clear
        st._vara_busy_at["vara"] = time.time() - 40
        await st._varac_tick(time.time())
        await until(lambda: len(vara.kiss) == 1)
        await st._varac_tick(time.time() + 60)
        await asyncio.sleep(0.2)
        assert len(vara.kiss) == 1  # not again for 15 minutes
    finally:
        await st.stop()
        await dw.stop()
        await vara.stop()
