from pathlib import Path

import pytest

from hamlet.config import ConfigError, parse_config
from hamlet.config_edit import set_table_fields
from hamlet.radios import Applier, apply_edit, radios_view, rigctld_unit

TOML = '''[station]
call = "W4ERJ"
listen_only = false

[rig]
name = "FT-991A"
channel = "net105"
max_watts = 100
port = 4532

[system]
manage = "systemd-user"
direwolf_conf = "{dw}"

[web]
port = 8090

[[channel]]
key = "aprs"
name = "APRS 144.390 (UV-K6)"
kind = "aprs"
port = 0
call = "W4ERJ-10"
freq = "144.390"
path = ["WIDE2-1"]
status = "HAMLET W4ERJ-10"
status_every = 30
audio = "plughw:CARD=AllInOneCable,DEV=0"
ptt = "/dev/ttyACM0 DTR -RTS"

[[channel]]
key = "net105"
name = "HF packet (FT-991A)"
kind = "packet"
port = 2
call = "W4ERJ-7"
freq = "14.105 LSB"
modem = 300
beacon = "Network 105: W4ERJ-7/N EM93"
beacon_every = 0      # first HF beacon by hand
audio = "plughw:CARD=CODEC,DEV=0"
ptt = "RIG 2 localhost:4532"   # via rigctld
'''


def edit_of(text):
    v = radios_view(parse_config(text))
    return {"channels": v["channels"], "rig": v["rig"]}


def test_set_table_fields_replaces_and_inserts():
    out = set_table_fields(TOML.format(dw="/x"), "rig", {"max_watts": 50, "model": 1035,
                                                         "presets": [["Net 105", 14105000, "PKTLSB"]]})
    cfg = parse_config(out)
    assert cfg.rig["max_watts"] == 50 and cfg.rig["model"] == 1035
    assert cfg.rig["presets"] == [["Net 105", 14105000, "PKTLSB"]]
    out = set_table_fields(TOML.format(dw="/x").replace("[rig]\n", "[rigx]\n"), "rig", {"name": "R"})
    assert parse_config(out).rig == {"name": "R"}  # table created when missing


def test_view_has_defaults_for_presets():
    v = radios_view(parse_config(TOML.format(dw="/x")))
    assert [c["key"] for c in v["channels"]] == ["aprs", "net105"]
    assert v["rig"]["presets"][0] == {"label": "Net 105 (20m pkt)", "hz": 14105000, "mode": "PKTLSB"}
    assert v["managed"] is True


def test_edit_changes_only_what_changed_and_keeps_comments():
    text = TOML.format(dw="/x")
    e = edit_of(text)
    e["channels"][1]["name"] = "HF packet"
    e["rig"].update(model=1035, device="/dev/ttyUSB0", baud=38400)
    e["rig"]["presets"] = [{"label": "Net 40", "hz": 7104000, "mode": "PKTLSB"}]
    new = apply_edit(text, e)
    cfg = parse_config(new)
    assert cfg.channel("net105").name == "HF packet" and cfg.rig["model"] == 1035
    assert cfg.rig["presets"] == [["Net 40", 7104000, "PKTLSB"]]
    assert "# first HF beacon by hand" in new and "# via rigctld" in new
    assert cfg.channel("net105").beacon == "Network 105: W4ERJ-7/N EM93"  # beacons untouched


@pytest.mark.parametrize("change,msg", [
    (lambda e: e["channels"][0].update(call="NOT A CALL"), "call"),
    (lambda e: e["channels"][1].update(modem=4800), "modem"),
    (lambda e: e["channels"][0].update(audio=""), "audio"),
    (lambda e: e["rig"].update(channel="nope"), "channel"),
    (lambda e: e["rig"]["presets"].append({"label": "x", "hz": 5, "mode": "PKTLSB"}), "preset"),
    (lambda e: e["rig"]["presets"].append({"label": "x", "hz": 7104000, "mode": "WSPR"}), "mode"),
    (lambda e: e["rig"].update(baud=12345), "baud"),
])
def test_bad_edits_are_refused(change, msg):
    text = TOML.format(dw="/x")
    e = edit_of(text)
    change(e)
    with pytest.raises(ConfigError, match=msg):
        apply_edit(text, e)


