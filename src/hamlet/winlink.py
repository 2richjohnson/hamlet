"""Winlink as the last hop to the sysop, through the Pat Winlink client.

Messages for the sysop that are still unread after `after_min` minutes are gathered into one digest, handed
to Pat (`pat compose`), and sent with `pat --send-only connect telnet`. They arrive in his Winlink mailbox
(CALL@winlink.org), which forwards to his phone's mail app or Winlink client.

Rules this module keeps:
* **Internet only for now (telnet to the Winlink CMS).** Over a radio transport Pat would key the transmitter
  without HAMLET's Part 97 guard, so varahf/ax25/ardop/pactor are refused until the guard handles them.
* **Never connect without a password in Pat's config.** Pat then offers to activate a *new* account and
  loops on its prompt. HAMLET never reads, shows or stores the password; the sysop sets it with `pat configure`.
* **--send-only**, so a connect never downloads the sysop's Winlink inbox onto the Pi (it would then never
  reach his normal Winlink client).
* One hand-over per message; it stays unread in the console. A failed connect leaves the digest in Pat's
  outbox and is retried later without composing again.
"""
from __future__ import annotations

import asyncio
import json
import os
import shlex
import shutil
import time
from pathlib import Path

RADIO = ("varahf", "varafm", "ax25", "ardop", "pactor", "serial-tnc")


def _split_cmd(v) -> list[str]:
    """`pat` may be a list or a command string. Windows paths keep their backslashes (posix shlex would eat them)."""
    if isinstance(v, (list, tuple)):
        return [str(x) for x in v]
    if os.name == "nt":
        return [p.strip('"') for p in shlex.split(str(v), posix=False)]
    return shlex.split(str(v))


def _hhmmz(t: float) -> str:
    return time.strftime("%H%MZ", time.gmtime(t))


