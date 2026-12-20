"""Windows / portable pieces: device names, Direwolf rules, the built-in supervisor, PortAudio capture."""
import asyncio
import sys
from pathlib import Path

import pytest

import hamlet.hostos as hostos
from hamlet.audio_share import monitor_device
from hamlet.config import ConfigError, parse_config
from hamlet.direwolf import direwolf_conf
from hamlet.supervisor import Program, Supervisor, programs_for

WIN = '''[station]
call = "W4ERJ"
[system]
manage = "supervisor"
direwolf_conf = "{dw}"
[[channel]]
key = "aprs"
kind = "aprs"
port = 0
call = "W4ERJ-10"
audio = "USB Audio CODEC"
ptt = "COM5 RTS"
'''


class FakeSD:
    """Just enough of `sounddevice` for device listing and capture."""

    def __init__(self):
        self.started = False

    def query_hostapis(self):
        return [{"name": "MME"}, {"name": "Windows WASAPI"}]

    def query_devices(self):
        return [
            {"name": "Microsoft Sound Mapper - Input", "hostapi": 0, "max_input_channels": 2},
            {"name": "Microphone (USB Audio CODEC)", "hostapi": 0, "max_input_channels": 2},
            {"name": "Microphone (AIOC Audio)", "hostapi": 0, "max_input_channels": 1},
            {"name": "Speakers (USB Audio CODEC)", "hostapi": 0, "max_input_channels": 0},
            {"name": "Microphone (USB Audio CODEC)", "hostapi": 1, "max_input_channels": 2},
        ]

    def check_input_settings(self, **kw):
        if kw["samplerate"] != 48000:
            raise ValueError("Invalid sample rate")

    def RawInputStream(self, callback, blocksize, **kw):
        sd = self

        class S:
            def start(s):
                sd.started = True
                callback(b"\x10\x00" * blocksize, blocksize, None, None)  # 48 kHz block of 16s

            def stop(s):
                sd.started = False

            def close(s):
                pass
        return S()


def test_hardware_names_and_inputs():
    assert hostos.hardware_name("Microphone (USB Audio CODEC)") == "USB Audio CODEC"
    assert hostos.hardware_name("Line In") == "Line In"
    ins = hostos.portaudio_inputs(FakeSD())
    assert ins == [{"device": "USB Audio CODEC", "label": "Microphone (USB Audio CODEC)"},
                   {"device": "AIOC Audio", "label": "Microphone (AIOC Audio)"}]


def test_windows_direwolf_conf_quotes_names_and_refuses_hamlib_ptt(monkeypatch, tmp_path):
    monkeypatch.setattr(hostos, "IS_WINDOWS", True)
    cfg = parse_config(WIN.format(dw=(tmp_path / "dw.conf").as_posix()))
    conf = direwolf_conf(cfg)
    assert 'ADEVICE0 "USB Audio CODEC"' in conf and "PTT COM5 RTS" in conf and "ARATE" not in conf
    bad = parse_config(WIN.format(dw="x").replace('ptt = "COM5 RTS"', 'ptt = "RIG 2 localhost:4532"'))
    with pytest.raises(ConfigError, match="Windows"):
        direwolf_conf(bad)


def test_monitor_device_uses_portaudio_for_windows_names(monkeypatch):
    monkeypatch.setattr(hostos, "IS_WINDOWS", True)
    cfg = parse_config(WIN.format(dw="x"))
    assert monitor_device(cfg, cfg.channel("aprs")) == "sd:USB Audio CODEC"


async def test_portaudio_tap_decimates_48k_to_8k():
    from hamlet.audiomon import PortAudioTap
    sd = FakeSD()
    tap = PortAudioTap("USB Audio CODEC", sd=sd)
    q = await tap.join()
    data = await asyncio.wait_for(q.get(), 5)
    assert sd.started and len(data) == 1024 and data[:2] == b"\x10\x00"  # 3072 samples -> 512 at 8 kHz
    await tap.leave(q)
    assert tap.stream is None


async def test_portaudio_tap_reports_missing_device():
    from hamlet.audiomon import PortAudioTap
    tap = PortAudioTap("Nonesuch", sd=FakeSD())
    q = await tap.join()
    assert await asyncio.wait_for(q.get(), 5) is None and "Nonesuch" in tap.error
    await tap.leave(q)


