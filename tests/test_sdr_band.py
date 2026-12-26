"""Switching the SDR monitor's band from HAMLET (Rich, 2026-12-25: monitor Olivia on 40 and 80 m).

HAMLET asks the monitor Pi's sdrmulti ("!band" / "!band 40" on its tap port), then shows each SDR mode at its new
frequency (tiles, map nets) and marks the ones with nothing to do on that band. Receive only: nothing transmits.
"""
import json
import socket
import socketserver
import threading

import pytest
from fastapi.testclient import TestClient

from hamlet.app import build
from hamlet.config import load_config
from hamlet.web.api import create_app
from test_station import CFG, SITE, until  # noqa: F401

BANDS = {"20": (14066000, {"oli": 14071000, "js8": 14078000}),
         "40": (7055000, {"oli": 7072000, "js8": 7078000}),
         "80": (3557000, {"oli": 3581500})}


class FakeMonitor:
    def __init__(self):
        self.band, self.asked = "20", []
        mon = self

        class H(socketserver.StreamRequestHandler):
            def handle(self):
                line = self.rfile.readline().decode().strip()
                mon.asked.append(line)
                w = line.lstrip("!").split()
                if len(w) == 2:
                    if w[1] not in BANDS:
                        self.wfile.write(b'{"ok": false, "error": "no band 15 here"}\n')
                        return
                    mon.band = w[1]
                c, d = BANDS[mon.band]
                self.wfile.write((json.dumps({"ok": True, "band": mon.band, "bands": list(BANDS), "center": c,
                                              "rx": {"oli": d.get("oli"), "js8": d.get("js8")}}) + "\n").encode())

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
key = "olisdr"
name = "SDR Olivia"
kind = "keyboard"
driver = "fldigi"
preset = "olivia-8-250"
host = "127.0.0.1"
api_port = 1
freq = "14.071 USB"
carrier = 1500
receive_only = true
monitor = "tcp://127.0.0.1:{mp}/oli"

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
async def mon(tmp_path):
    from hamlet.sim.fakedw import FakeDirewolf as DW
    fm = FakeMonitor()
    dw = DW()
    await dw.start()
    (tmp_path / "site.txt").write_text(SITE)
    (tmp_path / "hamlet.toml").write_text(CFG.format(kiss=dw.kiss_port, agw=dw.agw_port) + SDR.format(mp=fm.port))
    h = build(load_config(tmp_path / "hamlet.toml"), data_dir=tmp_path)
    await h.station.start()
    yield h, fm
    await h.station.stop()
    await dw.stop()
    fm.stop()


async def test_hamlet_learns_the_monitors_band(mon):
    h, fm = mon
    await h.station.sdr_refresh()
    m = h.station.sdr_monitors()
    assert len(m) == 1 and m[0]["band"] == "20" and m[0]["bands"] == ["20", "40", "80"]
    assert h.cfg.channel("olisdr").freq == "14.071 USB"


async def test_switching_to_40_moves_every_sdr_mode(mon):
    h, fm = mon
    await h.station.sdr_refresh()
    ok, st = await h.station.sdr_set_band(f"127.0.0.1:{fm.port}", "40")
    assert ok and st["band"] == "40" and fm.asked[-1] == "!band 40"
    assert h.cfg.channel("olisdr").freq == "7.072 USB" and h.cfg.channel("js8sdr").freq == "7.078 USB"
    assert "40m" in h.station.net_of("olisdr")
    assert any(r["kind"] == "sdr" and "40" in r["text"] for r in h.store.recent_log(10))


async def test_a_mode_with_nothing_on_that_band_is_marked(mon):
    h, fm = mon
    ok, st = await h.station.sdr_set_band(f"127.0.0.1:{fm.port}", "80")
    assert ok and h.station.sdr_off == {"js8sdr": "80"}
    assert h.cfg.channel("olisdr").freq == "3.5815 USB"
    ok, st = await h.station.sdr_set_band(f"127.0.0.1:{fm.port}", "20")
    assert h.station.sdr_off == {} and h.cfg.channel("js8sdr").freq == "14.078 USB"


def test_api(mon):
    h, fm = mon
    c = TestClient(create_app(h))
    r = c.post("/api/sdr/band", json={"monitor": f"127.0.0.1:{fm.port}", "band": "40"})
    assert r.status_code == 200, r.text
    assert c.get("/api/sdr").json()["monitors"][0]["band"] == "40"
    ch = {x["key"]: x for x in c.get("/api/state").json()["channels"]}
    assert ch["olisdr"]["freq"] == "7.072 USB" and ch["olisdr"]["sdr_band"] == "40" and not ch["olisdr"]["sdr_off"]
    assert c.post("/api/sdr/band", json={"monitor": f"127.0.0.1:{fm.port}", "band": "15"}).status_code == 400
    assert c.post("/api/sdr/band", json={"monitor": "10.9.9.9:8073", "band": "40"}).status_code == 404



def test_dashboard_tiles_follow_the_band(mon):
    h, fm = mon
    c = TestClient(create_app(h))
    assert c.post("/api/sdr/band", json={"monitor": f"127.0.0.1:{fm.port}", "band": "80"}).status_code == 200
    v = c.get("/api/onair").json()
    st = {m["channel"]: v["state"].get(r["key"]) for r in v["radios"] for m in r["modes"]}
    assert st["olisdr"]["mhz"] == 3.5815 and "quiet" not in st["olisdr"]
    assert st["js8sdr"]["quiet"] == "nothing to decode on 80 m"
    # back on a band where it has a frequency: the old "quiet" must not stick
    assert c.post("/api/sdr/band", json={"monitor": f"127.0.0.1:{fm.port}", "band": "40"}).status_code == 200
    v = c.get("/api/onair").json()
    st = {m["channel"]: v["state"].get(r["key"]) for r in v["radios"] for m in r["modes"]}
    assert "quiet" not in st["js8sdr"]


async def test_a_band_change_tells_every_console(mon):
    """Only the console that clicked used to redraw; a move from another console or found by the poll didn't."""
    h, fm = mon
    q = h.bus.subscribe()
    mon_id = f"127.0.0.1:{fm.port}"
    await h.station.sdr_refresh()                     # learn where it is: not a move
    assert not [e for e in h.bus.history if e["type"] == "sdr_band"]
    ok, _ = await h.station.sdr_set_band(mon_id, "80")
    assert ok
    ev = [e for e in h.bus.history if e["type"] == "sdr_band"]
    assert len(ev) == 1 and ev[0]["band"] == "80"
    h.bus.unsubscribe(q)
