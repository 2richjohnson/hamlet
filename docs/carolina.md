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

## Cross-mode chat: JS8 (or APRS) user → my hamlet → packet chat *(draft)*

Yes, in principle: the hamlet acts as a **mode gateway**. It holds a connected packet session (to a node or the BPQ chat network) *on behalf of* the remote JS8 user and relays text both ways.

```text
KB8JSA (JS8, Ohio)  --20 m JS8-->  W4ERJ hamlet  --packet session-->  node / chat network  -->  K4XYZ
"W4ERJ CHAT K4XYZ HELLO FROM OHIO"        relays as: "KB8JSA via W4ERJ (JS8): HELLO FROM OHIO"
```

- **One person at a time, not a whole room.** JS8 moves at roughly typing speed; a busy chat room would bury it. The gateway relays only lines **to or about** the JS8 user, queued and trimmed, with a "+3 more lines" summary.
- **Clear labels:** everyone on the chat side sees who is really talking and that it's via JS8 at W4ERJ.
- **Part 97:**
    - Relaying for other **licensed amateurs** is fine, including foreign hams (the third-party rule exempts anyone eligible to be a control operator, §97.115).
    - **The catch is automatic control on 14.078.** An unattended hamlet there may only *reply to* the JS8 station. Chat lines arriving *from* the packet side aren't replies, so **the bridge runs only while W4ERJ is attending** (at the console or by remote control). Unattended, the hamlet can offer "leave a message" instead.
    - On 14.105 (Net 105, automatic-control segment) or VHF, an unattended bridge is OK.
    - Transmissions carry W4ERJ's call; I'm the control operator and responsible for what goes out.
- **Etiquette:** ask the chat network first. Some networks may not want gatewayed users.
- The same gateway works for **APRS users** (VHF, short messages) and later any other binding: it's the "pluggable" idea in practice.

## Etiquette

- **Never put a hamlet on a TARPN link frequency.** Those channels are dedicated to two nodes.
- Option 2 is the operator's choice on their own node: one config line, easy to remove, and it shouldn't touch TARPN's scripts beyond that.
- Talk to TARPN first (tarpn.net, KA2DEW). They value "networking on purpose", and HAMLET should be presented as an *application* on their network, not a competing one.

## Open questions

- [ ] Confirm LinBPQ's AGW emulation (or its telnet/host port) is a clean attachment point for hamlet as an application.
- [ ] Which FBB forwarding variant do Carolina BBSes use (B1/B2, compressed)?
- [ ] Any SC nodes or BBSes that link north toward NC?
