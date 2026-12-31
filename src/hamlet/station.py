"""The radio side: talks to Direwolf (KISS for UI/APRS/monitoring, AGW for connected sessions)."""
from __future__ import annotations

import asyncio
import collections
import contextlib
import json
import re
import random
import time
from dataclasses import dataclass, field
from typing import Callable

from . import aprs
from .agw import AgwDecoder, AgwFrame, pack
from .vara import VaraLink
from .links import MessageLink, TextEvent, load_profile
from .ax25 import Frame, decode, encode, frame_label
from .bus import Bus
from .config import Channel, Config
from .engine import Engine, Reply
from .guard import Guard
from .kiss import KissDecoder, kiss_wrap
from .store import Store, base_call

TOCALL = "APZHLT"  # APZxxx = experimental software tocall
DEDUPE_S = 30 * 60
CONVO_S = 30 * 60  # after the sysop messages someone on APRS, their plain replies are conversation, not menu requests
RATE_WINDOW_S = 10 * 60
import logging
log = logging.getLogger("hamlet.station")

RATE_MAX = 30  # replies per caller per window: loop/robot protection
NOTICE_EVERY_S = 6 * 3600


def connect_is_ours(data: bytes, pending: bool) -> bool:
    """Was this AGW 'C' (connected) our own call being answered? Direwolf 1.7 (server.c): "CONNECTED With Station X"
    when we started the link, "CONNECTED To Station X" when the other end did. Without either wording (other AGW
    servers), fall back on whether we were calling that station."""
    if b"With Station" in data:
        return True
    if b"To Station" in data:
        return False
    return pending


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
    kind: str = "reply"


@dataclass
class PktSession:
    port: int
    own: str
    channel: str
    mode: str = "menu"  # menu | chat
    buf: bytes = b""
    last_reply: str = ""  # don't stack the same reply on a slow link
    last_reply_ts: float = 0.0
    since: float = field(default_factory=time.time)


@dataclass
class TermSession:
    port: int
    own: str


def bitrate_words(text: str) -> tuple[str, str]:
    """VARA's 'BITRATE (1)  18 bps TX' in plain words, and which way it was ('tx', 'rx' or '')."""
    m = re.match(r"BITRATE\s*\((\d+)\)\s*(\d+)\s*bps\s*(TX|RX)?", text.strip(), re.I)
    if not m:
        return "", text
    lvl, bps, way = m.group(1), m.group(2), (m.group(3) or "").lower()
    verb = {"tx": "sent at", "rx": "receiving at"}.get(way, "link at")
    return way, f"VARA {verb} speed level {lvl}, {bps} bps"


def _txt(b: bytes) -> str:
    return b.decode("utf-8", "replace") if b else ""


AUTO_REPLIED = {"SNR?", "INFO?", "GRID?", "STATUS?", "HEARING?"}
_JS8_STD_WORDS = {"SNR?", "INFO?", "GRID?", "STATUS?", "HEARING?", "SNR", "INFO", "GRID", "STATUS", "HEARING", "ACK"}


def js8_standard(text: str) -> bool:
    """A standard JS8Call query or answer ("SNR?", "SNR -18", "GRID EM93"...): sent without JF8Call's checksum, so it
    stays one frame and reads the way JS8Call sends it."""
    w = text.strip().upper().split()
    return bool(w) and w[0] in _JS8_STD_WORDS  # the JS8 program answers these (profile: app_answers)


US_CALL = __import__("re").compile(r"^(?:[KNW][A-Z]{0,2}|A[A-L][A-Z]?)[0-9][A-Z]{1,3}$")


def relay_text(kind: str, frm: str, label: str, text: str) -> str:
    """A relayed line as it goes out on the other ham's mode: who it's from and his mode, in that mode's own style.
    JS8 can't send ':' or '(' (its alphabet), so there it reads 'FM K1ABC APRS - text'."""
    from .hello import js8_safe
    mode = label.split()[0] if label else ""
    if kind == "js8":
        return js8_safe(f"FM {frm} {mode} - {text}" if frm else text)
    if not frm:
        return text
    if kind == "aprs":
        return f"{frm} ({mode}): {text}"
    if kind in ("packet", "vara"):
        return f"*** {frm} ({mode}): {text}"
    return f"FM {frm} ({mode}): {text}"