def test_rigctld_unit():
    u = rigctld_unit({"name": "FT-991A", "model": 1035, "device": "/dev/ttyUSB0", "baud": 38400, "port": 4532})
    assert "ExecStart=/usr/bin/rigctld -m 1035 -r /dev/ttyUSB0 -s 38400 -T 127.0.0.1 -t 4532" in u
    assert rigctld_unit({"name": "x"}) is None  # no CAT details: HAMLET leaves rigctld alone


class FakeSys:
    def __init__(self, ok=True):
        self.ok, self.cmds = ok, []

    async def run(self, *cmd):
        self.cmds.append(" ".join(cmd))
        if cmd[-2] == "is-active" and cmd[-1].startswith("direwolf"):
            return 0 if self.ok else 3, "active" if self.ok else "failed"
        return 0, ""

    async def port_open(self, port):
        return self.ok


async def test_apply_writes_everything_restarts_and_verifies(tmp_path):
    dw = tmp_path / "direwolf.conf"
    dw.write_text("old\n")
    toml = tmp_path / "hamlet.toml"
    toml.write_text(TOML.format(dw=dw.as_posix()))
    cfg = parse_config(toml.read_text(), toml)
    e = edit_of(toml.read_text())
    e["channels"][1]["name"] = "HF packet"
    e["rig"].update(model=1035, device="/dev/ttyUSB0", baud=38400)
    sysops = FakeSys()
    ap = Applier(cfg, sysops, unit_dir=tmp_path / "units", settle_s=0)
    res = await ap.apply(e)
    assert res["ok"], res
    assert parse_config(toml.read_text()).channel("net105").name == "HF packet"
    assert "MYCALL W4ERJ-7" in (tmp_path / "direwolf-1.conf").read_text() and (tmp_path / "units" / "rigctld.service").exists()
    assert any("restart rigctld" in c for c in sysops.cmds) and any("restart direwolf" in c for c in sysops.cmds)
    assert (tmp_path / "hamlet.toml.bak").exists()


async def test_apply_rolls_back_when_direwolf_fails(tmp_path):
    dw = tmp_path / "direwolf.conf"
    dw.write_text("old\n")
    toml = tmp_path / "hamlet.toml"
    toml.write_text(TOML.format(dw=dw.as_posix()))
    before = toml.read_text()
    cfg = parse_config(before, toml)
    e = edit_of(before)
    e["channels"][0]["audio"] = "plughw:CARD=Nope,DEV=0"
    ap = Applier(cfg, FakeSys(ok=False), unit_dir=tmp_path / "units", settle_s=0)
    res = await ap.apply(e)
    assert not res["ok"] and "rolled back" in res["message"]
    assert toml.read_text() == before and dw.read_text() == "old\n"


async def test_unmanaged_station_only_writes_toml(tmp_path):
    toml = tmp_path / "hamlet.toml"
    text = TOML.format(dw="/x").replace('manage = "systemd-user"', 'manage = ""')
    toml.write_text(text)
    e = edit_of(text)
    e["channels"][0]["name"] = "APRS"
    sysops = FakeSys()
    res = await Applier(parse_config(text, toml), sysops, unit_dir=tmp_path / "u", settle_s=0).apply(e)
    assert res["ok"] and "direwolf-conf" in res["message"] and sysops.cmds == []


def test_api_radios_view_and_refuse_when_unattended(tmp_path):
    from fastapi.testclient import TestClient
    from hamlet.app import build
    from hamlet.web.api import create_app
    (tmp_path / "site.txt").write_text("=== root\nHi\n")
    toml = tmp_path / "hamlet.toml"
    toml.write_text(TOML.format(dw=(tmp_path / "dw.conf").as_posix()).replace('manage = "systemd-user"', 'manage = ""'))
    h = build(parse_config(toml.read_text(), toml), tmp_path)
    app = create_app(h)
    c = TestClient(app)
    v = c.get("/api/radios").json()
    assert v["channels"][1]["key"] == "net105" and "serial" in v["devices"]
    h.station.guard.state = lambda: "unattended"
    e = {"channels": [dict(v["channels"][0], name="APRS")], "rig": v["rig"]}
    assert c.post("/api/radios/apply", json=e).status_code == 409
    h.station.guard.state = lambda: "attended"
    r = c.post("/api/radios/apply", json=e).json()
    assert r["ok"] and parse_config(toml.read_text()).channel("aprs").name == "APRS"


