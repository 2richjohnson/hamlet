"""Radio setup helpers (radiotools.py): detect, band plan rules, Tune. No real radio, port or sound card."""
import asyncio
import os

import pytest
import stat
from types import SimpleNamespace

from fastapi.testclient import TestClient

from hamlet.app import build
from hamlet.config import load_config, parse_config
from hamlet.guard import Guard
from hamlet import radiotools as rt

CP = "/dev/serial/by-id/usb-Silicon_Labs_CP2105_Dual_USB_to_UART_Bridge_Controller_0123-if0{}-port0"
AIOC = "/dev/serial/by-id/usb-AIOC_All-In-One-Cable_1234-if00"


def test_ports_left_alone():
    ch = parse_config(f'[station]\ncall="W4ERJ"\n[[channel]]\nkey="aprs"\nkind="aprs"\nport=0\ncall="W4ERJ-10"\n'
                      f'ptt="{AIOC} DTR -RTS"\n').channels
    ps = rt.candidate_ports([{"device": CP.format(0)}, {"device": CP.format(1)}, {"device": AIOC}], ch)
    assert [p.skip.split()[0] if p.skip else "" for p in ps] == ["", "second", "used"]


class FakeSerial:
    """Answers ID; only at the right speed (and, for "CAT RTS on" radios, only with RTS raised)."""
    answers, opened = {}, []

    def __init__(self):
        self.dtr = self.rts = None
        self.buf = b""

    def open(self):
        assert self.dtr in (True, False) and self.rts == self.dtr   # set before opening, never left to the OS
        self.opened.append(self.rts)
        if self.port not in self.answers:
            raise OSError("no such port")

    def reset_input_buffer(self):
        pass

    def write(self, b):
        want = self.answers[self.port]
        ok = want[0] == self.baudrate and (self.rts or not (len(want) > 2 and want[2]))
        self.buf = want[1] if ok and b == b"ID;" else b"?;"                  # like an FT-991A: ";ID;" gets "?;"

    def read(self, n):
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def close(self):
        pass


def test_probe_id():
    FakeSerial.answers = {"/dev/x": (4800, b"ID0761;")}
    mod = SimpleNamespace(Serial=FakeSerial)
    assert rt.probe_id("/dev/x", 4800, serial_mod=mod, timeout=0.1) == "0761"
    assert rt.probe_id("/dev/x", 38400, serial_mod=mod, timeout=0.1) is None
    assert rt.probe_id("/dev/gone", 4800, serial_mod=mod, timeout=0.1) is None
    FakeSerial.answers = {"/dev/y": (38400, b"ID0670;", True)}                 # FT-991A with CAT RTS on
    assert rt.probe_id("/dev/y", 38400, serial_mod=mod, timeout=0.1) is None
    assert rt.probe_id("/dev/y", 38400, serial_mod=mod, timeout=0.1, rts=True) == "0670"
    assert FakeSerial.opened[-2:] == [False, True]


def test_detect_finds_the_ftdx10_and_its_model():
    calls = []

    def probe(dev, baud, rts=False):
        calls.append((dev[-10:], baud, rts))
        return "0761" if dev == CP.format(0) and baud == 4800 else None
    ports = rt.candidate_ports([{"device": CP.format(0)}, {"device": CP.format(1)}], [])
    r = asyncio.run(rt.detect(ports, probe=probe))
    assert r["found"] and r["model"] == 1042 and r["name"] == "FTDX-10" and r["baud"] == 4800
    assert calls == [("if00-port0", 38400, False), ("if00-port0", 4800, False)]  # 38400 first, RTS low; port 1 never opened


def test_detect_raises_rts_for_cat_rts_radios_and_starts_there_on_the_current_port():
    calls = []

    def probe(dev, baud, rts=False):
        calls.append((baud, rts))
        return "0670" if baud == 38400 and rts else None
    ports = [rt.Port(CP.format(0), "cp")]
    r = asyncio.run(rt.detect(ports, probe=probe))
    assert r["found"] and r["rts"] and "CAT RTS" in r["how"] and r["model"] == 1035
    assert calls[:6] == [(b, False) for b in rt.BAUD_ORDER] and calls[6] == (38400, True)
    calls.clear()
    asyncio.run(rt.detect(ports, probe=probe, current=CP.format(0)))
    assert calls == [(38400, True)]                                                   # rigctld's port: as rigctld opens it
    assert rt.name_for_id("0670") == (1035, "FT-991A") and rt.name_for_id("0135")[1] == "FT-891"
    assert rt.name_for_id("019")[0] is None                                    # Kenwood: pick the model by hand


