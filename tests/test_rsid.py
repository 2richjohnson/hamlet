"""RSID on a listen-only Olivia (Rich, 2026-12-26: "put the RSID on now").

Olivia can't tell its own format (8/250, 8/500, 16/500...). With `rsid = true` on a receive-only keyboard channel,
fldigi listens for the RSID burst a sender puts in front of his transmission and switches to that format and audio
offset by itself. HAMLET lets it, shows what was detected, puts fldigi back if it jumped to another mode family
(a PSK31 RSID on the Olivia decoder), and goes home to the channel's own preset after a quiet spell. Never transmits.
"""
import pytest

from hamlet.config import ConfigError, parse_config
from test_keyboard_station import CFG, make
from test_station import until


def test_rsid_only_on_a_listen_only_channel():
    with pytest.raises(ConfigError, match="rsid"):
        parse_config(CFG.format(preset="olivia-8-250", url="http://x/", ptt="", extra="rsid = true"))
    ch = parse_config(CFG.format(preset="olivia-8-250", url="http://x/", ptt="",
                                 extra="rsid = true\nreceive_only = true")).channel("psk")
    assert ch.rsid


async def test_detection_is_on_only_when_asked(tmp_path):
    h, fake, rig = await make(tmp_path, preset="olivia-8-250", ptt=False, extra="receive_only = true")
    try:
        assert fake.rsid is False and fake.txid is False
    finally:
        await h.station.stop()
        fake.stop()
        await rig.stop()


@pytest.fixture
async def oli(tmp_path):
    h, fake, rig = await make(tmp_path, preset="olivia-8-250", ptt=False, extra="receive_only = true\nrsid = true")
    link = h.station.keyboards["psk"]
    link.rsid_poll_s = 0.05
    yield h, fake, link
    await h.station.stop()
    fake.stop()
    await rig.stop()


async def test_rsid_on_and_a_detected_format_is_shown(oli):
    h, fake, link = oli
    assert fake.rsid is True and fake.txid is False  # receive RSID on, transmit ID stays off
    fake.modem, fake.carrier = "OLIVIA-8-500", 1820  # what fldigi does on hearing an RSID burst
    await until(lambda: link.detected is not None)
    assert link.detected["modem"] == "OLIVIA-8-500" and link.detected["carrier"] == 1820
    ok, why = h.station.keyboard_ready(h.cfg.channel("psk"))
    assert "OLIVIA-8-500" in why and "RSID" in why
    assert fake.modem == "OLIVIA-8-500"  # left alone: same family
    assert any(r["kind"] == "rsid" for r in h.store.recent_log(10))


async def test_a_jump_to_another_mode_family_is_undone(oli):
    h, fake, link = oli
    fake.modem, fake.carrier = "BPSK31", 900
    await until(lambda: fake.modem.startswith("OLIVIA-8") and fake.carrier == 1500)
    assert link.detected is None


async def test_back_home_after_a_quiet_spell(oli):
    h, fake, link = oli
    link.rsid_home_s = 0.3
    fake.modem, fake.carrier = "OLIVIA-16-500", 2000
    await until(lambda: link.detected is not None)
    await until(lambda: link.detected is None and fake.carrier == 1500 and fake.modem != "OLIVIA-16-500", timeout=5)


def test_fldigi_settings_for_rsid():
    from hamlet.keyboard import merge_fldigi_defaults
    x = merge_fldigi_defaults("", "W4ERJ", rsid=True)
    assert "<RSIDWIDESEARCH>1</RSIDWIDESEARCH>" in x and "<DISABLE_RSID_WARNING_DIALOG_BOX>1<" in x
    assert "<TRANSMITRSID>0</TRANSMITRSID>" in x
    assert "<RSIDWIDESEARCH>0</RSIDWIDESEARCH>" in merge_fldigi_defaults("", "W4ERJ")
