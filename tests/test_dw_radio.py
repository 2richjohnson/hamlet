"""One Direwolf channel per radio: a radio's packet and APRS modes share it (they share the sound card, and the radio
runs one mode at a time). HAMLET keeps each mode's own port and files traffic under the mode the radio is on.

The bug this is for (W4ERJ, 2026-12-22): the TidRadio had APRS (port 0) and Packet (port 8) on one AIOC cable. HAMLET
wrote a Direwolf ADEVICE4/CHANNEL 8, which Direwolf 1.7 doesn't have (3 sound cards, channels 0-5), so the packet
mode silently ran on the APRS channel: a connect to KP2L-10 came back "connected on APRS" and the guard hung up.
"""
import asyncio

import pytest

from hamlet.app import build
from hamlet.config import ConfigError, load_config, parse_config
from hamlet.direwolf import direwolf_conf
from hamlet.sim.fakedw import FakeDirewolf

from test_station import SITE, until

CFG = """
[station]
call = "W4ERJ"
grid = "EM93"

[tnc]
host = "127.0.0.1"
kiss_port = {kiss}
agw_port = {agw}

[[channel]]
key = "aprs"
name = "APRS 144.390 (UV-K6)"
kind = "aprs"
port = 0
call = "W4ERJ-10"
freq = "144.390"
path = ["WIDE2-1"]
audio = "plughw:CARD=AllInOneCable,DEV=0"
ptt = "/dev/serial/by-id/usb-AIOC_All-In-One-Cable_7f49404e-if04 DTR -RTS"

[[channel]]
key = "net105"
name = "HF packet (FT-991A)"
kind = "packet"
port = 2
call = "W4ERJ-7"
freq = "14.105 LSB"
modem = 300
audio = "plughw:CARD=CODEC,DEV=0"
ptt = "RIG 2 localhost:4532"

[[channel]]
key = "vhf"
name = "QUANSHENG 2m PACKET"
kind = "packet"
port = 8
call = "W4ERJ-7"
freq = "145.010"
audio = "plughw:CARD=AllInOneCable,DEV=0"
ptt = "/dev/serial/by-id/usb-AIOC_All-In-One-Cable_7f49404e-if04 DTR -RTS"
"""


def cfg_text():
    return CFG.format(kiss=8001, agw=8000)


def test_one_direwolf_channel_per_radio():
    cfg = parse_config(cfg_text())
    assert [(n, [c.key for c in g]) for n, g in cfg.dw_channels()] == [(0, ["aprs", "vhf"]), (2, ["net105"])]
    assert cfg.dw_port(cfg.channel("vhf")) == 0 and cfg.dw_port(cfg.channel("net105")) == 2
    conf = direwolf_conf(cfg)
    assert [ln.split()[0] for ln in conf.splitlines() if ln.startswith("ADEVICE")] == ["ADEVICE0", "ADEVICE1"] and "ADEVICE0 " in conf and "ADEVICE1 " in conf
    assert "CHANNEL 0" in conf and "CHANNEL 2" in conf and "CHANNEL 8" not in conf and "ADEVICE4" not in conf
    assert "APRS 144.390 (UV-K6) + QUANSHENG 2m PACKET" in conf


def test_the_radio_mode_on_the_air_gets_the_traffic():
    cfg = parse_config(cfg_text())
    on_vhf = lambda c: c.key != "aprs"  # noqa: E731  (the guard has APRS off: the radio is on Packet)
    key = lambda c: c.key if c else None  # noqa: E731
    assert key(cfg.from_dw(0, on_vhf)) == "vhf"
    assert key(cfg.from_dw(0, lambda c: c.key != "vhf")) == "aprs"
    assert key(cfg.from_dw(0)) == "aprs"           # nothing known yet: the radio's first mode
    assert key(cfg.from_dw(2, on_vhf)) == "net105"
    assert cfg.from_dw(4) is None


def test_compacted_to_what_direwolf_has():
    cfg = parse_config(cfg_text())
    cfg.channel("net105").port, cfg.channel("vhf").port = 10, 12
    cfg.channel("vhf").audio = "plughw:CARD=Other,DEV=0"   # three radios, ports past Direwolf 1.7's channels 0-5
    assert [n for n, _ in cfg.dw_channels()] == [0, 2, 4]
    conf = direwolf_conf(cfg)
    assert "CHANNEL 4" in conf and "CHANNEL 10" not in conf and "CHANNEL 12" not in conf


def test_one_radio_two_speeds_is_refused_clearly():
    cfg = parse_config(cfg_text().replace('freq = "145.010"', 'freq = "145.010"\nmodem = 9600'))
    with pytest.raises(ConfigError, match="same radio but at different speeds"):
        direwolf_conf(cfg)


@pytest.fixture
async def rig2(tmp_path):
    dw = FakeDirewolf(sim_nodes={"KP2L-10": "KP2L-10 Winlink RMS Packet Node"})
    await dw.start()
    (tmp_path / "hamlet.toml").write_text(CFG.format(kiss=dw.kiss_port, agw=dw.agw_port))
    (tmp_path / "site.txt").write_text(SITE)
    cfg = load_config(tmp_path / "hamlet.toml")
    h = build(cfg, data_dir=tmp_path)
    await h.station.start()
    await until(lambda: h.station.kiss_up and h.station.agw_up and dw.registered, timeout=15)
    yield h, dw
    await h.station.stop()
    await dw.stop()


