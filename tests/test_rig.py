import asyncio

import pytest

from hamlet.config import parse_config
from hamlet.guard import Guard
from hamlet.rig import Rig, RigError


class FakeRigctld:
    """Speaks the plain rigctld protocol for the few commands HAMLET uses."""

    def __init__(self):
        self.freq, self.mode, self.ptt, self.power = 14_104_900, "PKTLSB", False, 0.2
        self.log = []

    async def start(self):
        self.server = await asyncio.start_server(self._client, "127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]

    async def stop(self):
        self.server.close()

    async def _client(self, r, w):
        while line := (await r.readline()).decode().strip():
            self.log.append(line)
            p = line.split()
            if p[0] == "f":
                out = [str(self.freq)]
            elif p[0] == "m":
                out = [self.mode, "500"]
            elif p[0] == "t":
                out = ["1" if self.ptt else "0"]
            elif p[0] == "l":
                out = [{"RFPOWER": str(self.power), "RFPOWER_METER_WATTS": "20.24", "SWR": "1.4", "ALC": "0.3"}.get(p[1], "0")]
            elif p[0] == "F":
                self.freq, out = int(p[1]), ["RPRT 0"]
            elif p[0] == "M":
                self.mode, out = p[1], ["RPRT 0"]
            elif p[0] == "L":
                self.power, out = float(p[2]), ["RPRT 0"]
            else:
                out = ["RPRT -1"]
            w.write(("\n".join(out) + "\n").encode())
            await w.drain()


@pytest.fixture
async def rigd():
    d = FakeRigctld()
    await d.start()
    yield d
    await d.stop()


async def test_reads_and_tunes(rigd):
    rig = Rig(port=rigd.port, max_watts=100)
    st = await rig.refresh()
    assert st["freq"] == 14_104_900 and st["mode"] == "PKTLSB" and st["ptt"] is False and st["power_set_w"] == 20
    assert abs(rig.actual_mhz() - 14.1049) < 1e-9
    st = await rig.tune(14_105_000, "PKTLSB")
    assert st["freq"] == 14_105_000 and "F 14105000" in rigd.log
    st = await rig.set_power(25)
    assert st["power_set_w"] == 25


async def test_meters_while_transmitting_and_last_tx_kept(rigd):
    rig = Rig(port=rigd.port)
    rigd.ptt = True
    st = await rig.refresh()
    assert st["watts"] == 20.24 and st["swr"] == 1.4 and st["last_tx"]["watts"] == 20.24
    rigd.ptt = False
    st = await rig.refresh()
    assert "watts" not in st and st["last_tx"]["swr"] == 1.4


async def test_refuses_to_tune_while_transmitting_or_out_of_range(rigd):
    rig = Rig(port=rigd.port)
    with pytest.raises(RigError):
        await rig.tune(1000)
    rigd.ptt = True
    with pytest.raises(RigError):
        await rig.tune(7_104_000)
    assert rigd.freq == 14_104_900


async def test_down_when_rigctld_absent():
    rig = Rig(port=1)
    task = asyncio.create_task(rig.run())
    await asyncio.sleep(0.3)
    task.cancel()
    assert rig.state["up"] is False and rig.actual_mhz() is None


CFG = '''[station]
call = "W4ERJ"
[rig]
channel = "net105"
max_watts = 100
[[channel]]
key = "net105"
kind = "packet"
port = 2
call = "W4ERJ-7"
modem = 300
freq = "14.105 LSB"
'''


def test_config_rig_section():
    cfg = parse_config(CFG)
    assert cfg.rig["channel"] == "net105" and cfg.rig.get("port", 4532) == 4532
    assert parse_config(CFG.replace('[rig]\nchannel = "net105"\nmax_watts = 100\n', "")).rig == {}


def test_guard_uses_actual_radio_frequency():
    ch = parse_config(CFG).channel("net105")
    g = Guard(now=lambda: 10_000.0)  # never attended
    g.actual_mhz = lambda c: 14.105
    assert g.check(ch, "beacon").allow
    g.actual_mhz = lambda c: 14.078  # someone tuned the radio to JS8 by hand
    d = g.check(ch, "beacon")
    assert not d.allow and "14.078" in d.rule
    assert g.check(ch, "reply").allow  # replies are still OK at <=500 Hz (§97.221(c))
    g.actual_mhz = lambda c: 14.1049  # 100 Hz off is the same channel
    assert g.check(ch, "beacon").allow
    g.actual_mhz = lambda c: 14.109  # inside the segment but not where the channel lives
    d = g.check(ch, "beacon")
    assert not d.allow and "not on" in d.rule


async def test_api_rig_tune(rigd, tmp_path):
    import httpx
    from hamlet.app import build
    from hamlet.web.api import create_app
    (tmp_path / "site.txt").write_text("=== root\nHi\n")
    cfg = parse_config(CFG.replace("max_watts = 100", f"max_watts = 100\nport = {rigd.port}"))
    h = build(cfg, tmp_path)
    app = create_app(h)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post("/api/rig", json={"hz": 14105000, "mode": "PKTLSB"})
        assert r.status_code == 200 and r.json()["freq"] == 14105000 and r.json()["presets"]
        assert (await c.post("/api/rig", json={"hz": 14105000, "mode": "BOGUS"})).status_code == 400
        assert (await c.post("/api/rig", json={"watts": 500})).status_code == 400
    assert h.station.guard.state() == "attended"  # touching the radio counts as the operator being present
