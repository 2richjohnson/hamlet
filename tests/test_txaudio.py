"""To-do 46: transmit audio from the console. amixer output below is real (Pi .67: FT-991A CODEC and the AIOC)."""
from hamlet.txaudio import ALC_HIGH, ALC_OK, AutoLevel, TxAudio, hint, parse_contents, pick

CODEC = """numid=3,iface=MIXER,name='PCM Playback Switch'
  ; type=BOOLEAN,access=rw------,values=1
  : values=on
numid=4,iface=MIXER,name='PCM Playback Volume'
  ; type=INTEGER,access=rw---R--,values=2,min=0,max=76,step=0
  : values=44,44
  | dBminmax-min=-76.00dB,max=0.00dB
"""

AIOC = """numid=5,iface=MIXER,name='AIOC Audio Out Volume Playback Volume'
  ; type=INTEGER,access=rw---R--,values=1,min=0,max=24576,step=0
  : values=24576
  | dBminmax-min=-96.00dB,max=0.00dB
numid=6,iface=MIXER,name='AIOC Audio Out Volume Playback Volume',index=1
  ; type=INTEGER,access=rw---R--,values=1,min=0,max=24576,step=0
  : values=24576
  | dBminmax-min=-96.00dB,max=0.00dB
numid=2,iface=MIXER,name='AIOC Audio In Capture Volume'
  ; type=INTEGER,access=rw---R--,values=1,min=0,max=24576,step=0
  : values=24576
  | dBminmax-min=-96.00dB,max=0.00dB
"""

SCALE = """numid=7,iface=MIXER,name='Speaker Playback Volume'
  ; type=INTEGER,access=rw---R--,values=2,min=0,max=37,step=0
  : values=30,30
  | dBscale-min=-37.00dB,step=1.00dB,mute=0
"""


class FakeMixer:
    """Plays amixer: `contents` prints the card, `cset numid=N v[,v]` changes it."""

    def __init__(self, cards):
        self.cards, self.calls = dict(cards), []

    def __call__(self, args):
        self.calls.append(args)
        card = args[args.index("-c") + 1]
        if args[-1] == "contents":
            return self.cards[card]
        if "cset" in args:
            numid, val = args[-2].split("=")[1], args[-1]
            import re
            self.cards[card] = re.sub(rf"(numid={numid},[^\n]*\n[^\n]*\n  : values=)[-\d,]+", rf"\g<1>{val}",
                                      self.cards[card])
            return ""
        raise AssertionError(args)


def test_parse_real_cards():
    c = pick(parse_contents(CODEC))
    assert len(c) == 1 and c[0].numid == 4 and c[0].db == -32.0 and c[0].values == 2
    a = pick(parse_contents(AIOC))
    assert [x.numid for x in a] == [5, 6] and a[0].db == 0.0   # both output indexes, not the capture control
    s = pick(parse_contents(SCALE))
    assert s[0].db_max == 0.0 and s[0].db == -7.0


def test_read_and_step_the_codec():
    m = FakeMixer({"CODEC": CODEC})
    ta = TxAudio(m)
    assert ta.read("CODEC")["db"] == -32.0
    r = ta.set_db("CODEC", -35)
    assert r["db"] == -35.0 and ["amixer", "-q", "-c", "CODEC", "cset", "numid=4", "41,41"] in m.calls


def test_aioc_sets_both_indexes_and_clamps():
    m = FakeMixer({"AllInOneCable": AIOC})
    ta = TxAudio(m)
    r = ta.set_db("AllInOneCable", -6)
    assert round(r["db"]) == -6
    assert sum(1 for c in m.calls if "cset" in c) == 2
    assert ta.set_db("AllInOneCable", +10)["db"] == 0.0        # can't go above the card's top


def test_hints():
    assert "lower" in hint(ALC_HIGH + 0.1, 10, 10)
    assert "raise" in hint(0.0, 7, 10)
    assert "one more step" in hint((ALC_OK + ALC_HIGH) / 2, 10, 10)
    assert hint(0.0, 10, 10).startswith("good")
    assert hint(None, 10, 10) == ""


def test_auto_steps_down_until_clean():
    m = FakeMixer({"CODEC": CODEC})
    a = AutoLevel(TxAudio(m), "CODEC", 10)
    t = 100.0
    for alc in (0.9, 0.9, 0.5, 0.3, 0.1):
        a.feed(t, alc, 10)
        t += 1.1
    v = a.view()
    assert v["steps"] == 4 and v["db"] == -36.0 and v["done"] and "clean" in v["why"]
    a.feed(t + 5, 0.9, 10)                                      # done: no more changes
    assert a.view()["db"] == -36.0


def test_auto_is_rate_limited_and_backs_off_when_power_drops():
    m = FakeMixer({"CODEC": CODEC})
    a = AutoLevel(TxAudio(m), "CODEC", 10)
    a.feed(100.0, 0.9, 10)
    a.feed(100.4, 0.9, 10)                                      # under a second later: ignored
    assert a.steps == 1
    a.feed(101.5, 0.1, 8)                                       # clean, but power fell below 85 %: one step back up
    assert a.done and a.db == -32.0 and "back up" in a.why


