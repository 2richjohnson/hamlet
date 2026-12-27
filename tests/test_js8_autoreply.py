"""To-do 50: JF8Call's own transmissions show in Monitor, Operate and the log.

JF8Call answers "@SNR?"/"@INFO?"/"@GRID?"/"@STATUS?"/"@HEARING?" (its own forms) addressed to us by itself and tells
HAMLET only
"tx.started"/"tx.finished", without the text. HAMLET pairs a transmission it didn't ask for with the query that
prompted it, so the sysop sees "W4ERJ -> K4ABC: SNR -12 dB (JF8Call auto-reply)"; anything else JF8Call sends by
itself shows as "JF8Call transmitted (not from the console)". Nothing is ever sent unseen.

JS8Call sends the same queries without the "@" ("K4ABC: W4ERJ SNR?"). Real JF8Call doesn't answer those, so HAMLET
does, in JS8Call's wording ("SNR -12"). The fake JF8Call behaves like the real one here.
"""
import asyncio

import pytest

from hamlet.app import build
from hamlet.config import load_config
from hamlet.sim.fakejf8 import FakeJF8Call
from test_links import CFG, SITE, until


@pytest.fixture
async def jf8(tmp_path):
    fake = FakeJF8Call()
    await fake.start()
    (tmp_path / "site.txt").write_text(SITE)
    (tmp_path / "hamlet.toml").write_text(CFG.format(driver="jf8call", url=fake.url, port=0))
    h = build(load_config(tmp_path / "hamlet.toml"), data_dir=tmp_path)
    h.station.guard.state = lambda: "unattended"
    await h.station.start()
    await until(lambda: h.station.js8_up)
    yield h, fake
    await h.station.stop()
    await fake.stop()


def tx_lines(h):
    return [e for e in h.bus.history if e.get("type") == "monitor" and e.get("dir") == "tx"]


async def test_jf8_form_snr_query_is_left_to_jf8call_and_its_reply_is_shown(jf8):
    h, fake = jf8
    await fake.decoded("K4ABC", "W4ERJ", "@SNR?", snr=-12)  # the fake auto-replies, like real JF8Call
    await until(lambda: tx_lines(h))
    assert fake.auto_replies == [("K4ABC", "@SNR?")] and fake.sent_text() == []  # HAMLET doesn't answer it too
    t = tx_lines(h)[-1]
    assert (t["src"], t["dst"], t["info"]) == ("W4ERJ", "K4ABC", "SNR -12 dB (JF8Call auto-reply)")
    assert t.get("auto") is True
    assert any(r["kind"] == "auto" and "K4ABC" in r["text"] for r in h.store.recent_log(20))


@pytest.mark.parametrize("snr,reply", [(-25, "KF7MIX SNR -25"), (-5, "KF7MIX SNR -05"), (7, "KF7MIX SNR +07")])
async def test_js8call_form_snr_query_is_answered_by_hamlet(jf8, snr, reply):
    """The KF7MIX case: JS8Call's "W4ERJ SNR?" got no answer from JF8Call or HAMLET."""
    h, fake = jf8
    await fake.decoded("KF7MIX", "W4ERJ", "SNR?", snr=snr)
    await until(lambda: fake.sent_text())
    await asyncio.sleep(0.3)
    assert fake.sent_text() == [reply] and fake.auto_replies == []
    assert len(tx_lines(h)) == 1 and not tx_lines(h)[0].get("auto")  # one line: HAMLET's, not a JF8Call guess
    assert any(r["kind"] == "auto" and "HAMLET answered SNR?" in r["text"] for r in h.store.recent_log(20))


@pytest.mark.parametrize("body,reply", [("GRID?", "N0XYZ GRID EM93"), ("STATUS?", "N0XYZ STATUS HAMLET ON"),
                                        ("HEARING?", "N0XYZ HEARING NONE")])
async def test_other_js8call_form_queries_are_answered(jf8, body, reply):
    h, fake = jf8
    await fake.decoded("N0XYZ", "W4ERJ", body)
    await until(lambda: fake.sent_text())
    assert fake.sent_text() == [reply]


async def test_info_query_points_to_the_menu(jf8):
    h, fake = jf8
    await fake.decoded("N0XYZ", "W4ERJ", "INFO?")
    await until(lambda: fake.sent_text())
    s = fake.sent_text()[0]
    assert s.startswith("N0XYZ INFO HAMLET ") and s.endswith("EM93. SEND W4ERJ MENU")


