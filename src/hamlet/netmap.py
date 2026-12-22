"""The network map on w4erj.com: opt-in reports from this hamlet (``[map]`` in hamlet.toml).

When the sysop ticks "Show this hamlet on the map", HAMLET posts a small JSON report every 10 minutes and whenever it
changes: callsign (no SSID), grid square (4 characters unless he chooses 6), version, the channels a visitor can use
(mode, frequencies, what to send), the frequency the radio is on now, and whether transmit is off. Nothing else.

The first report registers the callsign and the collector returns a key, saved in ``<data>/map-key`` (mode 0600).
Every later report is signed with it (HMAC-SHA256 of the body), so nobody else can move or remove this hamlet.
Unticking sends a signed "leave", which takes the dot off the map.

Never a dependency: no internet, or a refused report, only means no dot.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from . import __version__

GRID = re.compile(r"^[A-Ra-r]{2}[0-9]{2}([A-Xa-x]{2})?$")
# w4erj.com itself sits behind Cloudflare, whose bot check turns away programs (403 challenge). report.w4erj.com
# points straight at the same server (not proxied, its own Let's Encrypt certificate), so reports go there.
DEFAULT_URL = "https://report.w4erj.com/api/report.php"
MAP_PAGE = "https://w4erj.com/map/"
EVERY = 600        # seconds between reports when nothing changes
LOOK = 60          # how often to look for a change
BACKOFF = 300      # after a failed report


def base_call(call: str) -> str:
    return (call or "").split("-")[0].upper()


def mode_name(ch) -> str:
    if ch.kind == "aprs":
        return "APRS"
    if ch.kind == "js8":
        return "JS8"
    if ch.kind == "vara":
        return "VARA HF" if ch.band == "hf" else "VARA FM"
    if ch.kind == "keyboard":
        return ch.mode
    return "HF packet" if ch.modem == 300 else ("Packet 9600" if ch.modem == 9600 else "Packet")


def visit_text(ch) -> str:
    """What a visitor sends to reach the menu on this channel (the engine answers ?, H, HELP, M, MENU)."""
    c = ch.call.upper()
    return {"aprs": f"APRS message to {c}: ?", "packet": f"connect {c}", "js8": f"{base_call(c)} MENU",
            "vara": f"VARA connect {c}"}.get(ch.kind, f"{c} DE YOURCALL MENU K")


def build_report(cfg, rig=None, grid6: bool = False, off: dict | None = None) -> dict:
    """The report, without ts: exactly what the console's preview shows.
    `off`: modes switched off right now (one mode per radio: onair/guard.inactive), reported as "on": false,
    so the map's mode filter shows only hamlets actually on that mode."""
    off = off or {}
    chans, live = [], None
    real = rig.actual_mhz() if rig is not None and getattr(rig, "actual_mhz", None) else None
    side = ""
    am = getattr(rig, "actual_mode", None)
    if real is not None and am:
        m = (am() or "").upper()
        side = "LSB" if "LSB" in m else "USB" if "USB" in m else ""
    for ch in cfg.channels:
        if ch.receive_only:
            continue
        fs = ch.freqs
        entry = {"mode": mode_name(ch), "mhz": [round(f, 4) for f, _ in fs], "visit": "" if cfg.listen_only else visit_text(ch)}
        same = next((c for c in chans if {k: c[k] for k in entry} == entry), None)
        if same is None:  # two channels doing the same job (e.g. a second APRS) are one line on the map
            chans.append({**entry, "on": ch.key not in off})
        elif ch.key not in off:
            same["on"] = True
        on = getattr(rig, "on_rig", None)
        if real is not None and live is None and (on is None or on(ch)):
            for f, sb in fs:
                if abs(f - real) <= 0.003 and (not sb or not side or sb == side):
                    live = {"mode": mode_name(ch), "mhz": round(real, 4)}
    g = (cfg.grid or "").strip()
    grid = g[:6] if grid6 and len(g) >= 6 else g[:4]
    return {"v": 1, "call": base_call(cfg.call), "grid": grid, "version": __version__,
            "channels": chans, "live": live, "listen_only": bool(cfg.listen_only)}


class MapError(RuntimeError):
    pass


