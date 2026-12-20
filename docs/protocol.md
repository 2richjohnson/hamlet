# HAMLET Protocol: Principles & Design (draft)

!!! note "Noodling"
    An architecture and protocol that **doesn't depend on our software**. Our app becomes one reference implementation among many.
    Name: **HAMLET** (optional backronym: *HAM Local Exchange & Transport*).

## Why this framing

APRS succeeded because Bob Bruninga (WB4APR, SK) published **conventions**, not a program. Formats were short enough to read on a
radio's front panel, and any software or radio that followed them could take part. His **Universal Ham Radio Text Messaging Initiative**
(2010) wanted *"Send/RX anytime, anywhere, any device by callsign"* across the many separate ham messaging systems, joined through the APRS-IS internet backbone.

HAMLET is the **RF-only, any-mode** complement to that idea: one microsite, messaging and presence convention that rides on APRS, JS8, packet,
Mercury/VARA-style ARQ, keyboard modes and even CW, with no internet required.

## The idea in one picture: every station is a hamlet

The **microsite is the heart of HAMLET.** It's the modern successor to the packet BBS. Each station runs a *hamlet*: a small
place other hams **visit**, whatever mode they arrive by.

| Old BBS | Village | In HAMLET |
|---|---|---|
| The BBS you connect to | The hamlet you visit | **The station's microsite**: "visit N0CALL's hamlet" |
| Main menu, bulletins, files | The notice board | Site pages, served at the size each mode fits: full page, menu, APRS card, CW |
| Personal mail | The post office | Mailbox, try-live-then-store delivery, receipts |
| Who's online, chat | The village square | Presence (`QRV`) and rendezvous (`CALL` / `SKED`), so people meet and talk directly |
| BBS-to-BBS forwarding | The roads between villages | Hub links: HF long haul, gateways into BBS networks |
| White Pages | "Where does so-and-so live?" | `WHERE`, `HOME` and `GATEWAY` records |

What's modern about it, compared with a classic BBS:

- **Any mode in.** A BBS needed connected packet. A hamlet can be visited by APRS message, JS8, packet, Mercury, Meshtastic, or CW by ear.
- **Pages that fit the link.** The same notice board is one card on an APRS radio, a numbered menu in a terminal,
  and a real page with links in a browser client.
- **Mail that finds people.** It doesn't wait for a login: it tries to deliver live and pushes when the addressee is heard.
- **People before messages.** The square is for meeting on the air; the post office is the fallback.

## Ten principles

1. **The callsign is the address.** Everything else (hub, route, mode) is a hint.
2. **Human-readable first.** If an operator can't read it on a front panel, a waterfall decode or by ear, it's wrong.
   Machines parse the *same* text.
3. **Conventions, not software.** Every basic action must be possible by hand, with software hams already run.
4. **Degrade, don't exclude.** Every page and message has a form that fits 67 characters and a form that fits a CW exchange.
5. **Store-and-forward is normal; live is a bonus.** Paths come and go. Each hop keeps custody until the next hop confirms.
6. **Receipts, not hope.** Senders learn what happened: forwarded, stored, delivered or expired.
7. **Reuse what works.** APRS messaging, JS8 directed messages, packet-BBS hierarchical addresses and White Pages, the ARRL radiogram,
   gemtext. Bridge to them; don't replace them.
8. **Announce yourself; others cache it.** Presence is cheap, plain text and expires on its own.
9. **Part 97 by design.** Plaintext, publicly documented, identified, aware of automatic control and third-party traffic. No encryption, ever.
10. **The spec is the product.** A short plain-text spec with test vectors. Any program that passes them is a HAMLET implementation.
11. **People talk to people.** The network's first job is to help two hams **find each other and meet on the air**.
    Messages are the fallback, not the goal. *Introduce, don't intermediate.*
12. **Open to any protocol.** Bindings are a public, open registry. Anyone can add a mode (Meshtastic, LoRa APRS, D-STAR data…)
    by writing down how the envelope rides it.
13. **Off-grid first.** Nothing in the critical path needs the internet, a central server or mains power.
    Internet links are an optional accelerator, like an APRS iGate.
