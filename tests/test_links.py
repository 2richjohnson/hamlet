"""Message links through profiles: JF8Call (WebSocket), JS8Call (TCP), and a made-up program defined only in TOML."""
import asyncio
import json

import pytest

from hamlet.app import build
from hamlet.config import load_config
from hamlet.links import ProfileError, load_profile, normalize, parse_profile, render
from hamlet.sim.fakejf8 import FakeJF8Call

from test_js8 import SITE  # same microsite the JS8Call tests use
CFG = '''[station]
call = "W4ERJ"
grid = "EM93cs"

[[channel]]
key = "js8"
name = "JS8 20m"
kind = "js8"
call = "W4ERJ"
freq = "14.078 USB"
driver = "{driver}"
url = "{url}"
host = "127.0.0.1"
api_port = {port}
'''


async def until(cond, timeout=10.0):
    loop = asyncio.get_running_loop()
    end = loop.time() + timeout
    while not cond():
        if loop.time() > end:
            raise AssertionError("condition not met in time")
        await asyncio.sleep(0.02)


@pytest.fixture
async def jf8(tmp_path):
    fake = FakeJF8Call()
    await fake.start()
    (tmp_path / "site.txt").write_text(SITE)
    (tmp_path / "hamlet.toml").write_text(CFG.format(driver="jf8call", url=fake.url, port=0))
    h = build(load_config(tmp_path / "hamlet.toml"), data_dir=tmp_path)
    h.station.guard.state = lambda: "unattended"  # the hard case: 14.078 is outside the auto segments
    await h.station.start()
    await until(lambda: h.station.js8_up)
    yield h, fake
    await h.station.stop()
    await fake.stop()


async def test_on_connect_turns_app_heartbeat_off_and_auto_reply_on(jf8):
    h, fake = jf8
    await until(lambda: fake.config["heartbeatEnabled"] is False and fake.config["autoReply"] is True)


async def test_directed_menu_gets_card_reply(jf8):
    h, fake = jf8
    await fake.decoded("K4ABC", "W4ERJ", "MENU")
    await until(lambda: fake.sent_text())
    assert fake.sent_text()[0].startswith("K4ABC ") and "1" in fake.sent_text()[0]


async def test_numbered_page(jf8):
    h, fake = jf8
    await fake.decoded("K4ABC", "W4ERJ", "1")
    await until(lambda: fake.sent_text())
    assert fake.sent_text()[0].startswith("K4ABC NEWS: QUIET")


async def test_msg_is_stored_and_acked_by_hamlet(jf8):
    h, fake = jf8
    await fake.decoded("N0XYZ", "W4ERJ", "MSG SEE YOU SUNDAY")
    await until(lambda: h.store.inbox("W4ERJ") and fake.sent_text())
    assert h.store.inbox("W4ERJ")[0]["text"] == "SEE YOU SUNDAY"
    assert fake.sent_text() == ["N0XYZ ACK MSG STORED"]  # JF8Call doesn't ACK MSG itself


async def test_heartbeat_spot_lands_on_map_and_broadcasts_are_ignored(jf8):
    h, fake = jf8
    await fake.decoded("KB8JSA", "", "@HB HEARTBEAT EN81", type_name="Heartbeat", snr=-18)
    await fake.decoded("K5XYZ", "@ALLCALL", "CQ CQ")
    await fake.decoded("K5XYZ", "", "QSL?")
    await until(lambda: h.heard.st.get("KB8JSA"))
    s = h.heard.st["KB8JSA"]
    assert s["grid"] == "EN81"
    await asyncio.sleep(0.3)
    assert fake.sent_text() == []


async def test_unattended_heartbeat_is_refused_but_attended_one_goes(jf8):
    h, fake = jf8
    ch = h.cfg.channel("js8")
    assert h.station.js8_heartbeat(ch) is False  # 14.078 unattended: unprompted TX refused
    h.station.guard.state = lambda: "attended"
    assert h.station.js8_heartbeat(ch) is True
    await until(lambda: any(m.get("cmd") == "tx.hb" for m in fake.cmds))


async def test_js8call_profile_still_parses_its_format():
    p = load_profile("js8call")
    ev = normalize(p, {"type": "RX.DIRECTED", "value": "", "params": {
        "FROM": "K4ABC", "TO": "W4ERJ", "CMD": " MSG", "TEXT": "K4ABC: W4ERJ MSG HELLO THERE \u2662 ",
        "GRID": "EM73", "SNR": -9, "OFFSET": 1500}})
    assert (ev.kind, ev.frm, ev.to, ev.cmd, ev.text, ev.grid, ev.snr) == ("directed", "K4ABC", "W4ERJ", "MSG",
                                                                       "HELLO THERE", "EM73", -9)


async def test_a_new_program_needs_only_a_profile(tmp_path):
    """'FooModem' speaks its own JSON over TCP. A profile file in <data>/profiles is all HAMLET needs."""
    got = []

    async def foo(r, w):
        w.write(json.dumps({"kind": "rx", "msg": {"src": "k4abc", "dst": "W4ERJ", "words": "menu", "snr": -3}})
                .encode() + b"\n")
        await w.drain()
        got.append(json.loads(await r.readline()))
        w.close()

    srv = await asyncio.start_server(foo, "127.0.0.1", 0)
    port = srv.sockets[0].getsockname()[1]
    (tmp_path / "profiles").mkdir()
    (tmp_path / "profiles/foomodem.toml").write_text('''
name = "FooModem"
transport = "tcp-jsonl"
[[event]]
when = { kind = "rx" }
kind = "directed"
fields = { from = "msg.src", to = "msg.dst", text = "msg.words", snr = "msg.snr" }
[commands]
send = { op = "transmit", to = "{to}", body = "{text}" }
''')
    (tmp_path / "site.txt").write_text(SITE)
    (tmp_path / "hamlet.toml").write_text(CFG.format(driver="foomodem", url="", port=port))
    h = build(load_config(tmp_path / "hamlet.toml"), data_dir=tmp_path)
    h.station.guard.state = lambda: "unattended"
    await h.station.start()
    try:
        await until(lambda: got)
        assert got[0]["op"] == "transmit" and got[0]["to"] == "K4ABC" and got[0]["body"]
    finally:
        await h.station.stop()
        srv.close()


