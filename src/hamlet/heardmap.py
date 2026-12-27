"""The heard map: everything this node hears, what kind of station it is, where it is, direct or via whom."""
from __future__ import annotations

import json
import re
import time

from .aprs_pos import find_grid, grid_to_latlon, parse_position
from .ax25 import Frame
from .engine import is_call
from .netrom import NETROM_PID, parse_nodes
from .store import Store, base_call

TYPE_ORDER = ["hamlet", "winlink", "bbs", "vara", "keyboard", "net105", "js8", "node", "digi", "igate", "wx", "mobile", "station", "packet"]
POS_RANK = {"aprs": 0, "manual": 1, "grid": 2, "lookup": 3}
LIVE_MIN = {"aprs": 60, "packet": 120, "hf": 120}
MOBILE_SYMBOLS = set(">kjv<bRuUp[Os'XYfaP")
TEXT_RULES = [
    (re.compile(r"\bHAMLET\b", re.I), "hamlet"),
    (re.compile(r"\bWINLINK\b|\bRMS\b", re.I), "winlink"),
    (re.compile(r"\bP?BBS\b|\bMAIL FOR\b", re.I), "bbs"),
    (re.compile(r"\bNETWORK 105\b", re.I), "net105"),
    (re.compile(r"\bBPQ|\bNET/?ROM\b|\bJNOS\b|\bXROUTER\b|\bNODE\b", re.I), "node"),
]
BEACON_DESTS = {"BEACON", "ID", "MAIL", "BBS", "NODES", "CQ", "QST"}

SCHEMA = "CREATE TABLE IF NOT EXISTS stations(call TEXT PRIMARY KEY, data TEXT, ts REAL)"
TALK_KEEP_S = 15 * 60          # how long an exchange stays on the map (fading)
TALK_LIVE_S = {"aprs": 180, "packet": 180, "hf": 300}  # "in progress": the last over was this recent
APRS_MSG = re.compile(r"^:([A-Z0-9-]{3,9}) *:")


