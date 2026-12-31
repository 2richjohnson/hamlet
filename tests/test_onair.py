"""Radio first (onair.py): radios from channels, one mode per radio, the guard gate, programs, restore, announce."""
import asyncio
import json
from types import SimpleNamespace

import pytest

from hamlet.config import parse_config
from hamlet.guard import Guard
from hamlet.onair import OnAir, OnAirError, Programs, band_of, inactive, radios

# W4ERJ's station as it is: the FT-991A's CODEC carries packet, VARA, PSK31; JS8 has no sound card of its own
# (JF8Call uses the rig's); the AIOC carries APRS, 2 m packet and a second APRS.
CFG = """[station]
call = "W4ERJ"
grid = "EM93cs"
[system]
manage = "systemd-user"
[rig]
name = "FT-991A"
channel = "net105"
[[channel]]
key = "aprs"
name = "APRS 144.390 (UV-K6)"
kind = "aprs"
port = 0
call = "W4ERJ-10"
freq = "144.390"
audio = "plughw:CARD=AllInOneCable,DEV=0"
[[channel]]
key = "net105"
name = "HF packet (FT-991A)"
kind = "packet"
port = 1
modem = 300
call = "W4ERJ-7"
freq = "14.105 LSB, 7.104 LSB"
audio = "plughw:CARD=CODEC,DEV=0"
ptt = "RIG 2 localhost:4532"
[[channel]]
key = "js8"
name = "JS8 (JF8Call, FT-991A)"
kind = "js8"
port = 10
call = "W4ERJ"
freq = "7.078 USB, 14.078 USB"
driver = "jf8call"
[[channel]]
key = "vara"
name = "VARA HF (FT-991A, XARA)"
kind = "vara"
port = 2
call = "W4ERJ"
freq = "7.105 USB, 14.105 USB"
audio = "plughw:CARD=CODEC,DEV=0"
ptt = "RIG 2 localhost:4532"
[[channel]]
key = "fldigi"
name = "PSK31 (fldigi)"
kind = "keyboard"
preset = "psk31"
port = 4
call = "W4ERJ"
freq = "7.070 USB, 14.070 USB"
audio = "plughw:CARD=CODEC,DEV=0"
ptt = "RIG 2 localhost:4532"
[[channel]]
key = "vhf"
name = "QUANSHENG 2m PACKET"
kind = "packet"
port = 6
call = "W4ERJ-7"
freq = "145.010"
audio = "plughw:CARD=AllInOneCable,DEV=0"
"""


def test_radios_from_channels():
    rs = radios(parse_config(CFG))
    assert [(r.key, r.name, r.cat, [c.key for c in r.channels]) for r in rs] == [
        ("AllInOneCable", "UV-K6", False, ["aprs", "vhf"]),
        ("CODEC", "FT-991A", True, ["net105", "js8", "vara", "fldigi"])]
    named = parse_config(CFG + '[radios.AllInOneCable]\nname = "APRS HT (UV-K6)"\n')
    assert radios(named)[0].name == "APRS HT (UV-K6)"
    v = rs[1].view(None)
    assert [m["mode"] for m in v["modes"]] == ["HF packet", "JS8", "VARA HF", "PSK31"]
    assert v["modes"][1]["freqs"][1] == {"mhz": 14.078, "side": "USB", "band": "20 m"}
    assert (v["modes"][2]["program"], v["modes"][2]["service"]) == ("XARA", "xara-vara") and v["modes"][0]["program"] == "Direwolf"
    assert band_of(10.144) == "30 m" and band_of(145.01) == "2 m"


class Rig:
    def __init__(self):
        self.state = {"up": True, "freq": 14_105_000, "mode": "PKTLSB", "ptt": False}
        self.tunes = []

    async def tune(self, hz, mode=None):
        self.tunes.append((hz, mode))
        self.state.update(freq=hz, mode=mode)
        return self.state

    async def refresh(self):
        return self.state


