"""Relay chat (to-do 53, piece 3): after a CALL is answered Y, HAMLET passes short lines between the two hams.

Agreed rules: only when the operator has relay chat on, the two legs are on different radios (one radio can't be on
both modes), both calls are US (third-party traffic, §97.115; agreement countries can be added later) and no other
relay is running; otherwise HAMLET introduces them as before. Lines up to 60 characters, 10 lines or 10 minutes, BYE
(or 73) ends it. Relayed lines are replies: the target accepted with Y. HAMLET stays quiet while it passes lines
(no "sent" chatter): only the conversation and errors reach the hams.
"""
import asyncio

from fastapi.testclient import TestClient

from hamlet.calls import RELAY_CHARS, RELAY_LINES, RELAY_S, Where
from hamlet.web.api import create_app
from test_calls import desk, say
from test_station import aprs_msgs_to, rig, until  # noqa: F401  (fixture)

JS8 = Where("js8", "JS8 7.078", 1_000_000.0 - 300, True, "", "js8", "W4C")


def relaydesk(tmp_path, ok=True):
    d, eng, store, clk, sent, told = desk(tmp_path, JS8)
    passed = []
    d.relay_ok = lambda c: (ok, "" if ok else "relay chat is off")
    d.relay_send = lambda dest, ch, frm, label, text: (passed.append((dest, ch, frm, label, text)) or True)
    say(eng, "W4A-7", "CALL W4C", ch="aprs")
    return d, eng, store, clk, sent, told, passed


def test_off_means_introduce_as_before(tmp_path):
    d, eng, store, clk, sent, told, passed = relaydesk(tmp_path, ok=False)
    r = say(eng, "W4C", "Y")
    assert r.text.startswith("Thanks. W4A-7 is on APRS 144.390") and told[-1][2].startswith("W4C says YES")
    assert d.relays() == []


def test_yes_opens_a_relay_and_lines_pass_both_ways(tmp_path):
    d, eng, store, clk, sent, told, passed = relaydesk(tmp_path)
    r = say(eng, "W4C", "Y")
    assert r.text == f"Connected to W4A-7 (APRS 144.390). Type to chat, BYE to end. {RELAY_LINES} lines, {RELAY_S // 60} min."
    assert told[-1][0] == "W4A-7" and told[-1][2] == "W4C says YES: relay open. Type to chat, BYE to end."
    r = say(eng, "W4A-7", "GE Bob here. Sked 40m tonite?", ch="aprs")
    assert r.text == ""  # passed on quietly
    assert passed[-1] == ("W4C", "js8", "W4A-7", "APRS 144.390", "GE Bob here. Sked 40m tonite?")
    r = say(eng, "W4C", "QSL 1900Z 7.078")
    assert r.text == "" and passed[-1] == ("W4A-7", "aprs", "W4C", "JS8 7.078", "QSL 1900Z 7.078")
    rv = d.relays()[0]
    assert (rv["a"], rv["b"], rv["lines"]) == ("W4A-7", "W4C", 2)


def test_too_long_is_refused_not_cut(tmp_path):
    d, eng, store, clk, sent, told, passed = relaydesk(tmp_path)
    say(eng, "W4C", "Y")
    n = len(passed)
    r = say(eng, "W4A-7", "x" * (RELAY_CHARS + 1), ch="aprs")
    assert r.text == f"Too long for the relay ({RELAY_CHARS} characters max). Not sent." and len(passed) == n


def test_bye_ends_it_for_both(tmp_path):
    d, eng, store, clk, sent, told, passed = relaydesk(tmp_path)
    say(eng, "W4C", "Y")
    r = say(eng, "W4A-7", "BYE", ch="aprs")
    assert r.text == "Relay ended. 73"
    assert passed[-1][0] == "W4C" and passed[-1][4] == "Relay ended by W4A-7. 73"
    assert d.relays() == []
    assert say(eng, "W4C", "?").text.startswith("W4ERJ hamlet")  # back to the menu


def test_line_and_time_limits(tmp_path):
    d, eng, store, clk, sent, told, passed = relaydesk(tmp_path)
    say(eng, "W4C", "Y")
    for i in range(RELAY_LINES):
        say(eng, "W4A-7", f"line {i}", ch="aprs")
    assert d.relays() == []
    assert passed[-1][4].startswith("Relay ended: ") and "lines" in passed[-1][4]
    assert told[-1][2].startswith("Relay ended: ")
    # time
    (tmp_path / "b").mkdir()
    d2, eng2, store2, clk2, sent2, told2, passed2 = relaydesk(tmp_path / "b")
    say(eng2, "W4C", "Y")
    clk2.t += RELAY_S + 1
    d2.tick()
    assert d2.relays() == [] and told2[-1][2].startswith("Relay ended: ") and "min" in told2[-1][2]


def test_only_one_relay_at_a_time(tmp_path):
    d, eng, store, clk, sent, told, passed = relaydesk(tmp_path)
    say(eng, "W4C", "Y")
    d.locate = lambda target, ch: Where("js8", "JS8 7.078", clk.t - 60, True, "", "js8", "W4E")
    say(eng, "W4D", "CALL W4E", ch="aprs")
    r = say(eng, "W4E", "Y")
    assert r.text.startswith("Thanks. W4D is on")  # introduced, not relayed
    assert len(d.relays()) == 1


def test_operator_can_end_it(tmp_path):
    d, eng, store, clk, sent, told, passed = relaydesk(tmp_path)
    say(eng, "W4C", "Y")
    assert d.end_relay("W4A-7")[0]
    assert d.relays() == [] and told[-1][2] == "Relay ended by the operator. 73" and passed[-1][4] == "Relay ended by the operator. 73"


