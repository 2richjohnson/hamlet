# Cross-Mode Reach: Radios, Calls and Backbone (draft)

*Noodling with Rich, 2026-12-22. Nothing on this page is built unless it says so.*

The problem: a hamlet's HF radio can only be on one frequency, so a one-radio hamlet can't listen on every mode at once.
Cross-mode only works if we get around that, and if hamlets still help each other when they share just one mode.

## 1. Three ways to run a hamlet

<object data="../assets/diagrams/hamlet-tiers.svg" type="image/svg+xml" style="width:100%;aspect-ratio:1200/620"></object>

| Tier | Hardware | How it handles more than one mode | Effort |
|---|---|---|---|
| **Hamlet** | 1 HF radio (+ optional VHF) | One home mode. **Visit and return** for errands | Small: build first |
| **Hamlet + SDR** | + an SDR receiver (Rich has an SDRplay) | The SDR hears every mode at once; the transceiver moves only to transmit | High: the next big project |
| **Super hamlet** | 2+ HF transceivers (club, EOC) | Everything at once | Medium software, costly hardware |

**Naming (Rich, draft):** a station like W4ERJ's (one HF radio + one VHF radio) is a **cross-mode hamlet (HF/VHF)**, not a
super hamlet. Working names: *hamlet* (one mode), *cross-mode hamlet* (several modes, HF and/or VHF, extra radios or an
SDR), *super hamlet* (several HF transceivers).

### Timed mode switching (WSJT-X style): no, not as the default

- **It misses calls.** While the radio is on PSK31, a JS8 caller gets nothing back, and callers won't track a schedule.
- **Tuning.** Within one band it's mostly fine (the FT-991A's tuner remembers settings per frequency). Changing band can
  need a retune, a mono-band antenna can't change at all, and an unattended tune carrier isn't covered by §97.221 (data).
- **Sessions.** A VARA connection or JS8 conversation can't be cut off because a timer ran out.

### Visit and return (Hamlet tier)

The radio stays on its home mode and leaves only for a specific job, such as delivering a message on PSK31: same band,
a return timer, and **only with the operator at the keyboard** (the rule in section 4), with the change-of-radio warning
both ways. An errand, not a schedule.

### Hamlet + SDR

- **Listen wide, transmit narrow.** Nothing is missed, there's no schedule, and receiving needs no tuner. Since everything is
  heard, HAMLET knows exactly where to go and why.
- **Costs:** splitting one SDR stream into several decoders is heavy for a Pi 4 (2–3 channels realistic; more needs a mini
  PC). VARA callers expect an answer within seconds, so VARA is best kept as a radio's home mode.

### Super hamlet

- Two transmitters on one band overload each other's receivers: band-pass filters, antenna spacing, and a rule that two
  radios never transmit on the same band at once.
- HAMLET handles several radios by sound card today, but only **one** CAT radio (`[rig]`). Several CAT radios is a
  medium-sized change.

## 2. What hamlets on the same mode add

<object data="../assets/diagrams/hamlet-backbone.svg" type="image/svg+xml" style="width:100%;aspect-ratio:1200/600"></object>

Rich's question: if B and E are both only on JS8, what does relaying between hamlets add, beyond one hearing what the
other can't?

Honestly, **same-mode transport adds little**: JS8Call already relays (`W4E>W4C`). The value is elsewhere:

| | What it adds |
|---|---|
| **Reach** | E hears what B can't (paths, distance). Real, but JS8 relays already cover it |
| **Time** | the message waits at the hamlet where C turns up, not where A happened to call |
| **The edges** | an HT user on APRS in one town reaches someone in another, through two hamlets that share an HF mode. That's what JS8 alone can't do |
| **Presence** | "where is W4C?" answered from what the whole group has heard |

### The minimum useful hamlet

A hamlet needs only two things:

1. **A local door:** whatever local hams own: an HT on APRS, a VHF packet TNC.
2. **A shared HF backbone:** one mode and frequency that hamlets agree to meet on.

Everything else is a bonus. **The choice of backbone decides what can run unattended:**