class Winlink:
    def __init__(self, cfg: dict, store, call: str, grid: str = "", now=time.time, bus=None):
        self.cfg = dict(cfg or {})
        self.store, self.call, self.grid, self.now, self.bus = store, call.upper().split("-")[0], grid, now, bus
        self.enabled = bool(self.cfg.get("enabled", False))
        self.pat = [os.path.expanduser(p) for p in _split_cmd(self.cfg.get("pat", "pat"))]
        self.config = Path(os.path.expanduser(self.cfg.get("config", "~/.config/pat/config.json")))
        self.mbox = os.path.expanduser(self.cfg["mbox"]) if self.cfg.get("mbox") else None
        self.to = str(self.cfg.get("to") or self.call)
        self.after_min = float(self.cfg.get("after_min", 120))
        self.connect = str(self.cfg.get("connect", "telnet"))
        self.timeout_s = float(self.cfg.get("timeout_s", 180))
        self.every_s = float(self.cfg.get("every_s", 300))
        self.retry_s = float(self.cfg.get("retry_s", 900))
        self.last: dict = {"ok": None, "at": None, "why": "", "sent": 0, "ok_at": None}
        self._lock = asyncio.Lock()
        self._task = None

    # --- setup / status -----------------------------------------------------------------------------
    def _args(self) -> list[str]:
        a = list(self.pat) + ["--config", str(self.config)]
        return a + (["--mbox", self.mbox] if self.mbox else [])

    def _box(self) -> Path:
        base = Path(self.mbox) if self.mbox else Path(os.path.expanduser("~/.local/share/pat/mailbox"))
        return base / self.call / "out"

    def outbox(self) -> int:
        d = self._box()
        return len(list(d.glob("*.b2f"))) if d.exists() else 0

    def _pat_found(self) -> bool:
        exe = self.pat[0] if self.pat else ""
        return bool(exe) and (Path(exe).is_file() or shutil.which(exe) is not None)

    def _pat_conf(self) -> dict:
        try:
            return json.loads(self.config.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def why_not(self) -> str:
        """Empty when ready; otherwise one plain sentence saying what's missing."""
        if not self.enabled:
            return "turned off ([winlink] enabled = false)"
        scheme = self.connect.split(":", 1)[0].split("+", 1)[0].lower()
        if scheme in RADIO or "://" in self.connect and not self.connect.startswith("telnet"):
            return "only the internet route (connect = \"telnet\") is supported so far: radio connects need the Part 97 guard"
        if not self._pat_found():
            return f"Pat isn't installed ({self.pat[0] if self.pat else 'pat'} not found)"
        c = self._pat_conf()
        if not c:
            return f"Pat has no config yet ({self.config})"
        if (c.get("mycall") or "").upper() != self.call:
            return f"Pat's callsign is {c.get('mycall') or 'not set'}, not {self.call}"
        if not c.get("secure_login_password"):
            return "Pat needs your Winlink password: on the Pi run  pat configure  and fill in secure_login_password"
        return ""

    def status(self) -> dict:
        why = self.why_not()
        waiting = len(self.store.winlink_due(self.call, self.now() + 1e9)) + len(self.store.winlink_ids("queued"))
        return {"enabled": self.enabled, "ready": not why, "why": why, "to": self.to, "after_min": self.after_min,
                "connect": self.connect, "waiting": waiting, "outbox": self.outbox(),
                "handed": self.store.winlink_handed(), "last_ok": self.last["ok"], "last_at": self.last["at"],
                "last_why": self.last["why"], "last_ok_at": self.last["ok_at"]}

    def ensure_config(self) -> bool:
        """Create Pat's config (via Pat itself) with our call and grid; never touches the password."""
        if not self._pat_found():
            return False
        if not self.config.exists():
            import subprocess
            self.config.parent.mkdir(parents=True, exist_ok=True)
            env = dict(os.environ, EDITOR="true", VISUAL="true")
            subprocess.run(self._args() + ["configure"], input="n\n", text=True, encoding="utf-8", env=env,
                           capture_output=True, timeout=30)
        c = self._pat_conf()
        if not c:
            return False
        changed = False
        if not c.get("mycall"):
            c["mycall"], changed = self.call, True
        if not c.get("locator") and self.grid:
            c["locator"], changed = self.grid, True
        if changed:
            tmp = self.config.with_suffix(".tmp")
            tmp.write_text(json.dumps(c, indent=2), encoding="utf-8")
            tmp.chmod(0o600)
            tmp.replace(self.config)
        return True

    # --- talking to Pat ---------------------------------------------------------------------------------
    async def _pat(self, args: list[str], stdin: str) -> tuple[int, str]:
        p = await asyncio.create_subprocess_exec(*self._args(), *args, stdin=asyncio.subprocess.PIPE,
                                                 stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        try:
            out, _ = await asyncio.wait_for(p.communicate(stdin.encode()), self.timeout_s)
        except asyncio.TimeoutError:
            p.kill()
            await p.wait()
            return 124, f"Pat took longer than {int(self.timeout_s)} s"
        return p.returncode or 0, out.decode(errors="replace")

    async def _compose(self, subject: str, body: str) -> tuple[bool, str]:
        rc, out = await self._pat(["compose", "-s", subject, self.to], body)
        return rc == 0, out.strip().splitlines()[-1] if out.strip() else f"pat compose exit {rc}"

    async def _send(self) -> tuple[bool, str]:
        # "a" answers any interactive question (e.g. account activation) with abort; we checked the password.
        rc, out = await self._pat(["--send-only", "connect", self.connect], "a\n" * 5)
        lines = [ln for ln in out.strip().splitlines() if ln.strip()]
        if rc == 0 and self.outbox() == 0:
            return True, lines[-1] if lines else "sent"
        bad = [ln for ln in lines if any(w in ln.lower() for w in ("unable", "error", "fail", "refused", "no such", "timeout"))]
        return False, (bad or lines or [f"pat connect exit {rc}"])[-1][-200:]

    def _digest(self, rows: list[dict]) -> tuple[str, str]:
        n = len(rows)
        subject = f"HAMLET {self.call}: {n} message{'s' if n != 1 else ''} for you"
        lines = [f"{n} message{'s' if n != 1 else ''} reached your hamlet {self.call} and "
                 f"{'haven' if n != 1 else 'hasn'}'t been read yet.", ""]
        for m in rows:
            when = time.strftime("%Y-%m-%d %H%MZ", time.gmtime(m["ts"]))
            lines += [f"From {m['frm']} via {m['via']}, {when}:", f"  {m['text']}", ""]
        lines += ["Read and reply in the HAMLET console.",
                  f"-- HAMLET {self.call}{' (' + self.grid[:4] + ')' if self.grid else ''}, handed to Winlink by Pat"]
        return subject, "\n".join(lines) + "\n"

    def _note(self, ok: bool, why: str, sent: int = 0) -> dict:
        self.last.update(ok=ok, at=self.now(), why=why, sent=sent)
        if ok:
            self.last["ok_at"] = self.now()
        if self.bus is not None:
            self.bus.publish("winlink", ok=ok, text=why, sent=sent)
        return {"ok": ok, "why": why, "sent": sent}

    # --- the escalation --------------------------------------------------------------------------------
    async def run(self, force: bool = False) -> dict:
        why = self.why_not()
        if why:
            return {"ok": False, "why": why, "sent": 0}
        async with self._lock:
            before = self.now() + 1 if force else self.now() - self.after_min * 60
            rows = self.store.winlink_due(self.call, before)
            if rows:
                ok, msg = await self._compose(*self._digest(rows))
                if not ok:
                    return self._note(False, f"Pat couldn't queue the message: {msg}")
                self.store.winlink_mark([m["id"] for m in rows], "queued")
            queued = self.store.winlink_ids("queued")
            if not queued and self.outbox() == 0:
                return {"ok": True, "why": "nothing waiting", "sent": 0}
            if not force and not rows and self.last["ok"] is False and self.now() - (self.last["at"] or 0) < self.retry_s:
                return {"ok": False, "why": "waiting to retry: " + self.last["why"], "sent": 0}
            ok, msg = await self._send()
            if not ok:
                return self._note(False, msg)
            self.store.winlink_mark(queued, "sent " + _hhmmz(self.now()), only="queued")
            return self._note(True, f"handed {len(queued)} message{'s' if len(queued) != 1 else ''} to Winlink for {self.to}", len(queued))

    async def test(self) -> dict:
        why = self.why_not()
        if why:
            return {"ok": False, "why": why, "sent": 0}
        async with self._lock:
            ok, msg = await self._compose(f"HAMLET {self.call}: test",
                                          f"This is a test from your hamlet {self.call}. If you can read it, the Winlink last hop works.\n")
            if not ok:
                return self._note(False, f"Pat couldn't queue the test: {msg}")
            ok, msg = await self._send()
            return self._note(ok, f"test sent to {self.to}" if ok else msg)

    # --- background loop -------------------------------------------------------------------------------
    async def _loop(self):
        while True:
            try:
                await self.run()
            except Exception as e:  # never let the last hop take the station down
                self._note(False, f"error: {e}")
            await asyncio.sleep(self.every_s)

    def start(self):
        if self.enabled and self._task is None:
            try:
                self.ensure_config()
            except Exception:
                pass
            self._task = asyncio.create_task(self._loop())

    async def stop(self):
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass
            self._task = None