def test_auto_raises_a_weak_drive_until_power_then_backs_off_at_alc():
    """The 27 Dec Tune: 30 W set, ~1 W out, ALC 0.06. Auto must go up, not declare 'clean'."""
    m = FakeMixer({"CODEC": CODEC})
    a = AutoLevel(TxAudio(m), "CODEC", 30)
    t = 100.0
    for alc, w in ((0.06, 1.2), (0.06, 5), (0.06, 12), (0.06, 20), (0.3, 30)):
        a.feed(t, alc, w)
        t += 1.1
    v = a.view()
    # +2 (1.2 W) +2 (5 W) +2 (12 W) +1 (20 W) = -25, then ALC shows: back down one = -26
    assert v["done"] and v["db"] == -26.0 and "ALC started" in v["why"]


def test_auto_stops_on_high_swr_and_leaves_the_audio_alone():
    m = FakeMixer({"CODEC": CODEC})
    a = AutoLevel(TxAudio(m), "CODEC", 30)
    a.feed(100.0, 1.0, 21, swr=4.1)
    assert a.done and a.steps == 0 and "SWR 4.1" in a.why and TxAudio(m).read("CODEC")["db"] == -32.0


def test_auto_skips_zero_watt_samples_and_caps_the_raise():
    m = FakeMixer({"CODEC": CODEC})
    a = AutoLevel(TxAudio(m), "CODEC", 30)
    a.feed(100.0, 0.0, 0.0)                                     # meter gap: ignored
    assert a.steps == 0 and not a.done
    t = 101.0
    for _ in range(10):
        a.feed(t, 0.0, 1.0)
        t += 1.1
    assert a.done and "raised 12 dB" in a.why and a.db == -20.0


async def test_watch_puts_the_level_back_after_the_radio_is_power_cycled(tmp_path, monkeypatch):
    from hamlet.config import load_config
    from hamlet.txaudio import check_saved
    (tmp_path / "hamlet.toml").write_text(API_CFG + "\n[radios.CODEC]\ntx_db = -32.0\n")
    cfg = load_config(tmp_path / "hamlet.toml")
    m = FakeMixer({"CODEC": CODEC.replace("values=44,44", "values=50,50")})   # came back at -26 dB
    logs, events = [], []
    assert await check_saved(cfg, TxAudio(m), log=logs.append, busy=lambda: True) == []   # never mid-TX
    assert TxAudio(m).read("CODEC")["db"] == -26.0
    assert await check_saved(cfg, TxAudio(m), log=logs.append, publish=lambda t, **k: events.append(t)) == ["CODEC"]
    assert TxAudio(m).read("CODEC")["db"] == -32.0 and "-26.0 dB" in logs[0] and events == ["txaudio"]
    assert await check_saved(cfg, TxAudio(m), log=logs.append) == []                    # already right: no-op


# ---- the API: read, step, save, refuse
API_CFG = """
[station]
call = "W4ERJ"
grid = "EM93"
[[channel]]
key = "js8"
kind = "js8"
name = "JS8 (FT-991A)"
call = "W4ERJ"
url = "ws://127.0.0.1:1"
driver = "jf8call"
audio = "plughw:CARD=CODEC,DEV=0"
"""


def api_client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from hamlet.app import build
    from hamlet.config import load_config
    from hamlet.web.api import create_app
    (tmp_path / "site.txt").write_text("=== root\nW4ERJ hamlet\n")
    (tmp_path / "hamlet.toml").write_text(API_CFG)
    h = build(load_config(tmp_path / "hamlet.toml"), tmp_path)
    monkeypatch.setattr(TxAudio, "available", staticmethod(lambda: (True, "")))
    mixer = FakeMixer({"CODEC": CODEC})
    h.txaudio = TxAudio(mixer)
    return h, TestClient(create_app(h)), mixer


def test_api_reads_steps_and_saves(tmp_path, monkeypatch):
    h, c, mixer = api_client(tmp_path, monkeypatch)
    v = c.get("/api/txaudio").json()
    row = v["radios"][0]
    assert row["card"] == "CODEC" and row["ok"] and row["db"] == -32.0 and v["alc_high"] == ALC_HIGH
    r = c.post("/api/txaudio", json={"radio": row["radio"], "step": -3})
    assert r.status_code == 200 and r.json()["db"] == -35.0
    assert "tx_db = -35\n" in (tmp_path / "hamlet.toml").read_text()      # saved, to be put back at start
    assert h.cfg.radios[row["radio"]]["tx_db"] == -35.0
    assert any(e["type"] == "txaudio" for e in h.bus.history)               # other consoles redraw
    assert c.post("/api/txaudio", json={"radio": row["radio"], "step": -20}).status_code == 400  # 12 dB max
    assert c.post("/api/txaudio", json={"radio": "nope", "step": -1}).status_code == 404
    assert c.post("/api/txaudio", json={"radio": row["radio"]}).status_code == 400


