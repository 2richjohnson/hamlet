"""VARA (XARA) channels: HAMLET drives the modem's host interface; the guard decides when it may answer."""
import asyncio

import pytest

from hamlet.app import build
from hamlet.config import load_config
from hamlet.sim.fakedw import FakeDirewolf
from hamlet.sim.fakevara import FakeVara
from hamlet.vara import parse

from test_station import SITE, _next, until

CFG = """
[station]
call = "W4ERJ"
grid = "EM93"
{extra}
[tnc]
host = "127.0.0.1"
kiss_port = {kiss}
agw_port = {agw}

[[channel]]
key = "net105"
name = "HF packet"
kind = "packet"
port = 2
call = "W4ERJ-7"
modem = 300
freq = "14.105 LSB"
audio = "plughw:CARD=CODEC,DEV=0"

[[channel]]
key = "vara"
name = "VARA HF"
kind = "vara"
port = 12
call = "W4ERJ"
freq = "{freq}"
bw = {bw}
audio = "plughw:CARD=CODEC,DEV=0"
ptt = "RIG 2 localhost:4532"
api_port = {vport}
"""


async def make(tmp_path, freq="14.105 USB", bw=2300, extra=""):
    dw, vara = FakeDirewolf(), FakeVara()
    await dw.start()
    await vara.start()
    (tmp_path / "hamlet.toml").write_text(CFG.format(kiss=dw.kiss_port, agw=dw.agw_port, vport=vara.port,
                                                     freq=freq, bw=bw, extra=extra))
    (tmp_path / "site.txt").write_text(SITE)
    h = build(load_config(tmp_path / "hamlet.toml"), data_dir=tmp_path)
    h.station.vara_check_s = 0.05
    await h.station.start()
    await until(lambda: h.station.agw_up and h.station.vara["vara"].up, timeout=10)
    return h, dw, vara


@pytest.fixture
async def st(tmp_path):
    h, dw, vara = await make(tmp_path)
    yield h, dw, vara
    await h.station.stop()
    await dw.stop()
    await vara.stop()


def test_parse_modem_lines():
    c = parse("CONNECTED K4ABC W4ERJ 2300")
    assert (c.kind, c.caller, c.answerer, c.width) == ("connected", "K4ABC", "W4ERJ", "2300")
    assert parse("CONNECTED K4ABC W4ERJ VIA N0DIG NARROW").width == "NARROW"
    assert parse("PTT ON").on and not parse("BUSY OFF").on
    assert parse("BUFFER 120").value == 120 and parse("SN -3.5").value == -3.5
    assert parse("BITRATE (4)  1200 bps RX").value == 1200
    assert parse("DISCONNECTED").kind == "disconnected" and parse("IAMALIVE").kind == "line"


async def test_modem_is_set_up_and_answers_with_the_menu(st):
    h, dw, vara = st
    await until(lambda: vara.listening)
    assert vara.mycall == "W4ERJ" and "BW2300" in vara.cmds and "CWID ON" in vara.cmds
    assert vara.ring("K4ABC")
    await until(lambda: b"Welcome to W4ERJ" in vara.received)
    assert "K4ABC" in h.station.sessions
    vara.say("1")
    await until(lambda: b"all quiet" in vara.received)
    vara.say("B")
    await until(lambda: "DISCONNECT" in vara.cmds)
    await until(lambda: "K4ABC" not in h.station.sessions)
    assert any(x["call"] == "K4ABC" for x in h.store.heard())


async def test_listen_only_station_never_answers(tmp_path):
    h, dw, vara = await make(tmp_path, extra="listen_only = true")
    try:
        await asyncio.sleep(0.3)
        assert not vara.listening and not vara.ring("K4ABC")
        await h.station.term_connect(12, "K4ABC")
        assert not any(c.startswith("CONNECT ") for c in vara.cmds)
    finally:
        await h.station.stop()
        await dw.stop()
        await vara.stop()


async def test_wide_signal_outside_the_segment_answers_only_while_attended(tmp_path):
    h, dw, vara = await make(tmp_path, freq="7.105 USB")  # 7.1054-7.1077 MHz: past the 7.105 edge
    try:
        await asyncio.sleep(0.3)
        assert not vara.listening
        assert "outside" in h.station.vara_state["vara"]["why"]
        h.station.guard.activity()  # the operator is at the console
        await until(lambda: vara.listening)
        h.station.guard.release()
        await until(lambda: not vara.listening)
    finally:
        await h.station.stop()
        await dw.stop()
        await vara.stop()


