import pytest

from hamlet.config import parse_config, ConfigError
from hamlet.config_edit import set_channel_fields, validate_beacon

TOML = '''[station]
call = "W4ERJ"

[[channel]]
key = "aprs"
kind = "aprs"
port = 0
call = "W4ERJ-10"
status = "old status"
status_every = 30

[[channel]]
key = "net105"
kind = "packet"
port = 2
call = "W4ERJ-7"
modem = 300
beacon_every = 0      # comment kept
'''


def test_replaces_existing_fields_in_the_right_block():
    out = set_channel_fields(TOML, "aprs", {"status": 'HAMLET W4ERJ-10: msg ?=menu "now"', "status_every": 20})
    cfg = parse_config(out)
    assert cfg.channel("aprs").status == 'HAMLET W4ERJ-10: msg ?=menu "now"'
    assert cfg.channel("aprs").status_every == 20
    assert cfg.channel("net105").beacon_every == 0


def test_inserts_missing_fields_and_keeps_comments():
    out = set_channel_fields(TOML, "net105", {"beacon": "Network 105: W4ERJ-7/N EM93", "beacon_every": 20})
    cfg = parse_config(out)
    assert cfg.channel("net105").beacon == "Network 105: W4ERJ-7/N EM93" and cfg.channel("net105").beacon_every == 20
    assert "old status" in out


def test_unknown_channel():
    with pytest.raises(KeyError):
        set_channel_fields(TOML, "nope", {"beacon": "x"})


@pytest.mark.parametrize("kind,field,text,every,ok", [
    ("aprs", "status", "x" * 62, 30, True),
    ("aprs", "status", "x" * 63, 30, False),  # APRS status text limit
    ("packet", "beacon", "Network 105: W4ERJ-7/N EM93", 20, True),
    ("packet", "beacon", "x" * 129, 20, False),
    ("packet", "beacon", "ok", 5, False),  # quiet by default: >= 10 min
    ("packet", "beacon", "ok", 0, True),  # 0 = off
    ("packet", "beacon", "caf\u00e9", 20, False),  # plain ASCII on the air
])
def test_validate_beacon(kind, field, text, every, ok):
    if ok:
        validate_beacon(kind, field, text, every)
    else:
        with pytest.raises(ConfigError):
            validate_beacon(kind, field, text, every)
