"""JF8Call install + setup (jf8install.py) and the JS8 option in Add a radio. Nothing is built or run for real."""
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from hamlet import jf8install as j
from hamlet.config import parse_config
from hamlet.radios import Applier, apply_edit

BASE = """[station]
call = "W4XYZ"
grid = "EM84ab"
[system]
manage = "systemd-user"
[rig]
name = "FTDX-10"
channel = "hf"
model = 1042
device = "/dev/serial/by-id/usb-Silicon_Labs_CP2105-if00-port0"
baud = 38400
[[channel]]
key = "hf"
name = "HF packet"
kind = "packet"
port = 0
call = "W4XYZ-7"
freq = "14.105 LSB"
modem = 300
audio = "plughw:CARD=CODEC,DEV=0"
ptt = "RIG 2 localhost:4532"
"""


def test_settings_merge_keeps_jf8calls_own_keys():
    cfg = parse_config(BASE)
    ch = SimpleNamespace(receive_only=False)
    old = json.dumps({"callsign": "N0CALL", "frequencyKhz": 7078, "groups": ["@ALL"], "heartbeatEnabled": True})
    d = json.loads(j.merge_settings(old, cfg, ch, "hamlet_js8"))
    assert d["callsign"] == "W4XYZ" and d["grid"] == "EM84" and d["heartbeatEnabled"] is False and d["autoReply"]
    assert d["audioInputName"] == d["audioOutputName"] == "hamlet_js8"
    assert (d["rigModel"], d["rigPort"], d["pttType"]) == (2, "127.0.0.1:4532", 1)
    assert d["frequencyKhz"] == 7078 and d["groups"] == ["@ALL"] and d["txEnabled"] is True
    cfg.listen_only = True
    assert json.loads(j.merge_settings("not json", cfg, ch, ""))["txEnabled"] is False


@pytest.mark.skipif(os.name == "nt", reason="the JF8Call install is Linux-only (systemd, apt); Windows uses JS8Call")
def test_unit_uses_percent_h(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: Path("/home/greg"))
    u = j.unit_text("/home/greg/.local/bin/jf8call")
    assert "ExecStart=%h/.local/bin/jf8call --headless" in u and "QT_QPA_PLATFORM=offscreen" in u


def run_fake(missing=(), fail_at=None):
    calls = []

    def run(cmd, cwd=None, capture_output=True, text=True):
        calls.append(cmd)
        if cmd[0] == "dpkg-query":
            ok = cmd[-1] not in missing
            return subprocess.CompletedProcess(cmd, 0 if ok else 1, "install ok installed" if ok else "", "")
        if fail_at and any(fail_at in str(c) for c in cmd):
            return subprocess.CompletedProcess(cmd, 1, "", "error: Qt6WebSockets not found")
        if cmd[:3] == ["git", "clone", "-q"]:
            Path(cmd[-1], ".git").mkdir(parents=True)
            if cmd[-1].endswith("jf8call"):
                (Path(cmd[-1]) / "src").mkdir()
                (Path(cmd[-1]) / "src/mainwindow.cpp").write_text("// SPDX-License-Identifier: GPL-3.0-or-later\n#include \"mainwindow.h\"\n")
        if "--build" in cmd and "jf8call" in cmd[cmd.index("--build") + 1]:
            out = Path(cmd[cmd.index("--build") + 1]) / "jf8call"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text("#!/bin/sh\n")
        return subprocess.CompletedProcess(cmd, 0, "", "")
    return run, calls


@pytest.mark.skipif(os.name == "nt", reason="the JF8Call install is Linux-only (systemd, apt); Windows uses JS8Call")
def test_install_builds_the_pinned_commits(tmp_path, monkeypatch):
    monkeypatch.setattr(j.shutil, "which", lambda x: "/usr/bin/" + x)
    run, calls = run_fake()
    dest = tmp_path / "bin" / "jf8call"
    assert j.install(tmp_path, dest=dest, run=run, log=lambda s: None) == str(dest)
    assert dest.exists() and oct(dest.stat().st_mode)[-3:] == "755"
    shas = [c[-1] for c in calls if c[:2] == ["git", "-C"] and "checkout" in c]
    assert shas == [p[2] for p in j.PINS]
    jcfg = next(c for c in calls if "-DGFSK8MODEM_DIR=" + str(tmp_path / "build/jf8call-src/gfsk8-modem-clean") in c)
    assert any(x.startswith("-DPSK_MODEM_DIR=") for x in jcfg) and jcfg[:3] == ["nice", "-n", "19"]
    assert j.progress(tmp_path)["state"] == "done"
    mw = (tmp_path / "build/jf8call-src/jf8call/src/mainwindow.cpp").read_text()
    assert mw.splitlines()[1] == "#include <QJsonDocument>"                  # the Qt 6.8 build fix
    calls.clear()
    j.install(tmp_path, dest=dest, run=run, log=lambda s: None)                # again: fetch, no new clone
    assert not any(c[:2] == ["git", "clone"] for c in calls) and any("fetch" in c for c in calls)
    assert (tmp_path / "build/jf8call-src/jf8call/src/mainwindow.cpp").read_text().count("QJsonDocument") == 1


