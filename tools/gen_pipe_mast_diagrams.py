#!/usr/bin/env python3
"""Diagrams for the chain-link pipe version of the tilt-up mast (docs/mast.md, Option A2).

Run:  python3 tools/gen_pipe_mast_diagrams.py   (writes docs/assets/diagrams/pipe-*.svg)

Geometry in feet from the constants below; the pull table on the page comes from `pull_table()`.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_diagrams import OUT, svg, t  # noqa: E402
from gen_mast_diagrams import AMB, CYA, GRN, HALO, RED, SLT, VIO, WOOD, WOOD2, callout  # noqa: E402

# ---------------------------------------------------------------- design numbers (feet)
RAIL, LAP, NRAIL = 10.5, 0.5, 3          # 10'6" top rails, 6 in swaged overlap
MAST = NRAIL * RAIL - (NRAIL - 1) * LAP  # 30'6"
JOINTS = [RAIL * (i + 1) - LAP * i - LAP for i in range(NRAIL - 1)]  # bottom of each overlap: 10.0, 20.0
LB_FT = 1.08                             # 1-5/8 in 16 ga top rail
TOP_LB = 4.0                             # pulley, eyes, cap, halyard
PIVOT = 3 + 8 / 12                       # 3'8"
LOCK = 1.0
POST_UP, POST_DOWN = 4.0, 3.0            # 7 ft terminal post: 4 ft up, 3 ft in concrete
GIN_AT, GIN_LEN = 1.5, 10.0                # a 4th top rail, cut to 10 ft, crossing the mast in a clamp
STAY_AT = 20.0                           # past the pivot: 23'8" from the butt
WINCH = (-15.0, 2.0)                     # brake winch on a 4x4 post: 15 ft out, drum 2 ft up
GIN_LB = 10.0 * LB_FT
ANCHOR_R = 20.0
MID_GUY = 15.0
CRUTCH = 16.0

STEEL, STEEL2, POST = "#cbd5e1", "#64748b", "#94a3b8"


def fi(ft):
    """5.67 -> 5'8\""""
    f = int(ft)
    i = round((ft - f) * 12)
    if i == 12:
        f, i = f + 1, 0
    return f"{f}'{i}\"" if i else f"{f}'0\""


def weight():
    wm = MAST * LB_FT
    com = (wm * MAST / 2 + TOP_LB * (MAST - 0.3)) / (wm + TOP_LB)
    return wm + TOP_LB, com


def pose(theta):
    r = math.radians(theta)
    u = (math.cos(r), math.sin(r))
    n = (-u[1], u[0])
    at = lambda s: (s * u[0], PIVOT + s * u[1])
    base = at(GIN_AT)
    tip = (base[0] + GIN_LEN * n[0], base[1] + GIN_LEN * n[1])
    return at, base, tip


def pull_table():
    w, com = weight()
    rows = []
    for th in (0, 30, 60, 90):
        _, _, G = pose(th)
        rv = (G[0], G[1] - PIVOT)
        d = (WINCH[0] - G[0], WINCH[1] - G[1])
        L = math.hypot(*d)
        lever = (rv[0] * d[1] - rv[1] * d[0]) / L
        r = math.radians(th)
        gin_x = GIN_AT * math.cos(r) - GIN_LEN / 2 * math.sin(r)  # the gin pole's own weight, about the pivot
        need = w * (com - PIVOT) * math.cos(r) + GIN_LB * gin_x
        rows.append((th, need / lever, L))
    return rows


