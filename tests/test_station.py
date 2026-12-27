"""Integration tests: the real Station talks TCP (KISS + AGW) to the fake Direwolf."""
import asyncio

import pytest

from hamlet.config import load_config, parse_config as load_config_text
from hamlet.app import build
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
key = "aprs"
name = "APRS 144.390"
kind = "aprs"
port = 0
call = "W4ERJ-10"
path = ["WIDE2-1"]
status = "Hamlet W4ERJ-10: msg ? for menu"
status_every = 30

[[channel]]
key = "pkt"
name = "Packet 145.010"
kind = "packet"
port = 1
call = "W4ERJ-7"
beacon = "W4ERJ-7 HAMLET: C W4ERJ-7 for menu"
beacon_every = 15
"""

SITE = """=== root
W4ERJ hamlet: 1=News. MSG <call> <txt>, R=read
Welcome to W4ERJ's hamlet.
=> 1 news News
=== news
NEWS: all quiet. 0=Menu
"""


async def until(pred, timeout=3.0):
    t = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < t:
        if pred():
            return True
        await asyncio.sleep(0.02)
    raise AssertionError("condition not met in time")


@pytest.fixture
async def rig(tmp_path):
    dw = FakeDirewolf(sim_nodes={"K4NOD-7": "K4NOD-7 node. Cmds: ?"})
    await dw.start()
    (tmp_path / "hamlet.toml").write_text(CFG.format(kiss=dw.kiss_port, agw=dw.agw_port))
    (tmp_path / "site.txt").write_text(SITE)
    cfg = load_config(tmp_path / "hamlet.toml")
    cfg.retry_schedule = [0.3, 0.3]
    h = build(cfg, data_dir=tmp_path)
    await h.station.start()
    await until(lambda: h.station.kiss_up and h.station.agw_up and dw.registered, timeout=15)
    yield h, dw
    await h.station.stop()
    await dw.stop()


def aprs_msgs_to(dw, call):
    return [(port, f) for (port, f) in dw.tx if f.info.startswith(f":{call:<9}:".encode())]


async def test_aprs_query_gets_ack_and_root_card(rig):
    h, dw = rig
    await dw.rx_aprs(0, "K4ABC-9", "W4ERJ-10", "?", msgid="12")
    await until(lambda: len(aprs_msgs_to(dw, "K4ABC-9")) >= 2)
    infos = [f.info for _, f in aprs_msgs_to(dw, "K4ABC-9")]
    assert b":K4ABC-9  :ack12" in infos
    assert any(i.startswith(b":K4ABC-9  :W4ERJ hamlet: 1=News") for i in infos)
    _, f = aprs_msgs_to(dw, "K4ABC-9")[0]
    assert f.src == "W4ERJ-10" and f.path == ["WIDE2-1"]


async def test_replies_in_a_sysop_conversation_get_no_menu(rig):
    """27 Dec, KM4PHT-5: every 'Yes' / 'Good copy' after Rich's direct message got the root card sent back."""
    h, dw = rig
    await h.station.send_message("KM4PHT-5", "hello from Rich", route="aprs")
    await until(lambda: any(b"hello from Rich" in f.info for _, f in aprs_msgs_to(dw, "KM4PHT-5")))
    q = h.bus.subscribe()
    await dw.rx_aprs(0, "KM4PHT-5", "W4ERJ-10", "Good copy from Johnston SC", msgid="4T")
    ev = await asyncio.wait_for(_next(q, "aprs_in"), 2)
    assert ev["text"] == "Good copy from Johnston SC"                       # shown to the sysop
    for word in ("73", "R", "B"):                                            # QSO words, not commands, here
        await dw.rx_aprs(0, "KM4PHT-5", "W4ERJ-10", word, msgid="5" + word)
    await until(lambda: b":KM4PHT-5 :ack5B" in [f.info for _, f in aprs_msgs_to(dw, "KM4PHT-5")])
    await asyncio.sleep(0.3)
    infos = [f.info for _, f in aprs_msgs_to(dw, "KM4PHT-5")]
    assert b":KM4PHT-5 :ack4T" in infos                                      # still acked
    assert not any(b"1=News" in i or b"73 de" in i for i in infos)          # no menu card, no auto-goodbye
    await dw.rx_aprs(0, "KM4PHT-5", "W4ERJ-10", "?", msgid="6")             # asking on purpose still works
    await until(lambda: any(b"1=News" in f.info for _, f in aprs_msgs_to(dw, "KM4PHT-5")))
    await dw.rx_aprs(0, "K4ABC-9", "W4ERJ-10", "hi there", msgid="7")      # a stranger still gets the menu
    await until(lambda: any(b"1=News" in f.info for _, f in aprs_msgs_to(dw, "K4ABC-9")))


