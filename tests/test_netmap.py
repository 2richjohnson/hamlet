"""The network-map reporter (netmap.py) against a fake collector that checks signatures like api/report.php."""
import asyncio
import hashlib
import hmac
import io
import json
import os
import urllib.error

from fastapi.testclient import TestClient

from hamlet.app import build
from hamlet.config import load_config, parse_config
from hamlet.netmap import MapReporter, build_report, mode_name

CFG = """
[station]
call = "W4ERJ"
grid = "EM93cs"
[map]
enabled = true
[[channel]]
key = "aprs"
kind = "aprs"
port = 0
call = "W4ERJ-10"
freq = "144.390"
[[channel]]
key = "js8"
kind = "js8"
call = "W4ERJ"
freq = "7.078 USB, 14.078 USB"
[[channel]]
key = "net105"
kind = "packet"
modem = 300
port = 1
call = "W4ERJ-7"
freq = "14.105 LSB, 7.104 LSB"
[[channel]]
key = "rx"
kind = "packet"
port = 2
call = "W4ERJ-2"
receive_only = true
"""


class Collector:
    """Accepts like the PHP collector: registers unknown calls, then wants a valid signature."""

    def __init__(self, status=None):
        self.keys, self.got, self.status = {}, [], status

    def __call__(self, req, timeout=20):
        body = req.data
        r = json.loads(body)
        self.got.append((req, r))
        if self.status:
            raise urllib.error.HTTPError(req.full_url, self.status[0], "x", {}, io.BytesIO(self.status[1].encode()))
        call = r["call"]
        if call in self.keys:
            want = hmac.new(self.keys[call].encode(), body, hashlib.sha256).hexdigest()
            if req.get_header("X-hamlet-signature") != want:
                raise urllib.error.HTTPError(req.full_url, 403, "x", {}, io.BytesIO(
                    b'{"error":"W4ERJ is already on the map from another station."}'))
            if r.get("leave"):
                del self.keys[call]
            return io.BytesIO(b'{"ok":true}')
        self.keys[call] = "k" * 64
        return io.BytesIO(json.dumps({"ok": True, "key": self.keys[call]}).encode())


class Rig:
    def __init__(self, mhz, mode):
        self.mhz, self.mode = mhz, mode

    def actual_mhz(self):
        return self.mhz

    def actual_mode(self):
        return self.mode

    def on_rig(self, ch):
        return ch.kind != "aprs"


def test_report_holds_only_what_the_map_shows():
    cfg = parse_config(CFG)
    r = build_report(cfg, Rig(14.0781, "PKTUSB"))
    assert r["call"] == "W4ERJ" and r["grid"] == "EM93" and r["listen_only"] is False
    assert r["channels"] == [
        {"mode": "APRS", "mhz": [144.39], "visit": "APRS message to W4ERJ-10: ?", "on": True},
        {"mode": "JS8", "mhz": [7.078, 14.078], "visit": "W4ERJ MENU", "on": True},
        {"mode": "HF packet", "mhz": [14.105, 7.104], "visit": "connect W4ERJ-7", "on": True}]   # receive-only left out
    assert r["live"] == {"mode": "JS8", "mhz": 14.0781}
    assert build_report(cfg, grid6=True)["grid"] == "EM93cs" and build_report(cfg)["live"] is None
    assert build_report(cfg, Rig(14.105, "PKTLSB"))["live"]["mode"] == "HF packet"
    assert build_report(cfg, Rig(14.105, "PKTUSB"))["live"] is None             # 14.105 USB is VarAC, not Net 105
    cfg.listen_only = True
    assert {c["visit"] for c in build_report(cfg)["channels"]} == {""}


def test_first_report_registers_then_every_report_is_signed(tmp_path):
    col, t = Collector(), [1000.0]
    m = MapReporter(parse_config(CFG), tmp_path, opener=col, now=lambda: t[0])
    s = asyncio.run(m.send())
    assert s["registered"] and s["last_ok_at"] == 1000.0 and not s["error"]
    assert (tmp_path / "map-key").read_text() == "k" * 64
    if os.name == "posix":  # Windows has no mode bits; the data folder is in the user's private profile
        assert oct(os.stat(tmp_path / "map-key").st_mode)[-3:] == "600"
    req, body = col.got[0]
    assert req.get_header("X-hamlet-signature") is None and body["ts"] == 1000
    assert req.get_header("User-agent").startswith("hamlet/")                    # Bluehost refuses Python-urllib
    t[0] += 60
    asyncio.run(m.send())
    assert len(col.got) == 1                                                       # unchanged and not due
    t[0] += 600
    asyncio.run(m.send())
    assert len(col.got) == 2 and col.got[1][0].get_header("X-hamlet-signature")
    m.cfg.map["grid6"] = True
    asyncio.run(m.send())
    assert len(col.got) == 3 and col.got[2][1]["grid"] == "EM93cs"                # a change goes at once