async def test_one_radio_one_conversation(st):
    """Direwolf and XARA share the FT-991A: while a packet station is connected XARA stops answering, and
    while a VARA station is connected Direwolf stops accepting connects."""
    h, dw, vara = st
    await until(lambda: vara.listening and (2, "W4ERJ-7") in dw.registered)
    await dw.connect(2, "K4PKT", "W4ERJ-7")
    await until(lambda: not vara.listening)
    await dw.disconnect(2, "K4PKT", "W4ERJ-7")
    await until(lambda: vara.listening)
    vara.ring("K4ABC")
    await until(lambda: (2, "W4ERJ-7") not in dw.registered)
    vara.hang_up()
    await until(lambda: (2, "W4ERJ-7") in dw.registered)


async def test_terminal_connect_over_vara(st):
    h, dw, vara = st
    h.station.guard.activity()
    q = h.bus.subscribe()
    await h.station.term_connect(12, "K4BBS")
    await asyncio.wait_for(_next(q, "term", "CONNECTED"), 3)
    assert "CONNECT W4ERJ K4BBS" in vara.cmds and "K4BBS" in h.station.terms
    vara.say("K4BBS BBS. Cmds: L R B")
    await asyncio.wait_for(_next(q, "term", "K4BBS BBS"), 3)
    await h.station.term_send("K4BBS", "L")
    await until(lambda: b"L\r" in vara.received)
    await h.station.term_close("K4BBS")
    await asyncio.wait_for(_next(q, "term", "DISCONNECTED"), 3)
    vara.answer_calls = False
    await h.station.term_connect(12, "K4GONE")
    await asyncio.wait_for(_next(q, "term", "No answer from K4GONE"), 3)



def test_xara_command_line_from_the_channel():
    from hamlet.config import parse_config
    from hamlet.radios import xara_unit
    from hamlet.supervisor import programs_for, xara_args, xara_ptt
    assert xara_ptt("RIG 2 localhost:4532") == "rigctld:127.0.0.1:4532"
    assert xara_ptt("/dev/ttyUSB1 RTS") == "rts:/dev/ttyUSB1" and xara_ptt("COM5 DTR") == "dtr:COM5"
    assert xara_ptt("cm108:/dev/hidraw0") == "cm108:/dev/hidraw0" and xara_ptt("") is None
    with pytest.raises(ValueError):
        xara_ptt("CM108")
    text = CFG.format(kiss=8001, agw=8000, vport=8300, freq="14.105 USB", bw=2300,
                      extra='[system]\nmanage = "systemd-user"')
    cfg = parse_config(text)
    a = xara_args(cfg, cfg.channel("vara"))
    assert a[:2] == ["--call", "W4ERJ"] and "--hf" in a and a[a.index("--hf") + 1] == "2300"
    assert a[a.index("--capture") + 1] == "hamlet_vara" and a[a.index("--ptt") + 1] == "rigctld:127.0.0.1:4532"
    assert "--radio" in a and a[a.index("--kiss-port") + 1] == "8100"  # VarAC beacons go out as KISS broadcasts
    lo = parse_config(text.replace("grid = \"EM93\"", "grid = \"EM93\"\nlisten_only = true"))
    assert "--radio" not in xara_args(lo, lo.channel("vara"))  # listen-only: XARA can't key the radio at all
    assert "ExecStart=%h/bin/xara --call W4ERJ" in xara_unit(cfg, cfg.channel("vara"))
    cfg.programs = {"xara": "/opt/xara"}
    assert [p.name for p in programs_for(cfg) if p.name.startswith("xara")] == ["xara-vara"]



def test_add_a_vara_radio_from_the_console(tmp_path):
    from hamlet.config import parse_config
    from hamlet.radios import apply_edit as apply_edit_text
    base = CFG.format(kiss=8001, agw=8000, vport=8300, freq="14.105 USB", bw=2300, extra="")
    base = base[:base.index("[[channel]]\nkey = \"vara\"")]
    out = apply_edit_text(base, {"add": [{"kind": "vara", "name": "VARA HF", "call": "W4ERJ", "freq": "14.105 USB",
                                          "audio": "plughw:CARD=CODEC,DEV=0", "ptt": "RIG 2 localhost:4532", "bw": 500}]})
    v = parse_config(out).channel("vara")
    assert (v.kind, v.bw, v.api_port, v.driver, v.call) == ("vara", 500, 8300, "xara", "W4ERJ")



async def test_answers_only_with_the_radio_on_its_frequency_and_sideband(st):
    h, dw, vara = st
    await until(lambda: vara.listening)
    h.station.guard.actual_mhz = lambda ch: 7.078
    await until(lambda: not vara.listening)
    assert "radio is on 7.0780 MHz" in h.station.vara_state["vara"]["why"]
    h.station.guard.actual_mhz = lambda ch: 14.105
    h.station.actual_mode = lambda ch: "PKTLSB"  # Net 105 packet: same dial, wrong sideband for VARA
    await until(lambda: "needs USB" in h.station.vara_state["vara"]["why"])
    assert not vara.listening
    h.station.actual_mode = lambda ch: "PKTUSB"
    await until(lambda: vara.listening)