async def test_connect_from_the_packet_mode_goes_out_on_its_radio_and_stays_up(rig2):
    h, dw = rig2
    h.station.guard.inactive["aprs"] = "UV-K6 is on Packet 145.010"
    seen = []
    dw.listeners.append(seen.append)
    q = h.bus.subscribe()
    await h.station.term_connect(8, "KP2L-10")
    await until(lambda: "KP2L-10" in h.station.terms)
    assert h.station.terms["KP2L-10"].port == 8                       # HAMLET's own port for the mode
    await h.station.term_send("KP2L-10", "?")
    await until(lambda: "?" in dw.node_heard["KP2L-10"])
    assert {e["port"] for e in seen if e.get("kind") == "pkt_to"} == {0}   # on the wire: the radio's Direwolf channel
    await asyncio.sleep(0.3)
    assert not [e for e in _drain(q) if e.get("type") == "guard"]      # no "connected on APRS ... disconnected"


async def test_someone_connecting_in_reaches_the_packet_mode(rig2):
    h, dw = rig2
    h.station.guard.inactive["aprs"] = "UV-K6 is on Packet 145.010"
    assert (0, "W4ERJ-7") in dw.registered
    assert await dw.connect(0, "K4ABC", "W4ERJ-7")
    await until(lambda: "K4ABC" in h.station.sessions)
    assert h.station.sessions["K4ABC"].channel == "vhf"


async def test_heard_on_the_shared_channel_is_filed_under_the_mode_on_the_air(rig2):
    h, dw = rig2
    h.station.guard.inactive["aprs"] = "UV-K6 is on Packet 145.010"
    await dw.rx_raw(0, "KP2L-10", "WL2K", b"[EM93CN] KP2L-10 WinLink RMS Packet Node")
    await until(lambda: h.store.last_heard("KP2L-10") is not None)
    assert h.store.last_heard("KP2L-10")["channel"] == "vhf"
    h.station.guard.inactive.pop("aprs")
    h.station.guard.inactive["vhf"] = "UV-K6 is on APRS 144.390"
    await dw.rx_raw(0, "N0XYZ-9", "APRS", b">mobile")
    await until(lambda: h.store.last_heard("N0XYZ-9") is not None)
    assert h.store.last_heard("N0XYZ-9")["channel"] == "aprs"


async def test_aprs_reply_goes_out_on_the_radio_direwolf_channel(rig2):
    h, dw = rig2
    await dw.rx_aprs(0, "K4ABC", "W4ERJ-10", "?", msgid="7")
    await until(lambda: any(f.info.startswith(b":K4ABC") for _, f in dw.tx))
    assert {p for p, f in dw.tx if f.info.startswith(b":K4ABC")} == {0}


def _drain(q):
    out = []
    while True:
        try:
            out.append(q.get_nowait())
        except asyncio.QueueEmpty:
            return out


def test_refresh_rewrites_only_hamlets_own_direwolf_conf(tmp_path):
    from hamlet.direwolf import refresh_conf
    cfg = parse_config(cfg_text())
    conf = tmp_path / "direwolf.conf"
    cfg.system = {"manage": "systemd-user", "direwolf_conf": str(conf)}
    assert refresh_conf(cfg) == ""                                    # no file yet: hamlet setup's job
    old = "# direwolf.conf generated by `hamlet direwolf-conf` from hamlet.toml\nADEVICE4 hamlet_vhf\nCHANNEL 8\n"
    conf.write_text(old)
    assert refresh_conf(cfg) == "updated"
    assert "CHANNEL 8" not in conf.read_text() and (tmp_path / "direwolf.conf.bak").read_text() == old
    assert refresh_conf(cfg) == ""                                    # already current: no restart
    conf.write_text("# my own direwolf.conf\nADEVICE plughw:1,0\n")
    assert refresh_conf(cfg) == "" and "my own" in conf.read_text()  # hand-made: never touched
    cfg.system = {"manage": "none", "direwolf_conf": str(conf)}
    assert refresh_conf(cfg) == ""


def test_lookup_skips_garbled_calls(tmp_path):
    from hamlet.lookup import Lookup
    from hamlet.store import Store
    calls = []
    lk = Lookup(Store(tmp_path / "s.db"), fetch=lambda url: calls.append(url) or {})
    assert lk.get("VC1 DE") is None and lk.get("") is None and not calls
    lk.get("K4ABC")
    assert calls


async def test_connect_through_a_digipeater(rig2):
    h, dw = rig2
    h.station.guard.inactive["aprs"] = "UV-K6 is on Packet 145.010"
    dw.sim_nodes["K1AJD-7"] = "K1AJD-7 BPQ node. Cmds: ?"
    await h.station.term_connect(8, "k1ajd-7", ["kp2l-10"])
    await until(lambda: "K1AJD-7" in h.station.terms)
    assert dw.via == ["KP2L-10"] and h.station.terms["K1AJD-7"].port == 8
    with pytest.raises(ValueError):
        await h.station.term_connect(8, "K1AJD-7", ["NOT A CALL"])
