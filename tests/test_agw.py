from hamlet.agw import AgwFrame, pack, AgwDecoder


def test_agw_round_trip_and_split_stream():
    f = AgwFrame(kind="D", port=1, call_from="W4ERJ-7", call_to="K4ABC", data=b"hello\r", pid=0xF0)
    wire = pack(f) + pack(AgwFrame(kind="d", port=1, call_from="K4ABC", call_to="W4ERJ-7"))
    assert len(pack(f)) == 36 + 6
    d = AgwDecoder()
    got = d.feed(wire[:10]) + d.feed(wire[10:50]) + d.feed(wire[50:])
    assert [(g.kind, g.port, g.call_from, g.call_to, g.data) for g in got] == [
        ("D", 1, "W4ERJ-7", "K4ABC", b"hello\r"), ("d", 1, "K4ABC", "W4ERJ-7", b"")]