# ---------------------------------------------------------------- 1: raising geometry
def elevation():
    W, H = 1000, 880
    S, X0, GY = 16.0, 380.0, 590.0
    X = lambda x: X0 + x * S
    Y = lambda y: GY - y * S
    b = [HALO]
    b.append(f'<rect x="0" y="{GY}" width="{W}" height="64" fill="url(#earth)" opacity="0.55"/>')
    b.append(f'<line x1="0" y1="{GY}" x2="{W}" y2="{GY}" stroke="#4ade80" stroke-width="1.2"/>')
    b.append(f'<rect x="{X(-0.5)}" y="{GY}" width="{1.2 * S}" height="{POST_DOWN * S}" fill="#64748b" opacity="0.7"/>')
    cx = X(CRUTCH)
    b.append(f'<line x1="{cx - 14}" y1="{GY}" x2="{cx + 9}" y2="{Y(PIVOT) + 3}" stroke="{WOOD2}" stroke-width="3"/>')
    b.append(f'<line x1="{cx + 14}" y1="{GY}" x2="{cx - 9}" y2="{Y(PIVOT) + 3}" stroke="{WOOD2}" stroke-width="3"/>')
    b.append(t(cx, GY + 16, f"crutch {CRUTCH:.0f} ft out, top at {fi(PIVOT)}", 9, SLT, "middle"))
    for ax, name in [(-ANCHOR_R, "front anchor"), (ANCHOR_R, "back anchor")]:
        b.append(f'<circle cx="{X(ax)}" cy="{GY}" r="5" fill="{RED}"/>')
        b.append(t(X(ax), GY + 32, f"{name} {ANCHOR_R:.0f} ft", 9, RED, "middle"))
    tx, ty = WINCH
    b.append(f'<rect x="{X(tx) - 5}" y="{Y(ty + 0.6)}" width="10" height="{(ty + 0.6) * S}" fill="{WOOD2}"/>')
    b.append(f'<rect x="{X(tx) - 9}" y="{Y(ty) - 7}" width="18" height="12" rx="3" fill="#334155" stroke="{AMB}"/>')
    b.append(t(X(tx), GY + 16, f"brake winch {-tx:.0f} ft out", 9, AMB, "middle"))

    def mast(theta, ghost):
        at, base, tip = pose(theta)
        op = ' opacity="0.33"' if ghost else ""
        g = [f"<g{op}>"]
        butt, top = at(-PIVOT), at(MAST - PIVOT)
        g.append(f'<line x1="{X(butt[0])}" y1="{Y(butt[1])}" x2="{X(top[0])}" y2="{Y(top[1])}" stroke="{STEEL}" stroke-width="4"/>')
        for j in JOINTS:
            p1, p2 = at(j - PIVOT), at(j + LAP - PIVOT)
            g.append(f'<line x1="{X(p1[0])}" y1="{Y(p1[1])}" x2="{X(p2[0])}" y2="{Y(p2[1])}" stroke="{STEEL2}" stroke-width="7"/>')
        g.append(f'<line x1="{X(base[0])}" y1="{Y(base[1])}" x2="{X(tip[0])}" y2="{Y(tip[1])}" stroke="{STEEL}" stroke-width="3.5"/>')
        st = at(STAY_AT)
        g.append(f'<line x1="{X(tip[0])}" y1="{Y(tip[1])}" x2="{X(st[0])}" y2="{Y(st[1])}" stroke="{VIO}" stroke-width="1.6"/>')
        g.append(f'<line x1="{X(tip[0])}" y1="{Y(tip[1])}" x2="{X(tx)}" y2="{Y(ty)}" stroke="{AMB}" stroke-width="1.8"/>')
        g.append(f'<circle cx="{X(tip[0])}" cy="{Y(tip[1])}" r="3.5" fill="none" stroke="{AMB}" stroke-width="1.6"/>')
        g.append(f'<circle cx="{X(top[0])}" cy="{Y(top[1])}" r="4" fill="none" stroke="{CYA}" stroke-width="1.5"/>')
        g.append("</g>")
        return "".join(g), at

    for th in (0, 45):
        b.append(mast(th, True)[0])
    s, at = mast(90, False)
    for h in (MAST, MID_GUY):
        for ax in (-ANCHOR_R, ANCHOR_R):
            b.append(f'<line x1="{X(0)}" y1="{Y(h)}" x2="{X(ax)}" y2="{GY}" stroke="{RED}" stroke-width="1.1" stroke-dasharray="6 4"/>')
    b.append(f'<path d="M{X(0)},{Y(MAST - 0.5)} Q{X(14)},{Y(MAST - 1.5)} {W - 10},{Y(MAST - 4)}" fill="none" stroke="{CYA}" stroke-width="1.6" class="rf"/>')
    b.append(s)
    b.append(f'<rect x="{X(0) + 3}" y="{Y(POST_UP)}" width="8" height="{(POST_UP + POST_DOWN) * S}" fill="{POST}" stroke="#e2e8f0" stroke-width="0.8"/>')
    b.append(f'<circle cx="{X(0) + 3}" cy="{Y(PIVOT)}" r="4.2" fill="#f8fafc" stroke="#0f172a"/>')
    b.append(f'<circle cx="{X(0) + 3}" cy="{Y(LOCK)}" r="3.2" fill="{GRN}" stroke="#0f172a"/>')
    marks = [
        ((-1.3, MAST + 0.4), "pulley + endless-loop halyard; cap on the pipe"),
        ((1.3, 25.5), "three 10'6\" top rails, 1⅝ in (16 ga)"),
        ((1.3, JOINTS[1] + 0.25), f"swaged joints at {JOINTS[0]:.0f} and {JOINTS[1]:.0f} ft, bolted"),
        ((-10.0, MID_GUY + 0.0), f"guys at {MID_GUY:.0f} ft and the top, 4 ways"),
        ((-5.5, PIVOT + GIN_AT + 0.9), f"gin pole: a 4th rail cut to {GIN_LEN:.0f} ft, in a clamp"),
        ((-5.6, 13.5), f"stay: gin-pole tip to {fi(PIVOT + STAY_AT)} up the mast"),
        ((-12.3, 4.7), "winch line to a brake winch, 15 ft out"),
        ((1.6, PIVOT + 0.9), f"½ in pivot bolt at {fi(PIVOT)}, post + mast"),
        ((1.6, 2.4), "2⅜ in terminal post, 4 ft up, 3 ft in concrete"),
        ((1.6, LOCK - 0.6), f"lock pin at {fi(LOCK)}: in when up"),
    ]
    ky = 676
    for k, ((fx, fy), text) in enumerate(marks, 1):
        kx = 48 if k <= 5 else 520
        yy = ky + ((k - 1) % 5) * 22
        b.append(callout(X(fx), Y(fy), k))
        b.append(callout(kx, yy, k))
        b.append(t(kx + 14, yy + 3.5, text, 10, "#e2e8f0"))
    b.append(t(X(0) + 12, Y(MAST) - 14, fi(MAST), 12, "#f8fafc", weight="700"))
    b.append(t(X(9.5), Y(MAST - 1.2) - 4, "antenna wire to the tree", 9.5, CYA))
    b.append(t(X(13.6), Y(11.0), "45°", 10, SLT))
    rows = pull_table()
    b.append(t(48, 812, "Pull on the winch line (estimate, " + f"{weight()[0]:.0f} lb mast + {GIN_LB:.0f} lb gin pole):", 10.5,
               "#f8fafc", weight="700"))
    line = "     ".join(f"{th}°: {max(T, 0):.0f} lb" for th, T, _ in rows)
    b.append(t(48, 832, line + "   (at 90° the gin pole's weight leans the mast onto the back guys)", 10, AMB))
    b.append(t(48, 852, "Small loads: use a brake winch that needs no minimum load (Fulton K-series), or the 4:1 tackle with a cam cleat.",
               10, "#cbd5e1"))
    return svg(W, H, "Chain-link pipe mast: side view, raising geometry",
               "Faded: lowered and halfway. Solid: up and locked. Side guys omitted (see the front view).", "\n".join(b))


