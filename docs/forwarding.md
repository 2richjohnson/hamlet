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
   **On the deep-dive agenda** (Rich asked 2026-12-23: "do we have the ability to chat APRS to JS8?"). Points to
   settle:
    - **Pace:** JS8 gives one exchange every 15-30 s; APRS is near instant and acks each line. The relay needs a queue
      per direction and must tell the fast side "sent, waiting for JS8" so it doesn't look dead.
    - **Size:** APRS lines are 67 characters; a longer JS8 line gets split into numbered parts (1/2, 2/2).
    - **Part 97:** relaying onto JS8 (HF, outside the §97.221(b) segments) is attended only, so the relay works only
      while Rich is at the keyboard; unattended, the JS8 side can't send. The APRS side may answer on its own.
    - **Who starts it:** probably `CALL W4C` first, then on a Y the hamlet offers "CHAT? Y/N" to both and joins them
      until either sends `/EXIT` (or a quiet timeout).
    - **Is it worth it:** CALL + messages may cover most real use. Decide after on-air testing of CALL.
3. **Hamlet-to-hamlet forwarding.** HELLO finds hamlets; a message still stays on the hamlet where it was left.
   See [crossmode](crossmode.md) and [reach](reach.md) for the design so far (pull-style JS8 backbone).
4. **TTL**: how long a stored message waits, and when the sender is told it wasn't picked up.

## Use case: JS8 → APRS (via a digipeater) → HF packet (Rich, 2026-12-22)

Rich can reach a ham friend over APRS. The friend is on HF packet. If the friend ran a hamlet (APRS + HF packet):

```
C ──JS8──▶ W4ERJ hamlet ──APRS, WIDE2-1 via the local digi──▶ B's hamlet ◀──HF packet── D connects, R
```

**Works today with Rich as the relay:** C sends `W4ERJ MSG D text` on JS8 (stored at W4ERJ); Rich sends an APRS
message to B's hamlet `MSG D text (from C)` (every hamlet accepts MSG from any APRS station); D connects to B's HF
packet node and sends `R`. Only the middle step is manual; D still has to ask (store-and-tell on packet isn't built).

**Proposed first hamlet-to-hamlet step: `MSG D@B text`** (BBS-style "D at hamlet B", familiar to packet hams; one
extra word, same on every mode):

- W4ERJ forwards it as APRS messages to B's hamlet (`MSG D text`, attributed "from C via W4ERJ"), in as few
  67-character parts as possible, only if B's hamlet was heard on APRS recently (else hold and retry).
- B's hamlet stores it **under C's name** (via W4ERJ), not W4ERJ's.
- C is told "Passed to B for D" (and later, maybe, "D read it").
- **One hop only**, a message ID so nothing is stored twice, forwarded messages are never forwarded again (no loops).
  No multi-hop routing for now (loops, duplicates, "where is it?" get hard fast).
- Reverse: D sends `MSG C@W4ERJ text` from his packet session; B forwards over APRS; C gets it on JS8 when he asks
  (`W4ERJ R`) or when Rich is attended.

**Part 97 / unattended:** relaying ham-to-ham messages over APRS is normal APRS practice (unattended OK). Storing C's
JS8 message is fine unattended; **answering on JS8** ("Stored", or delivering D's reply) only while attended (JS8 is
outside the §97.221(b) segments). B's HF packet on Net 105 can answer D unattended.

**The digipeater path (Rich's local digi has very wide coverage):**

- Fine: HAMLET's APRS path is already `WIDE2-1` (one hop); acks come back the same way; stations heard via a digi
  count as heard.
- **Keep it one hop.** No `WIDE1-1,WIDE2-2`: it would spill into the next ring of digis.
- **A wide digi means a busy channel:** occasional lost messages/acks from collisions. HAMLET retries (30, 60, 120,
  240 s), then holds. Forwarding should use as few parts as possible and have a per-hour limit, so hamlets don't
  crowd 144.390.
- **Public and may travel further:** iGates copy APRS to the internet (aprs.fi shows messages), and an iGate near the
  friend may deliver it from APRS-IS before the digi does. That's the APRS network, not HAMLET using the internet.
- Fill-in-only digis won't repeat `WIDE2-1`; if Rich's beacons are digipeated now, these will be too.
- **Test before building:** from the TidRadio on APRS, send a normal APRS message to the friend (or `?` to his
  hamlet). An ack back proves the path.

**Effort:** about 1-2 days for one hop over APRS (`@` addressing, forward, attribution, duplicate check, "passed"
reply) plus tests with a simulated second hamlet. The friend needs the HAMLET version that has it, with APRS and HF
packet set up.

## Questions for the deep dive

- Should a notice ever go out on a mode the radio isn't on (e.g. switch the TidRadio briefly to APRS)? Rich's rule
  says band/mode changes need the operator at the keyboard, so probably: no, show it on the Dashboard instead.
- Which tell-methods are worth it first: connect greeting, packet UI notice, JS8 notice (attended)?
- Does the sender (A) get told when W4C reads it ("delivered" back on A's mode)?
