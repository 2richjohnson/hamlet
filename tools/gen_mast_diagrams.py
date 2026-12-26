#!/usr/bin/env python3
"""Diagrams for the tilt-up wooden mast page (docs/mast.md).

Run:  python3 tools/gen_mast_diagrams.py   (writes docs/assets/diagrams/mast-*.svg)

All geometry is in feet and computed from the constants below, so changing a
dimension (pivot height, gin pole length, winch distance) redraws everything.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_diagrams import OUT, svg, t  # noqa: E402

# ---------------------------------------------------------------- design numbers (feet)
MAST = 32.0          # butt to top
PIVOT = 4.5          # pivot bolt height above the butt / grade
LOCK = 1.0           # lock bolt height
POST_UP = 5.0        # tabernacle posts above grade
POST_DOWN = 3.0      # ...and in concrete
GIN_AT = 1.5         # gin pole sits this far past the pivot, along the mast
GIN_LEN = 10.0
STAY_AT = 18.0       # stay rope: gin-pole tip to this point past the pivot
WINCH = (-18.0, 2.0)  # winch post: 18 ft out on the winch side, drum 2 ft up
ANCHOR_R = 22.0      # guy anchors
CRUTCH = 18.0        # lay-down crutch distance
MID_GUY = 16.0       # mid guys this high above grade
LAMA = [(0, 16), (16, 32)]      # layer A boards (from butt)
LAMB = [(0, 8), (8, 24)]        # layer B boards; top 8 ft is single

AMB, CYA, GRN, RED, VIO, SLT = "#fbbf24", "#22d3ee", "#4ade80", "#fb7185", "#a78bfa", "#94a3b8"
WOOD, WOOD2 = "#d6a46a", "#a16207"


HALO = '<style>text:not(.nh){paint-order:stroke;stroke:#020617;stroke-width:3.5px;stroke-linejoin:round}</style>'


def callout(x, y, n):
    return (f'<circle cx="{x}" cy="{y}" r="7.5" fill="#0f172a" stroke="#fbbf24" stroke-width="1.3"/>'
            + t(x, y + 3.5, str(n), 9.5, "#fbbf24", "middle", "700", 'class="nh"'))


def pose(theta):
    r = math.radians(theta)
    u = (math.cos(r), math.sin(r))
    n = (-u[1], u[0])
    P = (0.0, PIVOT)
    at = lambda s: (P[0] + s * u[0], P[1] + s * u[1])  # point s ft past the pivot
    base = at(GIN_AT)
    tip = (base[0] + GIN_LEN * n[0], base[1] + GIN_LEN * n[1])
    return at, base, tip


# ---------------------------------------------------------------- 1: side elevation
def elevation():
    W, H = 1000, 930
    S, X0, GY = 15.0, 400.0, 610.0
    X = lambda x: X0 + x * S
    Y = lambda y: GY - y * S
    b = [HALO]
    # ground, concrete
    b.append(f'<rect x="0" y="{GY}" width="{W}" height="64" fill="url(#earth)" opacity="0.55"/>')
    b.append(f'<line x1="0" y1="{GY}" x2="{W}" y2="{GY}" stroke="#4ade80" stroke-width="1.2"/>')
    b.append(f'<rect x="{X(-0.9)}" y="{Y(0)}" width="{1.8 * S}" height="{POST_DOWN * S}" fill="#64748b" opacity="0.7"/>')
    b.append(t(X(1.2), Y(-1.6), "concrete, 3 ft deep", 9, SLT))
    # crutch (X frame) at lay-down distance
    cx = X(CRUTCH)
    b.append(f'<line x1="{cx - 16}" y1="{GY}" x2="{cx + 10}" y2="{Y(PIVOT) + 4}" stroke="{WOOD2}" stroke-width="3"/>')
    b.append(f'<line x1="{cx + 16}" y1="{GY}" x2="{cx - 10}" y2="{Y(PIVOT) + 4}" stroke="{WOOD2}" stroke-width="3"/>')
    b.append(t(cx, GY + 16, f"crutch {CRUTCH:.0f} ft out: mast rests at 4'6\"", 9, SLT, "middle"))
    # anchors
    for ax, name in [(-ANCHOR_R, "front anchor"), (ANCHOR_R, "back anchor")]:
        b.append(f'<circle cx="{X(ax)}" cy="{GY}" r="5" fill="{RED}"/>')
        b.append(t(X(ax), GY + 30, f"{name} {ANCHOR_R:.0f} ft", 9, RED, "middle"))
    # winch post
    wx, wy = WINCH
    b.append(f'<rect x="{X(wx) - 5}" y="{Y(wy + 0.6)}" width="10" height="{(wy + 0.6) * S}" fill="{WOOD2}"/>')
    b.append(f'<rect x="{X(wx) - 9}" y="{Y(wy) - 7}" width="18" height="12" rx="3" fill="#334155" stroke="{AMB}"/>')
    b.append(t(X(wx), GY + 16, "brake winch, 18 ft out", 9, AMB, "middle"))

    def mast(theta, ghost):
        at, base, tip = pose(theta)
        op = ' opacity="0.33"' if ghost else ""
        g = [f"<g{op}>"]
        butt, top = at(-PIVOT), at(MAST - PIVOT)
        dbl_end = at(LAMB[-1][1] - PIVOT)
        g.append(f'<line x1="{X(butt[0])}" y1="{Y(butt[1])}" x2="{X(dbl_end[0])}" y2="{Y(dbl_end[1])}" stroke="{WOOD}" stroke-width="7" stroke-linecap="square"/>')
        g.append(f'<line x1="{X(dbl_end[0])}" y1="{Y(dbl_end[1])}" x2="{X(top[0])}" y2="{Y(top[1])}" stroke="{WOOD}" stroke-width="4"/>')
        # gin pole, stay, winch line
        g.append(f'<line x1="{X(base[0])}" y1="{Y(base[1])}" x2="{X(tip[0])}" y2="{Y(tip[1])}" stroke="{WOOD2}" stroke-width="5"/>')
        st = at(STAY_AT)
        g.append(f'<line x1="{X(tip[0])}" y1="{Y(tip[1])}" x2="{X(st[0])}" y2="{Y(st[1])}" stroke="{VIO}" stroke-width="1.6"/>')
        g.append(f'<line x1="{X(tip[0])}" y1="{Y(tip[1])}" x2="{X(wx)}" y2="{Y(wy)}" stroke="{AMB}" stroke-width="1.8"/>')
        g.append(f'<circle cx="{X(top[0])}" cy="{Y(top[1])}" r="4" fill="none" stroke="{CYA}" stroke-width="1.5"/>')
        g.append("</g>")
        return "".join(g), at, tip

    for th in (0, 45):
        s, _, _ = mast(th, True)
        b.append(s)
    s, at, tip = mast(90, False)
    # guys on the raised mast (drawn under the mast)
    for h in (MAST, MID_GUY):
        for ax in (-ANCHOR_R, ANCHOR_R):
            b.append(f'<line x1="{X(0)}" y1="{Y(h)}" x2="{X(ax)}" y2="{GY}" stroke="{RED}" stroke-width="1.1" stroke-dasharray="6 4"/>')
    # antenna wire toward the tree
    b.append(f'<path d="M{X(0)},{Y(MAST - 0.5)} Q{X(14)},{Y(MAST - 1.5)} {W - 10},{Y(MAST - 4)}" fill="none" stroke="{CYA}" stroke-width="1.6" class="rf"/>')
    b.append(s)
    # tabernacle posts (over the mast so the sandwich reads)
    b.append(f'<rect x="{X(0) - 7}" y="{Y(POST_UP)}" width="14" height="{(POST_UP + POST_DOWN) * S}" fill="#4d7c0f" stroke="#a3e635" stroke-width="1" opacity="0.85"/>')
    b.append(f'<circle cx="{X(0)}" cy="{Y(PIVOT)}" r="4.5" fill="#f8fafc" stroke="#0f172a"/>')
    b.append(f'<circle cx="{X(0)}" cy="{Y(LOCK)}" r="3.5" fill="{GRN}" stroke="#0f172a"/>')

    # numbered callouts (key on the right, where the drawing is empty)
    marks = [
        ((-1.6, 32.4), "pulley + endless-loop halyard at the top"),
        ((-1.3, 28.0), "top 8 ft: a single 2x4"),
        ((1.3, 20.0), "doubled 2x4 below 24 ft (3 x 3.5 in)"),
        ((-11.0, 16.0), "guys at 32 ft and 16 ft, polyester rope"),
        ((-6.0, 7.3), "gin pole, 10 ft, 1'6\" above the pivot"),
        ((-6.6, 14.6), "stay: gin-pole tip to 22'6\" up the mast"),
        ((-14.0, 5.5), "winch line to a brake winch, 18 ft out"),
        ((1.3, 3.4), "pivot bolt ½ x 12 in at 4'6\""),
        ((1.3, 2.2), "two 4x4 posts, 5 ft up, 3 ft in concrete"),
        ((1.3, 1.0), "lock pin at 1'0\": in when up"),
    ]
    ky = 690
    for k, ((fx, fy), text) in enumerate(marks, 1):
        kx = 48 if k <= 5 else 520
        yy = ky + ((k - 1) % 5) * 22
        b.append(callout(X(fx), Y(fy), k))
        b.append(callout(kx, yy, k))
        b.append(t(kx + 14, yy + 3.5, text, 10, "#e2e8f0"))
    b.append(t(X(0) + 12, Y(MAST) - 14, "32 ft", 12, "#f8fafc", weight="700"))
    b.append(t(X(9.5), Y(MAST - 1.2) - 4, "antenna wire to the tree", 9.5, CYA))
    b.append(t(X(14.2), Y(11.5), "45°", 10, SLT))
    # legend / notes
    ly = 820
    notes = [
        (AMB, "Crank the winch: it pulls the gin-pole tip down toward the winch, which swings the mast up."),
        (VIO, "The stay holds the gin pole at 90° to the mast. Pull at the winch: about 110 lb at the start, falling to 0."),
        (RED, "Back guys are pre-set: they go taut exactly at vertical and stop any overshoot. Tie the front guys after."),
        (GRN, "Lock bolt in, winch slack. To lower: winch snug, untie front guys, pull the lock bolt, crank out."),
    ]
    for i, (c, s2) in enumerate(notes):
        b.append(f'<rect x="40" y="{ly + i * 24 - 9}" width="10" height="10" rx="2" fill="{c}"/>')
        b.append(t(58, ly + i * 24, s2, 10.5, "#e2e8f0"))
    return svg(W, H, "Tilt-up wooden mast: side view, raising geometry",
               "Faded: lowered and halfway. Solid: up and locked. Scale 1 grid square ≈ 2.7 ft. Side guys omitted (see plan view).",
               "\n".join(b))


# ---------------------------------------------------------------- 2: plan view + tabernacle + lamination
def plan():
    W, H = 1000, 860
    b = [HALO]
    # --- panel A: plan view
    cx, cy, S = 250.0, 330.0, 6.6
    X = lambda x: cx + x * S
    Z = lambda z: cy + z * S
    b.append(t(40, 100, "A  Plan view (from above)", 12, "#f8fafc", weight="700"))
    b.append(f'<circle cx="{cx}" cy="{cy}" r="{ANCHOR_R * S}" fill="none" stroke="#334155" stroke-dasharray="3 5"/>')
    # pivot axis
    b.append(f'<line x1="{cx}" y1="{Z(-ANCHOR_R - 2)}" x2="{cx}" y2="{Z(ANCHOR_R + 2)}" stroke="{GRN}" stroke-width="1.4" stroke-dasharray="10 4 2 4"/>')
    b.append(t(cx + 8, Z(-ANCHOR_R - 3.2), "pivot-bolt axis", 9.5, GRN))
    # lay-down direction + crutch
    b.append(f'<line x1="{cx}" y1="{cy}" x2="{X(MAST - PIVOT)}" y2="{cy}" stroke="{WOOD}" stroke-width="5" opacity="0.35"/>')
    b.append(f'<line x1="{X(CRUTCH)}" y1="{cy - 12}" x2="{X(CRUTCH)}" y2="{cy + 12}" stroke="{WOOD2}" stroke-width="4"/>')
    b.append(t(X(CRUTCH), cy + 40, "crutch", 9, SLT, "middle"))
    b.append(t(X(10), cy - 22, "mast lies here when down", 9, WOOD, "middle"))
    # guys
    for (ax, az, col) in [(-ANCHOR_R, 0, RED), (ANCHOR_R, 0, RED), (0, -ANCHOR_R, GRN), (0, ANCHOR_R, GRN)]:
        b.append(f'<line x1="{cx}" y1="{cy}" x2="{X(ax)}" y2="{Z(az)}" stroke="{col}" stroke-width="1.2" stroke-dasharray="6 4"/>')
    for (ax, az) in [(-ANCHOR_R, 0), (ANCHOR_R, 0)]:
        b.append(f'<circle cx="{X(ax)}" cy="{Z(az)}" r="6" fill="{RED}"/>')
    for az in (-ANCHOR_R, ANCHOR_R):
        b.append(f'<rect x="{cx - 7}" y="{Z(az) - 7}" width="14" height="14" fill="#4d7c0f" stroke="{GRN}"/>')
    b.append(t(X(-ANCHOR_R) + 2, cy - 14, "front", 9.5, RED, "middle"))
    b.append(t(X(ANCHOR_R) + 4, cy - 14, "back", 9.5, RED, "middle"))
    b.append(t(cx + 14, Z(-ANCHOR_R) + 4, "side post, eye at 4'6\"", 9.5, GRN))
    b.append(t(cx + 14, Z(ANCHOR_R) + 4, "side post, eye at 4'6\"", 9.5, GRN))
    # winch
    wx = WINCH[0]
    b.append(f'<rect x="{X(wx) - 7}" y="{cy + 14}" width="14" height="10" rx="2" fill="#334155" stroke="{AMB}"/>')
    b.append(f'<line x1="{X(wx)}" y1="{cy + 14}" x2="{cx}" y2="{cy + 2}" stroke="{AMB}" stroke-width="1.4"/>')
    b.append(t(X(wx), cy + 38, "winch", 9.5, AMB, "middle"))
    # tabernacle at centre
    b.append(f'<rect x="{cx - 5}" y="{cy - 12}" width="10" height="9" fill="#4d7c0f"/><rect x="{cx - 5}" y="{cy + 3}" width="10" height="9" fill="#4d7c0f"/>')
    b.append(f'<rect x="{cx - 5}" y="{cy - 3}" width="10" height="6" fill="{WOOD}"/>')
    b.append(t(cx, Z(ANCHOR_R + 5.4), f"anchors {ANCHOR_R:.0f} ft out, 4 directions 90° apart", 10, "#e2e8f0", "middle"))
    b.append(t(cx, Z(ANCHOR_R + 7.6), "side posts on the axis line = side guys never change length", 10, GRN, "middle"))

    # --- panel B: tabernacle, looking from the winch side
    bx, by = 560, 100
    b.append(t(bx, by, "B  Tabernacle, seen from the winch side", 12, "#f8fafc", weight="700"))
    gy = 470.0                  # grade
    VS = 30.0                   # px per ft vertically
    HS = 6.0                    # px per inch horizontally (exaggerated)
    mid = 760.0
    post_w, gap = 3.5 * HS, 3.0 * HS
    Yv = lambda ft: gy - ft * VS
    b.append(f'<rect x="{mid - 140}" y="{gy}" width="370" height="{POST_DOWN * VS + 8}" fill="url(#earth)" opacity="0.5"/>')
    b.append(f'<rect x="{mid - gap / 2 - post_w - 22}" y="{gy}" width="{2 * post_w + gap + 44}" height="{POST_DOWN * VS}" fill="#64748b" opacity="0.75"/>')
    b.append(f'<line x1="{mid - 140}" y1="{gy}" x2="{mid + 230}" y2="{gy}" stroke="#4ade80"/>')
    for sx in (mid - gap / 2 - post_w, mid + gap / 2):
        b.append(f'<rect x="{sx}" y="{Yv(POST_UP)}" width="{post_w}" height="{(POST_UP + POST_DOWN) * VS}" fill="#4d7c0f" stroke="#a3e635"/>')
    # mast between posts, running up out of the panel
    b.append(f'<rect x="{mid - gap / 2}" y="{Yv(7.6)}" width="{gap}" height="{7.6 * VS - 6}" fill="{WOOD}" stroke="{WOOD2}"/>')
    b.append(f'<line x1="{mid}" y1="{Yv(7.6)}" x2="{mid}" y2="{gy - 6}" stroke="{WOOD2}" stroke-width="1" stroke-dasharray="3 3"/>')
    # gravel pad under the butt
    b.append(f'<rect x="{mid - gap / 2 - 6}" y="{gy - 6}" width="{gap + 12}" height="6" fill="#cbd5e1"/>')
    # bolts
    for ft, col in ((PIVOT, "#f8fafc"), (LOCK, GRN)):
        yy = Yv(ft)
        b.append(f'<rect x="{mid - gap / 2 - post_w - 12}" y="{yy - 3}" width="{2 * post_w + gap + 24}" height="6" rx="2" fill="{col}"/>')
    tx = mid + gap / 2 + post_w + 22
    b.append(t(tx, Yv(PIVOT) + 4, "½ x 12 in pivot bolt, 4'6\"", 9.5, "#f8fafc"))
    b.append(t(tx, Yv(LOCK) + 4, "½ in lock pin, 1'0\"", 9.5, GRN))
    b.append(t(tx, Yv(POST_UP) + 4, "post tops 5'0\"", 9.5, "#a3e635"))
    b.append(t(tx, gy - 10, "butt sits on a paver", 9.5, "#cbd5e1"))
    b.append(t(tx, gy + 50, "concrete 3 ft", 9.5, SLT))
    b.append(t(tx, gy + 66, "post holes 12 in", 9.5, SLT))
    b.append(t(mid - gap / 2 - post_w - 26, Yv(6.6), "mast 3 in thick", 9.5, WOOD, "end"))
    b.append(t(mid - gap / 2 - post_w - 26, Yv(6.6) + 14, "fits the 3 in gap", 9.5, WOOD, "end"))
    b.append(t(mid - gap / 2 - post_w - 26, Yv(3.0), "4x4 PT posts", 9.5, "#a3e635", "end"))
    b.append(t(mid - gap / 2 - post_w - 26, Yv(3.0) + 14, "8 ft long", 9.5, "#a3e635", "end"))
    b.append(t(mid, gy + POST_DOWN * VS + 26, "widths exaggerated; heights to scale", 9, SLT, "middle"))

    # --- panel C: lamination / drilling layout
    ly = 640
    b.append(t(40, ly - 34, "C  Lamination and drilling layout (butt at left, measured from the butt)", 12, "#f8fafc", weight="700"))
    L0, PX = 60.0, 27.5
    XL = lambda ft: L0 + ft * PX
    for row, boards, lab in ((0, LAMA, "layer A"), (1, LAMB, "layer B")):
        yy = ly + row * 26
        b.append(t(L0 - 8, yy + 14, lab, 9, SLT, "end"))
        for a, z in boards:
            b.append(f'<rect x="{XL(a) + 1}" y="{yy}" width="{(z - a) * PX - 2}" height="20" rx="2" fill="{WOOD}" stroke="{WOOD2}"/>')
            b.append(t((XL(a) + XL(z)) / 2, yy + 14, f"2x4 x {z - a:.0f} ft", 9.5, "#1c1917", "middle", "700", 'class="nh"'))
    b.append(t(XL(28), ly + 26 + 14, "single above 24 ft", 9.5, SLT, "middle"))
    # joints
    b.append(f'<path d="M{XL(16) - 5},{ly - 4} L{XL(16) + 5},{ly - 4} L{XL(16)},{ly + 1} z" fill="{RED}"/>')
    b.append(t(XL(16), ly - 8, "splice A at 16 ft", 9, RED, "middle"))
    b.append(f'<path d="M{XL(8) - 5},{ly + 50} L{XL(8) + 5},{ly + 50} L{XL(8)},{ly + 45} z" fill="{RED}"/>')
    b.append(t(XL(8) + 30, ly + 64, "splice B at 8 ft", 9, RED, "start"))
    # marks
    marks = [(LOCK, "lock", GRN), (PIVOT, "pivot", "#f8fafc"), (PIVOT + GIN_AT, "gin pole", WOOD2),
             (MID_GUY, "mid guys", RED), (PIVOT + STAY_AT, "stay", VIO), (MAST - 0.5, "top eyes", CYA)]
    for i, (ft, name, col) in enumerate(marks):
        x = XL(ft)
        yb = ly + 84 + (i % 2) * 30
        b.append(f'<line x1="{x}" y1="{ly + 52}" x2="{x}" y2="{yb - 10}" stroke="{col}" stroke-width="1"/>')
        b.append(f'<circle cx="{x}" cy="{ly + 52}" r="3" fill="{col}"/>')
        ft_in = f"{int(ft)}'{round((ft - int(ft)) * 12)}\""
        b.append(t(x, yb, f"{name} {ft_in}", 9.5, col, "middle"))
    b.append(t(40, ly + 166, "Glue every face (PL Premium or Titebond III), 3 in exterior screws every 12 in alternating sides, "
               "and four ⅜ in carriage bolts across each splice.", 10, "#e2e8f0"))
    b.append(t(40, ly + 184, "Drill the pivot and lock holes through posts and mast together, with the mast clamped plumb in the "
               "posts, so the holes line up.", 10, "#e2e8f0"))
    return svg(W, H, "Tilt-up wooden mast: plan, tabernacle, cut list",
               "Four-way guys at 90° so two of them sit on the pivot axis; one person can raise it with the winch.",
               "\n".join(b))


# ---------------------------------------------------------------- 3: front + side views, details
def views():
    """Front view (from the winch) and side view (along the pivot axis) of the raised mast, plus details."""
    W, H = 1220, 1080
    VS = 24.0                      # px per ft, heights
    GY = 880.0
    Y = lambda ft: GY - ft * VS
    IN = 6.0                       # px per inch for member thickness (exaggerated ~3x)
    b = [HALO]
    PAD = "#cbd5e1"

    def lbl(x, y, s, col="#e2e8f0", anchor="start", size=9.5):
        b.append(t(x, y, s, size, col, anchor))

    def leader(x1, y1, x2, y2, col=SLT):
        b.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="0.8"/>')
        b.append(f'<circle cx="{x1}" cy="{y1}" r="1.8" fill="{col}"/>')

    # ================= FRONT VIEW (looking from the winch; pivot axis runs left-right)
    FX = 200.0
    b.append(t(FX, 84, "FRONT VIEW", 13, "#f8fafc", "middle", "700"))
    b.append(t(FX, 99, "from the winch side", 9.5, SLT, "middle"))
    lay = 1.5 * IN                 # one 2x4 layer, 1.5 in
    post = 3.5 * IN
    L, R = FX - lay, FX + lay      # mast edges (3 in)
    b.append(f'<rect x="{FX - 95}" y="{GY}" width="190" height="{POST_DOWN * VS}" fill="#64748b" opacity="0.7"/>')
    b.append(f'<line x1="{FX - 150}" y1="{GY}" x2="{FX + 150}" y2="{GY}" stroke="#4ade80"/>')
    for x0 in (L - post, R):
        b.append(f'<rect x="{x0}" y="{Y(POST_UP)}" width="{post}" height="{(POST_UP + POST_DOWN) * VS}" fill="#4d7c0f" stroke="#a3e635"/>')
    for (a, z) in LAMA:            # layer A on the left half, B on the right
        b.append(f'<rect x="{L}" y="{Y(z)}" width="{lay}" height="{(z - a) * VS}" fill="{WOOD}" stroke="{WOOD2}"/>')
    for (a, z) in LAMB:
        b.append(f'<rect x="{FX}" y="{Y(z)}" width="{lay}" height="{(z - a) * VS}" fill="#e7bf8a" stroke="{WOOD2}"/>')
    b.append(f'<rect x="{L - 4}" y="{GY - 5}" width="{2 * lay + 8}" height="5" fill="{PAD}"/>')  # paver
    for ft, col in ((PIVOT, "#f8fafc"), (LOCK, GRN)):
        b.append(f'<rect x="{L - post - 7}" y="{Y(ft) - 3}" width="{2 * (lay + post) + 14}" height="6" rx="2" fill="{col}"/>')
    gp = 3.5 * IN / 2.0
    b.append(f'<rect x="{L}" y="{Y(PIVOT + GIN_AT) - gp}" width="{2 * lay}" height="{gp}" fill="{WOOD2}" stroke="#78350f"/>')
    for x0 in (L - 4.5, R):
        b.append(f'<rect x="{x0}" y="{Y(PIVOT + GIN_AT + 2.0)}" width="4.5" height="{2.0 * VS}" fill="#a3a3a3"/>')
    for h in (MAST - 1.0, MID_GUY):
        for sgn in (-1, 1):
            x0 = L - 4 if sgn < 0 else R + 4
            b.append(f'<circle cx="{x0}" cy="{Y(h)}" r="3.5" fill="none" stroke="{GRN}" stroke-width="1.6"/>')
            b.append(f'<line x1="{x0}" y1="{Y(h)}" x2="{x0 + sgn * 90}" y2="{Y(h) + 70}" stroke="{GRN}" stroke-width="1.1" stroke-dasharray="5 3"/>')
    lbl(R + 98, Y(MAST - 1.0) + 74, "side guys to the side posts", GRN)
    ll = FX - 60
    for ft, text in [(MAST - 5, "top 8 ft: layer A only"), (20, "layer A | layer B"), (12, "2 x 1.5 in = 3 in")]:
        leader(L - 1, Y(ft), ll, Y(ft), WOOD)
        lbl(ll - 4, Y(ft) + 3.5, text, WOOD, "end")
    leader(R - 2, Y(LAMB[0][1]), R + 36, Y(LAMB[0][1]), RED)
    lbl(R + 40, Y(LAMB[0][1]) + 3.5, "B splice 8 ft", RED)
    leader(L + 2, Y(LAMA[0][1]), R + 36, Y(LAMA[0][1]), RED)
    lbl(R + 40, Y(LAMA[0][1]) + 3.5, "A splice 16 ft", RED)
    leader(R + 4, Y(PIVOT + GIN_AT + 1.0), R + 40, Y(6.9), "#a3a3a3")
    lbl(R + 44, Y(6.9) + 3.5, "¾ in ply gussets", "#a3a3a3")
    leader(R - 4, Y(PIVOT + GIN_AT) - 3, R + 40, Y(PIVOT + GIN_AT) + 10, WOOD2)
    lbl(R + 44, Y(PIVOT + GIN_AT) + 13, "gin pole, end-on", WOOD2)
    lbl(R + post + 12, Y(PIVOT) + 3.5, "pivot 4'6\"")
    lbl(R + post + 12, Y(LOCK) + 3.5, "lock 1'0\"", GRN)
    lbl(L - post - 12, Y(POST_UP - 1.5), "4x4 post", "#a3e635", "end")
    lbl(L - post - 12, Y(POST_UP - 1.5) + 13, "3 in gap", "#a3e635", "end")
    lbl(FX, GY + POST_DOWN * VS + 18, "concrete 3 ft; butt on a paver", SLT, "middle")

    # ================= SIDE VIEW (looking along the pivot axis; winch to the left, tree to the right)
    SX = 720.0
    b.append(t(SX - 130, 84, "SIDE VIEW", 13, "#f8fafc", "middle", "700"))
    b.append(t(SX - 130, 99, "winch side left, tree side right", 9.5, SLT, "middle"))
    face = 3.5 * IN / 2.0
    ML, MR = SX - face, SX + face
    b.append(f'<rect x="{SX - 110}" y="{GY}" width="220" height="{POST_DOWN * VS}" fill="#64748b" opacity="0.7"/>')
    b.append(f'<line x1="{SX - 330}" y1="{GY}" x2="{SX + 160}" y2="{GY}" stroke="#4ade80"/>')
    b.append(f'<rect x="{ML}" y="{Y(MAST)}" width="{2 * face}" height="{MAST * VS}" fill="#e7bf8a" stroke="{WOOD2}"/>')
    for j, dash in ((LAMB[-1][1], ""), (LAMB[0][1], ""), (LAMA[0][1], ' stroke-dasharray="3 2"')):
        b.append(f'<line x1="{ML}" y1="{Y(j)}" x2="{MR}" y2="{Y(j)}" stroke="{WOOD2}" stroke-width="1.2"{dash}/>')
    b.append(f'<rect x="{ML - 3}" y="{Y(MAST) - 4}" width="{2 * face + 6}" height="5" fill="#94a3b8"/>')
    for j in (LAMB[0][1], LAMA[0][1]):
        for d in (-1.5, -0.5, 0.5, 1.5):
            b.append(f'<circle cx="{SX}" cy="{Y(j + d)}" r="2.6" fill="#f8fafc" stroke="#0f172a" stroke-width="0.6"/>')
    b.append(f'<rect x="{ML - 1}" y="{Y(POST_UP)}" width="{2 * face + 2}" height="{(POST_UP + POST_DOWN) * VS}" fill="#4d7c0f" stroke="#a3e635"/>')
    b.append(f'<circle cx="{SX}" cy="{Y(PIVOT)}" r="5" fill="#f8fafc" stroke="#0f172a"/>')
    b.append(f'<circle cx="{SX}" cy="{Y(LOCK)}" r="4" fill="{GRN}" stroke="#0f172a"/>')
    gy0 = Y(PIVOT + GIN_AT)
    gtip = ML - GIN_LEN * VS
    b.append(f'<polygon points="{ML},{gy0 - 2 * gp} {ML},{Y(PIVOT + GIN_AT + 2.0)} {ML - 2.0 * VS},{gy0 - 2 * gp}" fill="#a3a3a3" opacity="0.85"/>')
    b.append(f'<rect x="{gtip}" y="{gy0 - 2 * gp}" width="{GIN_LEN * VS}" height="{2 * gp}" fill="{WOOD2}" stroke="#78350f"/>')
    b.append(f'<circle cx="{gtip}" cy="{gy0 - gp}" r="4" fill="none" stroke="{AMB}" stroke-width="1.6"/>')
    st_y = Y(PIVOT + STAY_AT)
    b.append(f'<line x1="{gtip}" y1="{gy0 - gp}" x2="{ML - 3}" y2="{st_y}" stroke="{VIO}" stroke-width="1.8"/>')
    b.append(f'<circle cx="{ML - 3}" cy="{st_y}" r="3.5" fill="none" stroke="{VIO}" stroke-width="1.6"/>')
    b.append(f'<line x1="{gtip}" y1="{gy0 - gp}" x2="{gtip - 70}" y2="{gy0 + 30}" stroke="{AMB}" stroke-width="1.8"/>')
    lbl(gtip - 74, gy0 + 44, "winch line, to the", AMB, "middle")
    lbl(gtip - 74, gy0 + 57, "winch 18 ft out", AMB, "middle")
    for h in (MAST - 1.0, MID_GUY):
        for sgn, x0 in ((-1, ML - 4), (1, MR + 4)):
            b.append(f'<circle cx="{x0}" cy="{Y(h)}" r="3.5" fill="none" stroke="{RED}" stroke-width="1.6"/>')
            b.append(f'<line x1="{x0}" y1="{Y(h)}" x2="{x0 + sgn * 80}" y2="{Y(h) + 70}" stroke="{RED}" stroke-width="1.1" stroke-dasharray="5 3"/>')
    py = Y(MAST - 0.6)
    b.append(f'<circle cx="{MR + 9}" cy="{py}" r="6" fill="#0f172a" stroke="{CYA}" stroke-width="1.6"/>')
    cl = Y(7.0)
    for dx in (4, 14):
        b.append(f'<line x1="{MR + dx}" y1="{py}" x2="{MR + dx}" y2="{cl}" stroke="{CYA}" stroke-width="1"/>')
    b.append(f'<rect x="{MR}" y="{cl - 3}" width="18" height="6" rx="2" fill="{CYA}"/>')
    b.append(f'<path d="M{MR + 15},{py} Q{SX + 150},{py - 12} {SX + 300},{py - 40}" fill="none" stroke="{CYA}" stroke-width="1.6" class="rf"/>')
    b.append(f'<line x1="{MR + 24}" y1="{py + 10}" x2="{MR + 24}" y2="{Y(PIVOT + 2.5)}" stroke="#334155" stroke-width="3" stroke-dasharray="14 4"/>')
    b.append(f'<path d="M{MR + 24},{Y(PIVOT + 2.5)} C{MR + 80},{Y(PIVOT + 1.5)} {MR + 80},{Y(0.6)} {MR + 30},{GY}" fill="none" stroke="#334155" stroke-width="3"/>')
    rx = MR + 34
    for ft, text, col in [(MAST - 0.6, "pulley, endless-loop halyard", CYA), (MAST - 2.2, "guy eyes at 31 ft", RED),
                          (PIVOT + STAY_AT, "stay eye 22'6\"", VIO), (19.0, "coax taped every 3 ft", "#94a3b8"),
                          (MID_GUY, "guy eyes at 16 ft", RED), (LAMA[0][1] - 1.9, "4 x ⅜ in bolts per splice", "#f8fafc"),
                          (7.0, "halyard cleat 7 ft", CYA), (PIVOT + 0.9, "slack loop at the hinge", "#94a3b8")]:
        lbl(rx + 60, Y(ft) + 3.5, text, col)
    lbl(gtip + 4, gy0 + 14, f"gin pole: doubled 2x4, {GIN_LEN:.0f} ft", WOOD2)
    lbl(ML - 2.0 * VS - 6, Y(PIVOT + GIN_AT + 1.4), "gussets", "#a3a3a3", "end")
    lbl((gtip + ML) / 2 - 40, (gy0 + st_y) / 2 - 12, "stay rope", VIO, "end")
    lbl(SX + 300, py - 48, "wire to the tree", CYA, "end")

    # ================= details (right column)
    DX = 1050.0

    def box(y0, h, title):
        b.append(f'<rect x="{DX - 20}" y="{y0}" width="180" height="{h}" rx="8" fill="#0b1220" stroke="#334155"/>')
        b.append(t(DX - 8, y0 + 16, title, 10, "#f8fafc", weight="700"))
    y0 = 140
    box(y0, 190, "Top detail")
    tx0, ty0 = DX + 30, y0 + 40
    b.append(f'<rect x="{tx0}" y="{ty0}" width="28" height="100" fill="{WOOD}" stroke="{WOOD2}"/>')
    b.append(f'<rect x="{tx0 - 4}" y="{ty0 - 6}" width="36" height="6" fill="#94a3b8"/>')
    b.append(f'<circle cx="{tx0 + 40}" cy="{ty0 + 16}" r="8" fill="#0f172a" stroke="{CYA}" stroke-width="1.6"/>')
    b.append(f'<line x1="{tx0 + 28}" y1="{ty0 + 16}" x2="{tx0 + 33}" y2="{ty0 + 16}" stroke="{CYA}" stroke-width="2"/>')
    for yy, col in ((ty0 + 46, RED), (ty0 + 62, GRN)):
        b.append(f'<line x1="{tx0 - 8}" y1="{yy}" x2="{tx0 + 36}" y2="{yy}" stroke="#f8fafc" stroke-width="2"/>')
        b.append(f'<circle cx="{tx0 - 12}" cy="{yy}" r="4" fill="none" stroke="{col}" stroke-width="1.6"/>')
    lbl(tx0 + 52, ty0 - 2, "cap", "#94a3b8")
    lbl(tx0 + 52, ty0 + 20, "pulley", CYA)
    lbl(tx0 + 52, ty0 + 50, "eye: F/B", RED)
    lbl(tx0 + 52, ty0 + 66, "eye: sides", GRN)
    lbl(DX - 8, y0 + 154, "two ⅜ in eye bolts at 90°,", "#e2e8f0")
    lbl(DX - 8, y0 + 168, "3 in apart, fender washers;", SLT)
    lbl(DX - 8, y0 + 182, "spare halyard beside it", SLT)
    y0 = 350
    box(y0, 190, "Gin-pole joint")
    jx, jy = DX + 96, y0 + 40
    b.append(f'<rect x="{jx}" y="{jy}" width="22" height="100" fill="#e7bf8a" stroke="{WOOD2}"/>')
    b.append(f'<rect x="{jx - 96}" y="{jy + 88}" width="96" height="22" fill="{WOOD2}" stroke="#78350f"/>')
    b.append(f'<polygon points="{jx},{jy + 88} {jx},{jy + 8} {jx - 80},{jy + 88}" fill="#a3a3a3" opacity="0.85"/>')
    for (px, py2) in ((jx + 11, jy + 30), (jx + 11, jy + 60), (jx - 30, jy + 99), (jx - 60, jy + 99), (jx - 25, jy + 70)):
        b.append(f'<circle cx="{px}" cy="{py2}" r="2.6" fill="#f8fafc" stroke="#0f172a" stroke-width="0.6"/>')
    b.append(t(jx - 34, jy + 56, "gusset", 9, "#1c1917", "middle", "700", 'class="nh"'))
    lbl(DX - 8, y0 + 172, "2 ft ply, both sides,", "#e2e8f0")
    lbl(DX - 8, y0 + 186, "glued + ⅜ in bolts", SLT)
    y0 = 560
    box(y0, 150, "Section through the mast")
    s = 9.0
    sx, sy = DX + 4, y0 + 34
    b.append(f'<rect x="{sx}" y="{sy}" width="{1.5 * s}" height="{3.5 * s}" fill="{WOOD}" stroke="{WOOD2}"/>')
    b.append(f'<rect x="{sx + 1.5 * s}" y="{sy}" width="{1.5 * s}" height="{3.5 * s}" fill="#e7bf8a" stroke="{WOOD2}"/>')
    b.append(f'<line x1="{sx + 1.5 * s}" y1="{sy}" x2="{sx + 1.5 * s}" y2="{sy + 3.5 * s}" stroke="{AMB}" stroke-width="1.6"/>')
    b.append(f'<line x1="{sx - 4}" y1="{sy + 1.0 * s}" x2="{sx + 2.4 * s}" y2="{sy + 1.0 * s}" stroke="#f8fafc" stroke-width="1.4"/>')
    b.append(f'<line x1="{sx + 3 * s + 4}" y1="{sy + 2.5 * s}" x2="{sx + 0.6 * s}" y2="{sy + 2.5 * s}" stroke="#f8fafc" stroke-width="1.4"/>')
    lbl(sx + 3 * s + 14, sy + 8, "glue line", AMB)
    lbl(sx + 3 * s + 14, sy + 22, "3 in screws,", "#f8fafc")
    lbl(sx + 3 * s + 14, sy + 35, "alternate sides", "#f8fafc")
    lbl(DX - 8, y0 + 100, "3 x 3.5 in: A + B glued", "#e2e8f0")
    lbl(DX - 8, y0 + 116, "PL Premium / Titebond III", SLT)
    lbl(DX - 8, y0 + 132, "screws every 12 in", SLT)

    ny = 985
    for i, s2 in enumerate([
        "Heights to scale (1 grid square ≈ 1.7 ft); member thickness drawn about 3x so the bolts and layers show.",
        "Front view: the two layers side by side between the posts; the pivot bolt goes through post, both layers, post.",
        "Side view: the near post hides the mast below 5 ft; the coax has a slack loop so the mast tilts without pulling it.",
    ]):
        b.append(t(40, ny + i * 18, s2, 10, "#cbd5e1"))
    return svg(W, H, "Tilt-up wooden mast: front and side views",
               "Raised and locked. Side guys show in the front view, front/back guys in the side view.",
               "\n".join(b))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in [("mast-elevation", elevation), ("mast-plan", plan), ("mast-views", views)]:
        (OUT / f"{name}.svg").write_text(fn())
        print("wrote", OUT / f"{name}.svg")
