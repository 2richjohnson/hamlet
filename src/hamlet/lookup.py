"""Optional internet callsign lookup (HamDB for US/Canada, callook.info for US), used only to place
stations on the heard map when nothing on the air says where they are.

Privacy: only the Maidenhead grid is kept, and stations are drawn at the grid-square centre, never at a
street address. Off-grid first: being offline just means no lookups; nothing depends on them.
"""
from __future__ import annotations

import json
import time
import urllib.request

from .aprs_pos import find_grid
from .store import Store, base_call

HIT_TTL = 30 * 86400
MISS_TTL = 86400
UA = "HAMLET/0 (https://github.com/2richjohnson/hamlet)"
SCHEMA = "CREATE TABLE IF NOT EXISTS lookups(call TEXT PRIMARY KEY, grid TEXT, source TEXT, ts REAL)"


def _norm_grid(g: str) -> str | None:
    g = (g or "").strip()
    if len(g) < 4:
        return None
    g = g[:4].upper() + g[4:6].lower()
    return g if find_grid(g) == g else None


def parse_hamdb(d: dict) -> dict | None:
    c = (d.get("hamdb") or {}).get("callsign") or {}
    grid = _norm_grid(c.get("grid", ""))
    return {"grid": grid, "source": "HamDB"} if grid else None


def parse_callook(d: dict) -> dict | None:
    if d.get("status") != "VALID":
        return None
    grid = _norm_grid((d.get("location") or {}).get("gridsquare", ""))
    return {"grid": grid, "source": "callook.info"} if grid else None


def http_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


SERVICES = [
    ("https://api.hamdb.org/{call}/json/hamlet", parse_hamdb),
    ("https://callook.info/{call}/json", parse_callook),
]


class Lookup:
    def __init__(self, store: Store, fetch=http_json, now=time.time):
        self.store, self.fetch, self.now = store, fetch, now
        self.store._q(SCHEMA)

    def cached(self, call: str) -> tuple[bool, dict | None]:
        rows = self.store._q("SELECT * FROM lookups WHERE call=?", (base_call(call),))
        if not rows:
            return False, None
        r = rows[0]
        ttl = HIT_TTL if r["grid"] else MISS_TTL
        if self.now() - r["ts"] > ttl:
            return False, None
        return True, ({"grid": r["grid"], "source": r["source"]} if r["grid"] else None)

    def get(self, call: str) -> dict | None:
        b = base_call(call).split("/")[0]
        from .engine import is_call
        if not is_call(b):  # a garbled decode ("VC1 DE"): nothing to look up, and don't keep trying every 30 s
            return None
        hit, val = self.cached(b)
        if hit:
            return val
        reached = False
        for url, parse in SERVICES:
            try:
                data = self.fetch(url.format(call=b))
                reached = True
            except (OSError, ValueError):
                continue
            res = parse(data)
            if res:
                self.store._q("INSERT OR REPLACE INTO lookups(call, grid, source, ts) VALUES(?,?,?,?)",
                              (b, res["grid"], res["source"], self.now()))
                return res
        if reached:  # services answered "not found": remember for a day. Offline: try again later.
            self.store._q("INSERT OR REPLACE INTO lookups(call, grid, source, ts) VALUES(?,?,?,?)",
                          (b, None, None, self.now()))
        return None
