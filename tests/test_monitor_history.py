"""Decoded history (Rich, 2026-12-28: "when i refresh i lose all my decoded history ... save that for a range of time").

Every Decoded (monitor) line is kept in the station database for `[console] monitor_keep_days` (default 3), so a
page refresh, a second browser or a HAMLET restart shows the same history. The console asks for a range (1 h to
3 days). Lines are written in small batches (an SD card shouldn't get one write per frame) and old ones pruned.
"""
import time

from fastapi.testclient import TestClient

from hamlet.store import Store
from test_station import rig, until  # noqa: F401  (fixture)


def test_store_keeps_and_returns_a_time_range(tmp_path):
    t = [1000.0]
    s = Store(tmp_path / "h.db", now=lambda: t[0])
    s.add_monitor([{"type": "monitor", "ts": 100.0, "dir": "rx", "src": "K4OLD", "info": "old"},
                   {"type": "monitor", "ts": 900.0, "dir": "rx", "src": "K4NEW", "info": "new"},
                   {"type": "monitor", "ts": 950.0, "dir": "tx", "src": "W4ERJ-10", "info": "ours"}])
    rows = s.monitor_since(800.0)
    assert [r["src"] for r in rows] == ["K4NEW", "W4ERJ-10"]  # oldest first
    assert s.monitor_since(0, limit=1)[0]["src"] == "W4ERJ-10"  # the newest when the range holds too many
    assert s.prune_monitor(500.0) == 1
    assert [r["src"] for r in s.monitor_since(0)] == ["K4NEW", "W4ERJ-10"]


def test_store_survives_reopening(tmp_path):
    s = Store(tmp_path / "h.db")
    s.add_monitor([{"type": "monitor", "ts": time.time(), "dir": "rx", "src": "K4ABC", "info": "hi"}])
    s.db.close()
    assert Store(tmp_path / "h.db").monitor_since(0)[0]["info"] == "hi"


async def test_decoded_lines_are_kept_and_served(rig):
    h, dw = rig
    h.station.mon_flush_s = 0.05
    await dw.rx_aprs(0, "K4ABC-9", "KM4PHT-5", "on the way", msgid="5")
    await until(lambda: any(r["src"] == "K4ABC-9" for r in h.store.monitor_since(time.time() - 60)))
    from hamlet.web.api import create_app
    with TestClient(create_app(h)) as c:
        r = c.get("/api/monitor?hours=1").json()
        assert any(e["src"] == "K4ABC-9" and e["dir"] == "rx" and "on the way" in e["info"] for e in r["events"])
        assert r["keep_days"] == 3
        assert c.get("/api/monitor?hours=0").status_code == 422  # a range is needed


async def test_old_lines_are_pruned(rig):
    h, dw = rig
    h.store.add_monitor([{"type": "monitor", "ts": time.time() - 5 * 86400, "dir": "rx", "src": "K4OLD", "info": "x"}])
    await h.station.prune_monitor()
    assert not h.store.monitor_since(0)
