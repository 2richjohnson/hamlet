# Station: Tilt-Up Wooden Mast (draft)

A 32 ft mast built from 2x4s that one person can raise and lower with a hand winch. It's for wire
antennas: the Bullet end-fed, an EFHW, or the apex of a dipole. It isn't meant for a beam or a rotator.

!!! warning "Draft, not engineered"
    The dimensions and loads below are worked out from simple geometry, not a stamped design. The numbers
    come from `tools/gen_mast_diagrams.py`: change a constant there and both diagrams redraw. For the
    first raise, have a helper watching the side guys, and keep everyone out of the fall zone.

## Side view: how it goes up

<object data="../assets/diagrams/mast-elevation.svg" type="image/svg+xml" class="rf-diagram" style="aspect-ratio:1000/930"></object>

[Open full size](assets/diagrams/mast-elevation.svg){ target=_blank }

The mast pivots on a bolt between two posts, 4'6" off the ground. A 10 ft **gin pole** is fixed at
90° to the mast. A **stay** rope holds that angle, and a **winch line** runs from the gin-pole tip to
a brake winch 18 ft away. Cranking pulls the gin-pole tip down toward the winch, and the mast swings up.

| Mast angle | Winch pull (estimate) |
|---|---|
| 0° (lying on the crutch) | about 110 lb |
| 30° | about 75 lb |
| 60° | about 40 lb |
| 90° (vertical) | 0 |

These figures assume about 77 lb of mast with its balance point 10'8" above the pivot. The 4'6" of
butt below the pivot works as a small counterweight. A 1,000 lb brake winch loafs at these loads.

## Front and side views

<object data="../assets/diagrams/mast-views.svg" type="image/svg+xml" class="rf-diagram" style="aspect-ratio:1220/1080"></object>

[Open full size](assets/diagrams/mast-views.svg){ target=_blank }

**Front view**, from the winch: the two glued layers sit side by side in the 3 in gap between the posts, and the
pivot bolt runs through post, layer A, layer B and post. Above 24 ft only layer A continues. The side guys show here.
**Side view**, along the pivot axis: the gin pole sticks out toward the winch, with gussets, the stay up to 22'6"
and the winch line down to the winch. The halyard pulley and the coax are on the tree side. The front and back guys
show here.

## Plan, tabernacle, cut layout

<object data="../assets/diagrams/mast-plan.svg" type="image/svg+xml" class="rf-diagram" style="aspect-ratio:1000/860"></object>

[Open full size](assets/diagrams/mast-plan.svg){ target=_blank }

