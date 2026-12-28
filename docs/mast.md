# Station: Tilt-Up Mast, Wood, Pipe or Aluminum (draft)

A 30–32 ft mast that one person can raise and lower, for wire antennas: the Bullet end-fed, an EFHW, or the
apex of a dipole. There are two versions with the same geometry:

- **Option A: laminated 2x4s** (this part of the page): 32 ft, about 77 lb, raised with a brake winch.
- **[Option A2: chain-link top rail](#option-a2-chain-link-pipe-mast)**: 30'6", about 37 lb, with a fourth rail as
  the gin pole and a small brake winch (or a 4:1 rope tackle). It's cheaper, lighter and quicker to build.
- **[Option A3: aluminum tube, telescoping](#option-a3-aluminum-tube-with-a-telescoping-top)**: a one-piece 30 ft,
  4 in tube that tilts up the same way, with a 3 in tube inside it hoisted to **47 ft** once it's up.

!!! warning "Draft, not engineered"
    The dimensions and loads below are worked out from simple geometry, not a stamped design. The numbers
    come from `tools/gen_mast_diagrams.py` (wood), `tools/gen_pipe_mast_diagrams.py` (pipe) and
    `tools/gen_alu_mast_diagrams.py` (aluminum): change a constant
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

## Option A3: aluminum tube with a telescoping top

A one-piece **30 ft, 4 in aluminum tube** tilts up on a 4x6 post, with the same hinge, gin pole, brake winch and
side-guy trick as the other options. A **20 ft, 3 in irrigation tube** rides inside it on a stop bolt. Once the 4 in
is up, pinned and guyed, you hoist the 3 in by hand to **47 ft**, with 3 ft of overlap. The telescoping idea comes from
[WB4APR's irrigation-pipe mast](https://www.aprs.org/Antenna-Ipipe.html): 4/3/2 in tubes, PVC sleeves, 55 ft, 35 lb.

!!! warning "Measure your tube's wall first"
    These numbers assume a **0.050 in wall** on the 4 in (about 22 lb for 30 ft). Weigh it, or caliper the end:
    about 25 lb means 0.058 in, 31 lb or more means 0.072 in or heavier. A thicker wall is stronger but raises the
    winch pull about 15%. Check it's straight, with no creases or deep dents, especially in the middle third.

### Side view: how it goes up

<object data="../assets/diagrams/alu-elevation.svg" type="image/svg+xml" class="rf-diagram" style="aspect-ratio:1000/1040"></object>

[Open full size](assets/diagrams/alu-elevation.svg){ target=_blank }

| Mast angle | Winch line (3 in retracted inside) |
|---|---|
| 0° (on the crutch) | about 87 lb |
| 30° | about 54 lb |
| 60° | about 25 lb |
| 90° | 0 (the gin pole leans it onto the back guys) |

That's about 44 lb of tube plus the 14 lb gin pole: an easy job for a 1,000 lb brake winch with no minimum load. A
4:1 tackle works too (about 27 lb in your hand at the start). Hoisting the 3 in takes about 18 lb plus friction.

### Front and side views

<object data="../assets/diagrams/alu-views.svg" type="image/svg+xml" class="rf-diagram" style="aspect-ratio:1220/1100"></object>

[Open full size](assets/diagrams/alu-views.svg){ target=_blank }

### Details

<object data="../assets/diagrams/alu-details.svg" type="image/svg+xml" class="rf-diagram" style="aspect-ratio:1000/900"></object>

[Open full size](assets/diagrams/alu-details.svg){ target=_blank }

### No-concrete base: the staked hinge box

The tube is light enough that the 4x6 post and concrete can go. Two 2x12 cheeks on four driven T-posts carry it on a
pivot bolt 4½ in off the ground. Once it's guyed four ways, the base only has to stop sliding and sinking.

<object data="../assets/diagrams/alu-hingebox.svg" type="image/svg+xml" class="rf-diagram" style="aspect-ratio:1220/1010"></object>

[Open full size](assets/diagrams/alu-hingebox.svg){ target=_blank }

What changes from the post version above:

- **Pivot 4½ in, lock 9½ in** above the ground, through both cheeks and the tube (crush tubes inside). The butt hangs
  1½ in off the ground: only the bolts carry the mast.
- **Gin pole clamp at 3'6" above the pivot** (about 4 ft off the ground), so its swing clears the T-post tops.
- **Side guys** tie low on their T-posts, on the pivot-bolt line. With the pivot this low, that's pivot height, so they
  stay the same length all the way up.
- **Raising:** pre-tie both sides and the back (tree side) at marked lengths. Pull it up, and the back guys stop it at
  vertical. Put the lock bolt in and tie the front guys last. Keep the wire's halyard slack until then: it pulls the
  same way as the back guys.
- **Pull:** about 110 lb on the winch line at the start (3 in inside), about 35 lb in hand on a 4:1 tackle, and about
  65 lb with the 4 in alone. Tie a tackle low on a T-post 15 ft out, or bolt the winch to a 2x6 on two T-posts, with a
  backstay in soft ground.

### Design numbers (aluminum)

| Item | Value |
|---|---|
| Bottom tube | 4 in OD, 30 ft, one piece. Bell at the butt (or cut off); cut the top bell off |
| Top tube | 3 in OD irrigation tube, 20 ft (1/16 in wall, about 13.5 lb) |
| Retracted | 3 in sits on a ⅜ in **stop bolt at 10'6"**, spanning 11–31 ft. Tilting height 31 ft |
| Extended | 3 in spans 27–47 ft: **47 ft**, 3 ft overlap |
| Pin | One ⅜ in hole through the 4 in at 28'6". Two in the 3 in: 1'6" up (extended) and 17'6" up (travel) |
| Sleeves | Short PVC sleeves, as WB4APR did: one riveted inside the top of the 4 in, one on the bottom of the 3 in, split and shimmed to a sliding fit. A slot in the top sleeve for the hoist rope. Rivet heads recessed |
| Hoist | Rope tied to an eye across the bottom of the 3 in, up the gap, over a pulley at the top of the 4 in, down to a cleat at 7'6". Leave it cleated after pinning, as a backup |
| Post | 4x6 x 8 ft PT post, 3 ft in concrete, with a ¼ in HDPE pad between the post and the tube |
| Pivot / lock | ½ x 10 in galvanized bolts at 4'6" and 1'0", through the post, pad and tube, each with a **crush tube** inside the aluminum |
| Gin pole | 10 ft chain-link rail at 6'0" in a 4 x 1⅝ in boulevard clamp, side away from the post, plus a ¼ in bolt and crush tube |
| Stay | Gin-pole tip to a 4 in brace band at 24'6" (about 21 ft of rope) |
| Winch | Brake winch on a 4x4 post, 15 ft out, drum 2 ft up |
| Guys | Three levels: 15 ft and 29.5 ft (bands on the 4 in) and 46.5 ft (band on the 3 in); 4 ways; anchors 30 ft out |
| Side anchors | 8 ft T-posts driven 2½ ft, **on the pivot-bolt line**, all three side guys tied at 4'6" |
| Halyard | Pulley at the top of the 3 in, cleat at 6'6". About 100 ft loop: it works at 31 ft and at 47 ft |
| Crutch | 18 ft out, top at 4'6" |

**Guy lengths** before knots, with anchors 30 ft out:

| Level | Front/back | Side |
|---|---|---|
| 15 ft | 33.3 ft | 31.8 ft |
| 29.5 ft | 41.7 ft | 39.1 ft |
| 46.5 ft | 54.9 ft | 51.6 ft |

The bore below 10'6" is free, so bolting through the tube at the pivot and lock is fine: the 3 in never goes below the
stop bolt. Keep every other hole and clamp out of the 11–31 ft range, where the 3 in slides, except the pin at 28'6".

### Shopping list (aluminum, rough)

The total is roughly **$350–500**, plus whatever the tubes cost you.

- The 4 in x 30 ft tube; a 3 in x 20 ft irrigation tube (farm or nursery scrap, as WB4APR suggests)
- A 4x6 x 8 ft PT post, 3 bags of concrete, a ¼ in HDPE cutting board for the pad, and a paver
- Two ½ x 10 in galvanized bolts with nylocks and washers; about 2 ft of ¾ in steel tube (EMT) for crush tubes; a ⅜ x 5 in
  stop bolt; a ⅜ x 5 in pin with a hitch clip
- PVC scraps for the sleeves, aluminum pop rivets
- Brace bands (fence fittings): three 4 in (15 ft, stay, 29.5 ft) and one 3 in (top), with carriage bolts and eye nuts
  or shackles
- A 10 ft chain-link top rail (gin pole), a 4 x 1⅝ in boulevard clamp, and a rail cap
- Two pulleys (hoist and halyard), two cleats, about 60 ft of ¼ in polyester for the hoist and 100 ft for the halyard
- Fulton K-series 1,000 lb brake winch, a 4x4 post and concrete, 25–35 ft of 2 in strap
- Two 8 ft T-posts, two screw-in ground anchors (front, back), about 400 ft of ¼ in UV-stabilized polyester guy rope
- Pipe caps for both tubes; anti-oxidant or dielectric grease for steel-to-aluminum joints; a ground rod and clamp

### Building, raising and extending

1. **Prepare the tubes.** Cut the top bell off the 4 in. Fit the upper sleeve inside its top, and the hoist pulley.
   Fit the lower sleeve and the hoist-rope eye on the bottom of the 3 in, and the cap, halyard pulley and top
   guy band on its top. Slide the 3 in in from the top until it sits on the stop bolt.
2. **Drill the pin holes with the 3 in in place:** the travel hole with it retracted, then pull it out to 47 ft on the
   ground (3 ft overlap) and drill the extended hole through the same 4 in hole.
3. **Set the post** in concrete. Clamp the tube plumb against the pad and drill the pivot and lock holes through
   post and tube together; fit the crush tubes.
4. **Fit the bands** at 15 ft, 24'6" (stay) and 29.5 ft, and the gin pole at 6 ft. Drive the T-posts 30 ft out each
   side on the pivot line, and set the front and back anchors and the winch post.
5. **Tilt up**, with the 3 in retracted and the travel pin in. Side guys for 15 and 29.5 ft tied at their marked
   lengths to the T-posts at 4'6". Back guys at their marked lengths, front guys loose. Crank until the back guys
   stop it, lock bolt in, tie the front guys.
6. **Extend.** Lay the top guys out loosely toward their anchors. Pull the travel pin, hoist the 3 in to the top,
   pin it, cleat the hoist rope, and tie off the top guys: snug, never bar-tight on the 3 in.
7. **Lower** in reverse: untie the top guys, take the weight on the hoist rope, pull the pin and ease the 3 in down
   onto the stop bolt, put the travel pin in, then tilt over with the winch. **Never tilt it with the 3 in
   extended.** If the 3 in sticks, tilt the whole mast down and push the 3 in home on the ground: that's the
   tilt-over's advantage over WB4APR's push-up mast.

!!! warning "Wind, fall zone, ground"
    - At 47 ft the tubes catch about 215 lb of wind at 70 mph. Lower the 3 in when storms are forecast, and tilt the
      whole mast over for anything bigger. WB4APR's mast folded in a microburst with three nylon guys: use four
      directions and polyester rope.
    - The fall zone is now about 52 ft: keep it clear of the power line and the service drop.
    - Ground the tube with a rod at the post and bond it to the station and house ground. Recheck the end-fed's
      tuning afterward.

## A lighter alternative

A 16 ft fixed wooden post with a 33 ft telescoping fiberglass pole clamped to it reaches about 40 ft. It's half the
work, it's lighter, and it goes up and down by hand in minutes. The tip bends under wire tension, so put the halyard
partway down. It suits a single wire well.

## Open questions

- [ ] Option A (wood), A2 (chain-link pipe), A3 (aluminum, telescoping), or the fiberglass alternative?
- [ ] A3: weigh or measure the 4 in tube's wall, and redo the numbers
- [ ] Mast location: feed end near the house, with a clear fall zone and away from the service drop?
- [ ] Ground: soil or rock for 3 ft holes and the screw anchors?