14. **Use what's local.** Every area has its own strengths: a BBS network, a Winlink RMS, a busy APRS digi, a Meshtastic mesh.
    HAMLET ties into them; it doesn't build parallel ones.
15. **Quiet by default.** A hamlet beacons **only where beaconing is the channel's culture** (APRS, Network 105, local packet channels whose stations already beacon),
    at no more than the local norm.
    Everywhere else it is **answer-only**: it transmits only when someone talks to it. It's advertised *from* the beacon channels.
16. **Thin waist, open edges.** HAMLET requires very little. Everything above and below a tiny shared core (directories,
    message formats, page formats, modes, routing) is a **swappable extension**. Better ideas plug in next to old ones.
17. **Bind by configuration, not by code.** HAMLET never depends on one particular program. Outside software
    (TNCs, modems, chat programs, rig control) is reached through a small set of **documented interfaces**, and a
    specific program is chosen and described in **configuration** (a profile file), not in HAMLET's code. Swapping
    JS8Call for JF8Call, or Direwolf for another KISS TNC, is a settings change. See [Interfaces](interfaces.md).

## Extensibility: thin waist, open edges

HAMLET should be **descriptive, not prescriptive**. Like the internet's "hourglass" (lots above IP, lots below, very little *in* it),
the shared core is tiny, and everything else is an extension anyone can write, try on the air and replace.

```mermaid
flowchart TB
    subgraph Top["Open: services & formats (swappable)"]
        T1["page formats<br/>gemtext · menus · ???"] --- T2["message formats<br/>short · radiogram · B2F · ???"] --- T3["directories<br/>QRV cache · White Pages · ???"] --- T4["routing / delivery<br/>try-live · flood · scheduled · ???"]
    end
    subgraph Waist["Thin waist (the only required part)"]
        W["callsign addressing · human-readable baseline · CAPS · must-ignore · Part 97 invariants"]
    end
    subgraph Bottom["Open: bindings (swappable)"]
        B1["APRS"] --- B2["JS8"] --- B3["AX.25"] --- B4["Mercury / VARA-TCP"] --- B5["Meshtastic"] --- B6["CW"] --- B7["next new mode"]
    end
    Top --> Waist --> Bottom
```

### The whole required core

| Required | Why |
|---|---|
| **Callsign addressing** (`CALL[-SSID][@WHERE]`) | Everyone can name everyone. *How* `@WHERE` is resolved is an extension |
| **A human-readable baseline**: `?`, `MSG <call> <text>`, `R`, `QRV …`, `WHERE <call>` | So any operator or Level 1 app can always use any hamlet, whatever else it supports |
| **`CAPS`**: say what you support | So extensions can be discovered and negotiated instead of assumed |
| **Must-ignore**: unknown commands, fields, lines and records are ignored, never errors | Old nodes keep working while new things are tried next to them |
| **Part 97 invariants**: plaintext, **publicly documented before use**, identified | Not negotiable. Everything else is |

That's it. **The directory, message format, page format, routing and every binding are profiles,** including the ones described on this page.

### Profiles & names

Every swappable piece is a named, versioned profile:

```text
page:gemtext/1      page:menu/1          msg:short/1      msg:radiogram/1     msg:b2f/1
dir:qrv/1           dir:wp/1             route:trylive/1  bind:aprs/1         bind:js8/1
bind:mercury/1      bind:meshtastic/1    x-N0CALL-fastdir/0                    # experimental
```

- **Experimental profiles are prefixed with the inventor's callsign:** `x-<CALL>-<name>`. No permission is needed, and names can't collide.
  APRS did the same: its *user-defined data format* (`{` + experimenter ID) let anyone try new packet types without breaking anyone.
- **Profiles version independently.** A new directory doesn't bump the message format, and nothing bumps the core.

### Discovering & negotiating: `CAPS`

Like SMTP's `EHLO`, a station says what it speaks: in a session, in its `GATEWAY` record or in a beacon.

```text
CAPS N0CALL-7 page:gemtext/1,menu/1 msg:short/1,radiogram/1 dir:qrv/1,wp/1 x-N0CALL-fastdir/0
```