- Inside the §97.221(b) segments (Net 105 packet or VARA on 14.105): hamlets can relay to each other with nobody at the console.
- JS8 on 7.078 / 14.078 is outside them: hamlet-to-hamlet traffic only while a sysop is attending (replies are fine).

## 3. Direction for now: JS8 as the backbone (Rich, 2026-12-22, draft)

"Simplify this and see how it develops."

- **JS8 is the backbone** to start with: it's popular, works on weak signals, and is the easiest way to get interest.
  Cross-mode hamlets keep **one ear on JS8**, likely 20 m by day and 40 m at night, and listen on other modes too
  (CW, PSK31, Olivia…).
- **A single-mode hamlet,** on whatever mode, still has the microsite and the message store. A leaves a message for C; B
  listens for C during the TTL and tells him when he turns up.
- **Where a hamlet has more than one mode,** it does everything above: forwards calls and messages across modes.

### Why JS8, not packet, for the backbone

Rich's experience: packet needs more power and suffers more in bad conditions. That matches the numbers as we understand
them: JS8 decodes far below the noise (its normal speed down to about −24 dB SNR in 2.5 kHz), while 300-baud AFSK packet
needs a signal well above the noise. VARA sits in between. (Figures from memory; check before quoting them on the website.)
Packet's advantage is legal, not technical: Net 105 is inside the automatic-control segment.

### The catch with JS8, and the fix: make every unattended transmission a reply

JS8's usual frequencies (7.078, 14.078) are outside the §97.221(b) segments. An unattended hamlet may only *reply* there
(≤500 Hz, and JS8 is about 50 Hz). So design the JS8 backbone as **pull**, where every step is an answer to someone who asked:

