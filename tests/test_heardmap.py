import pytest

from hamlet.ax25 import Frame, _addr
from hamlet.heardmap import HeardMap
from hamlet.store import Store

T0 = 1_800_000_000.0


class Clock:
    t = T0

    def __call__(self):
        return self.t


@pytest.fixture
def hm(tmp_path):
    c = Clock()
    m = HeardMap(Store(tmp_path / "h.db"), home=(33.5, -81.0), now=c)
    m.clock = c
    return m


def by(snap, call):
    return next(s for s in snap["stations"] if s["call"] == call)


def test_direct_aprs_position(hm):
    hm.observe("aprs", "aprs", Frame("K4ABC", "APRS", [], b"!3349.80N/08148.00W-Home"))
    s = by(hm.snapshot(6), "K4ABC")
    assert s["direct"] and s["type"] == "station" and s["pos_source"] == "aprs"
    assert round(s["lat"], 2) == 33.83 and s["live"]


def test_via_digi_marks_digi_as_direct(hm):
    hm.observe("aprs", "aprs", Frame("K4ABC-9", "APRS", ["N4DGI-2*", "WIDE2*"], b"!3349.80N/08148.00W>"))
    snap = hm.snapshot(6)
    s, d = by(snap, "K4ABC-9"), by(snap, "N4DGI-2")
    assert not s["direct"] and s["via"] == "N4DGI-2" and s["type"] == "mobile"
    assert d["direct"] and d["type"] == "digi"


def test_digi_symbol_and_igate_symbol(hm):
    hm.observe("aprs", "aprs", Frame("N4DGI-2", "APRS", [], b"!3400.00N/08130.00W#digi"))
    hm.observe("aprs", "aprs", Frame("W4IGT-10", "APRS", [], b"!3400.00N\\08130.00W&igate"))
    snap = hm.snapshot(6)
    assert by(snap, "N4DGI-2")["type"] == "digi" and by(snap, "W4IGT-10")["type"] == "igate"


def test_netrom_nodes_broadcast_adds_node_and_its_neighbours(hm):
    entry = _addr("W4CAE-7", False)[:7] + b"COLA  " + _addr("N4NOD-7", False)[:7] + bytes([192])
    hm.observe("pkt", "packet", Frame("N4NOD-7", "NODES", [], b"\xffJOHNST" + entry, pid=0xCF))
    snap = hm.snapshot(6)
    n, far = by(snap, "N4NOD-7"), by(snap, "W4CAE-7")
    assert n["type"] == "node" and n["alias"] == "JOHNST" and n["direct"]
    assert "W4CAE-7" in n["neighbours"]
    assert far["type"] == "node" and not far["direct"] and far["via"] == "N4NOD-7" and far["alias"] == "COLA"


@pytest.mark.parametrize("text,typ", [
    ("KN4RMS-10 Winlink RMS Packet 145.010", "winlink"),
    ("N4NOD-1 PBBS: send mail here", "bbs"),
    ("W4XYZ-7 HAMLET: C W4XYZ-7 for menu", "hamlet"),
    ("BPQ32 node JOHNST:N4NOD-7", "node"),
])
def test_beacon_text_classification(hm, text, typ):
    call = text.split()[0]
    hm.observe("pkt", "packet", Frame(call, "BEACON", [], text.encode()))
    assert by(hm.snapshot(6), call)["type"] == typ


def test_net105_beacon_is_placed_by_grid(hm):
    hm.observe("net105", "hf", Frame("W8NHF-7", "BEACON", [], b"Network 105: W8NHF-7/N EN81"))
    s = by(hm.snapshot(6), "W8NHF-7")
    assert s["type"] == "net105" and s["pos_source"] == "grid" and s["grid"] == "EN81"
    assert (s["lat"], s["lon"]) == (41.5, -83.0)


def test_same_call_position_is_approximate(hm):
    hm.observe("pkt", "packet", Frame("N4NOD-7", "ID", [], b"Network node (JOHNST)"))
    hm.observe("aprs", "aprs", Frame("N4NOD-9", "APRS", [], b"!3349.80N/08148.00W>"))
    s = by(hm.snapshot(6), "N4NOD-7")
    assert s["pos_source"] == "samecall" and s["approx"] and round(s["lat"], 2) == 33.83


def test_manual_location_beats_grid_but_not_aprs(hm):
    hm.observe("net105", "hf", Frame("W8NHF-7", "BEACON", [], b"Network 105: W8NHF-7/N EN81"))
    hm.set_location("W8NHF-7", 41.1, -83.6)
    assert by(hm.snapshot(6), "W8NHF-7")["pos_source"] == "manual"
    hm.observe("aprs", "aprs", Frame("W8NHF-7", "APRS", [], b"!4100.00N/08300.00W-"))
    assert by(hm.snapshot(6), "W8NHF-7")["pos_source"] == "aprs"


def test_live_window_and_age_filter(hm):
    hm.observe("aprs", "aprs", Frame("K4OLD", "APRS", [], b">status"))
    hm.clock.t = T0 + 3 * 3600
    assert not any(s["call"] == "K4OLD" for s in hm.snapshot(2)["stations"])
    s = by(hm.snapshot(6), "K4OLD")
    assert not s["live"]


def test_connected_mode_traffic_adds_packet_user(hm):
    hm.observe("pkt", "packet", Frame("N4PKT", "W4ERJ-7", [], b"hello\r", pid=0xF0, control=0x00))
    snap = hm.snapshot(6)
    assert by(snap, "N4PKT")["type"] == "packet"
    assert not any(s["call"] == "W4ERJ-7" for s in snap["stations"])


def test_persists_across_restart(tmp_path):
    st = Store(tmp_path / "h.db")
    HeardMap(st, home=(33.5, -81.0)).observe("aprs", "aprs", Frame("K4ABC", "APRS", [], b">hi"))
    assert any(s["call"] == "K4ABC" for s in HeardMap(st, home=(33.5, -81.0)).snapshot(6)["stations"])


def test_snapshot_includes_home(hm):
    assert hm.snapshot(6)["home"] == {"lat": 33.5, "lon": -81.0}
