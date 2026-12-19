import pytest

from hamlet.ax25 import Frame
from hamlet.heardmap import HeardMap
from hamlet.lookup import Lookup, parse_hamdb, parse_callook
from hamlet.store import Store

HAMDB = {"hamdb": {"version": "1", "callsign": {"call": "VE3QBZ", "grid": "FN03ef", "lat": "43.2194136",
                                                "lon": "-79.6319856", "fname": "Scott", "country": "Canada"},
                   "messages": {"status": "OK"}}}
HAMDB_NOTFOUND = {"hamdb": {"version": "1", "callsign": {"call": "NOT_FOUND", "grid": "NOT_FOUND"},
                            "messages": {"status": "NOT_FOUND"}}}
CALLOOK = {"status": "VALID", "location": {"gridsquare": "EM93dn", "latitude": "33.57", "longitude": "-81.69"}}


def test_parse_hamdb_keeps_only_grid():
    r = parse_hamdb(HAMDB)
    assert r == {"grid": "FN03ef", "source": "HamDB"}  # no names or addresses are kept


def test_parse_hamdb_not_found():
    assert parse_hamdb(HAMDB_NOTFOUND) is None


def test_parse_callook():
    assert parse_callook(CALLOOK) == {"grid": "EM93dn", "source": "callook.info"}
    assert parse_callook({"status": "INVALID"}) is None


def test_lookup_uses_base_call_and_caches(tmp_path):
    calls = []

    def fetch(url):
        calls.append(url)
        return HAMDB

    lk = Lookup(Store(tmp_path / "h.db"), fetch=fetch)
    assert lk.get("VE3QBZ-7")["grid"] == "FN03ef"
    assert lk.get("VE3QBZ")["grid"] == "FN03ef"
    assert len(calls) == 1 and "/VE3QBZ/" in calls[0]


def test_lookup_falls_back_and_negative_caches(tmp_path):
    calls = []

    def fetch(url):
        calls.append(url)
        if "hamdb" in url:
            return HAMDB_NOTFOUND
        raise OSError("offline")

    lk = Lookup(Store(tmp_path / "h.db"), fetch=fetch)
    assert lk.get("K4ZZZ") is None
    assert lk.get("K4ZZZ") is None
    assert len(calls) == 2  # hamdb + callook once, then cached as a miss


def test_offline_errors_are_not_cached(tmp_path):
    n = {"i": 0}

    def fetch(url):
        n["i"] += 1
        raise OSError("no internet")

    lk = Lookup(Store(tmp_path / "h.db"), fetch=fetch)
    assert lk.get("VE3QBZ") is None and lk.get("VE3QBZ") is None
    assert n["i"] == 4  # tried again: being offline isn't "not found"


def test_heardmap_lookup_position_is_grid_centre_and_ranks_below_beacon_grid(tmp_path):
    hm = HeardMap(Store(tmp_path / "h.db"), home=(33.5, -81.0))
    hm.observe("net105", "hf", Frame("VE3QBZ-7", "BEACON", [], b"just heard a House Finch"))
    assert hm.unplaced(24) == ["VE3QBZ-7"]
    hm.set_lookup("VE3QBZ-7", "FN03ef", "HamDB")
    s = hm.snapshot(6)["stations"][0]
    assert s["pos_source"] == "lookup" and s["grid"] == "FN03ef" and s["approx"]
    assert (round(s["lat"], 3), round(s["lon"], 3)) == (43.229, -79.625)
    hm.observe("net105", "hf", Frame("VE3QBZ-7", "BEACON", [], b"Network 105: VE3QBZ-7/N FN03"))
    assert hm.snapshot(6)["stations"][0]["pos_source"] == "grid"
    assert hm.unplaced(24) == []
