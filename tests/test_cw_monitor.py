"""CW is a listening-only mode (for the SDR monitor): HAMLET decodes it, but never offers or accepts CW sending."""
import pytest

from hamlet.config import ConfigError, parse_config
from hamlet.keyboard import MODES, load_profile
from hamlet.radios import radios_view

BASE = """
[station]
call = "W4ERJ"
grid = "EM93"
[[channel]]
key = "aprs"
name = "APRS"
kind = "aprs"
port = 0
call = "W4ERJ-10"
freq = "144.390"
audio = "plughw:CARD=x,DEV=0"
ptt = "/dev/ttyACM0 DTR"
[[channel]]
key = "cwsdr"
name = "CW 20 m (SDR monitor)"
kind = "keyboard"
port = 18
call = "W4ERJ"
freq = "14.0593 USB"
preset = "cw"
carrier = 700
host = "192.168.1.231"
api_port = 7364
{extra}
"""


def test_cw_is_fine_on_a_receive_only_monitor():
    cfg = parse_config(BASE.format(extra="receive_only = true"))
    ch = cfg.channel("cwsdr")
    assert ch.mode == "CW" and ch.receive_only and ch.carrier == 700


def test_cw_is_refused_on_a_mode_that_could_transmit():
    with pytest.raises(ConfigError, match="CW is listen-only"):
        parse_config(BASE.format(extra=""))


def test_fldigi_knows_cw():
    assert "CW" in load_profile("fldigi").modes["cw"]


def test_radios_page_doesnt_offer_cw_for_sending():
    assert MODES["cw"].rx_only
    view = radios_view(parse_config(BASE.format(extra="receive_only = true")))
    keys = [m["key"] for m in view["keyboard_modes"]]
    assert "cw" not in keys and "olivia-8-250" in keys
