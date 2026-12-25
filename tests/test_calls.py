"""CALL <call> (calls.py): ask, introduce, take a message; and end to end over APRS with the fake Direwolf."""
import asyncio

import pytest

from hamlet.calls import CallDesk, Where
from hamlet.engine import Engine
from hamlet.site import parse_site
from hamlet.store import Store

from test_station import aprs_msgs_to, rig, until  # noqa: F401  (rig is a fixture)


class Clock:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t


def desk(tmp_path, where=None, probe_ok=True):
    clk = Clock()
    store = Store(tmp_path / "h.sqlite")
    d = CallDesk(store, "W4ERJ", now=clk)
    sent, told = [], []
    d.locate = lambda target, ch: where or Where("none")
    d.probe = lambda w, text, on_fail=None: (sent.append((w.dest, text, on_fail)) or probe_ok)
    d.notify = lambda caller, ch, text: told.append((caller, ch, text))
    d.label_of = lambda ch: {"js8": "JS8 7.078", "aprs": "APRS 144.390"}.get(ch, ch)
    eng = Engine("W4ERJ", parse_site("=== root\nW4ERJ hamlet\n"), store, now=clk)
    eng.calls = d
    return d, eng, store, clk, sent, told


def say(eng, who, text, ch="js8"):
    return eng.handle(who, text, tier="aprs", channel=ch)


def test_refusals(tmp_path):
    d, eng, *_ = desk(tmp_path)
    assert say(eng, "W4A", "CALL").text.startswith("CALL <call>")
    assert say(eng, "W4A", "CALL hello").text.startswith("CALL <call>")
    assert "That's you" in say(eng, "W4A-9", "CALL W4A").text
    assert "this hamlet" in say(eng, "W4A", "CALL W4ERJ-10").text


def test_same_mode_introduces(tmp_path):
    w = Where("here", "JS8 7.078", 1_000_000.0 - 300, channel="js8", dest="W4C")
    d, eng, store, clk, sent, told = desk(tmp_path, w)
    r = say(eng, "W4A", "CALL W4C")
    assert r.text == "W4C was on this mode 5 min ago. Call him direct, or MSG him." and not sent


def test_not_heard_offers_a_message(tmp_path):
    d, eng, store, *_ = desk(tmp_path)
    assert say(eng, "W4A", "CALL W4C").text == "W4C not heard here. Leave a message? Y/N"
    assert say(eng, "W4A", "y").text == "Type your message for W4C (one line)."
    r = say(eng, "W4A", "QRV 40M 2100Z, call me")
    assert r.text == "Stored for W4C. He's told when he's heard here." and r.events == [("mail", "W4C")]
    m = store.inbox("W4C")[0]
    assert (m["frm"], m["text"], m["via"]) == ("W4A", "QRV 40M 2100Z, call me", "js8")
    assert say(eng, "W4A", "CALL W4D").text.endswith("Y/N")
    assert say(eng, "W4A", "N").text == "OK. 73" and not store.inbox("W4D")


def test_other_commands_close_the_offer(tmp_path):
    d, eng, store, *_ = desk(tmp_path)
    say(eng, "W4A", "CALL W4C")
    assert "W4C" not in say(eng, "W4A", "?").text and "W4A" not in d.offers   # the menu, as normal


def test_asks_and_passes_yes_back(tmp_path):
    w = Where("aprs", "APRS 144.390", 1_000_000.0 - 720, True, channel="aprs", dest="W4C-9")
    d, eng, store, clk, sent, told = desk(tmp_path, w)
    r = say(eng, "W4A", "CALL W4C")
    assert r.text == "Looking for W4C on APRS 144.390. Asking him, stand by."
    assert sent[0][:2] == ("W4C-9", "W4A (JS8 7.078) wants you via W4ERJ. Y, N or SKED <when>?")
    assert len(sent[0][1]) <= 67                                                # one APRS message
    assert say(eng, "W4A", "CALL W4C").text == "Still looking for W4C. Stand by."
    r = say(eng, "W4C-9", "Y", ch="aprs")
    assert r.text == "Thanks. W4A is on JS8 7.078. 73"
    assert told == [("W4A", "js8", "W4C says YES. He's on APRS 144.390: meet him there.")]
    assert "Y" not in say(eng, "W4C-9", "Y", ch="aprs").text[:2] or not d.calls   # a second Y is just input again


