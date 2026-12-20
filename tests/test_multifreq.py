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



def test_every_rig_preset_lands_on_the_default_channel_for_its_mode():
    """A preset with no channel at its frequency+sideband gives the 'No channel is set up' warning (Net 40 did)."""
    import re
    from pathlib import Path
    from hamlet.config import Channel
    from hamlet.rig import PRESETS
    html = (Path(__file__).parent.parent / "src/hamlet/web/static/index.html").read_text(encoding="utf-8")
    defaults = dict(re.findall(r'(\w+): "([^"]+)"', re.search(r'\$\("#ad-freq"\)\.value = \{([^}]*)\}', html).group(1)))
    ex = (Path(__file__).parent.parent / "src/hamlet/examples/hamlet.toml").read_text(encoding="utf-8")
    defaults["js8"] = re.search(r'kind = "js8"[\s\S]*?freq = "([^"]+)"', ex).group(1)  # JS8 comes from the example config
    chans = [Channel(key=k, name=k, kind="packet", port=0, call="N0CALL", freq=f) for k, f in defaults.items()]
    for label, hz, mode in PRESETS:
        mhz, side = hz / 1e6, "LSB" if "LSB" in mode else "USB"
        assert any((n := c.freq_near(mhz)) and abs(n[0] - mhz) < 0.002 and n[1] in (side, "") for c in chans), label
