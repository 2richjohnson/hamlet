from hamlet.config import parse_config, ConfigError
from hamlet.direwolf import direwolf_conf
from hamlet.cli import main
import pytest

CFG = """
[station]
call = "W4ERJ"
[[channel]]
key = "aprs"
kind = "aprs"
port = 0
call = "W4ERJ-10"
audio = "plughw:1,0"
ptt = "/dev/ttyACM0 DTR -RTS"
[[channel]]
key = "net105"
kind = "packet"
port = 4
call = "W4ERJ-7"
modem = 300
"""


def test_direwolf_conf_one_soundcard_per_channel():
    conf = direwolf_conf(parse_config(CFG))
    assert "ADEVICE0 plughw:1,0" in conf and "CHANNEL 0" in conf and "MYCALL W4ERJ-10" in conf
    assert "ADEVICE2 " in conf and "CHANNEL 4" in conf and "MODEM 300 1600:1800" in conf
    assert "PTT /dev/ttyACM0 DTR -RTS" in conf
    assert "AGWPORT 8000" in conf and "KISSPORT 8001" in conf


def test_odd_port_numbers_are_rejected_for_direwolf():
    with pytest.raises(ConfigError):
        direwolf_conf(parse_config(CFG.replace("port = 4", "port = 1")))


def test_too_frequent_beacon_rejected():
    with pytest.raises(ConfigError):
        parse_config(CFG + 'beacon = "x"\nbeacon_every = 2\n')


def test_init_writes_example_files(tmp_path, capsys):
    main(["init", "--data", str(tmp_path)])
    assert (tmp_path / "hamlet.toml").exists() and (tmp_path / "site.txt").exists()
    cfg = parse_config((tmp_path / "hamlet.toml").read_text())
    assert cfg.channels


def test_listen_only_direwolf_conf_has_no_ptt():
    conf = direwolf_conf(parse_config(CFG.replace('call = "W4ERJ"\n', 'call = "W4ERJ"\nlisten_only = true\n', 1)))
    assert "PTT" not in conf.replace("no PTT lines", "") and "LISTEN ONLY" in conf


def test_alsa_card_names_are_rewritten_for_direwolf():
    conf = direwolf_conf(parse_config(CFG.replace('audio = "plughw:1,0"', 'audio = "plughw:CARD=AllInOneCable,DEV=0"')))
    assert "ADEVICE0 plughw:AllInOneCable,0" in conf
