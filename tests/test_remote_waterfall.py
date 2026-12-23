"""Waterfall and 🔊 for a radio on another computer: its receive audio comes over the network (SDR monitor Pi).

A mode with `monitor = "tcp://host:port/name"` gets its waterfall audio from that stream (the monitor sends 8 kHz
16-bit mono after HAMLET sends the name and a newline) instead of from a sound card on this computer.
"""
import asyncio

from hamlet.audio_share import monitor_device
from hamlet.audiomon import AudioTaps, TcpTap
from hamlet.config import parse_config

TEXT = """
[station]
call = "W4ERJ"
[[channel]]
key = "js8sdr"
name = "JS8 20 m (SDR monitor)"
kind = "js8"
port = 12
driver = "jf8call"
url = "ws://192.168.1.220:2102"
receive_only = true
monitor = "tcp://192.168.1.220:8073/js8"
[[channel]]
key = "psksdr"
name = "PSK31 20 m (SDR monitor)"
kind = "keyboard"
port = 14
driver = "fldigi"
preset = "psk31"
host = "192.168.1.220"
api_port = 7362
receive_only = true
"""


def test_monitor_stream_is_the_waterfall_source(tmp_path):
    cfg = parse_config(TEXT, tmp_path / "hamlet.toml")
    assert cfg.channel("js8sdr").monitor == "tcp://192.168.1.220:8073/js8"
    assert monitor_device(cfg, cfg.channel("js8sdr")) == "tcp://192.168.1.220:8073/js8"
    assert monitor_device(cfg, cfg.channel("psksdr")) is None  # no stream named: no waterfall (as before)
    assert isinstance(AudioTaps().tap("js8sdr", "tcp://192.168.1.220:8073/js8"), TcpTap)


def test_tcp_tap_asks_for_its_receiver_and_forwards_audio():
    async def run():
        asked = []

        async def monitor(r, w):  # a stand-in for the monitor Pi
            asked.append((await r.readline()).decode().strip())
            for _ in range(4):
                w.write(b"\x01\x00" * 512)
                await w.drain()
                await asyncio.sleep(0.01)
            w.close()

        srv = await asyncio.start_server(monitor, "127.0.0.1", 0)
        port = srv.sockets[0].getsockname()[1]
        tap = TcpTap(f"tcp://127.0.0.1:{port}/psk")
        q = await tap.join()
        got = b""
        while True:
            d = await asyncio.wait_for(q.get(), 3)
            if d is None:
                break
            got += d
        await tap.leave(q)
        srv.close()
        return asked, len(got), tap.error

    asked, n, err = asyncio.run(run())
    assert asked == ["psk"] and n == 4096
    assert "monitor" in err  # the stream ended: say so in words the console shows
