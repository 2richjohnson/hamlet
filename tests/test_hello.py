"""HAMLET HELLO: a hamlet announces itself, and other hamlets answer (JS8, fldigi, packet)."""
import asyncio

import pytest

from hamlet import hello
from hamlet.app import build
from hamlet.config import load_config, parse_config
from test_js8 import js8rig  # noqa: F401  (fixture)
from test_keyboard_station import kb  # noqa: F401  (fixture)
from test_station import CFG as PKT_CFG, SITE, until, rig  # noqa: F401


def test_parse_both_spellings():
    a = hello.parse("@ALLCALL HAMLET HELLO? EM93 M-JS8+PSK31+VARA . TO VISIT SEND W4ERJ MENU")
    assert (a.probe, a.call, a.grid, a.modes) == (True, "", "EM93", ["JS8", "PSK31", "VARA"])
    b = hello.parse("HAMLET HELLO DE K4QRS-7 EM84 M=PKT,APRS H=W4ERJ-7,N0CALL")
    assert (b.probe, b.call, b.grid, b.modes, b.heard) == (False, "K4QRS-7", "EM84", ["PKT", "APRS"], ["W4ERJ-7", "N0CALL"])
    assert hello.parse("HELLO THERE HAMLET FAN") is None


def test_probe_texts_fit_each_mode():
    cfg = parse_config('''[station]
call = "W4ERJ"
grid = "EM93cs"
[[channel]]
key = "js8"
name = "JS8"
kind = "js8"
port = 10
[[channel]]
key = "psk"
name = "PSK"
kind = "keyboard"
preset = "psk31"
port = 20
[[channel]]
key = "net105"
name = "Net 105"
kind = "packet"
port = 2
call = "W4ERJ-7"
''')
    js8 = hello.probe_text(cfg, cfg.channel("js8"))
    assert js8 == "HAMLET HELLO? EM93 M-JS8+PSK31+PKT . TO VISIT SEND W4ERJ MENU"
    assert set(js8) <= hello.JS8_OK
    psk = hello.probe_text(cfg, cfg.channel("psk"))
    assert psk.startswith("CQ CQ HAMLET HELLO? DE W4ERJ EM93 M=JS8,PSK31,PKT --") and "W4ERJ DE YOURCALL MENU K" in psk
    assert hello.probe_text(cfg, cfg.channel("net105")) == "HAMLET HELLO? DE W4ERJ-7 EM93 M=JS8,PSK31,PKT . Visit: C W4ERJ-7"
    assert hello.answer_text(cfg, cfg.channel("js8"), "K4QRS") == "HAMLET HELLO EM93 M-JS8+PSK31+PKT H-K4QRS"
    assert "EM93cs" not in psk  # never more precise than 4 characters


def test_js8_safe():
    assert hello.js8_safe("HAMLET: 1=NEWS, 2=STATION") == "HAMLET 1-NEWS 2-STATION"


def test_stream_scan_waits_for_the_end_of_the_line():
    assert hello.complete_at("CQ HAMLET HELLO? DE K4QRS EM84 M=PSK") == []
    got = hello.complete_at("CQ HAMLET HELLO? DE K4QRS EM84 M=PSK31,JS8 -- to visit")
    assert got and got[0][0].modes == ["PSK31", "JS8"]


async def test_js8_probe_out_and_answers_in(js8rig):
    h, fake = js8rig
    h.station.hello_delay = (0, 0)
    ok, why = await h.station.send_hello("js8")
    assert ok, why
    await until(lambda: fake.sent)
    assert fake.sent[0].startswith("@ALLCALL HAMLET HELLO? EM93 M-JS8")
    # another hamlet answers, naming us: recorded as linked, and no menu goes back
    await fake.directed("K4QRS", "W4ERJ", "HAMLET HELLO EM84 M-JS8+APRS H-W4ERJ")
    await until(lambda: "K4QRS" in h.station.peers)
    p = h.station.peers["K4QRS"]
    assert p["grid"] == "EM84" and p["modes"] == ["JS8", "APRS"] and p["linked"]
    await asyncio.sleep(0.3)
    assert len(fake.sent) == 1
    s = next(s for s in h.heard.snapshot(6)["stations"] if s["call"] == "K4QRS")
    assert s["type"] == "hamlet"


async def test_js8_answers_someone_elses_probe_once(js8rig):
    h, fake = js8rig
    h.station.hello_delay = (0, 0)
    await fake.directed("K4QRS", "@ALLCALL", "HAMLET HELLO? EM84 M-JS8 . TO VISIT SEND K4QRS MENU")
    await until(lambda: fake.sent)
    assert fake.sent[0] == "K4QRS HAMLET HELLO EM93 M-JS8 H-K4QRS"
    await asyncio.sleep(0.05)
    await fake.directed("K4QRS", "@ALLCALL", "HAMLET HELLO? EM84 M-JS8 . AGAIN")
    await asyncio.sleep(0.3)
    assert len(fake.sent) == 1  # one answer per prober per 10 minutes


async def test_fldigi_probe_heard_in_the_raw_text_gets_a_framed_answer(kb):
    h, fake, rig = kb
    h.station.hello_delay = (0, 0)
    fake.hear("CQ CQ HAMLET HELLO? DE K4QRS EM84 M=PSK31 -- to visit send K4QRS DE YOURCALL MENU K ")
    await until(lambda: fake.sent, timeout=10)
    assert fake.sent[0].startswith("K4QRS DE W4ERJ") and "HAMLET HELLO DE W4ERJ" in fake.sent[0] and "H=K4QRS" in fake.sent[0]
    assert h.station.peers["K4QRS"]["grid"] == "EM84"


async def test_fldigi_answer_to_us_is_not_answered_with_a_menu(kb):
    h, fake, rig = kb
    fake.hear("W4ERJ DE K4QRS HAMLET HELLO DE K4QRS EM84 M=PSK31 H=W4ERJ K ")
    await until(lambda: "K4QRS" in h.station.peers, timeout=10)
    await asyncio.sleep(0.5)
    assert fake.sent == [] and h.station.peers["K4QRS"]["linked"]


async def test_packet_probe_ui_frame_and_answer(rig):
    h, dw = rig
    h.station.hello_delay = (0, 0)
    await dw.rx_raw(1, "K4QRS-7", "HAMLET", b"HAMLET HELLO? DE K4QRS-7 EM84 M=PKT . Visit: C K4QRS-7")
    await until(lambda: any(f.dst == "K4QRS-7" for _, f in dw.tx))
    _, f = next((p, f) for p, f in dw.tx if f.dst == "K4QRS-7")
    assert f.src == "W4ERJ-7" and f.info.startswith(b"HAMLET HELLO DE W4ERJ-7") and b"H=K4QRS-7" in f.info
    ok, why = await h.station.send_hello("pkt")
    assert ok, why
    await until(lambda: any(f.dst == "HAMLET" and f.info.startswith(b"HAMLET HELLO? DE W4ERJ-7") for _, f in dw.tx))
