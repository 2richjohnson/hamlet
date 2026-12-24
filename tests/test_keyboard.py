import asyncio

import pytest

from hamlet.keyboard import Framer, KeyboardLink, MODES, frame_reply, load_profile, pick_modem
from hamlet.sim.fakefldigi import FakeFldigi


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_over_ending_in_k():
    f = Framer("W4ERJ")
    assert f.feed("cq cq\nW4ERJ DE K1ABC MENU K\n") and [(o.frm, o.text) for o in f.feed("")] == []
    f = Framer("W4ERJ")
    out = f.feed("W4ERJ W4ERJ DE K1ABC K1ABC 1 KN ")
    assert [(o.frm, o.text) for o in out] == [("K1ABC", "1")]


def test_over_arrives_in_pieces_and_noise_is_ignored():
    f = Framer("W4ERJ")
    assert f.feed("e t ie W4E") == []
    assert f.feed("RJ de k1a") == []
    assert f.feed("bc msg hello rich ") == []
    out = f.feed("k ")
    assert [(o.frm, o.text) for o in out] == [("K1ABC", "MSG HELLO RICH")]


def test_over_without_k_counts_once_the_text_stops():
    clk = Clock()
    f = Framer("W4ERJ", idle_s=6, now=clk)
    assert f.feed("W4ERJ DE N3XYZ ?") == []
    clk.t = 3
    assert f.tick() == []
    clk.t = 7
    assert [(o.frm, o.text) for o in f.tick()] == [("N3XYZ", "?")]


def test_ssid_and_signoff_and_other_stations():
    f = Framer("W4ERJ-12")
    assert f.feed("K4XYZ DE K1ABC HELLO K ") == []  # not for us
    out = f.feed("W4ERJ DE KB2CDE/P 2 W4ERJ DE KB2CDE/P K ")
    assert [(o.frm, o.text) for o in out] == [("KB2CDE/P", "2")]


def test_reply_is_identified_at_both_ends():
    r = frame_reply("K1ABC", "W4ERJ", "1 News\n2 Station")
    assert r.startswith("K1ABC DE W4ERJ\n") and r.endswith("K1ABC DE W4ERJ K\n") and "1 NEWS\n2 STATION" in r


def test_modem_names_match_across_fldigi_spellings():
    p = load_profile("fldigi")
    assert pick_modem(p.modes["olivia-8-250"], ["BPSK31", "OLIVIA-8/250"]) == "OLIVIA-8/250"
    assert pick_modem(p.modes["olivia-8-250"], ["OL 8-250"]) == "OL 8-250"
    assert pick_modem(p.modes["psk31"], ["RTTY"]) is None
    assert set(p.modes) == set(MODES)  # every preset has fldigi names


@pytest.fixture
def fake():
    f = FakeFldigi()
    f.start()
    yield f
    f.stop()


async def until(pred, timeout=5.0):
    t = asyncio.get_running_loop().time() + timeout
    while not pred():
        if asyncio.get_running_loop().time() > t:
            raise AssertionError("condition not met in time")
        await asyncio.sleep(0.02)


class Ptt:
    def __init__(self):
        self.log = []

    async def key(self, on):
        self.log.append(on)


async def test_link_applies_the_preset_and_hands_over_overs(fake):
    overs = []
    link = KeyboardLink(load_profile("fldigi"), "olivia-8-250", "W4ERJ", overs.append, url=fake.url,
                        carrier=1200, poll_s=0.05)
    link.start()
    try:
        await until(lambda: link.up)
        assert fake.modem == "OLIVIA-8/250" and fake.carrier == 1200
        assert fake.rsid is False and fake.txid is False and fake.squelch is True and fake.afc is True
        fake.hear("W4ERJ DE K1ABC MENU K ")
        await until(lambda: overs)
        assert (overs[0].frm, overs[0].text) == ("K1ABC", "MENU")
    finally:
        await link.stop()


async def test_send_keys_the_radio_around_the_transmission(fake):
    link = KeyboardLink(load_profile("fldigi"), "psk31", "W4ERJ", lambda o: None, url=fake.url, poll_s=0.05)
    link.start()
    ptt = Ptt()
    try:
        await until(lambda: link.up)
        await link.send(frame_reply("K1ABC", "W4ERJ", "HELLO"), ptt=ptt)
        assert fake.sent == ["K1ABC DE W4ERJ\nHELLO\nK1ABC DE W4ERJ K"]
        assert ptt.log == [True, False]
    finally:
        await link.stop()


async def test_a_stuck_transmission_is_aborted_and_unkeyed(fake):
    fake.stuck = True
    link = KeyboardLink(load_profile("fldigi"), "psk31", "W4ERJ", lambda o: None, url=fake.url, poll_s=0.05)
    link.start()
    ptt = Ptt()
    try:
        await until(lambda: link.up)
        with pytest.raises(TimeoutError):
            await link.send("K1ABC DE W4ERJ HI K", ptt=ptt, max_s=1.5)
        assert ptt.log == [True, False] and fake.state == "RX"
    finally:
        await link.stop()


async def test_fldigi_without_the_mode_reports_why(fake):
    fake.names = ["CW", "RTTY"]
    link = KeyboardLink(load_profile("fldigi"), "psk31", "W4ERJ", lambda o: None, url=fake.url, poll_s=0.05)
    link.start()
    try:
        await until(lambda: link.error)
        assert not link.up and "psk31" in link.error
    finally:
        await link.stop()



async def test_what_fldigi_heard_before_we_connected_is_shown_but_never_answered(fake):
    """fldigi keeps its receive window: show its recent part (Operate's listen-only panes after a HAMLET restart),
    but never treat it as overs: an old 'W4ERJ DE K1ABC MENU K' must not get an answer now."""
    fake.window = "Read macros from x\nW4ERJ DE K1ABC MENU K \nCQ CQ DE N0AN N0AN K \n"
    fake.hear("W4ERJ DE K1ABC MENU K ")  # also still unread in rx.get_data
    overs, backlog = [], []
    link = KeyboardLink(load_profile("fldigi"), "olivia-8-250", "W4ERJ", overs.append, url=fake.url, poll_s=0.05,
                        on_backlog=backlog.append)
    link.start()
    try:
        await until(lambda: link.up and backlog)
        assert "CQ CQ DE N0AN" in backlog[0]
        await asyncio.sleep(0.4)
        assert overs == []
    finally:
        await link.stop()
