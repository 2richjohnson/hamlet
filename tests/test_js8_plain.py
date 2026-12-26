"""Standard JS8Call queries and answers go out without JF8Call's checksum, so "K1ABC SNR?" stays one 15 s frame.

Real JF8Call appends a 3-character CRC to every directed tx.send except ACK; a tx.send with a "submode" field skips
that. Free text keeps the checksum (it protects longer messages between JF8Call stations)."""
import pytest

from hamlet.station import js8_standard
from test_js8_autoreply import jf8, until  # noqa: F401  (fixture)


@pytest.mark.parametrize("text,std", [("SNR?", True), ("snr?", True), ("SNR -18", True), ("GRID EM93", True),
                                      ("INFO?", True), ("HEARING?", True), ("STATUS?", True), ("ACK", True),
                                      ("TNX FOR THE CALL", False), ("SNRX", False), ("", False),
                                      ("HAMLET MICROSITE ON THE AIR", False)])
def test_standard_js8_words(text, std):
    assert js8_standard(text) is std


async def test_snr_query_goes_without_checksum(jf8):  # noqa: F811
    h, fake = jf8
    ch = h.cfg.channel("js8")
    h.station.guard.state = lambda: "attended"
    assert h.station._js8_send(ch, "KF7MIX", "SNR?", kind="sysop")
    assert h.station._js8_send(ch, "KF7MIX", "TNX FOR THE CALL", kind="sysop")
    await until(lambda: len(fake.sent_text()) == 2)
    assert fake.sent_on_air() == ["KF7MIX SNR?", "KF7MIX TNX FOR THE CALL CRC"]
    sends = [m for m in fake.cmds if m.get("cmd") == "tx.send"]
    assert sends[0]["data"].get("submode") == "current" and "submode" not in sends[1]["data"]
