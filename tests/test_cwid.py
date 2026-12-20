import asyncio
import struct

import pytest

from hamlet.cwid import RigctldPtt, cw_pcm, duration, elements, ptt_for, send_id


def test_morse_timing():
    assert elements("E") == [(True, 1)]
    assert elements("ET") == [(True, 1), (False, 3), (True, 3)]
    assert elements("E E") == [(True, 1), (False, 7), (True, 1)]
    # W4ERJ = .-- ....- . .-. .--- : 20 wpm, about 3.6 s
    assert 3 < duration("W4ERJ") < 4.5


def test_pcm_has_soft_edges_and_the_right_length():
    pcm = cw_pcm("E", wpm=20, rate=8000)
    s = struct.unpack(f"<{len(pcm) // 2}h", pcm)
    dit = int(8000 * 1.2 / 20)
    on = [i for i, v in enumerate(s) if v]
    assert on and abs((on[-1] - on[0]) - dit) < 10
    assert abs(s[on[0]]) < 300 and abs(s[on[-1]]) < 300  # ramps, no key clicks
    assert max(abs(v) for v in s) <= int(32767 * 0.3)


def test_ptt_from_channel_settings():
    p = ptt_for("RIG 2 localhost:4532")
    assert isinstance(p, RigctldPtt) and (p.host, p.port) == ("127.0.0.1", 4532)
    assert ptt_for("rigctld:10.0.0.5:4533").port == 4533
    assert ptt_for("/dev/ttyUSB0 RTS") is None and ptt_for("") is None


async def test_send_id_always_unkeys():
    calls = []

    class Ptt:
        async def key(self, on):
            calls.append(on)

    async def bad_play(dev, pcm):
        calls.append(("play", dev, len(pcm) > 0))
        raise OSError("device busy")

    with pytest.raises(OSError):
        await send_id("W4ERJ", "hamlet_vara", Ptt(), play=bad_play)
    assert calls == [True, ("play", "hamlet_vara", True), False]


async def test_rigctld_ptt_talks_the_protocol():
    got = []

    async def fake_rigctld(r, w):
        got.append((await r.readline()).decode().strip())
        w.write(b"RPRT 0\n")
        await w.drain()
        w.close()

    srv = await asyncio.start_server(fake_rigctld, "127.0.0.1", 0)
    port = srv.sockets[0].getsockname()[1]
    p = RigctldPtt("127.0.0.1", port)
    await p.key(True)
    await p.key(False)
    srv.close()
    assert got == ["T 1", "T 0"]
