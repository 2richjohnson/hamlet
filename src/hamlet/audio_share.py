"""Share each radio's sound card so Direwolf and the console's waterfall can listen at the same time.

ALSA's dsnoop lets several programs capture from one card. HAMLET writes a marked block in ~/.asoundrc:
    pcm.hamlet_<key>_snoop   shared capture from the card (what the waterfall reads)
    pcm.hamlet_<key>         Direwolf's device: shared capture + the card's normal playback (TX audio)
Anything else in ~/.asoundrc is left alone.
"""
from __future__ import annotations

import re
import zlib
from pathlib import Path

from .config import Config

BEGIN, END = "# >>> HAMLET shared audio (managed by hamlet; edits here are overwritten) >>>", "# <<< HAMLET <<<"
RATE = 48000


def card_of(audio: str) -> tuple[str, int] | None:
    """'plughw:CARD=CODEC,DEV=0' / 'plughw:CODEC,0' / 'hw:1,0' -> ('CODEC', 0)."""
    m = re.match(r"^(?:plug)?hw:(?:CARD=)?([^,]+)(?:,(?:DEV=)?(\d+))?$", (audio or "").strip())
    return (m[1], int(m[2] or 0)) if m else None


def shared(cfg: Config) -> bool:
    """Linux only: Windows/macOS audio already lets several programs listen to one card."""
    from .hostos import IS_MAC, IS_WINDOWS
    return (not IS_WINDOWS and not IS_MAC and cfg.system.get("manage") in ("systemd-user", "supervisor")
            and cfg.system.get("share_audio", True))


def capture_channels(card: str, root: Path = Path("/proc/asound")) -> int:
    try:
        text = (root / card / "stream0").read_text()
        cap = text[text.index("Capture"):]
        m = re.search(r"Channels:\s*(\d+)", cap)
        return int(m[1]) if m else 1
    except (OSError, ValueError):
        return 1


def device_for(ch) -> str:
    return f"hamlet_{ch.key}"


def monitor_device(cfg: Config, ch) -> str | None:
    """What the waterfall can read from without disturbing Direwolf (None = not shared)."""
    from .hostos import is_alsa_name
    if ch.kind == "js8" or not ch.audio:
        return None
    if not is_alsa_name(ch.audio):  # Windows/macOS device name: read it through PortAudio
        return "sd:" + ch.audio
    if not shared(cfg) or not card_of(ch.audio):
        return None
    return f"plug:hamlet_{ch.key}_snoop"


def asound_block(cfg: Config, chans=capture_channels) -> str:
    out = [BEGIN]
    for ch in cfg.channels:
        c = card_of(ch.audio)
        if ch.kind == "js8" or c is None:
            continue
        card, dev = c
        key = 4100 + zlib.crc32(ch.key.encode()) % 50000  # stable ipc key per channel
        out += [
            f"pcm.hamlet_{ch.key}_snoop {{",
            f"  type dsnoop",
            f"  hint {{ show on description \"HAMLET shared input: {ch.name}\" }}",
            f"  ipc_key {key}",
            f"  ipc_perm 0660",
            f"  slave {{ pcm \"hw:{card},{dev}\" rate {RATE} channels {chans(card)} format S16_LE"
            f" period_size 1024 buffer_size 8192 }}",
            "}",
            f"pcm.hamlet_{ch.key} {{",
            "  type asym",
            f"  hint {{ show on description \"HAMLET: {ch.name}\" }}",
            f"  capture.pcm \"plug:hamlet_{ch.key}_snoop\"",
            f"  playback.pcm \"plughw:{card},{dev}\"",
            "}",
        ]
    out.append(END)
    return "\n".join(out) + "\n"


def merge_asoundrc(existing: str, block: str) -> str:
    if BEGIN in existing and END in existing:
        a, b = existing.index(BEGIN), existing.index(END) + len(END)
        rest = existing[b:].lstrip("\n")
        return existing[:a] + block + (("\n" + rest) if rest else "")
    return (existing.rstrip("\n") + "\n\n" if existing.strip() else "") + block