Two stations use the **best profile they share**. With nothing in common, they fall back to the human-readable baseline,
which always works.

### Swapping the directory with minimal disruption

The core defines the **questions**, not the mechanism:

| Question | Baseline command |
|---|---|
| Where/how can I reach this call? | `WHERE <call>` |
| Where should mail for this call go? | `HOME <call>` |
| I'm on the air here, until then | `QRV …` |

Any directory profile (`dir:qrv`, `dir:wp`, a future `x-W3ABC-dht`) answers those same questions. A hamlet can run **several at once**.
Answers say which profile and how fresh they are, and the node uses the best. A better directory spreads one node at a time,
the old one fades out, and **users never notice** because they keep typing `WHERE W3ABC`.

The same pattern applies to everything else:

- **Message formats:** the envelope carries `FMT`. Routers move messages **without needing to understand the body**, and only edges convert, when needed.
- **New digital modes:** a binding is just a short document: framing, max size, acks, how ID is carried, legal notes.
  The router only cares about **link properties** (size, reliability, latency, bandwidth), not the mode's name.
- **Page formats:** a client asks for what it can render and the hamlet serves the closest it has; the 67-char card and menu always exist.

### The registry: open, and it doubles as Part 97 documentation

- A public, plain registry (e.g. a git repo of short text files): **one page per profile**, first come first served, no gatekeeping.
- **Registering *is* publishing.** Part 97 requires codes to be publicly documented (§97.309(a)(4)) and messages not to be obscured (§97.113(a)(4)).
  A registry entry written *before* going on the air covers that, even for experiments.
- **Graduation, IETF-style ("rough consensus and running code"):** an `x-` profile becomes a common name once **two independent implementations**
  interoperate on the air. Nothing is ever *required* to graduate.

## Layers

```mermaid
flowchart TB
    S["<b>Services</b><br/>microsite pages · messages · receipts · presence / directory"]
    V["<b>Envelope &amp; addressing</b><br/>CALL@HUB · message ID · TTL · trace · tiers"]
    B["<b>Mode bindings</b><br/>how the envelope rides each mode"]
    M["<b>Existing modes &amp; modems (unchanged)</b><br/>APRS · JS8Call · AX.25 · Mercury/VARA ARQ · KISS · PSK/RTTY/FSQ · CW"]
    S --> V --> B --> M
```

Only the top two layers are new. Bindings are thin mapping rules. Nothing below them changes.

## Conformance levels (APRS-style)

| Level | Who | Needs new software? | Can… |
|---|---|---|---|
| **0 Operator** | A human with any text mode, including CW by ear | No | Read menus, send `MSG W3ABC ...` by hand, announce `QRV` |
| **1 Existing app** | Unmodified APRS radio, JS8Call, packet terminal, fldigi | No | Everything in Level 0 with native features: APRS acks, JS8 store-and-forward |
| **2 Node** | Automated station: microsite + mailbox | Yes (*any* implementation) | Serve tiered pages, accept/store messages, try-live-then-store, answer `WHERE` |
| **3 Hub** | Node with a long-haul link | Yes (*any* implementation) | Forward between nodes, keep custody, exchange directory updates |

**Levels 0 and 1 cover nearly every ham on the air today.** Only people who choose to run nodes or hubs need anything new, and
they could build it as a Direwolf script, a LinBPQ app, a JS8Call plug-in or our app.

## Addressing

```text
W3ABC                                   # callsign only → directory lookup
W3ABC@K3HUB                             # via a known hub/node
W3ABC@K3HUB.#WPA.PA.USA.NOAM            # packet-BBS hierarchical address (HA): routes with existing BBS mail
```

- **Compatible with packet-BBS hierarchical addresses and White Pages (WP).** FBB, BPQ and JNOS BBSes already route
  `CALL@BBS.#REGION.STATE.COUNTRY.CONTINENT` and keep a **WP database of each callsign's home BBS**, the MX-like record we need.
  HAMLET nodes can exchange mail with that network instead of competing with it.