class Station:
    def __init__(self, cfg: Config, engine: Engine, store: Store, bus: Bus, heard=None, guard: Guard | None = None):
        self.cfg, self.engine, self.store, self.bus = cfg, engine, store, bus
        self.heard = heard
        self.kb_text: dict[str, str] = {}  # recent raw fldigi text per channel (Operate window)
        self._kb_hello: dict[str, str] = {}  # unscanned tail of fldigi text, looking for HAMLET HELLO lines
        self.peers: dict[str, dict] = {}     # other hamlets heard by HELLO: call -> grid, modes, channel, last...
        self._hello_answered: dict[tuple, float] = {}
        self.hello_delay = (10.0, 60.0)      # answer a probe after a random wait, so several hamlets don't collide
        self.rig_ptt_off = None            # async () -> None: drop PTT at the radio (set by app.build)
        self.lookup = None  # set by app.build: optional internet callsign lookup
        self.guard = guard or Guard(cfg.attend_minutes, listen_only=cfg.listen_only)
        self.guard.on_audit = self._audit
        self._attended = False
        self._warned = False
        self.js8_up = False
        self.dw_up: dict[int, dict] = {}  # per Direwolf instance (one, or one per radio): {"kiss": bool, "agw": bool}
        self.links: dict[str, MessageLink] = {}  # js8-family channels, one link (program) each
        self.keyboards: dict = {}  # keyboard channels (fldigi), one KeyboardLink each
        self.vara: dict[str, VaraLink] = {}  # vara channels: the modem's host interface (XARA, VARA...)
        self.vara_state: dict[str, dict] = {}  # per vara channel: listening, why, remote, ptt, sn...
        self.vara_check_s = 5.0
        self.actual_mode = lambda ch: None  # radio's real mode (rigctld), when known: set by app.build
        self.id_every_s, self.id_grace_s = 540.0, 45.0  # CW ID during VARA sessions: every 9 min (< 10, §97.119)
        self.cw_sender = self._cw_send  # async (channel, text): key up and send a CW ID
        self._last_id: dict[str, float] = {}
        self._ptt_off: dict[str, float] = {}
        self._iding: set[str] = set()
        self._ptt_seen: dict[str, asyncio.Event] = {}
        self._vara_remote: dict[str, str] = {}
        self._dw_paused: set[tuple[int, str]] = set()  # Direwolf calls unregistered while VARA has the radio
        self._kws: dict[int, asyncio.StreamWriter] = {}  # KISS connection per Direwolf instance
        self.remote_kiss: dict[str, bool] = {}  # receive-only packet modes on another computer: KISS link up?
        # JS8 programs that transmit by themselves (JF8Call's auto-replies): what HAMLET sent, what was asked of us,
        # so a transmission HAMLET didn't start still shows in Monitor/Operate/log (to-do 50)
        self._js8_ours: dict[str, float] = {}  # channel -> when HAMLET last asked its program to send
        self._js8_answered: dict[tuple, float] = {}  # (channel, call, query) -> when HAMLET last answered it
        self._js8_hb_last: dict[str, float] = {}    # channel -> our last heartbeat ("visible while attended")
        self._js8_hb_acked: dict[tuple, float] = {}  # (channel, call) -> when we last acked his heartbeat
        self._sdr: dict[str, dict] = {}   # SDR monitor "host:port" -> its last "!band" answer
        self.sdr_off: dict[str, str] = {}  # channel -> band it has nothing to do on (its receiver is silent)
        self._sdr_home: dict[str, str] = {}  # channel -> freq from hamlet.toml (its home band)
        self._vara_snr: dict[str, tuple[float, float | None]] = {}  # VARA monitor channel -> (when, SN of the last burst)
        self._js8_busy: dict[str, float] = {}        # channel -> last directed traffic between others (no acks then)
        self._js8_asked: dict[str, list] = {}  # channel -> [(ts, from, cmd, snr)] queries to us, not yet answered
        self._js8_tx_seen: dict[str, float] = {}  # channel -> last transmission accounted for (one line per send)
        self._aws: dict[int, asyncio.StreamWriter] = {}  # AGW connection per Direwolf instance
        self._tasks: list[asyncio.Task] = []
        self.outbox: dict[str, collections.deque[OutMsg]] = {}
        self._seen: dict[tuple, float] = {}
        self._talking: dict[str, float] = {}  # APRS call -> last exchange in a sysop conversation (CONVO_S)
        self._rate: dict[str, collections.deque] = {}
        self._noticed: dict[str, tuple[int, float]] = {}
        self._live_inflight: set[int] = set()
        self.sessions: dict[str, PktSession] = {}
        self.terms: dict[str, TermSession] = {}
        # The Terminal's screen, kept here so a reloaded or reconnected console can show what it missed
        self.term_log: collections.deque = collections.deque(maxlen=400)
        bus.taps.append(lambda ev: self.term_log.append(ev) if ev.get("type") == "term" else None)
        self._pending_out: set[tuple[int, str]] = set()
        self._attempts: dict[tuple[int, str], int] = {}
        self.pages: dict[str, float] = {}
        self._outstanding: dict[tuple[int, str], asyncio.Future] = {}
        self._msgid = int(time.time()) % 9000
        self._next_beacon: dict[str, float] = {}
        from .hold import ConversationHold
        self.hold = ConversationHold()  # scheduled beacons wait while their channel is in conversation (to-do 58)
        # Decoded history: every monitor line goes to the database in small batches, kept monitor_keep_days
        self._mon_buf: list[dict] = []
        self.junk_frames = 0  # KISS frames dropped as noise (see _on_kiss)
        self._vara_busy_at: dict[str, float] = {}  # VARA channel -> last time the frequency was busy (BUSY ON/OFF)
        self._varac_next: dict[str, float] = {}     # VARA channel -> next scheduled VarAC beacon
        self.mon_flush_s = 2.0
        self.bus.taps.append(lambda ev: self._mon_buf.append(ev) if ev.get("type") == "monitor" else None)
        self._beacon_turn: dict = {}  # (channel, field) -> next text, for alternating beacons
        from .calls import CallDesk
        self.calls = CallDesk(store, cfg.call, log=lambda a, b, text: (self.store.log("call", "call", text),
                                                                      self.bus.publish("call", caller=a, target=b, text=text)))
        self.calls.locate, self.calls.probe, self.calls.notify = self._call_locate, self._call_probe, self._call_notify
        self.calls.label_of = self._call_label
        self.calls.relay_ok, self.calls.relay_send = self._relay_ok, self._relay_send
        engine.calls = self.calls

    # ---------------------------------------------------------------- lifecycle
    async def start(self) -> None:
        now = time.time()
        for ch in self.cfg.channels:  # first beacon after a minute, but never sooner than the interval since the last one
            every = (ch.status_every or ch.beacon_every) * 60
            last = self._last_beacon(ch.key)
            self._next_beacon[ch.key] = max(now + 60, last + every) if last and every else now + 60
        coros = [self._outbox_loop(), self._guard_loop(), self._lookup_loop(), self._calls_loop(), self._sdr_loop(),
                 self._monitor_store_loop()]
        for c in self.cfg.channels:  # another computer's Direwolf (SDR monitor): read only
            if c.kind in ("aprs", "packet") and c.remote:
                self.remote_kiss[c.key] = False
                coros.append(self._remote_kiss_loop(c))
        if any(c.uses_direwolf for c in self.cfg.channels):
            for d in self.cfg.dw_instances():
                self.dw_up[d.index] = {"kiss": False, "agw": False}
                coros += [self._kiss_loop(d), self._agw_loop(d)]
        if any(c.kind in ("aprs", "packet", "vara") for c in self.cfg.channels):
            coros.append(self._beacon_loop())
        for c in self.cfg.channels:
            if c.kind == "js8":
                self.links[c.key] = self._make_link(c)
                coros.append(self.links[c.key].run())
            elif c.kind == "keyboard":
                self.keyboards[c.key] = self._make_keyboard(c)
                coros.append(self.keyboards[c.key].run())
            elif c.kind == "vara" and c.driver == "monitor":  # an SDR monitor's VARA listener: receive only
                coros.append(self._vara_mon_loop(c))
            elif c.kind == "vara":
                self.vara[c.key] = VaraLink(c.host, c.api_port or 8300, c.call, c.bw if c.band == "hf" else 0,
                                            on_event=lambda ev, ch=c: self._on_vara(ch, ev), kiss_port=c.kiss_port)
                self.vara_state[c.key] = {"up": False, "listening": False, "why": "modem not connected yet",
                                          "remote": "", "ptt": False, "busy": False, "sn": None, "bitrate": None,
                                          "bw_now": c.bw}
                coros.append(self.vara[c.key].run())
        if self.vara:
            coros.append(self._vara_loop())
        self._tasks = [asyncio.create_task(c) for c in coros]

    async def stop(self) -> None:
        for t in self._tasks:
            t.cancel()
        for t in self._tasks:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await t
        for w in [*self._kws.values(), *self._aws.values()]:
            w.close()

    def net_of(self, key: str) -> str:
        """Where a channel's radio is now: the rig's real frequency if it has one, else the configured one."""
        from .guard import mhz
        from .rig import net_label
        try:
            ch = self.cfg.channel(key)
        except KeyError:
            return ""
        real = self.guard.actual_mhz(ch)
        near = ch.freq_near(None)
        if real is not None:
            return net_label(real, self.actual_mode(ch) if callable(getattr(self, "actual_mode", None)) else None)
        return net_label(near[0] if near else None, near[1] if near else None)

    # ---------------------------------------------------------------- Direwolf instances
    @property
    def kiss_up(self) -> bool:  # any Direwolf's KISS connected
        return any(v["kiss"] for v in self.dw_up.values())

    @property
    def agw_up(self) -> bool:
        return any(v["agw"] for v in self.dw_up.values())

    def _inst_of(self, ch: Channel) -> tuple[int, int]:
        """A Direwolf mode -> (its Direwolf instance, its channel number on that instance's wire)."""
        return self.cfg.dw_wire(self.cfg.dw_port(ch))

    def dw_ok(self, ch: Channel) -> bool:
        """Is the Direwolf that runs this mode's radio connected?"""
        return bool(self.dw_up.get(self._inst_of(ch)[0], {}).get("kiss"))

    def dw_down(self) -> list[str]:
        """Direwolf modes that are off the air: their Direwolf isn't fully connected (KISS and AGW), or the computer
        can't see their cable (a Direwolf in a restart loop opens its KISS port for a moment before failing on the
        missing sound card, so a connection alone doesn't prove it's working)."""
        miss = self.hardware_missing()
        return [c.key for c in self.cfg.channels if c.uses_direwolf and (
            not self.dw_ok(c) or not self.dw_up.get(self._inst_of(c)[0], {}).get("agw") or c.key in miss)]

    def hardware_missing(self) -> dict[str, str]:
        """Per radio mode: the part of its cable the computer can't see ("sound card AllInOneCable"), if any."""
        from .hostos import missing_hardware
        out = {}
        for c in self.cfg.channels:
            if c.audio or c.ptt:
                gone = missing_hardware(c.audio, c.ptt if c.uses_direwolf else "")
                if gone:
                    out[c.key] = gone
        return out

    def status(self) -> dict:
        miss = self.hardware_missing()
        return {"kiss": self.kiss_up, "agw": self.agw_up, "js8": self.js8_up, "dw_down": self.dw_down(),
                "missing": miss,
                "dw": [{"index": i, **v} for i, v in sorted(self.dw_up.items())],
                "control": self.guard.state(), "lapse_in": round(self.guard.lapse_in()),
                "sessions": [{"call": c, "channel": s.channel, "mode": s.mode, "since": s.since}
                             for c, s in self.sessions.items()],
                "terms": list(self.terms), "pages": list(self.pages), "vara": self.vara_state,
                "keyboard": {k: {"up": l.up, "modem": l.modem, "error": l.error, "tx": l.transmitting}
                             for k, l in self.keyboards.items()},
                "outbox": sum(len(q) for q in self.outbox.values()), "off": dict(self.guard.inactive),
                "remote_kiss": dict(self.remote_kiss), "beacon_held": dict(self.hold.reason)}

    # ---------------------------------------------------------------- KISS side
    async def _kiss_loop(self, d) -> None:
        up = self.dw_up[d.index]
        while True:
            try:
                r, w = await asyncio.open_connection(self.cfg.tnc_host, d.kiss_port)
                self._kws[d.index], up["kiss"] = w, True
                self.bus.publish("link", link="kiss", up=True, dw=d.index)
                dec = KissDecoder()
                while data := await r.read(4096):
                    for port, payload in dec.feed(data):
                        n = self.cfg.dw_unwire(d.index, port)  # this Direwolf's channel -> HAMLET's Direwolf channel
                        ch = self.cfg.from_dw(n, self._on_air)  # -> the radio's mode on the air
                        self._on_kiss(ch.port if ch else -1 - n, payload)
            except OSError:
                pass
            finally:
                if up["kiss"]:
                    self.bus.publish("link", link="kiss", up=False, dw=d.index)
                up["kiss"] = False
                self._kws.pop(d.index, None)
            await asyncio.sleep(3)

    async def _remote_kiss_loop(self, ch: Channel) -> None:
        """A packet mode whose Direwolf runs on another computer: read its KISS port, never write to it."""
        while True:
            w = None
            try:
                r, w = await asyncio.wait_for(asyncio.open_connection(ch.host, ch.api_port or 8001), 10)
                self.remote_kiss[ch.key] = True
                self.bus.publish("link", link="kiss", up=True, channel=ch.key)
                dec = KissDecoder()
                while data := await r.read(4096):
                    for _port, payload in dec.feed(data):
                        self._on_kiss(ch.port, payload)
            except (OSError, asyncio.TimeoutError):
                pass
            finally:
                if self.remote_kiss.get(ch.key):
                    self.bus.publish("link", link="kiss", up=False, channel=ch.key)
                self.remote_kiss[ch.key] = False
                if w is not None:
                    w.close()
            await asyncio.sleep(3)

    def _allowed(self, ch: Channel, kind: str, payload: bytes) -> bool:
        d = self.guard.check(ch, kind, payload)
        if not d.allow:
            self.bus.publish("guard", channel=ch.key, kind=kind, text=d.rule, state=d.state)
        elif kind != "beacon":  # anything we send but a beacon is conversation: replies, acks, the sysop's own
            self.hold.touch(ch.key, {"sysop": "you sent on it", "reply": "answering a station"}.get(kind, "our traffic"))
        return d.allow

    def _ours(self, call: str | None) -> bool:
        """Any SSID of this station's calls: the sysop's handheld (W4ERJ-9) counts as us."""
        b = base_call((call or "").rstrip("*"))
        return bool(b) and b in {base_call(c.call) for c in self.cfg.channels} | {base_call(self.cfg.call)}

    def _convo_rx(self, ch: Channel, f: Frame) -> None:
        """Heard traffic that makes this channel 'in conversation': messages or connected frames to or from us."""
        if f.is_ui:
            m = aprs.parse_message(f.src, f.info) if ch.kind == "aprs" else None
            if m and (self._ours(f.src) or self._ours(m.to)):
                self.hold.touch(ch.key, f"{f.src} -> {m.to}")
        elif self._ours(f.src) or self._ours(f.dst):
            self.hold.touch(ch.key, f"{f.src} <-> {f.dst}")

    def _convo_active(self, ch: Channel) -> str | None:
        """What keeps this channel in conversation right now, however quiet it has been."""
        for call, s in self.sessions.items():
            if s.channel == ch.key or s.port == ch.port:
                return f"{call} is connected"
        for call, t in self.terms.items():
            if t.port == ch.port:
                return f"your terminal session with {call}"
        for port, call in self._pending_out:
            if port == ch.port:
                return f"calling {call}"
        if ch.kind == "vara" and ch.key in self.vara and self.vara[ch.key].connected:
            return f"VARA session with {self.vara[ch.key].connected}"
        for q in self.outbox.values():
            for m in q:
                if m.channel.key == ch.key:
                    return f"waiting for {m.dest} to ack"
        for r in self.calls._relays.values():
            if ch.key in (r.a_ch, r.b_ch):
                return f"relay chat {r.a} <-> {r.b}"
        for c in self.calls.calls.values():
            if c.state != "done" and ch.key in (c.channel, getattr(c.where, "channel", "")):
                return f"CALL {c.caller} -> {c.target}"
        return None

    def _audit(self, e: dict) -> None:
        if e["result"] != "sent" or e["kind"] != "reply":
            self.store.log(e["channel"], "guard", f"{e['result']} {e['kind']} [{e['state']}] {e['rule']}")

    def _send_ui(self, ch: Channel, dst: str, info: bytes, path: list[str] | None = None, kind: str = "reply") -> str:
        """Returns 'sent', 'down' (TNC not connected, worth retrying) or 'refused' (compliance guard)."""
        if not self._allowed(ch, kind, info):
            return "refused"
        f = Frame(src=ch.call, dst=dst, path=ch.path if path is None else path, info=info)
        idx, local = self._inst_of(ch)
        kw = self._kws.get(idx)
        if not kw:
            self.bus.publish("error", text=f"TNC (KISS) not connected; dropped frame on {ch.key}")
            return "down"
        kw.write(kiss_wrap(encode(f), local))
        self._monitor("tx", ch, f)
        return "sent"

    def _monitor(self, d: str, ch: Channel | None, f: Frame) -> None:
        # Direwolf (1.7) doesn't report the connected-mode frames it sends for us (AGW 'T' is UI frames only), so
        # our own connects, text, acks and polls show up only where another receiver (the SDR monitor) hears them:
        # shown as TX, heard on the SDR, which is also proof they went out.
        sdr = d == "rx" and ch is not None and (ch.receive_only or ch.remote) and self._mine(f.src)
        self.bus.publish("monitor", dir="tx" if sdr else d, channel=ch.key if ch else "?", net=self.net_of(ch.key) if ch else "",
                         src=f.src, dst=f.dst, path=f.path, info=_txt(f.info), frame=frame_label(f.control, f.cmd),
                         **({"heard_on": "SDR"} if sdr else {}))

    def _on_air(self, ch: Channel) -> bool:
        """Is this mode the one its radio is on? (Modes of one radio share a Direwolf channel.)"""
        return ch.key not in self.guard.inactive

    def _mine_on(self, call: str, port: int) -> bool:
        """Is this one of the calls this radio transmits with (any of its packet/APRS modes)?"""
        call = call.rstrip("*").upper()
        ch = self.cfg.by_port(port)
        if ch is None:
            return False
        dw = self.cfg.dw_port(ch) if ch.uses_direwolf else None
        return any(call == c.call for c in self.cfg.channels if c.kind in ("aprs", "packet")
                   and (c.port == port or (dw is not None and c.uses_direwolf and self.cfg.dw_port(c) == dw)))

    def _mine(self, call: str) -> bool:
        return any(call.rstrip("*").upper() == c.call for c in self.cfg.channels)

    def _on_kiss(self, port: int, payload: bytes) -> None:
        try:
            f = decode(payload)
        except ValueError:
            self.junk_frames += 1  # noise that passed the checksum (junk callsigns), or a broken frame: not shown
            return
        ch = self.cfg.by_port(port)
        self._monitor("rx", ch, f)
        if ch is not None and not (ch.receive_only or ch.remote):
            self._convo_rx(ch, f)
        # Our own echo (a digipeater repeating us) carries the call this port transmits with. Other channels' calls
        # are other radios: the sysop's handheld as plain W4ERJ must be answered, even if JS8/VARA also use W4ERJ.
        if ch is None or self._mine_on(f.src, port):
            return
        self.store.saw(f.src, ch.key)
        if self.heard is not None:
            try:
                self.heard.observe(ch.key, ch.band, f)
                self.bus.publish("heard", call=f.src, channel=ch.key)
            except Exception as e:  # never let a weird frame stop the station
                self.bus.publish("error", text=f"heard map: {e!r} on frame from {f.src}")
        if ch.receive_only or ch.remote:  # listening only: shown and mapped, never answered
            return
        if ch.kind == "packet" and f.is_ui and (f.dst == "HAMLET" or base_call(f.dst) == base_call(ch.call)):
            if self._maybe_hello(ch, f.src, _txt(f.info)):
                return
        if ch.kind != "aprs" or not f.is_ui:
            return
        m = aprs.parse_message(f.src, f.info)
        if m and m.to == ch.call:
            if not self.cfg.listen_only:  # don't accept messages we won't ack
                self._on_aprs(ch, m)
        elif not m:
            self._maybe_notify(ch, f.src)

    # ---------------------------------------------------------------- APRS messaging
    def _on_aprs(self, ch: Channel, m: aprs.Message) -> None:
        if m.is_ack or m.is_rej:
            self._acked(m.src, m.msgid)
            return
        if m.msgid and not self.cfg.listen_only:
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
        if self._in_conversation(m.src, m.text, now):  # the sysop is talking with them: it's for Rich, not the menu
            self._talking[m.src.upper()] = now
            self.store.saw(m.src, ch.key)
            return
        r = self.engine.handle(m.src, m.text, tier="aprs", channel=ch.key)
        for part in aprs.chunk(r.text) if r.text else []:  # empty = nothing to say back (e.g. a relayed line)
            self.queue_aprs(ch, m.src, part)
        self._events(r, m.src, ch)

    # Words a visitor sends on purpose to use the hamlet. Anything else from someone the sysop is talking with is
    # conversation. "73", "B" and "R" are left out on purpose: in a QSO they mean goodbye and roger.
    HAMLET_WORDS = {"?", "H", "HELP", "M", "MENU", "MSG", "QRV", "WHERE", "CAPS", "CHAT", "CALL"}

    def _in_conversation(self, call: str, text: str, now: float) -> bool:
        """True if the sysop sent `call` a direct message in the last CONVO_S seconds (or they've kept talking since)
        and `text` isn't a hamlet command or menu number."""
        t = self._talking.get(call.upper())
        if t is None or now - t > CONVO_S:
            return False
        first = (text.strip().split() or [""])[0].upper()
        return not (first in self.HAMLET_WORDS or first.isdigit())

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

    def queue_aprs(self, ch: Channel, dest: str, text: str, on_ack=None, on_fail=None, kind: str = "reply") -> OutMsg:
        m = OutMsg(ch, dest.upper(), text, self._new_msgid(), on_ack=on_ack, on_fail=on_fail, kind=kind)
        if kind == "sysop":  # the sysop is talking with them: their replies are conversation for a while
            self._talking[m.dest] = time.time()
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
                res = self._send_ui(m.channel, TOCALL, aprs.build_message(dest, m.text, m.msgid), kind=m.kind)
                if res == "refused":
                    q.popleft()
                    self.bus.publish("aprs_failed", call=dest, text=m.text, reason="refused by compliance guard")
                    if m.on_fail:
                        m.on_fail()
                    if q:
                        q[0].next_at = now
                    continue
                if res == "sent":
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

    # ---------------------------------------------------------------- CALL <call> (calls.py)
    async def _calls_loop(self) -> None:
        while True:
            await asyncio.sleep(5)
            with contextlib.suppress(Exception):
                self.calls.tick()

    def _call_label(self, key: str) -> str:
        """'APRS 144.390', 'JS8 7.078': a mode and where it is now (the radio's real frequency when known)."""
        from .onair import mode_label
        try:
            ch = self.cfg.channel(key)
        except KeyError:
            return key
        real = self.guard.actual_mhz(ch)
        near = ch.freq_near(real) if real is not None else None
        f = near[0] if near else (ch.freqs[0][0] if ch.freqs else None)
        return f"{mode_label(ch)} {f:.3f}" if f else mode_label(ch)

    def _call_may(self, ch: Channel) -> tuple[bool, str]:
        """Would the guard let us start a transmission (kind 'unprompted') on this mode right now? No log entry."""
        ok, rule = self.guard._decide(ch, "unprompted", None, self.guard.state())
        return ok, rule

    def _relay_ok(self, c) -> tuple[bool, str]:
        """May this answered CALL become a relay chat? (Otherwise HAMLET introduces them.)"""
        from .onair import radios
        if not self.cfg.switchboard.get("relay", False):
            return False, "relay chat is off (Switchboard)"
        radio_of = {ch.key: r.key for r in radios(self.cfg) for ch in r.channels}
        if radio_of.get(c.channel) is None or radio_of.get(c.channel) == radio_of.get(c.where.channel):
            return False, "both on the same radio: introduced instead"
        if not all(US_CALL.match(base_call(x)) for x in (c.caller, c.where.dest or c.target)):
            return False, "third-party traffic only between US stations for now (§97.115)"
        return True, ""

    def _relay_send(self, dest: str, key: str, frm: str, label: str, text: str) -> bool:
        """One relayed line (or the relay's closing words) to a ham on his mode. A reply: he's in a chat he accepted."""
        try:
            ch = self.cfg.channel(key)
        except KeyError:
            return False
        body = relay_text(ch.kind, frm, label, text)
        if dest in self.sessions:
            s = self.sessions[dest]
            return self._say(s.port, s.own, dest, body if frm else "*** " + body, kind="reply")
        if ch.kind == "aprs":
            for p in aprs.chunk(body):
                self.queue_aprs(ch, dest, p, kind="reply")
            return True
        if ch.kind == "js8":
            return self._js8_send(ch, dest, body, kind="reply")
        if ch.kind == "keyboard":
            asyncio.get_running_loop().create_task(self.keyboard_send(ch, dest, body, kind="reply"))
            return True
        return False

    def _needs_op(self, ch: Channel) -> bool:
        """Refused now, but the guard would allow it with the operator at the station: a job for "Needs you"."""
        if self._call_may(ch)[0]:
            return False
        return self.guard._decide(ch, "unprompted", None, "attended")[0]

    def _call_row(self, target: str) -> dict | None:
        """Where he was heard, as a mode we can call him on: a receive-only (SDR) hearing counts for the radio that
        transmits that mode on that band, and a recent hearing on a transmitting radio beats a newer SDR one."""
        rows = list(self.store.heard_rows(target))
        if self.heard is not None:  # the map's hearings too (it keeps every decode)
            s = self.heard.st.get(target.upper()) or self.heard.st.get(base_call(target))
            have = {r["channel"] for r in rows}
            for k, v in ((s or {}).get("channels") or {}).items():
                if k not in have and v.get("last"):
                    rows.append({"call": s["call"], "channel": k, "ts": v["last"], "net": ""})
            rows.sort(key=lambda r: r["ts"], reverse=True)
        if not rows:
            return None
        chans = {c.key: c for c in self.cfg.channels}
        live = self.cfg.live_window_min * 60
        tx = [r for r in rows if r["channel"] in chans and not chans[r["channel"]].receive_only]
        if tx and (time.time() - tx[0]["ts"] <= live or tx[0] is rows[0]):
            return tx[0]
        top = rows[0]
        c = chans.get(top["channel"])
        if c is not None and c.receive_only:
            same = [x for x in self.cfg.channels if not x.receive_only and x.kind == c.kind and (x.band or "") == (c.band or "")]
            if same:
                return dict(top, channel=same[0].key)
        return tx[0] if tx else top

    def _call_locate(self, target: str, caller_channel: str):
        from .calls import Where
        b = base_call(target)
        if b in {base_call(c) for c in self.sessions}:  # connected to us right now (packet or VARA)
            remote = next(c for c in self.sessions if base_call(c) == b)
            s = self.sessions[remote]
            return Where("session", self._call_label(s.channel) + " (connected)", time.time(), True, channel=s.channel, dest=remote)
        row = self._call_row(target)
        if not row:
            return Where("none")
        seen, key = row["ts"], row["channel"]
        try:
            ch = self.cfg.channel(key)
        except KeyError:
            return Where("none")
        label = self._call_label(key)
        fresh = time.time() - seen <= self.cfg.live_window_min * 60
        contact = self._aprs_contact(target)
        if contact:  # APRS first: asking there is cheap, legal unattended, and APRS messages so rarely get answered
            ach, dest = contact
            ok, why = self._call_may(ach)
            if ok:
                return Where("aprs", self._call_label(ach.key), seen, ok, why, ach.key, dest)
        if key == caller_channel and time.time() - seen <= 15 * 60:  # on the caller's own mode: introduce
            return Where("here", label, seen, channel=key, dest=row["call"])
        if not fresh:
            return Where("far", label, seen, False, "not heard lately", key, row["call"])
        if ch.kind in ("js8", "keyboard"):
            ok, why = self._call_may(ch)
            if ok and ch.kind == "keyboard":
                ok, why = self.keyboard_ready(ch)
            needs = not ok and self._needs_op(ch) and (ch.kind != "keyboard" or self.keyboard_ready(ch)[0])
            return Where(ch.kind, label, seen, ok, why, key, row["call"], needs_op=needs)
        return Where("far", label, seen, False, "no way to call him on that mode yet", key, row["call"])

    def _call_probe(self, w, text: str, on_fail=None) -> bool:
        try:
            ch = self.cfg.channel(w.channel)
        except KeyError:
            return False
        if w.how == "session" and w.dest in self.sessions:
            s = self.sessions[w.dest]
            return self._say(s.port, s.own, w.dest, "*** " + text, kind="reply")
        if w.how == "aprs":
            parts = aprs.chunk(text)
            for i, p in enumerate(parts):
                self.queue_aprs(ch, w.dest, p, kind="unprompted", on_fail=on_fail if i == len(parts) - 1 else None)
            return True
        if w.how == "js8":
            return self._js8_send(ch, w.dest, text, kind="unprompted")
        if w.how == "keyboard":
            asyncio.get_running_loop().create_task(self.keyboard_send(ch, w.dest, text, kind="unprompted"))
            return True
        return False

    def _call_notify(self, caller: str, key: str, text: str) -> None:
        """Answer the caller on the mode he asked on: a reply to his own CALL."""
        if caller in self.sessions:
            s = self.sessions[caller]
            self._say(s.port, s.own, caller, "*** " + text, kind="reply")
            return
        try:
            ch = self.cfg.channel(key)
        except KeyError:
            return
        if ch.kind == "aprs":
            for p in aprs.chunk(text):
                self.queue_aprs(ch, caller, p, kind="reply")
        elif ch.kind == "js8":
            self._js8_send(ch, caller, text, kind="reply")
        elif ch.kind == "keyboard":
            asyncio.get_running_loop().create_task(self.keyboard_send(ch, caller, text, kind="reply"))
        else:
            self.bus.publish("call", caller=caller, target="", text=f"couldn't tell {caller}: he isn't connected any more")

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
        """Delivery over APRS when the addressee was heard there recently:
        - a message that fits one APRS message (<= 67 chars incl. sender) is sent live and marked delivered on ack;
        - anything longer stays for pickup, and APRS carries only a short notice that mail is waiting.
        [mail] aprs = "live" (default) | "notice" (notices only) | "off" (nothing on APRS)."""
        if self.cfg.mail_aprs == "off":
            self.bus.publish("held", call=base_call(call))
            return False
        contact = self._aprs_contact(call)
        if not contact:
            self.bus.publish("held", call=base_call(call))
            return False
        ch, dest = contact
        waiting = []
        for msg in reversed(self.store.inbox(call, unread_only=True)):
            text = f"{msg['frm']}: {msg['text']}"
            if self.cfg.mail_aprs == "live" and len(text) <= aprs.MAX_TEXT:
                if msg["id"] in self._live_inflight:
                    continue
                self._live_inflight.add(msg["id"])

                def done(mid=msg["id"]):
                    self.store.mark_read(mid, "live aprs")
                    self._live_inflight.discard(mid)
                    self.bus.publish("delivered", id=mid, call=dest)

                def failed(mid=msg["id"]):
                    self._live_inflight.discard(mid)
                    self.bus.publish("held", call=base_call(call))

                self.queue_aprs(ch, dest, text, on_ack=done, on_fail=failed, kind="unprompted")
            else:
                waiting.append(msg)
        if waiting:
            self._notice(ch, dest, call, len(waiting))
        return True

    def _notice(self, ch: Channel, dest: str, call: str, n: int) -> None:
        b = base_call(call)
        last_n, last_t = self._noticed.get(b, (0, 0.0))
        if n <= last_n and time.time() - last_t < NOTICE_EVERY_S:
            return
        self._noticed[b] = (n, time.time())
        pkt = next((c for c in self.cfg.channels if c.kind == "packet" and c.band != "hf"), None)
        where = f" or C {pkt.call}{' ' + pkt.freq if pkt.freq else ''}" if pkt else ""
        text = f"{n} msg{'s' if n > 1 else ''} for you at {ch.call}. R=read{where}"[:aprs.MAX_TEXT]
        self.queue_aprs(ch, dest, text, kind="unprompted",
                        on_ack=lambda: self.bus.publish("notified", call=dest, text=text))
        self.bus.publish("held", call=b, text="notice sent over APRS")

    def _maybe_notify(self, ch: Channel, src: str) -> None:
        b = base_call(src)
        if b == base_call(self.cfg.call) or not self.store.unread_count(b):
            return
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
            ch = next((c for c in self.cfg.channels if c.kind == "js8" and not c.receive_only), None)
            if not ch or not self._js8_send(ch, to, text, kind="sysop"):
                route = "mail"
                self.store.add_message(self.cfg.call, to, text, "console")
        elif route == "pkt" and to in self.sessions:
            s = self.sessions[to]
            self._say(s.port, s.own, to, f"*** Msg from {self.cfg.call}: {text}", kind="sysop")
        elif route == "aprs":
            ch = next(c for c in self.cfg.channels if c.kind == "aprs")
            dest = (self._aprs_contact(to) or (ch, to))[1]
            self.guard.activity()
            for p in aprs.chunk(text):
                self.queue_aprs(ch, dest, p, kind="sysop")
        else:
            route = "mail"
            self.store.add_message(self.cfg.call, to, text, "console")
            self.try_live(to)
        self.bus.publish("sent", call=to, text=text, route=route)
        return route

    # ---------------------------------------------------------------- JS8Call as a modem
    def _make_link(self, ch: Channel) -> MessageLink:
        user_dir = [self.cfg.path.parent / "profiles"] if self.cfg.path else []
        prof = load_profile(ch.driver, user_dir)

        def state(up: bool) -> None:
            self.js8_up = any(l.up for l in self.links.values()) or up
            self.bus.publish("link", link="js8", up=up, channel=ch.key, program=prof.name)
            rig = self.cfg.rig
            if up and rig and not (ch.receive_only or self.cfg.listen_only) and ch.key in self.links:
                self.links[ch.key].command("rig", rig=f"127.0.0.1:{int(rig.get('port', 4532))}")

        return MessageLink(prof, lambda ev: self._on_text(ch, ev), host=ch.host, port=ch.api_port, url=ch.url,
                           on_state=state, receive_only=ch.receive_only or self.cfg.listen_only)

    def _js8_own_tx(self, ch: Channel) -> None:
        """The JS8 program started transmitting. If HAMLET didn't ask it to, say what it's most likely sending."""
        now = time.time()
        if now - self._js8_tx_seen.get(ch.key, 0) < 20:  # later frames of a transmission already accounted for
            return
        self._js8_tx_seen[ch.key] = now
        asked = [q for q in self._js8_asked.get(ch.key, []) if now - q[0] < 75]
        if asked:  # JF8Call answers on its next slot: the oldest unanswered query to us
            ts, frm, cmd, snr = asked[0]
            self._js8_asked[ch.key] = [q for q in self._js8_asked.get(ch.key, []) if q is not asked[0]]
            if cmd == "SNR?":
                body = f"SNR {snr} dB" if snr is not None else "SNR"  # JF8Call's wording: "SNR -12 dB"
            elif cmd == "GRID?":
                body = f"GRID {(self.cfg.grid or '')[:4]}".strip()
            else:
                body = cmd.rstrip("?")
            info, dst = f"{body} (JF8Call auto-reply)", frm
        elif now - self._js8_ours.get(ch.key, 0) < 180:  # what HAMLET itself sent (its line is already there)
            return
        else:
            info, dst = "JF8Call transmitted (not from the console)", "*"
        self.bus.publish("monitor", dir="tx", channel=ch.key, src=ch.call, dst=dst, path=[], info=info, auto=True)
        self.store.log(ch.key, "auto", f"{ch.call} -> {dst}: {info}")

    def _js8_send(self, ch: Channel, to: str, text: str, kind: str = "reply") -> bool:
        from .hello import js8_safe
        text = js8_safe(text.replace("\n", " "))[:200]
        from .js8 import on_js8_dial
        real = self.guard.actual_mhz(ch)
        if real is not None and not on_js8_dial(real):  # the radio is off doing something else (VARA, packet)
            self.bus.publish("guard", channel=ch.key, kind=kind, state=self.guard.state(),
                             text=f"radio is on {real:.4f} MHz, not a JS8 frequency: JS8 not sent")
            return False
        if not self._allowed(ch, kind, f"{to} {text}".encode("utf-8", "replace")):
            return False
        link = self.links.get(ch.key)
        plain = js8_standard(text) and "send_plain" in getattr(getattr(link, "p", None), "commands", {})
        if not link or not link.command("send_plain" if plain else "send", to=to, text=text):
            self.bus.publish("error", text=f"{ch.name}: program not connected")
            return False
        self._js8_ours[ch.key] = time.time()
        self.bus.publish("monitor", dir="tx", channel=ch.key, src=ch.call, dst=to, path=[], info=text)
        return True

    def _answer_js8_query(self, ch: Channel, ev: TextEvent) -> None:
        """Answer a directed SNR?/GRID?/INFO?/STATUS?/HEARING? the JS8 program won't, in JS8Call's wording."""
        grid4 = (self.cfg.grid or "")[:4].upper()
        me = base_call(ch.call)
        if ev.cmd == "SNR?":
            if ev.snr is None:
                return
            body = f"SNR {ev.snr:+03d}"  # JS8Call's format: "SNR -05", "SNR +12"
        elif ev.cmd == "GRID?":
            if not grid4:
                return
            body = f"GRID {grid4}"
        elif ev.cmd == "INFO?":
            from . import __version__
            body = f"INFO HAMLET {__version__} {grid4}. SEND {me} MENU".replace("  ", " ")
        elif ev.cmd == "STATUS?":
            body = "STATUS HAMLET ON"
        else:  # HEARING?: up to four stations recently heard on this channel
            recent = self.heard.recent_direct(ch.key) if self.heard is not None else []
            calls = [c for c in recent if base_call(c) not in (me, base_call(ev.frm))]
            body = "HEARING " + (" ".join(calls[:4]) or "NONE")
        now = time.time()
        k = (ch.key, base_call(ev.frm), ev.cmd)
        if now - self._js8_answered.get(k, 0) < 60 or not self._rate_ok(ev.frm, now):  # a repeat: one answer a minute
            return
        self._js8_answered[k] = now
        if self._js8_send(ch, ev.frm, body):
            self.store.log(ch.key, "auto", f"{ch.call} -> {ev.frm}: {body} (HAMLET answered {ev.cmd})")

    # ---------------------------------------------------------------- SDR monitor band (receive only)
    def _sdr_chans(self, mon: str):
        from .sdrband import monitor_of
        for ch in self.cfg.channels:
            m = monitor_of(ch)
            if m and m[0] == mon:
                yield ch, m[1]

    def _sdr_apply(self, mon: str, st: dict) -> None:
        if not st.get("ok") or not st.get("band"):
            return
        moved = (self._sdr.get(mon) or {}).get("band") not in (None, st["band"])
        self._sdr[mon] = st
        rx = st.get("rx") or {}
        for ch, name in self._sdr_chans(mon):
            self._sdr_home.setdefault(ch.key, ch.freq)
            if name not in rx:
                continue
            dial = rx.get(name)
            if dial is None:
                self.sdr_off[ch.key] = st["band"]
                continue
            self.sdr_off.pop(ch.key, None)
            side = (self._sdr_home[ch.key].split() + ["USB"])[1]
            f = f"{dial / 1e6:.4f}"
            ch.freq = (f[:-1] if f.endswith("0") else f) + " " + side
        if moved:  # every open console redraws (the one that clicked does anyway; others and poll-found moves too)
            self.bus.publish("sdr_band", monitor=mon, band=st["band"], text=f"SDR monitor now on {st['band']} m")

    def sdr_monitors(self) -> list[dict]:
        from .sdrband import monitor_of
        mons = []
        for ch in self.cfg.channels:
            m = monitor_of(ch)
            if m and m[0] not in [x["monitor"] for x in mons]:
                st = self._sdr.get(m[0], {})
                mons.append({"monitor": m[0], "band": st.get("band"), "bands": st.get("bands", []),
                             "channels": [c.key for c, _ in self._sdr_chans(m[0])],
                             "monitors": st.get("monitors"), "monitor_sets": st.get("monitor_sets", []),
                             "rotate": st.get("rotate", 0), "next_rotate": st.get("next_rotate")})
        return mons

    async def sdr_set_monitors(self, mon: str, name: str | None, rotate: int | None) -> tuple[bool, dict]:
        """Which decoders an SDR monitor Pi runs (all modes, or VARA only), and band rotation. Receive only."""
        from .sdrband import ask
        st = {}
        if name is not None:
            st = await ask(mon, f"!monitors {name}")
            if not st.get("ok"):
                return False, st
        if rotate is not None:
            st = await ask(mon, f"!rotate {int(rotate)}")
            if not st.get("ok"):
                return False, st
        self._sdr_apply(mon, st)
        what = (f"{name} decoders" if name else "") + (f"{', ' if name else ''}rotate {rotate} min" if rotate is not None else "")
        self.store.log("sdr", "sdr", f"SDR monitor {mon}: {what}")
        self.bus.publish("sdr_band", monitor=mon, band=st.get("band"), text=f"SDR monitor: {what}")
        return True, st

    # VarAC broadcast beacon, as heard 2026-12-27 (9 samples, not documented by VarAC): 2 digits, a letter, the 4-character
    # grid, 2 characters, the callsign. e.g. "20KEN73WRN8NVL" = N8NVL in EN73. Anything else is shown as it came.
    _VCALL = re.compile(r"^[A-Z0-9]{3,6}(-([0-9]|1[0-5]))?$")
    _VARAC_BEACON = re.compile(r"^\d\d[A-Z]([A-R]{2}\d\d)[A-Z0-9]{2}([A-Z0-9]{3,7}(?:-\d{1,2})?)\s*$")

    def vara_heard(self, ch: Channel, rec: dict) -> None:
        """One record from xara-monitor --json (via the SDR Pi's feed): VarAC CQs, broadcasts, sessions."""
        t = rec.get("t")
        if t == "unproto":
            self._vara_snr[ch.key] = (time.time(), rec.get("snr"))
            return
        at, snr = self._vara_snr.pop(ch.key, (0, None))  # the burst just before this record, used once
        snr = snr if time.time() - at < 15 else None
        band = "".join(x for x in str(rec.get("band") or "") if x.isdigit())
        where = f"{band} m" if band else ""
        call, grid, info = "", "", ""
        if t == "cq" and rec.get("call"):
            call, info = rec["call"].upper(), f"VARA CQ ({rec.get('bw') or '?'} Hz)"
        elif t == "kiss":
            data = str(rec.get("data") or "")
            m = self._VARAC_BEACON.match(data.strip().upper())
            if m and self._VCALL.match(m.group(2)) and any(x.isdigit() for x in m.group(2)):
                grid, call, info = m.group(1), m.group(2), f"VarAC beacon {m.group(1)}"
            else:
                info = f"VARA broadcast: {data.strip()[:60]}"
        elif t == "data" and rec.get("sender") and self._VCALL.match(str(rec["sender"]).upper()):
            call, info = str(rec["sender"]).upper(), "VARA session"
        else:
            return
        if snr is not None:
            info += f" · SN {snr:+.0f}"
        self.bus.publish("monitor", dir="rx", channel=ch.key, src=call or "VARA", dst="CQ" if t == "cq" else "*", path=[],
                         info=info + (f" · {where}" if where else ""))
        if call and not self._mine(call):
            self.store.saw(call, ch.key)
            if self.heard is not None:
                self.heard.observe_direct(ch.key, "hf", call, "vara", text=info, grid=grid, snr=snr)
                self.bus.publish("heard", call=call, channel=ch.key)

    async def _vara_mon_loop(self, ch: Channel) -> None:
        """Follow the SDR Pi's VARA monitor log ('!feed vara' on its tap port). Receive only: never transmits."""
        import json
        from .sdrband import monitor_of
        mon = monitor_of(ch)
        if not mon:
            return
        host, port = mon[0].rsplit(":", 1)
        while True:
            try:
                r, w = await asyncio.open_connection(host, int(port))
                w.write(f"!feed {mon[1]}\n".encode())
                await w.drain()
                hello = json.loads((await asyncio.wait_for(r.readline(), 10)) or b"{}")
                if not hello.get("ok"):
                    w.close()
                    await asyncio.sleep(120)  # an older sdrmulti, or no such feed
                    continue
                while line := await asyncio.wait_for(r.readline(), 120):  # sdrmulti sends a keepalive every 30 s
                    if line.strip():
                        try:
                            rec = json.loads(line)
                        except ValueError:
                            continue
                        if isinstance(rec, dict):
                            self.vara_heard(ch, rec)
                w.close()
            except (OSError, asyncio.TimeoutError, ValueError):
                pass
            await asyncio.sleep(15)

    async def sdr_refresh(self) -> None:
        from .sdrband import ask
        for m in self.sdr_monitors():
            try:
                self._sdr_apply(m["monitor"], await ask(m["monitor"], "!band"))
            except Exception:
                pass  # an older sdrmulti (no bands) or the Pi is away: keep what hamlet.toml says

    async def sdr_set_band(self, mon: str, band: str) -> tuple[bool, dict]:
        from .sdrband import ask
        st = await ask(mon, f"!band {band}")
        if not st.get("ok"):
            return False, st
        self._sdr_apply(mon, st)
        self.store.log("sdr", "sdr", f"SDR monitor {mon} on {band} m")
        return True, st

    async def _sdr_loop(self) -> None:
        while True:
            await self.sdr_refresh()
            await asyncio.sleep(60)

    def _js8_visible(self) -> bool:
        return bool(self.cfg.switchboard.get("js8_visible", False)) and not self.cfg.listen_only \
            and self.guard.state() == "attended"

    def js8_visible_tick(self, now: float) -> None:
        """'Be visible on JS8 while I'm at the console': a heartbeat every js8_hb_min minutes, attended only."""
        if not self._js8_visible():
            return
        every = max(10.0, float(self.cfg.switchboard.get("js8_hb_min", 30))) * 60
        for ch in self.cfg.channels:
            if ch.kind != "js8" or ch.receive_only or ch.key not in self.links or not getattr(self.links[ch.key], "up", True):
                continue
            if now - self._js8_hb_last.get(ch.key, -1e12) < every:
                continue
            if self.hold.busy(ch.key, "js8", self._convo_active(ch), now):
                continue  # in conversation: the heartbeat waits for a quiet spell
            self._js8_hb_last[ch.key] = now  # tried: don't retry every second if the guard says no
            if self.js8_heartbeat(ch):
                self.store.log(ch.key, "auto", f"{ch.call}: heartbeat (visible while attended)")

    def _js8_hb_ack(self, ch: Channel, ev: TextEvent) -> None:
        """Acknowledge a heard heartbeat, JS8Call style, only while the sysop is attended."""
        import re as _re
        if ch.receive_only or not self._js8_visible() or ev.snr is None or self._mine(ev.frm):
            return
        line = f"{ev.cmd or ''} {ev.text or ''}".strip().upper()
        if (ev.to and ev.to.upper() != "@HB") or not _re.match(r"^HEARTBEAT(\s+[A-R]{2}\d{2}(\w{2})?)?$", line):
            return  # an ack ("HEARTBEAT SNR -21") or a relayed heartbeat: not ours to answer
        now = time.time()
        if now - self._js8_busy.get(ch.key, 0) < 60:  # directed traffic on the band: messaging goes first
            return
        k = (ch.key, base_call(ev.frm))
        if now - self._js8_hb_acked.get(k, 0) < 600:
            return
        self._js8_hb_acked[k] = now
        body = f"HEARTBEAT SNR {int(ev.snr):+03d}"
        if self._js8_send(ch, ev.frm, body, kind="beacon"):
            self.store.log(ch.key, "auto", f"{ch.call} -> {ev.frm}: {body} (heartbeat ack, attended)")

    def js8_heartbeat(self, ch: Channel, kind: str = "beacon") -> bool:
        """A heartbeat is unprompted: the guard only lets it out when that's allowed (attended, off 14.078...)."""
        from .js8 import on_js8_dial
        real = self.guard.actual_mhz(ch)
        if real is not None and not on_js8_dial(real):
            return False
        if not self._allowed(ch, kind, b"@HB HEARTBEAT"):
            return False
        link = self.links.get(ch.key)
        ok = bool(link and link.command("heartbeat", grid4=(self.cfg.grid or "")[:4]))
        if ok:
            self._js8_ours[ch.key] = time.time()
            self.bus.publish("monitor", dir="tx", channel=ch.key, src=ch.call, dst="@HB", path=[], info="HEARTBEAT")
        return ok

    def _js8_live(self, ch: Channel, ev: TextEvent) -> None:
        """Every decoded JS8 transmission for the Operate tab's live band view: a piece of a longer message as it
        arrives ("frame"), or a finished message. Display only: nothing is answered from here."""
        d = (ev.raw or {}).get("data") or {}
        whole = str(d.get("assembled_text") or d.get("raw") or "").strip()
        part = str(d.get("frame_text") or "").strip() if ev.kind == "frame" else ""
        if not (whole or part):
            return
        head, sep, rest = whole.partition(":")
        frm = head.strip().upper() if sep and " " not in head.strip() else (ev.frm or "")
        self.bus.publish("js8_rx", channel=ch.key, src=frm, text=part or (rest.strip() if sep else whole),
                         whole=rest.strip() if sep else whole, complete=ev.kind != "frame" or bool(d.get("is_complete")),
                         hz=round(float(d.get("freq_hz") or 0)), snr=d.get("snr_db"), speed=d.get("submode_name") or "")

    def _on_text(self, ch: Channel, ev: TextEvent) -> None:
        """One normalized event from a message link (JS8Call, JF8Call, ...)."""
        if ev.kind in ("frame", "directed", "spot"):
            self._js8_live(ch, ev)
            if ev.kind == "frame":
                return
        if ev.kind in ("tx_started", "tx_finished"):
            self.bus.publish("link", link="js8", tx=ev.kind == "tx_started", channel=ch.key)
            if ev.kind == "tx_started":
                self._js8_own_tx(ch)
            return
        if ev.kind == "error":
            self.bus.publish("error", text=f"{ch.name}: {ev.text}")
            return
        if ev.kind == "spot":
            if ev.frm and not self._mine(ev.frm):
                self.store.saw(ev.frm, ch.key)  # heard: CALL can find him (heartbeats, CQs)
                self._js8_hb_ack(ch, ev)
            if ev.frm and self.heard is not None:
                self.heard.observe_js8(ch.key, ev.frm, ev.grid, ev.snr, ev.text)
                self.bus.publish("heard", call=ev.frm, channel=ch.key)
            if ev.text:
                self.bus.publish("monitor", dir="rx", channel=ch.key, src=ev.frm, dst="@HB", path=[], info=ev.text)
            return
        if ev.kind != "directed" or not ev.frm:
            return
        info = (ev.cmd + " " + ev.text).strip()
        if ev.cmd != "HEARTBEAT" and (self._ours(ev.frm) or self._ours(ev.to)):
            self.hold.touch(ch.key, f"{ev.frm} -> {ev.to}")
        if ev.to and not ev.to.startswith("@") and ev.cmd != "HEARTBEAT" and base_call(ev.to) != base_call(ch.call):
            self._js8_busy[ch.key] = time.time()  # others messaging: hold heartbeat acks
        self.bus.publish("monitor", dir="rx", channel=ch.key, src=ev.frm, dst=ev.to or "*", path=[], info=info)
        if self.heard is not None:
            self.heard.observe_js8(ch.key, ev.frm, ev.grid, ev.snr, info)
            self.bus.publish("heard", call=ev.frm, channel=ch.key)
        if not self._mine(ev.frm):
            self.store.saw(ev.frm, ch.key)  # heard, whoever he was talking to: CALL can find him
        if self._maybe_hello(ch, ev.frm, ev.text):
            return
        if not ev.to or ev.to.startswith("@") or base_call(ev.to) != base_call(ch.call) or self._mine(ev.frm):
            return
        link = self.links.get(ch.key)
        if ev.cmd == "MSG":  # JS8 MSG: stored for pickup. JS8Call ACKs it itself; others get a short reply from us
            body = ev.text
            if body.startswith("TO:"):
                to, _, body = body[3:].partition(" ")
                body = f"{to} {body}"
            r = self.engine.handle(ev.frm, f"MSG {body}", tier="aprs", channel=ch.key)
            self._events(r, ev.frm, ch)
            self.bus.publish("aprs_in", call=ev.frm, text="MSG " + ev.text, channel=ch.key)
            if link and not link.p.app_acks_msg and self._rate_ok(ev.frm, time.time()):
                self._js8_send(ch, ev.frm, "ACK MSG STORED")
            return
        text = ev.text
        if ev.cmd and ev.cmd not in AUTO_REPLIED and self.calls.waiting_on(ev.frm, ch.key):
            text = info  # "QSL 1900Z", "NO", "73" from a ham we're waiting on (his CALL answer, a relay): ours, whole line
        elif ev.cmd:  # SNR?, GRID?, HEARTBEAT, ACK...: the program's own business
            if ev.cmd in AUTO_REPLIED:
                mode = link.p.app_answers if link else "all"
                if mode == "all" or (mode == "at-form" and ev.at_form):  # it answers by itself: remember, to show it
                    q = self._js8_asked.setdefault(ch.key, [])
                    q.append((time.time(), ev.frm, ev.cmd, ev.snr))
                    del q[:-8]
                else:  # e.g. JF8Call hearing JS8Call's "SNR?": nobody would answer, so HAMLET does
                    self._answer_js8_query(ch, ev)
            return
        if not self._rate_ok(ev.frm, time.time()):
            return
        # Part 97 §97.221(c): on 14.078 we only ever *reply* to a human-initiated directed query.
        r = self.engine.handle(ev.frm, text, tier="aprs", channel=ch.key)
        if r.text:
            self._js8_send(ch, ev.frm, r.text)
        self._events(r, ev.frm, ch)

    # ---------------------------------------------------------------- keyboard modes (fldigi)
    def _make_keyboard(self, ch: Channel):
        from .keyboard import KeyboardLink, load_profile
        user_dir = [self.cfg.path.parent / "profiles"] if self.cfg.path else []
        prof = load_profile(ch.driver, user_dir)

        def state(up: bool) -> None:
            self.bus.publish("link", link="keyboard", up=up, channel=ch.key, program=prof.name)

        from .keyboard import HeardScanner
        scan = HeardScanner(repeat=ch.preset == "cw")

        def rx(chars: str) -> None:
            self.kb_text[ch.key] = (self.kb_text.get(ch.key, "") + chars)[-8000:]  # for the Operate window
            self._scan_kb_hello(ch, chars)
            for frm, to in scan.feed(chars):  # the map and CALL: who's on, whoever he's working
                if self._mine(frm):
                    continue
                line = scan.context.get(frm, "")
                cq = not to and re.search(r"\bCQ\b", line, re.I)
                self.bus.publish("monitor", dir="rx", channel=ch.key, src=frm, dst=to or ("CQ" if cq else "*"),
                                 path=[], info=line[:200])  # someone else's over: shown, never answered
                if self.heard is not None:
                    self.heard.observe_direct(ch.key, ch.band, frm, "keyboard", text=f"{ch.mode}: " + (f"working {to}" if to else "on the air"))
                    if to:
                        self.heard.talk(ch.key, frm, to)
                    self.bus.publish("heard", call=frm, channel=ch.key)
                self.store.saw(frm, ch.key)
            self.bus.publish("keyboard_rx", channel=ch.key, text=chars)

        return KeyboardLink(prof, ch.preset, ch.call, lambda o: self._on_over(ch, o),
                            url=ch.url or f"http://{ch.host}:{ch.api_port}/", carrier=ch.carrier,
                            on_state=state, on_rx=rx, on_backlog=lambda t: self.kb_text.setdefault(ch.key, t[-8000:]),
                            rsid=ch.rsid, on_detect=lambda d, text: (self.store.log(ch.key, "rsid", text),
                                                                     self.bus.publish("rsid", channel=ch.key, text=text, detected=d)))

    def _on_over(self, ch: Channel, over) -> None:
        """A whole over addressed to us on a keyboard mode: `W4ERJ DE K1ABC <text> K`."""
        frm, text = over.frm, over.text
        self.bus.publish("monitor", dir="rx", channel=ch.key, src=frm, dst=ch.call, path=[], info=text)
        self.hold.touch(ch.key, f"{frm} -> {ch.call}")
        if self._mine(frm) or self._maybe_hello(ch, frm, text):
            return
        if self.heard is not None:
            self.heard.observe_direct(ch.key, ch.band, frm, "keyboard", text=f"{ch.mode}: {text}")
            self.bus.publish("heard", call=frm, channel=ch.key)
        self.store.saw(frm, ch.key)
        if not self._rate_ok(frm, time.time()):
            return
        r = self.engine.handle(frm, text, tier=ch.tier, channel=ch.key)
        self._events(r, frm, ch)
        if r.text:
            asyncio.get_running_loop().create_task(self.keyboard_send(ch, frm, r.text))

    def keyboard_ready(self, ch: Channel) -> tuple[bool, str]:
        """Is the radio where this keyboard channel needs it (frequency and sideband)?"""
        from .guard import mhz
        link = self.keyboards.get(ch.key)
        if not link or not link.up:
            return False, (link.error if link and link.error else "fldigi isn't running")
        real = self.guard.actual_mhz(ch)
        near = ch.freq_near(real)
        want = near[0] if near else mhz(ch.freq)
        if real is not None and want is not None and abs(real - want) > 0.002:
            return False, f"radio is on {real:.4f} MHz, not this mode's {want:g} MHz"
        mode = (self.actual_mode(ch) or "").upper()
        side = (near[1] if near else "") or "USB"
        if mode and side not in mode:
            return False, f"radio is in {mode}, this mode needs {side}"
        if link.detected:
            return True, f"{ch.mode} on {link.detected['modem']} at {link.detected['carrier']} Hz (RSID)"
        return True, f"{ch.mode} on {link.modem}"

    # ---------------------------------------------------------------- HAMLET HELLO: finding other hamlets
    def hello_ready(self, ch: Channel) -> tuple[bool, str]:
        if ch.kind in ("js8", "keyboard"):
            return self.operate_ready(ch)
        if ch.kind == "packet":
            if not self.dw_ok(ch):
                return False, "the TNC (Direwolf) isn't connected"
            real = self.guard.actual_mhz(ch)
            near = ch.freq_near(real)
            if real is not None and near and abs(real - near[0]) > 0.002:
                return False, f"radio is on {real:.4f} MHz, not this mode's {near[0]:g} MHz"
            return True, "ready"
        return False, "HELLO goes out on JS8, fldigi and packet"

    async def send_hello(self, key: str) -> tuple[bool, str]:
        """The operator announces this hamlet and asks who else is there (attended)."""
        from .hello import probe_text
        ch = self.cfg.channel(key)
        if self.cfg.listen_only or ch.receive_only:
            return False, "this mode is receive-only"
        self.guard.activity()
        ok, why = self.hello_ready(ch)
        if not ok:
            return False, why
        text = probe_text(self.cfg, ch)
        if ch.kind == "js8":
            ok = self._js8_send(ch, "@ALLCALL", text, kind="sysop")
        elif ch.kind == "keyboard":
            asyncio.get_running_loop().create_task(self.keyboard_send(ch, "", text, kind="sysop", raw=True))
        else:
            ok = self._send_ui(ch, "HAMLET", text.encode("ascii", "replace"), kind="sysop") == "sent"
        if ok:
            self._hello_sent = getattr(self, "_hello_sent", {})
            self._hello_sent[key] = time.time()
            self.bus.publish("hello", channel=key, dir="tx", probe=True, text=text)
        return (True, "HELLO sent: other hamlets answer within a minute or so") if ok else (False, "not sent (see Activity)")

    def _scan_kb_hello(self, ch: Channel, chars: str) -> None:
        from .hello import complete_at
        buf = (self._kb_hello.get(ch.key, "") + chars)[-600:]
        found = complete_at(buf)
        for h, end in found:
            self._on_hello(ch, h.call, h)
        if found:
            buf = buf[found[-1][1]:]
        self._kb_hello[ch.key] = buf

    def _maybe_hello(self, ch: Channel, frm: str, text: str) -> bool:
        from .hello import parse
        h = parse(text)
        if h is None:
            return False
        self._on_hello(ch, frm or h.call, h)
        return True

    def _on_hello(self, ch: Channel, frm: str, h) -> None:
        frm = (frm or h.call or "").upper()
        if not frm or self._mine(frm) or base_call(frm) == base_call(ch.call):
            return
        now = time.time()
        dup = (ch.key, base_call(frm), h.probe)
        self._hello_seen = {k: t for k, t in getattr(self, "_hello_seen", {}).items() if now - t < 20}
        if dup in self._hello_seen:  # fldigi: the same line arrives as an over and in the raw text
            return
        self._hello_seen[dup] = now
        p = self.peers.setdefault(base_call(frm), {"call": frm, "first": now})
        heard_us = any(base_call(x) == base_call(ch.call) for x in h.heard)
        p.update(call=frm, grid=h.grid or p.get("grid", ""), modes=h.modes or p.get("modes", []), channel=ch.key,
                 net=self.net_of(ch.key), last=now, linked=heard_us or p.get("linked", False))
        if self.heard is not None:
            with contextlib.suppress(Exception):
                self.heard.observe_hamlet(ch.key, ch.band, frm, h.grid, h.modes)
        self.bus.publish("hello", channel=ch.key, dir="rx", call=frm, probe=h.probe, grid=h.grid, modes=h.modes,
                         linked=heard_us, text=f"{frm} {'asks who is there' if h.probe else 'answered'}"
                                                f"{' (' + h.grid + ')' if h.grid else ''} on {ch.name}")
        if not h.probe:
            return
        key = (ch.key, base_call(frm))
        if now - self._hello_answered.get(key, 0) < 600:  # one answer per prober per 10 minutes
            return
        self._hello_answered[key] = now
        asyncio.get_running_loop().create_task(self._answer_hello(ch, frm))

    async def _answer_hello(self, ch: Channel, frm: str) -> None:
        from .hello import answer_text
        await asyncio.sleep(random.uniform(*self.hello_delay))
        text = answer_text(self.cfg, ch, frm)
        if ch.kind == "js8":
            ok = self._js8_send(ch, frm, text, kind="reply")
        elif ch.kind == "keyboard":
            ok = await self.keyboard_send(ch, frm, text, kind="reply")
        elif ch.kind == "packet":
            ok = self._send_ui(ch, frm, text.encode("ascii", "replace"), kind="reply") == "sent"
        else:
            ok = False
        if ok:
            self.bus.publish("hello", channel=ch.key, dir="tx", probe=False, call=frm, text=f"answered {frm}'s HELLO")

    # ---------------------------------------------------------------- Operate window (sysop chatting on JS8 / fldigi)
    def operate_ready(self, ch: Channel) -> tuple[bool, str]:
        if ch.kind == "keyboard":
            return self.keyboard_ready(ch)
        if ch.kind == "aprs":
            if not self.kiss_up:
                return False, "Direwolf isn't connected"
            if ch.key in self.guard.inactive:
                return False, f"its radio is on another mode ({self.guard.inactive[ch.key]})"
            return True, "ready"
        from .js8 import on_js8_dial
        link = self.links.get(ch.key)
        if not link or not link.up:
            return False, "JS8 program isn't connected"
        real = self.guard.actual_mhz(ch)
        if real is not None and not on_js8_dial(real):
            return False, f"radio is on {real:.4f} MHz, not a JS8 frequency"
        return True, "ready"

    async def operate_send(self, key: str, to: str, text: str) -> tuple[bool, str]:
        """The sysop typed this in the Operate window: it counts as being at the console (attended)."""
        ch = self.cfg.channel(key)
        to, text = to.strip().upper(), " ".join(text.split())
        if not text:
            return False, "nothing to send"
        if self.cfg.listen_only or ch.receive_only:
            return False, "this mode is receive-only"
        self.guard.activity()
        ok, why = self.operate_ready(ch)
        if not ok:
            return False, why
        if ch.kind == "js8":
            if not self._js8_send(ch, to or "@ALLCALL", text, kind="sysop"):
                return False, "not sent (see Activity)"
            return True, "queued in JF8Call"
        if ch.kind == "aprs":  # one station at a time, retried until his radio acks, like every APRS message
            if not to:
                return False, "an APRS message goes to one station: pick it first"
            parts = aprs.chunk(text)
            for p in parts:
                self.queue_aprs(ch, to, p, kind="sysop")
            return True, "sending" + (f" in {len(parts)} messages" if len(parts) > 1 else "") + ": retried until his radio acks"
        # fldigi: addressed overs are framed the ham way; free text (a CQ) goes as typed, with our call added if missing
        if not to and ch.call.upper() not in text.upper():
            text = f"{text} de {ch.call}"
        asyncio.get_running_loop().create_task(self.keyboard_send(ch, to, text, kind="sysop", raw=not to))
        return True, "sending"

    async def operate_stop(self, key: str) -> None:
        """STOP TX: abort the program's transmission and drop PTT at the radio, whatever keyed it."""
        ch = self.cfg.channel(key)
        if ch.kind == "aprs":  # nothing long to abort: drop what's still queued on this mode
            for dest, q in list(self.outbox.items()):
                for m in [m for m in q if m.channel.key == key]:
                    q.remove(m)
                    self.bus.publish("aprs_failed", call=dest, text=m.text, reason="cancelled from Operate")
            return
        link = self.keyboards.get(ch.key)
        if link is not None:
            with contextlib.suppress(Exception):
                await link.call("abort")
        if self.rig_ptt_off is not None:
            with contextlib.suppress(Exception):
                await self.rig_ptt_off()
        self.bus.publish("guard", channel=ch.key, kind="sysop", state=self.guard.state(), text="STOP TX from the console")

    async def keyboard_send(self, ch: Channel, to: str, text: str, kind: str = "reply", raw: bool = False) -> bool:
        from .cwid import ptt_for
        from .keyboard import frame_reply
        ok, why = self.keyboard_ready(ch)
        if not ok:
            self.bus.publish("guard", channel=ch.key, kind=kind, state=self.guard.state(), text=f"not sent: {why}")
            return False
        over = text + "\n" if raw else frame_reply(to, ch.call, text)
        if not self._allowed(ch, kind, over.encode("utf-8", "replace")):
            return False
        ptt = ptt_for(ch.ptt)
        if ptt is None:
            self.bus.publish("error", text=f"{ch.name}: HAMLET can't key this radio for fldigi (set ptt = "
                                           "\"RIG 2 localhost:4532\" to key through rigctld)")
            return False
        try:
            await self.keyboards[ch.key].send(over, ptt=ptt)
        except Exception as e:
            self.bus.publish("error", text=f"{ch.name}: {e}")
            return False
        self.bus.publish("monitor", dir="tx", channel=ch.key, src=ch.call, dst=to or "CQ", path=[], info=over.strip())
        return True

    # ---------------------------------------------------------------- AGW side (connected mode)
    async def _agw_loop(self, d) -> None:
        up = self.dw_up[d.index]
        while True:
            try:
                r, w = await asyncio.open_connection(self.cfg.tnc_host, d.agw_port)
                self._aws[d.index], up["agw"] = w, True
                for ch in self.cfg.channels:  # registering makes Direwolf answer connects: not when listen-only
                    if ch.kind == "packet" and not self.cfg.listen_only and self._inst_of(ch)[0] == d.index:
                        self._agw(AgwFrame("X", ch.port, ch.call))
                self._agw(AgwFrame("m"), inst=d.index)  # monitor on: lets us show each outgoing connect attempt
                self.bus.publish("link", link="agw", up=True, dw=d.index)
                dec = AgwDecoder()
                while data := await r.read(4096):
                    for f in dec.feed(data):
                        n = self.cfg.dw_unwire(d.index, f.port)  # this Direwolf's channel -> HAMLET's Direwolf channel
                        ch = self.cfg.from_dw(n, self._on_air)  # -> the radio's mode on the air
                        f.port = ch.port if ch is not None else n
                        self._on_agw(f)
            except OSError:
                pass
            finally:
                if up["agw"]:
                    self.bus.publish("link", link="agw", up=False, dw=d.index)
                up["agw"] = False
                self._aws.pop(d.index, None)
                def mine(port: int) -> bool:  # this Direwolf's sessions end (not VARA's, nor another radio's)
                    c = self.cfg.by_port(port)
                    return c is not None and c.uses_direwolf and self._inst_of(c)[0] == d.index
                for k in [k for k, s in self.sessions.items() if mine(s.port)]:
                    self.sessions.pop(k)
                for k in [k for k, s in self.terms.items() if mine(s.port)]:
                    self.terms.pop(k)
            await asyncio.sleep(3)

    def _agw_inst(self, port: int) -> int:
        ch = self.cfg.by_port(port)
        return self._inst_of(ch)[0] if ch is not None and ch.uses_direwolf else 0

    def _agw(self, f: AgwFrame, inst: int | None = None) -> None:
        ch = self.cfg.by_port(f.port)
        if ch is not None and ch.uses_direwolf:  # HAMLET's port for the mode -> its Direwolf and channel there
            idx, local = self._inst_of(ch)
            f = AgwFrame(f.kind, local, f.call_from, f.call_to, f.data, f.pid)
        else:
            idx = inst if inst is not None else 0
        aw = self._aws.get(idx)
        if aw:
            aw.write(pack(f))

    def _agw_data(self, port: int, own: str, remote: str, text: str, kind: str = "reply") -> bool:
        data = (text.replace("\r\n", "\r").replace("\n", "\r") + "\r").encode("utf-8", "replace")
        ch = self.cfg.by_port(port)
        if ch is not None and not self._allowed(ch, kind, data):
            return False
        self._agw(AgwFrame("D", port, own, remote, data, pid=0xF0))
        return True

    def _say(self, port: int, own: str, remote: str, text: str, kind: str = "reply") -> bool:
        """Send text to a connected station, whatever carries the session (Direwolf AX.25 or a VARA modem)."""
        ch = self.cfg.by_port(port)
        if ch is not None and ch.kind == "vara":
            data = (text.replace("\r\n", "\r").replace("\n", "\r") + "\r").encode("utf-8", "replace")
            if not self._allowed(ch, kind, data):
                return False
            return self.vara[ch.key].send(data)
        return self._agw_data(port, own, remote, text, kind)

    def _on_agw(self, f: AgwFrame) -> None:
        remote, own = f.call_from.upper(), f.call_to.upper()
        ch = self.cfg.by_port(f.port)
        if f.kind == "T":  # a frame Direwolf just transmitted (monitoring)
            m = re.search(r"Fm (\S+) To (\S+)[^<]*<SABM", _txt(f.data))
            if m and (f.port, m[2].upper()) in self._pending_out:
                key = (f.port, m[2].upper())
                self._attempts[key] = self._attempts.get(key, 0) + 1
                n = self._attempts[key]
                self.bus.publish("term", call=key[1], state="attempt", attempt=n,
                                 text=f"... calling {key[1]} (attempt {n})")
            return
        if f.kind == "Y":
            fut = self._outstanding.pop((f.port, remote), None) or self._outstanding.pop((f.port, own), None)
            if fut and not fut.done():
                fut.set_result(int.from_bytes(f.data[:4] or b"\0", "little"))
        elif f.kind == "C":
            ours = connect_is_ours(f.data, (f.port, remote) in self._pending_out)
            log.info("AGW connected port %s %s<->%s (%s): %s", f.port, own, remote, "our call" if ours else "called in",
                     _txt(f.data).strip(" \r\n\0"))
            if not ours and (f.port, remote) in self._pending_out:  # they called in while we were calling them
                self._pending_out.discard((f.port, remote))
                self._attempts.pop((f.port, remote), None)
                self.bus.publish("term", call=remote, text=f"*** {remote} connected to your hamlet instead (see Sessions)",
                                 state="down")
            if ours:
                self._pending_out.discard((f.port, remote))
                self._attempts.pop((f.port, remote), None)
                self.terms[remote] = TermSession(f.port, own)
                self.bus.publish("term", call=remote, text=f"*** CONNECTED to {remote}", state="up")
            elif ch is not None and ch.key in self.guard.inactive:  # its radio is on another mode: hang up
                self._agw(AgwFrame("d", f.port, own, remote))
                self.bus.publish("guard", channel=ch.key, kind="connect", text=f"{remote} connected on {ch.name}, "
                                 f"but {self.guard.inactive[ch.key]}: disconnected", state=self.guard.state())
            else:
                key = ch.key if ch else str(f.port)
                self.sessions[remote] = PktSession(f.port, own, key)
                self.store.saw(remote, key)
                self.bus.publish("session", call=remote, channel=key, state="up")
                r = self.engine.handle(remote, "?", tier="menu", channel=key)
                grid = f" ({self.cfg.grid})" if self.cfg.grid else ""
                self._say(f.port, own, remote, f"{own} HAMLET de {self.cfg.call}{grid}\n{r.text}")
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
            log.info("AGW disconnected port %s %s<->%s: %s", f.port, own, remote, _txt(f.data).strip(" \r\n\0"))
            if (f.port, remote) in self._pending_out and remote not in self.terms:
                n = self._attempts.pop((f.port, remote), 0)
                why = (f"*** No answer from {remote}" + (f" after {n} attempts" if n else "")
                       if b"RETRYOUT" in f.data or n else f"*** Connect to {remote} cancelled")
                self.bus.publish("term", call=remote, text=why, state="down")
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
                self._say(s.port, s.own, remote, "*** Chat ended. ? for the menu.")
                self.bus.publish("chat", call=remote, text="(left chat)", dir="sys")
            elif line:
                self.bus.publish("chat", call=remote, text=line, dir="in")
                if self.guard.state() != "attended":
                    self.bus.publish("attend_warn", text=f"{remote} is chatting with you. Click to stay attended.",
                                     lapse_in=0)
            return
        if not line:
            return
        ch = self.cfg.channel(s.channel) if s.channel in {c.key for c in self.cfg.channels} else None
        r = self.engine.handle(remote, line, tier="menu", channel=s.channel)
        if r.text:
            now = time.time()
            if r.text == s.last_reply and now - s.last_reply_ts < 60 and not r.bye:
                pass  # the same answer is (probably) still on its way at 300 baud: don't pile another on
            else:
                s.last_reply, s.last_reply_ts = r.text, now
                self._say(s.port, s.own, remote, r.text)
        if ch:
            self._events(r, remote, ch)
        if r.bye:
            asyncio.get_running_loop().create_task(self._drain_and_disconnect(s.port, s.own, remote))

    async def _drain_and_disconnect(self, port: int, own: str, remote: str, limit: float = 30) -> None:
        """Wait until Direwolf (or the VARA modem) has delivered our last text, then hang up."""
        end = time.time() + limit
        ch = self.cfg.by_port(port)
        if ch is not None and ch.kind == "vara":
            link = self.vara[ch.key]
            await asyncio.sleep(0.2)
            while time.time() < end and link.connected and link.buffer > 0:
                await asyncio.sleep(0.5)
            link.disconnect()
            return
        while time.time() < end and self._agw_inst(port) in self._aws:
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

    def sessions_on_channels(self, keys: set) -> list[str]:
        return [c for c, s in self.sessions.items() if s.channel in keys]

    async def end_session(self, call: str, why: str = "") -> None:
        """Close a connected packet visitor (the radio is leaving for another mode)."""
        s = self.sessions.get(call)
        if s is None:
            return
        with contextlib.suppress(Exception):
            self._say(s.port, s.own, call, f"*** {self.cfg.call}: {why or 'closing'}. 73")
        self._agw(AgwFrame("d", s.port, s.own, call))

    # --- sysop chat & terminal (driven from the console)
    async def chat_accept(self, call: str) -> None:
        s = self.sessions[call.upper()]
        s.mode = "chat"
        self.pages.pop(call.upper(), None)
        who = self.cfg.sysop or self.cfg.call
        self._say(s.port, s.own, call.upper(), f"*** {who} is on the keyboard. Go ahead. (/EXIT ends chat)", kind="sysop")
        self.bus.publish("chat", call=call.upper(), text="(chat started)", dir="sys")

    async def chat_say(self, call: str, text: str) -> None:
        s = self.sessions[call.upper()]
        if s.mode != "chat":  # typing to a connected visitor resumes the chat (e.g. after 'stepped away')
            s.mode = "chat"
            self.pages.pop(call.upper(), None)
            who = self.cfg.sysop or self.cfg.call
            text_out = f"*** {who} is back. Go ahead. (/EXIT ends chat)\n{text}"
            self.bus.publish("chat", call=call.upper(), text="(chat resumed)", dir="sys")
        else:
            text_out = text
        self._say(s.port, s.own, call.upper(), text_out, kind="sysop")
        self.bus.publish("chat", call=call.upper(), text=text, dir="out")

    async def term_connect(self, port: int, call: str, via: list[str] | None = None, bw: int | None = None) -> None:
        """Connect out from the Terminal; via = digipeaters to go through (e.g. ["KP2L-10"]), at most 7.
        bw (VARA HF): this call's bandwidth, never wider than the mode's own (the guard judges the segment by that)."""
        ch = self.cfg.by_port(port)
        if not ch:
            raise KeyError(f"no channel on port {port}")
        if ch.key in self.guard.inactive:  # one mode per radio: the Terminal follows the Dashboard
            raise ValueError(f"{ch.name} is off ({self.guard.inactive[ch.key]}). Press Go on {ch.name} on the "
                             "Dashboard first, or call on the mode the radio is on.")
        if bw:
            if ch.kind != "vara" or ch.band != "hf":
                raise ValueError("a bandwidth choice is for VARA HF only")
            if bw not in (500, 2300, 2750):
                raise ValueError("VARA bandwidth must be 500, 2300 or 2750")
            if bw > ch.bw:
                raise ValueError(f"{ch.name} is set up for {ch.bw} Hz; to call at {bw} Hz, set the mode's bandwidth "
                                 f"to {bw} in Setup → Radios (the compliance guard checks the band edges with it)")
        call = call.upper()
        from .config import _CALL
        via = [v.strip().upper() for v in (via or []) if v.strip()]
        for c in [call, *via]:
            if not _CALL.match(c):
                raise ValueError(f"{c} isn't a callsign (e.g. K1AJD-7)")
        if len(via) > 7:
            raise ValueError("at most 7 digipeaters (1 or 2 is usual)")
        if via and ch.kind == "vara":
            raise ValueError("VARA connects direct: no digipeaters")
        busy = self._radio_busy(ch, call)
        if busy:  # one conversation per radio: two links on one HF channel step on each other's retries
            raise ValueError(f"Not calling {call}: {busy}. One station at a time per radio: disconnect (or cancel) "
                             "that one first.")
        if not self._allowed(ch, "sysop", call.encode()):
            return
        if ch.kind == "vara":
            link = self.vara[ch.key]
            if not link.up:
                self.bus.publish("term", call=call, text=f"*** {ch.name}: the VARA modem isn't running", state="down")
                return
            if link.connected:
                self.bus.publish("term", call=call, text=f"*** {ch.name} is busy with {link.connected}", state="down")
                return
            self._pending_out.add((port, call))
            link.listen(False)  # don't answer someone else while we're calling
            if bw and bw != ch.bw:  # this call only: the mode's bandwidth comes back when the link ends
                link.cmd(f"BW{bw}")
                self.vara_state[ch.key]["bw_now"] = bw
            link.connect(call)
            self.bus.publish("term", call=call, text=f"*** Calling {call} over {ch.name}...", state="connecting")
            return
        self._pending_out.add((port, call))
        if via:  # AGW 'v': connect through digipeaters; data = count, then 10-byte calls
            data = bytes([len(via)]) + b"".join(v.encode("ascii")[:9].ljust(10, b"\0") for v in via)
            self._agw(AgwFrame("v", port, ch.call, call, data))
        else:
            self._agw(AgwFrame("C", port, ch.call, call))
        how = f" via {', '.join(via)}" if via else ""
        self.bus.publish("term", call=call, text=f"*** Connecting to {call}{how} on {ch.name}...", state="connecting")

    async def term_send(self, call: str, text: str) -> None:
        t = self.terms[call.upper()]
        self._say(t.port, t.own, call.upper(), text, kind="sysop")
        self.bus.publish("term", call=call.upper(), text=text + "\n", dir="out")

    async def term_close(self, call: str, abort: bool = False) -> None:
        call = call.upper()
        t = self.terms.get(call)
        vch = self.cfg.by_port(t.port) if t else next(
            (self.cfg.by_port(p) for p, c in self._pending_out if c == call), None)
        if vch is not None and vch.kind == "vara":
            self.vara[vch.key].disconnect(abort=abort or t is None)
            return
        if t:
            self._agw(AgwFrame("d", t.port, t.own, call))
            return
        for port, c in list(self._pending_out):  # still calling: cancel the attempt
            if c == call:
                ch = self.cfg.by_port(port)
                self._agw(AgwFrame("d", port, ch.call if ch else self.cfg.call, call))

    def _radio_busy(self, ch: Channel, call: str = "") -> str:
        """Why `ch`'s radio can't take another connection now ('' if it can): a Terminal link, a visitor, or a call
        still being placed, on this channel or another mode of the same radio."""
        ports = {ch.port} | {c.port for c in self._siblings(ch)}
        for other, s in list(self.terms.items()):
            if s.port in ports and other != call:
                return f"already connected to {other}"
        for port, other in list(self._pending_out):
            if port in ports and other != call:
                return f"still calling {other}"
        for other, s in list(self.sessions.items()):
            if s.port in ports and other != call:
                return f"{other} is connected to your hamlet on this radio"
        return ""

    # ---------------------------------------------------------------- VARA side (XARA or another VARA modem)
    def _siblings(self, ch: Channel) -> list[Channel]:
        """Other channels on the same radio (same sound card)."""
        from .audio_share import card_of
        mine = card_of(ch.audio) or ch.audio
        return [c for c in self.cfg.channels if c.key != ch.key and c.audio and (card_of(c.audio) or c.audio) == mine]

    def _vara_decision(self, ch: Channel) -> tuple[bool, str]:
        """May this VARA channel answer calls right now?"""
        link = self.vara[ch.key]
        if not link.up:
            return False, "the VARA modem isn't running"
        real = self.guard.actual_mhz(ch)
        near = ch.freq_near(real)
        if real is not None and not 1.8 <= real <= 30:
            return False, f"radio is on {real:.4f} MHz: VARA HF needs an HF frequency"
        # Off its saved frequencies (a hub's 3.596, a VarAC working slot): fine when VARA is the radio's mode (its
        # other modes are off, or it has none); the guard below still decides whether answering is allowed there
        # unattended. Otherwise the radio is probably parked for another mode (JS8 on 7.078): keep quiet there.
        off_list = real is not None and near is not None and abs(real - near[0]) > 0.003
        chosen = all(s.key in self.guard.inactive for s in self._siblings(ch))
        if off_list and not chosen:
            return False, f"radio is on {real:.4f} MHz, not on any of this mode's frequencies ({ch.freq})"
        mode = (self.actual_mode(ch) or "").upper()
        if mode and "USB" not in mode:
            return False, f"radio is in {mode}, VARA needs USB"
        d = self.guard.evaluate(ch, "reply")
        if not d.allow:
            return False, d.rule
        sib = {c.port: c for c in self._siblings(ch)}
        for call, s in list(self.sessions.items()) + list(self.terms.items()):
            if s.port in sib:
                return False, f"{call} is connected on {sib[s.port].name} (same radio)"
        for port, call in self._pending_out:
            if port in sib or port == ch.port:
                return False, f"calling {call}"
        return True, f"answering VARA calls ({d.rule})"

    def _vara_tick(self) -> None:
        for key, link in self.vara.items():
            ch = self.cfg.channel(key)
            st = self.vara_state[key]
            if link.connected:
                ok, why = False, f"connected with {link.connected}"
            else:
                ok, why = self._vara_decision(ch)
            link.listen(ok)
            if (st["listening"], st["why"]) != (ok, why):
                st.update(listening=ok, why=why)
                self.bus.publish("vara", channel=key, listening=ok, text=why)
        # Direwolf stops accepting connects on a radio while VARA holds it, and takes them again afterwards
        busy = {c.port: c for key, link in self.vara.items() if link.connected
                for c in self._siblings(self.cfg.channel(key)) if c.kind == "packet"}
        for port, c in busy.items():
            if (port, c.call) not in self._dw_paused:
                self._dw_paused.add((port, c.call))
                self._agw(AgwFrame("x", port, c.call))
        for port, call in list(self._dw_paused):
            if port not in busy:
                self._dw_paused.discard((port, call))
                if not self.cfg.listen_only:
                    self._agw(AgwFrame("X", port, call))

    async def _vara_loop(self) -> None:
        while True:
            self._vara_tick()
            self._id_tick()
            await asyncio.sleep(self.vara_check_s)

    # --- station identification (§97.119): XARA IDs only as a session closes; long sessions need more
    def _id_tick(self) -> None:
        now = time.time()
        for key, link in self.vara.items():
            if not link.connected or key in self._iding:
                continue
            since = now - self._last_id.get(key, now)
            if since < self.id_every_s:
                continue
            st = self.vara_state[key]
            just_sent = not st["ptt"] and now - self._ptt_off.get(key, 0) < 1.5  # our turn just ended
            if just_sent or since >= self.id_every_s + self.id_grace_s:
                asyncio.get_running_loop().create_task(self._do_id(self.cfg.channel(key), "10-minute ID"))

    async def _do_id(self, ch: Channel, why: str) -> None:
        from .cwid import ptt_for
        link = self.vara[ch.key]
        self._iding.add(ch.key)
        try:
            if ptt_for(ch.ptt) is None:  # can't key it ourselves: end the session; XARA identifies as it closes
                if link.connected:
                    self._say(ch.port, ch.call, link.connected,
                              "*** Station ID time (10 min): closing so the modem can identify. Please reconnect.",
                              kind="unprompted")
                    await self._drain_and_disconnect(ch.port, ch.call, link.connected, limit=20)
                self._last_id[ch.key] = time.time()
                return
            await self.cw_sender(ch, self.cfg.call)
            self._last_id[ch.key] = time.time()
            self.store.log(ch.key, "id", f"CW ID {self.cfg.call} ({why})")
            self._vara_monitor(ch, f"CW ID {self.cfg.call} ({why})", d="tx", src=self.cfg.call, dst="ID")
        except Exception as e:
            self._last_id[ch.key] = time.time()  # don't hammer; try again next interval
            self.bus.publish("error", text=f"{ch.name}: CW ID failed: {e}")
        finally:
            self._iding.discard(ch.key)

    async def _cw_send(self, ch: Channel, text: str) -> None:
        from .audio_share import device_for, shared
        from .cwid import ptt_for, send_id
        from .hostos import is_alsa_name
        dev = device_for(ch) if shared(self.cfg) and is_alsa_name(ch.audio) else ch.audio
        await send_id(text, dev, ptt_for(ch.ptt))

    def _vara_dial(self, ch: Channel) -> float | None:
        from .guard import mhz
        real = self.guard.actual_mhz(ch)
        return real if real is not None else mhz(ch.freq)

    def _vara_cq_bw(self, ch: Channel) -> int:
        """VarAC's code of behaviour: 500 Hz on the calling frequencies and their slots (never wider than the mode)."""
        from .vara import on_varac_calling
        return 500 if ch.bw > 500 and on_varac_calling(self._vara_dial(ch)) else ch.bw

    async def varac_beacon(self, ch: Channel, manual: bool = False) -> tuple[bool, str]:
        """A VarAC advanced beacon (call + grid) as a KISS broadcast through the modem, then a CW ID.
        Manual: refused while the frequency is busy. Scheduled: attended only, after 30 s of clear frequency."""
        from .vara import varac_beacon_payload
        link = self.vara.get(ch.key)
        if link is None or not link.up:
            return False, "the VARA modem isn't running"
        if link.connected:
            return False, f"in a session with {link.connected}"
        if not link.kiss_port:
            return False, "this VARA mode has no KISS port (kiss_port)"
        st = self.vara_state.get(ch.key, {})
        if st.get("busy"):
            return False, "the frequency is busy: try again in a moment"
        if not manual:
            if self.guard.state() != "attended":
                return False, "unattended: VarAC beacons only go while you're at the station"
            if time.time() - self._vara_busy_at.get(ch.key, 0) < 30:
                return False, "waiting for 30 s of clear frequency"
        try:
            payload = varac_beacon_payload(ch.call, self.cfg.grid)
        except ValueError as e:
            return False, str(e)
        if not self._allowed(ch, "beacon", payload):
            return False, "refused by the compliance guard (see the log)"
        bw = self._vara_cq_bw(ch)
        if bw != ch.bw:
            link.cmd(f"BW{bw}")
            st["bw_now"] = bw
        ev = self._ptt_seen[ch.key] = asyncio.Event()
        try:
            await link.kiss_send(2, payload)
        except OSError as e:
            if bw != ch.bw:
                link.cmd(f"BW{ch.bw}")
                st["bw_now"] = ch.bw
            return False, f"couldn't reach the modem's KISS port {link.kiss_port}: {e}"
        text = f"VarAC beacon {payload.decode().strip()[3:9]} ({bw} Hz)"
        self.store.log(ch.key, "beacon", text)
        self._vara_monitor(ch, text, d="tx", src=ch.call, dst="BEACON")

        async def then():
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(ev.wait(), 20)  # sent (PTT off)
            if bw != ch.bw and not link.connected:
                link.cmd(f"BW{ch.bw}")
                st["bw_now"] = ch.bw
            await asyncio.sleep(0.5)
            if not link.connected:
                await self._do_id(ch, "after VarAC beacon")
        asyncio.get_running_loop().create_task(then())
        return True, text

    async def _varac_tick(self, now: float) -> None:
        for ch in self.cfg.channels:
            if ch.kind != "vara" or not ch.varac_every or ch.receive_only or self.cfg.listen_only:
                continue
            if now < self._varac_next.get(ch.key, 0):
                continue
            if self.hold.busy(ch.key, "vara", self._convo_active(ch), now):
                continue  # in conversation: wait (to-do 58)
            ok, _ = await self.varac_beacon(ch)
            if ok:
                self._varac_next[ch.key] = now + ch.varac_every * 60

    def _vara_cq(self, ch: Channel) -> bool:
        """VARA beacon: a CQ frame (callsign and bandwidth only; callers get the microsite), then a CW ID."""
        link = self.vara.get(ch.key)
        if link is None or not link.up or link.connected:
            return False
        ok, why = self._vara_decision(ch)
        if not ok and not why.startswith("answering") and ("radio is" in why or "connected" in why or "calling" in why):
            self.bus.publish("guard", channel=ch.key, kind="beacon", text=why, state=self.guard.state())
            return False
        if not self._allowed(ch, "beacon", None):
            return False
        ev = self._ptt_seen[ch.key] = asyncio.Event()
        bw = self._vara_cq_bw(ch)
        link.cmd(f"CQFRAME {ch.call} {bw}")
        self.store.log(ch.key, "beacon", f"VARA CQ {ch.call} {bw}")
        self._vara_monitor(ch, f"CQ (VARA {bw} Hz beacon)", d="tx", src=ch.call, dst="CQ")

        async def then_id():
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(ev.wait(), 15)  # the CQ has been sent (PTT off)
            await asyncio.sleep(0.5)
            if not link.connected:
                await self._do_id(ch, "after CQ")
        asyncio.get_running_loop().create_task(then_id())
        return True

    def _vara_monitor(self, ch: Channel, text: str, d: str = "rx", src: str = "", dst: str = "") -> None:
        self.bus.publish("monitor", dir=d, channel=ch.key, net=self.net_of(ch.key), src=src or "VARA",
                         dst=dst or ch.call, path=[], info=text)

    def _on_vara(self, ch: Channel, ev) -> None:
        st, link = self.vara_state[ch.key], self.vara[ch.key]
        k = ev.kind
        if k in ("up", "down"):
            st["up"] = k == "up"
            self.bus.publish("link", link=ch.key, up=st["up"], text=ev.text)
            self._vara_tick()
        elif k == "connected":
            remote = link.connected
            self._vara_remote[ch.key] = remote
            self._last_id[ch.key] = time.time()
            self._vara_monitor(ch, ev.text, src=ev.caller, dst=ev.answerer)
            if (ch.port, remote) in self._pending_out:
                self._pending_out.discard((ch.port, remote))
                self.terms[remote] = TermSession(ch.port, ch.call)
                self.bus.publish("term", call=remote, text=f"*** CONNECTED to {remote} (VARA {ev.width})", state="up")
            else:
                self.sessions[remote] = PktSession(ch.port, ch.call, ch.key)
                self.store.saw(remote, ch.key)
                if self.heard is not None and hasattr(self.heard, "observe_direct"):
                    self.heard.observe_direct(ch.key, ch.band, remote, "vara", text="VARA connect")
                    self.bus.publish("heard", call=remote, channel=ch.key)
                self.bus.publish("session", call=remote, channel=ch.key, state="up")
                r = self.engine.handle(remote, "?", tier="menu", channel=ch.key)
                grid = f" ({self.cfg.grid})" if self.cfg.grid else ""
                self._say(ch.port, ch.call, remote, f"{ch.call} HAMLET de {self.cfg.call}{grid}\n{r.text}")
            st["remote"] = remote
            self._vara_tick()
        elif k == "disconnected":
            remote = self._vara_remote.pop(ch.key, "")
            self._vara_monitor(ch, "DISCONNECTED", src=remote or "VARA")
            for port, call in list(self._pending_out):
                if port == ch.port and call not in self.terms:
                    self._pending_out.discard((port, call))
                    self.bus.publish("term", call=call, text=f"*** No answer from {call}", state="down")
            if remote in self.terms and self.terms[remote].port == ch.port:
                self.terms.pop(remote)
                self.bus.publish("term", call=remote, text="*** DISCONNECTED", state="down")
            if remote in self.sessions and self.sessions[remote].port == ch.port:
                s = self.sessions.pop(remote)
                self.engine.end(remote, s.channel)
                self.pages.pop(remote, None)
                self.bus.publish("session", call=remote, channel=s.channel, state="down")
            st["remote"] = ""
            if st.get("bw_now", ch.bw) != ch.bw and ch.bw:  # a Terminal call at another bandwidth: back to the mode's
                link.cmd(f"BW{ch.bw}")
                st["bw_now"] = ch.bw
            st.pop("buffer", None)
            self._vara_tick()
        elif k == "buffer":
            st["buffer"] = int(ev.value)
        elif k == "data":
            remote = link.connected
            if remote in self.terms:
                self.bus.publish("term", call=remote, text=_txt(ev.data))
            elif remote in self.sessions:
                s = self.sessions[remote]
                s.buf += ev.data
                *lines, s.buf = s.buf.replace(b"\n", b"\r").split(b"\r")
                for ln in lines:
                    self._on_line(remote, s, _txt(ln).strip())
        elif k == "ptt":
            st["ptt"] = ev.on
            if not ev.on:
                self._ptt_off[ch.key] = time.time()
                if ch.key in self._ptt_seen:
                    self._ptt_seen.pop(ch.key).set()
            self.bus.publish("link", link=ch.key, tx=ev.on, channel=ch.key)
        elif k == "busy":
            st["busy"] = ev.on
            self._vara_busy_at[ch.key] = time.time()
        elif k == "sn":
            st["sn"] = ev.value
        elif k == "bitrate":  # the modem's own report on how fast it sent / is receiving: not a station heard
            st["bitrate"] = ev.text
            way, words = bitrate_words(ev.text)
            other = link.connected or "VARA"
            if way == "tx" or (not way and not link.connected):
                self._vara_monitor(ch, words, d="tx", src=ch.call, dst=other)
            else:
                self._vara_monitor(ch, words, d="rx", src=other, dst=ch.call)
        elif k == "pending":
            for port, call in self._pending_out:
                if port == ch.port:
                    self.bus.publish("term", call=call, state="attempt", attempt=1, text=f"... calling {call} (VARA)")

    # ---------------------------------------------------------------- callsign lookups (optional, internet)
    async def lookup_call(self, call: str) -> dict | None:
        if self.lookup is None or self.heard is None:
            return None
        res = await asyncio.to_thread(self.lookup.get, call)
        if res:
            self.heard.set_lookup(call, res["grid"], res["source"])
            self.bus.publish("heard", call=call, channel="lookup")
        return res

    async def _lookup_loop(self) -> None:
        while True:
            await asyncio.sleep(20)
            if self.cfg.sim or not self.cfg.lookup_auto or self.heard is None:
                continue  # never look up the simulator's made-up calls
            for call in self.heard.unplaced(24)[:5]:
                try:
                    await self.lookup_call(call)
                except Exception as e:  # never let a lookup hiccup touch the station
                    self.bus.publish("error", text=f"lookup {call}: {e!r}")
                await asyncio.sleep(2)

    # ---------------------------------------------------------------- control state
    async def _guard_loop(self) -> None:
        while True:
            attended = self.guard.state() == "attended"
            lapse = self.guard.lapse_in()
            if attended and lapse < 60 and not self._warned:
                self._warned = True
                self.bus.publish("attend_warn", text=f"Attendance lapses in {int(lapse)} s", lapse_in=lapse)
            if attended != self._attended:
                self._attended, self._warned = attended, False
                st = "attended" if attended else "unattended"
                self.bus.publish("attend", state=st, text=f"station {st}")
            if not attended and self.guard.idle_lapsed():
                self._stepped_away()  # idempotent: a live chat ends when the operator has been idle the full time,
                # not when the console tab is merely hidden (heartbeats stop; the 90 s rule still governs auto TX)
            await asyncio.sleep(1)

    def _stepped_away(self) -> None:
        """Attendance lapsed: end live chats, which need an operator."""
        who = self.cfg.sysop or self.cfg.call
        for call, s in self.sessions.items():
            if s.mode == "chat":
                s.mode = "menu"
                self._say(s.port, s.own, call, f"*** {who} stepped away. Leave a message: MSG <text>", kind="unprompted")
                self.bus.publish("chat", call=call, text="(chat ended: operator away)", dir="sys")

    # ---------------------------------------------------------------- Decoded history
    def monitor_keep_days(self) -> float:
        try:
            return max(0.04, min(30.0, float(self.cfg.console.get("monitor_keep_days", 3))))
        except (TypeError, ValueError):
            return 3.0

    def flush_monitor(self) -> None:
        buf, self._mon_buf = self._mon_buf, []
        if buf:
            self.store.add_monitor(buf)

    async def prune_monitor(self) -> int:
        self.flush_monitor()
        return self.store.prune_monitor(time.time() - self.monitor_keep_days() * 86400)

    async def _monitor_store_loop(self) -> None:
        last_prune = 0.0
        while True:
            await asyncio.sleep(self.mon_flush_s)
            try:
                self.flush_monitor()
                if time.time() - last_prune > 3600:
                    last_prune = time.time()
                    await self.prune_monitor()
            except Exception as e:  # a full disk mustn't stop the station
                self.bus.publish("error", text=f"Decoded history: {e!r}")

    # ---------------------------------------------------------------- beacons (quiet by default)
    def _turn(self, ch, field: str) -> str:
        """This beacon's text: `status`/`beacon` and its `_more` texts take turns."""
        texts = [t for t in [getattr(ch, field)] + list(getattr(ch, field + "_more", []) or []) if t]
        if len(texts) <= 1:
            return getattr(ch, field)
        k = (ch.key, field)
        i = self._beacon_turn.get(k, 0) % len(texts)
        self._beacon_turn[k] = i + 1
        return texts[i]

    async def beacon_now(self, key: str | None = None, manual: bool = False) -> int:
        """Scheduled beacons need an interval; a manual 'send now' just needs beacon text.
        Returns how many went out (the guard or a down TNC can stop them)."""
        sent = 0
        for ch in self.cfg.channels:
            if key and ch.key != key:
                continue
            if ch.status and (ch.status_every or manual):
                sent += self._send_ui(ch, TOCALL, b">" + self._turn(ch, "status").encode("ascii", "replace"),
                                      kind="beacon") == "sent"
            if ch.kind == "vara":
                if ch.beacon_every or manual:
                    sent += bool(self._vara_cq(ch))
                continue
            if ch.kind == "js8":  # an @ALLCALL announcement, sent from the console (JS8 frequencies: attended only)
                if manual and ch.beacon:
                    sent += bool(self._js8_send(ch, "@ALLCALL", ch.beacon, kind="beacon"))
                continue
            if ch.beacon and (ch.beacon_every or manual):
                sent += self._send_ui(ch, "BEACON", self._turn(ch, "beacon").encode("ascii", "replace"), path=[],
                                      kind="beacon") == "sent"
        return sent

    def _last_beacon(self, key: str) -> float:
        rows = self.store._q("SELECT MAX(ts) t FROM log WHERE channel=? AND kind='beacon'", (key,))
        return rows[0]["t"] or 0.0 if rows else 0.0

    async def _beacon_tick(self, now: float) -> None:
        for ch in self.cfg.channels:
            every = ch.status_every or ch.beacon_every
            ready = self.dw_ok(ch) if ch.uses_direwolf else (
                ch.kind == "vara" and ch.key in self.vara and self.vara[ch.key].up and not self.vara[ch.key].connected)
            if not (every and not self.cfg.listen_only and now >= self._next_beacon.get(ch.key, now) and ready):
                continue
            was = ch.key in self.hold.held
            what, why = self.hold.decide(ch.key, ch.kind, self._convo_active(ch), now)
            if what == "hold":
                if not was:
                    self.store.log(ch.key, "hold", f"beacon held: in conversation ({why})")
                    self.bus.publish("hold", channel=ch.key, text=why)
                continue
            if what == "later":  # the slot passed during the chat: skip it, a full interval from the chat's end
                self._next_beacon[ch.key] = max(now + 60, self.hold.last.get(ch.key, now) + every * 60)
                self.store.log(ch.key, "hold", "conversation over: that beacon slot skipped, next in "
                               f"{round((self._next_beacon[ch.key] - now) / 60)} min")
                self.bus.publish("hold", channel=ch.key, text="")
                continue
            if await self.beacon_now(ch.key):
                self.store.log(ch.key, "beacon", "scheduled beacon sent")
            self._next_beacon[ch.key] = now + every * 60  # refused (the guard logged why): next slot, not every minute

    async def _beacon_loop(self) -> None:
        while True:
            now = time.time()
            await self._beacon_tick(now)
            try:
                await self._varac_tick(now)
            except Exception as e:  # never let it stop the beacon loop
                self.bus.publish("error", text=f"VarAC beacon: {e!r}")
            try:
                self.js8_visible_tick(now)
            except Exception as e:  # never let it stop the beacon loop
                self.bus.publish("error", text=f"JS8 heartbeat: {e!r}")
            await asyncio.sleep(1)