# ---------------------------------------------------------------- the station's side
def test_station_relay_rules(rig):
    h, dw = rig
    st = h.station
    h.cfg.channel("aprs").audio, h.cfg.channel("pkt").audio = "plughw:1,0", "plughw:2,0"  # two radios
    c = type("C", (), {})()
    c.caller, c.target, c.channel = "K1ABC-7", "N0XYZ", "aprs"
    c.where = Where("js8", "JS8 7.078", 0, True, "", "pkt", "N0XYZ")  # pkt is on another sound card than aprs here
    st.cfg.switchboard["relay"] = False
    assert st._relay_ok(c) == (False, "relay chat is off (Switchboard)")
    st.cfg.switchboard["relay"] = True
    assert st._relay_ok(c)[0]
    c.where = Where("js8", "", 0, True, "", "aprs", "N0XYZ")  # same radio as the caller
    assert not st._relay_ok(c)[0]
    c.where = Where("js8", "", 0, True, "", "pkt", "VE3ABC")
    ok, why = st._relay_ok(c)
    assert not ok and "§97.115" in why


async def test_station_labels_lines_per_mode_and_never_sends_empty(rig):
    h, dw = rig
    st = h.station
    assert st._relay_send("K4LMN-9", "aprs", "N0XYZ", "JS8 7.078", "QSL sked 1900Z")
    await until(lambda: aprs_msgs_to(dw, "K4LMN-9"))
    assert any(b"N0XYZ (JS8): QSL sked 1900Z" in f.info for _, f in aprs_msgs_to(dw, "K4LMN-9"))
    from hamlet.station import relay_text
    assert relay_text("js8", "K1ABC-7", "APRS 144.390", "GE Bob: sked, tonite?") == "FM K1ABC-7 APRS - GE BOB SKED TONITE?"
    assert relay_text("keyboard", "K1ABC-7", "APRS 144.390", "hi") == "FM K1ABC-7 (APRS): hi"
    before = len(dw.tx)
    await dw.rx_aprs(0, "K4LMN-9", "W4ERJ-10", "x", msgid="5")
    st.engine.calls.intercept = lambda who, raw, ch: ("", [])  # a relayed line: nothing to say back
    await dw.rx_aprs(0, "K4LMN-9", "W4ERJ-10", "y", msgid="6")
    await asyncio.sleep(0.5)
    empties = [f for _, f in dw.tx[before:] if f.info.startswith(b":K4LMN-9 :{") or f.info.rstrip().endswith(b":")]
    assert not empties


def test_api_relay_setting_and_end(rig):
    h, dw = rig
    c = TestClient(create_app(h))
    r = c.put("/api/switchboard/settings", json={"relay": True})
    assert r.status_code == 200 and "[switchboard]" in h.cfg.path.read_text() and h.cfg.switchboard["relay"] is True
    assert c.get("/api/switchboard").json()["settings"]["relay"] is True
    d = h.station.calls
    d.locate = lambda target, ch: JS8
    d.probe = lambda w, text, on_fail=None: True
    d.relay_ok = lambda call: (True, "")
    d.relay_send = lambda *a: True
    d.notify = lambda *a: None
    d.request("K1ABC-7", "W4C", "aprs")
    d.intercept("W4C", "Y", "js8")
    sb = c.get("/api/switchboard").json()
    assert sb["relays"][0]["a"] == "K1ABC-7"
    assert c.post("/api/switchboard/relay/K1ABC-7/end").status_code == 200
    assert c.get("/api/switchboard").json()["relays"] == []


# JS8 lines that start with a JS8 command word (QSL, YES, NO, 73, RR, SK...) are normally the JS8 program's business.
# From a ham HAMLET is waiting on (his answer to a CALL, or a relay he's in) they must reach HAMLET.
from test_js8_autoreply import jf8  # noqa: E402,F401  (fixture)


async def test_js8_command_words_from_a_relay_party_are_relayed(jf8):
    h, fake = jf8
    d = h.station.calls
    passed = []
    d.relay_send = lambda dest, ch, frm, label, text: (passed.append((dest, frm, text)) or True)
    from hamlet.calls import Relay
    d._relays["K1ABC-7"] = Relay("K1ABC-7", "aprs", "APRS 144.390", "K4ABC", "js8", "JS8 7.078", 0, 1e12)
    await fake.decoded("K4ABC", "W4ERJ", "QSL 1900Z 7.078")
    await until(lambda: passed)
    assert passed[0] == ("K1ABC-7", "K4ABC", "QSL 1900Z 7.078")
    await fake.decoded("K4ABC", "W4ERJ", "73")
    await until(lambda: not d._relays)


async def test_js8_no_answer_to_a_call_is_heard(jf8):
    h, fake = jf8
    d = h.station.calls
    told = []
    d.locate = lambda target, ch: Where("js8", "JS8 7.078", 0, True, "", "js8", "K4ABC")
    d.probe = lambda w, text, on_fail=None: True
    d.notify = lambda caller, ch, text: told.append(text)
    d.request("K1ABC-7", "K4ABC", "aprs")
    await fake.decoded("K4ABC", "W4ERJ", "NO")
    await until(lambda: told)
    assert told[0].startswith("K4ABC can't talk now")


async def test_other_js8_command_words_still_go_to_the_program(jf8):
    h, fake = jf8
    seen = []
    h.station.calls.intercept = lambda who, raw, ch: (seen.append(raw) or None)
    await fake.decoded("N0XYZ", "W4ERJ", "QSL")
    await asyncio.sleep(0.4)
    assert seen == [] and fake.sent_text() == []
