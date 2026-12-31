"""Decoded tab fixes (Rich, 2026-12-31: a day on Net 105 looked like 'no traffic').

1. Static that happens to pass Direwolf's checksum arrived as frames with junk callsigns (`,\\x1bk'`): ~660 a day on
   300 bd HF packet. AX.25 addresses are upper-case letters and digits only, so those frames are dropped at decode.
2. The 24 h / 3 day views stop at 5,000 lines and APRS fills most of them, so a quiet mode's lines fell off. The mode
   filter now asks the station for that mode's lines.
"""
import time

import pytest

from hamlet.ax25 import Frame, decode, encode
from hamlet.store import Store


def _junk(src: bytes) -> bytes:
    good = encode(Frame(src="KF5YSH", dst="K7SKI-7", path=[], info=b"hi"))
    return good[:7] + bytes(b << 1 for b in src.ljust(6, b" ")) + good[13:]


def test_good_frame_decodes():
    f = decode(encode(Frame(src="KF5YSH", dst="K7SKI-7", path=["WIDE2-1"], info=b"hi")))
    assert (f.src, f.dst, f.path) == ("KF5YSH", "K7SKI-7", ["WIDE2-1"])


def test_blank_destination_is_allowed():
    """Real ones seen on .68: VA2PGN-4's igate beacon and an APRS position, both with a blank destination."""
    good = encode(Frame(src="VA2PGN-4", dst="X", path=[], info=b"IGATE"))
    f = decode(b"\x40" * 6 + good[6:7] + good[7:])
    assert f.src == "VA2PGN-4" and f.dst == ""


@pytest.mark.parametrize("src", [b",\x1bk'", b"](W<!", b"ab1cd", b"A B", b"G]wx>9"])
def test_junk_callsign_is_refused(src):
    with pytest.raises(ValueError, match="callsign"):
        decode(_junk(src))


def test_station_drops_junk_frames(tmp_path):
    from hamlet.app import build
    from hamlet.config import load_config
    from test_station import CFG, SITE
    (tmp_path / "hamlet.toml").write_text(CFG.format(kiss=1, agw=2))
    (tmp_path / "site.txt").write_text(SITE)
    h = build(load_config(tmp_path / "hamlet.toml"), data_dir=tmp_path)
    q = h.bus.subscribe()
    port = h.cfg.channels[0].port
    h.station._on_kiss(port, _junk(b",\x1bk'"))
    assert h.station.junk_frames == 1
    h.station._on_kiss(port, encode(Frame(src="KF5YSH", dst="K7SKI-7", path=[], info=b"hi")))
    events = []
    while not q.empty():
        events.append(q.get_nowait())
    mons = [e for e in events if e["type"] == "monitor"]
    assert [e["src"] for e in mons] == ["KF5YSH"]


def test_history_for_one_mode_is_not_crowded_out(tmp_path):
    s = Store(tmp_path / "h.db")
    now = time.time()
    s.add_monitor([{"ts": now - 3600, "channel": "hf", "src": "KF5YSH", "dir": "rx", "info": "old packet"}])
    s.add_monitor([{"ts": now - 60 + i * 0.001, "channel": "aprs", "src": f"K4A{i % 10}", "dir": "rx", "info": "x"}
                   for i in range(50)])
    assert all(e["channel"] == "aprs" for e in s.monitor_since(now - 7200, limit=20))  # the old way: crowded out
    hf = s.monitor_since(now - 7200, limit=20, channel="hf")
    assert [e["info"] for e in hf] == ["old packet"]