def test_parse_asound_cards():
    from hamlet.web.api import parse_asound
    t = """ 0 [Headphones     ]: bcm2835_headpho - bcm2835 Headphones
                      bcm2835 Headphones
 1 [AllInOneCable  ]: USB-Audio - All-In-One-Cable
                      AIOC All-In-One-Cable at usb-0000:01:00.0-1.4, full speed
 2 [CODEC          ]: USB-Audio - USB Audio CODEC
 3 [vc4hdmi0       ]: vc4-hdmi - vc4-hdmi-0
"""
    assert parse_asound(t) == [{"device": "plughw:CARD=AllInOneCable,DEV=0", "label": "All-In-One-Cable"},
                               {"device": "plughw:CARD=CODEC,DEV=0", "label": "USB Audio CODEC"}]


STARTER = (Path(__file__).parents[1] / "src/hamlet/examples/starter.toml").read_text()


def test_wizard_station_and_add_channels():
    e = {"station": {"call": "w4erj", "grid": "EM93cs", "sysop": "Rich", "listen_only": True},
         "add": [{"kind": "aprs", "name": "APRS 144.390", "freq": "144.390", "call": "W4ERJ-10",
                  "audio": "plughw:CARD=AllInOneCable,DEV=0", "ptt": "CM108", "path": ["WIDE2-1"]},
                 {"kind": "hf", "name": "HF packet", "freq": "14.105 LSB", "call": "W4ERJ-7",
                  "audio": "plughw:CARD=CODEC,DEV=0", "ptt": "RIG 2 localhost:4532"}],
         "rig": {"name": "FT-991A", "channel": "hf", "model": 1035, "device": "/dev/ttyUSB0", "baud": 38400,
                 "max_watts": 100, "presets": []}}
    cfg = parse_config(apply_edit(STARTER, e))
    assert cfg.call == "W4ERJ" and cfg.grid == "EM93cs" and cfg.sysop == "Rich"
    a, h = cfg.channels
    assert (a.key, a.kind, a.port, a.modem, a.path) == ("aprs", "aprs", 0, 1200, ["WIDE2-1"])
    assert (h.key, h.kind, h.port, h.modem) == ("hf", "packet", 2, 300)
    assert cfg.rig["channel"] == "hf" and cfg.rig["model"] == 1035
    assert a.status == "" and h.beacon_every == 0  # quiet by default: no beacons until the sysop writes one


def test_add_and_remove_channels_keep_ports_even_and_unique():
    text = TOML.format(dw="/x")
    e = edit_of(text)
    e["add"] = [{"kind": "vhf", "name": "Packet 145.010", "freq": "145.010", "call": "W4ERJ-7",
                 "audio": "plughw:CARD=Two,DEV=0", "ptt": "CM108"}]
    cfg = parse_config(apply_edit(text, e))
    new = cfg.channels[-1]
    assert (new.key, new.port, new.modem) == ("vhf", 4, 1200)
    e = edit_of(text)
    e["remove"] = ["aprs"]
    cfg = parse_config(apply_edit(text, e))
    assert [c.key for c in cfg.channels] == ["net105"]


def test_wizard_refuses_transmit_as_n0call_and_removing_rig_channel():
    with pytest.raises(ConfigError, match="callsign"):
        apply_edit(STARTER, {"station": {"listen_only": False}})
    e = edit_of(TOML.format(dw="/x"))
    e["remove"] = ["net105"]
    with pytest.raises(ConfigError, match="radio control"):
        apply_edit(TOML.format(dw="/x"), e)


