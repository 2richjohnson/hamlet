"""Keyboard-mode channels (fldigi): HAMLET answers `W4ERJ DE <call> ... K` overs through the guard."""
import asyncio

import pytest

from hamlet.app import build
from hamlet.config import ConfigError, load_config, parse_config
from hamlet.guard import span
from hamlet.sim.fakefldigi import FakeFldigi

from test_station import SITE, until

CFG = """
[station]
call = "W4ERJ"
grid = "EM93"

[[channel]]
key = "psk"
name = "PSK31 40m (fldigi)"
kind = "keyboard"
preset = "{preset}"
port = 20
freq = "7.070 USB"
audio = "plughw:CARD=CODEC,DEV=0"
{ptt}
url = "{url}"
{extra}
"""


class FakeRigctld:
    def __init__(self):
        self.cmds = []

    async def start(self):
        self.srv = await asyncio.start_server(self._client, "127.0.0.1", 0)
        self.port = self.srv.sockets[0].getsockname()[1]

    async def _client(self, r, w):
        while line := await r.readline():
            self.cmds.append(line.decode().strip())
            w.write(b"RPRT 0\n")
            await w.drain()
        w.close()

    async def stop(self):
        self.srv.close()


async def make(tmp_path, preset="psk31", ptt=True, extra=""):
    fake, rig = FakeFldigi(), FakeRigctld()
    fake.start()
    await rig.start()
    (tmp_path / "hamlet.toml").write_text(CFG.format(
        preset=preset, url=fake.url, extra=extra,
        ptt=f'ptt = "RIG 2 127.0.0.1:{rig.port}"' if ptt else ""))
    (tmp_path / "site.txt").write_text(SITE)
    h = build(load_config(tmp_path / "hamlet.toml"), data_dir=tmp_path)
    await h.station.start()
    for link in h.station.keyboards.values():
        link.poll_s = 0.05
    await until(lambda: h.station.keyboards["psk"].up, timeout=10)
    return h, fake, rig


@pytest.fixture
async def kb(tmp_path):
    h, fake, rig = await make(tmp_path)
    yield h, fake, rig
    await h.station.stop()
    fake.stop()
    await rig.stop()


def test_config_presets_and_occupied_span():
    c = parse_config(CFG.format(preset="olivia-16-500", url="http://x/", ptt="", extra="carrier = 1000"))
    ch = c.channel("psk")
    assert (ch.driver, ch.api_port, ch.mode, ch.tier, ch.band) == ("fldigi", 7362, "Olivia 16/500", "aprs", "hf")
    lo, hi = span(ch, 7.070)
    assert round(lo, 6) == 7.07075 and round(hi, 6) == 7.07125
    with pytest.raises(ConfigError, match="preset"):
        parse_config(CFG.format(preset="ft8", url="http://x/", ptt="", extra=""))


async def test_a_keyboard_caller_gets_the_menu_with_the_radio_keyed(kb):
    h, fake, rig = kb
    fake.hear("cq cq W4ERJ DE K1ABC ? K ")
    await until(lambda: fake.sent, timeout=10)
    assert fake.sent[0].startswith("K1ABC DE W4ERJ\n") and fake.sent[0].endswith("K1ABC DE W4ERJ K")
    await until(lambda: rig.cmds == ["T 1", "T 0"])
    assert fake.modem == "BPSK31"


async def test_messages_left_by_keyboard_are_stored(kb):
    h, fake, rig = kb
    fake.hear("W4ERJ DE K1ABC MSG HELLO RICH FROM PSK K ")
    await until(lambda: fake.sent, timeout=10)
    assert any(m["frm"] == "K1ABC" and "HELLO RICH" in m["text"] for m in h.store.all_messages(10))


async def test_nothing_goes_out_with_the_radio_elsewhere(kb):
    h, fake, rig = kb
    h.station.guard.actual_mhz = lambda ch: 7.105  # parked on VARA
    fake.hear("W4ERJ DE K1ABC ? K ")
    await asyncio.sleep(1.0)
    assert fake.sent == [] and rig.cmds == []


async def test_without_a_ptt_hamlet_can_key_it_says_so(tmp_path):
    h, fake, rig = await make(tmp_path, ptt=False)
    try:
        fake.hear("W4ERJ DE K1ABC ? K ")
        await asyncio.sleep(1.0)
        assert fake.sent == []
        hist = [e for e in h.bus.history if e.get("type") == "error"]
        assert any("key this radio" in e.get("text", "") for e in hist)
    finally:
        await h.station.stop()
        fake.stop()
        await rig.stop()


async def test_receive_only_never_transmits(tmp_path):
    h, fake, rig = await make(tmp_path, extra="receive_only = true")
    try:
        fake.hear("W4ERJ DE K1ABC ? K ")
        await asyncio.sleep(1.0)
        assert fake.sent == [] and rig.cmds == []
        assert any(s["call"] == "K1ABC" for s in h.heard.snapshot()["stations"])
    finally:
        await h.station.stop()
        fake.stop()
        await rig.stop()