**Why four guys, not three:** with guys at 90°, two of them sit exactly on the pivot-bolt axis. Their
anchors are short posts with an eye at pivot height (4'6"). Every point on the mast stays the same
distance from those eyes as the mast swings, so the side guys stay at the same tension all the way up
and down. The mast can't fall sideways mid-lift, and that's what makes it a one-person job.

!!! note "Side anchors at ground level instead?"
    That works too, but the side guys go slack during the lift. At ground level the top side guy is
    3.3 ft longer at vertical than when lowered, so it only gets tight at the very end. The posts are
    worth the extra concrete.

## Design numbers

| Item | Value |
|---|---|
| Mast | 32 ft. Doubled 2x4 (3 x 3.5 in) from the butt to 24 ft, single 2x4 for the top 8 ft |
| Splices | Layer A joint at 16 ft, layer B joint at 8 ft (staggered 8 ft) |
| Pivot / lock | ½ x 12 in galvanized bolt at 4'6"; ½ in pin at 1'0" |
| Tabernacle | Two 4x4 x 8 ft PT posts, 5 ft above grade, 3 ft in concrete, 3 in gap |
| Gin pole | Doubled 2x4 x 10 ft, butt 1'6" above the pivot (6 ft from the mast butt), plywood gussets |
| Stay | Gin-pole tip to the mast at 22'6" from the butt (about 19 ft of rope) |
| Winch | Hand **brake** winch, drum about 2 ft up a post, 18 ft out on the winch side |
| Guys | 32 ft and 16 ft levels, 4 directions, anchors 22 ft out |
| Crutch | X-frame 18 ft out on the lay-down side; holds the mast level at 4'6" |
| Top | Pulley with an endless-loop halyard, plus a spare halyard |

Guy rope lengths, before the 3–4 ft per guy you'll want for knots:

| Guy | Length |
|---|---|
| Front/back, top | 38.8 ft |
| Front/back, mid | 27.2 ft |
| Side, top (to a 4'6" eye) | 35.2 ft |
| Side, mid | 24.8 ft |

## Shopping list (rough)

Prices are rough, so check locally. The total is roughly **$450–600**, mostly the winch (about $160–240),
posts, concrete and rope. That's well above the $200–250 I guessed in chat before working it out.

- **Lumber:** 2x4 x 16 ft x 3 and 2x4 x 8 ft x 1, straight kiln-dried Douglas fir (the mast); 2x4 x 10 ft x 2
  (gin pole); 2x4 x 8 ft x 3 (crutch); ¾ in exterior plywood, half a sheet (gussets).
- **Posts:** 4x4 x 8 ft PT ground-contact x 4 (two tabernacle, two side anchors); one more 4x4 for the winch post.
- **Concrete:** about 14 bags of 80 lb (12 in holes for the tabernacle, 10 in for the others, all 3 ft deep).
- **Ground anchors:** 2 screw-in earth anchors (front and back).
- **Hardware:** a ½ x 12 in hex bolt, nylock nut and fender washers (pivot); a ½ in pin with a hitch clip (lock);
  8 ⅜ x 5 in carriage bolts (splices); about 7 ⅜ in eye bolts (top x2, mid, stay point, gin tip, side posts);
  3 in exterior screws; 2 tubes of PL Premium; exterior primer and paint.
- **Rope:** 300 ft ¼ in UV-stabilized polyester double-braid (guys); 75 ft of 3/16–¼ in (halyard loop);
  25 ft ⅜ in (stay). The winch needs at least 25 ft of strap or rope.
- **Winch:** a hand **brake** winch, 1,000–1,500 lb, with no minimum-load requirement (see below).
- **Pulley:** a marine block sized for the halyard.

## The winch

Use a **brake winch**, not a ratchet trailer winch. A brake winch holds the load wherever you stop cranking, both
going up and coming down. With a ratchet winch you release the pawl and hold the handle on the way down, and it can
spin back hard.

!!! warning "Pick one with no minimum load"
    Dutton-Lainson's DLB brake winches (DLB1200A, about $95–200) say they need a **50 lb minimum load** for the brake
    to work. This mast pulls about 110 lb at the start but under 50 lb from about 60° to vertical, and that's
    exactly where lowering begins. Fulton's **K-series** brake winches say they need no minimum line load.

| Winch | Rating | Rough price (Dec 2026) | Notes |
|---|---|---|---|
| **Fulton K-series 143006** | 1,000 lb, 4:1 | about $160 | Covered gears. Plenty for this mast |
| **Fulton K-series 143100 / 143101** | 1,500 lb, 5.1:1 | about $225–275 | Headroom for a beam on top |
| Dutton-Lainson DLB1200A | 1,200 lb, 5.4:1 | about $95–200 | 50 lb minimum load: only if you keep tension on it |

Where to get them: trailer and boat-lift suppliers online (etrailer.com, TowUniverse, TrailerJacks, Amazon), marine
dealers, and sometimes farm stores (Tractor Supply, Northern Tool; stock comes and goes). Fulton K-series winches come
**without** a strap or rope: buy about 35 ft of 2 in polyester winch strap, or ¼ in rope, sized to the drum. Bolt the
winch to the winch post with ⅜ in carriage bolts, at about 2 ft up.

## Build order

1. **Glue up the mast** flat on sawhorses: lay layer A, glue, lay layer B with its joints staggered, screw every
   12 in alternating sides, and put four carriage bolts across each splice. Let it cure, then prime and paint it.
   Seal the end grain.
2. **Set the posts:** tabernacle posts plumb with a 3 in spacer between them; side-anchor posts exactly on the
   pivot-axis line, 22 ft out each way; winch post 18 ft out on the winch side. Let the concrete cure for a few days.
3. **Drill the pivot and lock holes** with the mast stood in the posts and clamped plumb (a helper and a
   ladder, this once). Drill through post, mast and post together so the holes line up.
4. **Fit the gin pole** with gussets on both faces, plus eye bolts at its tip, at the stay point and at the top.
5. **Set the crutch** and lay the mast down on it. Pre-measure the back guys at their *vertical* length and mark
   them, so they stop the mast exactly at plumb.

## Raising (one person)

1. Mast on the crutch, lock pin out. Attach the halyard with the antenna slack, and all the guys. Side guys go
   to the side-post eyes at their marked length; back guys go to the back anchor at their marked length; front
   guys stay loose.
2. Crank the winch. The gin pole goes from upright to pointing at the winch as the mast comes up. The pull
   is largest at the start and drops all the way up.
3. At vertical the back guys go taut and stop the mast. Put the lock pin in, then tie off and tension the front guys.
4. Back the winch off to slack, and raise the antenna on the halyard.

## Lowering

1. Lower the antenna on the halyard (or leave it slack). Take up the winch until it's snug.
2. Untie the front guys. They'd stop the mast going down. Pull the lock pin.
3. Give the mast a push toward the crutch side, then crank the winch out so it comes down under control.

## Where it goes for the Bullet

Put the mast at the **feed end** (near the house), so the 9:1 transformer goes up to 25–30 ft instead of
sitting on the roof, and let the wire run down to the tree. Lay the mast down toward the tree (under the
wire), and put the front guy opposite the antenna's pull, so that guy carries the wire tension.

## Safety

- Keep the mast its full height plus 10 ft away from power lines and the service drop, in every direction it can fall.
- Don't raise or lower in wind. Nobody stands beside the mast in line with the side guys (the fall zone), or under it.
- Look over the bolts, rope chafe and rot every season. Polyester rope lasts years in the sun; nylon stretches and
  doesn't. Bring it down before a hurricane.

## A lighter alternative

A 16 ft fixed wooden post with a 33 ft telescoping fiberglass pole clamped to it reaches about 40 ft. It's half the
work, it's lighter, and it goes up and down by hand in minutes. The tip bends under wire tension, so put the halyard
partway down. It suits a single wire well.

## Open questions

- [ ] Option A (this page) or the fiberglass alternative?
- [ ] Mast location: feed end near the house, with a clear fall zone and away from the service drop?
- [ ] Ground: soil or rock for 3 ft holes and the screw anchors?
