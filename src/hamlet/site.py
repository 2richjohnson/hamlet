"""site.txt: one plain-text file describes the whole microsite.

Format (deliberately tiny, editable in any text editor)::

    === <page-id>            start a page ("root" is required)
    <card line>              first line: the APRS card, <= 67 chars
    <body lines...>          full text (packet / fast-data menu tier)
    => <key> <page> <label>  a numbered choice
    @cw: <text>              optional hand-written CW form

Tiers are derived from what the author wrote, never by AI summarising:
card (APRS) -> cw (first 12 words, or @cw) -> menu (body + choices) -> full.
"""
from __future__ import annotations

from dataclasses import dataclass, field

APRS_MAX = 67
CW_WORDS = 12


class SiteError(ValueError):
    pass


@dataclass
class Page:
    id: str
    card: str
    body: list[str] = field(default_factory=list)
    links: dict[str, tuple[str, str]] = field(default_factory=dict)
    cw: str | None = None


@dataclass
class Site:
    pages: dict[str, Page]

    def page(self, pid: str) -> Page:
        try:
            return self.pages[pid]
        except KeyError:
            raise SiteError(f"no such page: {pid}") from None

    def card(self, pid: str) -> str:
        return self.page(pid).card

    def cw(self, pid: str) -> str:
        p = self.page(pid)
        text = p.cw if p.cw else " ".join(p.card.split()[:CW_WORDS])
        return text.upper() + " K"

    def menu(self, pid: str) -> str:
        p = self.page(pid)
        lines = list(p.body) if p.body else [p.card]
        if p.links:
            lines.append("")
            lines += [f" {k} {label}" for k, (_, label) in p.links.items()]
        nav = "? Help  B Bye" if pid == "root" else "0 Back  B Bye"
        lines += ["", nav]
        return "\n".join(lines)


def parse_site(text: str) -> Site:
    pages: dict[str, Page] = {}
    cur: Page | None = None
    pid: str | None = None
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if line.startswith("==="):
            pid = line[3:].strip()
            if not pid:
                raise SiteError(f"line {n}: page id missing")
            if pid in pages:
                raise SiteError(f"line {n}: duplicate page {pid!r}")
            cur = None
            continue
        if pid is None:
            if line.strip() and not line.startswith("#"):
                raise SiteError(f"line {n}: text before first '=== page'")
            continue
        if cur is None:
            if not line.strip():
                continue
            if len(line) > APRS_MAX:
                raise SiteError(f"line {n}: card for {pid!r} is {len(line)} chars (max {APRS_MAX})")
            cur = pages[pid] = Page(pid, line)
            continue
        if line.startswith("=>"):
            parts = line[2:].split(None, 2)
            if len(parts) < 2:
                raise SiteError(f"line {n}: link needs '=> key page [label]'")
            key, target = parts[0], parts[1]
            cur.links[key] = (target, parts[2] if len(parts) > 2 else target)
        elif line.startswith("@cw:"):
            cur.cw = line[4:].strip()
        elif line.startswith("@"):
            continue  # must-ignore: unknown directives are skipped
        else:
            cur.body.append(line)
    if "root" not in pages:
        raise SiteError("site needs a '=== root' page")
    for p in pages.values():
        while p.body and not p.body[-1].strip():
            p.body.pop()
        for key, (target, _) in p.links.items():
            if target not in pages:
                raise SiteError(f"page {p.id!r} link {key} -> unknown page {target!r}")
    return Site(pages)