async def test_listens_on_any_hf_spot_once_vara_is_the_radios_mode(st):
    h, dw, vara = st
    await until(lambda: vara.listening)
    for s in h.station._siblings(h.cfg.channel("vara")):
        h.station.guard.inactive[s.key] = "the radio is on VARA HF"
    h.station.guard.actual_mhz = lambda ch: 3.596   # a TPRFN hub's 80 m spot, not in the mode's list
    h.station.actual_mode = lambda ch: "PKTUSB"
    await asyncio.sleep(1.5)
    assert vara.listening, h.station.vara_state["vara"]["why"]
    h.station.guard.actual_mhz = lambda ch: 145.01
    await until(lambda: not vara.listening)
    assert "needs an HF frequency" in h.station.vara_state["vara"]["why"]



def test_change_a_vara_channel_frequency_and_bandwidth():
    from hamlet.config import parse_config
    from hamlet.radios import apply_edit, radios_view
    text = CFG.format(kiss=8001, agw=8000, vport=8300, freq="14.105 USB", bw=2300, extra="")
    v = {c["key"]: c for c in radios_view(parse_config(text))["channels"]}["vara"]
    out = apply_edit(text, {"channels": [dict(v, freq="7.105 USB", bw=500)]})
    ch = parse_config(out).channel("vara")
    assert (ch.freq, ch.bw) == ("7.105 USB", 500)



def _record_ids(h):
    sent = []

    async def sender(ch, text):
        sent.append((ch.key, text))
    h.station.cw_sender = sender
    return sent


async def test_long_session_gets_a_cw_id_every_ten_minutes(st):
    h, dw, vara = st
    sent = _record_ids(h)
    h.station.id_every_s, h.station.id_grace_s = 0.4, 0.3
    await until(lambda: vara.listening)
    vara.ring("K4ABC")
    await until(lambda: b"Welcome" in vara.received)
    await until(lambda: len(sent) >= 1, timeout=5)
    assert sent[0] == ("vara", "W4ERJ")
    await until(lambda: len(sent) >= 2, timeout=5)  # and again, every interval
    assert any(r["kind"] == "id" for r in h.store._q("SELECT kind FROM log WHERE channel='vara'"))


async def test_without_a_ptt_hamlet_can_key_it_ends_the_session_for_the_id(tmp_path):
    h, dw, vara = await make(tmp_path)
    try:
        h.station.cfg.channel("vara").ptt = "/dev/ttyUSB1 RTS"  # XARA holds that port: HAMLET can't key it
        h.station.id_every_s, h.station.id_grace_s = 0.3, 0.2
        await until(lambda: vara.listening)
        vara.ring("K4ABC")
        await until(lambda: b"reconnect" in vara.received, timeout=5)
        await until(lambda: "DISCONNECT" in vara.cmds)
    finally:
        await h.station.stop()
        await dw.stop()
        await vara.stop()


async def test_cq_beacon_then_cw_id(st):
    h, dw, vara = st
    sent = _record_ids(h)
    await until(lambda: vara.listening)
    await h.station.beacon_now("vara", manual=True)  # 14.105 USB: a VarAC calling frequency, so the CQ goes at 500
    await until(lambda: "CQFRAME W4ERJ 500" in vara.cmds)
    await until(lambda: sent == [("vara", "W4ERJ")], timeout=20)


async def test_cq_beacon_outside_the_segment_needs_you_attended(tmp_path):
    h, dw, vara = await make(tmp_path, freq="7.105 USB", bw=500)
    try:
        _record_ids(h)
        await until(lambda: vara.listening)  # 500 Hz: may *answer* unattended
        await h.station.beacon_now("vara", manual=True)
        await asyncio.sleep(0.2)
        assert not any(c.startswith("CQFRAME") for c in vara.cmds)  # but not call CQ unprompted
        h.station.guard.activity()
        await h.station.beacon_now("vara", manual=True)
        await until(lambda: "CQFRAME W4ERJ 500" in vara.cmds)
    finally:
        await h.station.stop()
        await dw.stop()
        await vara.stop()



async def test_vara_callers_show_on_the_map_with_their_mode(st):
    h, dw, vara = st
    await until(lambda: vara.listening)
    vara.ring("K4ABC")
    await until(lambda: "K4ABC" in h.station.sessions)
    s = next(x for x in h.heard.snapshot()["stations"] if x["call"] == "K4ABC")
    assert s["type"] == "vara" and s["modes"] == ["VARA HF 2300"] and s["direct"]
