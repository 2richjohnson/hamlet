# Pluggable Node, Delivery & Directory (noodling)

!!! note "Noodling"
    Exploring the "any mode in, any mode out" idea, last-hop delivery, and a DNS-like directory. Nothing decided.

<object data="../assets/diagrams/pluggable.svg" type="image/svg+xml" class="rf-diagram" style="aspect-ratio:1200/790"></object>

## 1. The pluggable node

**Idea:** like a packet BBS/node (LinBPQ-style mail, chat and messaging), but **every mode is a plug-in**.
A station runs whichever plug-ins its radios and operator support (CW, JS8, APRS, packet, Mercury…), and the same core
serves the site, stores messages and routes them.

```mermaid
flowchart TB
    subgraph Core["Core (same on every station)"]
        Site["Content tree<br/>full / menu / aprs / cw tiers"]
        Store[("Message store<br/>queue · retries · receipts")]
        Router["Router<br/>next hop · delivery policy"]
        Dir[("Directory cache<br/>'ham DNS'")]
    end
    subgraph Plugins["Mode plug-ins (pick any)"]
        CW["CW<br/>(fldigi)"]
        JS8["JS8Call<br/>:2442"]
        FSQ["FSQ / PSK / Olivia<br/>(fldigi :7362)"]
        APRS["APRS<br/>(Direwolf AGW)"]
        PKT["AX.25 connected<br/>(Direwolf AGW)"]
        MER["Mercury / VARA-style<br/>:8300"]
        M73["Modem73<br/>(KISS + our ARQ)"]
    end
    Plugins <--> Core
    Web["LAN browser UI"] <--> Core
```

### What a plug-in declares

The core never asks "is this CW?". It asks what the link **can do**, and picks the content tier and message limits from that:

| Capability | CW | JS8 | APRS | Packet 1200 | Mercury |
|---|---|---|---|---|---|
| Content tier | `cw` | `menu` | `aprs` | `menu` / `full` | `full` |
| Interactive session | ✅ (slow) | ✅ (slow) | ✅ (msg + ack) | ✅ | ✅ |
| Max practical message | ~25 words | a few lines | 67 chars × few | KB | tens of KB |
| Reliable delivery built in | ❌ (human copy) | ✅ (JS8 ACK) | ✅ (APRS ack) | ✅ | ✅ |
| Typical bandwidth | ~100 Hz | 50 Hz | FM | FM | 500 / 2300 Hz |
| Unattended (automatic) on HF? | ⚠️ **no**, see below | ✅ ≤500 Hz rule | n/a (VHF) | n/a (VHF) | 97.221(b) sub-bands, or BW500 |

Plug-in interface (sketch): `listen()`, `connect(call)`, `send(text)`, `on_receive(cb)`, `link_quality()`,
`capabilities()`, `legal_for(band, control_mode)`.

### The CW node

Fun and very "ham". Things to design around:

- **Human CW decodes imperfectly.** Keep the command grammar tiny and **always echo for confirmation** before acting:
  `MSG W3ABC?` → node echoes `MSG TO W3ABC C/N K`.
- **Use the ARRL radiogram format** for messages. CW traffic handlers already know it, and it gives a compact, robust envelope:
  `NR 12 R N0CALL 8 JOHNSTON SC DEC 18 / W3ABC / BT ARE YOU OK AFTER STORM BT / AR`.
- **Part 97 (my reading):** automatic control on HF is allowed for **RTTY/data** emissions (§97.221). CW (A1A) isn't data, so a
  **CW node probably needs a control operator** (local or remote control), not unattended operation. A CW node "on when I'm in
  the shack" fits that naturally, and the presence directory (below) advertises exactly those hours.

## 2. Common message envelope

One format, whatever the mode, so messages can hop CW → Mercury → APRS:

```text
ID      N0CALL-0012          # origin call + serial; dedupe key across paths
FROM    N0CALL
TO      W3ABC                # optional @HUB hint: W3ABC@K3HUB
CREATED 2026-12-18T19:40Z
TTL     72h                  # then return-to-sender
PRI     R                    # radiogram precedence: R / P / W / EMERGENCY
TRACE   N0CALL>K3HUB         # hops so far (loop prevention)
BODY    ARE YOU OK AFTER STORM
```

- Each plug-in renders it in its own form: radiogram for CW, compact text for JS8, split into 67-char parts for APRS.
- **Body size is limited by the weakest planned hop** (CW/APRS ≈ 1–3 short lines). The sender's UI warns when a message is too long for the route.
- Delivery **receipts** are just tiny messages flowing back: `ACK N0CALL-0012 DELIVERED W3ABC 2026-12-18T21:02Z VIA APRS`.

## 3. Last-hop delivery: try live, then store