- **Well-known service names** (like APRS's `EMAIL`, `WHO-IS` and `ANSRVR`), answered by any node:
  `INFO` (site menu), `MAIL` (my mailbox), `WHERE` (directory), `QRV` (presence).

## Message envelope

*These are `msg:short/1` and `msg:radiogram/1`, the first message profiles, not the only possible ones.*

**Short form** (fits APRS, JS8, keyboard modes and CW; the node fills in the rest from the link):

```text
MSG W3ABC@K3HUB ARE YOU OK AFTER STORM
```

**Full form** (node ↔ node), in the same structure as an ARRL radiogram so the two convert cleanly:

```text
HAMLET/1 MSG
ID     N0CALL.261218.012          # origin.yymmdd.serial: dedupe key
FROM   N0CALL@N0CALL-7
TO     W3ABC@K3HUB
PREC   R                           # radiogram precedence R / P / W / EMERGENCY
TTL    72H
TRACE  N0CALL-7 K3HUB              # custody chain, loop prevention
CHECK  5                           # radiogram word count
BODY   ARE YOU OK AFTER STORM
END
```

**Receipts** are messages too:
`RCPT N0CALL.261218.012 DELIVERED K3HUB 2102Z APRS` (or `FORWARDED`, `STORED`, `EXPIRED`).

## Presence & directory

*This section describes the first directory profiles, `dir:qrv/1` and `dir:wp/1`. Others can replace or sit alongside them (see [Extensibility](#extensibility-thin-waist-open-edges)).*

**Presence: one line of plain text, placed in any free-text field** (APRS status/comment, JS8 heartbeat text, a CW `QRV` call):

```text
QRV <mode> <freq> [TIL <hhmm>Z] [@<node>]
QRV CW 7.045 TIL 2100Z @N0CALL-7
QRV APRS 145.030MHz @N0CALL-7          # APRS frequency format per the APRS FREQ convention
```

- Any station that hears a `QRV` line **may cache it until `TIL`** (default: 2 h).
- **`WHERE <call>`** sent to any node returns the freshest cached QRV, the HOME record and the last time heard.
- **HOME** records = packet-BBS **WP** semantics (the user sets their home node; others pick it up from message headers and updates).
- Nodes exchange directory changes **at the end of forwarding sessions**. That's FBB's nightly WP update idea, kept small because HF is precious.

## Microsite pages

- **On-air page format: gemtext.** It's plain text a human reads easily, and `=>` lines are links a client can render.
- **Menu convention** for interactive sessions: numbered choices, `0` back, `?` help, `B` bye. Same on every node.
- **Inverted-pyramid tiers** (one way to write a page once):
    - **Line 1 (≤ 67 chars)** is the page's APRS card.
    - **The first ≤ 12 words** are its CW form.
    - The **rest** is the full page.

  Explicit per-tier overrides are allowed when the automatic cut reads badly.

```text
# NEWS: Testing 70cm pkt + Mercury HF this week. 0=Menu
Testing 9600 bd on 70 cm and Mercury on 40 m this week. Reports welcome.
=> 1 Mercury test schedule
=> 0 Main menu
```

## People first: rendezvous

Like Bruninga's **AVRS** idea for voice ("only a callsign is needed to establish text or voice contact"), the core service is an
**introduction**, not a relay:

```mermaid
sequenceDiagram
    participant Me as N0CALL (Johnston SC)
    participant Net as HAMLET nodes / hubs
    participant W as W3ABC
    Me->>Net: CALL W3ABC  (QRV CW 7.045 or SSB 7.185, next 2 h)
    Net->>Net: WHERE W3ABC? → last heard via K3HUB on APRS
    Net->>W: APRS msg: N0CALL wants a QSO. QRV CW 7.045 til 2100Z. Reply Y/N/SKED
    W-->>Net: Y
    Net-->>Me: W3ABC: Y, on the way
    Note over Me,W: The network steps out. They QSO directly, by voice, CW or keyboard.
    W-->>Net: (or) SKED 0100Z 3.580
    Net-->>Me: W3ABC proposes 0100Z 3.580
```

- **`CALL <call>`**: "I'd like to talk; here's where I am." Delivered live when possible, otherwise stored like a message.
- **`SKED <call> <time> <freq/mode>`**: propose a meeting; answers `Y` / `N` / a counter-proposal.
- **Messages** remain for when people can't meet: storms, schedules, emergencies.
- **Presence is opt-in.** A `QRV` line is an invitation to talk, not tracking.

## Mode bindings

| Mode | Link type | How HAMLET rides it | Acks | Level 1 users get… |
|---|---|---|---|---|
| **APRS message** | datagram + ack | Short form; long bodies split `1/3 2/3 3/3` | APRS ack | Menus and messages on any APRS radio |
| **JS8Call** | directed text | Maps onto JS8 `MSG` / `QUERY MSGS` / relay `>` | JS8 ACK | Native JS8 store-and-forward |
| **AX.25 connected** (TNC, AGW) | stream | Text session; menus, or `HAMLET/1 HELLO` to switch to full form | link layer | Terminal browsing |
| **VARA-style ARQ** (Mercury, VARA, XARA) | stream | Same as AX.25 session | modem ARQ | (hubs, fast nodes) |
| **KISS datagram** (Modem73, AX.25 UI) | datagram | One envelope per frame, with an HAMLET-level ack | app-level | — |
| **Keyboard** (PSK31, RTTY, Olivia, FSQ) | free text | Operator types the short form; node replies in menu tier | human | Chat-style access |
| **CW** | free text | Radiogram form, prosigns, confirmation echo | human | A CW-op microsite |
| **Meshtastic (licensed mode)** | mesh datagram | Short form as text messages. Licensed mode sends plaintext with a callsign (it also *signs* packets) | mesh ACK | Phone + LoRa node users |
| **LoRa APRS** | datagram + ack | Same as APRS | APRS ack | Cheap LoRa trackers |
| **Packet BBS user prompt** (FBB/BPQ/JNOS) | stream | The node logs in like a user: `SP W3ABC @ HA`, `L`, `R n` | link layer | The **existing BBS network** |
| **BBS forwarding** (FBB/B2 protocols) | stream | Node ↔ BBS mail exchange with HA routing + White Pages | protocol | (node operators) |
| *…open registry* | | Anyone can add a binding: describe framing, size limits, acks, ID and legality | | |

## Using what's local: gateways & the "local info" record

Each node advertises **what it can reach** in a `GATEWAY` record (in the spirit of Bruninga's *Local Info Initiative*, where
each area's APRS infrastructure advertised local resources):

```text
GATEWAY K4XYZ-7  BBS #NC.USA          via VARA-HF 3.597 / PKT 145.010   # into a regional BBS network
GATEWAY K4XYZ-7  WINLINK-RMS          via PKT 145.050
GATEWAY N0CALL-7 APRS 145.030 · HAMLET-HF 7.103 MERCURY · CW 7.045 (attended)
GATEWAY W4ABC-1  MESHTASTIC "Upstate SC" (licensed mode)
```

**Routing rule of thumb:** to reach someone, find the nearest gateway into *their* local network, then let that network's own rules carry the last leg.

### Example: Johnston SC → the North Carolina BBS network

The NC BBS networks are out of 2m range from Johnston, but most of NC is **NVIS range** on 80/40m:

| From Johnston SC to | Distance |
|---|---|
| Charlotte | ~178 km / 111 mi |
| Asheville | ~208 km / 129 mi |
| Greensboro | ~309 km / 192 mi |
| Raleigh | ~361 km / 224 mi |
| Wilmington | ~363 km / 225 mi |

```mermaid
flowchart LR
    Me["N0CALL<br/>Johnston SC"] -->|"NVIS 80/40m<br/>Mercury / VARA HF / HF packet"| GW["NC gateway<br/>(a BBS with an HF port,<br/>or an HAMLET node next to one)"]
    GW -->|"BBS forwarding<br/>HA + White Pages"| NET["NC BBS network<br/>(VHF/UHF backbone, nodes)"]
    NET --> U1["NC users on their<br/>home BBS"]
    NET -.->|"their local APRS / packet"| U2["W4??? on an HT"]
```

Three ways in, from easiest to most capable:

1. **As a user.** Connect over HF to an NC BBS that has an HF port, then read/send mail at its prompt. That's Level 0: possible today with a terminal.
2. **As an HAMLET node with a BBS binding.** Our node logs in or forwards on your behalf (`SP W3ABC @ HA`), on a schedule, and brings replies back.
   You never have to sit at the BBS prompt.
3. **As a forwarding partner.** Arrange with an NC sysop for BBS-to-BBS forwarding to your node. Your node then has a real
   hierarchical address and shows up in White Pages, so NC users can simply `SP N0CALL`.

Next real-world step: **find an NC BBS sysop with an HF port** (VARA HF, ARDOP or HF packet) willing to test.
TARPN (NC-based Pi + LinBPQ network) is a natural first contact.

## Off-grid by design

- **No internet in the critical path.** Directory exchanges, forwarding and delivery all happen over RF. Internet sync is optional.
- **Low power.** A Pi 4 plus a receiving radio idles at a few watts. Solar plus battery is practical for a node; HF transmit dominates the energy budget.
- **No central anything.** Any node can disappear; others keep their caches and queues.
- **Works with partial equipment.** Someone with only an HT still gets messages, introductions and presence through APRS or Meshtastic.

## Including people who aren't (yet) hams (Meshtastic-style)

Meshtastic's appeal is that *anyone* can join. Bridging non-licensed users onto amateur bands needs care:

- Messages from non-hams relayed over amateur RF are **third-party traffic**. That's OK in the US (and only to countries with agreements), and
  third-party traffic under automatic control is only allowed for data emissions (§97.115(c)).
- Bridge **only unencrypted** traffic (Meshtastic licensed mode, or channels with no key).
- No business content; the gateway station's licensee is responsible.
- A reasonable start: **licensed users only**, with a "visitor" mode later after a closer rules review.

## What's genuinely new

| Prior art | What it does well | What HAMLET adds |
|---|---|---|
| APRS messaging | Live, acked, on every APRS radio | Store-and-forward and long-haul beyond the local area |
| Universal Text Messaging Initiative (WB4APR) | Any system ↔ any system by callsign | The same goal **without the internet** |
| Packet BBS + HA + WP | Routed mail, home-BBS directory | Live last-hop delivery to HTs, presence, any mode (not only connected packet) |
| JS8Call relay / inbox | Robust HF store-and-forward | Same envelope across many modes |
| Winlink | Reliable email, gateways | Peer-to-peer, no central servers or internet |
| Radiogram / NTS | Universal, human-handled format | Automation where possible, humans where wanted |

**The new pieces are small:** (1) one envelope with an **open binding registry**, (2) **rendezvous** (`CALL` / `SKED`) plus
try-live-then-store, (3) the `QRV` presence line and `GATEWAY` local-info records, (4) the tiered page convention. Everything else is existing practice, written down together.

## Next steps

- [ ] Write the **core spec** (thin waist only: addressing, baseline commands, `CAPS`, must-ignore, invariants), *separately* from the profile docs.
- [ ] Set up the profile registry (a git repo) with the first profiles: `page:gemtext`, `page:menu`, `msg:short`, `msg:radiogram`, `dir:qrv`, `dir:wp`, `bind:aprs`, `bind:js8`.
- [ ] Write **HAMLET spec v0.1** as plain text (RFC-style): grammar (ABNF) for the short form, full form, `QRV`, `WHERE`, `RCPT`; test vectors.
- [ ] Decide the name. Check it doesn't collide with an existing protocol.
- [ ] Sanity-check the conventions with existing communities: APRS (aprssig), JS8Call, packet BBS sysops, NTS digital.
- [ ] Reference implementation = our app; a second, tiny one (e.g. a Direwolf + Python script for APRS only) proves it's really software-independent.

**Sources:** [Bruninga, Universal Ham Radio Text Messaging (slides)](https://slideserve.com/liam/aprs) ·
[Meshtastic ham (licensed) mode](https://meshtastic.org/docs/configuration/radio/user) ·
[FBB White Pages](https://www.f6fbb.org/fbbdoc/docwp.htm) · [Ohio Packet: BBS hierarchical addresses](https://ohiopacket.org/index.php/BBS_Hierarchical_Routing_Addresses) ·
[gemtext](https://geminiprotocol.net/docs/gemtext.gmi)
