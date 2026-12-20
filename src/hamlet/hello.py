"""HAMLET HELLO: hamlets announcing themselves and finding each other (docs/linking.md).

    probe   HAMLET HELLO? DE W4ERJ EM93 M=JS8,PSK31,VARA,PKT,APRS   "I'm here, who else is?"
    answer  HAMLET HELLO DE K4QRS EM84 M=JS8,APRS H=W4ERJ          "me, and I heard you"

One readable line in whatever mode the channel uses, with a short "how to visit" for humans after it. Probes are sent by
the operator from the console (attended), so another node's automatic answer is a reply to a station under local
control: allowed unattended when it's ≤ 500 Hz wide (§97.221(c)), which the compliance guard checks like any reply.
Unknown fields are ignored, so the line can grow later.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_CALL = r"[A-Z0-9]{1,3}[0-9][A-Z0-9]{0,3}[A-Z](?:-\d{1,2})?"
HELLO_RX = re.compile(
    rf"\bHAMLET HELLO(?P<q>\?)?(?:\s+DE\s+(?P<call>{_CALL}))?(?:\s+(?P<grid>[A-R]{{2}}\d{{2}}))?"
    r"(?:\s+M[=-](?P<modes>[A-Z0-9/,+]+))?(?:\s+H[=-](?P<heard>[A-Z0-9/,+-]+))?")
PRESET_CODE = {"psk31": "PSK31", "psk63": "PSK63", "olivia-8-250": "OLIVIA", "olivia-16-500": "OLIVIA",
               "rtty45": "RTTY", "mfsk16": "MFSK16", "thor16": "THOR16"}


@dataclass
class Hello:
    probe: bool
    call: str = ""          # from the text (DE ...), or filled in from the transport's sender
    grid: str = ""
    modes: list[str] = field(default_factory=list)
    heard: list[str] = field(default_factory=list)


def parse(text: str) -> Hello | None:
    m = HELLO_RX.search((text or "").upper())
    if not m:
        return None
    split = lambda s: [x for x in re.split(r"[,+]", s or "") if x]  # noqa: E731
    return Hello(bool(m["q"]), m["call"] or "", m["grid"] or "", split(m["modes"]), split(m["heard"]))


def complete_at(text: str) -> list[tuple[Hello, int]]:  # noqa: D401
    """HELLOs in a stream of typed text (fldigi), each with where it ends, only once the line is finished
    (something follows it), so a half-received probe isn't taken for a shorter one."""
    out = []
    up = text.upper()
    for m in HELLO_RX.finditer(up):
        h = parse(m.group(0))
        if h and m.end() < len(up) and m["call"]:
            out.append((h, m.end()))
    return out


def modes_code(cfg) -> list[str]:
    out: list[str] = []
    for c in cfg.channels:
        code = {"aprs": "APRS", "packet": "PKT", "js8": "JS8", "vara": "VARA"}.get(c.kind) or \
            (PRESET_CODE.get(c.preset, (c.preset or "KBD").upper()) if c.kind == "keyboard" else c.kind.upper())
        if code not in out:
            out.append(code)
    return out


def _line(cfg, call: str, probe: bool, heard: list[str] | None = None, js8: bool = False) -> str:
    """JS8 has no = , or : (its alphabet is A-Z 0-9 space . - + ? ! \\ /), and adds the sender itself: so on JS8 the
    line is `HAMLET HELLO? EM93 M-JS8+PSK31 H-W4ERJ`; elsewhere `HAMLET HELLO? DE W4ERJ EM93 M=JS8,PSK31 H=W4ERJ`."""
    grid = (cfg.grid or "")[:4].upper()
    eq, sep = ("-", "+") if js8 else ("=", ",")
    s = f"HAMLET HELLO{'?' if probe else ''}" + ("" if js8 else f" DE {call}") + (f" {grid}" if grid else "")
    s += f" M{eq}{sep.join(modes_code(cfg))}"
    return s + (f" H{eq}{sep.join(heard)}" if heard else "")


def probe_text(cfg, ch) -> str:
    """What the operator sends: the probe, then how a human visits, in this mode's words."""
    base = ch.call.split("-")[0]
    if ch.kind == "js8":  # JS8 adds our call as sender; keep it short (about a character a second)
        return f"{_line(cfg, ch.call, True, js8=True)} . TO VISIT SEND {base} MENU"
    if ch.kind == "keyboard":
        return f"CQ CQ {_line(cfg, ch.call, True)} -- HAMLET microsite on the air. To visit, send: {ch.call} DE YOURCALL MENU K"
    return f"{_line(cfg, ch.call, True)} . Visit: C {ch.call}"  # packet: a UI frame to HAMLET


def answer_text(cfg, ch, prober: str) -> str:
    return _line(cfg, ch.call, False, [prober], js8=ch.kind == "js8")


JS8_OK = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .-+?!/\\")


def js8_safe(text: str) -> str:
    """Text JS8 can actually send: `1=NEWS` -> `1-NEWS`, `HAMLET:` -> `HAMLET`, commas to spaces, the rest dropped."""
    t = text.upper().replace("=", "-").replace(",", " ").replace(":", " ").replace(";", " ").replace("&", "+")
    t = "".join(c for c in t if c in JS8_OK or c == "@")
    return " ".join(t.split())