@pytest.mark.skipif(os.name == "nt", reason="the JF8Call install is Linux-only (systemd, apt); Windows uses JS8Call")
def test_install_stops_on_missing_packages_and_build_errors(tmp_path, monkeypatch):
    monkeypatch.setattr(j.shutil, "which", lambda x: "/usr/bin/" + x)
    run, _ = run_fake(missing=("qt6-websockets-dev",))
    with pytest.raises(j.InstallError, match="sudo apt install -y qt6-websockets-dev"):
        j.install(tmp_path, dest=tmp_path / "x", run=run, log=lambda s: None)
    run, _ = run_fake(fail_at="jf8call/build")
    with pytest.raises(j.InstallError, match="configuring JF8Call failed:\nerror: Qt6WebSockets"):
        j.install(tmp_path, dest=tmp_path / "x", run=run, log=lambda s: None)
    assert j.progress(tmp_path)["state"] == "failed"


def test_add_js8_channel_jf8call_and_js8call():
    t = apply_edit(BASE, {"add": [{"kind": "js8", "name": "JS8", "call": "W4XYZ", "freq": "7.078 USB, 14.078 USB",
                                   "audio": "plughw:CARD=CODEC,DEV=0", "driver": "jf8call", "ptt": "ignored"}]})
    ch = parse_config(t).channel("js8")
    assert (ch.kind, ch.driver, ch.audio, ch.ptt) == ("js8", "jf8call", "plughw:CARD=CODEC,DEV=0", "")
    t = apply_edit(BASE, {"add": [{"kind": "js8", "name": "JS8", "call": "W4XYZ", "freq": "14.078 USB", "driver": "js8call"}]})
    ch = parse_config(t).channel("js8")
    assert (ch.driver, ch.api_port, ch.audio) == ("js8call", 2442, "")
    from hamlet.config import ConfigError
    with pytest.raises(ConfigError, match="sound card"):
        apply_edit(BASE, {"add": [{"kind": "js8", "name": "JS8", "call": "W4XYZ", "freq": "14.078 USB", "driver": "jf8call"}]})


class Sys:
    def __init__(self):
        self.cmds = []

    async def run(self, *cmd):
        self.cmds.append(" ".join(cmd))
        return 0, "active"

    async def port_open(self, port):
        return True


@pytest.mark.skipif(os.name == "nt", reason="the JF8Call install is Linux-only (systemd, apt); Windows uses JS8Call")
def test_apply_writes_jf8call_settings_unit_and_shares_the_card(tmp_path, monkeypatch):
    import asyncio
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    exe = tmp_path / ".local/bin/jf8call"
    exe.parent.mkdir(parents=True)
    exe.write_text("#!/bin/sh\n")
    exe.chmod(0o755)
    monkeypatch.setattr("hamlet.audio_share.capture_channels", lambda card, root=None: 2)
    cfgp = tmp_path / "hamlet.toml"
    cfgp.write_text(BASE)
    cfg = parse_config(BASE)
    cfg.path = cfgp
    s = Sys()
    a = Applier(cfg, sysops=s, unit_dir=tmp_path / "units", settle_s=0)
    res = asyncio.run(a.apply({"add": [{"kind": "js8", "name": "JS8", "call": "W4XYZ", "freq": "7.078 USB, 14.078 USB",
                                        "audio": "plughw:CARD=CODEC,DEV=0", "driver": "jf8call"}]}))
    assert res["ok"], res
    st = json.loads((tmp_path / ".jf8call/settings.json").read_text())
    assert st["audioInputName"] == "hamlet_js8" and st["callsign"] == "W4XYZ" and st["rigPort"] == "127.0.0.1:4532"
    assert "ExecStart=%h/.local/bin/jf8call --headless" in (tmp_path / "units/jf8call.service").read_text()
    rc = (tmp_path / ".asoundrc").read_text()
    assert "pcm.hamlet_js8 {" in rc and "pcm.hamlet_hf {" in rc and rc.count("type dsnoop") == 1   # one card, shared
    i_stop, i_restart = s.cmds.index("systemctl --user stop jf8call"), s.cmds.index("systemctl --user restart jf8call")
    assert i_stop < i_restart


def test_hand_made_js8_channel_is_left_alone(tmp_path, monkeypatch):
    """W4ERJ's JS8 channel has no audio in hamlet.toml: his own JF8Call settings and unit are never touched."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    t = BASE + '[[channel]]\nkey = "js8"\nname = "JS8"\nkind = "js8"\nport = 10\ncall = "W4XYZ"\nfreq = "14.078 USB"\ndriver = "jf8call"\n'
    cfg = parse_config(t)
    files = Applier(cfg, sysops=Sys(), unit_dir=tmp_path / "units")._files(t)
    assert not any("jf8call" in str(p) or ".jf8call" in str(p) for p in files)


def test_bandplan_has_js8_attended():
    from hamlet.radiotools import bandplan, rules_for
    assert [r["mhz"] for r in bandplan()["js8"] if r["on"]] == [7.078, 14.078]
    assert [x["auto"] for x in rules_for("js8", ["7.078 USB", "14.078 USB"])] == [False, False]
