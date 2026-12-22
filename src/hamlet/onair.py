"""Radio first: the radios a station has, built from its channels (no config change), and one mode per radio.

A radio is a sound card: every channel on it is one of that radio's modes. The CAT radio is the card [rig] serves
(JS8 channels without a sound card of their own belong to it, because JF8Call/JS8Call use the rig's card). Names come
from [radios.<key>] name = "..." when set, else the rig's name, else the channel's name, else the card.

The Dashboard's Go puts a radio on one mode: it tunes the rig (when it has CAT), starts that mode's program, stops the
radio's other mode programs, and tells the guard the other modes are off (they can't send, not even replies). Direwolf
keeps running for the other radios. The choice is saved in <data>/onair.json and put back after a restart. With no
choice saved, a radio runs every mode, as before.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import re
import shutil
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from .audio_share import card_of

BANDS = [("160 m", 1.8, 2.0), ("80 m", 3.5, 4.0), ("60 m", 5.3, 5.41), ("40 m", 7.0, 7.3), ("30 m", 10.1, 10.15),
         ("20 m", 14.0, 14.35), ("17 m", 18.068, 18.168), ("15 m", 21.0, 21.45), ("12 m", 24.89, 24.99),
         ("10 m", 28.0, 29.7), ("6 m", 50.0, 54.0), ("2 m", 144.0, 148.0), ("1.25 m", 222.0, 225.0), ("70 cm", 420.0, 450.0)]
RIG_MODE = {"USB": "PKTUSB", "LSB": "PKTLSB"}


def band_of(mhz: float) -> str:
    return next((b for b, lo, hi in BANDS if lo <= mhz <= hi), f"{mhz:g} MHz")


def program_of(ch) -> str | None:
    """The service/supervisor program a channel's mode runs in (None: Direwolf, or a program HAMLET doesn't run)."""
    if ch.kind == "vara" and ch.driver == "xara":
        return f"xara-{ch.key}"
    if ch.kind == "keyboard" and ch.driver == "fldigi":
        return f"fldigi-{ch.key}"
    if ch.kind == "js8" and ch.driver == "jf8call":
        return "jf8call"
    return None


def program_label(ch) -> str:
    if ch.kind in ("aprs", "packet"):
        return "Direwolf"
    return {"xara": "XARA", "fldigi": "fldigi", "jf8call": "JF8Call", "js8call": "JS8Call"}.get(ch.driver or "", ch.driver or ch.kind)


def default_name(key: str, chs: list) -> str:
    """A radio's name before the sysop gives it one: '(UV-K6)' from a channel's name, else the sound card."""
    for c in chs:
        m = re.search(r"\(([^()]+)\)\s*$", c.name or "")
        if m and "," not in m[1]:
            return m[1].strip()
    if len(chs) == 1:
        return chs[0].name
    card = key.split("_")[0]
    return {"AllInOneCable": "AIOC radio", "CODEC": "USB CODEC radio"}.get(card, f"Radio on {card}")


def mode_label(ch) -> str:
    from .netmap import mode_name
    return mode_name(ch)


@dataclass
class Radio:
    key: str
    name: str
    cat: bool
    channels: list = field(default_factory=list)  # Channel objects

    def view(self, active: str | None) -> dict:
        modes = []
        for ch in self.channels:
            modes.append({"channel": ch.key, "mode": mode_label(ch), "kind": ch.kind, "name": ch.name,
                          "program": program_label(ch), "service": program_of(ch),
                          "receive_only": ch.receive_only,
                          "freqs": [{"mhz": f, "side": s, "band": band_of(f)} for f, s in ch.freqs]})
        return {"key": self.key, "name": self.name, "cat": self.cat, "modes": modes, "active": active,
                "audio": next((c.audio for c in self.channels if c.audio), ""),
                "ptt": next((c.ptt for c in self.channels if c.ptt), "")}


def _key_for(audio: str) -> str:
    c = card_of(audio)
    if c:
        return c[0] + (f"_{c[1]}" if c[1] else "")
    return re.sub(r"[^A-Za-z0-9]+", "_", audio).strip("_") or "radio"


def radios(cfg) -> list[Radio]:
    rig_key = None
    if cfg.rig and cfg.rig.get("channel"):
        with contextlib.suppress(KeyError):
            rc = cfg.channel(cfg.rig["channel"])
            rig_key = _key_for(rc.audio) if rc.audio else f"ch_{rc.key}"
    groups: dict[str, list] = {}
    for ch in cfg.channels:
        if ch.audio:
            k = _key_for(ch.audio)
        elif ch.kind == "js8" and rig_key:
            k = rig_key
        else:
            k = f"ch_{ch.key}"
        groups.setdefault(k, []).append(ch)
    names = getattr(cfg, "radios", {}) or {}
    out = []
    for k, chs in groups.items():
        cat = k == rig_key
        nm = (names.get(k) or {}).get("name") if isinstance(names.get(k), dict) else None
        if not nm:
            nm = (cfg.rig.get("name") if cat else None) or default_name(k, chs)
        out.append(Radio(k, nm, cat, chs))
    return out


# ------------------------------------------------------------------ state
def state_path(data: Path) -> Path:
    return Path(data) / "onair.json"


def load_state(data: Path) -> dict:
    try:
        return json.loads(state_path(data).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(data: Path, st: dict) -> None:
    p = state_path(data)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=2), encoding="utf-8")
    tmp.replace(p)


def inactive(cfg, st: dict) -> dict[str, str]:
    """channel key -> why it's off ("radio is on JS8 14.078"), for every radio that has a chosen mode."""
    off = {}
    for r in radios(cfg):
        pick = (st.get(r.key) or {}).get("channel")
        if not pick or pick not in [c.key for c in r.channels]:
            continue
        on = next(c for c in r.channels if c.key == pick)
        mhz = (st.get(r.key) or {}).get("mhz")
        why = f"{r.name} is on {mode_label(on)}" + (f" {mhz:.3f}" if mhz else "")
        for c in r.channels:
            if c.key != pick:
                off[c.key] = why
    return off


