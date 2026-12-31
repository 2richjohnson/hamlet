"""One mode per radio, Direwolf included (Rich, 2026-12-31).

JF8Call decoded nothing for 85 minutes while the FT-991A's packet Direwolf shared its sound card, and decoded again as
soon as that Direwolf was stopped. Go already stops fldigi/XARA/JF8Call for the modes a radio isn't on; now a radio's
own Direwolf stops too while the radio is on a non-packet mode, and starts again on Go to packet. A Direwolf that
also serves another radio (one Direwolf for everything) is left alone.
"""
import asyncio

from hamlet.config import parse_config
from hamlet.onair import OnAir, Programs, dw_unit_of
from test_onair import CFG, env


def test_the_radios_own_direwolf():
    cfg = parse_config(CFG)
    from hamlet.onair import radios
    rs = {r.key: r for r in radios(cfg)}
    assert dw_unit_of(cfg, rs["CODEC"]) == "direwolf-1"
    assert dw_unit_of(cfg, rs["AllInOneCable"]) == "direwolf"


def test_shared_direwolf_is_not_the_radios_own():
    # both radios on one Direwolf (one sound card listed for both): stopping it would take the other radio down
    cfg = parse_config(CFG.replace('manage = "systemd-user"', 'manage = "systemd-user"\ndirewolf_per_radio = false'))
    from hamlet.onair import radios
    assert len(cfg.dw_instances()) == 1
    assert all(dw_unit_of(cfg, r) is None for r in radios(cfg))


def test_go_js8_stops_the_991s_direwolf_and_packet_starts_it(tmp_path):
    h, oa, cmds, *_ = env(tmp_path)
    r = asyncio.run(oa.go("CODEC", "js8", 14.078, "USB"))
    assert "stop direwolf-1" in cmds and "direwolf-1" in r["stopped"]
    assert cmds.index("stop direwolf-1") < cmds.index("start jf8call")  # the card is free before JF8Call starts
    assert "stop direwolf" not in cmds                                   # the UV-K6's APRS carries on
    cmds.clear()
    asyncio.run(oa.go("CODEC", "net105"))
    assert "start direwolf-1" in cmds and "stop jf8call" in cmds
    assert cmds.index("stop jf8call") < cmds.index("start direwolf-1")


def test_restore_puts_the_radio_back_the_same_way(tmp_path):
    h, oa, *_ = env(tmp_path)
    asyncio.run(oa.go("CODEC", "js8", 14.078, "USB"))
    h2, oa2, cmds2, *_ = env(tmp_path)
    asyncio.run(oa2.restore())
    assert "stop direwolf-1" in cmds2 and "start jf8call" in cmds2


def test_a_direwolf_stopped_on_purpose_is_not_trouble(tmp_path):
    from hamlet.app import build
    from hamlet.config import load_config
    from test_station import CFG as SCFG, SITE
    (tmp_path / "hamlet.toml").write_text(SCFG.format(kiss=1, agw=2))
    (tmp_path / "site.txt").write_text(SITE)
    h = build(load_config(tmp_path / "hamlet.toml"), data_dir=tmp_path)
    keys = [c.key for c in h.cfg.channels if c.uses_direwolf]
    assert set(h.station.dw_down()) == set(keys)           # nothing connected: all down
    h.station.guard.inactive = {keys[0]: "FT-991A is on JS8 14.078 (Dashboard)"}
    assert keys[0] not in h.station.dw_down()               # off on purpose: not an alarm
