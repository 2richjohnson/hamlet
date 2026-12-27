"""VARA on the SDR monitor (Rich, 2026-12-27: "an option to the SDR to only run VARA ... listen on multiple bands?").

The SDR Pi's sdrmulti runs either every decoder or only xara-monitor ("!monitors vara"), can rotate bands ("!rotate 15"),
and streams the VARA monitor's log ("!feed vara"). HAMLET shows VarAC CQs and beacons in Traffic and on the map.
Receive only: nothing here can transmit.
"""
import asyncio
import json
import socketserver
import threading
import time

import pytest
from fastapi.testclient import TestClient

from hamlet.app import build
from hamlet.config import ConfigError, load_config
from hamlet.web.api import create_app
from test_station import CFG, SITE, until  # noqa: F401


class FakeSdr:
    """sdrmulti's tap port: !band, !monitors, !rotate and !feed vara (the test pushes feed lines)."""

    def __init__(self):
        self.set, self.band, self.rotate, self.asked, self.lines = "all", "20", 0, [], []
        me = self

        class H(socketserver.StreamRequestHandler):
            def handle(self):
                line = self.rfile.readline().decode().strip()
                me.asked.append(line)
                w = line.lstrip("!").split()
                if w[0] == "feed":
                    self.wfile.write(b'{"ok": true, "feed": "vara"}\n')
                    sent = 0
                    for _ in range(200):
                        while sent < len(me.lines):
                            self.wfile.write((json.dumps(me.lines[sent]) + "\n").encode())
                            sent += 1
                        self.wfile.flush()
                        time.sleep(0.05)
                    return
                if w[0] == "monitors" and len(w) > 1:
                    me.set, me.band = w[1], ("v" + me.band if w[1] == "vara" else me.band.lstrip("v"))
                if w[0] == "rotate":
                    me.rotate = int(w[1])
                vara = me.set == "vara"
                self.wfile.write((json.dumps({
                    "ok": True, "band": me.band, "bands": ["v20", "v40", "v80"] if vara else ["20", "40", "80"],
                    "center": 14090000 if vara else 14066000, "monitors": me.set, "monitor_sets": ["all", "vara"],
                    "rotate": me.rotate, "next_rotate": None,
                    "rx": {"vara": 14105000 if vara else None, "js8": None if vara else 14078000}}) + "\n").encode())

        class S(socketserver.ThreadingTCPServer):
            allow_reuse_address, daemon_threads = True, True

        self.srv = S(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def stop(self):
        self.srv.shutdown()
        self.srv.server_close()


SDR = """
[[channel]]
key = "varasdr"
name = "VARA (SDR monitor)"
kind = "vara"
driver = "monitor"
port = 22
freq = "14.105 USB"
receive_only = true
monitor = "tcp://127.0.0.1:{mp}/vara"

[[channel]]
key = "js8sdr"
name = "SDR JS8"
kind = "js8"
driver = "jf8call"
url = "ws://127.0.0.1:1"
freq = "14.078 USB"
receive_only = true
monitor = "tcp://127.0.0.1:{mp}/js8"
"""


@pytest.fixture
async def sdr(tmp_path):
    from hamlet.sim.fakedw import FakeDirewolf as DW
    fs = FakeSdr()
    dw = DW()
    await dw.start()
    (tmp_path / "site.txt").write_text(SITE)
    (tmp_path / "hamlet.toml").write_text(CFG.format(kiss=dw.kiss_port, agw=dw.agw_port) + SDR.format(mp=fs.port))
    h = build(load_config(tmp_path / "hamlet.toml"), data_dir=tmp_path)
    await h.station.start()
    yield h, fs
    await h.station.stop()
    await dw.stop()
    fs.stop()


def test_a_vara_monitor_must_be_receive_only(tmp_path):
    (tmp_path / "site.txt").write_text(SITE)
    (tmp_path / "hamlet.toml").write_text(CFG.format(kiss=1, agw=2) + SDR.format(mp=9).replace("receive_only = true\nmonitor", "monitor", 1))
    with pytest.raises(ConfigError, match="receive_only"):
        load_config(tmp_path / "hamlet.toml")


async def test_varac_cqs_and_beacons_are_heard_and_placed(sdr):
    h, fs = sdr
    fs.lines += [
        {"t": "unproto", "code": 48, "snr": -14.9},
        {"t": "cq", "call": "KF0CDR-9", "bw": "500", "band": "v20"},
        {"t": "unproto", "code": 47, "snr": -11.6},
        {"t": "kiss", "cmd": 2, "data": "20KEN73WRN8NVL      ", "band": "v20"},
        {"t": "kiss", "cmd": 2, "data": "hello all", "band": "v20"},     # not a VarAC beacon: shown as it came
        {"t": "data", "sender": None, "band": "v20"},                      # an unknown session: nothing to show
    ]
    await until(lambda: h.heard.st.get("N8NVL") is not None and h.heard.st.get("KF0CDR-9") is not None, 8)
    n = h.heard.st["N8NVL"]
    assert n["grid"] == "EN73" and "vara" in n["kinds"] and n["snr"] == -12
    mon = [e for e in h.bus.history if e["type"] == "monitor" and e.get("channel") == "varasdr"]
    infos = [(e["src"], e["info"]) for e in mon]
    assert ("KF0CDR-9", "VARA CQ (500 Hz) · SN -15 · 20 m") in infos
    assert ("N8NVL", "VarAC beacon EN73 · SN -12 · 20 m") in infos
    assert ("VARA", "VARA broadcast: hello all · 20 m") in infos and len(mon) == 3
    assert {r["call"] for r in h.store.heard(10)} >= {"N8NVL", "KF0CDR-9"}


def test_vara_only_and_rotate_from_the_console(sdr):
    h, fs = sdr
    c = TestClient(create_app(h))
    mon = f"127.0.0.1:{fs.port}"
    r = c.post("/api/sdr/monitors", json={"monitor": mon, "set": "vara"})
    assert r.status_code == 200, r.text
    assert "!monitors vara" in fs.asked and r.json()["band"] == "v20"
    m = c.get("/api/sdr").json()["monitors"][0]
    assert m["monitors"] == "vara" and m["bands"] == ["v20", "v40", "v80"]
    ch = {x["key"]: x for x in c.get("/api/state").json()["channels"]}
    assert ch["varasdr"]["freq"] == "14.105 USB" and ch["js8sdr"]["sdr_off"]   # JS8 rests while VARA listens
    assert c.post("/api/sdr/monitors", json={"monitor": mon, "rotate": 15}).json()["rotate"] == 15
    assert fs.asked[-1] == "!rotate 15"
    assert c.post("/api/sdr/monitors", json={"monitor": "10.9.9.9:8073", "set": "vara"}).status_code == 404
