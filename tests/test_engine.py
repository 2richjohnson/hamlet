import pytest
from hamlet.engine import Engine
from hamlet.site import parse_site
from hamlet.store import Store

SITE = """\
=== root
W4ERJ hamlet: 1=News 2=WX. MSG <call> <txt>, R=read, ?=help
Welcome to W4ERJ's hamlet, Johnston SC (EM93).
=> 1 news Station news
=> 2 wx Weather
=== news
NEWS: 20m Net 105 tests this week. 0=Menu
Net 105 tests on 14.105 this week.
=== wx
WX: Sunny 61F
"""


@pytest.fixture
def eng(tmp_path):
    return Engine(call="W4ERJ", site=parse_site(SITE), store=Store(tmp_path / "h.db"), now=lambda: 1_000_000.0)


def say(eng, who, text, tier="aprs", chan="aprs"):
    return eng.handle(who, text, tier=tier, channel=chan)


def test_help_on_aprs_returns_root_card(eng):
    assert say(eng, "K4ABC", "?").text == eng.site.card("root")


def test_any_unknown_first_contact_gets_root_card(eng):
    # a curious ham sends their usual text: they get the summary, not an error
    assert say(eng, "K4ABC", "hello there").text == eng.site.card("root")


def test_numbered_choice_navigates(eng):
    assert say(eng, "K4ABC", "1").text.startswith("NEWS:")


def test_zero_goes_back(eng):
    say(eng, "K4ABC", "1")
    assert say(eng, "K4ABC", "0").text == eng.site.card("root")


def test_choice_is_relative_to_caller_position(eng):
    say(eng, "K4ABC", "1")  # now on news, which has no '2'
    r = say(eng, "K4ABC", "2")
    assert "0=Menu" in r.text or "?" in r.text
    assert say(eng, "N0XYZ", "2").text.startswith("WX:")  # other caller unaffected


def test_packet_tier_gets_menu(eng):
    r = say(eng, "K4ABC", "?", tier="menu", chan="pkt145")
    assert "Welcome to W4ERJ" in r.text and " 1 Station news" in r.text


def test_cw_tier(eng):
    assert say(eng, "K4ABC", "2", tier="cw").text == "WX: SUNNY 61F K"


def test_msg_to_sysop_is_stored(eng):
    r = say(eng, "K4ABC", "MSG W4ERJ see you on net 105")
    assert "Stored" in r.text
    m = eng.store.inbox("W4ERJ")
    assert m[0]["frm"] == "K4ABC" and m[0]["text"] == "see you on net 105" and m[0]["via"] == "aprs"


def test_msg_without_callsign_goes_to_sysop(eng):
    say(eng, "K4ABC", "MSG hi rich")
    assert eng.store.inbox("W4ERJ")[0]["text"] == "hi rich"


def test_msg_to_third_party_is_held_for_pickup_and_raises_notify(eng):
    r = say(eng, "K4ABC", "MSG N0XYZ-7 meet on 145.010")
    assert eng.store.inbox("N0XYZ")[0]["text"] == "meet on 145.010"
    assert ("mail", "N0XYZ") in r.events


def test_read_returns_next_unread_and_marks_it(eng):
    say(eng, "K4ABC", "MSG N0XYZ first")
    say(eng, "K4ABC", "MSG N0XYZ second")
    r1 = say(eng, "N0XYZ-9", "R")
    assert "K4ABC" in r1.text and "first" in r1.text
    r2 = say(eng, "N0XYZ", "R")
    assert "second" in r2.text
    assert "No messages" in say(eng, "N0XYZ", "R").text


def test_read_reports_count_left(eng):
    say(eng, "K4ABC", "MSG N0XYZ a")
    say(eng, "K4ABC", "MSG N0XYZ b")
    assert "1 more" in say(eng, "N0XYZ", "R").text


def test_qrv_sets_and_where_finds(eng):
    say(eng, "K4ABC", "QRV CW 7.045 til 2100Z")
    r = say(eng, "N0XYZ", "WHERE K4ABC")
    assert "CW 7.045" in r.text


def test_where_unknown(eng):
    assert "not heard" in say(eng, "N0XYZ", "WHERE W1AW").text.lower()


def test_heard_is_recorded(eng):
    say(eng, "K4ABC-9", "?")
    h = eng.store.heard()
    assert h[0]["call"] == "K4ABC-9" and h[0]["channel"] == "aprs"


def test_caps_lists_profiles(eng):
    r = say(eng, "K4ABC", "CAPS")
    assert r.text.startswith("HAMLET/0") and "mail/0" in r.text


def test_bye_ends_session(eng):
    say(eng, "K4ABC", "1")
    r = say(eng, "K4ABC", "B", tier="menu", chan="pkt")
    assert r.bye
    assert say(eng, "K4ABC", "?").text == eng.site.card("root")


def test_chat_pages_sysop_on_packet(eng):
    r = say(eng, "K4ABC", "CHAT", tier="menu", chan="pkt")
    assert ("page", "K4ABC") in r.events


def test_commands_are_case_insensitive(eng):
    say(eng, "K4ABC", "msg w4erj lower case")
    assert eng.store.inbox("W4ERJ")[0]["text"] == "lower case"
