import asyncio

import pytest
from fastapi.testclient import TestClient

from hamlet.app import build
from hamlet.config import parse_config
from hamlet.web.api import create_app

CFG = """
[station]
call = "W4ERJ"
grid = "EM93"
[web]
password = "{pw}"
[[channel]]
key = "aprs"
kind = "aprs"
port = 0
call = "W4ERJ-10"
"""
SITE = "=== root\nW4ERJ hamlet: 1=News\nWelcome.\n=> 1 news News\n=== news\nNEWS: quiet. 0=Menu\n"


def client(tmp_path, pw=""):
    (tmp_path / "site.txt").write_text(SITE)
    h = build(parse_config(CFG.format(pw=pw)), tmp_path)
    return h, TestClient(create_app(h))


def test_state_lists_station_and_channels(tmp_path):
    h, c = client(tmp_path)
    s = c.get("/api/state").json()
    assert s["station"]["call"] == "W4ERJ" and s["channels"][0]["call"] == "W4ERJ-10"


def test_password_required_when_set(tmp_path):
    h, c = client(tmp_path, pw="s3cret")
    assert c.get("/api/state").status_code == 401
    assert c.get("/api/state", auth=("sysop", "s3cret")).status_code == 200


def test_preview_renders_every_tier_without_saving(tmp_path):
    h, c = client(tmp_path)
    r = c.post("/api/preview", json={"text": SITE.replace("quiet", "busy")}).json()
    assert r["pages"]["news"]["card"] == "NEWS: busy. 0=Menu"
    assert r["pages"]["news"]["cw"].endswith(" K")
    assert "NEWS: quiet" in h.site_text()


def test_preview_reports_errors(tmp_path):
    h, c = client(tmp_path)
    r = c.post("/api/preview", json={"text": "=== root\n" + "x" * 80}).json()
    assert "max 67" in r["error"]


def test_save_site_validates_and_reloads_engine(tmp_path):
    h, c = client(tmp_path)
    assert c.put("/api/site", json={"text": "nope"}).status_code == 400
    assert c.put("/api/site", json={"text": SITE.replace("quiet", "busy")}).status_code == 200
    assert h.engine.site.card("news") == "NEWS: busy. 0=Menu"


def test_send_to_unheard_station_is_held_as_mail(tmp_path):
    h, c = client(tmp_path)
    r = c.post("/api/send", json={"to": "K4ABC", "text": "hello", "route": "auto"}).json()
    assert r["route"] == "mail" and h.store.inbox("K4ABC")[0]["text"] == "hello"


def test_mark_read(tmp_path):
    h, c = client(tmp_path)
    mid = h.store.add_message("K4ABC", "W4ERJ", "hi", "aprs")
    assert c.post(f"/api/read/{mid}").status_code == 200
    assert h.store.unread_count("W4ERJ") == 0


def test_console_page_served(tmp_path):
    h, c = client(tmp_path)
    r = c.get("/")
    assert r.status_code == 200 and "HAMLET" in r.text


def test_map_endpoint_and_manual_location(tmp_path):
    from hamlet.ax25 import Frame
    h, c = client(tmp_path)
    h.heard.observe("aprs", "aprs", Frame("K4ABC", "APRS", [], b">hi"))
    m = c.get("/api/map?hours=6").json()
    assert m["home"]["call"] == "W4ERJ" and m["stations"][0]["lat"] is None
    assert c.post("/api/map/location", json={"call": "K4ABC", "where": "EM93"}).status_code == 200
    assert c.get("/api/map").json()["stations"][0]["pos_source"] == "manual"
    assert c.post("/api/map/location", json={"call": "K4ABC", "where": "nowhere"}).status_code == 400


def test_attendance_switch_and_heartbeat(tmp_path):
    h, c = client(tmp_path)
    assert c.post("/api/attend", json={"here": True}).json()["control"] == "attended"
    assert c.post("/api/attend", json={"active": False}).json()["control"] == "attended"
    assert c.post("/api/attend", json={"here": False}).json()["control"] == "unattended"
    assert c.get("/api/state").json()["status"]["control"] == "unattended"


def test_lookup_endpoint_takes_json_body(tmp_path):
    h, c = client(tmp_path)
    h.station.lookup.fetch = lambda url: {"hamdb": {"callsign": {"grid": "FN03ef"}}}
    from hamlet.ax25 import Frame
    h.heard.observe("aprs", "aprs", Frame("VE3QBZ-7", "BEACON", [], b"hi"))
    r = c.post("/api/map/lookup", json={"call": "VE3QBZ-7"})
    assert r.status_code == 200 and r.json()["grid"] == "FN03ef"
    assert c.get("/api/map").json()["stations"][0]["pos_source"] == "lookup"