def env(tmp_path, attended=True):
    cfg = parse_config(CFG)
    g = Guard()
    if attended:
        g.activity()
    ended, logs, events, cmds = [], [], [], []
    st = SimpleNamespace(guard=g, sessions={}, vara_state={}, sessions_on_channels=lambda keys: [],
                         end_session=None)

    async def end(call, why=""):
        ended.append(call)
    st.end_session = end
    h = SimpleNamespace(cfg=cfg, rig=Rig(), station=st, data_dir=tmp_path, supervisor=None,
                        store=SimpleNamespace(log=lambda *a: logs.append(a)),
                        bus=SimpleNamespace(publish=lambda k, **kw: events.append((k, kw))))

    async def run(*cmd):
        cmds.append(" ".join(cmd[2:]))
        return 0
    progs = Programs(cfg, run=run)
    return h, OnAir(h, programs=progs), cmds, ended, logs, events


def test_go_js8_on_20m(tmp_path):
    h, oa, cmds, ended, logs, events = env(tmp_path)
    r = asyncio.run(oa.go("CODEC", "js8", 14.078, "USB"))
    assert h.rig.tunes == [(14_078_000, "PKTUSB")]
    assert cmds == ["stop direwolf-1", "stop xara-vara", "stop fldigi-fldigi", "start jf8call"]  # its Direwolf too
    assert set(h.station.guard.inactive) == {"net105", "vara", "fldigi"}
    assert "FT-991A is on JS8 14.078" in h.station.guard.inactive["vara"]
    assert r["started"] == "jf8call" and r["done"] == "FT-991A: JS8 on 14.078 USB"
    assert json.loads((tmp_path / "onair.json").read_text())["CODEC"]["channel"] == "js8"
    assert events[-1][0] == "onair" and logs[-1][1] == "onair"


def test_the_gate_blocks_other_modes_even_replies_but_not_tune(tmp_path):
    h, oa, *_ = env(tmp_path)
    asyncio.run(oa.go("CODEC", "js8", 14.078, "USB"))
    g, cfg = h.station.guard, h.cfg
    for kind in ("reply", "beacon", "sysop"):
        d = g.check(cfg.channel("net105"), kind)
        assert not d.allow and "this mode is off" in d.rule
    assert g.check(cfg.channel("js8"), "sysop").allow
    assert g.check(cfg.channel("net105"), "test").allow                            # Tune is about the radio
    assert g.check(cfg.channel("aprs"), "reply").allow                             # the other radio is untouched


def test_go_packet_on_a_no_cat_radio_and_back(tmp_path):
    h, oa, cmds, *_ = env(tmp_path)
    asyncio.run(oa.go("AllInOneCable", "vhf"))
    assert h.rig.tunes == [] and set(h.station.guard.inactive) == {"aprs"}         # no CAT: the HT's knob decides
    asyncio.run(oa.go("CODEC", "net105"))                                          # default: its first frequency
    assert h.rig.tunes == [(14_105_000, "PKTLSB")]
    assert set(h.station.guard.inactive) == {"aprs", "js8", "vara", "fldigi"}
    assert cmds[-4:] == ["stop jf8call", "stop xara-vara", "stop fldigi-fldigi", "start direwolf-1"]


def test_refusals(tmp_path):
    h, oa, *_ = env(tmp_path, attended=False)
    h.station.guard.activity = lambda: None
    with pytest.raises(OnAirError, match="at the console"):
        asyncio.run(oa.go("CODEC", "js8"))
    h, oa, *_ = env(tmp_path)
    h.rig.state["ptt"] = True
    with pytest.raises(OnAirError, match="transmitting"):
        asyncio.run(oa.go("CODEC", "js8"))
    h.rig.state["ptt"] = False
    h.station.sessions = {"K4QRS": SimpleNamespace(channel="net105")}
    with pytest.raises(OnAirError, match="K4QRS is connected") as e:
        asyncio.run(oa.go("CODEC", "js8"))
    assert e.value.code == 428
    h.station.sessions_on_channels = lambda keys: ["K4QRS"] if "net105" in keys else []
    asyncio.run(oa.go("CODEC", "js8", force=True))                                   # "Leave anyway"
    with pytest.raises(OnAirError, match="no mode"):
        asyncio.run(oa.go("CODEC", "aprs"))