```mermaid
stateDiagram-v2
    [*] --> Lookup: message arrives at last hub
    Lookup --> TryLive: addressee seen recently? (directory / heard list)
    Lookup --> Stored: never heard
    TryLive --> Delivered: ack received (APRS ack, JS8 ACK, packet)
    TryLive --> TryNext: no ack after retries
    TryNext --> TryLive: other mode they were heard on (APRS → JS8 → packet)
    TryNext --> Stored: out of options
    Stored --> NotifyOnHeard: addressee heard (any mode)
    NotifyOnHeard --> TryLive: push it now
    Stored --> MailForBeacon: periodic "mail for" list
    Stored --> Expired: TTL passed
    Expired --> [*]: receipt "UNDELIVERED" to sender
    Delivered --> [*]: receipt "DELIVERED" to sender
```

<object data="../assets/diagrams/delivery.svg" type="image/svg+xml" class="rf-diagram" style="aspect-ratio:1200/600"></object>

**How does the addressee find out?** Several layers, cheapest first:

1. **Heard-triggered push.** The hub watches everything it decodes. The moment `W3ABC` is heard (APRS beacon, JS8 heartbeat, packet frame),
   it tries live delivery, or at least sends a notice: `W3ABC: 1 msg waiting at K3HUB-7. Reply ? to read.`
   This solves most cases with no new behaviour from the user.
2. **"Mail for" beacon.** Classic packet BBSes did this: a periodic beacon listing callsigns with waiting mail.
   APRS version: low-rate bulletin `BLN0MAIL :Mail for W3ABC K4XYZ at K3HUB-7`.
3. **Directory "home hub".** If W3ABC has a home hub (like an email MX, below), any hub can forward there instead of guessing.
4. **Shared stores (optional).** Hubs in a region replicate *notices* (not bodies), so W3ABC can ask *any* nearby hub
   "any mail for me?" and be told where it waits. Replicating full bodies everywhere costs too much airtime.

## 4. "Ham DNS": presence & directory

You on the air → a small announcement → hubs cache it → anyone can ask "where/how do I reach W3ABC?"

<object data="../assets/diagrams/hamdns.svg" type="image/svg+xml" class="rf-diagram" style="aspect-ratio:1200/660"></object>

### Record types (borrowing DNS ideas)

| Record | DNS analogue | Example | Typical TTL |
|---|---|---|---|
| **HUB** | A / SRV | `K3HUB-7 grid=FN00 modes=APRS@145.030,MERCURY@7.103,JS8@7.078 services=site,mail,relay` | 7 days |
| **HOME** | MX | `W3ABC home=K3HUB-7` (where to deliver/store my mail) | 30 days |
| **QRV** (presence) | short-TTL record | `N0CALL QRV CW 7.045 til 2100Z via=N0CALL-7` | until the stated end, max ~4h |
| **HEARD** | (cache) | `K3HUB-7 heard W3ABC APRS 145.030 at 1855Z` | hours |

### How a station announces "I'm on"

Ride on what each mode already has; no new radio behaviour is needed:

- **APRS status** (fits in 62 chars): `>QRV CW 7.045 til 2100Z hub:N0CALL-7`. Normal APRS, so it's also
  seen on aprs.fi when iGated.
- **JS8Call** already has heartbeats, `@ALLCALL`, `QUERY CALL`, and store-and-forward `MSG` / `QUERY MSGS`.
  That's a primitive distributed directory and mailbox already in use, and the JS8 plug-in should speak it natively.
- **Packet / Mercury** sessions between hubs: piggyback directory updates (gossip) at the end of every forwarding session.
- **Explicit:** an APRS message to a well-known name such as `RFDIR` (APRS-IS has similar internet services like `WHO-IS`; ours would be RF-local).

### How it spreads (no single server)

```mermaid
flowchart LR
    You["N0CALL<br/>APRS status: QRV CW 7.045 til 2100Z"] -->|heard| A["Hub A cache"]
    A <-->|"gossip during<br/>HF forwarding sessions"| B["Hub B cache"]
    B <-->|gossip| C["Hub C cache"]
    Q["W3ABC asks Hub B:<br/>WHERE N0CALL?"] --> B
    B -->|"N0CALL QRV CW 7.045 til 2100Z,<br/>home=N0CALL-7, last heard 1902Z via Hub A"| Q
    I["Optional internet sync<br/>(when available, like an APRS iGate)"] -.-> A & C
```

- **Like DNS:** every record has an owner (the callsign it describes), a TTL, and is cached and answered by nearby resolvers (hubs).
- **Unlike DNS:** no root servers. It's eventually consistent gossip, so it works with the internet down, and **optional internet sync** speeds it up when the internet is up.
- **Conflict rule:** the newest record signed or heard from the owner's own callsign wins. Hubs only *cache* other people's records.
- **Spoofing:** anyone can transmit any callsign. Optional digital **signatures** authenticate without hiding content
  (probably fine under §97.113(a)(4), since the message stays readable; verify). Or simply treat directory data as "hints, verify by contact".

### Part 97 notes for the directory

- Announcements and "mail for" lists are **information bulletins for amateurs**, which is fine. Keep them low-rate. It's not "broadcasting" to the public.
- Gossip between hubs is two-way station-to-station communication, subject to the same HF automatic-control limits as forwarding.


## 4b. Geographic routing: `CALL@GRID` *(draft, 2026-12-19)*

