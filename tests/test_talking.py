"""The map's "talking now" layer: who is working whom, built from monitor events."""
from hamlet.bus import Bus
from hamlet.heardmap import HeardMap
from hamlet.store import Store


class Clock:
    t = 1_000_000.0
    def __call__(self):
        return self.t


def make(tmp_path):
    clk = Clock()
    h = HeardMap(Store(tmp_path / "t.db"), home=(33.8, -81.8), now=clk)
    h.mine = {"W4ERJ", "W4ERJ-10"}
    h.band_of = {"net105": "hf", "aprs": "aprs", "js8": "js8"}
    h.mode_of = {"net105": "HF packet 300", "aprs": "APRS 1200"}
    bus = Bus(); bus.taps.append(h.on_event)
    return h, bus, clk


def mon(bus, src, dst, info="", d="rx", ch="net105"):
    bus.publish("monitor", dir=d, channel=ch, src=src, dst=dst, path=[], info=info)


def test_two_other_stations_talking_shows_as_a_live_pair(tmp_path):
    h, bus, clk = make(tmp_path)
    mon(bus, "K1ABC", "N3XYZ-7", "hello")
    mon(bus, "N3XYZ-7", "K1ABC", "hi back")
    t = h.talking()
    assert len(t) == 1 and {t[0]["a"], t[0]["b"]} == {"K1ABC", "N3XYZ-7"}
    assert t[0]["count"] == 2 and t[0]["live"] and not t[0]["ours"] and t[0]["mode"] == "HF packet 300"
    assert t[0]["last_from"] == "N3XYZ-7" and t[0]["text"] == "hi back"


def test_our_exchanges_use_home_and_any_of_our_ssids(tmp_path):
    h, bus, clk = make(tmp_path)
    mon(bus, "K1ABC", "W4ERJ-10", "MENU")
    mon(bus, "W4ERJ-10", "K1ABC", "1=NEWS", d="tx")
    t = h.talking()
    assert len(t) == 1 and t[0]["ours"] and "HOME" in (t[0]["a"], t[0]["b"]) and t[0]["last_from"] == "HOME"


def test_beacons_broadcasts_and_tocalls_are_not_conversations(tmp_path):
    h, bus, clk = make(tmp_path)
    mon(bus, "K1ABC", "ID", "node")
    mon(bus, "K1ABC", "APDW16", "!3348.00N/08148.00W-", ch="aprs")
    mon(bus, "K1ABC", "@ALLCALL", "CQ", ch="js8")
    mon(bus, "K1ABC", "*", "", ch="js8")
    mon(bus, "VARA", "W4ERJ", "BUSY")
    mon(bus, "K1ABC-1", "K1ABC-2", "same op")
    assert h.talking() == []


def test_aprs_message_addressee_comes_from_the_text(tmp_path):
    h, bus, clk = make(tmp_path)
    mon(bus, "K1ABC-9", "APRS", ":N3XYZ    :see you at the hamfest{12", ch="aprs")
    t = h.talking()
    assert len(t) == 1 and {t[0]["a"], t[0]["b"]} == {"K1ABC-9", "N3XYZ"} and t[0]["band"] == "aprs"
    assert t[0]["text"] == "see you at the hamfest"


def test_exchanges_go_quiet_then_drop_off(tmp_path):
    h, bus, clk = make(tmp_path)
    mon(bus, "K1ABC", "N3XYZ", "x")
    clk.t += 200
    assert h.talking()[0]["live"] is True      # HF overs are slow: live for 5 minutes
    clk.t += 200
    assert h.talking()[0]["live"] is False     # quiet: still drawn, faded
    clk.t += 15 * 60
    assert h.talking() == []


def test_a_connected_session_is_live_even_without_traffic(tmp_path):
    h, bus, clk = make(tmp_path)
    h.sessions = lambda: [{"call": "K1ABC", "channel": "net105", "since": clk.t - 30}]
    t = h.talking()
    assert len(t) == 1 and t[0]["session"] and t[0]["live"] and t[0]["text"] == "connected"
    mon(bus, "K1ABC", "W4ERJ", "MENU")
    clk.t += 1000  # long quiet, but still connected
    t = h.talking()
    assert len(t) == 1 and t[0]["session"] and t[0]["live"]


def test_snapshot_carries_talks(tmp_path):
    h, bus, clk = make(tmp_path)
    mon(bus, "K1ABC", "N3XYZ", "x")
    assert len(h.snapshot()["talks"]) == 1
