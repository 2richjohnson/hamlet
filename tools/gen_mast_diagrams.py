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


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in [("mast-elevation", elevation), ("mast-plan", plan)]:
        (OUT / f"{name}.svg").write_text(fn())
        print("wrote", OUT / f"{name}.svg")
