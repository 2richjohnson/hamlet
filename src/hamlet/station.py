"""The radio side: talks to Direwolf (KISS for UI/APRS/monitoring, AGW for connected sessions)."""
from __future__ import annotations

import asyncio
import collections
import contextlib
import json
import time
from dataclasses import dataclass, field
from typing import Callable

from . import aprs
from .agw import AgwDecoder, AgwFrame, pack
from .js8 import api_msg, parse_directed
from .ax25 import Frame, decode, encode
from .bus import Bus
from .config import Channel, Config
from .engine import Engine, Reply
from .kiss import KissDecoder, kiss_wrap
from .store import Store, base_call

TOCALL = "APZHLT"  # APZxxx = experimental software tocall
DEDUPE_S = 30 * 60
RATE_WINDOW_S = 10 * 60
RATE_MAX = 30  # replies per caller per window: loop/robot protection
NOTICE_EVERY_S = 6 * 3600


@dataclass
class OutMsg:
    channel: Channel
    dest: str
    text: str
    msgid: str
    tries: int = 0
    next_at: float = 0.0
    on_ack: Callable[[], None] | None = None
    on_fail: Callable[[], None] | None = None


@dataclass
class PktSession:
    port: int
    own: str
    channel: str
    mode: str = "menu"  # menu | chat
    buf: bytes = b""
    since: float = field(default_factory=time.time)


@dataclass
class TermSession:
    port: int
    own: str


def _txt(b: bytes) -> str:
    return b.decode("utf-8", "replace") if b else ""


