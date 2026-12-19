"""The sim scenery goes through the real path: fake Direwolf -> KISS -> Station -> heard map."""
import asyncio

from hamlet.aprs_pos import parse_position
from hamlet.sim.scenery import _mic_e, scenery
from test_station import rig, until  # noqa: F401  (fixture reuse)


def test_mic_e_encoder_round_trips():
    dest, info = _mic_e(33.89, -81.69)
    p = parse_position("K4ABC-9", dest, info)
    assert abs(p.lat - 33.89) < 0.001 and abs(p.lon + 81.69) < 0.001 and p.code == ">"


async def test_scenery_lands_on_the_map(rig):
    h, dw = rig
    for port, src, dst, info, path, pid, ctl in scenery(h.cfg):
        await dw.rx_raw(port, src, dst, info, path, pid=pid, control=ctl)
    await until(lambda: len(h.heard.snapshot(6)["stations"]) >= 10)
    snap = {s["call"]: s for s in h.heard.snapshot(6)["stations"]}
    assert snap["N4DGI-2"]["type"] == "digi" and snap["N4DGI-2"]["direct"]
    assert snap["K4ABC-9"]["via"] == "N4DGI-2" and snap["K4ABC-9"]["lat"]
    assert snap["N4NOD-7"]["type"] == "node" and snap["N4NOD-7"]["pos_source"] == "samecall"
    assert snap["W4CAE-7"]["via"] == "N4NOD-7" and not snap["W4CAE-7"]["direct"]
    assert snap["KN4RMS-10"]["type"] == "winlink"
    assert snap["KD4HOM"]["type"] == "station"  # APRS home station; also seen doing packet
    assert snap["W4XYZ-10"]["type"] == "hamlet"
