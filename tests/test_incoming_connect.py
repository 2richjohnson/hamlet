"""Incoming packet connects get HAMLET's welcome (Net 105, 2026-12-31).

W6OAV and W3GJR-7 connected to W4ERJ-7; Direwolf accepted (UA) but HAMLET sent nothing. Real Direwolf 1.7
(server.c) says "*** CONNECTED To Station X" when the OTHER end started the link and "With Station X" when we did;
HAMLET (and its simulator) had it the other way round, so every incoming connect became a Terminal chat on the
sysop's console. Also: a station calling in while our Terminal is still calling it is a visitor, not our answer.
"""
import asyncio

import pytest

from hamlet.agw import AgwFrame
from hamlet.app import build
from hamlet.config import load_config
from hamlet.sim.fakedw import FakeDirewolf
from test_remote_packet import CFG, until


@pytest.fixture
async def rig(tmp_path):
    dw, mon = FakeDirewolf(), FakeDirewolf()
    await dw.start()
    await mon.start()
    (tmp_path / "hamlet.toml").write_text(CFG.format(kiss=dw.kiss_port, agw=dw.agw_port, rkiss=mon.kiss_port))
    (tmp_path / "site.txt").write_text("=== root\nW4ERJ hamlet\n")
    h = build(load_config(tmp_path / "hamlet.toml"), data_dir=tmp_path)
    await h.station.start()
    await until(lambda: h.station.agw_up if hasattr(h.station, "agw_up") else h.station.kiss_up, timeout=15)
    await asyncio.sleep(0.3)
    yield h, dw
    await h.station.stop()
    await dw.stop()
    await mon.stop()


def test_simulator_speaks_like_real_direwolf():
    import inspect
    from hamlet.sim import fakedw
    src = inspect.getsource(fakedw.FakeDirewolf.connect)        # a ham connecting in
    assert "CONNECTED To Station" in src


async def test_incoming_connect_gets_the_welcome(rig):
    h, dw = rig
    assert await dw.connect(1, "W6OAV", "W4ERJ-7")
    await until(lambda: "W6OAV" in h.station.sessions)
    assert "W6OAV" not in h.station.terms                       # a visitor, not the sysop's chat
    await until(lambda: "HAMLET de W4ERJ" in dw.screens["W6OAV"])


async def test_calling_in_while_we_call_them_is_a_visitor(rig):
    h, dw = rig
    h.station._pending_out.add((1, "W3GJR-7"))                 # our Terminal still calling (or a stale attempt)
    assert await dw.connect(1, "W3GJR-7", "W4ERJ-7")
    await until(lambda: "W3GJR-7" in h.station.sessions)
    assert "W3GJR-7" not in h.station.terms and (1, "W3GJR-7") not in h.station._pending_out


async def test_our_own_call_answered_is_a_terminal_link(rig):
    h, dw = rig
    dw.sim_nodes["N0HI-7"] = "N0HI-7 LinBPQ"
    await h.station.term_connect(1, "N0HI-7")
    await until(lambda: "N0HI-7" in h.station.terms)
    assert "N0HI-7" not in h.station.sessions


def test_station_decides_by_direwolf_wording():
    """Unit check of the rule without sockets: With = ours answered, To = they called in."""
    from hamlet.station import connect_is_ours
    assert connect_is_ours(b"*** CONNECTED With Station N0HI-7\r", pending=False) is True
    assert connect_is_ours(b"*** CONNECTED To Station W3GJR-7\r", pending=True) is False
    assert connect_is_ours(b"", pending=True) is True            # other AGW servers: fall back on our call list
    assert connect_is_ours(b"", pending=False) is False


async def test_terminal_refuses_a_mode_that_is_off(rig):
    h, dw = rig
    h.station.guard.inactive["pkt"] = "the radio is on VARA (Dashboard)"
    with pytest.raises(ValueError, match="Press Go"):
        await h.station.term_connect(1, "W3GJR-7")


async def test_connects_are_written_to_hamlet_log(rig, tmp_path):
    from hamlet.cli import file_log
    h, dw = rig
    path = file_log(tmp_path)
    await dw.connect(1, "W6OAV", "W4ERJ-7")
    await until(lambda: "W6OAV" in h.station.sessions)
    import logging
    for hd in logging.getLogger().handlers:
        hd.flush()
    try:
        assert "W4ERJ-7<->W6OAV (called in)" in path.read_text()
    finally:
        for hd in [x for x in logging.getLogger().handlers if getattr(x, "baseFilename", "") == str(path)]:
            logging.getLogger().removeHandler(hd)
            hd.close()