async def test_saved_level_is_put_back_at_start(tmp_path, monkeypatch):
    from hamlet.config import load_config
    from hamlet.txaudio import apply_saved
    (tmp_path / "hamlet.toml").write_text(API_CFG + "\n[radios.CODEC]\ntx_db = -38.0\n")
    cfg = load_config(tmp_path / "hamlet.toml")
    monkeypatch.setattr(TxAudio, "available", staticmethod(lambda: (True, "")))
    mixer, logs = FakeMixer({"CODEC": CODEC}), []
    await apply_saved(cfg, TxAudio(mixer), log=logs.append)
    assert TxAudio(mixer).read("CODEC")["db"] == -38.0 and "-38.0 dB" in logs[0]



# ---- feedback after real transmissions (Rich, 2026-12-27: "is there anyway to get this audio tuning info in some
# form of feedback so i can adjust?"): a verdict per transmission, the latest per mode, optional auto-lower
def test_verdicts_and_suggested_steps():
    from hamlet.txaudio import verdict
    assert verdict(0.82, 28, 30)["step"] == -3 and verdict(0.82, 28, 30)["level"] == "hot"    # the 22:51Z packet
    assert verdict(0.5, 28, 30)["step"] == -1
    assert verdict(0.05, 8, 30) == {"level": "quiet", "text": "too quiet (8 of 30 W): raise 2 dB", "step": 2}
    assert verdict(0.2, 29, 30)["step"] == -1 and verdict(0.05, 29, 30)["level"] == "good"
    assert verdict(0.9, 10, 30, swr=3.8)["level"] == "swr" and verdict(0.9, 10, 30, swr=3.8)["step"] == 0


def test_txlog_keeps_each_modes_latest_and_auto_lowers_after_three_hot():
    from hamlet.txaudio import TxLog
    t = TxLog()
    hot, ok = {"watts": 28, "swr": 1.2, "alc": 0.8}, {"watts": 29, "swr": 1.1, "alc": 0.1}
    t.add("CODEC", "Net 105", hot, 30, -31, 100)
    t.add("CODEC", "JS8 20m", ok, 30, -31, 110)
    t.add("CODEC", "Net 105", hot, 30, -31, 120)
    assert [r["mode"] for r in t.per_mode("CODEC")] == ["Net 105", "JS8 20m"]
    assert t.auto_step("CODEC", 120) == 0            # a good one in between resets the run
    t.add("CODEC", "Net 105", hot, 30, -31, 130)
    t.add("CODEC", "Net 105", hot, 30, -31, 140)
    assert t.auto_step("CODEC", 140) == 1.0 and t.auto_step("CODEC", 141) == 0   # counted again from zero
    for i in range(30):                              # never more than 6 dB in an hour
        t.add("CODEC", "Net 105", hot, 30, -31, 200 + i)
        t.auto_step("CODEC", 200 + i)
    assert sum(d for _, d in t.lowered["CODEC"]) == 6.0


async def test_a_finished_transmission_is_judged_and_auto_lower_is_opt_in(tmp_path, monkeypatch):
    import asyncio
    h, c, mixer = api_client(tmp_path, monkeypatch)
    rig = type("R", (), {"channel": "js8", "on_tx_end": None, "state": {}})()
    h.rig = rig
    from hamlet.web.api import create_app
    from fastapi.testclient import TestClient
    c = TestClient(create_app(h))
    radio = c.get("/api/txaudio").json()["radios"][0]["radio"]
    st = {"net": "Net 105", "power_set_w": 30, "mode": "PKTLSB", "freq": 14105000}
    rig.on_tx_end({"watts": 28, "swr": 1.2, "alc": 0.82, "samples": 5}, st)
    row = c.get("/api/txaudio").json()["radios"][0]
    assert row["recent"][0]["mode"] == "Net 105" and row["recent"][0]["step"] == -3 and not row["auto_lower"]
    rig.on_tx_end({"watts": 28, "swr": 1.2, "alc": 0.82, "samples": 1}, st)   # a short ack: not judged
    assert len(c.get("/api/txaudio").json()["radios"][0]["recent"]) == 1
    assert c.post("/api/txaudio", json={"radio": radio, "auto_lower": True}).json()["auto_lower"]
    assert "auto_lower = true" in (tmp_path / "hamlet.toml").read_text()
    for _ in range(2):
        rig.on_tx_end({"watts": 28, "swr": 1.2, "alc": 0.82, "samples": 5}, st)
    await asyncio.sleep(0)
    assert c.get("/api/txaudio").json()["radios"][0]["db"] == -32.0          # 2 in a row since it was turned on
    rig.on_tx_end({"watts": 28, "swr": 1.2, "alc": 0.82, "samples": 5}, st)
    for _ in range(20):
        await asyncio.sleep(0.02)
    assert c.get("/api/txaudio").json()["radios"][0]["db"] == -33.0
    assert any("Auto-lower" in r["text"] for r in h.store.recent_log(10))