1. A asks B (`CALL W4C`): B's answers are replies. ✓
2. C later talks to E, for any reason: E's "there's a message for you at W4B" is a reply. ✓
3. C asks B for it (`R`, or JS8Call's own inbox query: check the exact form): B's answer is a reply. ✓

Only *pushing* (B telling E unprompted, or E calling C out of the blue) needs a sysop at the console. So step 1 of the build
order, **notice only**, works unattended on JS8 from day one.

## 4. Making more modes cheap (website ideas, draft)

The most effective push toward real cross-mode is showing hams **low-cost ways to add a mode**. Product ideas only; check
current models and prices before publishing anything:

| Add | Example | Gives |
|---|---|---|
| A VHF door | a cheap HT + an AIOC or Digirig cable | APRS and VHF packet for local hams |
| A second HF ear (receive only) | an RTL-SDR (newer ones cover HF) or an SDRplay | listen on a second band or mode; the transceiver answers |
| A dedicated JS8 radio | a small QRP digital transceiver with CAT and USB audio in one cable (e.g. QRP Labs QMX) | one ear always on JS8 while the main radio does other modes |

### Mode and band switching on one transceiver

- **Day/night band schedule** for the JS8 ear, like VarAC's frequency schedule. **The user picks the times and bands**
  (e.g. 20 m by day, 40 m at night). Predictable, so callers know where to find you. Small to build.
- **Visit and return** for errands (section 1).
- **Rule (Rich, 2026-12-22): automatic band or mode changes only with the operator at the keyboard, and a warning on
  every change.** The warning asks the operator to check the radio is safe: tuned, SWR sane, not stuck transmitting.
  If a scheduled change comes due while nobody is attending, HAMLET doesn't switch; it shows the change as waiting and
  asks when the operator is back.
- **Tuning safety on top:** HAMLET never sends a tune carrier on its own, and on the first transmission after a switch it
  reads SWR over CAT. If SWR is high, it stops, goes back, and alerts the operator.

## 5. Calls first, message second (draft)

The headline is an **operator-assisted call**, not mail: "get me W4C". A message is what happens when the call doesn't go through.

1. **A → B** (addressed to the hamlet): `CALL W4C`. Only the addressed hamlet acts on it. Possibly also JS8Call's own
   `QUERY CALL W4C?` (check the exact form), and `@HAMLET CALL W4C` for "any hamlet that's heard him" (idea).
2. **B answers right away** with what it knows and how long to wait: `LOOKING FOR W4C. HEARD 12 MIN AGO ON APRS. STBY ~2 MIN`.
3. **Same mode as A?** Introduce them. **Heard on a mode B can legally send on now?** Ask him `Y / N / SKED`.
   **Heard at another hamlet?** Ask that hamlet; ideally B already knows from its "heard lately" list, with no transmission.
4. **Nobody has heard him:** `W4C NOT AVAILABLE. LEAVE A MESSAGE? Y/N`. A types it; B holds it for a time limit (TTL), about a day.
5. **B lists `MAIL W4C` in its HELLOs.** A hamlet that knows this and later hears W4C offers it:
   `W4C DE W4E: MSG FOR YOU FROM W4A, HELD AT W4B. WANT IT? Y/N K`. If he says Y, E fetches it from B and delivers it.
   B marks it delivered, and A sees "read" on his next `R`.
6. **TTL runs out:** B drops it, A sees "not delivered", or B offers Winlink if W4C uses it.

**Guardrails:** one hop of custody (B keeps a copy marked "handed to W4E"), pull only when W4C asks, short messages
(about 160 characters), and no speculative pushing. With those it's **medium** complexity.

**Part 97:** asking another hamlet or offering mail to W4C is a *new* transmission, not a reply. On VHF or inside the
segments it can run unattended. On HF elsewhere it shows on that hamlet's console for its sysop to approve. Unattended,
the hamlet waits until W4C talks to it, and then the offer is a reply.

**Build order:** (1) notice only: E tells W4C where his mail is; (2) fetch on request; (3) read receipt to A through `R`.

### APRS messaging may finally get answered

Rich: "I love APRS messaging but I've never heard anyone answer me." Most hams turn APRS on and look at a map app, and
that's it. A hamlet gives APRS messaging something that always answers: `?`, `WHERE`, `MSG`, `R`, the microsite. That
could be what gets people using it. Website idea: "From your HT, send `?` as an APRS message to W4ERJ-10."

## 6. VARA frequencies and VarAC etiquette

There's no official VARA frequency. The common ones are **VarAC's** calling frequencies (USB dial), from
[varac-hamradio.com](https://www.varac-hamradio.com/):

| Band | VarAC calling |
|---|---|
| 80 m | 3.595 |
| **40 m** | **7.105** (main at night) |
| 30 m | 10.133 |
| **20 m** | **14.105** (main by day) |
| 17 m | 18.107 |
| 15 m | 21.105 |
| 12 m | 24.927 |
| 10 m | 28.105 (Technicians too) |
| 6 m | 50.330 |
| 2 m FM | 144.950 |
| 70 cm FM | 439.600 |

- **Winlink VARA gateways** each publish their own frequency; there's no common one.
- **14.105 is shared:** Net 105 packet on LSB, VarAC calling on USB.
- **Etiquette:** VarAC calls CQ on the calling frequency with a *slot*, and the conversation moves to that slot; VarAC
  won't forward messages or send files on a calling frequency. **HAMLET doesn't do this yet:** its VARA mode answers and
  holds sessions on 14.105 itself. Fix (after 0.6.0): announce on the calling frequency, listen and hold sessions on a
  nearby slot. Near 14.105 that stays inside the 20 m automatic-control segment. On 40 m, 7.105 USB is just above the
  segment's top edge, so it's attended there.

## Open questions

- [x] Should `W4C` alone work as a shortcut? **No: `CALL W4C` for now** (Rich, 2026-12-22).
- [ ] No answer: go straight to "type your message", or ask "Leave a message? Y/N" first? (Rich's flow asks first.)
- [x] APRS-IS (internet)? **Not yet: radio only** (Rich, 2026-12-22).
- [ ] HF hamlet-to-hamlet legs: attended or inside the segments only, VHF fully automatic?
- [x] Which HF backbone to start with? **JS8** (Rich, 2026-12-22), pull-style so unattended hamlets only reply.
- [x] Day/night schedule: **chosen by the user** (their own times and bands), not fixed (Rich, 2026-12-22).
- [ ] `@HAMLET CALL W4C` (any hamlet that heard him) as well as asking one named hamlet?