def test_edit_beacon_persists_to_toml(tmp_path):
    from hamlet.config import load_config
    (tmp_path / "site.txt").write_text(SITE)
    (tmp_path / "hamlet.toml").write_text(CFG.format(pw="") + 'status = "old"\nstatus_every = 30\n')
    h = build(load_config(tmp_path / "hamlet.toml"), tmp_path)
    c = TestClient(create_app(h))
    r = c.put("/api/channel/aprs/beacon", json={"text": "HAMLET W4ERJ-10: msg ?=menu", "every": 20})
    assert r.status_code == 200 and h.cfg.channel("aprs").status == "HAMLET W4ERJ-10: msg ?=menu"
    again = load_config(tmp_path / "hamlet.toml").channel("aprs")
    assert again.status == "HAMLET W4ERJ-10: msg ?=menu" and again.status_every == 20
    assert c.put("/api/channel/aprs/beacon", json={"text": "x" * 70, "every": 20}).status_code == 400
    assert c.put("/api/channel/aprs/beacon", json={"text": "ok", "every": 3}).status_code == 400



def test_start_tab_is_saved_in_hamlet_toml(tmp_path):
    from hamlet.config import load_config
    (tmp_path / "site.txt").write_text(SITE)
    (tmp_path / "hamlet.toml").write_text(CFG.format(pw=""))
    h = build(load_config(tmp_path / "hamlet.toml"), tmp_path)
    c = TestClient(create_app(h))
    assert c.get("/api/state").json()["console"]["start_tab"] == "flow"   # Workflow by default
    r = c.put("/api/console", json={"start_tab": "dash"})
    assert r.status_code == 200
    assert c.get("/api/state").json()["console"]["start_tab"] == "dash"
    assert 'start_tab = "dash"' in (tmp_path / "hamlet.toml").read_text()
    assert load_config(tmp_path / "hamlet.toml").console["start_tab"] == "dash"
    assert c.put("/api/console", json={"start_tab": "nope"}).status_code == 400



def test_winlink_last_hop_through_the_api(tmp_path):
    """Sim mode wires a fake Pat into the data folder; the API reports setup state and sends."""
    import json
    from hamlet.config import load_config
    (tmp_path / "site.txt").write_text(SITE)
    (tmp_path / "hamlet.toml").write_text(CFG.format(pw="") + "\n[winlink]\nenabled = true\nafter_min = 120\n")
    cfg = load_config(tmp_path / "hamlet.toml")
    cfg.sim = True
    h = build(cfg, tmp_path)
    c = TestClient(create_app(h))
    assert c.get("/api/state").json()["winlink"]["enabled"] is True
    h.winlink.ensure_config()
    w = c.get("/api/winlink").json()
    assert w["ready"] is False and "password" in w["why"]
    assert c.post("/api/winlink/test", json={}).json()["ok"] is False   # never connects without a password
    pc = tmp_path / "sim-pat" / "config.json"
    conf = json.loads(pc.read_text(encoding="utf-8"))
    assert conf["mycall"] == h.cfg.call.split("-")[0]
    conf["secure_login_password"] = "x"
    pc.write_text(json.dumps(conf))
    h.store.add_message("K4ABC", h.cfg.call, "call me on 7.078", "JS8")
    r = c.post("/api/winlink/run", json={"force": True}).json()
    assert r["ok"] and r["sent"] == 1
    m = c.get("/api/state").json()["messages"][0]
    assert m["winlink"].startswith("sent") and m["read"] == 0


def test_console_has_five_tabs_plus_setup():
    """Option B (2026-12-27): Dashboard, Operate, Terminal, Traffic, Messages + Setup; Mail and Chat tabs gone."""
    from pathlib import Path
    import re
    html = (Path(__file__).parent.parent / "src/hamlet/web/static/index.html").read_text(encoding="utf-8")
    nav = html[html.index("<nav"):html.index("</nav>")]
    main = re.findall(r'<button data-(?:t|g)="(\w+)"(?! class="navsub")(?! id="tsim")', nav)
    assert main == ["dash", "op", "term", "traffic", "msg", "setup"]
    assert 'data-t="chat"' not in nav and 'data-t="mail"' not in nav
    assert 'id="chatcard"' in html and 'id="chatlog"' in html          # visitor chat lives in the Terminal now
    for sub in ("mon", "heard", "map", "hamlets", "log", "radios", "site", "sb", "flow"):
        assert f'data-t="{sub}" class="navsub"' in nav