class MapReporter:
    def __init__(self, cfg, data_dir: Path, rig=None, now=time.time, opener=None, sim: bool = False):
        self.cfg, self.rig, self.now, self.sim = cfg, rig, now, sim
        self.key_file = Path(data_dir) / "map-key"
        self.opener = opener or urllib.request.urlopen
        self.last_sent: dict | None = None
        self.last_at = 0.0
        self.last_ok_at: float | None = None
        self.error = ""
        self.blocked = False  # the collector says this call belongs to another station: wait for a config change
        self._task = None
        self._lock = asyncio.Lock()
        self.off = dict  # set by the web app: lambda: station.guard.inactive (modes switched off right now)

    # ---------------------------------------------------------------- config
    @property
    def m(self) -> dict:
        return self.cfg.map

    @property
    def enabled(self) -> bool:
        return bool(self.m.get("enabled", False))

    @property
    def url(self) -> str:
        return str(self.m.get("url") or DEFAULT_URL)

    def report(self) -> dict:
        return build_report(self.cfg, self.rig, grid6=bool(self.m.get("grid6", False)), off=self.off())

    # ---------------------------------------------------------------- key
    def key(self) -> str:
        try:
            return self.key_file.read_text(encoding="utf-8").strip()
        except OSError:
            return ""

    def _save_key(self, k: str) -> None:
        tmp = self.key_file.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(k)
        tmp.replace(self.key_file)

    # ---------------------------------------------------------------- sending
    def _post(self, body: dict) -> dict:
        if self.sim:
            raise MapError("the simulator doesn't report to the real map")
        data = json.dumps(body, separators=(",", ":")).encode()
        req = urllib.request.Request(self.url, data=data, method="POST", headers={
            "Content-Type": "application/json", "User-Agent": f"hamlet/{__version__} (+{MAP_PAGE})"})
        if self.m.get("host"):  # testing against the server directly: http://<ip>/api/report.php with Host
            req.add_header("Host", str(self.m["host"]))
        k = self.key()
        if k:
            req.add_header("X-Hamlet-Signature", hmac.new(k.encode(), data, hashlib.sha256).hexdigest())
        try:
            with self.opener(req, timeout=20) as r:
                out = json.loads(r.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as e:
            try:
                why = json.loads(e.read().decode("utf-8")).get("error", "")
            except Exception:  # noqa: BLE001 (an HTML error page, e.g. a firewall)
                why = ""
            if e.code == 403 and not why:
                why = "the website's firewall turned the report away"
            if e.code == 403 and "another station" in why:
                self.blocked = True
            raise MapError(why or f"HTTP {e.code}") from e
        except (OSError, ValueError) as e:
            raise MapError(f"couldn't reach {self.url.split('/')[2]}: {getattr(e, 'reason', e)}") from e
        if out.get("key"):
            self._save_key(out["key"])
        return out

    async def send(self, force: bool = False) -> dict:
        """Send the report now (force) or only if it changed / is due. Never raises."""
        async with self._lock:
            if not self.enabled:
                return self.status()
            rep = self.report()
            if not GRID.match(rep["grid"]):
                self.error = "set your grid square first (Radios → Station)"
                return self.status()
            due = force or rep != self.last_sent or self.now() - self.last_at >= EVERY
            if not due or (self.blocked and not force):
                return self.status()
            body = {**rep, "ts": int(self.now())}
            self.last_at = self.now()
            try:
                await asyncio.to_thread(self._post, body)
                self.last_sent, self.last_ok_at, self.error, self.blocked = rep, self.now(), "", False
            except MapError as e:
                self.error = str(e)
                self.last_sent = None
            return self.status()

    async def leave(self) -> None:
        """Take this hamlet off the map (signed). Best effort."""
        if not self.key():
            return
        try:
            await asyncio.to_thread(self._post, {"v": 1, "call": base_call(self.cfg.call), "ts": int(self.now()), "leave": True})
            self.error = ""
        except MapError as e:
            self.error = f"couldn't remove the dot: {e}"
        self.last_sent, self.last_ok_at = None, None

    def status(self) -> dict:
        return {"enabled": self.enabled, "grid6": bool(self.m.get("grid6", False)), "url": self.url,
                "page": MAP_PAGE, "registered": bool(self.key()), "last_ok_at": self.last_ok_at,
                "last_at": self.last_at or None, "error": self.error, "sim": self.sim,
                "grid6_possible": len((self.cfg.grid or "").strip()) >= 6,
                "grid_ok": bool(GRID.match((self.cfg.grid or "").strip()[:4]))}

    # ---------------------------------------------------------------- loop
    def start(self) -> None:
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass

    async def _loop(self) -> None:
        await asyncio.sleep(20)  # let the radio and modems come up, so the first report is right
        while True:
            if self.enabled and not self.sim:
                if not self.error or self.now() - self.last_at >= BACKOFF:
                    await self.send()
            await asyncio.sleep(LOOK)