class HeardMap:
    mode_of: dict = {}  # channel key -> mode label ("APRS 1200", "VARA HF 500"...), set by app.build

    def __init__(self, store: Store, home: tuple[float, float] | None = None, now=time.time):
        self.store, self.home, self.now = store, home, now
        self.store._q(SCHEMA)
        self.st: dict[str, dict] = {}
        self.talks: dict[tuple, dict] = {}  # (a, b) sorted -> who is working whom, in memory only
        self.mine: set[str] = set()         # this hamlet's own callsigns (set by app.build)
        self.sessions = lambda: []          # live connected sessions (set by app.build)
        self.band_of: dict = {}             # channel key -> band
        for row in self.store._q("SELECT data FROM stations"):
            d = json.loads(row["data"])
            d["kinds"] = set(d.get("kinds", []))
            self.st[d["call"]] = d

    # ------------------------------------------------------------------
    def _get(self, call: str) -> dict:
        call = call.upper().rstrip("*")
        s = self.st.get(call)
        if s is None:
            s = self.st[call] = {"call": call, "kinds": set(), "channels": {}, "pos": None, "alias": "",
                                 "comment": "", "neighbours": [], "grid": None, "symbol": None,
                                 "known_via": None, "first": self.now()}
        return s

    def _save(self, s: dict) -> None:
        d = dict(s, kinds=sorted(s["kinds"]))
        self.store._q("INSERT OR REPLACE INTO stations(call, data, ts) VALUES(?,?,?)",
                      (s["call"], json.dumps(d), self.now()))

    net_for = staticmethod(lambda ch: "")  # set by the station

    def _heard(self, s: dict, ch: str, band: str, direct: bool, via: str | None) -> None:
        c = s["channels"].setdefault(ch, {"band": band, "count": 0})
        c.update(last=self.now(), band=band, direct=direct, via=via)
        net = self.net_for(ch)
        if net:
            c["net"] = net
            c.setdefault("nets", {})[net] = self.now()
        c["count"] += 1
        if direct:
            c["last_direct"] = self.now()

    def _place(self, s: dict, lat: float, lon: float, source: str) -> None:
        cur = s["pos"]
        if cur is None or POS_RANK[source] <= POS_RANK.get(cur["source"], 9):
            s["pos"] = {"lat": lat, "lon": lon, "source": source}

    def set_location(self, call: str, lat: float, lon: float) -> None:
        s = self._get(call)
        self._place(s, lat, lon, "manual")
        self._save(s)

    def set_lookup(self, call: str, grid: str, source: str) -> None:
        """Place a station from an internet callsign lookup, at its grid-square centre (privacy)."""
        s = self._get(call)
        if s["pos"] is None or POS_RANK.get(s["pos"]["source"], 9) >= POS_RANK["lookup"]:
            s["grid"] = s["grid"] or grid
            lat, lon = grid_to_latlon(grid)
            s["pos"] = {"lat": lat, "lon": lon, "source": "lookup", "via": source}
            self._save(s)

    def unplaced(self, hours: float = 24) -> list[str]:
        snap = self.snapshot(hours)
        return [s["call"] for s in snap["stations"] if s["lat"] is None]

    def _text(self, s: dict, text: str) -> None:
        for rx, kind in TEXT_RULES:
            if rx.search(text):
                s["kinds"].add(kind)
                break
        g = find_grid(text)
        if g:
            s["grid"] = g
            self._place(s, *grid_to_latlon(g), "grid")

    # ------------------------------------------------------------------
    def observe(self, ch: str, band: str, f: Frame) -> None:
        used = [p.rstrip("*") for p in f.path if p.endswith("*")]
        relays = [p for p in used if is_call(p)]
        direct = not used
        via = relays[-1] if relays else ("digi" if used else None)
        s = self._get(f.src)
        self._heard(s, ch, band, direct, via)
        touched = [s]
        if relays:  # the last real-callsign digi transmitted what we heard
            d = self._get(relays[-1])
            self._heard(d, ch, band, True, None)
            d["kinds"].add("digi")
            touched.append(d)
        if band == "hf":  # anyone heard on an HF packet channel (Net 105 and friends)
            s["kinds"].add("net105")

        if not f.is_ui:
            if f.pid is not None or f.control & 0x01 == 0:
                s["kinds"].add("packet")
        elif f.pid == NETROM_PID and f.dst == "NODES":
            n = parse_nodes(f.info)
            s["kinds"].add("node")
            if n:
                s["alias"] = n.alias or s["alias"]
                s["neighbours"] = sorted({r[0] for r in n.routes})
                for dest, alias, _nb, _q in n.routes:
                    if base_call(dest) == base_call(s["call"]) and dest == s["call"]:
                        continue
                    t = self._get(dest)
                    t["kinds"].add("node")
                    t["alias"] = alias or t["alias"]
                    t["known_via"] = s["call"]
                    t["known_ts"] = self.now()
                    touched.append(t)
        else:
            text = f.info.decode("latin-1", "replace")
            pos = parse_position(f.src, f.dst, f.info)
            if pos:
                self._place(s, pos.lat, pos.lon, "aprs")
                s["symbol"] = pos.table + pos.code
                s["comment"] = pos.comment[:80] or s["comment"]
                kind = {"#": "digi", "&": "igate", "_": "wx"}.get(pos.code)
                s["kinds"].add(kind or ("mobile" if pos.code in MOBILE_SYMBOLS else "station"))
                if "HAMLET" in pos.comment.upper():
                    self._text(s, pos.comment)
            elif text.startswith(">"):
                s["kinds"].add("station")
                s["comment"] = text[1:81]
                self._text(s, text[1:])
            elif text.startswith(":"):
                s["kinds"].add("station")
            elif f.dst in BEACON_DESTS or band != "aprs":
                s["comment"] = text.strip()[:80]
                if f.dst == "ID" or "node" in text.lower():
                    s["kinds"].add("node")
                self._text(s, text)
                m = re.search(r"\(([A-Z0-9]{1,6})\)|\b([A-Z0-9]{2,6}):" + re.escape(base_call(s["call"])), text)
                if m and not s["alias"]:
                    s["alias"] = m[1] or m[2]
            if band == "aprs":
                s["kinds"].add("station")
        for t in touched:
            self._save(t)

    def observe_direct(self, ch: str, band: str, call: str, kind: str, text: str = "", grid: str = "",
                       snr: float | None = None) -> None:
        """A station heard or worked directly over a modem with no digipeaters (VARA...): heard direct, no path.
        A grid it sent (a VarAC beacon) places it at the grid square."""
        if not call:
            return
        s = self._get(call)
        self._heard(s, ch, band, True, None)
        s["kinds"].add(kind)
        if snr is not None:
            s["snr"] = round(snr)
        if grid and len(grid) >= 4 and find_grid(grid[:4].upper()):
            s["grid"] = grid[:4].upper()
            self._place(s, *grid_to_latlon(s["grid"]), "grid")
        if text:
            s["comment"] = text[:80]
        self._save(s)

    def observe_js8(self, ch: str, call: str, grid: str = "", snr: int | None = None, text: str = "") -> None:
        """A JS8 station decoded by JS8Call (spot, heartbeat or directed message): always heard direct."""
        if not call or call.startswith("@"):
            return
        s = self._get(call)
        self._heard(s, ch, "hf", True, None)
        s["kinds"].add("js8")
        if snr is not None:
            s["snr"] = snr
        if grid and len(grid) >= 4 and find_grid(grid[:4].upper() + grid[4:6].lower()):
            g = grid[:4].upper() + grid[4:6].lower()
            s["grid"] = g
            self._place(s, *grid_to_latlon(g), "grid")
        if text:
            s["comment"] = text[:80]
        self._save(s)

    def recent_direct(self, ch: str, minutes: float = 30) -> list[str]:
        """Calls heard direct on one channel in the last `minutes`, newest first (for a JS8 HEARING? reply)."""
        cut = self.now() - minutes * 60
        got = [(c["last_direct"], s["call"]) for s in self.st.values()
               if (c := s["channels"].get(ch)) and c.get("last_direct", 0) >= cut]
        return [call for _, call in sorted(got, reverse=True)]

    def observe_hamlet(self, ch: str, band: str, call: str, grid: str = "", modes=()) -> None:
        """Another hamlet, heard by its HELLO: always direct, placed at its grid square."""
        s = self._get(call)
        self._heard(s, ch, band, True, None)
        s["kinds"].add("hamlet")
        if modes:
            s["comment"] = "HAMLET · " + " ".join(modes)
        if grid and find_grid(grid[:4].upper()):
            s["grid"] = s["grid"] if (s["grid"] or "")[:4] == grid[:4].upper() else grid[:4].upper()
            self._place(s, *grid_to_latlon(grid[:4].upper()), "grid")
        self._save(s)

    # ------------------------------------------------------------------ who is talking to whom, now
    def on_event(self, ev: dict) -> None:
        """Bus tap: every decoded or sent over (packet, APRS, JS8, VARA, fldigi) arrives as a "monitor" event."""
        if ev.get("type") != "monitor":
            return
        src = str(ev.get("src") or "").upper().rstrip("*")
        dst = str(ev.get("dst") or "").upper().rstrip("*")
        m = APRS_MSG.match(str(ev.get("info") or ""))
        if m:  # APRS message: the real addressee is inside the text
            dst = m[1]
            ev = dict(ev, info=re.sub(r"\{[A-Za-z0-9}]{1,6}$", "", str(ev.get("info"))[m.end():]).strip())
        if not (is_call(base_call(src)) and is_call(base_call(dst))) or dst in BEACON_DESTS or src == dst:
            return
        if base_call(src) == base_call(dst):
            return
        self.talk(ev.get("channel", "?"), src, dst, str(ev.get("info") or ""), ev.get("dir") == "tx")

    def _who(self, call: str) -> str:
        return "HOME" if call in self.mine or base_call(call) in {base_call(c) for c in self.mine} else call

    def talk(self, ch: str, src: str, dst: str, text: str = "", tx: bool = False, ts: float | None = None) -> None:
        now = ts or self.now()
        a, b = self._who(src), self._who(dst)
        if a == b:
            return
        key = tuple(sorted((a, b)))
        t = self.talks.get(key)
        if t is None or now - t["last"] > TALK_KEEP_S:
            t = self.talks[key] = {"a": key[0], "b": key[1], "first": now, "count": 0, "channels": {}}
        t["last"], t["count"] = now, t["count"] + 1
        t["channels"][ch] = now
        t["last_from"], t["text"] = a, " ".join(text.split())[:70]
        if len(self.talks) > 300:
            for k in sorted(self.talks, key=lambda k: self.talks[k]["last"])[:100]:
                del self.talks[k]

    def talking(self) -> list[dict]:
        now = self.now()
        out = []
        live_calls = {s["call"].upper() for s in self.sessions()}
        for k, t in list(self.talks.items()):
            age = now - t["last"]
            if age > TALK_KEEP_S:
                del self.talks[k]
                continue
            ch = max(t["channels"], key=t["channels"].get)
            band = self.band_of.get(ch, "packet")
            other = t["b"] if t["a"] == "HOME" else t["a"] if t["b"] == "HOME" else None
            session = bool(other and base_call(other) in {base_call(c) for c in live_calls})
            out.append({**{x: t[x] for x in ("a", "b", "first", "last", "count", "last_from", "text")},
                        "channel": ch, "band": band, "mode": self.mode_of.get(ch, ""),
                        "ours": "HOME" in (t["a"], t["b"]), "session": session,
                        "live": session or age <= TALK_LIVE_S.get(band, 180)})
        for s in self.sessions():  # a connected session with no traffic yet still counts
            c = s["call"].upper()
            if not any(x["ours"] and base_call(c) in (base_call(x["a"]), base_call(x["b"])) for x in out):
                ch = s.get("channel", "")
                out.append({"a": "HOME", "b": c, "first": s.get("since") or now, "last": now, "count": 0,
                            "last_from": "", "text": "connected", "channel": ch, "band": self.band_of.get(ch, "packet"),
                            "mode": self.mode_of.get(ch, ""), "ours": True, "session": True, "live": True})
        out.sort(key=lambda x: -x["last"])
        return out

    # ------------------------------------------------------------------
    def snapshot(self, hours: float = 6) -> dict:
        now = self.now()
        out = []
        for s in self.st.values():
            chans = s["channels"]
            last = max([c["last"] for c in chans.values()] + [s.get("known_ts", 0)])
            if now - last > hours * 3600:
                continue
            kinds = s["kinds"] or {"station"}
            typ = next((k for k in TYPE_ORDER if k in kinds), "station")
            heard_direct = any(c.get("direct") for c in chans.values())
            via = None
            if not heard_direct:
                via = next((c["via"] for c in sorted(chans.values(), key=lambda c: -c["last"]) if c.get("via")),
                           s.get("known_via"))
            live = any(now - c["last"] <= LIVE_MIN.get(c["band"], 120) * 60 for c in chans.values())
            pos, approx = s["pos"], bool(s["pos"] and s["pos"]["source"] == "lookup")
            if pos is None:
                twin = next((o for o in self.st.values() if o is not s and o["pos"] and o["pos"]["source"] == "aprs"
                             and base_call(o["call"]) == base_call(s["call"])), None)
                if twin:
                    pos, approx = {**twin["pos"], "source": "samecall"}, True
            modes = sorted({self.mode_of.get(k, "") for k in chans} - {""})
            out.append({
                "call": s["call"], "type": typ, "kinds": sorted(kinds), "modes": modes, "alias": s["alias"], "comment": s["comment"],
                "symbol": s["symbol"], "grid": s["grid"], "neighbours": s["neighbours"], "snr": s.get("snr"),
                "direct": heard_direct, "via": via, "live": live, "last": last,
                "channels": {k: {kk: c.get(kk) for kk in ("band", "last", "direct", "via", "count", "net", "nets")}
                             for k, c in chans.items()},
                "lat": pos["lat"] if pos else None, "lon": pos["lon"] if pos else None,
                "pos_source": pos["source"] if pos else None, "approx": approx,
                "pos_via": pos.get("via") if pos else None,
            })
        out.sort(key=lambda x: -x["last"])
        home = {"lat": self.home[0], "lon": self.home[1]} if self.home else None
        talks = self.talking()
        have = {s["call"] for s in out}
        for t in talks:  # a station in a live exchange stays on the map even if older than the window
            for c in (t["a"], t["b"]):
                if c != "HOME" and c not in have and c in self.st:
                    snap1 = self._one(c, now)
                    if snap1:
                        out.append(snap1); have.add(c)
        return {"home": home, "stations": out, "now": now, "talks": talks}

    def _one(self, call: str, now: float) -> dict | None:
        s = self.st[call]
        if s["pos"] is None:
            return None
        return {"call": call, "type": next((k for k in TYPE_ORDER if k in s["kinds"]), "station"), "kinds": sorted(s["kinds"]),
                "modes": [], "alias": s["alias"], "comment": s["comment"], "symbol": s["symbol"], "grid": s["grid"],
                "neighbours": s["neighbours"], "direct": False, "via": None, "live": True, "talk_only": True,
                "last": max([c["last"] for c in s["channels"].values()] + [0]), "channels": {},
                "lat": s["pos"]["lat"], "lon": s["pos"]["lon"], "pos_source": s["pos"]["source"],
                "approx": s["pos"]["source"] == "lookup", "pos_via": s["pos"].get("via")}
