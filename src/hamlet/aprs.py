"""APRS message helpers (APRS101 ch.14, plus the 'reply-ack' {MM}AA form)."""
from __future__ import annotations

from dataclasses import dataclass

MAX_TEXT = 67


@dataclass
class Message:
    src: str
    to: str
    text: str
    msgid: str | None = None
    is_ack: bool = False
    is_rej: bool = False


def parse_message(src: str, info: bytes) -> Message | None:
    try:
        s = info.decode("ascii", errors="replace")
    except Exception:  # pragma: no cover
        return None
    if len(s) < 11 or s[0] != ":" or s[10] != ":":
        return None
    to = s[1:10].strip().upper()
    body = s[11:].strip()  # Yaesu radios end messages and acks with CR (ack816\r): not part of the text or msgid
    for kind in ("ack", "rej"):
        if body.startswith(kind) and 0 < len(body) - 3 <= 5 and " " not in body:
            return Message(src, to, "", body[3:].split("}")[0], is_ack=kind == "ack", is_rej=kind == "rej")
    text, msgid = body, None
    if "{" in body:
        text, _, tail = body.rpartition("{")
        msgid = tail.split("}")[0].strip() or None
    return Message(src, to, text.strip(), msgid)


def _head(to: str) -> bytes:
    return f":{to.upper():<9}:".encode("ascii")


def build_message(to: str, text: str, msgid: str | None = None) -> bytes:
    t = text[:MAX_TEXT]
    return _head(to) + t.encode("ascii", "replace") + (f"{{{msgid}".encode() if msgid else b"")


def build_ack(to: str, msgid: str) -> bytes:
    return _head(to) + f"ack{msgid}".encode()


def chunk(text: str, limit: int = MAX_TEXT) -> list[str]:
    """Split on word boundaries into <=limit parts, numbering them '(i/n)' if more than one."""
    words = " ".join(text.split()).split(" ")
    if len(" ".join(words)) <= limit:
        return [" ".join(words)]
    for n_digits in (1, 2, 3):
        room = limit - len(f" ({'9' * n_digits}/{'9' * n_digits})")
        parts, cur = [], ""
        for w in words:
            while len(w) > room:  # hard-split monster words
                if cur:
                    parts.append(cur)
                    cur = ""
                parts.append(w[:room])
                w = w[room:]
            cand = f"{cur} {w}" if cur else w
            if len(cand) <= room:
                cur = cand
            else:
                parts.append(cur)
                cur = w
        if cur:
            parts.append(cur)
        if len(str(len(parts))) <= n_digits:
            n = len(parts)
            return [f"{p} ({i}/{n})" for i, p in enumerate(parts, 1)]
    raise ValueError("text too long to chunk")
