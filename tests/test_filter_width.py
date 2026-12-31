"""Filter width per mode, set by Go (Rich, 2026-12-31).

JS8 on 14.078 with the FT-991A's 3 kHz data filter let the FT4 band (14.080-14.083, often +20-30 dB) into the top of the
passband; preamp off and 2,000 Hz brought the 991A level with the SDR. Go used to put 3,000 back every time. Now each
mode has a filter width (Mode details), JS8's default is 2,000 Hz, and the rest keep what the radio mode had.
"""
import asyncio

import pytest

from hamlet.config import ConfigError, parse_config
from hamlet.onair import filter_width
from hamlet.radios import apply_edit, radios_view
from hamlet.rig import Rig
from test_onair import CFG, env
from test_rig import rigd  # noqa: F401  (fixture)


def test_defaults_and_override():
    cfg = parse_config(CFG)
    assert filter_width(cfg.channel("js8"), "PKTUSB") == 2000      # JS8: keep FT4 out
    assert filter_width(cfg.channel("net105"), "PKTLSB") == 1200   # the radio mode's width, as before
    assert filter_width(cfg.channel("fldigi"), "PKTUSB") == 3000   # PSK: click anywhere on the waterfall
    assert filter_width(cfg.channel("vara"), "PKTUSB") == 3000
    cfg2 = parse_config(CFG.replace('driver = "jf8call"', 'driver = "jf8call"\nwidth = 2400'))
    assert filter_width(cfg2.channel("js8"), "PKTUSB") == 2400


def test_width_is_checked():
    with pytest.raises(ConfigError, match="width"):
        parse_config(CFG.replace('driver = "jf8call"', 'driver = "jf8call"\nwidth = 50'))


async def test_rig_sends_the_width(rigd):
    rig = Rig(port=rigd.port, max_watts=100)
    rig.settle_s = 0
    await rig.tune(14_078_000, "PKTUSB", width=2000)
    assert "M PKTUSB 2000" in rigd.log
    await rig.tune(14_105_000, "PKTLSB")
    assert "M PKTLSB 1200" in rigd.log


def test_go_js8_uses_its_width(tmp_path):
    h, oa, *_ = env(tmp_path)
    asyncio.run(oa.go("CODEC", "js8", 14.078, "USB"))
    assert h.rig.widths[-1] == 2000
    asyncio.run(oa.go("CODEC", "net105"))
    assert h.rig.widths[-1] == 1200


def test_mode_details_edit_the_width():
    from test_radios import TOML
    text = TOML.format(dw="/x") + '\n[[channel]]\nkey = "js8"\nname = "JS8"\nkind = "js8"\nport = 10\nfreq = "14.078 USB"\ndriver = "jf8call"\n'
    v = radios_view(parse_config(text))
    js8 = next(c for c in v["channels"] if c["key"] == "js8")
    assert js8["width"] == 0 and js8["width_default"] == 2000
    e = {"channels": [{"key": "js8", "width": 2400}]}
    assert parse_config(apply_edit(text, e)).channel("js8").width == 2400
    e = {"channels": [{"key": "js8", "width": 0}]}     # 0: back to the default
    assert parse_config(apply_edit(apply_edit(text, {"channels": [{"key": "js8", "width": 2400}]}), e)).channel("js8").width == 0