def test_hamlib_model_search():
    import hamlet.radios as r
    r._MODELS = None
    out = """ Rig #  Mfg                    Model                   Version         Status      Macro
     1  Hamlib                 Dummy                   20240709.0      Stable      RIG_MODEL_DUMMY
  1035  Yaesu                  FT-991                  20241118.18     Stable      RIG_MODEL_FT991
  1036  Yaesu                  FT-891                  20231104.13     Stable      RIG_MODEL_FT891
  2028  Kenwood                TS-590S                 20240119.11     Stable      RIG_MODEL_TS590S
"""
    hits = r.hamlib_models("ft991", sysrun=lambda: out)
    assert hits == [{"model": 1035, "maker": "Yaesu", "name": "FT-991"}]
    assert [h["model"] for h in r.hamlib_models("yaesu")] == [1035, 1036]
    r._MODELS = None


async def test_apply_with_no_radios_stops_direwolf(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    toml = tmp_path / "hamlet.toml"
    toml.write_text(STARTER)
    sysops = FakeSys()
    res = await Applier(parse_config(STARTER, toml), sysops, unit_dir=tmp_path / "u", settle_s=0).apply(
        {"station": {"call": "W4ERJ", "grid": "EM93"}})
    assert res["ok"] and parse_config(toml.read_text()).call == "W4ERJ"
    assert sysops.cmds == ["systemctl --user stop direwolf"]
    assert not (tmp_path / "direwolf.conf").exists()


def test_refuses_leftover_n0call_radio_once_station_has_a_callsign():
    e = {"station": {"call": "W4TST"},
         "add": [{"kind": "aprs", "name": "APRS", "freq": "144.390", "call": "N0CALL-10", "audio": "plughw:1,0"}]}
    with pytest.raises(ConfigError, match="N0CALL-10"):
        apply_edit(STARTER, e)


async def test_apply_leaves_direwolf_alone_when_its_settings_didnt_change(tmp_path):
    """A change Direwolf doesn't care about mustn't restart it, or be rolled back because Direwolf is down (a missing
    USB sound card on another radio): that silently undid a VARA bandwidth change on air."""
    dw = tmp_path / "direwolf.conf"
    toml = tmp_path / "hamlet.toml"
    toml.write_text(TOML.format(dw=dw.as_posix()))
    cfg = parse_config(toml.read_text(), toml)
    ap = Applier(cfg, FakeSys(ok=False), unit_dir=tmp_path / "units", settle_s=0)
    for p, t in ap._files(toml.read_text()).items():  # everything already in place, as on a running station
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)
    e = edit_of(toml.read_text())
    e["rig"]["max_watts"] = 35  # HAMLET's own setting: Direwolf's file comes out the same
    res = await ap.apply(e)
    sysops = ap.sys
    assert res["ok"], res
    assert not any("direwolf" in c for c in sysops.cmds) and "Direwolf" not in res["message"]


REMOTE = """
[[channel]]
key = "pktsdr"
name = "HF packet 20 m (SDR monitor)"
kind = "packet"
port = 16
call = "W4ERJ-7"
freq = "14.105 LSB"
modem = 300
host = "192.168.1.220"
api_port = 8001
receive_only = true

[[channel]]
key = "psksdr"
name = "PSK31 20 m (SDR monitor)"
kind = "keyboard"
port = 14
driver = "fldigi"
preset = "psk31"
host = "192.168.1.220"
api_port = 7362
receive_only = true
"""


def test_apply_with_sdr_monitor_modes_doesnt_ask_them_for_a_sound_card():
    """Their sound card is on the monitor computer: an Apply of anything else mustn't fail on them."""
    text = TOML.format(dw="/x") + REMOTE
    e = edit_of(text)
    e["channels"][0]["name"] = "APRS (UV-K6)"
    cfg = parse_config(apply_edit(text, e))
    assert cfg.channel("aprs").name == "APRS (UV-K6)" and cfg.channel("pktsdr").audio == ""
    e["channels"][0]["audio"] = ""  # a local radio still needs one
    with pytest.raises(ConfigError, match="audio"):
        apply_edit(text, e)