def test_detect_asks_hamlib_for_icom_and_reports_misses():
    async def rigctl(model, dev, baud):
        return 14.074 if baud == 19200 else None
    ports = [rt.Port("/dev/ttyUSB0", "ttyUSB0")]
    r = asyncio.run(rt.detect(ports, model=3073, probe=lambda d, b, rts=False: None, rigctl=rigctl))
    assert r["found"] and r["model"] == 3073 and r["baud"] == 19200 and "14.0740" in r["how"]
    r = asyncio.run(rt.detect(ports + [rt.Port("/dev/ttyACM0", "AIOC", "used for push-to-talk")], probe=lambda d, b, rts=False: None))
    assert not r["found"] and r["tried"] == 12 and r["skipped"][0]["why"] == "used for push-to-talk"


def test_rules_match_the_guard():
    tags = {x["freq"]: x["auto"] for x in rt.rules_for("hf", ["7.104 LSB", "10.144 LSB", "14.105 LSB", "7.110 LSB"])}
    assert tags == {"7.104 LSB": True, "10.144 LSB": True, "14.105 LSB": True, "7.110 LSB": False}
    vara = {x["freq"]: x["auto"] for x in rt.rules_for("vara", ["7.105 USB", "14.105 USB"])}
    assert vara == {"7.105 USB": False, "14.105 USB": True}                  # 7.105 USB spills over 7.105
    assert rt.rules_for("fldigi", ["14.070 USB"])[0]["auto"] is False
    assert rt.rules_for("aprs", ["144.390"])[0]["auto"] is True
    bp = rt.bandplan()
    assert {b["mhz"] for b in bp["hf"]} == {7.104, 10.144, 14.105} and bp["aprs"][0]["mhz"] == 144.39


def test_device_labels_say_which_yaesu_port_is_cat():
    d = rt.device_lists([{"device": CP.format(0), "label": "x"}, {"device": CP.format(1), "label": "y"}], [])
    assert "Enhanced: CAT" in d["serial"][0]["label"] and "Standard: PTT" in d["serial"][1]["label"]


# ------------------------------------------------------------------ Tune
class Rig:
    channel, max_watts, name = "hf", 100, "FTDX-10"

    def __init__(self):
        self.state = {"up": True, "freq": 14_105_000, "mode": "PKTLSB", "ptt": False, "power_set_w": 50}
        self.powers = []

    async def refresh(self):
        return {**self.state, "watts": 9.6 if self.state["ptt"] else None, "swr": 1.3 if self.state["ptt"] else None,
                "alc": 0.1 if self.state["ptt"] else None}

    async def set_power(self, w):
        self.powers.append(w)
        self.state["power_set_w"] = w


class Ptt:
    def __init__(self, rig):
        self.rig, self.log = rig, []

    async def key(self, on):
        self.log.append(on)
        self.rig.state["ptt"] = on


def tuner_env(tmp_path, monkeypatch, attended=True, ptt="RIG 2 localhost:4532"):
    cfg = parse_config(f'[station]\ncall="W4ERJ"\n[[channel]]\nkey="hf"\nkind="packet"\nport=0\nmodem=300\n'
                       f'call="W4ERJ-7"\nfreq="14.105 LSB"\naudio="plughw:CARD=CODEC,DEV=0"\nptt="{ptt}"\n')
    rig = Rig()
    p = Ptt(rig)
    import hamlet.cwid as cw
    monkeypatch.setattr(cw, "ptt_for", lambda s: p if s.startswith("RIG") else None)
    g = Guard()
    if attended:
        g.activity()
    ids, logs = [], []

    async def cw_sender(ch, text):
        ids.append(text)
    h = SimpleNamespace(cfg=cfg, rig=rig, station=SimpleNamespace(guard=g, cw_sender=cw_sender),
                        store=SimpleNamespace(log=lambda *a: logs.append(a)))
    player = tmp_path / "aplay"
    player.write_text("#!/bin/sh\ncat > /dev/null\nexec sleep 30\n")  # like aplay: lasts as long as the tone
    player.chmod(player.stat().st_mode | stat.S_IEXEC)
    return h, rig, p, ids, logs, str(player)


