"""Conversation hold (to-do 58, Rich 2026-12-28: "yes especially with my own chatting or terminal communication").

A scheduled beacon / CQ / heartbeat waits while its channel is in conversation: Rich's own messages (from the console
or his HT through HAMLET), his terminal sessions, a visitor's session, an APRS message waiting for its ack, a relay or
CALL, directed traffic to or from us. It goes only after the channel has been quiet a while; a slot missed during a
chat is skipped (the interval starts again at the chat's end); after an hour of holding, the next quiet minute will do.
Replies, acks, station ID and manual "Send now" are never held.
"""
import time

from hamlet.hold import CAP_S, ConversationHold
from hamlet.station import TermSession
from test_station import rig, until  # noqa: F401  (fixture)


# ------------------------------------------------------------------ the rule on its own
def test_quiet_channel_sends():
    h = ConversationHold(now=lambda: 1000.0)
    assert h.decide("aprs", "aprs") == ("send", "")


def test_recent_traffic_holds_then_the_slot_is_skipped():
    t = [1000.0]
    h = ConversationHold(now=lambda: t[0])
    h.touch("aprs", "W4ERJ-9 -> KM4PHT-5")
    t[0] += 60
    assert h.decide("aprs", "aprs") == ("hold", "W4ERJ-9 -> KM4PHT-5")
    assert h.held_reason("aprs") == "W4ERJ-9 -> KM4PHT-5"
    t[0] += 200  # quiet for 200 s > 180
    assert h.decide("aprs", "aprs") == ("later", "")  # don't send a late one: restart from the chat's end
    assert h.held_reason("aprs") is None
    assert h.decide("aprs", "aprs") == ("send", "")


def test_js8_quiet_window_is_shorter():
    t = [1000.0]
    h = ConversationHold(now=lambda: t[0])
    h.touch("js8", "K1ABC -> W4ERJ")
    t[0] += 100
    assert h.decide("js8", "js8")[0] == "send"
    h.touch("aprs", "x")
    assert h.decide("aprs", "aprs")[0] == "hold"


def test_an_open_session_holds_however_quiet():
    h = ConversationHold(now=lambda: 1000.0)
    assert h.decide("pkt", "packet", active="your terminal session with N0HI-7") == \
        ("hold", "your terminal session with N0HI-7")


def test_after_an_hour_the_next_quiet_minute_will_do():
    t = [1000.0]
    h = ConversationHold(now=lambda: t[0])
    h.touch("aprs", "chat")
    assert h.decide("aprs", "aprs")[0] == "hold"
    t[0] += CAP_S + 1
    h.touch("aprs", "chat")
    t[0] += 30
    assert h.decide("aprs", "aprs")[0] == "hold"  # still talking
    t[0] += 40  # 70 s quiet: enough after an hour of holding
    assert h.decide("aprs", "aprs") == ("send", "")


# ------------------------------------------------------------------ in the station
def statuses(dw):
    return [f for _, f in dw.tx if f.info.startswith(b">")]


async def test_my_ht_chatting_on_aprs_holds_the_status_beacon(rig):
    h, dw = rig
    st = h.station
    await dw.rx_aprs(0, "W4ERJ-9", "KM4PHT-5", "on my way home", msgid="3")  # Rich's HT, heard on the channel
    await until(lambda: "aprs" in st.hold.last)
    now = time.time()
    st._next_beacon["aprs"] = now - 1
    await st._beacon_tick(now)
    assert statuses(dw) == []
    assert "KM4PHT-5" in st.status()["beacon_held"]["aprs"]
    assert any(r["kind"] == "hold" for r in h.store.recent_log(10))
    st.hold.last["aprs"] -= 400  # the chat ended 400 s ago
    await st._beacon_tick(time.time())
    assert statuses(dw) == []  # that slot is skipped...
    assert st._next_beacon["aprs"] > time.time() + 20 * 60  # ...the next is a full interval after the chat
    assert st.status()["beacon_held"] == {}


async def test_strangers_talking_do_not_hold(rig):
    h, dw = rig
    st = h.station
    await dw.rx_aprs(0, "K4ABC-9", "KM4PHT-5", "hi Bob", msgid="4")
    await __import__("asyncio").sleep(0.3)
    st._next_beacon["aprs"] = time.time() - 1
    await st._beacon_tick(time.time())
    await until(lambda: len(statuses(dw)) == 1)


async def test_my_console_message_holds(rig):
    h, dw = rig
    st = h.station
    await st.send_message("K4ABC-9", "73 Bob", route="aprs")
    await until(lambda: any(f.info.startswith(b":K4ABC-9  :73 Bob{") for _, f in dw.tx))
    st._next_beacon["aprs"] = time.time() - 1
    await st._beacon_tick(time.time())
    assert statuses(dw) == []
    assert st.status()["beacon_held"].get("aprs")


async def test_a_terminal_session_holds_that_channel_only(rig):
    h, dw = rig
    st = h.station
    st.terms["N0HI-7"] = TermSession(port=1, own="W4ERJ-7")
    now = time.time()
    st._next_beacon["pkt"] = st._next_beacon["aprs"] = now - 1
    await st._beacon_tick(now)
    await until(lambda: len(statuses(dw)) == 1)  # APRS went
    assert not [f for _, f in dw.tx if f.dst == "BEACON"]  # packet held
    assert "N0HI-7" in st.status()["beacon_held"]["pkt"]


async def test_our_own_beacon_and_send_now_are_not_conversation(rig):
    h, dw = rig
    st = h.station
    st.terms["N0HI-7"] = TermSession(port=1, own="W4ERJ-7")
    await st.beacon_now("pkt", manual=True)  # Send now: Rich pressed it, never held
    await until(lambda: any(f.dst == "BEACON" for _, f in dw.tx))
    del st.terms["N0HI-7"]
    await st.beacon_now("aprs", manual=True)
    await until(lambda: len(statuses(dw)) == 1)
    assert "aprs" not in st.hold.last and "pkt" not in st.hold.last
