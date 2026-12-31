"""Radio control through Hamlib's rigctld (one CAT owner, shared by Direwolf, HAMLET and later JS8Call).

HAMLET polls the radio for the console's radio panel and gives the compliance guard the radio's
*actual* frequency, so a radio tuned by hand can't fool the guard.
"""
from __future__ import annotations

import asyncio
import time

def tx_summary(samples: list[tuple[float, float, float]]) -> dict:
    """One transmission's meters: the typical (median) reading, plus the peaks. A reading taken as the radio keys up or
    drops back can spike (an "SWR 5.0" or "ALC 1.0" the radio's own meter never shows), so the median is what to judge
    the transmission by; the peaks are kept for the curious."""
    import statistics
    cols = list(zip(*samples)) or [(), (), ()]
    med = [round(statistics.median(c), 2) if c else 0 for c in cols]
    return {"ts": time.time(), "watts": med[0], "swr": med[1], "alc": med[2],
            "swr_peak": max(cols[1], default=0), "alc_peak": max(cols[2], default=0), "samples": len(samples)}


PRESETS = [  # (label, Hz, Hamlib mode); DATA modes keep the mic muted and the passband right
    ("Net 105 (20m pkt)", 14_105_000, "PKTLSB"),
    ("Net 40 (40m pkt)", 7_104_000, "PKTLSB"),
    ("Net 30 (30m pkt)", 10_144_000, "PKTLSB"),
    ("JS8 20m", 14_078_000, "PKTUSB"),
    ("JS8 40m", 7_078_000, "PKTUSB"),
    ("VARA 20m (VarAC 14.105 USB)", 14_105_000, "PKTUSB"),
    ("VARA 40m (VarAC 7.105 USB)", 7_105_000, "PKTUSB"),
    ("PSK31 40m", 7_070_000, "PKTUSB"),
    ("PSK31 20m", 14_070_000, "PKTUSB"),
]
NETS = [  # well-known spots, so heard lists can say "Net 40" instead of a bare number. Sideband matters at shared
    # spots: 14.105 LSB is Net 105 packet, 14.105 USB is the VarAC calling frequency.
    (14.105, "Net 105", "LSB"), (7.104, "Net 40", "LSB"), (10.144, "Net 30", "LSB"),
    (14.105, "VarAC 20m", "USB"), (7.105, "VarAC 40m", "USB"),
    (14.078, "JS8 20m", ""), (7.078, "JS8 40m", ""), (14.070, "PSK31 20m", ""), (7.070, "PSK31 40m", ""),
    (144.390, "APRS", ""), (145.010, "Pkt 145.010", ""),
]


def net_label(mhz: float | None, mode: str | None = None) -> str:
    if mhz is None:
        return ""
    m = (mode or "").upper()
    for f, name, side in NETS:
        if abs(mhz - f) <= 0.002 and (not side or not m or side in m or not ("USB" in m or "LSB" in m)):
            return f"{name} · {f:.3f}"
    return f"{mhz:.3f} MHz"


MODES = ("PKTLSB", "PKTUSB", "LSB", "USB", "CW", "FM", "PKTFM", "AM")
PASSBAND = {"PKTUSB": 3000, "USB": 3000, "LSB": 3000, "PKTLSB": 1200, "CW": 500}  # Hz; JS8/VARA need the
# full 3 kHz, 300-baud packet is happier narrow, but not 500: radios centre that filter on 1500 Hz and the tones are
# 1600/1800, so the 1800 Hz tone sat on the edge (FT-991A: ~19 dB down). 1200 Hz (the FT-991A rounds 1000 up to it)
# passes ~800-2100 Hz on radios centred at 1500. Radios otherwise pick their own default (often 500 in DATA).
STALE_S = 10  # older readings are not trusted by the guard


class RigError(RuntimeError):
    pass