class Station:
    def __init__(self, cfg: Config, engine: Engine, store: Store, bus: Bus, heard=None):
        self.cfg, self.engine, self.store, self.bus = cfg, engine, store, bus
        self.heard = heard
        self.kiss_up = self.agw_up = self.js8_up = False
        self._js8w: dict[str, asyncio.StreamWriter] = {}
        self._kw: asyncio.StreamWriter | None = None
        self._aw: asyncio.StreamWriter | None = None
        self._tasks: list[asyncio.Task] = []
        self.outbox: dict[str, collections.deque[OutMsg]] = {}
        self._seen: dict[tuple, float] = {}
        self._rate: dict[str, collections.deque] = {}
        self._notified: dict[str, float] = {}
        self._live_inflight: set[int] = set()
        self.sessions: dict[str, PktSession] = {}
        self.terms: dict[str, TermSession] = {}
        self._pending_out: set[tuple[int, str]] = set()
        self.pages: dict[str, float] = {}
        self._outstanding: dict[tuple[int, str], asyncio.Future] = {}
        self._msgid = int(time.time()) % 9000
        self._next_beacon: dict[str, float] = {}

    # ---------------------------------------------------------------- lifecycle
    async def start(self) -> None:
        now = time.time()
        for ch in self.cfg.channels:  # first beacon after a minute, like Direwolf's delay=1
            self._next_beacon[ch.key] = now + 60
        coros = [self._outbox_loop()]
        if any(c.kind in ("aprs", "packet") for c in self.cfg.channels):
            coros += [self._kiss_loop(), self._agw_loop(), self._beacon_loop()]
        coros += [self._js8_loop(c) for c in self.cfg.channels if c.kind == "js8"]
        self._tasks = [asyncio.create_task(c) for c in coros]

    async def stop(self) -> None:
        for t in self._tasks:
            t.cancel()
        for t in self._tasks:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await t
        for w in (self._kw, self._aw, *self._js8w.values()):
            if w:
                w.close()

    def status(self) -> dict:
        return {"kiss": self.kiss_up, "agw": self.agw_up, "js8": self.js8_up,
                "sessions": [{"call": c, "channel": s.channel, "mode": s.mode, "since": s.since}
                             for c, s in self.sessions.items()],
                "terms": list(self.terms), "pages": list(self.pages),
                "outbox": sum(len(q) for q in self.outbox.values())}

    # ---------------------------------------------------------------- KISS side
    async def _kiss_loop(self) -> None:
        while True:
            try:
                r, w = await asyncio.open_connection(self.cfg.tnc_host, self.cfg.kiss_port)
                self._kw, self.kiss_up = w, True
                self.bus.publish("link", link="kiss", up=True)
                dec = KissDecoder()
                while data := await r.read(4096):
                    for port, payload in dec.feed(data):
                        self._on_kiss(port, payload)
            except OSError:
                pass
            finally:
                if self.kiss_up:
                    self.bus.publish("link", link="kiss", up=False)
                self.kiss_up, self._kw = False, None
            await asyncio.sleep(3)

    def _send_ui(self, ch: Channel, dst: str, info: bytes, path: list[str] | None = None) -> bool:
        f = Frame(src=ch.call, dst=dst, path=ch.path if path is None else path, info=info)
        if not self._kw:
            self.bus.publish("error", text=f"TNC (KISS) not connected; dropped frame on {ch.key}")
            return False
        self._kw.write(kiss_wrap(encode(f), ch.port))
        self._monitor("tx", ch, f)
        return True

    def _monitor(self, d: str, ch: Channel | None, f: Frame) -> None:
        self.bus.publish("monitor", dir=d, channel=ch.key if ch else "?", src=f.src, dst=f.dst,
                         path=f.path, info=_txt(f.info))

    def _mine(self, call: str) -> bool:
        return any(call.rstrip("*").upper() == c.call for c in self.cfg.channels)

    def _on_kiss(self, port: int, payload: bytes) -> None:
        try:
            f = decode(payload)
        except ValueError:
            return
        ch = self.cfg.by_port(port)
        self._monitor("rx", ch, f)
        if ch is None or self._mine(f.src):
            return
        self.store.saw(f.src, ch.key)
        if self.heard is not None:
            try:
                self.heard.observe(ch.key, ch.band, f)
                self.bus.publish("heard", call=f.src, channel=ch.key)
            except Exception as e:  # never let a weird frame stop the station
                self.bus.publish("error", text=f"heard map: {e!r} on frame from {f.src}")
        if ch.kind != "aprs" or not f.is_ui:
            return
        m = aprs.parse_message(f.src, f.info)
        if m and m.to == ch.call:
            self._on_aprs(ch, m)
        elif not m:
            self._maybe_notify(ch, f.src)

    # ---------------------------------------------------------------- APRS messaging
    def _on_aprs(self, ch: Channel, m: aprs.Message) -> None:
        if m.is_ack or m.is_rej:
            self._acked(m.src, m.msgid)
            return
        if m.msgid:
            self._send_ui(ch, TOCALL, aprs.build_ack(m.src, m.msgid))
        now = time.time()
        self._seen = {k: t for k, t in self._seen.items() if now - t < DEDUPE_S}
        key = (m.src, m.msgid or "", m.text)
        window = DEDUPE_S if m.msgid else 60
        if key in self._seen and now - self._seen[key] < window:
            return
        self._seen[key] = now
        if not self._rate_ok(m.src, now):
            self.bus.publish("error", text=f"rate limit: ignoring {m.src}")
            return
        self.bus.publish("aprs_in", call=m.src, text=m.text, channel=ch.key)
        r = self.engine.handle(m.src, m.text, tier="aprs", channel=ch.key)
        for part in aprs.chunk(r.text):
            self.queue_aprs(ch, m.src, part)
        self._events(r, m.src, ch)

    def _rate_ok(self, call: str, now: float) -> bool:
        q = self._rate.setdefault(call, collections.deque())
        while q and now - q[0] > RATE_WINDOW_S:
            q.popleft()
        if len(q) >= RATE_MAX:
            return False
        q.append(now)
        return True

    def _new_msgid(self) -> str:
        self._msgid = self._msgid % 99999 + 1
        return str(self._msgid)

    def queue_aprs(self, ch: Channel, dest: str, text: str, on_ack=None, on_fail=None) -> OutMsg:
        m = OutMsg(ch, dest.upper(), text, self._new_msgid(), on_ack=on_ack, on_fail=on_fail)
        q = self.outbox.setdefault(m.dest, collections.deque())
        if not q:
            m.next_at = time.time()
        q.append(m)
        return m

    def _acked(self, src: str, msgid: str | None) -> None:
        q = self.outbox.get(src.upper())
        if not q or not msgid:
            return
        for m in list(q):
            if m.msgid == msgid:
                q.remove(m)
                self.bus.publish("aprs_acked", call=src, text=m.text)
                if m.on_ack:
                    m.on_ack()
                if q:
                    q[0].next_at = time.time() + 1.0
                return

    async def _outbox_loop(self) -> None:
        sched = self.cfg.retry_schedule
        while True:
            now = time.time()
            for dest, q in list(self.outbox.items()):
                if not q:
                    del self.outbox[dest]
                    continue
                m = q[0]
                if now < m.next_at:
                    continue
                if m.tries > len(sched):
                    q.popleft()
                    self.bus.publish("aprs_failed", call=dest, text=m.text)
                    if m.on_fail:
                        m.on_fail()
                    if q:
                        q[0].next_at = now
                    continue
                if self._send_ui(m.channel, TOCALL, aprs.build_message(dest, m.text, m.msgid)):
                    m.tries += 1
                m.next_at = now + sched[min(max(m.tries, 1), len(sched)) - 1]
            await asyncio.sleep(0.1)

    # ---------------------------------------------------------------- delivery
    def _events(self, r: Reply, who: str, ch: Channel) -> None:
        for kind, arg in r.events:
            if kind == "inbox":
                self.bus.publish("inbox", call=who, channel=ch.key)
            elif kind == "mail":
                self.try_live(arg)
            elif kind == "page":
                self.pages[who] = time.time()
                self.bus.publish("page", call=who, channel=ch.key)

    def _aprs_contact(self, call: str) -> tuple[Channel, str] | None:
        """Where (and as which SSID) was this station last heard on an APRS channel, recently?"""
        b = base_call(call)
        best = None
        for row in self.store.heard(500):
            if base_call(row["call"]) != b or time.time() - row["ts"] > self.cfg.live_window_min * 60:
                continue
            try:
                ch = self.cfg.channel(row["channel"])
            except KeyError:
                continue
            if ch.kind == "aprs" and (best is None or row["ts"] > best[2]):
                best = (ch, row["call"], row["ts"])
        return (best[0], best[1]) if best else None

    def try_live(self, call: str) -> bool:
        """Try live delivery of waiting mail over APRS; whatever isn't acked stays for pickup."""
        contact = self._aprs_contact(call)
        if not contact:
            self.bus.publish("held", call=base_call(call))
            return False
        ch, dest = contact
        for msg in reversed(self.store.inbox(call, unread_only=True)):
            if msg["id"] in self._live_inflight:
                continue
            self._live_inflight.add(msg["id"])
            parts = aprs.chunk(f"{msg['frm']}: {msg['text']}")

            def done(mid=msg["id"]):
                self.store.mark_read(mid, "live aprs")
                self._live_inflight.discard(mid)
                self.bus.publish("delivered", id=mid, call=dest)

            def failed(mid=msg["id"]):
                self._live_inflight.discard(mid)
                self.bus.publish("held", call=base_call(call))

            for i, p in enumerate(parts):
                last = i == len(parts) - 1
                self.queue_aprs(ch, dest, p, on_ack=done if last else None, on_fail=failed if last else None)
        return True

    def _maybe_notify(self, ch: Channel, src: str) -> None:
        b = base_call(src)
        if b == base_call(self.cfg.call) or not self.store.unread_count(b):
            return
        if time.time() - self._notified.get(b, 0) < NOTICE_EVERY_S:
            return
        self._notified[b] = time.time()
        self.try_live(b)

    async def send_message(self, to: str, text: str, route: str = "auto") -> str:
        to = to.upper()
        if route == "auto":
            if to in self.sessions:
                route = "pkt"
            elif self._aprs_contact(to):
                route = "aprs"
            else:
                route = "mail"
        if route == "js8":
            ch = next((c for c in self.cfg.channels if c.kind == "js8"), None)
            if not ch or not self._js8_send(ch, f"{to} {text}"):
                route = "mail"
                self.store.add_message(self.cfg.call, to, text, "console")
        elif route == "pkt" and to in self.sessions:
            s = self.sessions[to]
            self._agw_data(s.port, s.own, to, f"*** Msg from {self.cfg.call}: {text}")
        elif route == "aprs":
            ch = next(c for c in self.cfg.channels if c.kind == "aprs")
            dest = (self._aprs_contact(to) or (ch, to))[1]
            for p in aprs.chunk(text):
                self.queue_aprs(ch, dest, p)
        else:
            route = "mail"
            self.store.add_message(self.cfg.call, to, text, "console")
            self.try_live(to)
        self.bus.publish("sent", call=to, text=text, route=route)
        return route

    # ---------------------------------------------------------------- JS8Call as a modem
    async def _js8_loop(self, ch: Channel) -> None:
        while True:
            try:
                r, w = await asyncio.open_connection(ch.host, ch.api_port)
                self._js8w[ch.key], self.js8_up = w, True
                self.bus.publish("link", link="js8", up=True)
                while line := await r.readline():
                    try:
                        m = json.loads(line)
                    except ValueError:
                        continue
                    try:
                        self._on_js8(ch, m)
                    except Exception as e:  # a strange message must not kill the link
                        self.bus.publish("error", text=f"js8: {e!r}")
            except OSError:
                pass
            finally:
                if self.js8_up:
                    self.bus.publish("link", link="js8", up=False)
                self.js8_up = False
                self._js8w.pop(ch.key, None)
            await asyncio.sleep(5)

    def _js8_send(self, ch: Channel, text: str) -> bool:
        w = self._js8w.get(ch.key)
        if not w:
            self.bus.publish("error", text="JS8Call not connected")
            return False
        text = " ".join(text.upper().split())[:200]
        w.write(api_msg("TX.SEND_MESSAGE", text))
        self.bus.publish("monitor", dir="tx", channel=ch.key, src=ch.call, dst="JS8", path=[], info=text)
        return True

    def _on_js8(self, ch: Channel, m: dict) -> None:
        typ, p = m.get("type", ""), m.get("params") or {}
        if typ in ("RX.SPOT", "RX.ACTIVITY") and p.get("CALL"):
            if self.heard is not None:
                self.heard.observe_js8(ch.key, str(p["CALL"]).upper(), str(p.get("GRID", "")), p.get("SNR"))
                self.bus.publish("heard", call=p["CALL"], channel=ch.key)
            return
        if typ != "RX.DIRECTED":
            return
        d = parse_directed(p)
        self.bus.publish("monitor", dir="rx", channel=ch.key, src=d.frm, dst=d.to, path=[],
                         info=(d.cmd + " " + d.text).strip())
        if self.heard is not None and d.frm:
            self.heard.observe_js8(ch.key, d.frm, d.grid, d.snr, (d.cmd + " " + d.text).strip())
            self.bus.publish("heard", call=d.frm, channel=ch.key)
        if not d.frm or d.to.startswith("@") or base_call(d.to) != base_call(ch.call) or self._mine(d.frm):
            return
        self.store.saw(d.frm, ch.key)
        if d.cmd == "MSG":  # JS8's own MSG syntax; JS8Call ACKs it, so hamlet stores without replying
            body = d.text
            if body.startswith("TO:"):
                to, _, body = body[3:].partition(" ")
                body = f"{to} {body}"
            r = self.engine.handle(d.frm, f"MSG {body}", tier="aprs", channel=ch.key)
            self._events(r, d.frm, ch)
            self.bus.publish("aprs_in", call=d.frm, text="MSG " + d.text, channel=ch.key)
            return
        if d.cmd:  # SNR?, GRID?, HEARTBEAT, ACK...: JS8Call's own business
            return
        if not self._rate_ok(d.frm, time.time()):
            return
        # Part 97 §97.221(c): on 14.078 we only ever *reply* to a human-initiated directed query.
        r = self.engine.handle(d.frm, d.text, tier="aprs", channel=ch.key)
        self._js8_send(ch, f"{d.frm} {r.text}".replace("\n", " "))
        self._events(r, d.frm, ch)

    # ---------------------------------------------------------------- AGW side (connected mode)
    async def _agw_loop(self) -> None:
        while True:
            try:
                r, w = await asyncio.open_connection(self.cfg.tnc_host, self.cfg.agw_port)
                self._aw, self.agw_up = w, True
                for ch in self.cfg.channels:
                    if ch.kind == "packet":
                        self._agw(AgwFrame("X", ch.port, ch.call))
                self.bus.publish("link", link="agw", up=True)
                dec = AgwDecoder()
                while data := await r.read(4096):
                    for f in dec.feed(data):
                        self._on_agw(f)
            except OSError:
                pass
            finally:
                if self.agw_up:
                    self.bus.publish("link", link="agw", up=False)
                self.agw_up, self._aw = False, None
                self.sessions.clear()
                self.terms.clear()
            await asyncio.sleep(3)

    def _agw(self, f: AgwFrame) -> None:
        if self._aw:
            self._aw.write(pack(f))

    def _agw_data(self, port: int, own: str, remote: str, text: str) -> None:
        data = (text.replace("\r\n", "\r").replace("\n", "\r") + "\r").encode("utf-8", "replace")
        self._agw(AgwFrame("D", port, own, remote, data, pid=0xF0))

    def _on_agw(self, f: AgwFrame) -> None:
        remote, own = f.call_from.upper(), f.call_to.upper()
        ch = self.cfg.by_port(f.port)
        if f.kind == "Y":
            fut = self._outstanding.pop((f.port, remote), None) or self._outstanding.pop((f.port, own), None)
            if fut and not fut.done():
                fut.set_result(int.from_bytes(f.data[:4] or b"\0", "little"))
        elif f.kind == "C":
            if (f.port, remote) in self._pending_out or b"To Station" in f.data:
                self._pending_out.discard((f.port, remote))
                self.terms[remote] = TermSession(f.port, own)
                self.bus.publish("term", call=remote, text=f"*** CONNECTED to {remote}", state="up")
            else:
                key = ch.key if ch else str(f.port)
                self.sessions[remote] = PktSession(f.port, own, key)
                self.store.saw(remote, key)
                self.bus.publish("session", call=remote, channel=key, state="up")
                r = self.engine.handle(remote, "?", tier="menu", channel=key)
                grid = f" ({self.cfg.grid})" if self.cfg.grid else ""
                self._agw_data(f.port, own, remote, f"{own} HAMLET de {self.cfg.call}{grid}\n{r.text}")
        elif f.kind == "D":
            if remote in self.terms:
                self.bus.publish("term", call=remote, text=_txt(f.data))
            elif remote in self.sessions:
                s = self.sessions[remote]
                s.buf += f.data
                *lines, s.buf = s.buf.replace(b"\n", b"\r").split(b"\r")
                for ln in lines:
                    self._on_line(remote, s, _txt(ln).strip())
        elif f.kind == "d":
            if remote in self.terms:
                self.terms.pop(remote)
                self.bus.publish("term", call=remote, text="*** DISCONNECTED", state="down")
            if remote in self.sessions:
                s = self.sessions.pop(remote)
                self.engine.end(remote, s.channel)
                self.pages.pop(remote, None)
                self.bus.publish("session", call=remote, channel=s.channel, state="down")
            self._pending_out.discard((f.port, remote))

    def _on_line(self, remote: str, s: PktSession, line: str) -> None:
        if s.mode == "chat":
            if line.upper() in ("/EXIT", "/Q", "/QUIT"):
                s.mode = "menu"
                self._agw_data(s.port, s.own, remote, "*** Chat ended. ? for the menu.")
                self.bus.publish("chat", call=remote, text="(left chat)", dir="sys")
            elif line:
                self.bus.publish("chat", call=remote, text=line, dir="in")
            return
        if not line:
            return
        ch = self.cfg.channel(s.channel) if s.channel in {c.key for c in self.cfg.channels} else None
        r = self.engine.handle(remote, line, tier="menu", channel=s.channel)
        self._agw_data(s.port, s.own, remote, r.text)
        if ch:
            self._events(r, remote, ch)
        if r.bye:
            asyncio.get_running_loop().create_task(self._drain_and_disconnect(s.port, s.own, remote))

    async def _drain_and_disconnect(self, port: int, own: str, remote: str, limit: float = 30) -> None:
        """Wait until Direwolf has delivered our last text, then hang up."""
        end = time.time() + limit
        while time.time() < end and self._aw:
            fut = asyncio.get_running_loop().create_future()
            self._outstanding[(port, remote)] = fut
            self._agw(AgwFrame("Y", port, own, remote))
            try:
                if await asyncio.wait_for(fut, 3) == 0:
                    break
            except asyncio.TimeoutError:
                break
            await asyncio.sleep(1)
        self._agw(AgwFrame("d", port, own, remote))

    # --- sysop chat & terminal (driven from the console)
    async def chat_accept(self, call: str) -> None:
        s = self.sessions[call.upper()]
        s.mode = "chat"
        self.pages.pop(call.upper(), None)
        who = self.cfg.sysop or self.cfg.call
        self._agw_data(s.port, s.own, call.upper(), f"*** {who} is on the keyboard. Go ahead. (/EXIT ends chat)")
        self.bus.publish("chat", call=call.upper(), text="(chat started)", dir="sys")

    async def chat_say(self, call: str, text: str) -> None:
        s = self.sessions[call.upper()]
        self._agw_data(s.port, s.own, call.upper(), f"{self.cfg.call}> {text}" if s.mode != "chat" else text)
        self.bus.publish("chat", call=call.upper(), text=text, dir="out")

    async def term_connect(self, port: int, call: str) -> None:
        ch = self.cfg.by_port(port)
        if not ch:
            raise KeyError(f"no channel on port {port}")
        call = call.upper()
        self._pending_out.add((port, call))
        self._agw(AgwFrame("C", port, ch.call, call))
        self.bus.publish("term", call=call, text=f"*** Connecting to {call} on {ch.name}...", state="connecting")

    async def term_send(self, call: str, text: str) -> None:
        t = self.terms[call.upper()]
        self._agw_data(t.port, t.own, call.upper(), text)
        self.bus.publish("term", call=call.upper(), text=text + "\n", dir="out")

    async def term_close(self, call: str) -> None:
        call = call.upper()
        t = self.terms.get(call)
        if t:
            self._agw(AgwFrame("d", t.port, t.own, call))

    # ---------------------------------------------------------------- beacons (quiet by default)
    async def beacon_now(self, key: str | None = None) -> None:
        for ch in self.cfg.channels:
            if key and ch.key != key:
                continue
            if ch.status_every and ch.status:
                self._send_ui(ch, TOCALL, b">" + ch.status.encode("ascii", "replace"))
            if ch.beacon_every and ch.beacon:
                self._send_ui(ch, "BEACON", ch.beacon.encode("ascii", "replace"), path=[])

    async def _beacon_loop(self) -> None:
        while True:
            now = time.time()
            for ch in self.cfg.channels:
                every = ch.status_every or ch.beacon_every
                if every and now >= self._next_beacon.get(ch.key, now) and self.kiss_up:
                    await self.beacon_now(ch.key)
                    self._next_beacon[ch.key] = now + every * 60
            await asyncio.sleep(1)
