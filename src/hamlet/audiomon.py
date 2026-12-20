"""Stream a radio's receive audio to the console (waterfall) without disturbing Direwolf.

One `arecord` per channel, started when the first browser starts watching and stopped when the last
one leaves. Raw 16-bit mono PCM at 8 kHz (16 kB/s): the browser does the FFT, so the Pi just forwards bytes.
"""
from __future__ import annotations

import asyncio
import contextlib

RATE = 8000
CHUNK = 1024  # bytes = 512 samples = 64 ms


def arecord_cmd(device: str) -> list[str]:
    return ["arecord", "-q", "-D", device, "-f", "S16_LE", "-r", str(RATE), "-c", "1", "-t", "raw"]


class AudioTap:
    def __init__(self, cmd: list[str]):
        self.cmd = cmd
        self.clients: set[asyncio.Queue] = set()
        self.proc = None
        self.task = None
        self.error = ""

    async def join(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=32)
        self.clients.add(q)
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self._pump())
        return q

    async def leave(self, q: asyncio.Queue) -> None:
        self.clients.discard(q)
        if not self.clients:
            await self.stop()

    async def _pump(self) -> None:
        try:
            self.proc = await asyncio.create_subprocess_exec(*self.cmd, stdout=asyncio.subprocess.PIPE,
                                                             stderr=asyncio.subprocess.PIPE)
        except OSError as e:
            self.error = str(e)
            self._send(None)
            return
        while True:
            data = await self.proc.stdout.read(CHUNK)
            if not data:
                err = (await self.proc.stderr.read()).decode(errors="replace").strip()
                self.error = err or "audio capture stopped"
                self._send(None)
                return
            self._send(data)

    def _send(self, data) -> None:
        for q in list(self.clients):
            if q.full():  # slow browser: drop the oldest rather than fall behind
                with contextlib.suppress(asyncio.QueueEmpty):
                    q.get_nowait()
            q.put_nowait(data)

    async def stop(self) -> None:
        """Synchronous at heart: it may run while the caller is being cancelled (browser closed the socket)."""
        proc, task = self.proc, self.task
        self.proc = self.task = None
        if proc and proc.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                proc.terminate()
            asyncio.get_running_loop().create_task(self._reap(proc))
        if task:
            task.cancel()

    @staticmethod
    async def _reap(proc) -> None:
        with contextlib.suppress(Exception):
            await asyncio.wait_for(proc.wait(), 3)
        if proc.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                proc.kill()


class AudioTaps:
    def __init__(self, cmd_for=arecord_cmd):
        self.cmd_for = cmd_for
        self.taps: dict[str, AudioTap] = {}

    def tap(self, key: str, device: str) -> AudioTap:
        t = self.taps.get(key)
        if t is None:
            t = self.taps[key] = AudioTap(self.cmd_for(device))
        return t

    async def stop(self) -> None:
        for t in self.taps.values():
            await t.stop()