def test_no_and_sked(tmp_path):
    w = Where("aprs", "APRS 144.390", 1_000_000.0 - 60, True, channel="aprs", dest="W4C-9")
    d, eng, store, clk, sent, told = desk(tmp_path, w)
    say(eng, "W4A", "CALL W4C")
    assert say(eng, "W4C-9", "no", ch="aprs").text == "OK, I'll tell him. 73"
    assert told[-1][2] == "W4C can't talk now. MSG W4C <text> to leave a message."
    assert say(eng, "W4B", "CALL W4C").text == "W4C can't talk right now. MSG W4C <text> to leave a message."
    clk.t += 3601
    say(eng, "W4B", "CALL W4C")
    assert say(eng, "W4C-9", "SKED 2100Z 7.078 JS8", ch="aprs").text == "Passed to W4B. 73"
    assert told[-1] == ("W4B", "js8", "W4C says SKED 2100Z 7.078 JS8")


def test_no_answer_then_message(tmp_path):
    w = Where("js8", "JS8 14.078", 1_000_000.0 - 600, True, channel="js8b", dest="W4C")
    d, eng, store, clk, sent, told = desk(tmp_path, w)
    say(eng, "W4A", "CALL W4C", ch="aprs")
    clk.t += 5 * 60
    d.tick()
    assert not told                                                             # JS8 is slow: 6 minutes
    clk.t += 61
    d.tick()
    assert told == [("W4A", "aprs", "No answer from W4C (JS8 14.078). Leave a message? Y/N")]
    say(eng, "W4A", "Y", ch="aprs")
    say(eng, "W4A", "Call me on 40m tonight", ch="aprs")
    assert store.inbox("W4C")[0]["text"] == "Call me on 40m tonight"
    assert say(eng, "W4C", "Y").text != "Thanks. W4A is on APRS 144.390. 73"     # the call is over


def test_failed_aprs_delivery_is_no_answer(tmp_path):
    w = Where("aprs", "APRS 144.390", 1_000_000.0 - 60, True, channel="aprs", dest="W4C-9")
    d, eng, store, clk, sent, told = desk(tmp_path, w)
    say(eng, "W4A", "CALL W4C")
    sent[0][2]()                                                               # retries ran out, no ack
    assert told[-1][2] == "No answer from W4C (APRS 144.390). Leave a message? Y/N"


def test_cant_ask_and_cant_send(tmp_path):
    w = Where("js8", "JS8 7.078", 1_000_000.0 - 1200, False, "outside the §97.221(b) segments", "js8", "W4C")
    d, eng, *_ = desk(tmp_path, w)
    assert say(eng, "W4A", "CALL W4C", ch="aprs").text == \
        "W4C on JS8 20 min ago, can't call now. Leave a message? Y/N"
    w2 = Where("aprs", "APRS 144.390", 1_000_000.0 - 60, True, channel="aprs", dest="W4C-9")
    d, eng, *_ = desk(tmp_path, w2, probe_ok=False)
    assert "couldn't send to him. Leave a message? Y/N" in say(eng, "W4A", "CALL W4C").text


def test_three_calls_an_hour(tmp_path):
    d, eng, *_ = desk(tmp_path)
    for t in ("W4B", "W4C", "W4D"):
        say(eng, "W4A", f"CALL {t}")
        say(eng, "W4A", "N")
    assert say(eng, "W4A", "CALL W4F").text == "That's 3 calls this hour. MSG W4F <text> to leave a message."


