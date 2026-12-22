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

### Timed mode switching (WSJT-X style): no, not as the default

- **It misses calls.** While the radio is on PSK31, a JS8 caller gets nothing back, and callers won't track a schedule.
- **Tuning.** Within one band it's mostly fine (the FT-991A's tuner remembers settings per frequency). Changing band can
  need a retune, a mono-band antenna can't change at all, and an unattended tune carrier isn't covered by §97.221 (data).
- **Sessions.** A VARA connection or JS8 conversation can't be cut off because a timer ran out.

### Visit and return (Hamlet tier)

The radio stays on its home mode and leaves only for a specific job, such as delivering a message on PSK31: same band,
a return timer, and attended or inside the automatic-control segments where the rules require. An errand, not a schedule.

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

## 3. Calls first, message second (draft)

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

## Open questions

- [ ] Should `W4C` alone (no `CALL`) work as a shortcut?
- [ ] No answer: go straight to "type your message", or ask "Leave a message? Y/N" first? (Rich's flow asks first.)
- [ ] APRS-IS (internet) to find and notify W4C when available, or radio only?
- [ ] HF hamlet-to-hamlet legs: attended or inside the segments only, VHF fully automatic?
- [ ] Which HF backbone do hamlets agree on: Net 105 packet, VARA 14.105, or JS8?
- [ ] `@HAMLET CALL W4C` (any hamlet that heard him) as well as asking one named hamlet?
