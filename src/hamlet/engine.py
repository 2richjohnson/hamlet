"""The HAMLET baseline command interpreter. Transport-agnostic: text in, text out.

Baseline commands (the protocol's required core, human-typable on any mode):
    ?  / H / HELP      root page (help)
    <key>               follow a numbered choice on the current page
    0                   back to the main menu
    MSG [call] <text>   leave a message (no call = for the sysop)
    R                   read your next waiting message
    QRV [text]          set your presence / list who's QRV
    WHERE <call>        last heard + QRV for a station
    CALL <call>         ask the hamlet to reach someone now (calls.py); else offers to take a message
    CAPS                profiles this hamlet speaks
    CHAT                page the sysop (connected modes)
    B / BYE             end the session
Unknown input is never an error for a first-timer: they just get the summary page.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from .site import Site
from .store import Store, base_call

CALL_RE = re.compile(r"^[A-Z0-9]{1,3}[0-9][A-Z]{1,4}(-[0-9]{1,2})?$")
SESSION_IDLE = 30 * 60
CAPS = "HAMLET/0 core/0 site/0 mail/0 dir:qrv/0"


def is_call(tok: str) -> bool:
    return bool(CALL_RE.match(tok.upper()))


def hhmmz(ts: float) -> str:
    return time.strftime("%m/%d %H%MZ", time.gmtime(ts))


@dataclass
class Reply:
    text: str
    events: list[tuple[str, str]] = field(default_factory=list)
    bye: bool = False


@dataclass
class Session:
    page: str = "root"
    seen: float = 0.0


class Engine:
    def __init__(self, call: str, site: Site, store: Store, now=time.time):
        self.call = call.upper()
        self.site = site
        self.store = store
        self.now = now
        self.sessions: dict[tuple[str, str], Session] = {}
        self.calls = None  # calls.CallDesk, set by the station (CALL <call>)

    # ------------------------------------------------------------------
    def is_me(self, call: str) -> bool:
        return base_call(call) == base_call(self.call)

    def render(self, page: str, tier: str) -> str:
        if tier == "cw":
            return self.site.cw(page)
        if tier == "menu":
            return self.site.menu(page)
        return self.site.card(page)

    def end(self, who: str, channel: str) -> None:
        self.sessions.pop((who.upper(), channel), None)

    def handle(self, who: str, text: str, tier: str = "aprs", channel: str = "aprs") -> Reply:
        who = who.upper()
        self.store.saw(who, channel)
        key = (who, channel)
        s = self.sessions.get(key)
        if s is None or self.now() - s.seen > SESSION_IDLE:
            s = self.sessions[key] = Session()
        s.seen = self.now()

        raw = " ".join(text.strip().split())
        cmd, _, rest = raw.partition(" ")
        up = cmd.upper()

        if self.calls is not None:  # a pending CALL: the target's Y/N/SKED, or the caller's "Leave a message? Y/N"
            got = self.calls.intercept(who, raw, channel)
            if got is not None:
                return Reply(got[0], events=got[1])
        if up == "CALL":
            return Reply(self.calls.request(who, rest, channel) if self.calls is not None else "CALL isn't available here.")

        if up in ("?", "H", "HELP", "M", "MENU"):
            s.page = "root"
            return Reply(self.render("root", tier))
        if up == "0":
            s.page = "root"
            return Reply(self.render("root", tier))
        if up in ("B", "BYE", "73"):
            self.end(who, channel)
            return Reply("73 de " + self.call, bye=True)
        if up == "MSG":
            return self._msg(who, rest, channel)
        if up == "R":
            return self._read(who)
        if up == "QRV":
            return self._qrv(who, rest)
        if up == "WHERE":
            return self._where(rest)
        if up == "CAPS":
            return Reply(CAPS)
        if up == "CHAT":
            return Reply(f"Paging {self.call}. Stand by...", events=[("page", who)])

        links = self.site.page(s.page).links
        if up in links and not rest:
            s.page = links[up][0]
            return Reply(self.render(s.page, tier))
        if tier == "menu" and raw:  # one short line: at 300 baud the whole menu again costs ~40 s (KB9PVH, 2026-12-31)
            nums = sorted(k for k in links if k.isdigit())
            pick = (f"{nums[0]}-{nums[-1]} to read, " if len(nums) > 1 else f"{nums[0]} to read, " if nums else "")
            return Reply(f"Eh? {pick}MSG <text> leaves {self.call} a message, CHAT pages {self.call}, ? menu, B bye.")
        return Reply(self.render(s.page, tier))

    # ------------------------------------------------------------------
    def _msg(self, who: str, rest: str, via: str) -> Reply:
        first, _, body = rest.partition(" ")
        if first and is_call(first) and body:
            to, text = first.upper(), body
        elif first and is_call(first):
            return Reply("MSG <call> <text>")
        else:
            to, text = self.call, rest
        if not text:
            return Reply("MSG <call> <text>  (no call = to " + self.call + ")")
        self.store.add_message(who, to, text, via)
        if self.is_me(to):
            return Reply(f"Stored for {self.call}. Tnx!", events=[("inbox", who)])
        return Reply(f"Stored for {base_call(to)} at {self.call}.", events=[("mail", base_call(to))])

    def _read(self, who: str) -> Reply:
        msg, left = self.store.next_unread(who)
        if not msg:
            return Reply("No messages.")
        self.store.mark_read(msg["id"])
        more = f" ({left} more, R)" if left else ""
        return Reply(f"{msg['frm']} {hhmmz(msg['ts'])}: {msg['text']}{more}")

    def _qrv(self, who: str, rest: str) -> Reply:
        if rest:
            self.store.set_qrv(who, rest)
            return Reply(f"QRV set: {rest}")
        rows = self.store.qrv_list(5)
        if not rows:
            return Reply("Nobody QRV yet. QRV <where/when>")
        return Reply("; ".join(f"{r['call']} {r['text']}" for r in rows))

    def _where(self, rest: str) -> Reply:
        call = rest.split(" ")[0].upper() if rest else ""
        if not call:
            return Reply("WHERE <call>")
        h, q = self.store.last_heard(call), self.store.get_qrv(call)
        if not h and not q:
            return Reply(f"{call} not heard here.")
        parts = [call]
        if q:
            parts.append(f"QRV {q['text']} ({hhmmz(q['ts'])})")
        if h:
            parts.append(f"heard {h['channel']} {hhmmz(h['ts'])}")
        return Reply(" ".join(parts))
