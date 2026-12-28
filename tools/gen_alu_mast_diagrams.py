#!/usr/bin/env python3
"""Diagrams for the aluminum-tube tilt-up mast with a telescoping top (docs/mast.md, Option A3).

Run:  python3 tools/gen_alu_mast_diagrams.py   (writes docs/assets/diagrams/alu-*.svg)

A 30 ft, 4 in aluminum tube tilts up on a 4x6 post; a 20 ft, 3 in tube rides inside it on a stop bolt
and is hoisted to 47 ft once the 4 in is up and guyed (after WB4APR's irrigation-pipe mast).
Every length is in feet from the butt of the 4 in tube unless noted.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_diagrams import OUT, svg, t  # noqa: E402
from gen_mast_diagrams import AMB, CYA, GRN, HALO, RED, SLT, VIO, WOOD, WOOD2, callout  # noqa: E402

# ---------------------------------------------------------------- design numbers
D4, T4, L4 = 4.0, 0.050, 30.0            # bottom tube: 4 in OD; wall ASSUMED 0.050 in (measure yours)
D3, T3, L3 = 3.0, 0.0625, 20.0           # top tube: 3 in OD, 1/16 in irrigation wall
STOP = 10.5                              # stop bolt the 3 in rests on when retracted
RET_BOT = STOP + 0.5                     # 3 in spans 11-31 ft retracted
OVL = 3.0
EXT_BOT = L4 - OVL                       # 3 in spans 27-47 ft extended
TOP_RET, TOP_EXT = RET_BOT + L3, EXT_BOT + L3
PIN = 28.5                               # one hole in the 4 in; two in the 3 in (travel + extended)
PIVOT, LOCK = 4.5, 1.0
POST_UP, POST_DOWN = 5.0, 3.0            # 4x6 x 8 ft PT post
GIN_AT, GIN_LEN = 1.5, 10.0              # chain-link rail, 1-5/8 in, clamped at 6 ft
STAY_AT = 20.0                           # past the pivot: 24'6" up the 4 in
WINCH = (-15.0, 2.0)
ANCHOR_R = 30.0
GUY1, GUY2, GUY3 = 15.0, L4 - 0.5, TOP_EXT - 0.5
CRUTCH = 18.0
HAL_CLEAT, HOIST_CLEAT = 6.5, 7.5

AL, AL2, AL3 = "#cbd5e1", "#64748b", "#e2e8f0"
TOP_LB, SLEEVE_LB, BELL_LB, GIN_LB = 4.0, 2.0, 3.0, 13.8


def lb_ft(d, w):
    return math.pi * (d - w) * w * 12 * 0.0975


def fi(ft):
    f = int(ft)
    i = round((ft - f) * 12)
    if i == 12:
        f, i = f + 1, 0
    return f"{f}'{i}\""


def weight():
    """Weight and centre of mass (ft from the butt) while tilting, 3 in retracted."""
    w4, w3 = L4 * lb_ft(D4, T4), L3 * lb_ft(D3, T3)
    items = [(w4, L4 / 2), (BELL_LB, 0.4), (w3, RET_BOT + L3 / 2), (TOP_LB, TOP_RET), (SLEEVE_LB, L4 - 0.5)]
    w = sum(m for m, _ in items)
    return w, sum(m * x for m, x in items) / w, w4, w3


def pose(theta):
    r = math.radians(theta)
    u = (math.cos(r), math.sin(r))
    n = (-u[1], u[0])
    at = lambda s: (s * u[0], PIVOT + s * u[1])
    base = at(GIN_AT)
    return at, base, (base[0] + GIN_LEN * n[0], base[1] + GIN_LEN * n[1])


def pull_table(angles=(0, 30, 60, 90)):
    w, com, _, _ = weight()
    rows = []
    for th in angles:
        _, _, G = pose(th)
        rv = (G[0], G[1] - PIVOT)
        d = (WINCH[0] - G[0], WINCH[1] - G[1])
        L = math.hypot(*d)
        lever = (rv[0] * d[1] - rv[1] * d[0]) / L
        r = math.radians(th)
        need = w * (com - PIVOT) * math.cos(r) + GIN_LB * (GIN_AT * math.cos(r) - GIN_LEN / 2 * math.sin(r))
        rows.append((th, need / lever, L))
    return rows


def guy_lengths():
    out = []
    for h in (GUY1, GUY2, GUY3):
        out.append((h, math.hypot(ANCHOR_R, h - 0.5), math.hypot(ANCHOR_R, h - PIVOT)))
    return out


# ---------------------------------------------------------------- 1: raising geometry
def elevation():
    W, H = 1000, 1040
    S, X0, GY = 14.0, 500.0, 770.0
    X = lambda x: X0 + x * S
    Y = lambda y: GY - y * S
    b = [HALO]
    b.append(f'<rect x="0" y="{GY}" width="{W}" height="56" fill="url(#earth)" opacity="0.55"/>')
    b.append(f'<line x1="0" y1="{GY}" x2="{W}" y2="{GY}" stroke="#4ade80" stroke-width="1.2"/>')
    b.append(f'<rect x="{X(-0.6)}" y="{GY}" width="{1.4 * S}" height="{POST_DOWN * S}" fill="#64748b" opacity="0.7"/>')
    cx = X(CRUTCH)
    for s1, s2 in ((-12, 8), (12, -8)):
        b.append(f'<line x1="{cx + s1}" y1="{GY}" x2="{cx + s2}" y2="{Y(PIVOT) + 3}" stroke="{WOOD2}" stroke-width="3"/>')
    b.append(t(cx, GY + 16, f"crutch {CRUTCH:.0f} ft out", 9, SLT, "middle"))
    for ax, name in [(-ANCHOR_R, "front anchors"), (ANCHOR_R, "back anchors")]:
        b.append(f'<circle cx="{X(ax)}" cy="{GY}" r="5" fill="{RED}"/>')
        b.append(t(X(ax), GY + 32, f"{name} {ANCHOR_R:.0f} ft", 9, RED, "middle"))
    tx, ty = WINCH
    b.append(f'<rect x="{X(tx) - 4}" y="{Y(ty + 0.6)}" width="8" height="{(ty + 0.6) * S}" fill="{WOOD2}"/>')
    b.append(f'<rect x="{X(tx) - 8}" y="{Y(ty) - 6}" width="16" height="11" rx="3" fill="#334155" stroke="{AMB}"/>')
    b.append(t(X(tx), GY + 16, f"brake winch {-tx:.0f} ft out", 9, AMB, "middle"))

    def mast(theta, ghost):
        at, base, tip = pose(theta)
        op = ' opacity="0.33"' if ghost else ""
        g = [f"<g{op}>"]
        p0, p1, p2 = at(-PIVOT), at(L4 - PIVOT), at(TOP_RET - PIVOT)
        g.append(f'<line x1="{X(p1[0])}" y1="{Y(p1[1])}" x2="{X(p2[0])}" y2="{Y(p2[1])}" stroke="{AL3}" stroke-width="3.2"/>')
        g.append(f'<line x1="{X(p0[0])}" y1="{Y(p0[1])}" x2="{X(p1[0])}" y2="{Y(p1[1])}" stroke="{AL}" stroke-width="5.5"/>')
        g.append(f'<line x1="{X(base[0])}" y1="{Y(base[1])}" x2="{X(tip[0])}" y2="{Y(tip[1])}" stroke="{AL2}" stroke-width="3"/>')
        st = at(STAY_AT)
        g.append(f'<line x1="{X(tip[0])}" y1="{Y(tip[1])}" x2="{X(st[0])}" y2="{Y(st[1])}" stroke="{VIO}" stroke-width="1.6"/>')
        g.append(f'<line x1="{X(tip[0])}" y1="{Y(tip[1])}" x2="{X(tx)}" y2="{Y(ty)}" stroke="{AMB}" stroke-width="1.8"/>')
        g.append(f'<circle cx="{X(tip[0])}" cy="{Y(tip[1])}" r="3.5" fill="none" stroke="{AMB}" stroke-width="1.6"/>')
        g.append("</g>")
        return "".join(g)

    b.append(mast(0, True))
    b.append(mast(45, True))
    # guys, extended
    for h in (GUY3, GUY2, GUY1):
        for ax in (-ANCHOR_R, ANCHOR_R):
            b.append(f'<line x1="{X(0)}" y1="{Y(h)}" x2="{X(ax)}" y2="{GY}" stroke="{RED}" stroke-width="1.1" stroke-dasharray="6 4"/>')
    # the 3 in extended, drawn as a dashed outline
    b.append(f'<rect x="{X(0) - 2.5}" y="{Y(TOP_EXT)}" width="5" height="{(TOP_EXT - L4) * S}" fill="none" stroke="{AL3}" stroke-width="1.4" stroke-dasharray="5 3"/>')
    b.append(f'<path d="M{X(0)},{Y(TOP_EXT - 0.5)} Q{X(16)},{Y(TOP_EXT - 2)} {W - 10},{Y(TOP_EXT - 7)}" fill="none" stroke="{CYA}" stroke-width="1.6" class="rf"/>')
    b.append(mast(90, False))
    b.append(f'<rect x="{X(0) + 4}" y="{Y(POST_UP)}" width="9" height="{(POST_UP + POST_DOWN) * S}" fill="{WOOD}" stroke="{WOOD2}"/>')
    b.append(f'<circle cx="{X(0)}" cy="{Y(PIVOT)}" r="4" fill="#f8fafc" stroke="#0f172a"/>')
    b.append(f'<circle cx="{X(0)}" cy="{Y(LOCK)}" r="3.2" fill="{GRN}" stroke="#0f172a"/>')
    b.append(f'<circle cx="{X(0)}" cy="{Y(STOP)}" r="2.6" fill="{AMB}" stroke="#0f172a"/>')
    b.append(f'<circle cx="{X(0)}" cy="{Y(PIN)}" r="2.6" fill="{AMB}" stroke="#0f172a"/>')
    marks = [
        ((1.4, TOP_EXT + 0.2), f"3 in tube hoisted: top at {fi(TOP_EXT)}, 3 ft overlap"),
        ((1.4, TOP_RET + 0.3), f"tilting height: 3 in retracted, top at {fi(TOP_RET)}"),
        ((1.4, PIN), f"⅜ in pin at {fi(PIN)} through both tubes"),
        ((-1.4, GUY1 + 1.2), f"guys at {GUY1:.0f}, {GUY2:.1f} and {GUY3:.1f} ft, 4 ways"),
        ((-1.6, STOP), f"stop bolt at {fi(STOP)}: the 3 in rests on it"),
        ((-6.0, 16.0), f"stay: gin-pole tip to {fi(PIVOT + STAY_AT)}"),
        ((-6.0, PIVOT + GIN_AT + 0.9), f"gin pole: {GIN_LEN:.0f} ft chain-link rail"),
        ((-10.5, 5.2), "winch line to the brake winch"),
        ((1.7, PIVOT + 1.0), f"½ in pivot bolt at {fi(PIVOT)} into the 4x6"),
        ((1.7, LOCK + 0.4), f"lock bolt at {fi(LOCK)}; 4x6 post, 3 ft in concrete"),
    ]
    ky = 856
    for k, ((fx, fy), text) in enumerate(marks, 1):
        kx = 40 if k <= 5 else 510
        yy = ky + ((k - 1) % 5) * 20
        b.append(callout(X(fx), Y(fy), k))
        b.append(callout(kx, yy, k))
        b.append(t(kx + 14, yy + 3.5, text, 10, "#e2e8f0"))
    b.append(t(X(0) - 12, Y(TOP_EXT) - 6, fi(TOP_EXT), 12, "#f8fafc", "end", "700"))
    b.append(t(X(14.0), Y(TOP_EXT - 0.6), "wire to the tree", 9.5, CYA))
    b.append(t(X(15.0), Y(14.5), "45°", 10, SLT))
    w, _, _, _ = weight()
    b.append(t(40, 976, f"Winch line while tilting ({w:.0f} lb with the 3 in inside, + {GIN_LB:.0f} lb gin pole):", 10.5,
               "#f8fafc", weight="700"))
    line = "     ".join(f"{th}°: {max(T, 0):.0f} lb" for th, T, _ in pull_table())
    b.append(t(40, 996, line + "   (at 90° the gin pole leans it onto the back guys)", 10, AMB))
    b.append(t(40, 1016, f"Then hoist the 3 in by hand: about {L3 * lb_ft(D3, T3) + TOP_LB:.0f} lb plus friction. Never tilt it with the 3 in extended.",
               10, "#cbd5e1"))
    return svg(W, H, "Aluminum tube mast: side view, raising geometry",
               "Faded: lowered and halfway, 3 in tube retracted. Solid: tilted up; dashed: 3 in hoisted. Side guys in the front view.",
               "\n".join(b))


# ---------------------------------------------------------------- 2: front + side views
def views():
    W, H = 1220, 1100
    VS, GY, IN = 16.0, 930.0, 6.0
    Y = lambda ft: GY - ft * VS
    b = [HALO]

    def lbl(x, y, s, col="#e2e8f0", anchor="start", size=9.5):
        b.append(t(x, y, s, size, col, anchor))

    def leader(x1, y1, x2, y2, col=SLT):
        b.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="0.8"/>')
        b.append(f'<circle cx="{x1}" cy="{y1}" r="1.8" fill="{col}"/>')

    r4, r3 = D4 / 2 * IN, D3 / 2 * IN

    def tubes(cx):
        b.append(f'<rect x="{cx - r4}" y="{Y(L4)}" width="{2 * r4}" height="{L4 * VS}" fill="{AL}" stroke="{AL2}"/>')
        b.append(f'<rect x="{cx - r3}" y="{Y(TOP_EXT)}" width="{2 * r3}" height="{(TOP_EXT - L4) * VS}" fill="{AL3}" stroke="{AL2}"/>')
        b.append(f'<rect x="{cx - r3}" y="{Y(L4)}" width="{2 * r3}" height="{OVL * VS}" fill="none" stroke="{AL2}" stroke-dasharray="4 3"/>')
        b.append(f'<rect x="{cx - r3 - 2}" y="{Y(TOP_EXT) - 5}" width="{2 * r3 + 4}" height="5" rx="2" fill="#f8fafc"/>')
        for h in (GUY1, GUY2):
            b.append(f'<rect x="{cx - r4 - 2}" y="{Y(h) - 2}" width="{2 * r4 + 4}" height="4" fill="{RED}"/>')
        b.append(f'<rect x="{cx - r3 - 2}" y="{Y(GUY3) - 2}" width="{2 * r3 + 4}" height="4" fill="{RED}"/>')
        b.append(f'<rect x="{cx - r4 - 5}" y="{Y(PIN) - 1.5}" width="{2 * r4 + 10}" height="3" fill="{AMB}"/>')
        b.append(f'<rect x="{cx - r4 - 3}" y="{Y(STOP) - 1.5}" width="{2 * r4 + 6}" height="3" fill="#f8fafc"/>')
        b.append(f'<rect x="{cx - 14}" y="{GY - 5}" width="28" height="5" fill="#cbd5e1"/>')

    # ================= FRONT VIEW: from the winch side, pivot axis left-right
    FX = 250.0
    b.append(t(FX, 84, "FRONT VIEW", 13, "#f8fafc", "middle", "700"))
    b.append(t(FX, 99, "from the winch side", 9.5, SLT, "middle"))
    pw = 3.5 * IN
    PX = FX - r4 - 1.5 - pw / 2
    b.append(f'<rect x="{FX - 80}" y="{GY}" width="160" height="{POST_DOWN * VS}" fill="#64748b" opacity="0.7"/>')
    b.append(f'<line x1="{FX - 190}" y1="{GY}" x2="{FX + 190}" y2="{GY}" stroke="#4ade80"/>')
    b.append(f'<rect x="{PX - pw / 2}" y="{Y(POST_UP)}" width="{pw}" height="{(POST_UP + POST_DOWN) * VS}" fill="{WOOD}" stroke="{WOOD2}"/>')
    b.append(f'<rect x="{PX + pw / 2}" y="{Y(POST_UP - 0.3)}" width="1.5" height="{(POST_UP - 0.3) * VS}" fill="#f8fafc"/>')
    tubes(FX)
    for ft, col in ((PIVOT, "#f8fafc"), (LOCK, GRN)):
        b.append(f'<rect x="{PX - pw / 2 - 6}" y="{Y(ft) - 3}" width="{FX + r4 + 6 - (PX - pw / 2 - 6)}" height="6" rx="2" fill="{col}"/>')
    gcx, gcy = FX + r4 + 6, Y(PIVOT + GIN_AT)
    b.append(f'<rect x="{FX - r4 - 3}" y="{gcy - 9}" width="{2 * r4 + 18}" height="18" rx="6" fill="none" stroke="{AMB}" stroke-width="2.4"/>')
    b.append(f'<circle cx="{gcx}" cy="{gcy}" r="5" fill="{AL2}" stroke="#0f172a"/>')
    for h, rr in ((GUY3, r3), (GUY2, r4), (GUY1, r4)):
        for sgn in (-1, 1):
            x0 = FX + sgn * (rr + 4)
            b.append(f'<line x1="{x0}" y1="{Y(h)}" x2="{x0 + sgn * 70}" y2="{Y(h) + 56}" stroke="{GRN}" stroke-width="1.1" stroke-dasharray="5 3"/>')
    lbl(FX + r4 + 78, Y(GUY1) + 60, "side guys to the T-posts", GRN)
    for ft, text, col in [(38.0, "3 in tube, 20 ft", AL3), (20.5, "4 in tube, 30 ft", AL),
                          (L4 - 1.5, "3 in inside (3 ft overlap)", AL2)]:
        leader(FX - r4 - 1, Y(ft), FX - 60, Y(ft), col)
        lbl(FX - 64, Y(ft) + 3.5, text, col, "end")
    for ft, text, col in [(TOP_EXT, f"cap, {fi(TOP_EXT)}", "#f8fafc"), (STOP, f"stop bolt {fi(STOP)}", "#f8fafc"), (PIVOT, f"pivot {fi(PIVOT)}", "#f8fafc"),
                          (LOCK, f"lock {fi(LOCK)}", GRN)]:
        lbl(FX + r4 + 22, Y(ft) + 3.5, text, col)
    lbl(FX + r4 + 82, Y(PIN) + 3.5, f"pin {fi(PIN)}", AMB)
    lbl(FX + r4 + 22, gcy + 16, "gin pole, end-on, in a clamp", AMB)
    lbl(PX - pw / 2 - 10, Y(POST_UP - 1.4), "4x6 post", WOOD, "end")
    lbl(PX - pw / 2 - 10, Y(POST_UP - 1.4) + 13, "+ HDPE pad", WOOD, "end")
    lbl(FX, GY + POST_DOWN * VS + 16, "concrete 3 ft; butt on a paver", SLT, "middle")

    # ================= SIDE VIEW: along the pivot axis; winch side left, tree side right
    SX = 760.0
    b.append(t(SX - 150, 84, "SIDE VIEW", 13, "#f8fafc", "middle", "700"))
    b.append(t(SX - 150, 99, "winch side left, tree side right", 9.5, SLT, "middle"))
    ML, MR = SX - r4, SX + r4
    b.append(f'<rect x="{SX - 90}" y="{GY}" width="180" height="{POST_DOWN * VS}" fill="#64748b" opacity="0.7"/>')
    b.append(f'<line x1="{SX - 300}" y1="{GY}" x2="{SX + 160}" y2="{GY}" stroke="#4ade80"/>')
    tubes(SX)
    pd = 5.5 * IN
    b.append(f'<rect x="{SX - pd / 2}" y="{Y(POST_UP)}" width="{pd}" height="{(POST_UP + POST_DOWN) * VS}" fill="{WOOD}" stroke="{WOOD2}" opacity="0.92"/>')
    b.append(f'<circle cx="{SX}" cy="{Y(PIVOT)}" r="5" fill="#f8fafc" stroke="#0f172a"/>')
    b.append(f'<circle cx="{SX}" cy="{Y(LOCK)}" r="4" fill="{GRN}" stroke="#0f172a"/>')
    # gin pole behind the tube, clamp, stay, winch
    gp = 1.625 / 2 * IN
    gy0 = Y(PIVOT + GIN_AT)
    gtip = ML - GIN_LEN * VS
    b.append(f'<rect x="{gtip}" y="{gy0 - gp}" width="{GIN_LEN * VS + 2 * r4 + 6}" height="{2 * gp}" fill="{AL2}" stroke="#334155"/>')
    b.append(f'<rect x="{ML - 4}" y="{gy0 - gp - 6}" width="{2 * r4 + 8}" height="{2 * gp + 12}" rx="3" fill="none" stroke="{AMB}" stroke-width="2.2"/>')
    b.append(f'<circle cx="{gtip + 8}" cy="{gy0}" r="3.5" fill="none" stroke="{AMB}" stroke-width="1.6"/>')
    st_y = Y(PIVOT + STAY_AT)
    b.append(f'<line x1="{gtip + 8}" y1="{gy0}" x2="{ML - 3}" y2="{st_y}" stroke="{VIO}" stroke-width="1.8"/>')
    b.append(f'<circle cx="{ML - 3}" cy="{st_y}" r="3.5" fill="none" stroke="{VIO}" stroke-width="1.6"/>')
    wx = SX + WINCH[0] * VS
    b.append(f'<rect x="{wx - 5}" y="{Y(WINCH[1] + 0.6)}" width="10" height="{(WINCH[1] + 0.6) * VS}" fill="{WOOD2}"/>')
    b.append(f'<rect x="{wx - 10}" y="{Y(WINCH[1]) - 8}" width="20" height="14" rx="3" fill="#334155" stroke="{AMB}"/>')
    b.append(f'<line x1="{gtip + 8}" y1="{gy0}" x2="{wx}" y2="{Y(WINCH[1])}" stroke="{AMB}" stroke-width="1.8"/>')
    lbl(wx - 8, GY + 16, f"brake winch, {-WINCH[0]:.0f} ft out", AMB)
    for h, rr in ((GUY3, r3), (GUY2, r4), (GUY1, r4)):
        for sgn in (-1, 1):
            x0 = SX + sgn * (rr + 4)
            b.append(f'<line x1="{x0}" y1="{Y(h)}" x2="{x0 + sgn * 62}" y2="{Y(h) + 56}" stroke="{RED}" stroke-width="1.1" stroke-dasharray="5 3"/>')
    # halyard (top of the 3 in), hoist line (top of the 4 in), coax
    hp = Y(TOP_EXT - 1.0)
    b.append(f'<circle cx="{SX + r3 + 7}" cy="{hp}" r="5.5" fill="#0f172a" stroke="{CYA}" stroke-width="1.6"/>')
    for dx in (r3 + 3, r3 + 11):
        b.append(f'<line x1="{SX + dx}" y1="{hp}" x2="{SX + dx if dx < r4 else SX + dx}" y2="{Y(HAL_CLEAT)}" stroke="{CYA}" stroke-width="1"/>')
    b.append(f'<rect x="{MR - 2}" y="{Y(HAL_CLEAT) - 3}" width="16" height="6" rx="2" fill="{CYA}"/>')
    b.append(f'<path d="M{SX + r3 + 12},{hp} Q{SX + 130},{hp - 10} {SX + 250},{hp - 40}" fill="none" stroke="{CYA}" stroke-width="1.6" class="rf"/>')
    lbl(SX + 250, hp - 48, "wire to the tree", CYA, "end")
    hpy = Y(L4 + 0.2)
    b.append(f'<circle cx="{MR + 22}" cy="{hpy}" r="4.5" fill="#0f172a" stroke="{AMB}" stroke-width="1.5"/>')
    b.append(f'<line x1="{MR + 26}" y1="{hpy}" x2="{MR + 26}" y2="{Y(HOIST_CLEAT)}" stroke="{AMB}" stroke-width="1"/>')
    b.append(f'<rect x="{MR + 20}" y="{Y(HOIST_CLEAT) - 3}" width="12" height="6" rx="2" fill="{AMB}"/>')
    b.append(f'<line x1="{MR + 36}" y1="{hp + 10}" x2="{MR + 36}" y2="{Y(PIVOT + 2.5)}" stroke="#334155" stroke-width="3" stroke-dasharray="14 4"/>')
    b.append(f'<path d="M{MR + 36},{Y(PIVOT + 2.5)} C{MR + 90},{Y(PIVOT + 1.5)} {MR + 90},{Y(0.6)} {MR + 40},{GY}" fill="none" stroke="#334155" stroke-width="3"/>')
    rx = MR + 104
    for ft, text, col in [(TOP_EXT - 1.0, "halyard pulley + cap", CYA), (GUY3 - 1.6, f"guy band {GUY3:.1f} ft", RED),
                          (36.0, "coax taped every 3 ft", "#94a3b8"), (L4 + 0.9, "hoist pulley (4 in top)", AMB),
                          (GUY2 - 1.0, f"guy band {GUY2:.1f} ft", RED), (PIN - 1.9, f"pin {fi(PIN)}", AMB),
                          (PIVOT + STAY_AT, f"stay band {fi(PIVOT + STAY_AT)}", VIO), (GUY1, f"guy band {GUY1:.0f} ft", RED),
                          (HOIST_CLEAT + 0.8, f"hoist cleat {fi(HOIST_CLEAT)}", AMB),
                          (HAL_CLEAT - 0.6, f"halyard cleat {fi(HAL_CLEAT)}", CYA), (PIVOT + 0.6, "slack loop at the hinge", "#94a3b8")]:
        lbl(rx, Y(ft) + 3.5, text, col)
    lbl(gtip, gy0 + 18, f"gin pole: {GIN_LEN:.0f} ft rail", AL2)
    lbl(ML - 10, gy0 - gp - 12, "4 x 1⅝ in clamp", AMB, "end")
    lbl((gtip + ML) / 2 - 30, (gy0 + st_y) / 2 - 12, "stay rope", VIO, "end")

    # ================= key numbers
    DX = 1040.0
    w, _, w4, w3 = weight()
    nums = [("height", f"{fi(TOP_EXT)} / {fi(TOP_RET)}"), ("4 in tube", f"30 ft, {w4:.0f} lb"), ("3 in tube", f"20 ft, {w3:.1f} lb"),
            ("wall (4 in)", f"{T4:.3f} in, assumed"), ("overlap", f"{OVL:.0f} ft"), ("pin", fi(PIN)), ("stop bolt", fi(STOP)),
            ("pivot", fi(PIVOT)), ("lock", fi(LOCK)), ("post", "4x6 x 8 ft"), ("gin pole", f"{GIN_LEN:.0f} ft at {fi(PIVOT + GIN_AT)}"),
            ("stay to", fi(PIVOT + STAY_AT)), ("winch", "15 ft out"), ("guys", "15, 29.5, 46.5"), ("anchors", f"{ANCHOR_R:.0f} ft out"),
            ("crutch", f"{CRUTCH:.0f} ft out")]
    b.append(f'<rect x="{DX - 16}" y="140" width="190" height="{36 + len(nums) * 24}" rx="8" fill="#0b1220" stroke="#334155"/>')
    b.append(t(DX - 4, 160, "Key numbers", 10.5, "#f8fafc", weight="700"))
    for i, (k, v) in enumerate(nums):
        y = 184 + i * 24
        b.append(t(DX - 4, y, k, 9.5, SLT))
        b.append(t(DX + 168, y, v, 9.5, "#e2e8f0", "end"))
    ny = 1024
    for i, s2 in enumerate([
        "Heights to scale (16 px = 1 ft); tube and post widths drawn about 4x so the bolts, bands and overlap show.",
        "Front view: the 4x6 stands beside the tube and the pivot bolt goes through post, pad and tube. Side guys show here.",
        "Side view: post in front of the tube. Front/back guys, gin pole, stay, winch line, hoist line and halyard show here.",
    ]):
        b.append(t(40, ny + i * 18, s2, 10, "#cbd5e1"))
    return svg(W, H, "Aluminum tube mast: front and side views",
               f"Up, guyed and extended to {fi(TOP_EXT)}. Dashed inside the 4 in: the 3 in overlap.", "\n".join(b))


# ---------------------------------------------------------------- 3: detail sheet
def details():
    W, H = 1000, 900
    b = [HALO]
    BW, BH = 300, 360

    def box(i, title):
        x0 = 40 + (i % 3) * (BW + 20)
        y0 = 90 + (i // 3) * (BH + 20)
        b.append(f'<rect x="{x0}" y="{y0}" width="{BW}" height="{BH}" rx="10" fill="#0b1220" stroke="#334155"/>')
        b.append(t(x0 + 14, y0 + 22, title, 11.5, "#f8fafc", weight="700"))
        return x0, y0

    def note(x, y, lines, col="#cbd5e1"):
        for k, s in enumerate(lines):
            b.append(t(x, y + k * 14, s, 9.5, col))

    # A: hinge, a section looking down at the pivot bolt
    x0, y0 = box(0, "A  Hinge, seen from above")
    s = 22.0
    cy = y0 + 120
    px1 = x0 + 34
    pw, pd = 3.5 * s, 5.5 * s
    b.append(f'<rect x="{px1}" y="{cy - pd / 2}" width="{pw}" height="{pd}" fill="{WOOD}" stroke="{WOOD2}"/>')
    pad = px1 + pw
    b.append(f'<rect x="{pad}" y="{cy - 40}" width="5" height="80" fill="#f8fafc"/>')
    r = D4 / 2 * s
    pcx = pad + 5 + r
    b.append(f'<circle cx="{pcx}" cy="{cy}" r="{r}" fill="#1e293b" stroke="{AL}" stroke-width="2.5"/>')
    b.append(f'<rect x="{pcx - r + 2}" y="{cy - 10}" width="{2 * r - 4}" height="20" fill="{AL2}" stroke="#0f172a" stroke-width="0.6"/>')
    b.append(f'<rect x="{px1 - 10}" y="{cy - 5.5}" width="{pcx + r + 12 - (px1 - 10)}" height="11" fill="#f8fafc" opacity="0.92"/>')
    b.append(f'<rect x="{px1 - 16}" y="{cy - 12}" width="6" height="24" fill="#f8fafc"/>')
    b.append(f'<rect x="{pcx + r + 2}" y="{cy - 10}" width="5" height="20" fill="{AMB}"/>')
    b.append(f'<rect x="{pcx + r + 7}" y="{cy - 9}" width="8" height="18" fill="#f8fafc"/>')
    b.append(t(px1 + pw / 2, cy - pd / 2 - 8, "4x6 post", 9, WOOD, "middle"))
    b.append(t(pcx, cy - r - 8, "4 in tube", 9, AL, "middle"))
    note(x0 + 14, y0 + 218, ["½ x 10 in galvanized bolt; nylock, snug, not",
                             "tight, so it turns. Same at the 1 ft lock.",
                             "Crush tube inside (grey): ¾ in steel tube",
                             "cut to the tube's inside width, so the",
                             "bolt can't squash the thin wall.",
                             "White pad: ¼ in HDPE (a cutting board).",
                             "PT lumber corrodes bare aluminum: the",
                             "tube must never touch the wood."], "#cbd5e1")

    # B: telescoping joint, a section through both tubes, extended
    x0, y0 = box(1, "B  Telescoping joint")
    V, Hs = 58.0, 18.0
    cx = x0 + 92
    yb = y0 + 330
    Yj = lambda ft: yb - (ft - 26.3) * V
    o4, o3 = D4 / 2 * Hs, D3 / 2 * Hs
    for sgn in (-1, 1):
        b.append(f'<line x1="{cx + sgn * o4}" y1="{yb}" x2="{cx + sgn * o4}" y2="{Yj(L4)}" stroke="{AL}" stroke-width="3"/>')
        b.append(f'<line x1="{cx + sgn * o3}" y1="{Yj(EXT_BOT)}" x2="{cx + sgn * o3}" y2="{y0 + 40}" stroke="{AL3}" stroke-width="2.4"/>')
        x_in = cx + sgn * o3
        wdt = (o4 - o3 - 1.5) * sgn
        b.append(f'<rect x="{min(x_in, x_in + wdt)}" y="{Yj(L4)}" width="{abs(wdt)}" height="{0.5 * V}" fill="#f8fafc" opacity="0.85"/>')
        b.append(f'<rect x="{min(x_in, x_in + wdt)}" y="{Yj(EXT_BOT + 0.5)}" width="{abs(wdt)}" height="{0.5 * V}" fill="#f8fafc" opacity="0.85"/>')
    b.append(f'<line x1="{cx - o3}" y1="{Yj(EXT_BOT)}" x2="{cx + o3}" y2="{Yj(EXT_BOT)}" stroke="{AL3}" stroke-width="2"/>')
    b.append(f'<rect x="{cx - o4 - 8}" y="{Yj(PIN) - 2.5}" width="{2 * o4 + 16}" height="5" fill="{AMB}"/>')
    b.append(f'<circle cx="{cx}" cy="{Yj(EXT_BOT) - 8}" r="3.5" fill="none" stroke="{AMB}" stroke-width="1.5"/>')
    rp = cx + (o3 + o4) / 2
    b.append(f'<path d="M{cx},{Yj(EXT_BOT) - 8} L{rp},{Yj(EXT_BOT) - 4} L{rp},{Yj(L4) - 6}" fill="none" stroke="{AMB}" stroke-width="1.4"/>')
    pc = (cx + o4 + 10, Yj(L4) - 10)
    b.append(f'<circle cx="{pc[0]}" cy="{pc[1]}" r="9" fill="#0f172a" stroke="{AMB}" stroke-width="1.6"/>')
    b.append(f'<path d="M{rp},{Yj(L4) - 6} Q{rp + 2},{pc[1] - 12} {pc[0]},{pc[1] - 9}" fill="none" stroke="{AMB}" stroke-width="1.4"/>')
    b.append(f'<line x1="{pc[0] + 9}" y1="{pc[1]}" x2="{pc[0] + 9}" y2="{yb}" stroke="{AMB}" stroke-width="1.4"/>')
    b.append(f'<rect x="{cx - o4 - 3}" y="{Yj(GUY2) - 3}" width="{2 * o4 + 6}" height="6" fill="{RED}" opacity="0.9"/>')
    b.append(f'<circle cx="{cx - o4 - 9}" cy="{Yj(GUY2)}" r="4" fill="none" stroke="{RED}" stroke-width="1.6"/>')
    nx = x0 + 168
    note(nx, y0 + 50, ["3 in tube"], AL3)
    note(nx, Yj(L4 + 0.6), ["hoist pulley, top", "of the 4 in"], AMB)
    note(nx, Yj(L4) + 22, ["upper sleeve: PVC,", "riveted inside the 4 in"], "#f8fafc")
    note(nx, Yj(GUY2) + 22, [f"guy band, {GUY2:.1f} ft"], RED)
    note(nx, Yj(PIN) + 4, [f"⅜ in pin, {fi(PIN)}"], AMB)
    note(nx, Yj(EXT_BOT + 0.5) - 12, ["lower sleeve: PVC,", "riveted on the 3 in"], "#f8fafc")
    note(nx, Yj(EXT_BOT) + 4, ["hoist rope: eye at the", "3 in bottom, up the gap", "through a slot in the", "sleeve, down to a cleat"], AMB)
    b.append(t(cx, yb + 18, "4 in tube", 9, AL, "middle"))

    # C: gin pole in a 4 x 1-5/8 clamp
    x0, y0 = box(2, "C  Gin pole clamp")
    mx2 = x0 + 100
    gyc = y0 + 140
    m4 = D4 / 2 * 10
    b.append(f'<rect x="{x0 + 14}" y="{gyc - 8}" width="{mx2 + m4 + 30 - (x0 + 14)}" height="16" fill="{AL2}" stroke="#334155"/>')
    b.append(f'<rect x="{mx2 - m4}" y="{y0 + 44}" width="{2 * m4}" height="190" fill="{AL}" stroke="{AL2}"/>')
    b.append(f'<rect x="{mx2 - m4 - 5}" y="{gyc - 15}" width="{2 * m4 + 10}" height="30" rx="5" fill="none" stroke="{AMB}" stroke-width="2.6"/>')
    b.append(f'<circle cx="{mx2}" cy="{gyc}" r="3.5" fill="#f8fafc" stroke="#0f172a"/>')
    b.append(f'<circle cx="{mx2}" cy="{gyc + 40}" r="3" fill="#f8fafc" stroke="#0f172a"/>')
    b.append(f'<circle cx="{x0 + 22}" cy="{gyc}" r="4" fill="none" stroke="{AMB}" stroke-width="1.6"/>')
    b.append(t(x0 + 20, gyc + 24, "gin pole", 9, AL2))
    b.append(t(mx2 + m4 + 8, y0 + 56, "4 in tube", 9, AL))
    b.append(t(x0 + 20, gyc - 20, "tip eye", 9, AMB))
    note(x0 + 168, gyc - 10, ["4 x 1⅝ in", "boulevard clamp"], AMB)
    note(x0 + 168, gyc + 34, ["¼ in bolt + crush", "tube through the", "4 in, below the clamp"], "#f8fafc")
    note(x0 + 14, y0 + 262, ["4 in is a standard commercial fence-post", "size, so fence suppliers carry 4 x 1⅝ in",
                             "clamps and 4 in brace bands. No clamp?", "Use a 2x6 block, two 4 in U-bolts with",
                             "saddles, and two 1⅝ in U-bolts."], "#cbd5e1")

    # D: bottom 12 ft of the 4 in, a section
    x0, y0 = box(3, "D  Bottom of the 4 in tube")
    V = 23.0
    gy4 = y0 + 326
    Yb = lambda ft: gy4 - ft * V
    cx = x0 + 120
    o4 = 15
    b.append(f'<rect x="{x0 + 14}" y="{gy4}" width="{BW - 28}" height="20" fill="#64748b" opacity="0.6"/>')
    b.append(f'<line x1="{x0 + 14}" y1="{gy4}" x2="{x0 + BW - 14}" y2="{gy4}" stroke="#4ade80"/>')
    b.append(f'<rect x="{cx - o4 - 4 - 34}" y="{Yb(POST_UP)}" width="34" height="{POST_UP * V + 20}" fill="{WOOD}" stroke="{WOOD2}"/>')
    b.append(f'<rect x="{cx - o4 - 4}" y="{Yb(POST_UP - 0.3)}" width="3" height="{(POST_UP - 0.3) * V}" fill="#f8fafc"/>')
    b.append(f'<rect x="{cx - o4}" y="{y0 + 40}" width="{2 * o4}" height="{gy4 - 4 - (y0 + 40)}" fill="#1e293b" stroke="{AL}" stroke-width="2.5"/>')
    b.append(f'<rect x="{cx - o4 - 3}" y="{gy4 - 4 - 0.6 * V}" width="{2 * o4 + 6}" height="{0.6 * V}" fill="{AL2}" stroke="{AL}"/>')
    b.append(f'<rect x="{cx - 26}" y="{gy4 - 4}" width="52" height="4" fill="#cbd5e1"/>')
    b.append(f'<rect x="{cx - 11}" y="{y0 + 40}" width="22" height="{Yb(RET_BOT) - (y0 + 40)}" fill="none" stroke="{AL3}" stroke-width="1.6" stroke-dasharray="4 3"/>')
    for ft, col, wid in ((STOP, "#f8fafc", 2 * o4 + 10), (PIVOT, "#f8fafc", None), (LOCK, GRN, None)):
        if wid:
            b.append(f'<rect x="{cx - wid / 2}" y="{Yb(ft) - 2.5}" width="{wid}" height="5" fill="{col}"/>')
        else:
            b.append(f'<rect x="{cx - o4 - 40}" y="{Yb(ft) - 3}" width="{2 * o4 + 46}" height="6" fill="{col}"/>')
    nx = x0 + 160
    note(nx, y0 + 52, ["3 in tube resting", "on the stop bolt", f"(bottom at {fi(RET_BOT)})"], AL3)
    note(nx, Yb(STOP) + 16, [f"⅜ in stop bolt, {fi(STOP)}", "+ crush tube"], "#f8fafc")
    note(nx, Yb(PIVOT) - 4, [f"pivot bolt, {fi(PIVOT)}"], "#f8fafc")
    note(nx, Yb(LOCK + 2.0), [f"lock bolt, {fi(LOCK)}"], GRN)
    note(nx, Yb(0.6) - 14, ["bell (or cut off),", "notch for a drain"], AL2)
    b.append(t(cx - o4 - 21, Yb(POST_UP) - 6, "4x6", 9, WOOD, "middle"))
    b.append(t(cx, gy4 + 14, "paver", 8.5, "#1c1917", "middle", "700", 'class="nh"'))

    # E: top of the 3 in tube
    x0, y0 = box(4, "E  Top of the 3 in tube")
    mx3 = x0 + 100
    o3 = 14
    b.append(f'<rect x="{mx3 - o3}" y="{y0 + 60}" width="{2 * o3}" height="250" fill="{AL3}" stroke="{AL2}"/>')
    b.append(f'<rect x="{mx3 - o3 - 3}" y="{y0 + 52}" width="{2 * o3 + 6}" height="10" rx="3" fill="#f8fafc"/>')
    b.append(f'<circle cx="{mx3 + o3 + 14}" cy="{y0 + 90}" r="10" fill="#0f172a" stroke="{CYA}" stroke-width="1.8"/>')
    b.append(f'<line x1="{mx3 + o3}" y1="{y0 + 90}" x2="{mx3 + o3 + 4}" y2="{y0 + 90}" stroke="{CYA}" stroke-width="2.4"/>')
    for dx in (o3 + 6, o3 + 22):
        b.append(f'<line x1="{mx3 + dx}" y1="{y0 + 92}" x2="{mx3 + dx}" y2="{y0 + 310}" stroke="{CYA}" stroke-width="1"/>')
    b.append(f'<rect x="{mx3 - o3 - 3}" y="{y0 + 140}" width="{2 * o3 + 6}" height="7" fill="{RED}"/>')
    for ex in (mx3 - o3 - 9, mx3 + o3 + 9):
        b.append(f'<circle cx="{ex}" cy="{y0 + 143.5}" r="4.5" fill="none" stroke="{RED}" stroke-width="1.8"/>')
    for yy in (y0 + 230, y0 + 290):
        b.append(f'<circle cx="{mx3}" cy="{yy}" r="3" fill="#0f172a" stroke="{AMB}" stroke-width="1.4"/>')
    nx = x0 + 160
    note(nx, y0 + 58, ["pipe cap"], "#f8fafc")
    note(nx, y0 + 98, ["halyard pulley on", "a ⅜ in eye bolt"], CYA)
    note(nx, y0 + 140, ["3 in brace band, 4", "eyes: top guys"], RED)
    note(nx, y0 + 226, ["travel hole, 17'6\"", "up the 3 in"], AMB)
    note(nx, y0 + 286, ["extended hole,", "1'6\" up the 3 in"], AMB)
    note(x0 + 14, y0 + 330, ["Both holes line up with the pin at 28'6\"."], SLT)

    # F: side anchors
    x0, y0 = box(5, "F  Side guy anchors")
    gy3 = y0 + 296
    tpx = x0 + 110
    V = 34.0
    b.append(f'<rect x="{x0 + 14}" y="{gy3}" width="{BW - 28}" height="50" fill="url(#earth)" opacity="0.6"/>')
    b.append(f'<line x1="{x0 + 14}" y1="{gy3}" x2="{x0 + BW - 14}" y2="{gy3}" stroke="#4ade80"/>')
    b.append(f'<rect x="{tpx - 4}" y="{gy3 - 5.5 * V}" width="8" height="{5.5 * V + 46}" fill="{GRN}" opacity="0.9"/>')
    for k in range(9):
        b.append(f'<rect x="{tpx - 7}" y="{gy3 - 5.5 * V + 12 + k * 24}" width="14" height="3" fill="#166534"/>')
    tie_y = gy3 - PIVOT * V
    for dy, dash in ((-60, "6 3"), (-47, "6 3"), (-34, "6 3")):
        b.append(f'<line x1="{tpx}" y1="{tie_y}" x2="{x0 + BW - 20}" y2="{tie_y + dy}" stroke="{GRN}" stroke-width="1.3" stroke-dasharray="{dash}"/>')
    b.append(f'<circle cx="{tpx}" cy="{tie_y}" r="4" fill="#0f172a" stroke="{GRN}" stroke-width="1.8"/>')
    b.append(t(x0 + BW - 22, tie_y - 4, "3 guys to the mast", 9.5, GRN, "end"))
    note(x0 + 150, tie_y + 24, [f"all tied at {fi(PIVOT)},", "pivot height"], GRN)
    note(x0 + 14, y0 + 44, ["8 ft steel T-post, 2½ ft in the ground,", "ON the pivot-bolt line, 30 ft out",
                            "each side: sight along the bolt.", "Guys stay the same length all the way up."], "#cbd5e1")
    b.append(t(tpx + 14, gy3 + 30, "2½ ft driven", 9, "#e2e8f0"))
    return svg(W, H, "Aluminum tube mast: details",
               "Hinge, telescoping joint, gin-pole clamp, tube bottom, top, side anchors. Not to a single scale.", "\n".join(b))


# ---------------------------------------------------------------- 4: the staked hinge box (no concrete)
HB_LEN, HB_H, HB_GAP, HB_T = 36.0, 11.25, 4.25, 1.5      # inches: 2x12 cheeks, 3 ft, 4-1/4 in apart
HB_PIV, HB_LOCK, HB_BUTT = 4.5, 9.5, 1.5                  # inches above the ground
HB_TPOST = 12.0                                           # T-posts 12 in either side of the bolt
HB_TP_UP = 36.0
HB_GIN = 42.0                                             # gin-pole clamp 3'6" above the pivot
HB_UB = (8.0, 10.5)                                       # U-bolt heights


def hingebox():
    W, H = 1220, 1010
    b = [HALO]

    def panel(x, y, w, h, title, sub=None):
        b.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#0b1220" stroke="#334155"/>')
        b.append(t(x + 14, y + 22, title, 11.5, "#f8fafc", weight="700"))
        if sub:
            b.append(t(x + 14, y + 37, sub, 9, SLT))

    def note(x, y, lines, col="#cbd5e1", size=9.5, gap=14):
        for k, s in enumerate(lines):
            b.append(t(x, y + k * gap, s, size, col))

    hw, cw = HB_GAP / 2, HB_GAP / 2 + HB_T                # inner and outer cheek faces, from the centre line

    # ======== A: side view, looking along the bolt
    panel(30, 90, 610, 500, "A  Side view (looking along the bolt)", "1 grid in = 6 px. Tube up and locked; ghosts show it going down.")
    S = 6.0
    PX, GY = 250.0, 470.0
    X = lambda i: PX + i * S
    Y = lambda i: GY - i * S
    b.append(f'<rect x="44" y="{GY}" width="582" height="70" fill="url(#earth)" opacity="0.55"/>')
    b.append(f'<line x1="44" y1="{GY}" x2="626" y2="{GY}" stroke="#4ade80" stroke-width="1.2"/>')
    # ghosts: tube at 45 and lying down toward the tree (to the right)
    for th, op in ((45, 0.28), (0, 0.28)):
        r = math.radians(th)
        u, n = (math.cos(r), math.sin(r)), (-math.sin(r), math.cos(r))
        bx, by = -3.0, 2.0                             # tube length below the pivot, half width
        L = 70.0
        pts = [(bx * u[0] + s2 * by * n[0], HB_PIV + bx * u[1] + s2 * by * n[1]) for s2 in (-1, 1)]
        pts += [(L * u[0] + s2 * by * n[0], HB_PIV + L * u[1] + s2 * by * n[1]) for s2 in (1, -1)]
        d = " ".join(f"{X(px)},{Y(py)}" for px, py in pts)
        b.append(f'<polygon points="{d}" fill="{AL}" opacity="{op}" stroke="{AL2}"/>')
    b.append(f'<path d="M{X(-3.6)},{Y(HB_PIV)} A{3.6 * S},{3.6 * S} 0 0 0 {X(0)},{Y(HB_PIV - 3.6)}" fill="none" stroke="{AMB}" stroke-width="1.2" stroke-dasharray="3 3"/>')
    # gin-pole clamp path, radius 42 in
    b.append(f'<path d="M{X(0)},{Y(HB_PIV + HB_GIN)} A{HB_GIN * S},{HB_GIN * S} 0 0 1 {X(HB_GIN)},{Y(HB_PIV)}" fill="none" stroke="{VIO}" stroke-width="1.2" stroke-dasharray="6 4"/>')
    # T-posts (near side), driven 3 ft
    for sx in (-HB_TPOST, HB_TPOST):
        b.append(f'<rect x="{X(sx) - 4}" y="{Y(HB_TP_UP)}" width="8" height="{HB_TP_UP * S + 66}" fill="{GRN}" opacity="0.85"/>')
        for k in range(11):
            b.append(f'<rect x="{X(sx) - 6}" y="{Y(HB_TP_UP) + 8 + k * 26}" width="12" height="2.5" fill="#166534"/>')
    # tube, hidden behind the cheek below its top
    b.append(f'<rect x="{X(-2)}" y="{Y(55)}" width="{4 * S}" height="{(55 - HB_BUTT) * S}" fill="{AL}" stroke="{AL2}"/>')
    b.append(f'<rect x="{X(-2) - 2}" y="{Y(HB_PIV + HB_GIN) - 10}" width="{4 * S + 4}" height="20" rx="4" fill="none" stroke="{AMB}" stroke-width="2.2"/>')
    b.append(f'<rect x="56" y="{Y(HB_PIV + HB_GIN) - 5}" width="{X(-2) - 56}" height="10" fill="{AL2}" stroke="#334155"/>')
    # the near cheek, drawn see-through so the tube and the hidden spacers show
    b.append(f'<rect x="{X(-HB_LEN / 2)}" y="{Y(HB_H)}" width="{HB_LEN * S}" height="{HB_H * S}" fill="{WOOD}" opacity="0.82" stroke="{WOOD2}"/>')
    for x1 in (-HB_LEN / 2, HB_LEN / 2 - 3.5):
        b.append(f'<rect x="{X(x1)}" y="{Y(HB_T)}" width="{3.5 * S}" height="{HB_T * S}" fill="none" stroke="{WOOD2}" stroke-width="1.4" stroke-dasharray="4 2"/>')
    b.append(f'<rect x="{X(-2)}" y="{Y(HB_H)}" width="{4 * S}" height="{(HB_H - HB_BUTT) * S}" fill="none" stroke="{AL3}" stroke-width="1.3" stroke-dasharray="5 3"/>')
    for sx in (-HB_TPOST, HB_TPOST):
        for uy in HB_UB:
            b.append(f'<rect x="{X(sx) - 7}" y="{Y(uy) - 2}" width="14" height="4" rx="1.5" fill="#f8fafc"/>')
    b.append(f'<circle cx="{X(0)}" cy="{Y(HB_PIV)}" r="6" fill="#f8fafc" stroke="#0f172a" stroke-width="1.2"/>')
    b.append(f'<circle cx="{X(0)}" cy="{Y(HB_LOCK)}" r="5" fill="{GRN}" stroke="#0f172a" stroke-width="1.2"/>')
    # dimensions (left of the box)
    dx = X(-HB_LEN / 2) - 26
    for v, lab in ((HB_BUTT, "1½\" butt"), (HB_PIV, "4½\" pivot"), (HB_LOCK, "9½\" lock"), (HB_H, "11¼\" top")):
        b.append(f'<line x1="{dx}" y1="{Y(v)}" x2="{X(-HB_LEN / 2)}" y2="{Y(v)}" stroke="{SLT}" stroke-width="0.6" stroke-dasharray="2 2"/>')
        b.append(t(dx - 4, Y(v) + 3.5, lab, 9, "#e2e8f0", "end"))
    b.append(f'<line x1="{X(-HB_LEN / 2)}" y1="{GY + 16}" x2="{X(HB_LEN / 2)}" y2="{GY + 16}" stroke="#e2e8f0" stroke-width="0.8"/>')
    b.append(t(X(0), GY + 30, "3 ft cheek (2x12)", 9, "#e2e8f0", "middle", extra='class="nh"'))
    b.append(t(X(HB_TPOST) + 10, GY + 52, "T-posts driven 3 ft", 9, "#e2e8f0", extra='class="nh"'))
    b.append(t(X(-HB_TPOST), Y(HB_TP_UP) - 8, "T-post", 9, GRN, "middle"))
    b.append(t(X(HB_TPOST), Y(HB_TP_UP) - 8, "T-post", 9, GRN, "middle"))
    b.append(t(62, Y(HB_PIV + HB_GIN) - 12, "gin pole (to the winch)", 9.5, AL2))
    b.append(t(62, Y(HB_PIV + HB_GIN) + 24, "clamp 3'6\" above the pivot", 9.5, AMB))
    b.append(t(X(-2) + 34, Y(52), "4 in tube", 9.5, AL))
    b.append(t(X(40), Y(38), "clamp path (violet)", 9.5, VIO))
    b.append(t(X(40), Y(38) + 13, "clears the T-posts", 9.5, VIO))
    b.append(t(X(46), Y(10), "tube lying down,", 9.5, AL3))
    b.append(t(X(46), Y(10) + 13, "toward the tree", 9.5, AL3))
    b.append(t(X(-HB_TPOST) + 9, Y(HB_H) - 6, "U-bolts", 9, "#f8fafc"))

    # ======== C: end view from the winch side
    panel(660, 90, 270, 500, "C  End view (from the winch)", "1 in = 14 px")
    S2 = 14.0
    CX, GY2 = 795.0, 470.0
    Xc = lambda i: CX + i * S2
    Yc = lambda i: GY2 - i * S2
    b.append(f'<rect x="674" y="{GY2}" width="242" height="70" fill="url(#earth)" opacity="0.55"/>')
    b.append(f'<line x1="674" y1="{GY2}" x2="916" y2="{GY2}" stroke="#4ade80" stroke-width="1.2"/>')
    b.append(f'<rect x="{Xc(-2)}" y="{Yc(24)}" width="{4 * S2}" height="{(24 - HB_BUTT) * S2}" fill="{AL}" stroke="{AL2}"/>')
    for sgn in (-1, 1):
        xo = Xc(sgn * cw) if sgn < 0 else Xc(hw)
        b.append(f'<rect x="{xo}" y="{Yc(HB_H)}" width="{HB_T * S2}" height="{HB_H * S2}" fill="{WOOD}" stroke="{WOOD2}"/>')
        xi = Xc(-hw) if sgn < 0 else Xc(hw) - 2
        b.append(f'<rect x="{xi}" y="{Yc(HB_H - 0.3)}" width="2" height="{(HB_H - 0.6) * S2}" fill="#f8fafc"/>')
        tx = Xc(sgn * (cw + 0.7))
        b.append(f'<rect x="{tx - 0.7 * S2}" y="{Yc(16.0)}" width="{1.4 * S2}" height="{16.0 * S2 + 40}" fill="{GRN}" opacity="0.85"/>')
        for uy in HB_UB:
            b.append(f'<path d="M{Xc(sgn * hw)},{Yc(uy) - 4} L{tx + sgn * 0.9 * S2},{Yc(uy) - 4} L{tx + sgn * 0.9 * S2},{Yc(uy) + 4} L{Xc(sgn * hw)},{Yc(uy) + 4}" fill="none" stroke="#f8fafc" stroke-width="1.6"/>')
    b.append(f'<rect x="{Xc(-hw)}" y="{Yc(HB_T)}" width="{HB_GAP * S2}" height="{HB_T * S2}" fill="{WOOD2}" opacity="0.9"/>')
    for v, col in ((HB_PIV, "#f8fafc"), (HB_LOCK, GRN)):
        b.append(f'<rect x="{Xc(-cw) - 8}" y="{Yc(v) - 3.5}" width="{2 * cw * S2 + 16}" height="7" rx="2" fill="{col}"/>')
        b.append(f'<rect x="{Xc(-cw) - 12}" y="{Yc(v) - 8}" width="5" height="16" fill="{col}"/>')
        b.append(f'<rect x="{Xc(cw) + 7}" y="{Yc(v) - 8}" width="7" height="16" fill="{col}"/>')
    b.append(f'<rect x="{Xc(-2) + 2}" y="{Yc(HB_PIV) - 6}" width="{4 * S2 - 4}" height="12" fill="none" stroke="{AL2}" stroke-width="1.4" stroke-dasharray="3 2"/>')
    b.append(t(CX, Yc(24) - 8, "4 in tube", 9.5, AL, "middle"))
    b.append(t(Xc(-cw - 1.6), Yc(17.5), "T-post", 9, GRN, "middle"))
    b.append(t(Xc(cw + 1.6), Yc(17.5), "T-post", 9, GRN, "middle"))
    note(676, 170, ["HDPE liners", "(white)"], "#f8fafc", 9)
    note(834, 170, ["2x12 cheeks,", "4¼ in apart"], WOOD, 9)
    note(676, GY2 + 86, ["spacer block (2x4 flat)", "at each end, at the bottom"], "#e2e8f0", 9, 13)

    # ======== E: guy plan
    panel(950, 90, 240, 500, "E  Guy plan (from above)", "pre-tie 3 sides, tie the 4th last")
    MX, MY = 1070.0, 330.0
    R2 = 92.0
    pts = {"side": [(MX, MY - R2), (MX, MY + R2)], "back": [(MX + R2, MY)], "front": [(MX - R2, MY)]}
    for (ax, ay) in pts["side"]:
        b.append(f'<line x1="{MX}" y1="{MY}" x2="{ax}" y2="{ay}" stroke="{GRN}" stroke-width="2"/>')
        b.append(f'<circle cx="{ax}" cy="{ay}" r="5" fill="{GRN}"/>')
    b.append(f'<line x1="{MX}" y1="{MY}" x2="{MX + R2}" y2="{MY}" stroke="{RED}" stroke-width="2"/>')
    b.append(f'<circle cx="{MX + R2}" cy="{MY}" r="5" fill="{RED}"/>')
    b.append(f'<line x1="{MX}" y1="{MY}" x2="{MX - R2}" y2="{MY}" stroke="{RED}" stroke-width="2" stroke-dasharray="5 4"/>')
    b.append(f'<circle cx="{MX - R2}" cy="{MY}" r="5" fill="none" stroke="{RED}" stroke-width="1.8"/>')
    b.append(f'<rect x="{MX - 20}" y="{MY - 6}" width="40" height="12" fill="{WOOD}" stroke="{WOOD2}"/>')
    b.append(f'<circle cx="{MX}" cy="{MY}" r="5" fill="{AL}" stroke="#0f172a"/>')
    b.append(f'<line x1="{MX}" y1="{MY - R2 - 24}" x2="{MX}" y2="{MY + R2 + 24}" stroke="{SLT}" stroke-width="0.8" stroke-dasharray="2 4"/>')
    b.append(t(MX + 8, MY - R2 - 14, "pivot-bolt line", 8.5, SLT))
    b.append(t(MX + 10, MY - R2 + 4, "side 1", 9.5, GRN))
    b.append(t(MX + 10, MY + R2 + 4, "side 2", 9.5, GRN))
    b.append(t(MX + R2, MY - 14, "back", 9.5, RED, "middle"))
    b.append(t(MX - R2, MY - 14, "front", 9.5, RED, "middle"))
    b.append(t(MX - R2, MY + 22, "tie last", 9, RED, "middle"))
    b.append(f'<line x1="{MX + 40}" y1="{MY + 40}" x2="{MX + 104}" y2="{MY + 40}" stroke="{CYA}" stroke-width="1.6" class="rf"/>')
    b.append(t(MX + 40, MY + 56, "wire (tree)", 9, CYA))
    b.append(f'<rect x="{MX - R2 + 20}" y="{MY + 34}" width="16" height="11" rx="3" fill="#334155" stroke="{AMB}"/>')
    b.append(t(MX - R2 + 10, MY + 62, "winch 15 ft", 9, AMB))
    note(964, 470, ["Solid: tied before you raise,", "at marked lengths. Sides are", "on the bolt line, tied low.",
                    "Back stops it at vertical.", "Dashed: front, tied once up."], "#cbd5e1", 9, 13)

    # ======== B: top view
    panel(30, 610, 610, 290, "B  Top view (looking down)", "1 in = 7 px. Tube vertical, so you see its end.")
    S3 = 7.0
    TX, TY = 335.0, 760.0
    Xt = lambda i: TX + i * S3
    Yt = lambda i: TY + i * S3
    for sgn in (-1, 1):
        y1 = Yt(-cw) if sgn < 0 else Yt(hw)
        b.append(f'<rect x="{Xt(-HB_LEN / 2)}" y="{y1}" width="{HB_LEN * S3}" height="{HB_T * S3}" fill="{WOOD}" stroke="{WOOD2}"/>')
        yl = Yt(-hw) if sgn < 0 else Yt(hw) - 2
        b.append(f'<rect x="{Xt(-HB_LEN / 2 + 3.6)}" y="{yl}" width="{(HB_LEN - 7.2) * S3}" height="2" fill="#f8fafc"/>')
        for sx in (-HB_TPOST, HB_TPOST):
            yy = Yt(sgn * (cw + 0.75))
            b.append(f'<rect x="{Xt(sx) - 0.75 * S3}" y="{yy - 2}" width="{1.5 * S3}" height="4" fill="{GRN}"/>')
            b.append(f'<rect x="{Xt(sx) - 2}" y="{yy - (0 if sgn > 0 else 0.7 * S3)}" width="4" height="{0.7 * S3}" fill="{GRN}"/>')
            b.append(f'<path d="M{Xt(sx) - 6},{Yt(sgn * hw)} L{Xt(sx) - 6},{yy + sgn * 7} L{Xt(sx) + 6},{yy + sgn * 7} L{Xt(sx) + 6},{Yt(sgn * hw)}" fill="none" stroke="#f8fafc" stroke-width="1.4"/>')
    for x1 in (-HB_LEN / 2, HB_LEN / 2 - 3.5):
        b.append(f'<rect x="{Xt(x1)}" y="{Yt(-hw)}" width="{3.5 * S3}" height="{HB_GAP * S3}" fill="{WOOD2}" stroke="#78350f"/>')
        for yy in (-1.0, 1.0):
            b.append(f'<line x1="{Xt(x1 + 1.75)}" y1="{Yt(-cw) - 6}" x2="{Xt(x1 + 1.75)}" y2="{Yt(cw) + 6}" stroke="#f8fafc" stroke-width="2" opacity="0.6"/>')
    b.append(f'<circle cx="{TX}" cy="{TY}" r="{2 * S3}" fill="#1e293b" stroke="{AL}" stroke-width="2.5"/>')
    b.append(f'<circle cx="{TX}" cy="{TY}" r="{1.5 * S3}" fill="none" stroke="{AL3}" stroke-width="1.2" stroke-dasharray="3 2"/>')
    b.append(f'<rect x="{TX - 3}" y="{Yt(-cw) - 14}" width="6" height="{2 * cw * S3 + 28}" fill="#f8fafc" opacity="0.9"/>')
    b.append(f'<rect x="{Xt(-38)}" y="{Yt(2.81) - 0.8 * S3}" width="{36 * S3}" height="{1.6 * S3}" fill="{AL2}" opacity="0.55" stroke="#334155" stroke-dasharray="4 3"/>')
    b.append(t(Xt(-HB_LEN / 2) - 8, TY + 3.5, "winch ←", 10, AMB, "end"))
    b.append(t(Xt(HB_LEN / 2) + 8, TY + 3.5, "→ tree", 10, CYA))
    b.append(t(TX + 14, Yt(-cw) - 20, "pivot + lock bolts (one above the other)", 9.5, "#f8fafc"))
    b.append(t(Xt(-30), Yt(2.81) + 22, "gin pole, 4 ft up", 9.5, AL2))
    b.append(t(Xt(HB_TPOST), Yt(cw) + 24, "T-post + U-bolt", 9, GRN, "middle"))
    b.append(t(Xt(-HB_LEN / 2 + 1.75), Yt(-cw) - 20, "spacer", 9, WOOD, "middle"))
    b.append(t(TX, Yt(cw) + 40, "4 in tube, 3 in inside", 9, AL, "middle"))

    # ======== F: cut list + rules
    panel(660, 610, 530, 290, "F  Parts and rules")
    note(676, 656, ["2x12 PT, 3 ft (2)              cheeks",
                    "2x4 PT, 4¼ in blocks (2)       end spacers, ⅜ in bolts",
                    "¼ in HDPE, 3 x 30 in (2)       liners: PT wood eats aluminum",
                    "½ x 8 in galv bolts (2)        pivot + lock, nylocks, washers",
                    "¾ in EMT crush tubes (2)       cut to the tube's inside width",
                    "6 ft T-posts (4)               driven 3 ft, 12 in each side",
                    "⅜ in U-bolts (8)               nuts counterbored flush"], "#e2e8f0", 9.5, 16)
    note(676, 788, ["• U-bolts at 8 in and 10½ in: above the tube when it lies down.",
                    "• Tree-side spacer stays low (1½ in): the tube lies over it.",
                    "• Gin pole 3'6\" above the pivot, so it clears the T-post tops.",
                    "• Level the ground; a 2x12 scrap under each cheek in soft soil.",
                    "• Only the bolts carry the mast: the butt never touches."], "#cbd5e1", 9.5, 16)

    b.append(t(30, 935, "Pull at the start: about 110 lb on the winch line, about 35 lb in your hand on a 4:1 tackle (3 in inside);",
               10, AMB))
    b.append(t(30, 953, "about 65 lb with the 4 in alone. The box sees about 100 lb of sideways pull toward the winch, which the four T-posts take.",
               10, AMB))
    b.append(t(30, 975, "Draft, not engineered: check the T-posts are tight in your soil before the first lift.", 10, "#cbd5e1"))
    return svg(W, H, "Staked hinge box: no concrete",
               "Two 2x12 cheeks on four T-posts carry the 4 in tube on a pivot bolt 4½ in off the ground.", "\n".join(b))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in [("alu-elevation", elevation), ("alu-views", views), ("alu-details", details), ("alu-hingebox", hingebox)]:
        (OUT / f"{name}.svg").write_text(fn())
        print("wrote", OUT / f"{name}.svg")
    w, com, w4, w3 = weight()
    print(f"weight {w:.1f} lb (4 in {w4:.1f}, 3 in {w3:.1f}), COM {com:.2f} ft")
    for th, T, L in pull_table((0, 15, 30, 45, 60, 75, 90)):
        print(f"{th:3d}°  winch line {T:5.0f} lb   span {L:4.1f} ft")
    for h, fb, side in guy_lengths():
        print(f"guy {h:5.1f} ft: front/back {fb:.1f} ft, side {side:.1f} ft")