def test_fldigi_runs_invisibly_with_its_own_settings(tmp_path):
    from hamlet.keyboard import merge_fldigi_defaults
    from hamlet.radios import fldigi_unit
    from hamlet.supervisor import programs_for
    (tmp_path / "hamlet.toml").write_text(CFG.format(preset="psk31", url="", ptt="", extra="") +
                                          '\n[programs]\nfldigi = "/opt/fldigi"\n')
    cfg = load_config(tmp_path / "hamlet.toml")
    ch = cfg.channel("psk")
    unit = fldigi_unit(cfg, ch)
    assert "ExecStart=/usr/bin/xvfb-run -a /usr/bin/fldigi --config-dir" in unit
    assert str(tmp_path / "fldigi-psk") in unit and "--xmlrpc-server-port 7362" in unit
    prog = next(p for p in programs_for(cfg) if p.name == "fldigi-psk")
    assert "/opt/fldigi" in prog.cmd and "--config-dir" in prog.cmd
    defs = (tmp_path / "fldigi-psk" / "fldigi_def.xml").read_text()
    assert "<MYCALL>W4ERJ</MYCALL>" in defs and "<CONFIRMEXIT>0</CONFIRMEXIT>" in defs
    kept = merge_fldigi_defaults("<FLDIGI_DEFS>\n<MYCALL>N0CALL</MYCALL>\n<WFREFLEVEL>-10</WFREFLEVEL>\n</FLDIGI_DEFS>",
                                 "W4ERJ", "hamlet_psk")
    assert "<MYCALL>W4ERJ</MYCALL>" in kept and "<WFREFLEVEL>-10</WFREFLEVEL>" in kept
    assert "<PORTINDEVICE>hamlet_psk</PORTINDEVICE>" in kept and kept.count("<MYCALL>") == 1


def test_radios_page_adds_and_edits_a_fldigi_channel():
    from hamlet.radios import apply_edit, radios_view
    base = """[station]\ncall = "W4ERJ"\n"""
    text = apply_edit(base, {"add": [{"kind": "fldigi", "name": "PSK31 40m", "freq": "7.070 USB", "call": "W4ERJ",
                                       "audio": "plughw:CARD=CODEC,DEV=0", "ptt": "RIG 2 localhost:4532",
                                       "preset": "olivia-8-250"}]})
    cfg = parse_config(text)
    ch = cfg.channels[0]
    assert (ch.kind, ch.preset, ch.api_port, ch.driver) == ("keyboard", "olivia-8-250", 7362, "fldigi")
    view = radios_view(cfg)
    assert view["channels"][0]["preset"] == "olivia-8-250" and any(m["key"] == "psk31" for m in view["keyboard_modes"])
    text = apply_edit(text, {"channels": [{"key": ch.key, "preset": "psk31", "carrier": 1000}]})
    ch = parse_config(text).channels[0]
    assert (ch.preset, ch.carrier) == ("psk31", 1000)
    with pytest.raises(ConfigError):
        apply_edit(text, {"channels": [{"key": ch.key, "preset": "ft8"}]})



# Rich, 2026-12-25: Olivia callsigns showed in Operate but never on the map. Only overs to W4ERJ reached it.
def test_scanner_finds_who_is_transmitting():
    from hamlet.keyboard import HeardScanner
    sc = HeardScanner()
    got = sc.feed("N0AN N0AN N0AN pse kkk Chris de N0AN \r\n\r\nGot things fig") + sc.feed("ured out?\r\n btu Chris K5US de N0AN k\n")
    assert ("N0AN", "") in got and ("N0AN", "K5US") in got
    assert sc.feed("CQ CQ DE KD4AA") == [] and sc.feed("A KD4AAA K ") == [("KD4AAA", "")]  # split across reads


def test_scanner_needs_cw_calls_twice():
    from hamlet.keyboard import HeardScanner
    sc = HeardScanner(repeat=True)
    assert sc.feed(" DE T5EE ") == []          # CW noise: one sighting isn't enough
    assert sc.feed(" CQ DE W1AW W1AW K ") == [("W1AW", "")]


async def test_a_qso_between_others_is_put_on_the_map(tmp_path):
    h, fake, rig = await make(tmp_path, extra="receive_only = true")
    try:
        fake.hear("K5US DE N0AN Got things figured out? K5US DE N0AN K \n")
        await until(lambda: any(s["call"] == "N0AN" for s in h.heard.snapshot()["stations"]))
        assert h.store.last_heard("N0AN") is not None and fake.sent == []
    finally:
        await h.station.stop()
        fake.stop()
        await rig.stop()



# Rich, 2026-12-26: CW/PSK/Olivia decodes in Operate never showed in Monitor; CW "DEW2WJ" (run together) was missed.
def test_cw_de_run_into_the_call():
    from hamlet.keyboard import HeardScanner
    sc = HeardScanner(repeat=True)
    assert sc.feed("CQ CQ CQ DEW2WJ W 2WJ W 2WEW E GQ CQ CQ DEW2WJ W 2WJ CQ K ") == [("W2WJ", "")]
    assert HeardScanner().feed("hello dear k5abc said DEK5 ") == []  # not on the clean modes


def test_scanner_keeps_the_line_it_found():
    from hamlet.keyboard import HeardScanner
    sc = HeardScanner()
    sc.feed("ee t noise\nCQ CQ CQ de KD5CS KD5CS KD5CS pse k\n more noise ")
    assert "CQ CQ CQ de KD5CS" in sc.context["KD5CS"] and "noise" not in sc.context["KD5CS"]


async def test_others_qso_shows_in_monitor(tmp_path):
    h, fake, rig = await make(tmp_path, extra="receive_only = true")
    q = h.bus.subscribe()
    try:
        fake.hear("CQ CQ CQ de KD5CS KD5CS KD5CS pse k \n")
        await until(lambda: any(s["call"] == "KD5CS" for s in h.heard.snapshot()["stations"]))
        evs = []
        while not q.empty():
            evs.append(q.get_nowait())
        mon = [e for e in evs if e.get("type") == "monitor" and e.get("src") == "KD5CS"]
        assert mon and mon[0]["dir"] == "rx" and mon[0]["dst"] == "CQ" and "KD5CS" in mon[0]["info"]
    finally:
        await h.station.stop()
        fake.stop()
        await rig.stop()