def test_session_closed_before_the_gate_shuts(tmp_path):
    h, oa, cmds, ended, *_ = env(tmp_path)
    seen = []
    h.station.sessions_on_channels = lambda keys: ["K4QRS"] if "net105" in keys else []

    async def end(call, why=""):
        seen.append(("net105" in h.station.guard.inactive, call))
    h.station.end_session = end
    asyncio.run(oa.go("CODEC", "js8", force=True))
    assert seen == [(False, "K4QRS")]                                                # its goodbye can still go out


def test_restore_after_restart(tmp_path):
    h, oa, cmds, *_ = env(tmp_path)
    asyncio.run(oa.go("CODEC", "js8", 14.078, "USB"))
    h2, oa2, cmds2, *_ = env(tmp_path)
    h2.rig.state["freq"] = 7_104_000                                                 # the radio came up elsewhere
    asyncio.run(oa2.restore())
    assert set(h2.station.guard.inactive) == {"net105", "vara", "fldigi", "vhf"}     # (the UV-K6 got its first mode)
    assert [c for c in cmds2 if c != "start direwolf"] == ["stop direwolf-1", "stop xara-vara", "stop fldigi-fldigi",
                                                           "start jf8call"]  # (start direwolf: the UV-K6's first mode)
    assert h2.rig.tunes == []                                                       # never retunes by itself (Rich's rule)
    assert oa2.view()["pending"]["CODEC"] == {"now_mhz": 7.104, "now_mode": h2.rig.state.get("mode", ""), "want_mhz": 14.078,
                                               "want_side": "USB", "channel": "js8"}
    h2.station.guard.activity()
    asyncio.run(oa2.go("CODEC", "js8", 14.078, "USB"))                              # the operator's "Switch"
    assert h2.rig.tunes == [(14_078_000, "PKTUSB")] and oa2.view()["pending"] == {}
    assert inactive(h2.cfg, {}) == {}


def test_first_start_gives_every_radio_one_mode(tmp_path):
    h, oa, cmds, ended, logs, events = env(tmp_path, attended=False)
    h.rig.state.update(freq=7_078_000, mode="PKTUSB")
    asyncio.run(oa.restore())
    st = json.loads((tmp_path / "onair.json").read_text())
    assert (st["CODEC"]["channel"], st["CODEC"]["auto"]) == ("js8", True)         # CAT: where it's tuned
    assert (st["AllInOneCable"]["channel"], st["AllInOneCable"]["mhz"]) == ("aprs", 144.39)   # no CAT: its first mode
    assert set(h.station.guard.inactive) == {"net105", "vara", "fldigi", "vhf"}
    assert "UV-K6 is on APRS 144.390" in h.station.guard.inactive["vhf"]           # no 145.010 beacon on 144.390
    assert h.rig.tunes == []                                                       # never retunes on its own
    assert sorted(cmds) == sorted(["start direwolf", "stop direwolf-1", "stop xara-vara", "stop fldigi-fldigi",
                                   "start jf8call"])  # the UV-K6's Direwolf on (APRS), the 991A's off (JS8)
    assert any("(where it's tuned)" in l[2] for l in logs) and any("has no CAT" in l[2] for l in logs)
    assert events[-1][0] == "onair"


