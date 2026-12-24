"""To-do 50: JF8Call's own transmissions show in Monitor, Operate and the log.

JF8Call answers SNR?/INFO?/GRID?/STATUS?/HEARING? addressed to us by itself (auto-reply) and tells HAMLET only
"tx.started"/"tx.finished", without the text. HAMLET pairs a transmission it didn't ask for with the query that
prompted it, so the sysop sees "W4ERJ -> K4ABC: SNR -12 dB (JF8Call auto-reply)"; anything else JF8Call sends by
itself shows as "JF8Call transmitted (not from the console)". Nothing is ever sent unseen.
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


@pytest.mark.parametrize("body", ["@SNR?", "SNR?"])
async def test_snr_query_is_left_to_jf8call_and_its_reply_is_shown(jf8, body):
    h, fake = jf8
    await fake.decoded("K4ABC", "W4ERJ", body, snr=-12)
    await asyncio.sleep(0.4)
    assert fake.sent_text() == []  # HAMLET doesn't answer it too (no microsite card for SNR?)
    await fake.event("tx.started")  # JF8Call's auto-reply goes out
    await until(lambda: tx_lines(h))
    t = tx_lines(h)[-1]
    assert (t["src"], t["dst"], t["info"]) == ("W4ERJ", "K4ABC", "SNR -12 dB (JF8Call auto-reply)")
    assert t.get("auto") is True
    assert any(r["kind"] == "auto" and "K4ABC" in r["text"] for r in h.store.recent_log(20))


@pytest.mark.parametrize("body,info", [("@GRID?", "GRID EM93 (JF8Call auto-reply)"),
                                       ("@INFO?", "INFO (JF8Call auto-reply)"),
                                       ("@STATUS?", "STATUS (JF8Call auto-reply)"),
                                       ("@HEARING?", "HEARING (JF8Call auto-reply)")])
async def test_other_queries_too(jf8, body, info):
    h, fake = jf8
    await fake.decoded("N0XYZ", "W4ERJ", body)
    await asyncio.sleep(0.3)
    await fake.event("tx.started")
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