def test_profile_errors_and_render():
    with pytest.raises(ProfileError, match="transport"):
        parse_profile('transport = "carrier-pigeon"\n[commands]\nsend = {}\n')
    with pytest.raises(ProfileError, match="send"):
        parse_profile('transport = "websocket"\n')
    with pytest.raises(ProfileError, match="no link profile"):
        load_profile("nonesuch")
    assert render({"a": "{on}", "b": "x {to}"}, {"on": False, "to": "K4ABC"}) == {"a": False, "b": "x K4ABC"}


async def test_receive_only_channel_turns_program_automation_off_and_never_sends(tmp_path):
    fake = FakeJF8Call()
    await fake.start()
    (tmp_path / "site.txt").write_text(SITE)
    (tmp_path / "hamlet.toml").write_text(CFG.format(driver="jf8call", url=fake.url, port=0) + "receive_only = true\n")
    h = build(load_config(tmp_path / "hamlet.toml"), data_dir=tmp_path)
    h.station.guard.state = lambda: "attended"  # even attended
    await h.station.start()
    try:
        await until(lambda: h.station.js8_up and fake.config["autoReply"] is False and fake.config["heartbeatEnabled"] is False)
        await fake.decoded("K4ABC", "W4ERJ", "MENU")
        await until(lambda: h.heard.st.get("K4ABC"))  # still hears and maps
        await asyncio.sleep(0.3)
        assert fake.sent_text() == [] and h.station.js8_heartbeat(h.cfg.channel("js8")) is False
    finally:
        await h.station.stop()
        await fake.stop()


async def test_a_failing_handler_does_not_drop_the_link():
    fake = FakeJF8Call()
    await fake.start()
    seen = []

    def handler(ev):
        seen.append(ev)
        raise RuntimeError("boom")

    from hamlet.links import MessageLink
    link = MessageLink(load_profile("jf8call"), handler, url=fake.url)
    link.start()
    try:
        await until(lambda: link.up)
        await fake.decoded("K4ABC", "W4ERJ", "MENU")
        await fake.decoded("K4ABC", "W4ERJ", "1")
        await until(lambda: len(seen) >= 2)
        assert link.up
    finally:
        await link.stop()
        await fake.stop()



RIG = '\n[rig]\nmodel = 1035\ndevice = "/dev/null"\nport = 4532\n'


async def _jf8_station(tmp_path, extra=""):
    fake = FakeJF8Call()
    await fake.start()
    (tmp_path / "site.txt").write_text(SITE)
    (tmp_path / "hamlet.toml").write_text(CFG.format(driver="jf8call", url=fake.url, port=0) + extra)
    h = build(load_config(tmp_path / "hamlet.toml"), data_dir=tmp_path)
    await h.station.start()
    await until(lambda: h.station.js8_up)
    return h, fake


def _rig_cmds(fake):
    return [m for m in fake.cmds if m.get("cmd") == "radio.connect"]


async def test_jf8call_keys_through_rigctld_when_it_may_transmit(tmp_path):
    h, fake = await _jf8_station(tmp_path, 'beacon = "HAMLET MICROSITE. SEND W4ERJ MENU"\n' + RIG)
    try:
        await until(lambda: _rig_cmds(fake))
        assert _rig_cmds(fake)[0]["data"] == {"rig_model": 2, "port": "127.0.0.1:4532", "ptt_type": 1}
        # @ALLCALL announcement: refused unattended on 14.078, sent when you're at the console
        h.station.guard.state = lambda: "unattended"
        await h.station.beacon_now("js8", manual=True)
        await asyncio.sleep(0.2)
        assert fake.sent_text() == []
        h.station.guard.state = lambda: "attended"
        await h.station.beacon_now("js8", manual=True)
        await until(lambda: fake.sent_text())
        assert fake.sent_text() == ["@ALLCALL HAMLET MICROSITE. SEND W4ERJ MENU"]
    finally:
        await h.station.stop()
        await fake.stop()


async def test_receive_only_jf8call_is_never_given_the_radio(tmp_path):
    h, fake = await _jf8_station(tmp_path, "receive_only = true\n" + RIG)
    try:
        await asyncio.sleep(0.3)
        assert _rig_cmds(fake) == []
    finally:
        await h.station.stop()
        await fake.stop()



async def test_js8_is_only_sent_with_the_radio_on_a_js8_frequency(tmp_path):
    h, fake = await _jf8_station(tmp_path, 'beacon = "HAMLET MICROSITE"\n' + RIG)
    try:
        h.station.guard.state = lambda: "attended"
        h.station.guard.actual_mhz = lambda ch: 7.105  # parked on VARA
        await h.station.beacon_now("js8", manual=True)
        await asyncio.sleep(0.2)
        assert fake.sent_text() == []
        h.station.guard.actual_mhz = lambda ch: 7.078
        await h.station.beacon_now("js8", manual=True)
        await until(lambda: fake.sent_text())
    finally:
        await h.station.stop()
        await fake.stop()