Like Winlink's station map, but built from HUB records heard on the air, so no internet is needed.
The sender adds the addressee's expected **Maidenhead locator** and the network carries the message to a hamlet near that square, which delivers locally.

```text
MSG W3GRJ@FN01 Are you on 40m Sunday?     # W3GRJ, expected near grid FN01
```

1. **Station list:** every hamlet keeps the HUB records it has heard or swapped (`call grid modes@freqs services`). The console shows them as a list and map, like the Winlink RMS list.
2. **Pick a hub:** candidates are hubs in or near the target square that I can actually reach (mode and band), sorted by distance. You choose, or Auto picks.
3. **Carry it there:** connect to that hub (packet, HF packet, or later the long-haul links) and hand over the envelope `TO W3GRJ@FN01`.
4. **Last hop:** that hub tries live (APRS or packet if W3GRJ was heard recently), otherwise stores it and pushes the moment W3GRJ is heard. It may pass the message to a hub even closer to the grid.
5. **Better information wins:** a `HOME` record for W3GRJ, or a fresh `HEARD`, overrides the grid guess. The grid is a hint, not an address.
6. **Receipt:** the delivering hub sends a short delivery notice back to the sender.

Notes:

- A 4-character square is about 100 × 70 mi in the US; 6 characters (e.g. `FN01ao`) is about 5 × 3 mi. 4 is enough to pick a hub.
- Where the internet happens to be available, a callsign's grid could be pre-filled from public licence data as a convenience, never as a requirement.
- Part 97: relayed messages are ordinary third-party traffic between US amateurs. Automatic forwarding on HF stays inside the §97.221(b) segments. Plain text throughout.
- Fits the thin waist: `@WHERE` in the address is already core. *How* it's resolved (grid routing, HOME, gateways) is a profile, e.g. `route:grid/1`.

## Open questions

- [ ] First plug-ins to prove "pluggable": APRS + JS8Call (both have acks and existing users)? CW as the fun third?
- [ ] Radiogram format as *the* message envelope, or only the CW rendering of it?
- [ ] Directory: start with just **HEARD + QRV** caches per hub (cheap), add HOME/HUB records later?
- [ ] Signatures: worth it in v1, or later?
- [ ] Name for the directory (`RFDIR`? `HAMDNS`?)


## Several HF modems on one radio *(draft, 2026-12-19)*

**Listening:** one receiver's audio can feed several modems at once (ALSA `dsnoop` / PipeWire), *as long as they share one dial frequency and passband*.
Each connected-mode modem (packet via Direwolf, ARDOP, Mercury, VARA or XARA) listens for a connect request **to my call**, and **the one that hears it answers in kind**.

**Transmitting:** one PTT, so a **TX arbiter** in HAMLET (the `rig_arbiter` from the original spec): while one modem has a session, the others are told *busy / not listening* (ARDOP `LISTEN FALSE`, VARA `LISTEN OFF`, and the equivalents) until it ends.

| Constraint | Consequence |
|---|---|
| One dial frequency per receiver | Modems on *different* frequencies (Net 105 on 14.105 vs a Winlink/ARDOP frequency elsewhere) need a **schedule** (CAT QSY) or **another receiver**: the **SDRplay** can watch several HF frequencies at once and the FT-991A QSYs to answer (the original spec's T/R-switch design, iteration 2) |
| Shared passband | Wide modems (VARA 2300, ARDOP 2000) overlap packet's 1600/1800 Hz tones. Each modem's busy detector has to hold off for the others' signals |
| Pi 4 1 GB | Direwolf ×3 + JS8Call + ARDOP is plausible; **Mercury** (OFDM) and **VARA** (Windows-only: Wine/box86 on ARM) are too heavy. HF multi-modem belongs on Pi B or a small PC |
| Part 97 | 14.105 is inside the §97.221(b) segment: auto-answering any of them is fine there, within the 2.8 kHz HF data bandwidth. HAMLET profiles prefer **open, documented modems** (packet, ARDOP, Mercury, XARA) |

HAMLET sits above all of them through their TCP interfaces (Direwolf AGW/KISS, ARDOP host ports, VARA/XARA 8300/8301, Mercury's TNC interface), so each is just another binding.


### Decision (2026-12-19): packet via Direwolf only, for now

SDRplay "listen wide, answer narrow" is the later step:

1. SDRplay slices (e.g. 14.105, 7.104 Net 40, 10.144 Net 30) feed **receive-only Direwolf channels**.
2. HAMLET sees a connect request (SABM) to `W4ERJ-7` on a slice and, if the FT-991A is free (TX arbiter), **QSYs it by CAT** to that frequency and mode.
3. **AX.25 retries do the hand-off:** the caller's first SABM was heard on the SDR channel, which can't answer. The caller repeats after FRACK (seconds), and now the **FT-991A's own channel**, on frequency, hears it and answers. The whole session then runs on the FT-991A. (Direwolf can't split one connected session across an RX-only and a TX channel.)
4. Connectionless traffic (APRS-style UI, beacons) needs no hand-off: QSY, send, return.
5. The FT-991A stays put while a session is active; calls on other slices meanwhile get "busy" or are left for a retry.
