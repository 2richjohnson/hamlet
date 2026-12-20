from hamlet.ax25 import Frame, encode, decode
from hamlet.kiss import kiss_wrap, KissDecoder, FEND
from hamlet import aprs


def test_ax25_round_trip_with_path():
    f = Frame(src="W4ERJ-10", dst="APHMLT", path=["WIDE2-1"], info=b":N0CALL   :hello{1")
    g = decode(encode(f))
    assert (g.src, g.dst, g.path, g.info) == ("W4ERJ-10", "APHMLT", ["WIDE2-1"], b":N0CALL   :hello{1")


def test_ax25_marks_last_address():
    raw = encode(Frame(src="W4ERJ", dst="APHMLT"))
    assert raw[13] & 1 == 1 and raw[6] & 1 == 0


def test_ax25_decode_shows_used_digipeater():
    raw = bytearray(encode(Frame(src="K4ABC", dst="APRS", path=["W4DIG-2"], info=b">hi")))
    raw[20] |= 0x80  # H bit set by the digi
    assert decode(bytes(raw)).path == ["W4DIG-2*"]


def test_kiss_escapes_and_decodes_split_stream():
    payload = bytes([1, 0xC0, 2, 0xDB, 3])
    wire = kiss_wrap(payload, port=1)
    assert wire[0] == FEND and wire[-1] == FEND and 0xC0 not in wire[1:-1]
    d = KissDecoder()
    out = d.feed(wire[:4]) + d.feed(wire[4:])
    assert out == [(1, payload)]


def test_parse_aprs_message_with_id():
    m = aprs.parse_message("W4ERJ-10", b":W4ERJ-10 :? {42")
    assert (m.to, m.text, m.msgid) == ("W4ERJ-10", "?", "42")


def test_parse_reply_ack_style_id():
    m = aprs.parse_message("W4ERJ-10", b":W4ERJ-10 :1{AB}CD")
    assert (m.text, m.msgid) == ("1", "AB")


def test_parse_ack():
    m = aprs.parse_message("W4ERJ-10", b":W4ERJ-10 :ack42")
    assert m.is_ack and m.msgid == "42"


def test_non_message_returns_none():
    assert aprs.parse_message("W4ERJ-10", b"!3339.00N/08145.00W-") is None


def test_build_message_pads_addressee():
    assert aprs.build_message("K4ABC", "hi", "7") == b":K4ABC    :hi{7"
    assert aprs.build_ack("K4ABC", "42") == b":K4ABC    :ack42"


def test_chunk_splits_on_words_and_numbers_parts():
    text = "word " * 40
    parts = aprs.chunk(text.strip())
    assert all(len(p) <= 67 for p in parts)
    assert parts[0].endswith("(1/%d)" % len(parts))
    assert " ".join(p.rsplit(" (", 1)[0] for p in parts).split() == text.split()


def test_short_text_is_one_unnumbered_chunk():
    assert aprs.chunk("1=News 2=WX") == ["1=News 2=WX"]



def test_yaesu_trailing_cr_is_not_part_of_the_msgid():
    """Yaesu (FT1D, FT5D...) end messages and acks with CR: ack816\\r must match 816, 1{02\\r is id 02."""
    a = aprs.parse_message("W4ERJ", b":W4ERJ-10 :ack816\r")
    assert a.is_ack and a.msgid == "816"
    m = aprs.parse_message("W4ERJ", b":W4ERJ-10 :1{02\r")
    assert (m.text, m.msgid) == ("1", "02")
    m = aprs.parse_message("W4ERJ", b":W4ERJ-10 :NEWS\r\n")
    assert (m.text, m.msgid) == ("NEWS", None)
    assert aprs.build_ack("W4ERJ", m.msgid or "02") == b":W4ERJ    :ack02"
