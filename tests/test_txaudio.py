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
    a.feed(101.5, 0.5, 8)                                       # power fell below 85 %: one step back up, stop
    assert a.done and a.db == -32.0 and "back up" in a.why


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
