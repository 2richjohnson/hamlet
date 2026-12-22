# Forwarding between modes: what's built, what isn't (for review)

*Saved 2026-12-22 for a later deep dive (Rich: "save all this for a later review and deep dive").
Describes HAMLET 0.6.2.*

## The question that started it

> If I'm on packet VHF and A sends a message to my hamlet on JS8, how does the forwarding work? Does my packet
> node make a call via packet to C?

**No.** HAMLET never connects out to C. Every mode feeds one message store; C gets the message if he **asks**
(`R`, on any mode) or if HAMLET **hears him on APRS** (live delivery or a notice). With the TidRadio on Packet, its
APRS mode is off, so not even that happens until the radio is back on APRS or C asks.

Why not connect out: legal on 2 m, but poor packet etiquette (an uninvited connect to someone's TNC or node), and a
link to his station doesn't mean a person is reading.

## What works today

**Leaving a message (into the hamlet), one shared store:**

| From | How |
|---|---|
| APRS | message to `W4ERJ-10`: `MSG W4C text` |
| VHF / HF packet | `C W4ERJ-7`, then `MSG W4C text` |
| VARA HF | connect `W4ERJ`, then `MSG W4C text` |
| JS8 | `W4ERJ MSG W4C text`, or JS8Call's own `MSG TO:` |
| PSK31 / Olivia / RTTY (fldigi) | `W4ERJ DE W4A MSG W4C text K` |

`MSG text` with no call goes to the sysop.

**Getting it out:**

| How | Modes | Direction |
|---|---|---|
| W4C asks: `R` reads the next one | all five | pull, any mode → any mode |
| HAMLET pushes: live if ≤ 67 chars, else "1 msg for you… R=read or C W4ERJ-7 145.010" | **APRS only**, when W4C's APRS beacon is heard (`station.try_live`, `_notice`) | push, any mode → APRS |
| To the sysop | console + Winlink digest through Pat (telnet to the CMS) | any mode → Winlink mailbox |

**CALL W4C** (0.6.1): caller on any mode; HAMLET asks W4C over APRS first, into his packet/VARA session, or on
JS8/PSK31 when the guard allows a new transmission (HF: attended). Y / N / SKED goes back on the caller's mode.
Introduces only; doesn't carry the conversation.

**Limits that apply to all of it:**

- A mode works only while it's the one its radio is on (the TidRadio on Packet: no APRS at all, not even the push).
- JS8 and PSK31 replies on HF go out only while the operator is attended. VHF packet/APRS, Net 105 HF packet and
  VARA in the data segments answer on their own.

## Not built (to discuss)

1. **Store-and-tell on every mode.** The hamlet holding the message listens for W4C during the message's TTL and
   tells him where it hears him:

    | W4C heard on | HAMLET tells him | When it may send |
    |---|---|---|
    | APRS | live message or notice | built |
    | packet (his beacon, or him connecting anywhere) | one UI frame to him: "W4C: 1 msg at W4ERJ-7. C W4ERJ-7, R" | VHF anytime; HF only in the §97.221(b) segments |
    | JS8 (heartbeat or any frame) | directed `W4C MSG` notice | attended only (JS8 is outside the HF segments) |
    | connecting to the node | the greeting starts "1 message for you: R to read" | always (a reply) |

    The connect greeting is the smallest and most useful: today someone who connects isn't told about his mail.

2. **Live relay between modes** (a JS8 ham chatting with an APRS ham through the hamlet). Today CALL only introduces.
3. **Hamlet-to-hamlet forwarding.** HELLO finds hamlets; a message still stays on the hamlet where it was left.
   See [crossmode](crossmode.md) and [reach](reach.md) for the design so far (pull-style JS8 backbone).
4. **TTL**: how long a stored message waits, and when the sender is told it wasn't picked up.

## Questions for the deep dive

- Should a notice ever go out on a mode the radio isn't on (e.g. switch the TidRadio briefly to APRS)? Rich's rule
  says band/mode changes need the operator at the keyboard, so probably: no, show it on the Dashboard instead.
- Which tell-methods are worth it first: connect greeting, packet UI notice, JS8 notice (attended)?
- Does the sender (A) get told when W4C reads it ("delivered" back on A's mode)?