async def test_reply_is_retried_until_acked(rig):
    h, dw = rig
    dw.auto_ack = False
    await dw.rx_aprs(0, "K4ABC", "W4ERJ-10", "1", msgid="1")
    await until(lambda: len([i for _, i in aprs_msgs_to(dw, "K4ABC") if b"NEWS" in i.info]) >= 2)
    sent = [i for _, i in aprs_msgs_to(dw, "K4ABC") if b"NEWS" in i.info]
    msgid = sent[0].info.decode().rsplit("{", 1)[1]
    q = h.bus.subscribe()
    await dw.rx_aprs(0, "K4ABC", "W4ERJ-10", f"ack{msgid}")
    await asyncio.wait_for(_next(q, "aprs_acked"), 3)
    n = len([i for _, i in aprs_msgs_to(dw, "K4ABC") if b"NEWS" in i.info])
    await asyncio.sleep(1.0)  # > the whole 0.3 s retry schedule
    assert len([i for _, i in aprs_msgs_to(dw, "K4ABC") if b"NEWS" in i.info]) == n


async def test_duplicate_message_is_reacked_not_reprocessed(rig):
    h, dw = rig
    await dw.rx_aprs(0, "K4ABC", "W4ERJ-10", "MSG W4ERJ hi", msgid="5")
    await dw.rx_aprs(0, "K4ABC", "W4ERJ-10", "MSG W4ERJ hi", msgid="5")
    await until(lambda: len([1 for _, f in aprs_msgs_to(dw, "K4ABC") if f.info.endswith(b"ack5")]) == 2)
    assert len(h.store.inbox("W4ERJ")) == 1


async def test_ignores_messages_for_other_stations_and_plain_beacons(rig):
    h, dw = rig
    await dw.rx_aprs(0, "K4ABC", "N0XYZ", "?", msgid="1")
    await dw.rx_raw(0, "K4ABC", "APRS", b">just my status")
    await asyncio.sleep(0.8)
    assert not aprs_msgs_to(dw, "K4ABC")


async def test_short_message_is_delivered_live_over_aprs(rig):
    h, dw = rig
    await dw.rx_raw(0, "N0XYZ-9", "APRS", b">mobile")  # N0XYZ heard on APRS
    await dw.rx_aprs(0, "K4ABC", "W4ERJ-10", "MSG N0XYZ meet on 145.010", msgid="7")
    await until(lambda: any(b"K4ABC: meet on 145.010" in f.info for _, f in aprs_msgs_to(dw, "N0XYZ-9")))
    await until(lambda: h.store.unread_count("N0XYZ") == 0)  # fake auto-acks => delivered


async def test_long_mail_gets_only_a_notice(rig):
    h, dw = rig
    long = "x " * 40
    h.store.add_message("K4ABC", "N0XYZ", long.strip(), "pkt")
    await dw.rx_raw(0, "N0XYZ-9", "APRS", b">mobile")
    await until(lambda: aprs_msgs_to(dw, "N0XYZ-9"))
    infos = [f.info for _, f in aprs_msgs_to(dw, "N0XYZ-9")]
    assert any(b"1 msg for you at W4ERJ-10. R=read or C W4ERJ-7" in i for i in infos)
    assert not any(b"x x x" in i for i in infos)
    await asyncio.sleep(0.5)
    assert h.store.unread_count("N0XYZ") == 1