# ------------------------------------------------------------------ programs
class Programs:
    """Start/stop a mode's program: user services (Pi) or HAMLET's own supervisor (Windows). Else nothing."""

    def __init__(self, cfg, supervisor=None, run=None):
        self.cfg, self.supervisor = cfg, supervisor
        self._run = run

    async def run(self, *cmd) -> int:
        if self._run:
            return await self._run(*cmd)
        p = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        return await p.wait()

    async def set(self, name: str, on: bool) -> None:
        sup = self.supervisor
        if sup is not None and name in getattr(sup, "programs", {}):
            if on and not sup.running(name):
                await sup.restart(name)
            elif not on:
                await sup.stop(name)
        elif self.cfg.system.get("manage") == "systemd-user" and (
                self._run or (sys.platform.startswith("linux") and shutil.which("systemctl"))):
            await self.run("systemctl", "--user", "start" if on else "stop", name)


class OnAirError(RuntimeError):
    def __init__(self, msg: str, code: int = 400):
        super().__init__(msg)
        self.code = code


class OnAir:
    def __init__(self, h, programs: Programs | None = None, now=time.time):
        self.h, self.now = h, now
        self.programs = programs or Programs(h.cfg, getattr(h, "supervisor", None))
        self.state = load_state(h.data_dir)

    def view(self) -> dict:
        rs = radios(self.h.cfg)
        off = inactive(self.h.cfg, self.state)
        return {"radios": [r.view((self.state.get(r.key) or {}).get("channel")) for r in rs],
                "state": self.state, "off": off}

    def radio(self, key: str) -> Radio:
        for r in radios(self.h.cfg):
            if r.key == key:
                return r
        raise OnAirError(f"no radio {key}", 404)

    def _sessions_on(self, r: Radio) -> list[str]:
        st = self.h.station
        keys = {c.key for c in r.channels}
        out = [c for c, s in st.sessions.items() if s.channel in keys]
        out += [v.get("remote") for k, v in st.vara_state.items() if k in keys and (v.get("remote") or v.get("connected"))]
        return [x for x in out if x]

    async def go(self, radio: str, channel: str, mhz: float | None = None, side: str = "", force: bool = False) -> dict:
        h = self.h
        g = h.station.guard
        g.activity()
        if g.state() != "attended":
            raise OnAirError("Changing a radio's mode needs you at the console.", 409)
        r = self.radio(radio)
        ch = next((c for c in r.channels if c.key == channel), None)
        if ch is None:
            raise OnAirError(f"{r.name} has no mode {channel}", 404)
        if r.cat and h.rig is not None and h.rig.state.get("ptt"):
            raise OnAirError(f"{r.name} is transmitting: try again in a moment.", 409)
        busy = [c for c in self._sessions_on(r)]
        if busy and not force:
            raise OnAirError(f"{busy[0]} is connected on {r.name}. Leave anyway?", 428)
        side = (side or "").upper()
        if mhz is None and ch.freqs:
            mhz, side = ch.freqs[0][0], side or ch.freqs[0][1]
        if r.cat and h.rig is not None and mhz:
            mode = RIG_MODE.get(side) or ("PKTFM" if mhz >= 30 else None)
            from .rig import RigError
            try:
                await h.rig.tune(int(round(mhz * 1e6)), mode)
            except RigError as e:
                raise OnAirError(f"The radio didn't take it: {e}", 409)
            except Exception as e:  # noqa: BLE001
                raise OnAirError(f"The radio isn't answering over CAT: {e}", 503)
        self.state[r.key] = {"channel": ch.key, "mhz": mhz, "side": side, "ts": self.now()}
        save_state(h.data_dir, self.state)
        stopped = await self._apply(r)
        why = f"{r.name}: {mode_label(ch)}" + (f" on {mhz:.3f}{' ' + side if side else ''}" if mhz else "")
        h.store.log(ch.key, "onair", why + (f"; stopped {', '.join(stopped)}" if stopped else ""))
        h.bus.publish("onair", radio=r.key, channel=ch.key, mhz=mhz, side=side, text=why)
        return {**self.view(), "done": why, "stopped": stopped, "started": program_of(ch)}

    async def _apply(self, r: Radio) -> list[str]:
        """Guard gate + programs for one radio, from the saved state."""
        pick = (self.state.get(r.key) or {}).get("channel")
        for c in self.h.station.sessions_on_channels({c.key for c in r.channels if c.key != pick} if pick else set()):
            await self.h.station.end_session(c, "this radio is moving to another mode")  # before the gate closes
        self.h.station.guard.inactive = inactive(self.h.cfg, self.state)
        if not pick:
            return []
        on = next(c for c in r.channels if c.key == pick)
        keep = program_of(on)
        stopped = []
        for c in r.channels:
            p = program_of(c)
            if c.key != pick and p and p != keep:
                await self.programs.set(p, False)
                stopped.append(p)
        if keep:
            await self.programs.set(keep, True)
        return sorted(set(stopped))

    async def restore(self) -> None:
        """After a restart: the gate and programs as saved, and the CAT radio back on its spot."""
        if not self.state:
            return
        self.h.station.guard.inactive = inactive(self.h.cfg, self.state)
        for r in radios(self.h.cfg):
            if r.key in self.state:
                with contextlib.suppress(Exception):
                    await self._apply(r)
                s = self.state[r.key]
                if r.cat and self.h.rig is not None and s.get("mhz"):
                    for _ in range(6):  # rigctld may still be starting
                        try:
                            st = await self.h.rig.refresh()
                            if abs(st.get("freq", 0) / 1e6 - s["mhz"]) > 0.0005:
                                await self.h.rig.tune(int(round(s["mhz"] * 1e6)),
                                                      RIG_MODE.get(s.get("side", "")) or ("PKTFM" if s["mhz"] >= 30 else None))
                            break
                        except Exception:  # noqa: BLE001
                            await asyncio.sleep(10)

    # ------------------------------------------------------------------ announce
    def announcement(self, channel: str) -> dict:
        """What the pop-up after Go offers to send (HF modes with CAT radios only)."""
        from .hello import probe_text
        ch = self.h.cfg.channel(channel)
        if ch.band != "hf" or ch.receive_only or self.h.cfg.listen_only:
            return {"offer": False}
        if ch.kind == "vara":
            return {"offer": True, "kind": "vara", "fixed": True, "text": f"VARA CQ frame ({ch.call}, {ch.bw} Hz), then CW ID {self.h.cfg.call}",
                    "why": "VARA can't carry a text announcement: a CQ frame tells VarAC and other VARA stations you're there, then your CW ID."}
        if ch.kind not in ("js8", "keyboard", "packet"):
            return {"offer": False}
        why = {"js8": "Sent as a JS8 @ALLCALL. Other hamlets also read it as a HELLO, so they can link with you.",
               "keyboard": "A plain CQ through fldigi (PSK31 has no ALLCALL). Keep 'HAMLET HELLO?' so other hamlets can link.",
               "packet": "One packet UI frame to HAMLET (the HELLO), the way stations on this net already beacon."}[ch.kind]
        return {"offer": True, "kind": ch.kind, "fixed": False, "text": probe_text(self.h.cfg, ch), "why": why}

    async def announce(self, channel: str, text: str = "") -> str:
        st = self.h.station
        ch = self.h.cfg.channel(channel)
        st.guard.activity()
        if st.guard.state() != "attended":
            raise OnAirError("Announcing needs you at the console.", 409)
        if ch.key in st.guard.inactive:
            raise OnAirError(st.guard.inactive[ch.key] + ": pick this mode first.", 409)
        if ch.kind == "vara":
            st._vara_cq(ch)
            return "VARA CQ queued; the CW ID follows it."
        if not text.strip():
            ok, why = await st.send_hello(channel)
            if not ok:
                raise OnAirError(why, 409)
            return why
        ok, why = st.hello_ready(ch)
        if not ok:
            raise OnAirError(why, 409)
        if ch.kind == "js8":
            sent = st._js8_send(ch, "@ALLCALL", text, kind="sysop")
        elif ch.kind == "keyboard":
            sent = await st.keyboard_send(ch, "", text, kind="sysop", raw=True)
        else:
            sent = st._send_ui(ch, "HAMLET", text.encode("ascii", "replace"), kind="sysop") == "sent"
        if not sent:
            raise OnAirError("not sent (see Activity: the guard or the modem said no)", 409)
        st.bus.publish("hello", channel=ch.key, dir="tx", probe=True, text=text)
        return "Sent. Replies show on the Dashboard and in Messages."