def test_automatic_pick_follows_the_radio_until_go(tmp_path):
    h, oa, *_ = env(tmp_path, attended=False)
    h.rig.state.update(freq=14_200_000, mode="USB")                                # on no mode's frequency
    asyncio.run(oa.restore())
    assert "CODEC" not in oa.state and set(h.station.guard.inactive) == {"vhf"}
    h2, oa2, *_ = env(tmp_path, attended=False)
    h2.rig.state.update(freq=14_105_000, mode="PKTLSB")                            # restarted, now on Net 105
    asyncio.run(oa2.restore())
    assert oa2.state["CODEC"]["channel"] == "net105" and oa2.state["CODEC"]["auto"]
    h2.station.guard.activity()
    asyncio.run(oa2.go("CODEC", "vara", 14.105, "USB"))                            # the sysop's choice sticks
    assert "auto" not in oa2.state["CODEC"]
    h3, oa3, *_ = env(tmp_path, attended=False)
    h3.rig.state.update(freq=7_078_000, mode="PKTUSB")
    asyncio.run(oa3.restore())
    assert oa3.state["CODEC"]["channel"] == "vara" and h3.rig.tunes == [] and "CODEC" in oa3.pending


def test_cat_radio_not_answering_gets_no_automatic_mode(tmp_path):
    h, oa, *_ = env(tmp_path, attended=False)
    slept = []

    async def nap(s):
        slept.append(s)

    async def dead():
        raise OSError("rigctld not running")
    oa.sleep, h.rig.refresh = nap, dead
    asyncio.run(oa.restore())
    assert "CODEC" not in oa.state and oa.state["AllInOneCable"]["channel"] == "aprs" and len(slept) == 5


def test_announcement_offers(tmp_path):
    h, oa, *_ = env(tmp_path)
    a = oa.announcement("js8")
    assert a["offer"] and a["text"].startswith("HAMLET HELLO?") and "TO VISIT SEND W4ERJ MENU" in a["text"]
    assert oa.announcement("vara")["fixed"] and "CQ frame" in oa.announcement("vara")["text"]
    assert "YOURCALL MENU K" in oa.announcement("fldigi")["text"]
    assert oa.announcement("aprs") == {"offer": False} and oa.announcement("vhf") == {"offer": False}


def test_api_routes(tmp_path):
    from fastapi.testclient import TestClient
    from hamlet.app import build
    from hamlet.config import load_config
    from hamlet.web.api import create_app
    (tmp_path / "site.txt").write_text("=== root\nhi\n")
    (tmp_path / "hamlet.toml").write_text(CFG.replace('manage = "systemd-user"', 'manage = "none"'))
    h = build(load_config(tmp_path / "hamlet.toml"), tmp_path)
    c = TestClient(create_app(h))
    v = c.get("/api/onair").json()
    assert [r["key"] for r in v["radios"]] == ["AllInOneCable", "CODEC"]
    c.post("/api/attend", json={"here": True})
    r = c.post("/api/onair", json={"radio": "AllInOneCable", "channel": "aprs"})
    assert r.status_code == 200 and r.json()["off"] == {"vhf": "UV-K6 is on APRS 144.390"}
    assert c.get("/api/state").json()["status"]["off"] == {"vhf": "UV-K6 is on APRS 144.390"}
    assert c.get("/api/onair/announce/js8").json()["offer"] is True
    assert c.post("/api/onair", json={"radio": "nope", "channel": "x"}).status_code == 404
    v = c.put("/api/onair/radio", json={"radio": "AllInOneCable", "name": "APRS HT  (UV-K6)"}).json()
    assert v["radios"][0]["name"] == "APRS HT (UV-K6)"
    assert '[radios.AllInOneCable]\nname = "APRS HT (UV-K6)"' in (tmp_path / "hamlet.toml").read_text()
    assert c.put("/api/onair/radio", json={"radio": "AllInOneCable", "name": "<script>"}).status_code == 400
    assert c.put("/api/onair/radio", json={"radio": "nope", "name": "X"}).status_code == 404


def test_stopping_a_modem_is_not_a_failure():
    from hamlet.radios import fldigi_unit, xara_unit
    cfg = parse_config(CFG)
    assert "SuccessExitStatus=130 143" in xara_unit(cfg, cfg.channel("vara"))       # XARA exits 130 on SIGTERM
    assert "SuccessExitStatus=130 143" in fldigi_unit(cfg, cfg.channel("fldigi"))
