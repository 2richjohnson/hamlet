from hamlet.ax25 import Frame, encode, decode, _addr
from hamlet.aprs_pos import parse_position, grid_to_latlon, find_grid
from hamlet.netrom import parse_nodes


def test_uncompressed_position_with_symbol():
    p = parse_position("K4ABC", "APRS", b"!3349.80N/08148.00W-Home QTH")
    assert round(p.lat, 3) == 33.830 and round(p.lon, 3) == -81.8
    assert (p.table, p.code, p.comment) == ("/", "-", "Home QTH")


def test_timestamped_position():
    p = parse_position("K4ABC", "APRS", b"@092345z3349.80N/08148.00W_WX")
    assert p.code == "_" and round(p.lat, 2) == 33.83


def test_compressed_position_spec_example():
    p = parse_position("K4ABC", "APRS", b"=/5L!!<*e7>7P[")
    assert round(p.lat, 3) == 49.5 and round(p.lon, 3) == -72.75 and p.code == ">"


def test_mic_e_with_longitude_offset():
    # dest S32UPT: 33 25.04 N, +100 lon offset, West ; info lon 12+100=112 deg 07.74 min
    p = parse_position("K4ABC-9", "S32UPT", b"`(_fn\"Oj/")
    assert round(p.lat, 4) == round(33 + 25.04 / 60, 4)
    assert round(p.lon, 4) == round(-(112 + 7.74 / 60), 4)
    assert p.code == "j" and p.table == "/"


def test_non_position_returns_none():
    assert parse_position("K4ABC", "APRS", b":W4ERJ-10 :hi{1") is None


def test_grid_helpers():
    lat, lon = grid_to_latlon("EM93")
    assert (lat, lon) == (33.5, -81.0)
    assert find_grid("Network 105: W8NHF-7/N EN81 node") == "EN81"
    assert find_grid("no grid here 145.010") is None


def test_frame_decode_keeps_control_and_pid():
    raw = encode(Frame(src="N4NOD-7", dst="NODES", info=b"\xffJOHNST", pid=0xCF))
    f = decode(raw)
    assert f.pid == 0xCF and f.control == 0x03


def test_decode_supervisory_frame_has_no_info():
    raw = _addr("N4NOD-7", False, cbit=True) + _addr("K4ABC", True) + bytes([0x01])  # RR
    f = decode(raw)
    assert f.pid is None and f.info == b""


def test_netrom_nodes_broadcast():
    entry = _addr("W4CAE-7", False)[:7] + b"COLA  " + _addr("N4NOD-7", False)[:7] + bytes([192])
    n = parse_nodes(b"\xff" + b"JOHNST" + entry)
    assert n.alias == "JOHNST"
    assert n.routes == [("W4CAE-7", "COLA", "N4NOD-7", 192)]
