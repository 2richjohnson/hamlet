"""Modes whose program runs on another computer (an SDR monitor Pi): HAMLET only talks to them over the network.

They must never be treated as part of this station's radios, never get a local program, unit or settings file
written for them, and never be counted as a local service in station health.
"""
from pathlib import Path

from hamlet.config import parse_config
from hamlet.onair import program_of, radios
from hamlet.supervisor import programs_for

BASE = """
[station]
call = "W4ERJ"
grid = "EM93"
[rig]
model = 1035
device = "/dev/ttyUSB0"
channel = "js8"
[[channel]]
key = "js8"
name = "JS8 (JF8Call, FT-991A)"
kind = "js8"
port = 10
call = "W4ERJ"
freq = "7.078 USB"
driver = "jf8call"
[[channel]]
key = "js8sdr"
name = "JS8 20 m (SDR monitor)"
kind = "js8"
port = 11
call = "W4ERJ"
freq = "14.078 USB"
driver = "jf8call"
host = "192.168.1.220"
api_port = 2102
receive_only = true
[[channel]]
key = "psksdr"
name = "PSK31 20 m (SDR monitor)"
kind = "keyboard"
port = 12
call = "W4ERJ"
freq = "14.070 USB"
driver = "fldigi"
preset = "psk31"
host = "192.168.1.220"
api_port = 7362
receive_only = true
"""


def cfg(tmp_path: Path):
    p = tmp_path / "hamlet.toml"
    p.write_text(BASE)
    return parse_config(BASE, p)


def test_remote_flag(tmp_path):
    c = cfg(tmp_path)
    assert not c.channel("js8").remote
    assert c.channel("js8sdr").remote and c.channel("psksdr").remote


def test_remote_modes_are_their_own_radios_not_the_ft991a(tmp_path):
    rs = radios(cfg(tmp_path))
    rig = next(r for r in rs if r.cat)
    assert [ch.key for ch in rig.channels] == ["js8"]
    for key in ("js8sdr", "psksdr"):
        r = next(r for r in rs if any(ch.key == key for ch in r.channels))
        assert not r.cat and len(r.channels) == 1  # one mode each: both can be on at once


def test_no_local_program_for_remote_modes(tmp_path):
    c = cfg(tmp_path)
    assert program_of(c.channel("js8sdr")) is None and program_of(c.channel("psksdr")) is None
    names = [p.name for p in programs_for(c)]
    assert "fldigi-psksdr" not in names
    assert names.count("jf8call") <= 1


def test_remote_settings_never_written_by_apply(tmp_path, monkeypatch):
    """Apply on a systemd-user station writes no unit or fldigi settings for a mode running on another computer."""
    from hamlet.radios import Applier
    text = BASE.replace("[station]", "[system]\nmanage = \"systemd-user\"\n[station]")
    p = tmp_path / "hamlet.toml"
    p.write_text(text)
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "units").mkdir()
    files = Applier(parse_config(text, p), unit_dir=tmp_path / "units")._files(text)
    names = [f.name for f in files] + [f.parent.name for f in files]
    assert not any("psksdr" in n or "js8sdr" in n for n in names), names


def test_jf8call_link_goes_to_the_modes_host_not_this_computer(tmp_path):
    """The JF8Call profile has a built-in ws://127.0.0.1 URL; a mode with its own host must not connect here
    (it once switched the station's own JF8Call auto-reply off)."""
    from hamlet.links import MessageLink, load_profile
    prof = load_profile("jf8call", [])
    ch = cfg(tmp_path).channel("js8sdr")
    link = MessageLink(prof, lambda ev: None, host=ch.host, port=ch.api_port, url=ch.url, receive_only=True)
    assert link.url == "ws://192.168.1.220:2102"
    local = MessageLink(prof, lambda ev: None)
    assert local.url == "ws://127.0.0.1:2102"


def test_remote_modes_are_not_on_the_stations_rig(tmp_path):
    """The rig's frequency says nothing about a remote mode: it must never be judged by (or tune) the FT-991A."""
    import inspect
    from hamlet import app
    src = inspect.getsource(app)
    assert 'getattr(ch, "remote", False)' in src.split("def on_rig", 1)[1][:400]