class Rig:
    def __init__(self, host: str = "127.0.0.1", port: int = 4532, max_watts: float = 100, name: str = "Radio",
                 channel: str = "", bus=None, poll_s: float = 1.0, presets: list | None = None):
        self.presets = [tuple(p) for p in presets] if presets else list(PRESETS)
        self.host, self.port, self.max_watts, self.name, self.channel = host, port, max_watts, name, channel
        self.bus, self.poll_s = bus, poll_s
        self.settle_s = 0.4  # how long a band change takes to settle before the mode is set
        self._r = self._w = None
        self._lock = asyncio.Lock()
        self.state: dict = {"up": False}
        self.updated = 0.0
        self._task = None
        self.on_tx_end = None  # callback(last_tx, state) when a transmission ends (transmit audio feedback)

    # ------------------------------------------------------------ wire
    async def _cmd(self, line: str, lines: int = 1) -> list[str]:
        async with self._lock:
            if self._w is None:
                self._r, self._w = await asyncio.wait_for(asyncio.open_connection(self.host, self.port), 3)
            try:
                self._w.write((line + "\n").encode())
                await self._w.drain()
                out = []
                for _ in range(lines):
                    ln = (await asyncio.wait_for(self._r.readline(), 3)).decode().strip()
                    if not ln:
                        raise ConnectionError("rigctld closed")
                    out.append(ln)
                    if ln.startswith("RPRT -"):
                        raise RigError(f"rigctld error {ln[5:]} for '{line}'")
                return out
            except (OSError, asyncio.TimeoutError, ConnectionError):
                self._close()
                raise

    def _close(self) -> None:
        if self._w is not None:
            self._w.close()
        self._r = self._w = None

    async def _level(self, name: str) -> float | None:
        try:
            return float((await self._cmd(f"l {name}"))[0])
        except RigError:
            return None

    # ------------------------------------------------------------ reads
    async def read(self) -> dict:
        freq = int(float((await self._cmd("f"))[0]))
        mode, pb = await self._cmd("m", 2)
        ptt = (await self._cmd("t"))[0] == "1"
        power = await self._level("RFPOWER")
        st = {"up": True, "name": self.name, "channel": self.channel, "freq": freq, "mode": mode,
              "net": net_label(freq / 1e6, mode),
              "passband": int(pb), "ptt": ptt,
              "power_set_w": round(power * self.max_watts) if power is not None else None}
        if ptt:  # meters only mean something while transmitting
            st["watts"] = await self._level("RFPOWER_METER_WATTS")
            st["swr"] = await self._level("SWR")
            st["alc"] = await self._level("ALC")
            if not self.state.get("ptt") or not hasattr(self, "_tx"):
                self._tx = []  # a new transmission
            self._tx.append((st["watts"] or 0, st["swr"] or 0, st["alc"] or 0))
            st["last_tx"] = tx_summary(self._tx)
        elif "last_tx" in self.state:
            st["last_tx"] = self.state["last_tx"]
        return st

    def actual_mhz(self) -> float | None:
        if self.state.get("up") and time.time() - self.updated < STALE_S:
            return self.state["freq"] / 1e6
        return None

    def actual_mode(self) -> str | None:
        if self.state.get("up") and time.time() - self.updated < STALE_S:
            return self.state.get("mode")
        return None

    # ------------------------------------------------------------ writes
    async def tune(self, hz: int, mode: str | None = None, width: int | None = None) -> dict:
        """Frequency, then mode with a filter width: `width` Hz, else the mode's own (PASSBAND)."""
        if not 1_800_000 <= hz <= 450_000_000:
            raise RigError("frequency out of range")
        if mode and mode not in MODES:
            raise RigError(f"mode must be one of {', '.join(MODES)}")
        if (await self._cmd("t"))[0] == "1":
            raise RigError("radio is transmitting; try again in a moment")
        cur = await self._cmd("f")
        new_band = not cur or not cur[0].strip().isdigit() or int(cur[0]) // 1_000_000 != hz // 1_000_000
        await self._cmd(f"F {hz}")
        if mode:
            # Changing band makes radios like the FT-991A recall that band's last mode a moment later, which can
            # overwrite a mode set straight away (JS8 on 40 m landing in PKTLSB). Wait, set it, and check it stuck.
            if new_band:
                await asyncio.sleep(self.settle_s)
            for attempt in range(4):
                await self._cmd(f"M {mode} {width or PASSBAND.get(mode, 0)}")
                await asyncio.sleep(self.settle_s if attempt else self.settle_s / 2)
                if (await self._cmd("m", 2))[0].strip() == mode:
                    break
            else:
                st = await self.refresh()
                raise RigError(f"the radio stayed in {st.get('mode')} after asking for {mode} four times")
        return await self.refresh()

    async def set_power(self, watts: float) -> dict:
        if not 5 <= watts <= self.max_watts:
            raise RigError(f"power must be 5-{self.max_watts:g} W")
        await self._cmd(f"L RFPOWER {watts / self.max_watts:.2f}")
        return await self.refresh()

    async def refresh(self) -> dict:
        was = self.state
        self.state = await self.read()
        self.updated = time.time()
        if was.get("ptt") and not self.state.get("ptt") and self.state.get("last_tx") and self.on_tx_end:
            try:  # a transmission just ended: its meters, for the transmit audio feedback (txaudio.TxLog)
                self.on_tx_end(self.state["last_tx"], self.state)
            except Exception:  # noqa: BLE001 - feedback must never stop the rig loop
                pass
        if self.bus and (self.state != was):
            self.bus.publish("rig", **self.state)
        return self.state

    # ------------------------------------------------------------ loop
    async def run(self) -> None:
        down_logged = False
        while True:
            try:
                await self.refresh()
                down_logged = False
            except Exception as e:  # rigctld not running, radio off, cable out...
                self._close()
                if not down_logged:
                    self.state = {"up": False, "name": self.name, "channel": self.channel, "error": str(e) or type(e).__name__}
                    if self.bus:
                        self.bus.publish("rig", **self.state)
                    down_logged = True
                await asyncio.sleep(5)
                continue
            await asyncio.sleep(0.4 if self.state.get("ptt") else self.poll_s)

    def start(self) -> None:
        self._task = asyncio.create_task(self.run())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass
        self._close()