async def test_notice_not_repeated_for_same_mail(rig):
    h, dw = rig
    h.store.add_message("K4ABC", "N0XYZ", "y " * 40, "pkt")
    await dw.rx_raw(0, "N0XYZ-9", "APRS", b">mobile")
    await until(lambda: aprs_msgs_to(dw, "N0XYZ-9"))
    await dw.rx_raw(0, "N0XYZ-9", "APRS", b">mobile again")
    await asyncio.sleep(0.6)
    # count distinct notices (message IDs): a retry of the same notice, if its ACK was slow, is not a repeat
    ids = {f.info.rsplit(b"{", 1)[-1] for _, f in aprs_msgs_to(dw, "N0XYZ-9") if b"msg for you" in f.info}
    assert len(ids) == 1


async def test_chat_ends_when_operator_attendance_lapses(rig):
    h, dw = rig
    await dw.connect(1, "K4ABC", "W4ERJ-7")
    await dw.send(1, "K4ABC", "W4ERJ-7", "CHAT\r")
    await until(lambda: "K4ABC" in h.station.pages)
    await h.station.chat_accept("K4ABC")  # sysop action: attended
    assert h.guard_state() == "attended"
    h.station.guard.release()  # operator leaves
    await until(lambda: "stepped away" in dw.screen("K4ABC"), timeout=5)
    assert h.station.sessions["K4ABC"].mode == "menu"


async def test_packet_connect_gets_menu_and_navigates(rig):
    h, dw = rig
    await dw.connect(1, "K4ABC", "W4ERJ-7")
    await until(lambda: "Welcome to W4ERJ" in dw.screen("K4ABC"))
    await dw.send(1, "K4ABC", "W4ERJ-7", "1\r")
    await until(lambda: "all quiet" in dw.screen("K4ABC"))
    await dw.send(1, "K4ABC", "W4ERJ-7", "B\r")
    await until(lambda: ("K4ABC", "W4ERJ-7") in dw.disconnected)


async def test_packet_chat_with_sysop(rig):
    h, dw = rig
    await dw.connect(1, "K4ABC", "W4ERJ-7")
    await dw.send(1, "K4ABC", "W4ERJ-7", "CHAT\r")
    await until(lambda: "K4ABC" in h.station.pages)
    await h.station.chat_accept("K4ABC")
    await h.station.chat_say("K4ABC", "hi Bob, Rich here")
    await until(lambda: "hi Bob, Rich here" in dw.screen("K4ABC"))
    q = h.bus.subscribe()
    await dw.send(1, "K4ABC", "W4ERJ-7", "great to meet you\r")
    ev = await asyncio.wait_for(_next(q, "chat"), 2)
    assert ev["text"] == "great to meet you" and ev["call"] == "K4ABC"


async def _next(q, typ, contains=""):
    while True:
        e = await q.get()
        if e["type"] == typ and contains in e.get("text", ""):
            return e


async def test_connect_out_terminal(rig):
    h, dw = rig
    q = h.bus.subscribe()
    await h.station.term_connect(1, "K4NOD-7")
    ev = await asyncio.wait_for(_next(q, "term", "CONNECTED"), 2)
    assert ev["state"] == "up"
    await h.station.term_send("K4NOD-7", "?")
    await until(lambda: "?" in dw.node_heard.get("K4NOD-7", ""))


async def test_one_terminal_link_per_radio(rig):
    """27 Dec: calling KB5YZB-7 and N0HI-7 at once on one HF radio made the retries collide (N0HI sent FRMR)."""
    h, dw = rig
    q = h.bus.subscribe()
    await h.station.term_connect(1, "K4NOD-7")
    await asyncio.wait_for(_next(q, "term", "CONNECTED"), 2)
    with pytest.raises(ValueError, match="already connected to K4NOD-7"):
        await h.station.term_connect(1, "K4BBS-1")
    assert not any(c == "K4BBS-1" for _, c in h.station._pending_out)
    assert h.station._radio_busy(h.cfg.by_port(1), "K4NOD-7") == ""   # the same station again is fine
    h.station._pending_out.add((1, "K4XYZ-7"))
    assert "still calling K4XYZ-7" in h.station._radio_busy(h.cfg.by_port(1), "K4ABC-7") or \
        "already connected" in h.station._radio_busy(h.cfg.by_port(1), "K4ABC-7")


