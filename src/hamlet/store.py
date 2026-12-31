"""SQLite persistence: mailboxes, heard list, QRV presence, station log."""
from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY, ts REAL, frm TEXT, to_call TEXT, text TEXT, via TEXT,
  read INTEGER DEFAULT 0, delivered TEXT, winlink TEXT);
CREATE INDEX IF NOT EXISTS messages_to ON messages(to_call, read);
CREATE TABLE IF NOT EXISTS heard(call TEXT, channel TEXT, ts REAL, net TEXT DEFAULT '', PRIMARY KEY(call, channel, net));
CREATE TABLE IF NOT EXISTS qrv(call TEXT PRIMARY KEY, text TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY, ts REAL, channel TEXT, kind TEXT, text TEXT);
CREATE TABLE IF NOT EXISTS monitor(id INTEGER PRIMARY KEY, ts REAL, ev TEXT);
CREATE INDEX IF NOT EXISTS monitor_ts ON monitor(ts);
"""


def base_call(call: str) -> str:
    return call.upper().rstrip("*").split("-")[0]


class Store:
    def __init__(self, path: str | Path, now=time.time):
        self.now = now
        self._lock = threading.Lock()
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        cols = [r[1] for r in self.db.execute("PRAGMA table_info(heard)")]
        if cols and "net" not in cols:  # older database: heard keyed only by (call, channel)
            self.db.executescript("ALTER TABLE heard RENAME TO heard_old;")
            self.db.executescript(SCHEMA)
            self.db.execute("INSERT INTO heard(call, channel, ts, net) SELECT call, channel, ts, '' FROM heard_old")
            self.db.execute("DROP TABLE heard_old")
            self.db.commit()
        self.db.executescript(SCHEMA)
        if "winlink" not in [r[1] for r in self.db.execute("PRAGMA table_info(messages)")]:
            self.db.execute("ALTER TABLE messages ADD COLUMN winlink TEXT")  # older database
            self.db.commit()

    def _q(self, sql: str, args=()) -> list[dict]:
        with self._lock:
            cur = self.db.execute(sql, args)
            rows = [dict(r) for r in cur.fetchall()]
            self.db.commit()
            return rows

    # --- mail ---------------------------------------------------------
    def add_message(self, frm: str, to: str, text: str, via: str) -> int:
        with self._lock:
            cur = self.db.execute(
                "INSERT INTO messages(ts, frm, to_call, text, via) VALUES(?,?,?,?,?)",
                (self.now(), frm.upper(), base_call(to), text, via))
            self.db.commit()
            return cur.lastrowid

    def inbox(self, call: str, unread_only: bool = False) -> list[dict]:
        sql = "SELECT * FROM messages WHERE to_call=?" + (" AND read=0" if unread_only else "")
        return self._q(sql + " ORDER BY id DESC", (base_call(call),))

    def all_messages(self, limit: int = 200) -> list[dict]:
        return self._q("SELECT * FROM messages ORDER BY id DESC LIMIT ?", (limit,))

    def next_unread(self, call: str) -> tuple[dict | None, int]:
        rows = self._q("SELECT * FROM messages WHERE to_call=? AND read=0 ORDER BY id", (base_call(call),))
        return (rows[0] if rows else None), max(len(rows) - 1, 0)

    def mark_read(self, msg_id: int, how: str = "read") -> None:
        self._q("UPDATE messages SET read=1, delivered=? WHERE id=?", (how, msg_id))

    # --- Winlink last hop: "queued" once handed to Pat, "sent HHMMZ" once Pat delivered it to Winlink
    def winlink_due(self, call: str, before: float) -> list[dict]:
        return self._q("SELECT * FROM messages WHERE to_call=? AND read=0 AND winlink IS NULL AND ts<=? ORDER BY id",
                       (base_call(call), before))

    def winlink_mark(self, ids: list[int], how: str, only: str | None = None) -> None:
        for i in ids:
            if only is None:
                self._q("UPDATE messages SET winlink=? WHERE id=?", (how, i))
            else:
                self._q("UPDATE messages SET winlink=? WHERE id=? AND winlink=?", (how, i, only))

    def winlink_ids(self, how: str) -> list[int]:
        return [r["id"] for r in self._q("SELECT id FROM messages WHERE winlink=?", (how,))]

    def winlink_handed(self) -> int:
        return self._q("SELECT COUNT(*) n FROM messages WHERE winlink LIKE 'sent%'")[0]["n"]

    def unread_count(self, call: str) -> int:
        return self._q("SELECT COUNT(*) n FROM messages WHERE to_call=? AND read=0", (base_call(call),))[0]["n"]

    # --- directory ----------------------------------------------------
    net_for = staticmethod(lambda channel: "")  # set by the station: where that channel's radio is right now

    def saw(self, call: str, channel: str) -> None:
        self._q("INSERT OR REPLACE INTO heard(call, channel, ts, net) VALUES(?,?,?,?)",
                (call.upper(), channel, self.now(), self.net_for(channel) or ""))

    def heard(self, limit: int = 100) -> list[dict]:
        return self._q("SELECT * FROM heard ORDER BY ts DESC LIMIT ?", (limit,))

    def heard_rows(self, call: str) -> list[dict]:
        """Every mode this call was heard on, newest first."""
        b = base_call(call)
        return self._q("SELECT * FROM heard WHERE call=? OR call LIKE ? ORDER BY ts DESC", (b, b + "-%"))

    def last_heard(self, call: str) -> dict | None:
        b = base_call(call)
        rows = self._q("SELECT * FROM heard WHERE call=? OR call LIKE ? ORDER BY ts DESC LIMIT 1", (b, b + "-%"))
        return rows[0] if rows else None

    def set_qrv(self, call: str, text: str) -> None:
        self._q("INSERT OR REPLACE INTO qrv(call, text, ts) VALUES(?,?,?)", (base_call(call), text, self.now()))

    def get_qrv(self, call: str) -> dict | None:
        rows = self._q("SELECT * FROM qrv WHERE call=?", (base_call(call),))
        return rows[0] if rows else None

    def qrv_list(self, limit: int = 20) -> list[dict]:
        return self._q("SELECT * FROM qrv ORDER BY ts DESC LIMIT ?", (limit,))

    # --- log ----------------------------------------------------------
    def log(self, channel: str, kind: str, text: str) -> None:
        self._q("INSERT INTO log(ts, channel, kind, text) VALUES(?,?,?,?)", (self.now(), channel, kind, text))

    # --- Decoded (monitor) history: the console's lines, kept for a few days ------------------------
    def add_monitor(self, events: list[dict]) -> None:
        import json
        if not events:
            return
        with self._lock:
            self.db.executemany("INSERT INTO monitor(ts, ev) VALUES(?,?)",
                                [(float(e.get("ts") or self.now()), json.dumps(e, default=str)) for e in events])
            self.db.commit()

    def monitor_since(self, since: float, limit: int = 5000, channel: str = "") -> list[dict]:
        """Lines from `since` on, oldest first; the newest `limit` of them when there are more. `channel`: only that
        mode's lines (so a quiet mode isn't crowded out of the limit by APRS)."""
        import json
        if channel:
            rows = self._q("SELECT ev FROM monitor WHERE ts>=? AND json_extract(ev, '$.channel')=? "
                           "ORDER BY ts DESC, id DESC LIMIT ?", (since, channel, limit))
        else:
            rows = self._q("SELECT ev FROM monitor WHERE ts>=? ORDER BY ts DESC, id DESC LIMIT ?", (since, limit))
        return [json.loads(r["ev"]) for r in reversed(rows)]

    def prune_monitor(self, before: float) -> int:
        with self._lock:
            n = self.db.execute("DELETE FROM monitor WHERE ts<?", (before,)).rowcount
            self.db.commit()
            return n

    def recent_log(self, limit: int = 200) -> list[dict]:
        return self._q("SELECT * FROM log ORDER BY id DESC LIMIT ?", (limit,))
