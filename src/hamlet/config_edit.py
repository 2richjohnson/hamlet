"""Small, careful edits to hamlet.toml from the console (keeps the file hand-editable: comments and order stay)."""
from __future__ import annotations

import re

from .config import MIN_BEACON_MIN, ConfigError

APRS_STATUS_MAX = 62  # APRS101: status text without timestamp
BEACON_MAX = 128

BLOCK_START = re.compile(r"\s*\[")


def validate_beacon(kind: str, field: str, text: str, every: float) -> None:
    if any(not (32 <= ord(c) < 127) for c in text):
        raise ConfigError("beacon text must be plain ASCII (no accents, emoji or control characters)")
    limit = APRS_STATUS_MAX if (kind == "aprs" and field == "status") else BEACON_MAX
    if len(text) > limit:
        raise ConfigError(f"{field} is {len(text)} characters; the limit here is {limit}")
    if every and every < MIN_BEACON_MIN:
        raise ConfigError(f"beacons no faster than every {MIN_BEACON_MIN} min (0 = off)")


def _toml_value(v) -> str:
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_toml_value(x) for x in v) + "]"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def set_channel_fields(text: str, key: str, fields: dict) -> str:
    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    starts = [i for i, ln in enumerate(lines) if ln.strip() == "[[channel]]"]
    key_re = re.compile(r'\s*key\s*=\s*"' + re.escape(key) + r'"')
    target = None
    for start in starts:
        end = next((j for j in range(start + 1, len(lines)) if BLOCK_START.match(lines[j])), len(lines))
        if any(key_re.match(lines[j]) for j in range(start, end)):
            target = (start, end)
            break
    if target is None:
        raise KeyError(key)
    start, end = target
    for name, value in fields.items():
        new = f"{name} = {_toml_value(value)}"
        field_re = re.compile(r"(\s*)" + re.escape(name) + r'\s*=\s*(?:"(?:[^"\\]|\\.)*"|[^#\n]*?)(\s*#.*)?$')
        for j in range(start + 1, end):
            m = field_re.match(lines[j].rstrip("\n"))
            if m:
                lines[j] = f"{m.group(1)}{new}{m.group(2) or ''}\n"
                break
        else:
            ins = end
            while ins > start + 1 and not lines[ins - 1].strip():
                ins -= 1
            lines.insert(ins, new + "\n")
            end += 1
    return "".join(lines)


def _replace_in_block(lines: list[str], start: int, end: int, fields: dict) -> None:
    for name, value in fields.items():
        new = f"{name} = {_toml_value(value)}"
        field_re = re.compile(r"(\s*)" + re.escape(name) + r'\s*=\s*(?:"(?:[^"\\]|\\.)*"|\[[^\]]*\]|[^#\n]*?)(\s*#.*)?$')
        for j in range(start + 1, end):
            m = field_re.match(lines[j].rstrip("\n"))
            if m:
                lines[j] = f"{m.group(1)}{new}{m.group(2) or ''}\n"
                break
        else:
            ins = end
            while ins > start + 1 and not lines[ins - 1].strip():
                ins -= 1
            lines.insert(ins, new + "\n")
            end += 1


def set_table_fields(text: str, table: str, fields: dict) -> str:
    """Set keys in a single [table] (created before the first [[channel]] if missing). Comments are kept."""
    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    start = next((i for i, ln in enumerate(lines) if ln.strip() == f"[{table}]"), None)
    if start is None:
        at = next((i for i, ln in enumerate(lines) if ln.strip() == "[[channel]]"), len(lines))
        lines[at:at] = [f"[{table}]\n", "\n"]
        start = at
    end = next((j for j in range(start + 1, len(lines)) if BLOCK_START.match(lines[j])), len(lines))
    _replace_in_block(lines, start, end, fields)
    return "".join(lines)


def remove_channel(text: str, key: str) -> str:
    lines = text.splitlines(keepends=True)
    key_re = re.compile(r'\s*key\s*=\s*"' + re.escape(key) + r'"')
    for i, ln in enumerate(lines):
        if ln.strip() != "[[channel]]":
            continue
        end = next((j for j in range(i + 1, len(lines)) if BLOCK_START.match(lines[j])), len(lines))
        if any(key_re.match(lines[j]) for j in range(i, end)):
            del lines[i:end]
            return "".join(lines)
    raise KeyError(key)


def append_channel(text: str, fields: dict) -> str:
    block = "\n[[channel]]\n" + "".join(f"{k} = {_toml_value(v)}\n" for k, v in fields.items())
    return text.rstrip("\n") + "\n" + block
