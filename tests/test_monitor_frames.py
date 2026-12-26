"""Monitor labels for connected-mode frames, the sysop's own sent frames, and the Terminal's kept screen."""
from hamlet.agw import AgwFrame
from hamlet.ax25 import agw_monitor_text, frame_label


from test_station import rig, until  # noqa: F401  (fixture)


def test_frame_labels_mod8():
    assert frame_label(0x03) == ""                       # UI
    assert frame_label(0x3F) == "SABM connect"           # SABM with P
    assert frame_label(0x73) == "UA ok"                  # UA with F
    assert frame_label(0x53) == "DISC disconnect"
    assert frame_label(0x1F) == "DM not connected"
    assert frame_label(0x00) == "text #0"                # I, N(S)=0 N(R)=0
    assert frame_label(0x22) == "text #1"                # I, N(S)=1 N(R)=1
    assert frame_label(0x21) == "RR ack, wants #1"       # RR N(R)=1
    assert frame_label(0x11) == "RR ack, wants #0 · poll"
    assert frame_label(0x29) == "REJ resend from #1"


def test_parse_direwolf_sent_frames():
    p = agw_monitor_text(" 1:Fm W4ERJ-7 To KE0GB-1 <I C S0 R0 pid=F0 Len=2 >[21:07:23]\r?\r")
    assert p == {"src": "W4ERJ-7", "dst": "KE0GB-1", "path": [], "frame": "text #0", "info": "?"}
    p = agw_monitor_text(" 1:Fm W4ERJ-7 To KE0GB-1 <RR C P R0 >[21:07:32]\r")
    assert p["frame"] == "RR ack, wants #0 · poll" and p["info"] == ""
    p = agw_monitor_text(" 1:Fm W4ERJ-7 To KE0GB-1 Via KB9PVH-7 <SABM P>[21:07:06]\r")
    assert p["frame"] == "SABM connect" and p["path"] == ["KB9PVH-7"]
    assert agw_monitor_text(" 1:Fm W4ERJ-7 To BEACON <UI pid=F0 Len=4 >[x]\rtest\r")["frame"] == ""
    assert agw_monitor_text("garbage") is None


async def test_sent_frames_show_in_monitor_and_terminal_is_kept(rig):  # noqa: F811
    h, dw = rig
    await h.station.term_connect(1, "K4NOD-7")
    await until(lambda: "K4NOD-7" in h.station.terms)
    await h.station.term_send("K4NOD-7", "?")
    h.station._on_agw(AgwFrame("T", 1, "W4ERJ-7", "K4NOD-7",
                               b" 2:Fm W4ERJ-7 To K4NOD-7 <I C S0 R0 pid=F0 Len=2 >[12:00:00]\r?\r"))
    sent = [e for e in h.bus.history if e["type"] == "monitor" and e["dir"] == "tx" and e.get("frame") == "text #0"]
    assert sent and sent[-1]["info"] == "?" and sent[-1]["dst"] == "K4NOD-7"
    texts = [e.get("text", "") for e in h.station.term_log]
    assert any("CONNECTED to K4NOD-7" in t for t in texts) and "?\n" in texts


def test_hf_packet_frack_is_patient():
    import inspect
    import hamlet.direwolf as d
    assert '"FRACK 12"' in inspect.getsource(d)