async def test_beacons_follow_channel_rules(rig):
    h, dw = rig
    await h.station.beacon_now()
    await until(lambda: len(dw.tx) >= 2)
    st = [(p, f) for p, f in dw.tx if f.info.startswith(b">")]
    bc = [(p, f) for p, f in dw.tx if f.dst == "BEACON"]
    assert st and st[0][0] == 0 and st[0][1].path == ["WIDE2-1"]
    assert bc and bc[0][0] == 1 and bc[0][1].path == [] and bc[0][1].src == "W4ERJ-7"


async def test_sysop_sends_aprs_dm(rig):
    h, dw = rig
    await h.station.send_message("K4ABC-9", "73 Bob", route="aprs")
    await until(lambda: any(f.info.startswith(b":K4ABC-9  :73 Bob{") for _, f in dw.tx))


async def test_listen_only_station_never_registers_or_transmits(tmp_path):
    dw = FakeDirewolf()
    await dw.start()
    (tmp_path / "site.txt").write_text(SITE)
    cfg = load_config_text(CFG.format(kiss=dw.kiss_port, agw=dw.agw_port).replace('grid = "EM93"', 'grid = "EM93"\nlisten_only = true'))
    h = build(cfg, data_dir=tmp_path)
    await h.station.start()
    try:
        await until(lambda: h.station.kiss_up and h.station.agw_up, timeout=15)
        await dw.rx_aprs(0, "K4ABC", "W4ERJ-10", "?", msgid="1")
        await h.station.beacon_now()
        await asyncio.sleep(0.8)
        assert dw.tx == [] and not dw.registered
        assert any(s["call"] == "K4ABC" for s in h.heard.snapshot(6)["stations"])  # still listening
    finally:
        await h.station.stop()
        await dw.stop()


async def test_restart_does_not_beacon_early(tmp_path):
    import time
    dw = FakeDirewolf()
    await dw.start()
    (tmp_path / "site.txt").write_text(SITE)
    cfg = load_config_text(CFG.format(kiss=dw.kiss_port, agw=dw.agw_port))
    h = build(cfg, data_dir=tmp_path)
    h.store.log("aprs", "beacon", "scheduled beacon sent")  # beaconed just now, before a restart
    await h.station.start()
    try:
        assert h.station._next_beacon["aprs"] >= time.time() + 29 * 60  # status_every = 30
        assert h.station._next_beacon["pkt"] <= time.time() + 61  # never beaconed: first one after a minute
    finally:
        await h.station.stop()
        await dw.stop()


async def test_connect_out_shows_each_attempt_then_no_answer(rig):
    h, dw = rig
    q = h.bus.subscribe()
    await h.station.term_connect(1, "VE3QBZ-1")
    tries = []
    while True:
        e = await asyncio.wait_for(_next(q, "term"), 5)
        if e.get("state") == "attempt":
            tries.append(e["attempt"])
        if e.get("state") == "down":
            break
    assert tries == [1, 2, 3]
    assert "no answer" in e["text"].lower()



async def test_sysop_handheld_on_the_base_call_gets_answered(rig):
    """Rich's HT sends as W4ERJ while other channels (JS8, VARA, fldigi) also use W4ERJ: that is not our own echo."""
    h, dw = rig
    from hamlet.config import Channel
    h.cfg.channels.append(Channel(key="js8", kind="js8", port=10, name="JS8", call="W4ERJ", freq="7.078 USB"))
    await dw.rx_aprs(0, "W4ERJ", "W4ERJ-10", "1", msgid="02")
    await until(lambda: any(b"NEWS" in f.info for _, f in aprs_msgs_to(dw, "W4ERJ")))
    assert b":W4ERJ    :ack02" in [f.info for _, f in aprs_msgs_to(dw, "W4ERJ")]


async def test_our_own_digipeated_echo_is_still_ignored(rig):
    h, dw = rig
    await dw.rx_aprs(0, "W4ERJ-10", "W4ERJ-10", "?", msgid="9")
    await asyncio.sleep(0.5)
    assert not aprs_msgs_to(dw, "W4ERJ-10")