def test_leave_removes_the_dot(tmp_path):
    col = Collector()
    m = MapReporter(parse_config(CFG), tmp_path, opener=col)
    asyncio.run(m.send())
    asyncio.run(m.leave())
    assert col.got[-1][1]["leave"] is True and "W4ERJ" not in col.keys


def test_refusals_are_shown_and_never_raise(tmp_path):
    m = MapReporter(parse_config(CFG), tmp_path, opener=Collector(status=(403, "<html>challenge</html>")))
    assert "firewall" in asyncio.run(m.send())["error"]
    m = MapReporter(parse_config(CFG), tmp_path, opener=Collector(status=(400, '{"error":"bad grid"}')))
    assert asyncio.run(m.send())["error"] == "bad grid"

    def down(req, timeout=20):
        raise urllib.error.URLError("Name or service not known")
    m = MapReporter(parse_config(CFG), tmp_path, opener=down)
    assert "couldn't reach report.w4erj.com" in asyncio.run(m.send())["error"]


def test_a_taken_call_stops_retrying(tmp_path):
    col = Collector()
    col.keys["W4ERJ"] = "someone else's"
    m = MapReporter(parse_config(CFG), tmp_path, opener=col, now=lambda: 0.0)
    assert "another station" in asyncio.run(m.send())["error"] and m.blocked
    m.now = lambda: 10_000.0
    asyncio.run(m.send())
    assert len(col.got) == 1                                                       # waits for the sysop


def test_off_by_default_and_never_from_the_simulator(tmp_path):
    col = Collector()
    m = MapReporter(parse_config(CFG.replace("enabled = true", "enabled = false")), tmp_path, opener=col)
    asyncio.run(m.send(force=True))
    m2 = MapReporter(parse_config(CFG), tmp_path, opener=col, sim=True)
    assert "simulator" in asyncio.run(m2.send(force=True))["error"]
    assert col.got == []


def test_identical_channels_are_one_line():
    cfg = parse_config(CFG + '[[channel]]\nkey = "aprs2"\nkind = "aprs"\nport = 3\ncall = "W4ERJ-10"\nfreq = "144.390"\n')
    assert [c["mode"] for c in build_report(cfg)["channels"]] == ["APRS", "JS8", "HF packet"]


def test_no_grid_no_report(tmp_path):
    col = Collector()
    m = MapReporter(parse_config(CFG.replace('grid = "EM93cs"', 'grid = ""')), tmp_path, opener=col)
    assert "grid square first" in asyncio.run(m.send(force=True))["error"] and col.got == []
    assert m.status()["grid_ok"] is False


def test_console_api(tmp_path, monkeypatch):
    (tmp_path / "site.txt").write_text("=== root\nhi\n")
    (tmp_path / "hamlet.toml").write_text(CFG.replace("enabled = true", "enabled = false"))
    h = build(load_config(tmp_path / "hamlet.toml"), tmp_path)
    col = Collector()
    h.netmap.opener = col
    c = TestClient(create_app_(h))
    s = c.get("/api/netmap").json()
    assert s["enabled"] is False and s["preview"]["call"] == "W4ERJ" and s["grid6_possible"]
    assert c.get("/api/state").json()["netmap"]["enabled"] is False
    s = c.put("/api/netmap", json={"enabled": True}).json()
    assert s["enabled"] and s["last_ok_at"] and len(col.got) == 1
    assert "enabled = true" in (tmp_path / "hamlet.toml").read_text()
    s = c.put("/api/netmap", json={"grid6": True}).json()
    assert s["preview"]["grid"] == "EM93cs" and col.got[-1][1]["grid"] == "EM93cs"
    c.put("/api/netmap", json={"enabled": False})
    assert col.got[-1][1].get("leave") is True
    assert load_config(tmp_path / "hamlet.toml").map == {"enabled": False, "grid6": True}
    assert c.put("/api/netmap", json={}).status_code == 400


def create_app_(h):
    from hamlet.web.api import create_app
    return create_app(h)


def test_modes_switched_off_are_reported_off():
    """One mode per radio: the map's mode filter must only show hamlets that are on that mode now."""
    cfg = parse_config(CFG)
    keys = {c.key: mode_name(c) for c in cfg.channels if not c.receive_only}
    js8 = next(k for k, m in keys.items() if m == "JS8")
    r = build_report(cfg, off={js8: "radio is on HF packet 14.105"})
    on = {c["mode"]: c["on"] for c in r["channels"]}
    assert on["JS8"] is False and on["HF packet"] is True and on["APRS"] is True
