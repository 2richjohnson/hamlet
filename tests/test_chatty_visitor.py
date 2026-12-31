"""A chatty visitor on 300-baud HF packet (KB9PVH, Net 105, 2026-12-31 22:04-22:20Z).

The console tab was hidden for 90 s, HAMLET ended the chat ("stepped away"), and every line he kept typing got
"Eh? Choose a number" plus the WHOLE welcome (5 frames each). The menus piled up and the link died. Now:
an unknown line gets one short line; the same reply isn't sent twice within a minute; a hidden tab doesn't end a
live chat (only the full idle time does); typing in the chat window resumes the chat; hamlet.log has no NUL bytes.
"""
import asyncio

from test_incoming_connect import rig  # noqa: F401  (fixture)
from test_remote_packet import until


def welcome_count(screen: str) -> int:
    return screen.count("HAMLET de W4ERJ")


async def visitor(h, dw, call="KB9PVH"):
    assert await dw.connect(1, call, "W4ERJ-7")
    await until(lambda: call in h.station.sessions and "HAMLET de W4ERJ" in dw.screens[call])


async def test_unknown_text_gets_one_short_line_not_the_menu(rig):
    h, dw = rig
    await visitor(h, dw)
    before = len(dw.screens["KB9PVH"])
    await dw.send(1, "KB9PVH", "W4ERJ-7", "howdy rich....\r")
    await until(lambda: "Eh?" in dw.screens["KB9PVH"][before:])
    await asyncio.sleep(0.3)
    new = dw.screens["KB9PVH"][before:]
    assert "B Bye" not in new and welcome_count(dw.screens["KB9PVH"]) == 1
    assert "MSG" in new and "CHAT" in new and len(new) < 200


async def test_same_reply_is_not_stacked(rig):
    h, dw = rig
    await visitor(h, dw)
    before = len(dw.screens["KB9PVH"])
    for line in ("any terminal i run needs that", "to be useful", "or at least agw port stuff"):
        await dw.send(1, "KB9PVH", "W4ERJ-7", line + "\r")
    await asyncio.sleep(0.6)
    assert dw.screens["KB9PVH"][before:].count("Eh?") == 1


async def test_hidden_tab_does_not_end_a_live_chat(rig):
    h, dw = rig
    await visitor(h, dw)
    g = h.station.guard
    g.heartbeat(active=True)
    await h.station.chat_accept("KB9PVH")
    g._hb -= 200                                   # no heartbeats for 200 s (tab hidden); typed 0 s ago
    assert g.state() == "unattended"
    await asyncio.sleep(1.5)                        # the guard loop runs every second
    assert h.station.sessions["KB9PVH"].mode == "chat"
    assert "stepped away" not in dw.screens["KB9PVH"]
    g._activity -= g.idle_s + 5                     # the full idle time passes: now the chat ends
    await until(lambda: h.station.sessions["KB9PVH"].mode == "menu", timeout=4)
    assert "stepped away" in dw.screens["KB9PVH"]


async def test_typing_in_the_chat_window_resumes_the_chat(rig):
    h, dw = rig
    await visitor(h, dw)
    s = h.station.sessions["KB9PVH"]
    assert s.mode == "menu"
    await h.station.chat_say("KB9PVH", "sorry, I was away")
    assert s.mode == "chat"
    await until(lambda: "is back" in dw.screens["KB9PVH"] and "sorry, I was away" in dw.screens["KB9PVH"])
    before = len(dw.screens["KB9PVH"])
    await dw.send(1, "KB9PVH", "W4ERJ-7", "no worries\r")
    await asyncio.sleep(0.4)
    assert "Eh?" not in dw.screens["KB9PVH"][before:]   # his line is chat now, not a command


async def test_hamlet_log_lines_have_no_nul(rig, tmp_path):
    import logging
    from hamlet.cli import file_log
    h, dw = rig
    path = file_log(tmp_path)
    try:
        dw._send_nul = True
        await visitor(h, dw, "W6OAV")
        for hd in logging.getLogger().handlers:
            hd.flush()
        assert b"\0" not in path.read_bytes() and b"W6OAV" in path.read_bytes()
    finally:
        for hd in [x for x in logging.getLogger().handlers if getattr(x, "baseFilename", "") == str(path)]:
            logging.getLogger().removeHandler(hd)
            hd.close()