@pytest.mark.skipif(os.name == "nt", reason="Tune plays its tone with aplay: Linux only for now")
def test_tune_keys_meters_stops_ids_and_restores_power(tmp_path, monkeypatch):
    h, rig, p, ids, logs, player = tuner_env(tmp_path, monkeypatch)

    async def go():
        t = rt.Tuner(h, player=player)
        s = await t.start(10)
        assert s["on"] and rig.powers == [10] and p.log == [True]                          # keyed before "on"
        await asyncio.sleep(1.2)
        assert t.status()["meters"]["swr"] == 1.3
        s = await t.stop()
        return s
    s = asyncio.run(go())
    assert not s["on"] and s["why"] == "stopped" and s["peak"]["watts"] == 9.6 and s["id"] == "W4ERJ"
    assert p.log == [True, False] and ids == ["W4ERJ"] and rig.powers == [10, 50]          # power put back
    assert any("Tune on 14.1050" in a[2] for a in logs)


@pytest.mark.skipif(os.name == "nt", reason="Tune plays its tone with aplay: Linux only for now")
def test_tune_stops_itself(tmp_path, monkeypatch):
    h, rig, p, ids, logs, player = tuner_env(tmp_path, monkeypatch)

    async def go():
        t = rt.Tuner(h, player=player, limit=1)
        await t.start()
        await asyncio.sleep(2.5)
        return t.status()
    s = asyncio.run(go())
    assert not s["on"] and s["why"] == "15-second limit" and p.log == [True, False]


@pytest.mark.skipif(os.name == "nt", reason="Tune plays its tone with aplay: Linux only for now")
def test_tune_refusals(tmp_path, monkeypatch):
    for kw, why in [({"attended": False}, "at the console"), ({"ptt": "CM108"}, "keys through CAT")]:
        h, rig, p, ids, logs, player = tuner_env(tmp_path, monkeypatch, **kw)
        if not kw.get("attended", True):
            h.station.guard.activity = lambda: None
        try:
            asyncio.run(rt.Tuner(h, player=player).start())
            raise AssertionError("should refuse")
        except rt.TuneError as e:
            assert why in str(e)
        assert p.log == []
    h, rig, p, ids, logs, player = tuner_env(tmp_path, monkeypatch)
    rig.state["ptt"] = True
    try:
        asyncio.run(rt.Tuner(h, player=player).start())
        raise AssertionError("should refuse")
    except rt.TuneError as e:
        assert "already transmitting" in str(e)


@pytest.mark.skipif(os.name == "nt", reason="Tune plays its tone with aplay: Linux only for now")
def test_tune_unkeys_when_the_tone_fails(tmp_path, monkeypatch):
    h, rig, p, ids, logs, player = tuner_env(tmp_path, monkeypatch)
    bad = tmp_path / "badplay"
    bad.write_text("#!/bin/sh\necho 'Device or resource busy' >&2\nexit 1\n")
    bad.chmod(0o755)

    async def go():
        t = rt.Tuner(h, player=str(bad))
        await t.start()
        for _ in range(30):
            await asyncio.sleep(0.2)
            if not t.state["on"]:
                break
        return t.status()
    s = asyncio.run(go())
    assert not s["on"] and "busy" in s["error"] and p.log == [True, False]


@pytest.mark.skipif(os.name != "nt", reason="Windows behaviour")
def test_tune_says_no_on_windows(tmp_path, monkeypatch):
    h, rig, p, ids, logs, player = tuner_env(tmp_path, monkeypatch)
    with pytest.raises(rt.TuneError, match="aplay"):
        asyncio.run(rt.Tuner(h).start())
    assert p.log == []


