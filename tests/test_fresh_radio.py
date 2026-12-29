"""A fresh station adding its first HF radio (Greg's FTDX10, 2026-12-28, 0.6.4).

What went wrong: Add a radio with PTT 'CAT via rigctld' -> Apply -> Direwolf sat on 'Retrying Hamlib Rig open...'
(no rigctld yet: radio control can only be added to a saved mode) -> 'Direwolf didn't come back up' -> rolled back,
with no reason shown because Pi OS Lite keeps no user journal.
"""
import sys

import pytest

from hamlet.config import ConfigError, parse_config
from hamlet.radios import Applier, apply_edit
from hamlet.vara import varac_beacon_payload
from test_radios import STARTER

ADD = {"kind": "hf", "name": "Net 105 (FTDX10)", "freq": "14.105 LSB", "call": "W4TST-7",
       "audio": "plughw:CARD=CODEC,DEV=0", "ptt": "RIG 2 localhost:4532"}
RIG = {"name": "FTDX10", "channel": "@new:0", "model": 1042, "device": "/dev/ttyUSB0", "baud": 38400, "max_watts": 100}


def test_cat_ptt_without_radio_control_is_refused_up_front():
    with pytest.raises(ConfigError, match="radio control"):
        apply_edit(STARTER, {"station": {"call": "W4TST"}, "add": [ADD]})


def test_radio_control_in_the_same_apply_as_the_new_mode():
    text = apply_edit(STARTER, {"station": {"call": "W4TST"}, "add": [ADD], "rig": RIG})
    cfg = parse_config(text)
    key = cfg.channels[0].key
    assert cfg.rig["channel"] == key and cfg.rig["model"] == 1042
    assert cfg.channels[0].ptt == "RIG 2 localhost:4532"


def test_no_ptt_needs_no_radio_control():
    text = apply_edit(STARTER, {"station": {"call": "W4TST"}, "add": [dict(ADD, ptt="")]})
    assert parse_config(text).channels[0].ptt == ""


class Sys:
    """Fake system: rigctld/Direwolf restarts recorded; Direwolf can be made to fail; no journal (Pi OS Lite)."""
    def __init__(self, dw_ok=True, dw_says=""):
        self.cmds, self.dw_ok, self.dw_says = [], dw_ok, dw_says

    async def run(self, *cmd):
        self.cmds.append(" ".join(cmd))
        if cmd[-2:] == ("is-active", "direwolf"):
            return (0, "active") if self.dw_ok else (3, "activating")
        if cmd[0] == "journalctl":
            return 1, "No journal files were found.\n-- No entries --"
        if cmd[0] == "timeout":
            return 124, self.dw_says
        return 0, ""

    async def port_open(self, port):
        return self.dw_ok or port == 4532


async def test_rigctld_is_up_before_direwolf_restarts(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    toml = tmp_path / "hamlet.toml"
    toml.write_text(STARTER)
    s = Sys()
    res = await Applier(parse_config(STARTER, toml), s, unit_dir=tmp_path / "u", settle_s=0).apply(
        {"station": {"call": "W4TST"}, "add": [ADD], "rig": RIG})
    assert res["ok"], res
    i = s.cmds.index("systemctl --user restart rigctld")
    j = s.cmds.index("systemctl --user restart direwolf")
    assert i < j


@pytest.mark.skipif(sys.platform == "win32", reason="Linux user services (systemd) behaviour")
@pytest.mark.parametrize("says, want", [
    ("Dire Wolf version 1.7\nRetrying Hamlib Rig open...\nRetrying Hamlib Rig open...", "rigctld"),
    ("Dire Wolf version 1.7\nCould not open audio device plughw:CARD=CODEC,DEV=0 for input\nDevice or resource busy",
     "Could not open audio device"),
])
async def test_rollback_says_why_without_a_journal(tmp_path, monkeypatch, says, want):
    monkeypatch.setenv("HOME", str(tmp_path))
    toml = tmp_path / "hamlet.toml"
    toml.write_text(STARTER)
    s = Sys(dw_ok=False, dw_says=says)
    res = await Applier(parse_config(STARTER, toml), s, unit_dir=tmp_path / "u", settle_s=0).apply(
        {"station": {"call": "W4TST"}, "add": [dict(ADD, ptt="")]})
    assert not res["ok"] and res["rolled_back"]
    assert want in res["message"], res["message"]
    assert "stop direwolf" in " | ".join(s.cmds)  # stopped before the test run, so they don't fight over the card


def test_varac_beacon_type_is_21_like_the_ones_heard():
    assert varac_beacon_payload("W4ERJ", "EM93cs") == b"21@EM93csW4ERJ      "


CW_SDR = """
[[channel]]
key = "cwsdr"
name = "CW 20 m (SDR monitor)"
kind = "keyboard"
port = 20
call = "W4TST"
freq = "14.0593 USB"
driver = "fldigi"
preset = "cw"
carrier = 700
host = "192.168.1.232"
api_port = 7364
receive_only = true
"""


def test_apply_keeps_a_listen_only_cw_decoder_on_cw():
    """Rich, 2026-12-28: adding a mode rewrote the CW SDR decoder to PSK31. The Mode details list has no CW (it's
    listen-only), so the form sent its first entry; Apply must not turn a decode-only mode into a sending one."""
    from test_radios import edit_of
    text = STARTER.replace('call = "N0CALL"', 'call = "W4TST"', 1) + CW_SDR
    e = edit_of(text)
    for c in e["channels"]:
        if c["key"] == "cwsdr":
            c["preset"] = "psk31"  # what the 0.6.5 form sent
    assert parse_config(apply_edit(text, e)).channel("cwsdr").preset == "cw"
