"""The "Needs you" queue: a CALL whose probe the guard only allows while the operator is at the station.

Away from the console, HAMLET doesn't give up on such a call: it holds it for the operator (up to HOLD_S), tells the
caller to stand by, and the console shows it on the Switchboard and as a corner card on every tab. Send = the operator
approves (he's at the console, so the guard now allows it) and the call goes on as usual; Don't or no answer in time =
the caller is offered a message. Nothing in the queue is ever sent by itself.
"""
from fastapi.testclient import TestClient

from hamlet.calls import HOLD_S, Where
from hamlet.web.api import create_app
from test_calls import desk, say
from test_station import rig  # noqa: F401  (fixture)

HELD = Where("js8", "JS8 7.078", 1_000_000.0 - 300, False, "only while you're here", "js8", "W4C", needs_op=True)


def test_held_for_the_operator_not_sent(tmp_path):
    d, eng, store, clk, sent, told = desk(tmp_path, HELD)
    r = say(eng, "W4A", "CALL W4C", ch="aprs")
    assert r.text == "Looking for W4C: heard 5 min ago on JS8 7.078. Asking the operator to call him: stand by, up to 10 min."
    assert not sent
    n = d.needs()
    assert len(n) == 1 and n[0]["caller"] == "W4A" and n[0]["target"] == "W4C" and "wants you via W4ERJ" in n[0]["air"]
    assert d.view() == []  # not "asking" anyone yet
    assert "Still looking for W4C" in say(eng, "W4A", "CALL W4D", ch="aprs").text


def test_send_asks_him_and_the_call_goes_on(tmp_path):
    d, eng, store, clk, sent, told = desk(tmp_path, HELD)
    say(eng, "W4A", "CALL W4C", ch="aprs")
    ok, why = d.approve("W4A")
    assert ok, why
    assert sent and sent[0][0] == "W4C" and "W4A (APRS 144.390) wants you via W4ERJ" in sent[0][1]
    assert d.needs() == [] and d.view()[0]["target"] == "W4C"
    say(eng, "W4C", "Y")  # his answer comes back as usual
    assert told[-1][2].startswith("W4C says YES")


def test_dont_offers_the_caller_a_message(tmp_path):
    d, eng, store, clk, sent, told = desk(tmp_path, HELD)
    say(eng, "W4A", "CALL W4C", ch="aprs")
    ok, _ = d.decline("W4A")
    assert ok and not sent and d.needs() == []
    assert told[-1][0] == "W4A" and told[-1][2].endswith("Leave a message? Y/N") and "can't call W4C" in told[-1][2]


def test_no_answer_from_the_operator_in_time(tmp_path):
    d, eng, store, clk, sent, told = desk(tmp_path, HELD)
    say(eng, "W4A", "CALL W4C", ch="aprs")
    clk.t += HOLD_S + 1
    d.tick()
    assert d.needs() == [] and not sent
    assert told[-1][0] == "W4A" and told[-1][2].endswith("Leave a message? Y/N")
    assert not d.approve("W4A")[0]  # too late


def test_station_marks_attended_only_probes_as_needs_op(rig):
    h, dw = rig
    st = h.station
    ch = h.cfg.channel("pkt")  # any mode; only the guard's two answers matter here
    st._call_may = lambda c: (False, "HF outside the automatic segments")
    st.guard._decide = lambda c, kind, mhz, state: (state == "attended", "rule")
    assert st._needs_op(ch) is True
    st.guard._decide = lambda c, kind, mhz, state: (False, "rule")
    assert st._needs_op(ch) is False


def test_api_needs_list_and_send(rig):
    h, dw = rig
    d = h.station.calls
    sent = []
    d.locate = lambda target, ch: HELD
    d.probe = lambda w, text, on_fail=None: (sent.append(text) or True)
    d.request("K1ABC-7", "W4C", "aprs")
    c = TestClient(create_app(h))
    sb = c.get("/api/switchboard").json()
    assert [n["caller"] for n in sb["needs"]] == ["K1ABC-7"] and sb["needs"][0]["expires_in"] > 0
    h.station.guard.state = lambda: "unattended"
    act = []
    h.station.guard.activity = lambda: act.append(1)
    r = c.post("/api/switchboard/needs/K1ABC-7", json={"send": True})
    assert r.status_code == 200 and sent and act  # pressing Send = the operator is at the console
    assert c.get("/api/switchboard").json()["needs"] == []
    assert c.post("/api/switchboard/needs/K1ABC-7", json={"send": True}).status_code == 409
