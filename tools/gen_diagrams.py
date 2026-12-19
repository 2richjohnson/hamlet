#!/usr/bin/env python3
"""Generate the illustrated SVG diagrams for the RF Microsite design notes.

Run:  python3 tools/gen_diagrams.py   (writes docs/assets/diagrams/*.svg)
"""
import math
from pathlib import Path
from xml.sax.saxutils import escape as E

OUT = Path(__file__).resolve().parent.parent / "docs" / "assets" / "diagrams"

STYLE = """
<style>
  .lbl{font-size:13px;font-weight:700;fill:#f1f5f9}
  .sub{font-size:10px;fill:#94a3b8}
  .tiny{font-size:8.5px;fill:#94a3b8}
  .reg{font-size:11px;font-weight:700;letter-spacing:2px}
  a{cursor:pointer}
  a:hover .hov{stroke:#fbbf24 !important;stroke-width:2.5}
  a:hover .lbl{fill:#fbbf24}
  @keyframes flow{to{stroke-dashoffset:-24}}
  .rf{fill:none;stroke-dasharray:7 6;animation:flow 1.1s linear infinite}
  @keyframes ping{0%{opacity:.9}100%{opacity:0}}
  .w1{animation:ping 2.4s infinite}.w2{animation:ping 2.4s .8s infinite}.w3{animation:ping 2.4s 1.6s infinite}
  @keyframes blink{50%{opacity:.25}} .led{animation:blink 1.4s infinite}
  @keyframes glow{0%,100%{opacity:.35}50%{opacity:.8}} .glow{animation:glow 4s ease-in-out infinite}
</style>
"""

DEFS = """
<defs>
  <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
    <path d="M 40 0 L 0 0 0 40" fill="none" stroke="#1e293b" stroke-width="0.5"/>
  </pattern>
  <linearGradient id="body" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#374151"/><stop offset="1" stop-color="#111827"/></linearGradient>
  <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0b1026"/><stop offset="1" stop-color="#020617"/></linearGradient>
  <linearGradient id="earth" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#14532d"/><stop offset="1" stop-color="#022c22"/></linearGradient>
  <radialGradient id="core" cx="0.5" cy="0.45" r="0.6"><stop offset="0" stop-color="#78350f"/><stop offset="1" stop-color="#0f172a"/></radialGradient>
  <marker id="arrA" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#fbbf24"/></marker>
  <marker id="arrC" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#22d3ee"/></marker>
  <marker id="arrG" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#4ade80"/></marker>
  <marker id="arrR" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#fb7185"/></marker>
  <marker id="arrV" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#a78bfa"/></marker>
</defs>
"""


