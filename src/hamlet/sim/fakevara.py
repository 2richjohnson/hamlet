"""A fake VARA-compatible modem (like XARA) for tests and the simulator: the TCP host interface only.

Commands on <port>, session data on <port>+1. `ring(caller)` simulates a station calling us (answered only
while LISTEN is ON); `say(text)` is the remote station typing; `answer_calls` decides whether our CONNECTs
get through.
"""
from __future__ import annotations

import asyncio


class FakeVara:
    def __init__(self, host: str = "127.0.0.1", port: int = 0):
        self.host, self.port = host, port
        self.cmds: list[str] = []
        self.received = b""  # what HAMLET sent over the air
        self.listening = False
        self.mycall = ""
        self.remote = ""
        self.answer_calls = True
        self._cw = self._dw = None
        self._servers = []
        self.kiss: list[tuple[int, bytes]] = []  # (command, payload) frames sent to our KISS port (broadcasts)
        self.kiss_port = 0

    async def start(self) -> None:
        s1 = await asyncio.start_server(self._cmd_client, self.host, self.port)
        self.port = s1.sockets[0].getsockname()[1]
        try:
            s2 = await asyncio.start_server(self._data_client, self.host, self.port + 1)
        except OSError:  # +1 taken: try again elsewhere
            s1.close()
            self.port = 0
            return await self.start()
        s3 = await asyncio.start_server(self._kiss_client, self.host, 0)
        self.kiss_port = s3.sockets[0].getsockname()[1]
        self._servers = [s1, s2, s3]

    async def _kiss_client(self, r, w) -> None:
        buf = b""
        while chunk := await r.read(1024):
            buf += chunk
            while buf.count(b"\xc0") >= 2:
                a = buf.index(b"\xc0")
                b = buf.index(b"\xc0", a + 1)
                fr, buf = buf[a + 1:b], buf[b + 1:]
                if not fr:
                    buf = b"\xc0" + buf
                    continue
                data = fr[1:].replace(b"\xdb\xdc", b"\xc0").replace(b"\xdb\xdd", b"\xdb")
                self.kiss.append((fr[0] & 0x0F, data))
                self._say("PTT ON")
                self._say("PTT OFF")

    async def stop(self) -> None:
        for w in (self._cw, self._dw):
            if w:
                w.close()
        for s in self._servers:
            s.close()

    def _say(self, line: str) -> None:
        if self._cw:
            self._cw.write((line + "\r").encode())

    async def _cmd_client(self, r, w) -> None:
        self._cw = w
        buf = b""
        while chunk := await r.read(1024):
            buf += chunk
            *lines, buf = buf.split(b"\r")
            for ln in lines:
                self._command(ln.decode())

    def _command(self, c: str) -> None:
        self.cmds.append(c)
        if c.startswith("MYCALL "):
            self.mycall = c.split()[1]
        elif c == "LISTEN ON":
            self.listening = True
        elif c == "LISTEN OFF":
            self.listening = False
        elif c.startswith("CONNECT "):
            _, me, remote = c.split()[:3]
            self._say("OK")
            self._say("PENDING")
            if self.answer_calls:
                self.remote = remote
                self._say(f"CONNECTED {me} {remote} 2300")
            else:
                self._say("DISCONNECTED")
            return
        elif c.startswith("CQFRAME "):
            self._say("OK")
            self._say("PTT ON")
            self._say("PTT OFF")
            return
        elif c in ("DISCONNECT", "ABORT"):
            self._say("OK")
            if self.remote:
                self.remote = ""
                self._say("DISCONNECTED")
            return
        self._say("OK")

    async def _data_client(self, r, w) -> None:
        self._dw = w
        while chunk := await r.read(4096):
            self.received += chunk
            self._say(f"BUFFER {len(chunk)}")
            self._say("PTT ON")
            self._say("PTT OFF")
            self._say("BUFFER 0")

    # --- the other station
    def ring(self, caller: str) -> bool:
        """A station calls us. Only answered while HAMLET has LISTEN ON."""
        if not self.listening:
            return False
        self.remote = caller
        self._say(f"CONNECTED {caller} {self.mycall} 2300")
        return True

    def say(self, text: str) -> None:
        if self._dw:
            self._dw.write((text + "\r").encode())

    def hang_up(self) -> None:
        self.remote = ""
        self._say("DISCONNECTED")
