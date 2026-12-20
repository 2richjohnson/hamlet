import pytest

from hamlet.config import Channel
from hamlet.guard import Guard, mhz, in_auto_segment

T0 = 1_000_000.0


class Clock:
    t = T0

    def __call__(self):
        return self.t


@pytest.fixture
def g():
    c = Clock()
    gd = Guard(idle_minutes=10, now=c)
    gd.clock = c
    return gd


APRS = Channel("aprs", "APRS", "aprs", 0, "W4ERJ-10", freq="144.390")
NET105 = Channel("net105", "Net 105", "packet", 4, "W4ERJ-7", freq="14.105 LSB", modem=300)
JS8 = Channel("js8", "JS8", "js8", 0, "W4ERJ", freq="14.078")
NOFREQ_HF = Channel("hf", "HF", "packet", 2, "W4ERJ-7", modem=300)


def test_freq_parsing_and_segments():
    assert mhz("14.105 LSB") == 14.105 and mhz("144.390") == 144.39 and mhz("") is None
    assert in_auto_segment(14.105) and in_auto_segment(14.097) and in_auto_segment(7.103)
    assert not in_auto_segment(14.078) and not in_auto_segment(14.0998)


def test_starts_unattended(g):
    assert g.state() == "unattended"


def test_attendance_lapses_after_idle_timeout(g):
    g.activity()
    assert g.state() == "attended"
    g.clock.t += 9 * 60
    g.heartbeat()
    assert g.state() == "attended"
    g.clock.t += 2 * 60
    g.heartbeat()
    assert g.state() == "unattended"


def test_control_link_loss_cuts_off_within_3_minutes(g):
    g.activity()
    g.clock.t += 100  # no heartbeat for 100 s: the browser / VPN link is gone
    assert g.state() == "unattended"


def test_warning_before_lapse(g):
    g.activity()
    g.clock.t += 9 * 60 + 5
    g.heartbeat()
    assert g.lapse_in() < 60


def test_vhf_allows_everything_unattended(g):
    for kind in ("reply", "unprompted", "beacon"):
        assert g.check(APRS, kind).allow


def test_hf_inside_auto_segment_allows_unattended_unprompted(g):
    assert g.check(NET105, "unprompted").allow and g.check(NET105, "beacon").allow


def test_hf_outside_segment_unattended_reply_only(g):
    assert g.check(JS8, "reply").allow
    d = g.check(JS8, "unprompted")
    assert not d.allow and "97.221" in d.rule
    assert not g.check(JS8, "beacon").allow


def test_hf_outside_segment_attended_allows_all(g):
    g.activity()
    assert g.check(JS8, "unprompted").allow


def test_sysop_needs_attendance_and_touches_it(g):
    d = g.check(JS8, "sysop")
    assert d.allow and g.state() == "attended"  # sending from the console *is* being there


def test_unknown_hf_frequency_is_treated_strictly(g):
    assert not g.check(NOFREQ_HF, "unprompted").allow


def test_plain_text_only(g):
    assert g.check(APRS, "reply", b"hello 73").allow
    assert not g.check(APRS, "reply", b"\x00\x01binary").allow


def test_audit_log_records_refusals(g):
    g.check(JS8, "unprompted")
    assert g.audit[-1]["result"] == "refused" and g.audit[-1]["channel"] == "js8"


def test_listen_only_refuses_everything_even_attended():
    gd = Guard(listen_only=True)
    gd.activity()
    for kind in ("reply", "unprompted", "beacon", "sysop"):
        d = gd.check(APRS, kind)
        assert not d.allow and "listen-only" in d.rule



def _vara(freq, bw=2300):
    return Channel("vara", "VARA", "vara", 12, "W4ERJ", freq=freq, bw=bw)


def test_vara_checks_the_whole_occupied_span_not_the_dial(g):
    """A 2300 Hz VARA signal on USB occupies dial+350..dial+2650 Hz. Unattended answering needs all of it
    inside a §97.221(b) segment; at 500 Hz it may answer anywhere (§97.221(c))."""
    assert g.check(_vara("14.105 USB"), "reply").allow  # 14.10535-14.10765: inside 14.1005-14.112
    d = g.check(_vara("7.105 USB"), "reply")  # 7.10535-7.10765: past the 7.105 top edge
    assert not d.allow and "7.1054" in d.rule
    assert g.check(_vara("7.103 USB"), "reply").allow is False  # 7.10335-7.10565 straddles the edge
    assert g.check(_vara("7.101 USB"), "reply").allow  # 7.10135-7.10365
    assert g.check(_vara("7.105 USB", bw=500), "reply").allow  # narrow: a reply anywhere is fine
    assert not g.check(_vara("7.105 USB", bw=500), "unprompted").allow
    g.activity()
    assert g.check(_vara("7.105 USB"), "reply").allow  # attended: the operator is in control


def test_evaluate_does_not_write_the_audit_log(g):
    n = len(g.audit)
    assert not g.evaluate(_vara("7.105 USB"), "reply").allow
    assert len(g.audit) == n