def svg(w, h, title, sub, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="ui-monospace, 'JetBrains Mono', 'DejaVu Sans Mono', monospace">
{STYLE}{DEFS}
<clipPath id="clip"><rect width="{w}" height="{h}" rx="14"/></clipPath>
<g clip-path="url(#clip)">
<rect width="{w}" height="{h}" fill="#020617"/><rect width="{w}" height="{h}" fill="url(#grid)"/>
<circle cx="34" cy="36" r="5" fill="#fbbf24" class="w1"/><circle cx="34" cy="36" r="5" fill="#fbbf24"/>
<text x="48" y="41" font-size="18" font-weight="700" fill="#e2e8f0">{E(title)}</text>
<text x="48" y="62" class="sub">{E(sub)}</text>
{body}
</g>
</svg>
"""


def t(x, y, s, size=10, fill="#cbd5e1", anchor="start", weight="400", extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}" {extra}>{E(s)}</text>'


def ht(x, y, scale=1.0, screen="#052e16", glow="#34d399", label=None):
    """Small handheld radio; (x,y) = bottom-centre."""
    s = scale
    w, h = 22 * s, 42 * s
    return (f'<g>'
            f'<rect x="{x - w/2 + 3*s}" y="{y - h - 14*s}" width="{5*s}" height="{16*s}" rx="{2*s}" fill="#0b0f17" stroke="#475569"/>'
            f'<rect x="{x - w/2}" y="{y - h}" width="{w}" height="{h}" rx="{5*s}" fill="url(#body)" stroke="#94a3b8"/>'
            f'<rect x="{x - w/2 + 3*s}" y="{y - h + 4*s}" width="{w - 6*s}" height="{12*s}" rx="{1.5*s}" fill="{screen}" stroke="{glow}" stroke-width="0.8"/>'
            + "".join(f'<circle cx="{x - 5*s + (i % 3) * 5*s}" cy="{y - h + 23*s + (i // 3) * 5*s}" r="{1.2*s}" fill="#64748b"/>' for i in range(9))
            + '</g>')


def hub(x, ground_y, name, color="#fbbf24"):
    """Hub building with mast. Returns svg and antenna-top coordinate."""
    mast_x = x + 30
    top = ground_y - 96
    s = (f'<line x1="{mast_x}" y1="{ground_y}" x2="{mast_x}" y2="{top + 8}" stroke="#94a3b8" stroke-width="3"/>'
         f'<line x1="{mast_x}" y1="{top + 8}" x2="{mast_x}" y2="{top - 12}" stroke="#e2e8f0" stroke-width="2"/>'
         f'<line x1="{mast_x - 16}" y1="{top + 4}" x2="{mast_x + 16}" y2="{top + 4}" stroke="#e2e8f0" stroke-width="2"/>'
         f'<circle cx="{mast_x}" cy="{top - 4}" r="14" fill="none" stroke="{color}" class="w1"/>'
         f'<circle cx="{mast_x}" cy="{top - 4}" r="26" fill="none" stroke="{color}" class="w2"/>'
         f'<polygon points="{x - 42},{ground_y - 40} {x},{ground_y - 68} {x + 42},{ground_y - 40}" fill="#7c2d12" stroke="#fb923c"/>'
         f'<rect x="{x - 36}" y="{ground_y - 40}" width="72" height="40" fill="#1e293b" stroke="#fb923c"/>'
         f'<rect x="{x - 28}" y="{ground_y - 32}" width="16" height="12" fill="#fde68a" opacity="0.85"/>'
         f'<rect x="{x - 6}" y="{ground_y - 32}" width="30" height="12" rx="2" fill="#14532d" stroke="#4ade80"/>'
         f'<circle cx="{x + 18}" cy="{ground_y - 26}" r="1.6" fill="#4ade80" class="led"/>'
         f'<rect x="{x - 28}" y="{ground_y - 15}" width="52" height="10" rx="2" fill="#111827" stroke="#64748b"/>'
         f'<text x="{x - 2}" y="{ground_y - 7.5}" font-size="6.5" fill="#7dd3fc" text-anchor="middle">{E(name)}</text>')
    return s, (mast_x, top - 12)


def pill(x, y, text, fill, fg="#f8fafc", size=8.5):
    w = len(text) * size * 0.62 + 12
    return f'<rect x="{x}" y="{y}" width="{w:.0f}" height="{size + 7}" rx="{(size + 7)/2}" fill="{fill}"/>' + \
        t(x + w / 2, y + size + 2.5, text, size, fg, "middle"), w


# ---------------------------------------------------------------- A: long haul
def longhaul():
    W, H = 1200, 740
    b = []
    # sky + ionosphere
    b.append(f'<rect x="0" y="80" width="{W}" height="520" fill="url(#sky)" opacity="0.6"/>')
    b.append('<path d="M0,230 Q600,70 1200,230" fill="none" stroke="#7c3aed" stroke-width="46" opacity="0.18" class="glow"/>')
    b.append('<path d="M0,230 Q600,70 1200,230" fill="none" stroke="#a78bfa" stroke-width="1" stroke-dasharray="3 6" opacity="0.7"/>')
    b.append(t(40, 150, "IONOSPHERE · F layer ~250–350 km up", 10, "#c4b5fd", weight="700", extra='letter-spacing="1"'))
    # stars
    for (sx, sy) in [(120, 100), (260, 128), (420, 96), (760, 110), (930, 92), (1080, 130), (1150, 100), (680, 88)]:
        b.append(f'<circle cx="{sx}" cy="{sy}" r="1.2" fill="#e2e8f0" opacity="0.6"/>')
    # earth
    b.append(f'<path d="M0,500 Q600,380 1200,500 L1200,600 L0,600 Z" fill="url(#earth)" stroke="#22c55e" stroke-width="1.2"/>')
    # HF ray
    b.append('<path class="rf" d="M250,368 L600,152 L950,368" stroke="#fbbf24" stroke-width="2.4"/>')
    b.append('<circle cx="600" cy="152" r="6" fill="#fbbf24"/><circle cx="600" cy="152" r="14" fill="none" stroke="#fbbf24" class="w1"/>')
    b.append(t(600, 228, "~752 km · one HF hop", 13, "#fde68a", "middle", "700"))
    b.append(t(600, 246, "40m day · 80m evening · 30m", 10.5, "#fcd34d", "middle"))
    b.append(t(600, 263, "Mercury (bulk) · JS8Call (short msgs)", 10.5, "#fcd34d", "middle"))
    b.append(t(600, 280, "store-and-forward when the path opens", 9.5, "#94a3b8", "middle"))
    # hubs (ground y at x=220/980 is ~464)
    hs, _ = hub(220, 464, "HUB A")
    b.append(f'<a href="../../longhaul/" target="_top">{hs}</a>')
    hs, _ = hub(980, 464, "HUB B")
    b.append(f'<a href="../../longhaul/" target="_top">{hs}</a>')
    # local VHF users
    b.append(ht(92, 482, 1.0))
    b.append(ht(1118, 482, 1.0, "#0c4a6e", "#22d3ee"))
    b.append('<path class="rf" d="M104,450 Q140,420 178,440" stroke="#22d3ee" stroke-width="1.8"/>')
    b.append('<path class="rf" d="M1022,440 Q1062,418 1104,450" stroke="#22d3ee" stroke-width="1.8"/>')
    b.append(t(141, 418, "2m APRS", 8.5, "#67e8f9", "middle"))
    b.append(t(1063, 416, "2m APRS", 8.5, "#67e8f9", "middle"))
    # ground labels
    b.append(t(220, 505, "HUB A · Johnston SC · EM93", 12, "#f1f5f9", "middle", "700"))
    b.append(t(220, 521, "FT-991A on HF + 2m radio · Pi", 9.5, "#bbf7d0", "middle"))
    b.append(t(980, 505, "HUB B · Pittsburgh PA · FN00", 12, "#f1f5f9", "middle", "700"))
    b.append(t(980, 521, "another ham running the app", 9.5, "#bbf7d0", "middle"))
    b.append(t(70, 556, "Me (any APRS radio)", 9.5, "#a5f3fc"))
    b.append(t(1150, 556, "W3ABC (any APRS radio)", 9.5, "#a5f3fc", "end"))
    # timeline
    steps = [
        ("1", "Send", ["MSG W3ABC@PGH", "from my HT or browser", "→ Hub A over 2m"], "#22d3ee"),
        ("2", "Queue", ["Hub A stores it", "waits for an HF window", "(band by time of day)"], "#fbbf24"),
        ("3", "HF hop", ["Mercury / JS8 → Hub B", "ARQ, retries, dedupe", "receipt: FORWARDED"], "#fbbf24"),
        ("4", "Try live", ["Hub B → APRS msg", "to W3ABC on 2m", "wait for ack"], "#4ade80"),
        ("5", "Or store", ["no ack → keep it", "push when W3ABC heard", "receipt: DELIVERED"], "#a78bfa"),
    ]
    x0, cw, gap, y0 = 24, 214, 18, 618
    for i, (n, title, lines, col) in enumerate(steps):
        x = x0 + i * (cw + gap)
        b.append(f'<rect x="{x}" y="{y0}" width="{cw}" height="104" rx="10" fill="#0f172a" stroke="{col}" stroke-width="1.4"/>')
        b.append(f'<circle cx="{x + 22}" cy="{y0 + 22}" r="12" fill="{col}"/>')
        b.append(t(x + 22, y0 + 26.5, n, 12, "#020617", "middle", "800"))
        b.append(t(x + 42, y0 + 27, title, 13, "#f1f5f9", weight="700"))
        for j, ln in enumerate(lines):
            b.append(t(x + 16, y0 + 54 + j * 16, ln, 10, "#cbd5e1"))
        if i < len(steps) - 1:
            ax = x + cw + 2
            b.append(f'<line x1="{ax}" y1="{y0 + 52}" x2="{ax + gap - 4}" y2="{y0 + 52}" stroke="#fbbf24" stroke-width="2" marker-end="url(#arrA)"/>')
    return svg(W, H, "Long-haul relay: HF backbone + local VHF delivery",
               "Johnston SC → Pittsburgh PA · radio only, no internet · click a hub for details", "\n".join(b))


# ---------------------------------------------------------------- B: pluggable node
def pluggable():
    W, H = 1200, 790
    b = []
    cx, cy, rx, ry = 600, 336, 430, 218
    plugins = [
        ("Mercury / VARA-TCP", "OFDM ARQ · :8300", ["full", "ARQ ✓", "HF sub-bands"], "#a78bfa", "ofdm"),
        ("JS8Call", "API :2442", ["menu", "ACK ✓", "≤500 Hz ✓"], "#22d3ee", "js8"),
        ("FSQ / PSK / Olivia", "fldigi :7362", ["menu", "ACK ~", "≤500 Hz ✓"], "#2dd4bf", "psk"),
        ("CW", "fldigi CW", ["cw tier", "human copy", "operator ⚠"], "#fbbf24", "cw"),
        ("APRS", "Direwolf AGW", ["aprs cards", "ack ✓", "VHF ✓"], "#4ade80", "aprs"),
        ("Packet AX.25", "Direwolf AGW", ["menu/full", "conn ✓", "VHF ✓"], "#34d399", "pkt"),
        ("Modem73", "KISS :8001", ["full", "app ARQ", "fast FM"], "#f472b6", "ofdm"),
    ]
    n = len(plugins)
    cards = []
    for i, p in enumerate(plugins):
        ang = math.radians(-90 + i * 360 / n)
        px, py = cx + rx * math.cos(ang), cy + ry * math.sin(ang)
        # connector toward core ring
        ex, ey = cx + 152 * math.cos(ang), cy + 152 * math.sin(ang)
        sx, sy = cx + (rx - 70) * math.cos(ang), cy + (ry - 40) * math.sin(ang)
        b.append(f'<line x1="{sx:.0f}" y1="{sy:.0f}" x2="{ex:.0f}" y2="{ey:.0f}" stroke="{p[3]}" stroke-width="2" class="rf"/>')
        b.append(f'<circle cx="{ex:.0f}" cy="{ey:.0f}" r="5" fill="{p[3]}"/>')
        cards.append((px, py, p))
    # core
    b.append(f'<circle cx="{cx}" cy="{cy}" r="152" fill="none" stroke="#fbbf24" stroke-dasharray="4 6" opacity="0.7"/>')
    b.append(f'<circle cx="{cx}" cy="{cy}" r="120" fill="url(#core)" stroke="#fbbf24" stroke-width="2"/>')
    b.append(t(cx, cy - 66, "CORE", 15, "#fde68a", "middle", "800", 'letter-spacing="3"'))
    mods = [("Site tiers", "full·menu·aprs·cw", "#fbbf24"), ("Msg store", "queue·receipts", "#a78bfa"),
            ("Router", "next hop·policy", "#22d3ee"), ("Directory", "ham DNS cache", "#4ade80")]
    for k, (mt, ms, mc) in enumerate(mods):
        mx = cx - 98 + (k % 2) * 100
        my = cy - 46 + (k // 2) * 48
        b.append(f'<rect x="{mx}" y="{my}" width="96" height="42" rx="6" fill="#0f172a" stroke="{mc}"/>')
        b.append(t(mx + 48, my + 17, mt, 10.5, "#f1f5f9", "middle", "700"))
        b.append(t(mx + 48, my + 32, ms, 7.5, "#94a3b8", "middle"))
    b.append(t(cx, cy + 70, "same on every station", 9, "#fcd34d", "middle"))
    b.append(t(cx, cy + 140, "plug-in bus: capabilities() → tier, limits, legality", 9, "#94a3b8", "middle"))
    # cards
    for px, py, (name, iface, chips, col, icon) in cards:
        x, y, w, h = px - 112, py - 40, 224, 80
        b.append(f'<a href="../../pluggable/#1-the-pluggable-node" target="_top">')
        b.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{w}" height="{h}" rx="10" fill="#0f172a"/>')
        b.append(f'<rect class="hov" x="{x:.0f}" y="{y:.0f}" width="{w}" height="{h}" rx="10" fill="{col}" fill-opacity="0.12" stroke="{col}" stroke-width="1.6"/>')
        # cartridge pins
        for k in range(5):
            b.append(f'<rect x="{x + 70 + k * 18:.0f}" y="{y + h - 3:.0f}" width="9" height="6" rx="1" fill="{col}" opacity="0.8"/>')
        ix, iy = x + 26, y + 30
        b.append(icon_svg(icon, ix, iy, col))
        b.append(t(x + 52, y + 24, name, 12, "#f1f5f9", weight="700", extra='class="lbl"'))
        b.append(t(x + 52, y + 39, iface, 8.5, "#94a3b8"))
        cxp = x + 10
        for c in chips:
            ps, pw = pill(cxp, y + 50, c, "#1e293b", "#e2e8f0", 8)
            b.append(ps)
            cxp += pw + 5
        b.append('</a>')
    # rendering strip
    y0 = 616
    b.append(t(30, y0 - 8, "ONE MESSAGE, RENDERED PER PLUG-IN", 10, "#94a3b8", weight="700", extra='letter-spacing="2"'))
    rend = [
        ("CW · radiogram", "#fbbf24", ["NR 12 R N0CALL 8", "JOHNSTON SC DEC 18", "W3ABC BT ARE YOU OK", "AFTER STORM BT AR"]),
        ("APRS · ≤67 chars", "#4ade80", [":W3ABC    :ARE YOU", " OK AFTER STORM", " -N0CALL{12", "(ack expected)"]),
        ("JS8Call · directed", "#22d3ee", ["N0CALL: W3ABC MSG", " ARE YOU OK AFTER", " STORM", "(stored if away)"]),
        ("Mercury / packet · full", "#a78bfa", ["ID N0CALL-0012  PRI R", "FROM N0CALL  TO W3ABC", "TTL 72h  TRACE N0CALL>", "ARE YOU OK AFTER STORM"]),
    ]
    for i, (title, col, lines) in enumerate(rend):
        x = 30 + i * 288
        b.append(f'<rect x="{x}" y="{y0}" width="276" height="150" rx="10" fill="#020617" stroke="{col}" stroke-width="1.3"/>')
        b.append(f'<rect x="{x}" y="{y0}" width="276" height="26" rx="10" fill="{col}" fill-opacity="0.18"/>')
        b.append(t(x + 12, y0 + 18, title, 11, col, weight="700"))
        for j, ln in enumerate(lines):
            b.append(t(x + 14, y0 + 50 + j * 22, ln, 11, "#e2e8f0" if j < 3 or i == 3 else "#64748b"))
    return svg(W, H, "Pluggable node: any mode in, any mode out",
               "Plug-ins declare what a link can do; the core picks content tier, message limits and legality", "\n".join(b))


def icon_svg(kind, x, y, col):
    if kind == "cw":  # straight key
        return (f'<rect x="{x-16}" y="{y+8}" width="32" height="6" rx="2" fill="#78350f"/>'
                f'<line x1="{x-12}" y1="{y+4}" x2="{x+14}" y2="{y-2}" stroke="{col}" stroke-width="3" stroke-linecap="round"/>'
                f'<circle cx="{x+14}" cy="{y-3}" r="5" fill="#111827" stroke="{col}"/>'
                f'<circle cx="{x-12}" cy="{y+5}" r="2.5" fill="{col}"/>')
    if kind == "aprs":  # map pin
        return (f'<path d="M{x},{y+14} C{x-12},{y} {x-12},{y-14} {x},{y-14} C{x+12},{y-14} {x+12},{y} {x},{y+14} Z" fill="{col}" fill-opacity="0.3" stroke="{col}" stroke-width="1.5"/>'
                f'<circle cx="{x}" cy="{y-4}" r="4" fill="{col}"/>')
    if kind == "pkt":  # terminal
        return (f'<rect x="{x-15}" y="{y-12}" width="30" height="22" rx="3" fill="#020617" stroke="{col}"/>'
                f'<text x="{x-11}" y="{y+2}" font-size="9" fill="{col}">&gt;_</text>')
    if kind == "js8":  # slow tones
        return "".join(f'<rect x="{x-15+k*6}" y="{y-2-(k*7)%14}" width="4" height="4" fill="{col}"/>' for k in range(6)) + \
            f'<line x1="{x-16}" y1="{y+10}" x2="{x+16}" y2="{y+10}" stroke="{col}" opacity="0.5"/>'
    if kind == "psk":  # wave
        return f'<path d="M{x-16},{y} q4,-10 8,0 t8,0 t8,0 t8,0" fill="none" stroke="{col}" stroke-width="2"/>'
    # ofdm bars
    return "".join(f'<rect x="{x-16+k*5}" y="{y-4-abs(3-k)*-1-8+ (k%3)*3}" width="3" height="{14-(k%3)*3}" fill="{col}"/>' for k in range(7))


# ---------------------------------------------------------------- C: last-hop delivery
def delivery():
    W, H = 1200, 600
    b = []
    lanes = [(130, "HUB B  (K3HUB-7)", "#fbbf24"), (280, "2m channel  (APRS)", "#22d3ee"), (430, "W3ABC", "#4ade80")]
    for y, name, col in lanes:
        b.append(f'<rect x="20" y="{y - 50}" width="1160" height="100" rx="10" fill="{col}" fill-opacity="0.05" stroke="{col}" stroke-opacity="0.35"/>')
        b.append(t(34, y - 32, name, 10, col, weight="700", extra='letter-spacing="1.5"'))
    # incoming from HF
    b.append('<line x1="40" y1="140" x2="128" y2="140" stroke="#fbbf24" stroke-width="2" marker-end="url(#arrA)" class="rf"/>')
    b.append(t(42, 158, "from Hub A", 8.5, "#fcd34d"))
    b.append(t(42, 169, "via HF", 8.5, "#fcd34d"))
    # hub icon
    b.append('<rect x="132" y="118" width="40" height="34" rx="5" fill="#1e293b" stroke="#fbbf24"/>')
    b.append(t(152, 139, "✉", 16, "#fde68a", "middle"))
    # away W3ABC
    b.append(ht(300, 466, 0.9, "#1f2937", "#475569"))
    b.append(t(322, 434, "z z z", 11, "#64748b", extra='font-style="italic"'))
    b.append(t(268, 480, "radio off / away", 8.5, "#64748b"))
    # tries
    for k, (x, lab) in enumerate([(220, "try 1"), (360, "try 2  +60 s"), (500, "try 3  +2 min")]):
        b.append(f'<line x1="{x}" y1="152" x2="{x}" y2="{360 if k else 360}" stroke="#22d3ee" stroke-width="2" stroke-dasharray="5 4" marker-end="url(#arrC)"/>')
        b.append(f'<circle cx="{x}" cy="378" r="11" fill="#4c0519" stroke="#fb7185"/>')
        b.append(t(x, 383, "✗", 13, "#fb7185", "middle", "700"))
        b.append(t(x + 8, 250, lab, 9, "#a5f3fc"))
        b.append(t(x + 8, 263, "APRS msg {01", 8, "#64748b"))
    # stored mailbox
    b.append('<rect x="600" y="108" width="62" height="44" rx="8" fill="#2e1065" stroke="#a78bfa" stroke-width="1.6"/>')
    b.append('<rect x="610" y="120" width="42" height="18" rx="2" fill="#a78bfa" opacity="0.35"/>')
    b.append(t(631, 134, "1 msg", 9, "#ede9fe", "middle", "700"))
    b.append(t(631, 168, "STORED · TTL 72h", 9, "#c4b5fd", "middle", "700"))
    # mail-for bulletin
    b.append('<line x1="740" y1="152" x2="740" y2="268" stroke="#a78bfa" stroke-width="2" stroke-dasharray="3 4" marker-end="url(#arrV)"/>')
    b.append('<rect x="676" y="270" width="150" height="24" rx="12" fill="#2e1065" stroke="#a78bfa"/>')
    b.append(t(751, 286, "BLN MAIL for W3ABC", 9, "#ede9fe", "middle"))
    b.append(t(748, 196, "\"mail for\"", 8.5, "#c4b5fd"))
    b.append(t(748, 208, "bulletin", 8.5, "#c4b5fd"))
    # W3ABC back on air
    b.append(ht(870, 466, 0.9, "#052e16", "#4ade80"))
    b.append('<path class="rf" d="M880,430 Q900,420 900,400" stroke="#4ade80" stroke-width="1.6"/>')
    b.append('<line x1="900" y1="392" x2="900" y2="156" stroke="#4ade80" stroke-width="2" marker-end="url(#arrG)"/>')
    b.append(t(892, 340, "beacon heard!", 9, "#86efac", "end", weight="700"))
    b.append(t(892, 352, "(any mode)", 8, "#64748b", "end"))
    # push + ack
    b.append('<line x1="960" y1="152" x2="960" y2="392" stroke="#22d3ee" stroke-width="2" marker-end="url(#arrC)"/>')
    b.append(t(968, 220, "push msg", 9, "#a5f3fc", weight="700"))
    b.append('<line x1="1032" y1="400" x2="1032" y2="156" stroke="#4ade80" stroke-width="2" marker-end="url(#arrG)"/>')
    b.append(f'<circle cx="1032" cy="414" r="11" fill="#052e16" stroke="#4ade80"/>')
    b.append(t(1032, 419, "✓", 13, "#4ade80", "middle", "700"))
    b.append(t(1040, 300, "ack", 9, "#86efac", weight="700"))
    # receipt
    b.append('<line x1="1052" y1="130" x2="1172" y2="130" stroke="#fbbf24" stroke-width="2" marker-end="url(#arrA)" class="rf"/>')
    b.append(t(1054, 116, "receipt → N0CALL", 9, "#fde68a", weight="700"))
    b.append(t(1054, 152, "DELIVERED 2102Z", 8.5, "#fcd34d"))
    b.append(t(1054, 164, "via APRS", 8.5, "#fcd34d"))
    # time axis
    b.append('<line x1="40" y1="520" x2="1160" y2="520" stroke="#475569" stroke-width="1.5" marker-end="url(#arrA)"/>')
    for x, lab in [(152, "1840Z arrives"), (360, "try live"), (631, "store"), (751, "notify"), (900, "1855Z heard"), (1032, "delivered")]:
        b.append(f'<line x1="{x}" y1="514" x2="{x}" y2="526" stroke="#94a3b8"/>')
        b.append(t(x, 544, lab, 9.5, "#cbd5e1", "middle"))
    b.append(t(600, 576, "Retries back off like normal APRS messaging. If nothing works before TTL, the receipt says UNDELIVERED.", 10, "#94a3b8", "middle"))
    return svg(W, H, "Last hop: try live, then store, then push when heard",
               "Hub B delivering a forwarded message to a local APRS user", "\n".join(b))


# ---------------------------------------------------------------- D: ham DNS
def hamdns():
    W, H = 1200, 660
    b = []
    nodes = {"A": (180, 470, "Hub A", "Johnston SC"), "C": (300, 300, "Hub C", ""),
             "D": (440, 500, "Hub D", ""), "B": (470, 190, "Hub B", "Pittsburgh PA")}
    links = [("A", "C"), ("C", "B"), ("A", "D"), ("D", "B"), ("C", "D")]
    for u, v in links:
        x1, y1 = nodes[u][:2]
        x2, y2 = nodes[v][:2]
        b.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#a78bfa" stroke-width="2" class="rf"/>')
    b.append(t(372, 254, "gossip", 9, "#c4b5fd", extra='font-style="italic"'))
    b.append(t(214, 392, "gossip", 9, "#c4b5fd", extra='font-style="italic"'))
    for k, (x, y, name, place) in nodes.items():
        b.append(f'<circle cx="{x}" cy="{y}" r="30" fill="#0f172a" stroke="#fbbf24" stroke-width="2"/>')
        b.append(f'<circle cx="{x}" cy="{y}" r="40" fill="none" stroke="#fbbf24" class="w2"/>')
        b.append(f'<line x1="{x}" y1="{y + 14}" x2="{x}" y2="{y - 12}" stroke="#e2e8f0" stroke-width="2"/>')
        b.append(f'<line x1="{x - 9}" y1="{y - 6}" x2="{x + 9}" y2="{y - 6}" stroke="#e2e8f0" stroke-width="2"/>')
        b.append(f'<path d="M{x - 6},{y + 14} L{x},{y - 12} L{x + 6},{y + 14}" fill="none" stroke="#94a3b8"/>')
        b.append(t(x, y + 50, name, 11, "#fde68a", "middle", "700"))
        if place:
            b.append(t(x, y + 63, place, 8.5, "#94a3b8", "middle"))
        b.append(f'<rect x="{x + 30}" y="{y - 40}" width="62" height="16" rx="8" fill="#14532d" stroke="#4ade80"/>')
        b.append(t(x + 61, y - 29, "cache", 8, "#bbf7d0", "middle"))
    # N0CALL announces
    b.append(ht(70, 590, 1.0, "#052e16", "#4ade80"))
    b.append('<path class="rf" d="M80,548 Q120,520 150,500" stroke="#4ade80" stroke-width="1.8"/>')
    b.append('<rect x="96" y="566" width="316" height="44" rx="10" fill="#052e16" stroke="#4ade80"/>')
    b.append(t(110, 584, "N0CALL · APRS status", 9, "#86efac", weight="700"))
    b.append(t(110, 600, ">QRV CW 7.045 til 2100Z hub:N0CALL-7", 9.5, "#f0fdf4"))
    # W3ABC asks
    b.append(ht(640, 266, 1.0, "#0c4a6e", "#22d3ee"))
    b.append(t(640, 284, "W3ABC", 9, "#a5f3fc", "middle", "700"))
    b.append('<rect x="574" y="136" width="170" height="30" rx="15" fill="#082f49" stroke="#22d3ee"/>')
    b.append(t(659, 156, "WHERE N0CALL?", 11, "#e0f2fe", "middle", "700"))
    b.append('<line x1="624" y1="214" x2="506" y2="196" stroke="#22d3ee" stroke-width="1.6" stroke-dasharray="4 3" marker-end="url(#arrC)"/>')
    # answer card
    b.append('<rect x="520" y="316" width="232" height="108" rx="10" fill="#0f172a" stroke="#fbbf24" stroke-width="1.4"/>')
    b.append(t(532, 336, "Hub B answers (from cache)", 9.5, "#fde68a", weight="700"))
    for j, ln in enumerate(["N0CALL  QRV CW 7.045", "        until 2100Z", "home  = N0CALL-7", "heard 1902Z via Hub A", "TTL left 1h58m"]):
        b.append(t(532, 354 + j * 14, ln, 9.5, "#e2e8f0" if j < 4 else "#94a3b8"))
    b.append('<line x1="636" y1="316" x2="640" y2="290" stroke="#fbbf24" stroke-width="1.6" marker-end="url(#arrA)"/>')
    # record panel
    px = 790
    b.append(t(px, 100, "RECORD TYPES", 11, "#94a3b8", weight="700", extra='letter-spacing="2"'))
    recs = [
        ("HUB", "≈ A / SRV", "#fbbf24", "K3HUB-7 grid=FN00 modes=APRS@145.030,", "MERCURY@7.103,JS8@7.078 svc=site,mail,relay", "7 days"),
        ("HOME", "≈ MX", "#a78bfa", "W3ABC home=K3HUB-7", "where my mail is delivered / stored", "30 days"),
        ("QRV", "presence", "#4ade80", "N0CALL QRV CW 7.045 til 2100Z", "via=N0CALL-7 (expires when I go QRT)", "≤ 4 h"),
        ("HEARD", "cache", "#22d3ee", "K3HUB-7 heard W3ABC APRS 145.030", "at 1855Z", "hours"),
    ]
    for i, (name, dns, col, l1, l2, ttl) in enumerate(recs):
        y = 114 + i * 102
        b.append(f'<rect x="{px}" y="{y}" width="380" height="90" rx="10" fill="#0f172a" stroke="{col}" stroke-width="1.4"/>')
        b.append(f'<rect x="{px}" y="{y}" width="8" height="90" rx="4" fill="{col}"/>')
        b.append(t(px + 22, y + 24, name, 15, col, weight="800"))
        ps, pw = pill(px + 22 + len(name) * 10 + 10, y + 11, dns, "#1e293b", "#e2e8f0", 8.5)
        b.append(ps)
        ps, pw = pill(px + 300, y + 11, "TTL " + ttl, "#1e293b", "#fde68a", 8)
        b.append(ps)
        b.append(t(px + 22, y + 52, l1, 9.5, "#e2e8f0"))
        b.append(t(px + 22, y + 70, l2, 9.5, "#94a3b8"))
    b.append(f'<rect x="{px}" y="526" width="380" height="88" rx="10" fill="#020617" stroke="#475569" stroke-dasharray="5 4"/>')
    for j, ln in enumerate(["• No root servers: hubs cache and gossip", "• Owner's newest record wins", "• Optional internet sync (like an iGate)",
                            "• Treat as hints, or sign records"]):
        b.append(t(px + 16, 548 + j * 18, ln, 10, "#cbd5e1"))
    return svg(W, H, "\"Ham DNS\": who's on, where, and how to reach them",
               "Stations announce through normal APRS/JS8; hubs cache and gossip; anyone can ask a nearby hub", "\n".join(b))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in [("longhaul", longhaul), ("pluggable", pluggable), ("delivery", delivery), ("hamdns", hamdns)]:
        (OUT / f"{name}.svg").write_text(fn())
        print("wrote", OUT / f"{name}.svg")
