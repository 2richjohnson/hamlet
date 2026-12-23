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


class PortAudioTap(AudioTap):
    """Windows/macOS: capture through PortAudio (sounddevice). The OS mixer lets Direwolf listen too."""

    def __init__(self, name: str, sd=None):
        super().__init__([])
        self.name, self._sd, self.stream = name, sd, None

    def _find(self, sd) -> int:
        devs, apis = sd.query_devices(), sd.query_hostapis()
        mme = next((i for i, a in enumerate(apis) if a["name"] == "MME"), None)
        hits = [i for i, d in enumerate(devs) if d["max_input_channels"] > 0 and self.name in d["name"]]
        hits.sort(key=lambda i: devs[i]["hostapi"] != mme)  # MME first: same names Direwolf uses
        if not hits:
            raise OSError(f"no input device matching '{self.name}'")
        return hits[0]

    async def _pump(self) -> None:
        loop = asyncio.get_running_loop()
        try:
            sd = self._sd
            if sd is None:
                import sounddevice as sd
            idx = self._find(sd)
            decim = 1
            try:
                sd.check_input_settings(device=idx, samplerate=RATE, channels=1, dtype="int16")
                rate = RATE
            except Exception:  # device only does its native rate: take 48 kHz and average down
                rate, decim = 48000, 6
            import array

            def cb(indata, frames, t, status):
                data = bytes(indata)
                if decim > 1:
                    a = array.array("h", data)
                    data = array.array("h", (sum(a[i:i + decim]) // decim for i in range(0, len(a) - decim + 1, decim))).tobytes()
                loop.call_soon_threadsafe(self._send, data)

            self.stream = sd.RawInputStream(device=idx, samplerate=rate, channels=1, dtype="int16",
                                            blocksize=512 * decim, callback=cb)
            self.stream.start()
            await asyncio.Event().wait()  # runs until stop() cancels us
        except asyncio.CancelledError:
            raise
        except Exception as e:
            self.error = f"audio capture failed: {e}"
            self._send(None)

    async def stop(self) -> None:
        if self.stream is not None:
            with contextlib.suppress(Exception):
                self.stream.stop()
                self.stream.close()
            self.stream = None
        await super().stop()


class TcpTap(AudioTap):
    """Receive audio from another computer: connect to tcp://host:port/name, send the name and a newline, then read
    8 kHz 16-bit mono (what the SDR monitor's sdrmulti.py --tap-port serves)."""

    def __init__(self, url: str):
        super().__init__([])
        from urllib.parse import urlparse
        u = urlparse(url)
        self.host, self.port, self.name = u.hostname or "", u.port or 8073, (u.path or "/").strip("/")
        self.writer = None

    async def _pump(self) -> None:
        try:
            r, self.writer = await asyncio.wait_for(asyncio.open_connection(self.host, self.port), 5)
            self.writer.write(self.name.encode() + b"\n")
            await self.writer.drain()
        except (OSError, asyncio.TimeoutError) as e:
            self.error = f"can't reach the monitor at {self.host}:{self.port} ({e or 'timed out'})"
            self._send(None)
            return
        while True:
            try:
                data = await r.read(CHUNK)
            except OSError as e:
                data, self.error = b"", f"the monitor at {self.host} dropped the audio ({e})"
            if not data:
                self.error = self.error or f"the monitor at {self.host} stopped sending audio"
                self._send(None)
                return
            self._send(data)

    async def stop(self) -> None:
        w, self.writer = self.writer, None
        if w is not None:
            w.close()
        await super().stop()


class AudioTaps:
    def __init__(self, cmd_for=arecord_cmd):
        self.cmd_for = cmd_for
        self.taps: dict[str, AudioTap] = {}

    def tap(self, key: str, device: str) -> AudioTap:
        t = self.taps.get(key)
        if t is None:
            t = self.taps[key] = (TcpTap(device) if device.startswith("tcp://")
                                  else PortAudioTap(device[3:]) if device.startswith("sd:")
                                  else AudioTap(self.cmd_for(device)))
        return t

    async def stop(self) -> None:
        for t in self.taps.values():
            await t.stop()
