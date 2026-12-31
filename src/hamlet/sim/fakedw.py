"""A fake Direwolf: real KISS (TCP) and AGW (TCP) servers with simulated stations on the 'air'.

hamlet connects to it exactly as it would to Direwolf, so the real code paths are exercised.
Run standalone:  python -m hamlet.sim.fakedw --kiss 8001 --agw 8000
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
from collections import defaultdict
from typing import Callable

from .. import aprs
from ..agw import AgwDecoder, AgwFrame, pack
from ..ax25 import Frame, decode, encode
from ..kiss import KissDecoder, kiss_wrap


class FakeDirewolf:
    def __init__(self, host: str = "127.0.0.1", kiss_port: int = 0, agw_port: int = 0,
                 sim_nodes: dict[str, str] | None = None, ack_delay: float = 0.2):
        self.host, self._kp, self._ap = host, kiss_port, agw_port
        self.kiss_port = self.agw_port = 0
        self.sim_nodes = {k.upper(): v for k, v in (sim_nodes or {}).items()}
        self.ack_delay = ack_delay
        self.auto_ack = True
        self.monitoring = False
        self.tx: list[tuple[int, Frame]] = []
        self.registered: set[tuple[int, str]] = set()
        self.screens: dict[str, str] = defaultdict(str)
        self.node_heard: dict[str, str] = defaultdict(str)
        self.disconnected: set[tuple[str, str]] = set()
        self.via: list[str] = []  # digipeaters of the last connect-via ('v')
        self.listeners: list[Callable[[dict], None]] = []
        self._kiss_clients: set[asyncio.StreamWriter] = set()
        self._agw_clients: set[asyncio.StreamWriter] = set()
        self._servers: list[asyncio.base_events.Server] = []
        self._tasks: set[asyncio.Task] = set()

    # ------------------------------------------------------------------ servers
    async def start(self) -> None:
        k = await asyncio.start_server(self._kiss_client, self.host, self._kp)
        a = await asyncio.start_server(self._agw_client, self.host, self._ap)
        self._servers = [k, a]
        self.kiss_port = k.sockets[0].getsockname()[1]
        self.agw_port = a.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        for t in list(self._tasks):
            t.cancel()
        for w in list(self._kiss_clients | self._agw_clients):
            w.close()
        for s in self._servers:
            s.close()
            with contextlib.suppress(Exception):
                await asyncio.wait_for(s.wait_closed(), 1)

    def _emit(self, **ev) -> None:
        for fn in self.listeners:
            fn(ev)

    def _later(self, delay: float, fn, *args) -> None:
        async def run():
            await asyncio.sleep(delay)
            await fn(*args)
        t = asyncio.get_running_loop().create_task(run())
        self._tasks.add(t)
        t.add_done_callback(self._tasks.discard)

    # ------------------------------------------------------------------ KISS
    async def _kiss_client(self, r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        self._kiss_clients.add(w)
        dec = KissDecoder()
        try:
            while data := await r.read(4096):
                for port, payload in dec.feed(data):
                    self._on_tx(port, payload)
        except (ConnectionError, OSError):
            pass
        finally:
            self._kiss_clients.discard(w)

    def _on_tx(self, port: int, payload: bytes) -> None:
        try:
            f = decode(payload)
        except ValueError:
            return
        self.tx.append((port, f))
        self._emit(kind="tx", port=port, src=f.src, dst=f.dst, path=f.path, info=f.info.decode("ascii", "replace"))
        m = aprs.parse_message(f.src, f.info)
        if m and not m.is_ack and not m.is_rej and m.msgid and self.auto_ack:
            self._later(self.ack_delay, self.rx_raw, port, m.to, "APRS", aprs.build_ack(f.src, m.msgid))

    async def rx_raw(self, port: int, src: str, dst: str, info: bytes, path: list[str] | None = None,
                     pid: int | None = 0xF0, control: int = 0x03) -> None:
        """A simulated station is heard on the air (delivered to every KISS client)."""
        frame = kiss_wrap(encode(Frame(src=src, dst=dst, path=path or [], info=info, pid=pid, control=control)), port)
        self._emit(kind="rx", port=port, src=src, dst=dst, info=info.decode("ascii", "replace"))
        for w in list(self._kiss_clients):
            w.write(frame)
            with contextlib.suppress(ConnectionError):
                await w.drain()

    async def rx_aprs(self, port: int, src: str, to: str, text: str, msgid: str | None = None) -> None:
        await self.rx_raw(port, src, "APRS", aprs.build_message(to, text, msgid), path=["WIDE2-1"])

    # ------------------------------------------------------------------ AGW
    async def _agw_client(self, r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        self._agw_clients.add(w)
        dec = AgwDecoder()
        try:
            while data := await r.read(4096):
                for f in dec.feed(data):
                    self._on_agw(w, f)
        except (ConnectionError, OSError):
            pass
        finally:
            self._agw_clients.discard(w)

    def _send(self, w: asyncio.StreamWriter, f: AgwFrame) -> None:
        w.write(pack(f))

    def _client_for(self, port: int, call: str) -> asyncio.StreamWriter | None:
        if (port, call.upper()) in self.registered:
            return next(iter(self._agw_clients), None)
        return None

    def _on_agw(self, w: asyncio.StreamWriter, f: AgwFrame) -> None:
        k = f.kind
        if k == "R":
            self._send(w, AgwFrame("R", data=(2026).to_bytes(4, "little") + (1).to_bytes(4, "little")))
        elif k == "G":
            self._send(w, AgwFrame("G", data=b"3;Port1 sim ch0;Port2 sim ch1;Port3 sim ch2;\0"))
        elif k == "X":
            self.registered.add((f.port, f.call_from.upper()))
            self._send(w, AgwFrame("X", f.port, f.call_from, data=b"\x01"))
        elif k == "x":  # unregister: Direwolf stops accepting connects for that call
            self.registered.discard((f.port, f.call_from.upper()))
        elif k == "m":
            self.monitoring = not self.monitoring
        elif k == "Y":
            self._send(w, AgwFrame("Y", f.port, f.call_from, f.call_to, data=(0).to_bytes(4, "little")))
        elif k == "D":  # hamlet -> remote station
            text = f.data.decode("utf-8", "replace").replace("\r", "\n")
            remote = f.call_to.upper()
            if remote in self.sim_nodes:
                self.node_heard[remote] += text
                reply = f"{remote}> {text.strip()}? Unknown cmd\r" if text.strip() not in ("?", "H", "HELP") else self.sim_nodes[remote] + "\r"
                self._later(0.1, self._agw_out, (AgwFrame("D", f.port, remote, f.call_from, reply.encode(), 0xF0)))
            else:
                self.screens[remote] += text
            self._emit(kind="pkt_to", port=f.port, src=f.call_from, dst=remote, text=text)
        elif k == "d":  # hamlet hangs up
            self.disconnected.add((f.call_to.upper(), f.call_from.upper()))
            self._emit(kind="pkt_disc", port=f.port, src=f.call_from, dst=f.call_to)
            if f.call_to.upper() in self.sim_nodes:
                self._send(w, AgwFrame("d", f.port, f.call_to, f.call_from, b"*** DISCONNECTED\r"))
        elif k in ("C", "v"):  # hamlet connects out (v: through digipeaters)
            if k == "v" and f.data:
                n = f.data[0]
                self.via = [f.data[1 + 10 * i:11 + 10 * i].split(b"\0")[0].decode() for i in range(n)]
            node = f.call_to.upper()
            if node in self.sim_nodes:
                self._send(w, AgwFrame("C", f.port, node, f.call_from, f"*** CONNECTED With Station {node}\r".encode()))
                self._later(0.1, self._agw_out, (AgwFrame("D", f.port, node, f.call_from,
                                                        (self.sim_nodes[node] + "\r").encode(), 0xF0)))
            else:  # nobody answers: Direwolf repeats the SABM, then gives up
                if self.monitoring:
                    for i in range(3):
                        self._later(0.1 + i * 0.1, self._agw_out,
                                    AgwFrame("T", f.port, f.call_from, node,
                                             f" {f.port + 1}:Fm {f.call_from} To {node} <SABM P>[12:00:0{i}]\r".encode()))
                self._later(0.6, self._agw_out, AgwFrame("d", f.port, node, f.call_from,
                                                         f"*** DISCONNECTED RETRYOUT With {node}\r".encode()))

    async def _agw_out(self, f: AgwFrame) -> None:
        for w in list(self._agw_clients):
            self._send(w, f)
            with contextlib.suppress(ConnectionError):
                await w.drain()

    # --- a simulated ham using a terminal program
    async def connect(self, port: int, remote: str, to: str) -> bool:
        w = self._client_for(port, to)
        if not w:
            return False
        self.screens[remote.upper()] += f"*** CONNECTED to {to.upper()}\n"
        # like real Direwolf 1.7 (server.c): the other end started it -> "To Station"
        self._send(w, AgwFrame("C", port, remote, to, f"*** CONNECTED To Station {remote.upper()}\r\0".encode()))  # NUL-ended, like Direwolf
        await w.drain()
        return True

    async def send(self, port: int, remote: str, to: str, text: str) -> None:
        w = self._client_for(port, to)
        if w:
            self.screens[remote.upper()] += "> " + text.replace("\r", "\n")
            self._send(w, AgwFrame("D", port, remote, to, text.encode(), 0xF0))
            await w.drain()

    async def disconnect(self, port: int, remote: str, to: str) -> None:
        w = self._client_for(port, to)
        if w:
            self.screens[remote.upper()] += "*** DISCONNECTED\n"
            self._send(w, AgwFrame("d", port, remote, to, b"*** DISCONNECTED\r"))
            await w.drain()

    def screen(self, remote: str) -> str:
        return self.screens[remote.upper()]


async def _main() -> None:  # pragma: no cover
    ap = argparse.ArgumentParser(description="Fake Direwolf (KISS + AGW) for hamlet development")
    ap.add_argument("--kiss", type=int, default=8001)
    ap.add_argument("--agw", type=int, default=8000)
    a = ap.parse_args()
    dw = FakeDirewolf(kiss_port=a.kiss, agw_port=a.agw, sim_nodes={"K4NOD-7": "K4NOD-7 sim node. ?=help"})
    dw.listeners.append(lambda e: print(e, flush=True))
    await dw.start()
    print(f"fake direwolf: KISS :{dw.kiss_port}  AGW :{dw.agw_port}", flush=True)
    await asyncio.Event().wait()


if __name__ == "__main__":  # pragma: no cover
    asyncio.run(_main())
