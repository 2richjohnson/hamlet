"""A fake JF8Call: its WebSocket API (per jf8call/websocket-api.md), enough to test HAMLET's jf8call profile."""
from __future__ import annotations

import asyncio
import contextlib
import json

from websockets.asyncio.server import serve


# What real JF8Call (0.6.6) auto-answers: only its own "@" forms (jf8message.cpp). JS8Call's "SNR?" isn't matched.
AUTO_FORMS = {"@SNR?", "@INFO?", "@?", "@STATUS?", "@GRID?", "@HEARING?"}


class FakeJF8Call:
    def __init__(self, callsign: str = "W4ERJ"):
        self.port = 0
        self.callsign = callsign
        self.cmds: list[dict] = []  # every command HAMLET sent
        self.auto_replies: list[tuple[str, str]] = []  # (to, query) the fake answered by itself, like the real one
        self.config = {"heartbeatEnabled": True, "autoReply": False}
        self._clients: set = set()
        self._server = None

    async def start(self) -> None:
        self._server = await serve(self._client, "127.0.0.1", 0)
        self.port = list(self._server.sockets)[0].getsockname()[1]

    @property
    def url(self) -> str:
        return f"ws://127.0.0.1:{self.port}"

    async def stop(self) -> None:
        if self._server:
            self._server.close()
            with contextlib.suppress(Exception):
                await asyncio.wait_for(self._server.wait_closed(), 2)

    async def _client(self, ws) -> None:
        self._clients.add(ws)
        try:
            await ws.send(json.dumps({"type": "hello", "data": {"message": "JF8Call WebSocket API", "version": "1.0"}}))
            await ws.send(json.dumps({"type": "event", "event": "status", "data": {"callsign": "W4ERJ"}}))
            async for raw in ws:
                m = json.loads(raw)
                self.cmds.append(m)
                if m.get("cmd") == "config.set":
                    self.config.update(m.get("data", {}))
                if "id" in m:
                    await ws.send(json.dumps({"type": "reply", "id": m["id"], "ok": True, "data": {}}))
                if m.get("cmd") in ("tx.send", "tx.hb"):
                    await self.event("tx.started")
                    await self.event("tx.finished")
        except Exception:
            pass
        finally:
            self._clients.discard(ws)

    async def event(self, name: str, data: dict | None = None) -> None:
        msg = json.dumps({"type": "event", "event": name, **({"data": data} if data is not None else {})})
        for ws in list(self._clients):
            with contextlib.suppress(Exception):
                await ws.send(msg)

    async def decoded(self, frm: str, to: str, body: str, type_name: str = "DirectedMessage", snr: int = -12,
                      freq_hz: float = 1523.0) -> None:
        await self.event("message.decoded", {
            "time": "14:23:00", "utc_iso": "2026-12-20T14:23:00Z", "freq_hz": freq_hz, "snr_db": snr,
            "submode": 0, "submode_name": "Normal", "from": frm, "to": to, "body": body,
            "raw": f"{frm}: {to} {body}".strip(), "type": 2, "type_name": type_name})  # real raw: "K4ABC: W4ERJ SNR?"
        if (self.config.get("autoReply") in (True, "true") and to.upper() == self.callsign
                and body.strip().upper() in AUTO_FORMS):
            self.auto_replies.append((frm, body.strip().upper()))
            await self.event("tx.started")
            await self.event("tx.finished")

    async def frame(self, assembled: str, frame_text: str, complete: bool = False, snr: int = -6,
                    freq_hz: float = 2063.5) -> None:
        """One piece of a longer message, as real JF8Call 0.6.6 reports it (seen 27 Dec on 14.078)."""
        await self.event("message.frame", {
            "assembled_text": assembled, "dial_freq_khz": 14078, "frame_text": frame_text, "frame_type": 0,
            "freq_hz": freq_hz, "is_complete": complete, "snr_db": snr, "submode": 0, "submode_name": "Normal",
            "time": "18:01:31", "utc_iso": "2026-12-27T18:01:31Z"})

    def sent_text(self) -> list[str]:
        return [m["data"]["text"] for m in self.cmds if m.get("cmd") == "tx.send"]

    def sent_on_air(self) -> list[str]:
        """What real JF8Call (0.6.6) puts on the air for each tx.send: without a "submode" field it goes through
        transmitMessage(), which appends " " + a 3-character CRC to any directed message except ACK."""
        out = []
        for m in self.cmds:
            if m.get("cmd") != "tx.send":
                continue
            t, d = m["data"]["text"], m["data"]
            dest, _, body = t.partition(" ")
            directed = bool(body) and dest.upper() != self.callsign
            if "submode" not in d and directed and body.split(": ")[-1].strip().upper() != "ACK":
                t += " CRC"  # stands in for the real checksum characters
            out.append(t)
        return out