# ---------------------------------------------------------------- 2: front + side views
def views():
    W, H = 1220, 1040
    VS = 24.0
    GY = 860.0
    Y = lambda ft: GY - ft * VS
    IN = 6.0
    b = [HALO]

    def lbl(x, y, s, col="#e2e8f0", anchor="start", size=9.5):
        b.append(t(x, y, s, size, col, anchor))

    def leader(x1, y1, x2, y2, col=SLT):
        b.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="0.8"/>')
        b.append(f'<circle cx="{x1}" cy="{y1}" r="1.8" fill="{col}"/>')

    mr = 1.625 / 2 * IN     # mast half-width
    pr = 2.375 / 2 * IN     # post half-width
    gap = 0.25 * IN         # washer spacer

    # ================= FRONT VIEW (from the tackle side; the pivot axis runs left-right)
    FX = 230.0
    b.append(t(FX, 84, "FRONT VIEW", 13, "#f8fafc", "middle", "700"))
    b.append(t(FX, 99, "from the winch side", 9.5, SLT, "middle"))
    PX = FX - mr - gap - pr          # post centre, to the left of the mast
    b.append(f'<rect x="{FX - 90}" y="{GY}" width="180" height="{POST_DOWN * VS}" fill="#64748b" opacity="0.7"/>')
    b.append(f'<line x1="{FX - 150}" y1="{GY}" x2="{FX + 150}" y2="{GY}" stroke="#4ade80"/>')
    b.append(f'<rect x="{PX - pr}" y="{Y(POST_UP)}" width="{2 * pr}" height="{(POST_UP + POST_DOWN) * VS}" fill="{POST}" stroke="#e2e8f0"/>')
    b.append(f'<path d="M{PX - pr - 1},{Y(POST_UP)} Q{PX},{Y(POST_UP) - 9} {PX + pr + 1},{Y(POST_UP)} z" fill="#e2e8f0"/>')
    # the three rails, joints darker
    b.append(f'<rect x="{FX - mr}" y="{Y(MAST)}" width="{2 * mr}" height="{MAST * VS}" fill="{STEEL}" stroke="{STEEL2}"/>')
    for j in JOINTS:
        b.append(f'<rect x="{FX - mr - 1.5}" y="{Y(j + LAP)}" width="{2 * mr + 3}" height="{LAP * VS}" fill="{STEEL2}"/>')
        b.append(f'<rect x="{FX - mr - 6}" y="{Y(j + LAP / 2) - 1.5}" width="{2 * mr + 12}" height="3" fill="#f8fafc"/>')
    b.append(f'<rect x="{FX - mr - 2}" y="{Y(MAST) - 6}" width="{2 * mr + 4}" height="6" rx="2" fill="#e2e8f0"/>')
    b.append(f'<rect x="{FX - 12}" y="{GY - 5}" width="24" height="5" fill="#cbd5e1"/>')
    for ft, col in ((PIVOT, "#f8fafc"), (LOCK, GRN)):
        b.append(f'<rect x="{PX - pr - 7}" y="{Y(ft) - 3}" width="{FX + mr + 7 - (PX - pr - 7)}" height="6" rx="2" fill="{col}"/>')
    # gin pole end-on: it crosses beside the mast, on the side away from the post, in a boulevard clamp
    gcx, gcy = FX + 2 * mr, Y(PIVOT + GIN_AT)
    b.append(f'<rect x="{FX - mr - 3}" y="{gcy - 9}" width="{4 * mr + 6}" height="18" rx="5" fill="none" stroke="{AMB}" stroke-width="2.4"/>')
    b.append(f'<circle cx="{gcx}" cy="{gcy}" r="{mr}" fill="{STEEL}" stroke="{STEEL2}" stroke-width="1.2"/>')
    b.append(f'<circle cx="{gcx}" cy="{gcy}" r="{mr - 2}" fill="#334155"/>')
    # side guys
    for h in (MAST - 0.5, MID_GUY):
        for sgn in (-1, 1):
            x0 = FX - mr - 4 if sgn < 0 else FX + mr + 4
            b.append(f'<circle cx="{x0}" cy="{Y(h)}" r="3.5" fill="none" stroke="{GRN}" stroke-width="1.6"/>')
            b.append(f'<line x1="{x0}" y1="{Y(h)}" x2="{x0 + sgn * 90}" y2="{Y(h) + 70}" stroke="{GRN}" stroke-width="1.1" stroke-dasharray="5 3"/>')
    lbl(FX + mr + 98, Y(MAST - 0.5) + 74, "side guys to the T-posts", GRN)
    ll = FX - 70
    for ft, text, col in [(25.0, "rail 3 (top)", STEEL), (15.0 + 2.5, "rail 2", STEEL), (6.5, "rail 1, swaged end up", STEEL)]:
        leader(FX - mr - 1, Y(ft), ll, Y(ft), col)
        lbl(ll - 4, Y(ft) + 3.5, text, col, "end")
    for j in JOINTS:
        leader(FX + mr + 6, Y(j + LAP / 2), FX + mr + 40, Y(j + LAP / 2), "#f8fafc")
        lbl(FX + mr + 44, Y(j + LAP / 2) + 3.5, f"joint {j:.0f} ft: ¼ in bolt", "#f8fafc")
    lbl(FX + mr + 44, Y(MAST) + 4, "pipe cap", "#e2e8f0")
    leader(FX + mr + 2, Y(MAST) - 3, FX + mr + 40, Y(MAST), "#e2e8f0")
    leader(FX + 3 * mr + 2, gcy - 7, FX + mr + 50, Y(PIVOT + GIN_AT + 1.4), AMB)
    lbl(FX + mr + 54, Y(PIVOT + GIN_AT + 1.4) + 3.5, "boulevard clamp", AMB)
    leader(FX + 3 * mr, gcy + 2, FX + mr + 50, gcy + 10, STEEL)
    lbl(FX + mr + 54, gcy + 13, "gin pole, end-on", STEEL)
    lbl(FX + mr + 16, Y(PIVOT) + 3.5, f"pivot {fi(PIVOT)}")
    lbl(FX + mr + 16, Y(LOCK) + 3.5, f"lock {fi(LOCK)}", GRN)
    lbl(PX - pr - 12, Y(POST_UP - 1.2), "terminal post", POST, "end")
    lbl(PX - pr - 12, Y(POST_UP - 1.2) + 13, "2⅜ in, 7 ft", POST, "end")
    lbl(FX, GY + POST_DOWN * VS + 18, "concrete 3 ft; butt on a paver", SLT, "middle")

    # ================= SIDE VIEW (along the pivot axis: tackle side left, tree side right)
    SX = 720.0
    b.append(t(SX - 130, 84, "SIDE VIEW", 13, "#f8fafc", "middle", "700"))
    b.append(t(SX - 130, 99, "winch side left, tree side right", 9.5, SLT, "middle"))
    ML, MR = SX - mr, SX + mr
    b.append(f'<rect x="{SX - 100}" y="{GY}" width="200" height="{POST_DOWN * VS}" fill="#64748b" opacity="0.7"/>')
    b.append(f'<line x1="{SX - 300}" y1="{GY}" x2="{SX + 160}" y2="{GY}" stroke="#4ade80"/>')
    b.append(f'<rect x="{ML}" y="{Y(MAST)}" width="{2 * mr}" height="{MAST * VS}" fill="{STEEL}" stroke="{STEEL2}"/>')
    for j in JOINTS:
        b.append(f'<rect x="{ML - 1.5}" y="{Y(j + LAP)}" width="{2 * mr + 3}" height="{LAP * VS}" fill="{STEEL2}"/>')
        b.append(f'<circle cx="{SX}" cy="{Y(j + LAP / 2)}" r="2.6" fill="#f8fafc" stroke="#0f172a" stroke-width="0.6"/>')
    b.append(f'<rect x="{ML - 2}" y="{Y(MAST) - 6}" width="{2 * mr + 4}" height="6" rx="2" fill="#e2e8f0"/>')
    # near post (the post is beside the mast along the axis, so it sits in front of it here)
    b.append(f'<rect x="{SX - pr}" y="{Y(POST_UP)}" width="{2 * pr}" height="{(POST_UP + POST_DOWN) * VS}" fill="{POST}" stroke="#e2e8f0" opacity="0.92"/>')
    b.append(f'<circle cx="{SX}" cy="{Y(PIVOT)}" r="5" fill="#f8fafc" stroke="#0f172a"/>')
    b.append(f'<circle cx="{SX}" cy="{Y(LOCK)}" r="4" fill="{GRN}" stroke="#0f172a"/>')
    # gin pole (behind the mast: on the side away from the post), clamp, stay, winch line
    gp = mr
    gy0 = Y(PIVOT + GIN_AT) + gp      # so the pole's centre line sits at the gin-pole height
    gtip = ML - GIN_LEN * VS
    b.append(f'<rect x="{gtip}" y="{gy0 - 2 * gp}" width="{GIN_LEN * VS + 2 * mr + 6}" height="{2 * gp}" fill="{STEEL}" stroke="{STEEL2}"/>')
    b.append(f'<rect x="{ML}" y="{gy0 - 2 * gp - 6}" width="{2 * mr}" height="{2 * gp + 12}" fill="{STEEL}" stroke="{STEEL2}"/>')
    b.append(f'<rect x="{ML - 4}" y="{gy0 - 2 * gp - 6}" width="{2 * mr + 8}" height="{2 * gp + 12}" rx="3" fill="none" stroke="{AMB}" stroke-width="2.2"/>')
    b.append(f'<rect x="{gtip - 4}" y="{gy0 - 2 * gp - 1}" width="6" height="{2 * gp + 2}" rx="1" fill="#e2e8f0"/>')
    b.append(f'<circle cx="{gtip + 10}" cy="{gy0 - gp}" r="3.5" fill="none" stroke="{AMB}" stroke-width="1.6"/>')
    st_y = Y(PIVOT + STAY_AT)
    b.append(f'<line x1="{gtip + 10}" y1="{gy0 - gp}" x2="{ML - 3}" y2="{st_y}" stroke="{VIO}" stroke-width="1.8"/>')
    b.append(f'<circle cx="{ML - 3}" cy="{st_y}" r="3.5" fill="none" stroke="{VIO}" stroke-width="1.6"/>')
    wx = SX + WINCH[0] * VS
    b.append(f'<rect x="{wx - 5}" y="{Y(WINCH[1] + 0.6)}" width="10" height="{(WINCH[1] + 0.6) * VS}" fill="{WOOD2}"/>')
    b.append(f'<rect x="{wx - 10}" y="{Y(WINCH[1]) - 8}" width="20" height="14" rx="3" fill="#334155" stroke="{AMB}"/>')
    b.append(f'<line x1="{gtip + 10}" y1="{gy0 - gp}" x2="{wx}" y2="{Y(WINCH[1])}" stroke="{AMB}" stroke-width="1.8"/>')
    lbl(wx - 8, GY + 16, f"brake winch, {-WINCH[0]:.0f} ft out", AMB)
    lbl(wx - 8, GY + 30, "on a 4x4 post", AMB)
    for h in (MAST - 0.5, MID_GUY):
        for sgn, x0 in ((-1, ML - 4), (1, MR + 4)):
            b.append(f'<circle cx="{x0}" cy="{Y(h)}" r="3.5" fill="none" stroke="{RED}" stroke-width="1.6"/>')
            b.append(f'<line x1="{x0}" y1="{Y(h)}" x2="{x0 + sgn * 80}" y2="{Y(h) + 70}" stroke="{RED}" stroke-width="1.1" stroke-dasharray="5 3"/>')
    py = Y(MAST - 1.2)
    b.append(f'<circle cx="{MR + 9}" cy="{py}" r="6" fill="#0f172a" stroke="{CYA}" stroke-width="1.6"/>')
    cl = Y(6.5)
    for dx in (4, 14):
        b.append(f'<line x1="{MR + dx}" y1="{py}" x2="{MR + dx}" y2="{cl}" stroke="{CYA}" stroke-width="1"/>')
    b.append(f'<rect x="{MR}" y="{cl - 3}" width="18" height="6" rx="2" fill="{CYA}"/>')
    b.append(f'<path d="M{MR + 15},{py} Q{SX + 150},{py - 12} {SX + 300},{py - 40}" fill="none" stroke="{CYA}" stroke-width="1.6" class="rf"/>')
    lbl(SX + 300, py - 48, "wire to the tree", CYA, "end")
    b.append(f'<line x1="{MR + 24}" y1="{py + 10}" x2="{MR + 24}" y2="{Y(PIVOT + 2.5)}" stroke="#334155" stroke-width="3" stroke-dasharray="14 4"/>')
    b.append(f'<path d="M{MR + 24},{Y(PIVOT + 2.5)} C{MR + 80},{Y(PIVOT + 1.5)} {MR + 80},{Y(0.6)} {MR + 30},{GY}" fill="none" stroke="#334155" stroke-width="3"/>')
    rx = MR + 94
    for ft, text, col in [(MAST - 1.2, "pulley, endless-loop halyard", CYA), (MAST - 2.6, "guy eyes, top", RED),
                          (PIVOT + STAY_AT, f"stay eye {fi(PIVOT + STAY_AT)}", VIO), (JOINTS[1] + 0.25, "joint bolt", "#f8fafc"),
                          (17.5, "coax taped every 3 ft", "#94a3b8"), (MID_GUY - 0.3, f"guy eyes {MID_GUY:.0f} ft", RED),
                          (JOINTS[0] + 0.25, "joint bolt", "#f8fafc"), (6.5, f"halyard cleat {fi(6.5)}", CYA),
                          (PIVOT + 0.9, "slack loop at the hinge", "#94a3b8")]:
        lbl(rx, Y(ft) + 3.5, text, col)
    lbl(gtip + 24, gy0 + 14, f"gin pole: 4th rail cut to {GIN_LEN:.0f} ft", STEEL)
    lbl(ML - 10, gy0 - 2 * gp - 12, "boulevard clamp", AMB, "end")
    lbl((gtip + ML) / 2 - 40, (gy0 + st_y) / 2 - 12, "stay rope", VIO, "end")

    # ================= numbers (right column)
    DX = 1040.0
    b.append(f'<rect x="{DX - 16}" y="140" width="190" height="420" rx="8" fill="#0b1220" stroke="#334155"/>')
    b.append(t(DX - 4, 160, "Key numbers", 10.5, "#f8fafc", weight="700"))
    w, _ = weight()
    nums = [("mast", fi(MAST)), ("rails", "3 x 10'6\""), ("pipe", "1⅝ in 16 ga"), ("weight", f"about {w:.0f} lb"),
            ("pivot", fi(PIVOT)), ("lock", fi(LOCK)), ("post", "2⅜ in x 7 ft"), ("concrete", "3 ft, 10 in hole"),
            ("gin pole", f"{GIN_LEN:.0f} ft rail at {fi(PIVOT + GIN_AT)}"), ("stay to", fi(PIVOT + STAY_AT)),
            ("winch", "brake, 15 ft out"), ("guys", f"{MID_GUY:.0f} ft + top"), ("anchors", f"{ANCHOR_R:.0f} ft out"),
            ("crutch", f"{CRUTCH:.0f} ft out"), ("side guys", fi(PIVOT) + " eye")]
    for i, (k, v) in enumerate(nums):
        y = 184 + i * 24
        b.append(t(DX - 4, y, k, 9.5, SLT))
        b.append(t(DX + 168, y, v, 9.5, "#e2e8f0", "end"))

    ny = 978
    for i, s2 in enumerate([
        "Heights to scale (1 grid square = 1.7 ft); pipe and post widths drawn about 3x so the bolts and joints show.",
        "Front view: the post stands beside the mast, and the pivot bolt goes through post, washer, mast. Side guys show here.",
        "Side view: the post is in front of the mast below 4 ft. Front/back guys, gin pole, stay, winch line and halyard show here.",
    ]):
        b.append(t(40, ny + i * 18, s2, 10, "#cbd5e1"))
    return svg(W, H, "Chain-link pipe mast: front and side views",
               "Raised and locked, with every bolt, eye and rope.", "\n".join(b))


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

    # A: hinge
    x0, y0 = box(0, "A  Hinge at the post")
    s = 22.0                     # px per inch
    gy = y0 + 290
    px, mx = x0 + 80, x0 + 80 + 2.375 / 2 * s + 0.25 * s + 1.625 / 2 * s
    pw, mw = 2.375 * s, 1.625 * s
    piv_y = gy - 44 * 1.6        # 3'8" = 44 in, drawn at 1.6 px/in vertically
    lock_y = gy - 12 * 1.6
    top_y = gy - 48 * 1.6
    b.append(f'<rect x="{x0 + 14}" y="{gy}" width="{BW - 28}" height="40" fill="#64748b" opacity="0.6"/>')
    b.append(f'<line x1="{x0 + 14}" y1="{gy}" x2="{x0 + BW - 14}" y2="{gy}" stroke="#4ade80"/>')
    b.append(f'<rect x="{px - pw / 2}" y="{top_y}" width="{pw}" height="{gy + 40 - top_y}" fill="{POST}" stroke="#e2e8f0"/>')
    b.append(f'<path d="M{px - pw / 2 - 2},{top_y} Q{px},{top_y - 14} {px + pw / 2 + 2},{top_y} z" fill="#e2e8f0"/>')
    b.append(f'<rect x="{mx - mw / 2}" y="{y0 + 40}" width="{mw}" height="{gy - 4 - (y0 + 40)}" fill="{STEEL}" stroke="{STEEL2}"/>')
    b.append(f'<rect x="{mx - mw / 2 - 6}" y="{gy - 4}" width="{mw + 12}" height="4" fill="#cbd5e1"/>')
    for yy, col, name in ((piv_y, "#f8fafc", "pivot"), (lock_y, GRN, "lock")):
        x1, x2 = px - pw / 2 - 12, mx + mw / 2 + 14
        b.append(f'<rect x="{x1}" y="{yy - 4}" width="{x2 - x1}" height="8" rx="2" fill="{col}"/>')
        b.append(f'<rect x="{x1 - 6}" y="{yy - 8}" width="6" height="16" fill="{col}"/>')
        b.append(f'<rect x="{px + pw / 2}" y="{yy - 7}" width="{0.25 * s}" height="14" fill="#fbbf24"/>')
    b.append(f'<rect x="{mx + mw / 2 + 14}" y="{piv_y - 7}" width="8" height="14" fill="#f8fafc"/>')
    note(x0 + 196, y0 + 60, ["½ x 5 in bolt,", "nylock nut:", "snug, not tight,", "so it turns"], "#f8fafc")
    note(x0 + 196, y0 + 132, ["¼ in washer", "spacer between", "the pipes"], AMB)
    note(x0 + 196, piv_y + 30, ["lock: ½ in pin", "+ hitch clip"], GRN)
    b.append(t(px, top_y - 18, "dome cap", 9, "#e2e8f0", "middle"))
    b.append(t(mx + 30, y0 + 52, "mast", 9, STEEL))
    b.append(t(px, gy + 26, "concrete", 9, "#e2e8f0", "middle"))
    b.append(t(mx + mw / 2 + 10, gy - 6, "paver", 9, "#cbd5e1"))

    # B: swaged joint
    x0, y0 = box(1, "B  Swaged joint")
    cx = x0 + 110
    s2 = 18.0
    ow, iw = 1.625 * s2, 1.48 * s2
    lap_top, lap_bot = y0 + 120, y0 + 120 + 6 * 18.0    # 6 in overlap at 18 px/in
    b.append(f'<rect x="{cx - ow / 2}" y="{y0 + 40}" width="{ow}" height="{lap_bot - (y0 + 40)}" fill="{STEEL}" stroke="{STEEL2}"/>')
    b.append(f'<rect x="{cx - iw / 2}" y="{lap_top}" width="{iw}" height="{y0 + 330 - lap_top}" fill="#94a3b8" stroke="{STEEL2}" opacity="0.95"/>')
    b.append(f'<rect x="{cx - ow / 2}" y="{lap_bot}" width="{ow}" height="{y0 + 330 - lap_bot}" fill="{STEEL}" stroke="{STEEL2}"/>')
    b.append(f'<line x1="{cx - ow / 2}" y1="{lap_top}" x2="{cx + ow / 2}" y2="{lap_top}" stroke="#0f172a" stroke-width="1" stroke-dasharray="3 2"/>')
    by = lap_bot - 3 * 18.0
    b.append(f'<rect x="{cx - ow / 2 - 10}" y="{by - 2.5}" width="{ow + 20}" height="5" fill="#f8fafc"/>')
    b.append(f'<circle cx="{cx}" cy="{by - 30}" r="4" fill="{AMB}" stroke="#0f172a"/>')
    note(x0 + 160, y0 + 54, ["upper rail", "(plain end)"], STEEL)
    note(x0 + 160, y0 + 92, ["swaged end of the", "lower rail, UP:", "water sheds over", "the joint"], "#94a3b8")
    note(x0 + 160, y0 + 150, ["#12 self-drilling", "screw at 90°"], AMB)
    note(x0 + 160, y0 + 186, ["¼ x 2½ in bolt,", "3 in from the end"], "#f8fafc")
    note(x0 + 160, y0 + 286, ["lower rail"], STEEL)
    note(x0 + 14, y0 + 344, ["6 in overlap. Paint the drill holes."], SLT)

    # C: gin pole in a boulevard clamp
    x0, y0 = box(2, "C  Gin pole in a clamp")
    mx2 = x0 + 92                                 # side view: mast vertical, gin pole crossing behind it
    gyc = y0 + 150
    b.append(f'<rect x="{x0 + 14}" y="{gyc - 12}" width="{mx2 + 40 - (x0 + 14)}" height="24" fill="{STEEL}" stroke="{STEEL2}"/>')
    b.append(f'<rect x="{mx2 - 12}" y="{y0 + 44}" width="24" height="200" fill="{STEEL}" stroke="{STEEL2}"/>')
    b.append(f'<rect x="{mx2 - 17}" y="{gyc - 19}" width="34" height="38" rx="5" fill="none" stroke="{AMB}" stroke-width="2.6"/>')
    b.append(f'<circle cx="{mx2}" cy="{gyc}" r="3.5" fill="#f8fafc" stroke="#0f172a"/>')
    b.append(f'<circle cx="{mx2 + 26}" cy="{gyc}" r="2.4" fill="{AMB}" stroke="#0f172a" stroke-width="0.5"/>')
    b.append(f'<circle cx="{mx2}" cy="{gyc - 30}" r="2.4" fill="{AMB}" stroke="#0f172a" stroke-width="0.5"/>')
    b.append(t(mx2, y0 + 258, "side view", 9, SLT, "middle"))
    b.append(t(x0 + 20, gyc + 30, "gin pole", 9, STEEL))
    b.append(t(mx2 + 18, y0 + 56, "mast", 9, STEEL))
    tvx, tvy = x0 + 228, y0 + 120                  # top view: the two pipes side by side, the clamp round both
    b.append(f'<circle cx="{tvx}" cy="{tvy}" r="16" fill="{STEEL}" stroke="{STEEL2}"/>')
    b.append(f'<rect x="{tvx - 60}" y="{tvy + 18}" width="120" height="32" fill="{STEEL}" stroke="{STEEL2}"/>')
    b.append(f'<path d="M{tvx - 30},{tvy + 2} A30,22 0 0 1 {tvx + 30},{tvy + 2} L{tvx + 30},{tvy + 56} L{tvx - 30},{tvy + 56} z" fill="none" stroke="{AMB}" stroke-width="2.6"/>')
    b.append(f'<line x1="{tvx - 38}" y1="{tvy + 62}" x2="{tvx + 38}" y2="{tvy + 62}" stroke="#f8fafc" stroke-width="2.4"/>')
    b.append(t(tvx, tvy + 80, "top view (bolt below)", 9, SLT, "middle"))
    b.append(t(tvx + 36, tvy - 8, "mast", 9, STEEL))
    b.append(t(tvx, tvy + 38, "gin pole", 9, "#1c1917", "middle", "700", 'class="nh"'))
    note(x0 + 14, y0 + 276, ["1⅝ x 1⅝ in boulevard clamp, its bolt", "through both halves. A #12 self-drilling", "screw through each half into its pipe", "so it can't slip or turn. Pole on the side", "away from the post; cap on its end."], "#cbd5e1")
    # D: top + guy eyes
    x0, y0 = box(3, "D  Top and guy eyes")
    mx3 = x0 + 110
    b.append(f'<rect x="{mx3 - 13}" y="{y0 + 60}" width="26" height="176" fill="{STEEL}" stroke="{STEEL2}"/>')
    b.append(f'<rect x="{mx3 - 16}" y="{y0 + 52}" width="32" height="10" rx="3" fill="#e2e8f0"/>')
    b.append(f'<circle cx="{mx3 + 30}" cy="{y0 + 92}" r="11" fill="#0f172a" stroke="{CYA}" stroke-width="1.8"/>')
    b.append(f'<line x1="{mx3 + 13}" y1="{y0 + 92}" x2="{mx3 + 19}" y2="{y0 + 92}" stroke="{CYA}" stroke-width="2.4"/>')
    for yy, col in ((y0 + 150, RED), (y0 + 186, GRN)):
        b.append(f'<line x1="{mx3 - 20}" y1="{yy}" x2="{mx3 + 22}" y2="{yy}" stroke="#f8fafc" stroke-width="2.4"/>')
        b.append(f'<circle cx="{mx3 - 25}" cy="{yy}" r="5" fill="none" stroke="{col}" stroke-width="1.8"/>')
    note(x0 + 160, y0 + 58, ["pipe cap"], "#e2e8f0")
    note(x0 + 160, y0 + 88, ["pulley on a", "⅜ in eye bolt"], CYA)
    note(x0 + 160, y0 + 146, ["⅜ in eye bolt:", "front/back guys"], RED)
    note(x0 + 160, y0 + 182, ["⅜ in eye bolt at", "90°, 3 in lower:", "side guys"], GRN)
    note(x0 + 14, y0 + 260, ["Or chain-link brace bands with", "a carriage bolt: they clamp on", "without drilling. Same at 15 ft.", "Spare halyard beside the first."], SLT)

    # E: brake winch on its post
    x0, y0 = box(4, "E  Brake winch on a post")
    gy4 = y0 + 270
    wpx = x0 + 70
    b.append(f'<rect x="{x0 + 14}" y="{gy4}" width="{BW - 28}" height="70" fill="#64748b" opacity="0.55"/>')
    b.append(f'<line x1="{x0 + 14}" y1="{gy4}" x2="{x0 + BW - 14}" y2="{gy4}" stroke="#4ade80"/>')
    b.append(f'<rect x="{wpx - 14}" y="{gy4 - 130}" width="28" height="{130 + 66}" fill="{WOOD}" stroke="{WOOD2}"/>')
    wy = gy4 - 2 * 48                               # drum at 2 ft (48 px/ft)
    b.append(f'<rect x="{wpx + 14}" y="{wy - 22}" width="40" height="44" rx="5" fill="#334155" stroke="{AMB}" stroke-width="1.8"/>')
    b.append(f'<circle cx="{wpx + 34}" cy="{wy}" r="13" fill="#0f172a" stroke="{AMB}" stroke-width="1.6"/>')
    b.append(f'<line x1="{wpx + 34}" y1="{wy}" x2="{wpx + 62}" y2="{wy + 26}" stroke="#e2e8f0" stroke-width="3"/>')
    b.append(f'<circle cx="{wpx + 62}" cy="{wy + 26}" r="4" fill="#e2e8f0"/>')
    for yy in (wy - 14, wy + 14):
        b.append(f'<circle cx="{wpx}" cy="{yy}" r="3" fill="#f8fafc" stroke="#0f172a" stroke-width="0.6"/>')
    b.append(f'<line x1="{wpx + 34}" y1="{wy - 13}" x2="{x0 + BW - 20}" y2="{y0 + 90}" stroke="{AMB}" stroke-width="3"/>')
    b.append(t(x0 + BW - 22, y0 + 80, "strap to the gin-pole tip", 9.5, AMB, "end"))
    note(x0 + 150, wy + 44, ["drum about 2 ft up", "crank: clockwise up,", "brake holds on release"], "#e2e8f0")
    note(x0 + 14, y0 + 44, ["Fulton K-series (no minimum", "load), 1,000 lb is plenty."], "#cbd5e1")
    note(x0 + 150, gy4 + 20, ["4x4 PT post, 3 ft in", "concrete; ⅜ in carriage", "bolts; 25–35 ft of", "2 in polyester strap"], SLT)
    # F: side anchor
    x0, y0 = box(5, "F  Side guy anchors")
    gy3 = y0 + 280
    tpx = x0 + 120
    b.append(f'<rect x="{x0 + 14}" y="{gy3}" width="{BW - 28}" height="50" fill="url(#earth)" opacity="0.6"/>')
    b.append(f'<line x1="{x0 + 14}" y1="{gy3}" x2="{x0 + BW - 14}" y2="{gy3}" stroke="#4ade80"/>')
    b.append(f'<rect x="{tpx - 4}" y="{gy3 - 4 * 40}" width="8" height="{4 * 40 + 46}" fill="{GRN}" opacity="0.9"/>')
    for k in range(0, 9):
        b.append(f'<rect x="{tpx - 7}" y="{gy3 - 4 * 40 + 10 + k * 20}" width="14" height="3" fill="#166534"/>')
    tie_y = gy3 - PIVOT * 40
    b.append(f'<line x1="{tpx}" y1="{tie_y}" x2="{x0 + BW - 20}" y2="{tie_y - 34}" stroke="{GRN}" stroke-width="1.4" stroke-dasharray="6 3"/>')
    b.append(f'<circle cx="{tpx}" cy="{tie_y}" r="4" fill="#0f172a" stroke="{GRN}" stroke-width="1.8"/>')
    note(x0 + 160, tie_y + 26, [f"tie at {fi(PIVOT)},", "pivot height"], GRN)
    note(x0 + 14, y0 + 44, ["6 ft steel T-post, 2 ft in the", "ground, ON the pivot-bolt line", f"{ANCHOR_R:.0f} ft out each side: sight", "along the bolt to place it."], "#cbd5e1")
    b.append(t(x0 + BW - 24, tie_y - 42, "to the mast", 9.5, GRN, "end"))
    b.append(t(tpx + 14, gy3 + 30, "2 ft driven", 9, "#e2e8f0"))
    return svg(W, H, "Chain-link pipe mast: details",
               "Hinge, joint, gin-pole clamp, top, winch and side anchors. Not to a single scale.", "\n".join(b))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in [("pipe-elevation", elevation), ("pipe-views", views), ("pipe-details", details)]:
        (OUT / f"{name}.svg").write_text(fn())
        print("wrote", OUT / f"{name}.svg")
    for th, T, L in pull_table():
        print(f"{th:3d}°  winch line {T:5.0f} lb   span {L:4.1f} ft")