async def test_hearing_lists_recent_stations_not_the_asker(jf8):
    h, fake = jf8
    for c in ("K1ABC", "W2DEF"):
        await fake.decoded(c, "@HB", "HEARTBEAT", type_name="Heartbeat")
    await until(lambda: len(h.station.heard.recent_direct("js8")) >= 2)
    await fake.decoded("N0XYZ", "W4ERJ", "HEARING?")
    await until(lambda: fake.sent_text())
    words = fake.sent_text()[0].split()
    assert words[:2] == ["N0XYZ", "HEARING"] and set(words[2:]) == {"K1ABC", "W2DEF"}


async def test_repeated_queries_get_one_answer_a_minute(jf8):
    h, fake = jf8
    for _ in range(5):  # a JS8Call operator who repeats SNR? while waiting (or a robot)
        await fake.decoded("KF7MIX", "W4ERJ", "SNR?")
    await fake.decoded("KF7MIX", "W4ERJ", "GRID?")  # a different question still gets its answer
    await asyncio.sleep(0.6)
    assert fake.sent_text() == ["KF7MIX SNR -12", "KF7MIX GRID EM93"]


async def test_js8call_form_queries_to_a_group_are_not_answered(jf8):
    h, fake = jf8
    await fake.decoded("KF7MIX", "@ALLCALL", "SNR?")
    await asyncio.sleep(0.4)
    assert fake.sent_text() == []


@pytest.mark.parametrize("body,info", [("@GRID?", "GRID EM93 (JF8Call auto-reply)"),
                                       ("@INFO?", "INFO (JF8Call auto-reply)"),
                                       ("@STATUS?", "STATUS (JF8Call auto-reply)"),
                                       ("@HEARING?", "HEARING (JF8Call auto-reply)")])
async def test_other_queries_too(jf8, body, info):
    h, fake = jf8
    await fake.decoded("N0XYZ", "W4ERJ", body)
    await until(lambda: tx_lines(h))
    assert tx_lines(h)[-1]["info"] == info and fake.sent_text() == []


async def test_an_unexplained_transmission_still_shows(jf8):
    h, fake = jf8
    await fake.event("tx.started")
    await until(lambda: tx_lines(h))
    t = tx_lines(h)[-1]
    assert t["info"] == "JF8Call transmitted (not from the console)" and t["dst"] == "*"
    for _ in range(3):  # the same transmission's later frames: one line, not four
        await fake.event("tx.started")
    await asyncio.sleep(0.3)
    assert len(tx_lines(h)) == 1


async def test_hamlets_own_sends_are_not_shown_twice(jf8):
    h, fake = jf8
    await fake.decoded("K4ABC", "W4ERJ", "MENU")  # HAMLET answers with the card; the fake then says tx.started
    await until(lambda: fake.sent_text())
    await asyncio.sleep(0.4)
    assert len(tx_lines(h)) == 1 and not tx_lines(h)[0].get("auto")


async def test_a_query_for_someone_else_is_not_ours(jf8):
    h, fake = jf8
    await fake.decoded("K4ABC", "N0XYZ", "@SNR?")
    await asyncio.sleep(0.3)
    await fake.event("tx.started")
    await until(lambda: tx_lines(h))
    assert tx_lines(h)[-1]["info"] == "JF8Call transmitted (not from the console)"


async def test_live_band_view_gets_every_frame_and_finished_message(jf8):
    """27 Dec: the Monitor showed one line per finished message, so a QSO between other stations looked like
    silence. Each decoded transmission now goes to the Operate tab's "On the air now" view (display only)."""
    h, fake = jf8
    await fake.frame("AC1UD: AE0TG ABOUT THE SAME AS ", "ABOUT THE SAME AS ", snr=0, freq_hz=1202)
    await fake.decoded("AE0TG", "@ALLCALL", "CQ CQ CQ EN33", type_name="Heartbeat", snr=-11, freq_hz=1513)
    live = lambda: [e for e in h.bus.history if e.get("type") == "js8_rx"]
    await until(lambda: len(live()) >= 2)
    f, d = live()[:2]
    assert (f["src"], f["text"], f["complete"], f["hz"], f["snr"]) == ("AC1UD", "ABOUT THE SAME AS", False, 1202, 0)
    assert (d["src"], d["whole"], d["complete"], d["hz"]) == ("AE0TG", "@ALLCALL CQ CQ CQ EN33", True, 1513)
    assert fake.sent_text() == []                                  # nothing answered from a frame
