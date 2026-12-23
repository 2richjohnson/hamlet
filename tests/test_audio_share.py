from pathlib import Path

from hamlet.audio_share import BEGIN, END, asound_block, capture_channels, card_of, merge_asoundrc, monitor_device
from hamlet.config import parse_config
from hamlet.direwolf import direwolf_conf

CFG = '''[station]
call = "W4ERJ"
[system]
manage = "systemd-user"
[[channel]]
key = "aprs"
kind = "aprs"
port = 0
call = "W4ERJ-10"
audio = "plughw:CARD=AllInOneCable,DEV=0"
ptt = "CM108"
[[channel]]
key = "net105"
kind = "packet"
port = 2
call = "W4ERJ-7"
modem = 300
audio = "plughw:CARD=CODEC,DEV=0"
ptt = "RIG 2 localhost:4532"
'''


def test_card_of():
    assert card_of("plughw:CARD=CODEC,DEV=0") == ("CODEC", 0)
    assert card_of("plughw:CODEC,0") == ("CODEC", 0)
    assert card_of("hw:1,0") == ("1", 0)
    assert card_of("default") is None


def test_capture_channels_from_proc(tmp_path):
    (tmp_path / "CODEC").mkdir()
    (tmp_path / "CODEC/stream0").write_text("Playback:\n  Channels: 2\nCapture:\n  Status: Stop\n  Interface 2\n    Channels: 2\n")
    (tmp_path / "AIOC").mkdir()
    (tmp_path / "AIOC/stream0").write_text("Playback:\n    Channels: 1\nCapture:\n    Channels: 1\n")
    assert capture_channels("CODEC", tmp_path) == 2 and capture_channels("AIOC", tmp_path) == 1
    assert capture_channels("nope", tmp_path) == 1


def test_block_and_direwolf_use_shared_devices():
    cfg = parse_config(CFG)
    blk = asound_block(cfg, chans=lambda c: 2 if c == "CODEC" else 1)
    assert 'pcm.hamlet_net105_snoop' in blk and 'slave { pcm "hw:CODEC,0" rate 48000 channels 2' in blk
    assert 'playback.pcm "plug:hamlet_card_CODEC_out"' in blk and 'pcm "hw:AllInOneCable,0"' in blk
    dw, dw1 = direwolf_conf(cfg, 0), direwolf_conf(cfg, 1)  # managed, two radios: one Direwolf each
    assert "ADEVICE0 hamlet_aprs" in dw and "ADEVICE0 hamlet_net105" in dw1 and (dw + dw1).count("ARATE 48000") == 2
    assert monitor_device(cfg, cfg.channel("net105")) == "plug:hamlet_net105_snoop"
    unmanaged = parse_config(CFG.replace('manage = "systemd-user"', 'manage = ""'))
    assert "ADEVICE1 plughw:CODEC,0" in direwolf_conf(unmanaged) and monitor_device(unmanaged, unmanaged.channel("net105")) is None


def test_two_programs_on_one_card_share_one_dsnoop_and_one_dmix():
    """Direwolf and XARA on the FT-991A's card: one capture share and one playback mixer for the card,
    so both can listen and either can transmit (Direwolf keeps its output open)."""
    cfg = parse_config(CFG + '''
[[channel]]
key = "vara"
kind = "vara"
port = 12
freq = "14.105 USB"
audio = "plughw:CARD=CODEC,DEV=0"
''')
    blk = asound_block(cfg, chans=lambda c: 2)
    assert blk.count('pcm "hw:CODEC,0"') == 2  # one dsnoop + one dmix for the card, not one per channel
    assert "type dmix" in blk and "pcm.hamlet_card_CODEC_in" in blk and "pcm.hamlet_card_CODEC_out" in blk
    for key in ("net105", "vara"):
        assert f"pcm.hamlet_{key} {{" in blk and f"pcm.hamlet_{key}_snoop {{" in blk
    assert len({ln for ln in blk.splitlines() if "ipc_key" in ln}) == 4  # aprs in/out, CODEC in/out
    import zlib
    old_key = 4100 + zlib.crc32(b"net105") % 50000  # what the per-channel layout used for net105's dsnoop
    assert f"ipc_key {old_key}\n" in blk  # so programs still on the old layout keep sharing the card


def test_merge_keeps_user_content_and_replaces_old_block():
    user = "pcm.mine { type hw card 0 }\n"
    one = merge_asoundrc(user, BEGIN + "\nA\n" + END + "\n")
    assert one.startswith(user) and "\nA\n" in one
    two = merge_asoundrc(one + "\n# after\n", BEGIN + "\nB\n" + END + "\n")
    assert "\nA\n" not in two and "\nB\n" in two and two.startswith(user) and "# after" in two
    assert merge_asoundrc("", "X\n") == "X\n"


def test_ws_audio_streams_and_stops(tmp_path):
    import sys
    from fastapi.testclient import TestClient
    from hamlet.app import build
    from hamlet.web.api import create_app
    (tmp_path / "site.txt").write_text("=== root\nHi\n")
    h = build(parse_config(CFG), tmp_path)
    app = create_app(h)
    gen = "import sys,time\nwhile True:\n    sys.stdout.buffer.write(bytes(1024)); sys.stdout.flush(); time.sleep(0.01)"
    app.state.taps.cmd_for = lambda dev: [sys.executable, "-c", gen]
    with TestClient(app) as c:
        import concurrent.futures
        import contextlib
        # Starlette's test client sometimes cancels the server task when the client closes mid-stream and then
        # re-raises that cancellation on exit. A real client (checked on the Pi) disconnects cleanly.
        with contextlib.suppress(concurrent.futures.CancelledError):
            with c.websocket_connect("/ws/audio/net105") as ws:
                assert len(ws.receive_bytes()) == 1024
        import pytest
        from starlette.websockets import WebSocketDisconnect
        with pytest.raises(WebSocketDisconnect):  # unknown channel: refused
            with c.websocket_connect("/ws/audio/nope"):
                pass


async def test_tap_starts_on_first_viewer_and_stops_after_last():
    import asyncio
    import sys
    from hamlet.audiomon import AudioTap
    gen = "import sys,time\nwhile True:\n    sys.stdout.buffer.write(bytes(1024)); sys.stdout.flush(); time.sleep(0.01)"
    tap = AudioTap([sys.executable, "-c", gen])
    a, b = await tap.join(), await tap.join()
    assert len(await asyncio.wait_for(a.get(), 5)) == 1024 and len(await asyncio.wait_for(b.get(), 5)) == 1024
    proc = tap.proc
    await tap.leave(a)
    assert tap.proc is proc  # one viewer still watching
    await tap.leave(b)
    assert tap.proc is None
    await asyncio.wait_for(proc.wait(), 5)  # the capture process really ends


async def test_tap_reports_a_capture_that_fails():
    import asyncio
    from hamlet.audiomon import AudioTap
    tap = AudioTap(["sh", "-c", "echo 'audio open error: Device or resource busy' >&2; exit 1"])
    q = await tap.join()
    assert await asyncio.wait_for(q.get(), 5) is None and "busy" in tap.error
    await tap.leave(q)
