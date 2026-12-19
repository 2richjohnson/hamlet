# Tying In: Carolina Packet Networks (draft)

!!! note "Draft, 2026-12-19"
    How someone already active on Carolina packet, especially **NCPACKET**, the **TARPN** network around Raleigh–Durham–Chapel Hill,
    could use or host a hamlet without changing how their network works.

## What TARPN is (from tarpn.net / HamWiki)

- Raspberry Pi nodes running **G8BPQ LinBPQ**, configured by TARPN's own scripts (`node.ini` generates `bpq32.cfg`).
- **Dedicated point-to-point links:** one frequency per pair of nodes (NinoTNC, 1200–9600 bd). Nobody shares a "zoo channel".
- Users get node services, BBS mail and a busy **CHAT** network (about 25 linked chat nodes reported).
- **No internet linking** by policy. About 560 participating hams (2023).
- TARPN warns that its node package isn't meant to be mixed with non-TARPN setups, and its links shouldn't be shared.

## Ways to tie in (least effort first)

| # | How | Who does what | Notes |
|---|---|---|---|
| 1 | **Visit a hamlet from a node** | A packet user types `C W4ERJ-7` (or `C <port> W4ERJ-7`) from a node that can hear the hamlet | Zero new software. Works today with nodes on 145.010 |
| 2 | **Hamlet as a node application** | A TARPN operator installs `hamlet` on their node Pi and adds one `APPLICATION` line to BPQ, so **`HAMLET` becomes a command at their node prompt**, reachable from anywhere on the network | hamlet attaches to LinBPQ instead of Direwolf (LinBPQ can emulate the AGW interface hamlet already speaks: *to verify*). No new frequencies, nothing on their links |
| 3 | **Mail interop with BBSes** | hamlet speaks BBS **forwarding** (FBB/B2 style) with a willing BBS. Mail flows `CALL@BBS.#NC.USA.NOAM` ↔ `CALL@W4ERJ-7` | Fits "mail only over mail links". Needs a forwarding partner who agrees |
| 4 | **Chat bridge** | The console's chat links into the BPQ CHAT network as one more chat node | Later. NCPACKET is chat-heavy, so this is where the people are |
| 5 | **Johnston ↔ Raleigh** | ~360 km, too far for VHF. Long haul between hamlets on HF (Net 105 or NVIS on 80/40 m), with a hamlet at the edge of TARPN delivering locally | Respects TARPN's no-internet policy |

## Etiquette

- **Never put a hamlet on a TARPN link frequency.** Those channels are dedicated to two nodes.
- Option 2 is the operator's choice on their own node: one config line, easy to remove, and it shouldn't touch TARPN's scripts beyond that.
- Talk to TARPN first (tarpn.net, KA2DEW). They value "networking on purpose", and HAMLET should be presented as an *application* on their network, not a competing one.

## Open questions

- [ ] Confirm LinBPQ's AGW emulation (or its telnet/host port) is a clean attachment point for hamlet as an application.
- [ ] Which FBB forwarding variant do Carolina BBSes use (B1/B2, compressed)?
- [ ] Any SC nodes or BBSes that link north toward NC?