def test_programs_for_builds_commands_from_config(tmp_path):
    dw = tmp_path / "programs/direwolf/direwolf.exe"
    rc = tmp_path / "programs/hamlib/bin/rigctld.exe"
    for p in (dw, rc):
        p.parent.mkdir(parents=True)
        p.write_text("")
    text = WIN.format(dw=(tmp_path / "dw.conf").as_posix()) + f'''
[rig]
model = 1035
device = "COM4"
baud = 38400

[programs]
direwolf = "{dw.as_posix()}"
rigctld = "{rc.as_posix()}"

[programs.logger]
path = "/opt/logger"
args = ["--quiet", 3]
'''
    progs = {p.name: p for p in programs_for(parse_config(text))}
    assert progs["direwolf"].cmd[:4] == [dw.as_posix(), "-t", "0", "-c"]
    assert progs["rigctld"].cmd == [rc.as_posix(), "-m", "1035", "-r", "COM4", "-s", "38400", "-T", "127.0.0.1", "-t", "4532"]
    assert progs["logger"].cmd == ["/opt/logger", "--quiet", "3"]


async def test_supervisor_restarts_a_crashing_program_and_stops_cleanly():
    crash = Program("crasher", [sys.executable, "-c", "print('hello'); import sys; sys.exit(3)"])
    sleeper = Program("sleeper", [sys.executable, "-c", "import time; print('up', flush=True); time.sleep(60)"])
    sup = Supervisor([crash, sleeper], backoff=(0.1,))
    sup.start()
    try:
        for _ in range(100):
            if crash.restarts >= 2 and sup.running("sleeper"):
                break
            await asyncio.sleep(0.05)
        assert crash.restarts >= 2 and crash.last_exit == 3 and "hello" in crash.log
        assert sup.running("sleeper") and sleeper.status()["running"]
        await sup.restart("sleeper")
        for _ in range(100):
            if sup.running("sleeper"):
                break
            await asyncio.sleep(0.05)
        assert sup.running("sleeper")
    finally:
        await sup.stop()
    assert not sup.running("sleeper")


def test_setup_portable_writes_supervisor_config(tmp_path):
    from hamlet.config import load_config
    from hamlet.setupcmd import setup_portable
    toml = setup_portable(tmp_path / "data", programs=tmp_path / "programs", out=lambda *a: None)
    cfg = load_config(toml)
    assert cfg.system["manage"] == "supervisor" and cfg.listen_only and cfg.call == "N0CALL"
    assert Path(cfg.system["programs_dir"]) == (tmp_path / "programs")
    assert cfg.system["direwolf_conf"].endswith("direwolf.conf")
    assert (tmp_path / "data/site.txt").exists()


async def test_apply_in_supervisor_mode_restarts_direwolf_and_rolls_back(tmp_path, monkeypatch):
    from hamlet.radios import Applier, radios_view
    dwexe = tmp_path / "direwolf"
    dwexe.write_text("")
    toml = tmp_path / "hamlet.toml"
    text = WIN.format(dw=(tmp_path / "dw.conf").as_posix()) + f'\n[programs]\ndirewolf = "{dwexe.as_posix()}"\n'
    toml.write_text(text)
    cfg = parse_config(text, toml)

    class FakeSup:
        def __init__(self, ok):
            self.ok, self.programs, self.restarted = ok, {}, []

        async def restart(self, name):
            self.restarted.append(name)

        def running(self, name):
            return self.ok

    class Ports:
        def __init__(self, ok):
            self.ok = ok

        async def port_open(self, port):
            return self.ok

    v = radios_view(cfg)
    edit = {"channels": [dict(v["channels"][0], name="APRS (AIOC)")]}
    sup = FakeSup(True)
    res = await Applier(cfg, Ports(True), settle_s=0, supervisor=sup).apply(edit)
    assert res["ok"] and res["restart_self"] and sup.restarted == ["direwolf"]
    assert parse_config(toml.read_text()).channel("aprs").name == "APRS (AIOC)"
    before = toml.read_text()
    cfg = parse_config(before, toml)
    res = await Applier(cfg, Ports(False), settle_s=0, supervisor=FakeSup(False)).apply(
        {"channels": [dict(v["channels"][0], name="Broken")]})
    assert not res["ok"] and "rolled back" in res["message"] and toml.read_text() == before


def test_shutdown_endpoint_only_from_this_computer(tmp_path):
    from fastapi.testclient import TestClient
    from hamlet.app import build
    from hamlet.web.api import create_app
    (tmp_path / "site.txt").write_text("=== root\nHi\n")
    h = build(parse_config(WIN.format(dw="x")), tmp_path)
    app = create_app(h)

    class Srv:
        should_exit = False
    app.state.server = Srv()
    assert TestClient(app).post("/api/shutdown").status_code == 200  # TestClient counts as local
    assert TestClient(app, client=("192.168.1.50", 5555)).post("/api/shutdown").status_code == 403


def test_cli_stop_when_nothing_running(tmp_path, capsys):
    from hamlet.cli import cmd_stop
    assert cmd_stop(tmp_path) == 1 and "doesn't seem to be running" in capsys.readouterr().out


def test_radios_view_reports_platform_and_supervisor_is_managed():
    import sys as _sys
    from hamlet.radios import radios_view
    v = radios_view(parse_config(WIN.format(dw="x")))
    assert v["platform"] == _sys.platform and v["managed"] is True
