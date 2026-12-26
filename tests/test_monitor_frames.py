"""Monitor labels for connected-mode frames, our own frames heard on the SDR, and the Terminal's kept screen."""
import dataclasses

from hamlet.ax25 import Frame, decode, encode, frame_label

from test_station import rig, until  # noqa: F401  (fixture)


def test_frame_labels_mod8():
    assert frame_label(0x03) == ""                       # UI
    assert frame_label(0x3F, True) == "SABM connect"     # SABM with P
    assert frame_label(0x73, False) == "UA ok"           # UA with F
    assert frame_label(0x53) == "DISC disconnect"
    assert frame_label(0x1F) == "DM not connected"
    assert frame_label(0x00) == "text #0"                # I, N(S)=0 N(R)=0
    assert frame_label(0x22) == "text #1"                # I, N(S)=1 N(R)=1
    assert frame_label(0x21) == "RR ack, wants #1"       # RR N(R)=1
    assert frame_label(0x51, True) == "RR ack, wants #2 · poll"
    assert frame_label(0x51, False) == "RR ack, wants #2 · final"
    assert frame_label(0x29) == "REJ resend from #1"


def test_decode_reads_command_or_response():
    raw = bytearray(encode(Frame(src="W4ERJ-7", dst="KE0GB-1", path=[], info=b"", pid=None, control=0x51)))
    assert decode(bytes(raw)).cmd is True                # encode() marks frames as commands (dst C bit)
    raw[6] &= 0x7F
    raw[13] |= 0x80                                      # flip to a response
    assert decode(bytes(raw)).cmd is False


async def test_terminal_screen_is_kept(rig):  # noqa: F811
    h, dw = rig
    await h.station.term_connect(1, "K4NOD-7")
    await until(lambda: "K4NOD-7" in h.station.terms)
    await h.station.term_send("K4NOD-7", "?")
    texts = [e.get("text", "") for e in h.station.term_log]
    assert any("CONNECTED to K4NOD-7" in t for t in texts) and "?\n" in texts


async def test_own_frames_heard_on_sdr_show_as_tx(rig):  # noqa: F811
    h, dw = rig
    st = h.station
    sdr = dataclasses.replace(st.cfg.channels[-1], key="pktsdr", receive_only=True)
    st._monitor("rx", sdr, Frame(src="W4ERJ-7", dst="KE0GB-1", path=[], info=b"?\r", pid=0xF0, control=0x00))
    e = [x for x in h.bus.history if x["type"] == "monitor"][-1]
    assert e["dir"] == "tx" and e["heard_on"] == "SDR" and e["frame"] == "text #0"
    st._monitor("rx", sdr, Frame(src="KE0GB-1", dst="W4ERJ-7", path=[], info=b"", pid=None, control=0x73, cmd=False))
    e = [x for x in h.bus.history if x["type"] == "monitor"][-1]
    assert e["dir"] == "rx" and "heard_on" not in e and e["frame"] == "UA ok"


def test_hf_packet_frack_is_patient():
    import inspect
    import hamlet.direwolf as d
    assert '"FRACK 12"' in inspect.getsource(d)
