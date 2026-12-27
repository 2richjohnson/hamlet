# Station: Tilt-Up Mast, Wood or Pipe (draft)

A 30–32 ft mast that one person can raise and lower, for wire antennas: the Bullet end-fed, an EFHW, or the
apex of a dipole. There are two versions with the same geometry:

- **Option A: laminated 2x4s** (this part of the page): 32 ft, about 77 lb, raised with a brake winch.
- **[Option A2: chain-link top rail](#option-a2-chain-link-pipe-mast)**: 30'6", about 37 lb, with a fourth rail as
  the gin pole and a small brake winch (or a 4:1 rope tackle). It's cheaper, lighter and quicker to build.

!!! warning "Draft, not engineered"
    The dimensions and loads below are worked out from simple geometry, not a stamped design. The numbers
    come from `tools/gen_mast_diagrams.py` (wood) and `tools/gen_pipe_mast_diagrams.py` (pipe): change a constant
    there and the diagrams redraw. For the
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

## Option A2: chain-link pipe mast

The same tilt-up idea built from three chain-link **top rails** (10'6" each, joined at their swaged ends) on a
single fence **terminal post**, with a **fourth rail as the gin pole**, held across the mast in a chain-link
**boulevard clamp**. It's half the weight of the wooden mast, so the pulls are small: a 1,000 lb brake winch is
loafing, and a 4:1 rope tackle works too. You told me 20 ft is doable by hand and 30 ft isn't: the hinge, the side
guys and the gin pole are what make 30 ft a one-person job.

### Side view: how it goes up

<object data="../assets/diagrams/pipe-elevation.svg" type="image/svg+xml" class="rf-diagram" style="aspect-ratio:1000/880"></object>

[Open full size](assets/diagrams/pipe-elevation.svg){ target=_blank }

| Mast angle | Winch line | With a 4:1 tackle instead (in your hand) |
|---|---|---|
| 0° (on the crutch) | about 69 lb | about 22 lb |
| 30° | about 44 lb | about 14 lb |
| 60° | about 20 lb | about 6 lb |
| 90° | 0 (the gin pole's weight leans the mast onto the back guys) | 0 |

These assume 1⅝ in 16-gauge rail (about 1.1 lb/ft): about 37 lb of mast with the top hardware, plus the 11 lb gin
pole. The 10 ft gin pole pulls less than the 8 ft wooden one would. The 1⅜ in 17-gauge rail
is lighter (about 0.8 lb/ft) and also works, but it's floppier: bolt the joints well, and keep the guys at two levels.

### Front and side views

<object data="../assets/diagrams/pipe-views.svg" type="image/svg+xml" class="rf-diagram" style="aspect-ratio:1220/1040"></object>

[Open full size](assets/diagrams/pipe-views.svg){ target=_blank }

### Details

<object data="../assets/diagrams/pipe-details.svg" type="image/svg+xml" class="rf-diagram" style="aspect-ratio:1000/900"></object>

[Open full size](assets/diagrams/pipe-details.svg){ target=_blank }

### Design numbers (pipe)

| Item | Value |
|---|---|
| Mast | Three 10'6" top rails, 6 in swaged overlaps: **30'6"**. Joints at 10 ft and 20 ft |
| Joints | Swaged end **up** (water sheds), a ¼ x 2½ in bolt 3 in from the end, plus a #12 self-drilling screw at 90° |
| Post | 2⅜ in chain-link terminal post, 7 ft: 4 ft up, 3 ft in a 10 in concrete hole, dome cap |
| Pivot / lock | ½ x 5 in bolt at 3'8" through post, ¼ in washer spacer and mast (nylock, snug, not tight); ½ in pin with a hitch clip at 1'0" |
| Gin pole | A 4th top rail cut to 10 ft, crossing the mast at 5'2" in a 1⅝ x 1⅝ in **boulevard clamp**, on the side **away from the post**. A #12 self-drilling screw through each clamp half into its pipe; cap on the end |
| Stay | Gin-pole tip to the mast at 23'8" (about 21 ft of rope). Higher than on the wooden mast: pipe bends more lying flat |
| Winch | Brake winch (Fulton K-series 1,000 lb, no minimum load) on a 4x4 post, 3 ft in concrete, drum 2 ft up, 15 ft out on the winch side; 25–35 ft of 2 in strap |
| Or a tackle | 4:1: two double blocks, one with a becket and cam cleat (a sailboat boom-vang set), 100 ft of 5/16 in line, to a ground anchor 15 ft out |
| Guys | 15 ft and the top, 4 directions, anchors 20 ft out. Snug (20–30 lb), not bar-tight |
| Side anchors | 6 ft steel T-posts driven 2 ft, **exactly on the pivot-bolt line**, guy tied at 3'8" |
| Crutch | 16 ft out on the tree side, top at 3'8" |
| Top | Pipe cap; pulley on a ⅜ in eye bolt; two ⅜ in eye bolts at 90°, 3 in apart, for the guys (or clamp-on brace bands, no drilling) |

Guy lengths before knots: front/back 36.5 ft (top) and 25 ft (15 ft level); sides 33.5 ft and 23 ft.

### Shopping list (pipe, rough)

The total is roughly **$250–350** with the tackle, or **$350–450** with the brake winch.

- 3 chain-link top rails, 1⅝ in x 10'6" (16 ga if you can find it; 1⅜ in works)
- 1 terminal post, 2⅜ in x 7 ft, a dome cap, and 2–3 bags of 80 lb concrete
- Hardware: a ½ x 5 in bolt with nylock and washers; a ½ in pin with a hitch clip; two ¼ x 2½ in bolts with nylocks;
  #12 self-drilling screws; two 1⅝ in U-bolts; about 5 ⅜ in eye bolts; cold-galvanizing paint for the drill holes
- Gin pole: a 4th top rail, a 1⅝ x 1⅝ in boulevard clamp (check the size at the fence supply), and a rail cap
- Either a Fulton K-series 1,000 lb brake winch (about $160), a 4x4 x 6 ft post and 2 bags of concrete for it,
  and 25–35 ft of 2 in strap; or a 4:1 tackle with a cam cleat (about $40–80) and 100 ft of 5/16 in line
- 2 steel T-posts (6 ft), 2 screw-in ground anchors (front, back), plus a third if you use the tackle
- About 250 ft of ¼ in UV-stabilized polyester rope for the guys; a 3 in pulley and 75 ft for the halyard loop
- A crutch: two 2x4s in an X
- Ground rod and clamp for the post (see below)

### Building and raising

1. **Set the post** plumb in concrete. Drill the ½ in pivot and lock holes later, through the post and the mast
   together, with the mast clamped plumb beside it on the ¼ in washer.
2. **Assemble the rails** on the ground, swaged ends up. Drill and bolt each joint, add the screw at 90°, and
   paint the holes.
3. **Fit the top:** cap, pulley eye, two guy eyes. Fit the mid guy eyes at 15 ft. Clamp the gin pole across the mast
   at 5'2", on the side away from the post, square to the mast, and put the two screws through the clamp.
4. **Drive the side T-posts** 20 ft out each way, sighting along the pivot bolt so they sit exactly on its line.
   Set the front and back anchors, and the winch post (or the tackle anchor) 15 ft out on the winch side.
5. **Raise:** mast on the crutch, lock pin out. Side guys tied at their marked length to the T-posts at 3'8".
   Back guys at their marked vertical length. Front guys loose. Crank the winch (or pull the tackle). The brake
   holds whenever you let go. At vertical the back guys stop it: lock pin in, tie the front guys, and slack the winch
   a little.
6. **Lower:** take up the winch until snug, untie the front guys, pull the lock pin. The gin pole's weight holds the
   mast against the back guys, so give it a push (or a tug on a back guy) toward the crutch, then crank out.

!!! warning "The gin pole is at head height"
    With the mast up, the gin pole sticks out 10 ft toward the winch at about 5 ft. Put a bright cap or a tennis
    ball on the end, and keep mowers and visitors clear. It has to stay on: you need it to lower the mast.

!!! warning "Steel mast: ground it, and check the tuning"
    Drive a ground rod beside the post, clamp it to the post, and bond it to your station and house ground (NEC
    810). A steel mast right beside the 9:1 transformer can also couple to the end-fed's counterpoise and shift the
    tuning a little: check with the analyzer after the first raise.

**Limits:** a 2 m vertical is fine. A beam on a rotator isn't, on top rail: use the wooden mast, or a top section
of 1¼ in Schedule 40 galvanized pipe (1.66 in OD) with its own guy level.

## A lighter alternative

A 16 ft fixed wooden post with a 33 ft telescoping fiberglass pole clamped to it reaches about 40 ft. It's half the
work, it's lighter, and it goes up and down by hand in minutes. The tip bends under wire tension, so put the halyard
partway down. It suits a single wire well.

## Open questions

- [ ] Option A (wood), Option A2 (chain-link pipe), or the fiberglass alternative?
- [ ] Mast location: feed end near the house, with a clear fall zone and away from the service drop?
- [ ] Ground: soil or rock for 3 ft holes and the screw anchors?
