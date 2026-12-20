"""A fake JF8Call: its WebSocket API (per jf8call/websocket-api.md), enough to test HAMLET's jf8call profile."""
from __future__ import annotations

import asyncio
import contextlib
import json

from websockets.asyncio.server import serve


class FakeJF8Call:
    def __init__(self):
        self.port = 0
        self.cmds: list[dict] = []  # every command HAMLET sent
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
            "raw": f"{frm} {to} {body}".strip(), "type": 2, "type_name": type_name})

    def sent_text(self) -> list[str]:
        return [m["data"]["text"] for m in self.cmds if m.get("cmd") == "tx.send"]
