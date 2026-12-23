"""What differs between operating systems, in one place: data folder, serial ports, sound cards.

Linux keeps its stable names (/dev/serial/by-id, ALSA card names). Windows and macOS use pyserial's port
list (COM5...) and PortAudio's device list (via the optional `sounddevice` package).
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"


def data_dir() -> Path:
    if IS_WINDOWS:
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / "HAMLET"
    if IS_MAC:
        return Path.home() / "Library/Application Support/HAMLET"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "hamlet"


def serial_ports() -> list[dict]:
    """[{device, label}] - stable names first where the OS has them."""
    out, seen = [], set()
    by_id = Path("/dev/serial/by-id")
    if by_id.is_dir():
        for p in sorted(by_id.iterdir()):
            out.append({"device": str(p), "label": p.name})
            seen.add(os.path.realpath(p))
    try:
        from serial.tools import list_ports
        for p in sorted(list_ports.comports(), key=lambda p: p.device):
            if os.path.realpath(p.device) in seen:
                continue
            desc = p.description if p.description and p.description != "n/a" else ""
            out.append({"device": p.device, "label": f"{p.device}{' - ' + desc if desc else ''}"})
    except Exception:  # pyserial missing or the OS refused: the list is just shorter
        pass
    return out


def parse_asound(text: str) -> list[dict]:
    """/proc/asound/cards -> radio-worthy cards (skips the Pi's headphone jack and HDMI)."""
    return [{"device": f"plughw:CARD={m[1]},DEV=0", "label": m[2].strip()}
            for m in re.finditer(r"^\s*\d+ \[(\w+)\s*\]: .+? - (.+)$", text, re.M)
            if not re.match(r"(Headphones|vc4hdmi)", m[1])]


def hardware_name(device_name: str) -> str:
    """'Microphone (USB Audio CODEC)' -> 'USB Audio CODEC': the part Windows shares between a card's
    input and output names, which is what Direwolf matches on (a case-sensitive substring)."""
    m = re.search(r"\(([^()]+)\)\s*$", device_name)
    return (m[1] if m else device_name).strip()


def portaudio_inputs(sd=None) -> list[dict]:
    """Sound cards as PortAudio sees them (Windows: the MME names Direwolf also lists)."""
    if sd is None:
        try:
            import sounddevice as sd  # optional on Linux, installed on Windows
        except Exception:
            return []
    try:
        apis = sd.query_hostapis()
        devs = sd.query_devices()
    except Exception:
        return []
    prefer = next((i for i, a in enumerate(apis) if a["name"] == "MME"), None)
    out, seen = [], set()
    for d in devs:
        if d["max_input_channels"] < 1 or (prefer is not None and d["hostapi"] != prefer):
            continue
        hw = hardware_name(d["name"])
        if hw in seen or re.search(r"(?i)sound mapper|primary sound|stereo mix", d["name"]):
            continue
        seen.add(hw)
        out.append({"device": hw, "label": d["name"]})
    return out


def audio_devices() -> list[dict]:
    p = Path("/proc/asound/cards")
    if p.exists():
        try:
            return parse_asound(p.read_text())
        except OSError:
            return []
    return portaudio_inputs()


def missing_hardware(audio: str, ptt: str = "", cards_file: Path = Path("/proc/asound/cards")) -> str:
    """What the Pi can't see of a radio's cable, in words ("" if it all looks present, or we can't tell).
    Linux only: a USB sound card that dropped off the bus (an AIOC after RF got into it) vanishes from
    /proc/asound/cards, and its serial PTT device from /dev."""
    from .audio_share import card_of
    gone = []
    c = card_of(audio)
    if c and not c[0].isdigit() and cards_file.exists():
        try:
            names = {m[1] for m in re.finditer(r"^\s*\d+ \[(\w+)\s*\]", cards_file.read_text(), re.M)}
        except OSError:
            names = None
        if names is not None and c[0] not in names:
            gone.append(f"sound card {c[0]}")
    dev = (ptt or "").split()[0] if (ptt or "").startswith("/dev/") else ""
    if dev and not Path(dev).exists():
        gone.append(f"PTT port {Path(dev).name}")
    return " and ".join(gone)


def is_alsa_name(dev: str) -> bool:
    return bool(re.match(r"^(plug)?hw:|^hamlet_|^default$|^plug:", (dev or "").strip()))


def find_program(name: str, extra_dirs: list[Path] = ()) -> str | None:
    """Look for a helper program (direwolf, rigctld, jf8call) next to HAMLET, in its programs folder, then PATH."""
    import shutil
    exe = name + (".exe" if IS_WINDOWS else "")
    dirs = [*extra_dirs, data_dir() / "programs"]
    if getattr(sys, "frozen", False):  # packaged HAMLET.exe: look beside it too
        dirs.insert(0, Path(sys.executable).parent / "programs")
    for d in dirs:
        if d.is_dir():
            for p in sorted(d.rglob(exe)):
                return str(p)
    return shutil.which(name)
