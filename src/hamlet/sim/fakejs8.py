"""A fake JS8Call: the TCP JSON API only, with simulated JS8 operators."""
from __future__ import annotations

import asyncio
import contextlib
import json
from typing import Callable

from ..js8 import EOM, api_msg


class FakeJS8Call:
    def __init__(self, host: str = "127.0.0.1", port: int = 0):
        self.host, self._p, self.port = host, port, 0
        self.sent: list[str] = []  # what hamlet asked JS8Call to transmit
        self.listeners: list[Callable[[dict], None]] = []
        self._clients: set[asyncio.StreamWriter] = set()
        self._server = None

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._client, self.host, self._p)
        self.port = self._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        for w in list(self._clients):
            w.close()
        if self._server:
            self._server.close()
            with contextlib.suppress(Exception):
                await asyncio.wait_for(self._server.wait_closed(), 1)

    async def _client(self, r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        self._clients.add(w)
        try:
            while line := await r.readline():
                try:
                    m = json.loads(line)
                except ValueError:
                    continue
                if m.get("type") == "TX.SEND_MESSAGE":
                    self.sent.append(m.get("value", ""))
                    for fn in self.listeners:
                        fn({"kind": "js8_tx", "text": m.get("value", "")})
                elif m.get("type") == "STATION.GET_CALLSIGN":
                    w.write(api_msg("STATION.CALLSIGN", "SIM"))
        except (ConnectionError, OSError):
            pass
        finally:
            self._clients.discard(w)

    async def _emit(self, data: bytes, ev: dict) -> None:
        for fn in self.listeners:
            fn(ev)
        for w in list(self._clients):
            w.write(data)
            with contextlib.suppress(ConnectionError):
                await w.drain()

    async def directed(self, frm: str, to: str, text: str, cmd: str = "", grid: str = "", snr: int = -10) -> None:
        body = f"{frm}: {to}{' ' + cmd if cmd else ''}{' ' + text if text else ''} {EOM} "
        await self._emit(api_msg("RX.DIRECTED", body, FROM=frm, TO=to, CMD=" " + cmd if cmd else " ",
                                 TEXT=body, GRID=grid, SNR=snr, FREQ=14079500),
                         {"kind": "js8_rx", "text": body.strip()})

    async def spot(self, call: str, grid: str = "", snr: int = -10) -> None:
        await self._emit(api_msg("RX.SPOT", "", CALL=call, GRID=grid, SNR=snr, FREQ=14079200),
                         {"kind": "js8_spot", "text": f"{call} {grid} {snr}dB"})