def test_api(tmp_path):
    (tmp_path / "site.txt").write_text("=== root\nhi\n")
    (tmp_path / "hamlet.toml").write_text('[station]\ncall = "W4ERJ"\n[[channel]]\nkey = "aprs"\nkind = "aprs"\nport = 0\n'
                                          'call = "W4ERJ-10"\nfreq = "144.390"\n')
    from hamlet.web.api import create_app
    c = TestClient(create_app(build(load_config(tmp_path / "hamlet.toml"), tmp_path)))
    assert c.get("/api/radios/bandplan").json()["vara"][0]["mhz"] == 7.105
    r = c.post("/api/radios/rules", json={"kind": "vara", "freqs": ["7.105 USB", "14.105 USB"]}).json()["rules"]
    assert [x["auto"] for x in r] == [False, True]
    assert c.post("/api/radios/testcat").status_code == 404                 # no radio control yet
    assert "radio control" in c.post("/api/radios/tune", json={"on": True}).json()["detail"]
    assert c.post("/api/radios/tune", json={"on": False}).json()["on"] is False
    assert c.get("/api/radios/detect").json() == {"running": False}
    devs = c.get("/api/radios").json()["devices"]
    assert "serial_labels" in devs and not any(d.startswith("/dev/ttyS") for d in devs["serial"])


@pytest.mark.skipif(os.name == "nt", reason="Tune plays its tone with aplay: Linux only for now")
def test_tune_auto_audio_steps_down_and_saves(tmp_path, monkeypatch):
    """To-do 46: Auto audio during Tune lowers the Pi's playback level while ALC shows, then keeps the result."""
    from test_txaudio import CODEC, FakeMixer
    from hamlet.txaudio import TxAudio
    h, rig, p, ids, logs, player = tuner_env(tmp_path, monkeypatch)
    alc = iter([0.9, 0.9, 0.6, 0.05] + [0.05] * 50)
    base = rig.refresh

    async def refresh():
        st = await base()
        if st["ptt"]:
            st["alc"] = next(alc)
        return st
    rig.refresh = refresh
    monkeypatch.setattr(TxAudio, "available", staticmethod(lambda: (True, "")))
    h.txaudio = TxAudio(FakeMixer({"CODEC": CODEC}))
    events = []
    h.bus = SimpleNamespace(publish=lambda t, **kw: events.append((t, kw)))

    async def go():
        t = rt.Tuner(h, player=player)
        await t.start(10, auto=True)
        for _ in range(60):
            await asyncio.sleep(0.1)
            if (t.status().get("auto") or {}).get("done"):
                break
        return await t.stop()
    s = asyncio.run(go())
    a = s["auto"]
    assert a["done"] and "clean" in a["why"] and a["steps"] >= 2 and a["db"] < -32
    assert h.txaudio.read("CODEC")["db"] == a["db"]
    assert h.cfg.radios["CODEC"]["tx_db"] == a["db"]                       # saved for next start
    assert any(t == "txaudio" for t, _ in events) and p.log == [True, False]


@pytest.mark.skipif(os.name == "nt", reason="Tune plays its tone with aplay: Linux only for now")
def test_tune_reads_meters_while_a_real_speed_player_takes_the_tone(tmp_path, monkeypatch):
    """27 Dec: real aplay takes the tone only as fast as it plays it, so awaiting the pipe drain blocked ~15 s and the
    meter loop started at the time limit: every Tune ended with no readings and Auto audio never moved."""
    h, rig, p, ids, logs, _ = tuner_env(tmp_path, monkeypatch)
    slow = tmp_path / "slowplay"
    slow.write_text("#!/usr/bin/env python3\nimport sys, time\nwhile sys.stdin.buffer.read(9600):\n    time.sleep(0.1)\n")
    slow.chmod(slow.stat().st_mode | stat.S_IEXEC)   # 96 kB/s: 48 kHz 16-bit mono, like aplay

    async def go():
        t = rt.Tuner(h, player=str(slow), limit=3)
        await t.start(10)
        await asyncio.sleep(1.6)
        mid = dict(t.status().get("meters") or {})
        await asyncio.sleep(2.5)
        return mid, t.status()
    mid, s = asyncio.run(go())
    assert mid.get("watts") is not None                      # readings arrive DURING the tone, not after it
    assert s["peak"] and s["why"] == "15-second limit" and not s.get("error")
