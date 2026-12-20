"""A channel may list several frequencies, e.g. VARA on both VarAC calling frequencies."""
from types import SimpleNamespace

from hamlet.config import Channel
from hamlet.guard import Guard, span


def vara(freq="7.105 USB, 14.105 USB"):
    return Channel(key="vara", kind="vara", port=12, name="VARA", call="W4ERJ", freq=freq, bw=500)


def test_freqs_parse_with_sidebands():
    assert vara().freqs == [(7.105, "USB"), (14.105, "USB")]
    assert vara("14.105 LSB").freqs == [(14.105, "LSB")]
    assert vara("").freqs == []


def test_freq_near_picks_where_the_radio_is():
    ch = vara()
    assert ch.freq_near(14.1051) == (14.105, "USB")
    assert ch.freq_near(7.105) == (7.105, "USB")
    assert ch.freq_near(None) == (7.105, "USB")


def test_guard_accepts_either_frequency_and_uses_the_real_one_for_part97():
    g = Guard(); ch = vara()
    g.actual_mhz = lambda c: 14.105
    d = g.evaluate(ch, "beacon")
    assert d.allow, d.rule                       # 14.105 USB + 500 Hz: inside the 20 m segment
    g.actual_mhz = lambda c: 7.105
    d = g.evaluate(ch, "beacon")
    assert not d.allow and "outside" in d.rule   # 7.105 USB: just above the 40 m segment
    g.actual_mhz = lambda c: 10.144
    d = g.evaluate(ch, "beacon")
    assert not d.allow and "not on this channel" in d.rule


def test_span_uses_the_sideband_of_the_matching_frequency():
    ch = vara("7.105 USB, 14.105 LSB")
    lo, hi = span(ch, 14.105)
    assert hi < 14.105
    lo, hi = span(ch, 7.105)
    assert lo > 7.105


def test_net_label_knows_the_sideband():
    from hamlet.rig import net_label
    assert net_label(14.105, "PKTLSB").startswith("Net 105")
    assert net_label(14.105, "PKTUSB").startswith("VarAC 20m")
    assert net_label(14.105).startswith("Net 105")
    assert net_label(7.078, "PKTUSB").startswith("JS8 40m")