async def test_call_over_aprs_end_to_end(rig):  # noqa: F811
    h, dw = rig
    await dw.rx_raw(0, "N0XYZ-9", "APRS", b">mobile")                           # N0XYZ heard on APRS
    await dw.rx_aprs(0, "K4ABC", "W4ERJ-10", "CALL N0XYZ", msgid="21")
    await until(lambda: any(b"Looking for N0XYZ" in f.info for _, f in aprs_msgs_to(dw, "K4ABC")))
    await until(lambda: any(b"K4ABC (APRS) wants you via W4ERJ. Y, N or SKED <when>?" in f.info for _, f in aprs_msgs_to(dw, "N0XYZ-9")))
    await dw.rx_aprs(0, "N0XYZ-9", "W4ERJ-10", "Y", msgid="3")
    await until(lambda: any(b"N0XYZ says YES. He's on APRS: meet him there." in f.info for _, f in aprs_msgs_to(dw, "K4ABC")))
    assert any(b"Thanks. K4ABC is on APRS. 73" in f.info for _, f in aprs_msgs_to(dw, "N0XYZ-9"))


async def test_call_unknown_then_leave_a_message(rig):  # noqa: F811
    h, dw = rig
    await dw.rx_aprs(0, "K4ABC", "W4ERJ-10", "CALL W4ZZZ", msgid="31")
    await until(lambda: any(b"W4ZZZ not heard here. Leave a message? Y/N" in f.info for _, f in aprs_msgs_to(dw, "K4ABC")))
    await dw.rx_aprs(0, "K4ABC", "W4ERJ-10", "Y", msgid="32")
    await until(lambda: any(b"Type your message for W4ZZZ" in f.info for _, f in aprs_msgs_to(dw, "K4ABC")))
    await dw.rx_aprs(0, "K4ABC", "W4ERJ-10", "Net at 2000 on 145.010", msgid="33")
    await until(lambda: h.store.unread_count("W4ZZZ") == 1)
    assert h.store.inbox("W4ZZZ")[0]["text"] == "Net at 2000 on 145.010"





# Rich, 2026-12-25: "K0TFW heard 61 min ago on JS8 14.078, I can't call him from here now. Leave a message? Y/N"
# went out as two APRS messages, the second reading "now. Leave a message? Y/N". Every CALL answer fits one.
@pytest.mark.parametrize("where", [
    Where("none"),
    Where("far", "JS8 14.078", 0, False, "not heard lately", "js8", "VE3ABCD"),
    Where("js8", "JS8 14.078", 0, False, "unattended outside the automatic segments", "js8", "VE3ABCD"),
    Where("js8", "JS8 14.078", 0, False, "x", "js8", "VE3ABCD", needs_op=True),
    Where("js8", "JS8 14.078", 0, True, "", "js8", "VE3ABCD"),
    Where("here", "APRS 144.390", 0, True, "", "aprs", "VE3ABCD"),
])
def test_every_call_answer_fits_one_aprs_message(tmp_path, where):
    from hamlet.aprs import MAX_TEXT
    d, eng, store, clk, sent, told = desk(tmp_path, where=where)
    clk.t += 1
    where.seen = clk.t - 61 * 60
    r = d.request("KB4ABC-10", "VE3ABCD", "aprs")
    assert len(r) <= MAX_TEXT, r


def test_too_old_to_call_says_so_plainly(tmp_path):
    d, eng, store, clk, sent, told = desk(tmp_path, where=Where("far", "JS8 14.078", 0, False, "not heard lately", "js8", "K0TFW"))
    clk.t += 1
    d.locate("K0TFW", "aprs").seen = clk.t - 61 * 60
    r = d.request("W4ERJ-7", "K0TFW", "aprs")
    assert r.startswith("K0TFW last heard 61 min ago on JS8") and r.endswith("Leave a message? Y/N")
