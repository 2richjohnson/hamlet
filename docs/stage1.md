# Stage 1 — Packet Microsite + APRS Advertising (draft)

!!! note "Draft"
    Proposed scope for stage 1, still being worked out. Nothing here is decided yet.

## Goal

Another ham **connects to my station over packet (and later VARA FM)** and browses a small text
microsite with numbered menus. The station **advertises itself on APRS** so people know it's there.

### Step-up ladder (proposed)

| Step | Caller needs | Experience |
|---|---|---|
| **1a. APRS on the microsite freq** | Any APRS radio (TH-D74/D75, FTM-400, APRSdroid…) | Beacon or message → summary "page" as APRS messages |
| 1b. Packet connected mode | TNC + terminal | Numbered text menus |
| 1c. VARA FM / XARA | VARA-compatible modem + client | Faster text, files later |

## 1a — APRS "try it" mode

**Idea:** the caller changes their APRS frequency to the microsite frequency and either beacons normally
or messages the node. The node replies with a short summary as APRS messages, which their radio displays.
This is the lowest-friction way to get people to try it.

```mermaid
sequenceDiagram
    participant C as Caller (APRS radio)
    participant N as N0CALL-10 (Direwolf + engine)
    Note over C: QSY APRS to microsite freq
    C->>N: normal position beacon (not addressed to N0CALL)
    N->>N: new caller? rate limit OK?
    N->>C: :KD4XYZ-9 :N0CALL microsite! 1=News 2=WX 3=Msg{01
    C-->>N: ack01
    C->>N: message to N0CALL-10: "1"
    N->>C: :KD4XYZ-9 :NEWS: Testing 70cm pkt on FT-991A. 0=Menu{02
    C-->>N: ack02
```

**Two triggers:**

- **Beacon heard → welcome card** (the gimmick). On a non-APRS frequency, the only reason to beacon there is to reach us,
  so it's effectively an interrogation. Reply **once per callsign per session** (e.g. 30 min), or a mobile beaconing every minute gets spammed.
- **Message to N0CALL-10 → menu navigation.** `?` / `MENU` / `1` `2` `3` / `0` back / `MSG <text>` leave a message.
  This uses the `aprs_cards` tier of `site.yaml`.

**Why this is nice:**

- It **solves the single-radio problem.** APRS packets (no connection) and connected packet sessions share one frequency
  through one Direwolf, so the node never needs to hear 144.390. Advertising on 144.390 / APRS-IS is just a
  "come over to 145.xxx" pointer.
- Direwolf already decodes these packets and handles the acks; the engine just parses the messages and the replies.
- Caller self-selects: radios that can't message still get the welcome card.

**Gotchas:**

- 67 characters max per message; keep a "page" to **1–3 cards** sent one at a time, each waiting for its ack
  (retry ~3× then give up).
- De-duplicate repeats (same packet heard directly and via a digipeater). Send our replies **without a digipeater path** (simplex, local only).
- Radios differ in how well replies work (D74/D75/FTM-400 good; some HTs can display but not compose).
- Every reply carries our callsign in the AX.25 header, which covers ID. Automatic control on VHF is fine.
- Don't iGate the microsite frequency to APRS-IS by default (keeps test chatter off aprs.fi). Revisit later.
- Optional low-rate APRS bulletin (`BLN1`) on the microsite freq as a "front page" with zero interaction.

### Touch-tone (DTMF) navigation

**Idea:** the menu arrives as an APRS message, and the caller answers with **touch tones** instead of
composing an APRS reply. This helps the radios that can display APRS messages but are awkward to reply from.

**Direwolf supports it:** `DTMF` in a channel's config turns on the decoder. Decoded sequences (ending with `#`)
are delivered to AGW clients, the same interface we'd use for connected packet. Direwolf's sample app
`ttcalc` does exactly this (hear `2*3*4#`, respond). So DTMF is just another input to the engine.

**Problem: DTMF has no callsign.** We need to know whose session the tones belong to. Options:

| Option | How | Trade-off |
|---|---|---|
| A. Session code (preferred) | Welcome card includes a 2-digit code: `TT: 42*<n>#` → `42*1#` = caller 42 picks 1 | Works with several callers at once; a little more typing |
| B. Single active session | Accept bare `1#` only when exactly one APRS session was active in the last ~2 min | Simplest; ambiguous if two callers overlap, so fall back to A |
| C. APRStt callsign encoding | Caller keys their callsign in APRStt two-key format | Faithful to the standard, but too much typing |

**How replies go back:**

- **APRS message to the session's callsign.** Data emission, so automatic control is fine on VHF (§97.221).
- **Synthesized voice** via Direwolf `SPEECH` (espeak). This would open the site to *any* FM HT, even with no APRS. But see the warning.

!!! warning "Part 97 check: voice / Morse replies"
    My reading: automatic control is only allowed for station types Part 97 names (§97.109(d)). Those are repeaters,
    beacons, auxiliary stations, and RTTY/data emissions (§97.221). An automatic **voice** (or MCW) responder on simplex
    doesn't seem to fit, so voice replies would probably need a control operator present (local/remote control).
    APRS-message replies don't have this problem. Verify before enabling voice.

**Other notes:**

- Sequences must end with `#` to cut down false triggers. Time out a half-entered sequence after ~10 s.
- The caller sends tones by keying up on FM voice on the microsite frequency. D74/D75 and FTM-400 (DTMF mic) can do this.
- Card example (fits 67): `N0CALL site 1=News 2=WX 3=Msg. Reply # or DTMF 42*n#`

## What the caller sees (1b packet)

Most callers will only have a **plain terminal** (a TNC terminal program, a radio's built-in TNC, QtTermTCP, Outpost…),
so stage 1 is a text, Gopher-style site. The "menu" tier of the content tree *is* the stage 1 product.

```text
*** Connected to N0CALL-7
N0CALL RF Microsite - South Carolina (EM94)
 1 Station news
 2 Weather
 3 Leave a message
 B Bye
N0CALL-7>
```

## Plumbing

### How does a packet user actually connect?

Not with an email client: Pat and Winlink Express only speak the Winlink mail protocol. A packet caller needs a
**terminal**, the packet equivalent of telnet. They type `C N0CALL-7`, then read and type plain text.

| Caller setup | What they run | Notes |
|---|---|---|
| Hardware TNC (KPC-3+, TNC-X, MFJ…) | Any serial terminal (PuTTY, minicom) | Native `cmd:` prompt, so `C N0CALL-7` just works |
| Radio with a built-in TNC (TM-D710, TH-D74/D75) | Serial/BT terminal, or KISS + a terminal app | D74/D75 TNC is KISS-only, so it needs an app on top |
| Soundcard (Digirig, SignaLink…) | Direwolf or UZ7HO soundmodem **+ a terminal app** | Terminal apps: **QtTermTCP** (Win/Linux/Mac/Pi), EasyTerm, Paracon, Linux `axcall` |
| **Their local packet node** (BPQ, JNOS, XNET…) | Telnet/terminal into their node, then `C N0CALL-7` | Can reach us **through the node network**, not just simplex |

QtTermTCP (by G8BPQ) can also connect through **VARA**, so it may answer the open "what client for 1c?" question.
To verify.

### Option C: our own client/server app (current direction)

See **[Microsite Client](client.md)**: a downloadable app that talks to the caller's modem and shows microsites in their browser.

### Option A: Direwolf only (engine speaks AGW)

```mermaid
flowchart LR
    C["Caller terminal"] <-->|"AX.25 145.030"| DW["Direwolf"]
    DW <-->|"AGW"| E["Engine<br/>(APRS + DTMF + connected)"]
```

The smallest stack. But only direct simplex callers can reach it, there's no VARA/XARA, and we write the session handling ourselves.

### Option B: LinBPQ node + engine as a plain TCP text app (rejected: too clunky)

```mermaid
flowchart LR
    C1["Simplex caller<br/>(TNC + terminal)"] <-->|"AX.25"| DW
    C2["Caller via node network<br/>(NET/ROM hops)"] <-->|"AX.25"| DW
    C3["XARA / VARA FM caller"] <-->|"VARA"| X["XARA"]
    DW["Direwolf<br/>(soundcard modem)"] <-->|"KISS"| BPQ["LinBPQ node<br/>N0CALL-7"]
    X <-->|"VARA TCP :8300"| BPQ
    BPQ <-->|"'SITE' application<br/>→ localhost TCP"| E["Microsite engine<br/>(line-based text server)"]
    DW <-->|"AGW"| A["Engine APRS + DTMF<br/>(stage 1a)"]
    L["LAN telnet / web"] -.-> BPQ
```

- **LinBPQ owns the link layer**: AX.25 connected mode, NET/ROM node routing, **VARA/XARA ports**, and a LAN telnet port for testing.
  Callers connect to the node and type `SITE` (an *application* alias), or connect straight to an app callsign such as `N0CALL-7`.
- **The engine becomes a simple line-based TCP server.** We can build and test it with `telnet`/`nc` on the Ubuntu host, no radio needed.
  The same engine then serves packet, node-network and XARA callers with no extra code.
- **Direwolf stays** as the soundcard modem (KISS to LinBPQ) and also feeds the engine's APRS/DTMF handling over AGW.
  Direwolf accepts several clients at once.
- Bonus: the node gives callers the standard node commands (`MHEARD`, `NODES`…) for free. LinBPQ also has a BBS and chat if wanted later.
- Cost: LinBPQ's config file (`bpq32.cfg`) has a reputation for being fiddly. TARPN (a Pi + LinBPQ packet
  network based in North Carolina) has done this many times. **Worth contacting them:** an existing regional network could carry callers to us.
- ⚠️ Keep LinBPQ telnet **LAN-only**. Internet telnet users reaching RF raises third-party traffic and control questions.

### Original single-Direwolf sketch

```mermaid
flowchart LR
    Caller["Remote ham<br/>(terminal + TNC)"] <-->|"AX.25 connected mode<br/>145.030 1200bd"| Rig[FT-991A]
    Rig <-->|USB audio| DW["Direwolf<br/>(AX.25 data link)"]
    DW <-->|"AGW API"| Eng["Microsite engine"]
    Eng --- DB[("site.yaml + inbox")]
    LAN["LAN browser"] <-->|HTTP| Eng
    Eng -.->|"beacon schedule"| Adv["APRS advert"]
```

- **Direwolf** handles AX.25 connected mode (connect, retries, acks, disconnect). The engine is
  only a text application on top of it, through Direwolf's AGW interface.
- Alternative: **LinBPQ** as a full packet node with the microsite as an attached application.
  It does more, but there's more to configure.
- **VARA FM via XARA** (stage 1b): see [VARA / XARA](#vara-xara) below.

## VARA / XARA

**XARA** is an open-source (MIT, Rust) modem for Linux that is compatible with VARA HF 4.9.0 and VARA FM 4.4.0.
It is a drop-in replacement for Windows VARA and uses the **same TCP ports**, so Pat, LinBPQ, Winlink Express and VarAC work with it.

| | |
|---|---|
| Ports | command **8300** (data 8301, as in VARA), KISS TCP **8100**, optional web UI |
| Modes | `--hf 500/2300/2750`, `--fm narrow/wide` |
| PTT | serial RTS/DTR, CM108 GPIO, **hamlib rigctld** (fits our arbiter), VOX |
| Speed | low speed by default; full speed needs a VARA registration plus a `registered` build |
| Extras | FM digipeating (`--digi CALL`), `xara-monitor` passive HF monitor |
| DigiPi | DigiPi 2.3-Beta integrates it |

!!! warning "Project status risk"
    The original repo (`github.com/x0rro/xara`) was **withdrawn by its anonymous author** in Nov 2026.
    Development continues only in community forks (e.g. `github.com/9M2PJU/xara`).
    VARA itself briefly shipped a change that would have stopped it working with older versions on 2027-01-01, and then reverted it.
    The protocol could still move.

**Design consequence:** the engine should talk the **VARA TCP API**, not "XARA" specifically.
Then real VARA (Wine), XARA, or the other open modems that use the VARA socket (Data2G, Aether HF)
are interchangeable behind it. Direwolf AX.25 is a separate, second link adapter.

Callers need VARA FM or XARA plus a client that speaks the VARA TCP API (terminal/chat software, not only Winlink).

Sources: [9M2PJU/xara README](https://github.com/9M2PJU/xara) ·
[OH8STN: VARA or XARA](https://oh8stn.org/blog/2026/11/10/vara-or-open-source-xara-what-do-you-think/) ·
[Island Magic: Open protocols](https://islandmagic.co/notes/open-protocols)

## Advertising on APRS

Example beacon (status / comment):

```text
N0CALL-10>APDW17:>RF microsite! Set APRS to 145.030MHz & beacon or msg N0CALL-10
```

- Direwolf can send scheduled beacons itself (`PBEACON` / `OBEACON`), so stage 1 needs no code for this.
- Conservative interval (e.g. every 30 min) to avoid adding congestion to 144.390.
- Possibly also answer an APRS message `?` / `INFO` with the connect instructions (later).

### ⚠️ Single-radio problem

The FT-991A can't listen on 144.390 (APRS) and 145.030 (microsite) at the same time.

| Option | Pros | Cons |
|---|---|---|
| A. Briefly change to 144.390, beacon, change back | One radio, simple | Deaf to the node during the beacon; needs CAT control and a TX lock |
| B. Beacon to the APRS internet network (APRS-IS) only, no RF | Zero RF conflict, shows on aprs.fi | Only reaches people looking online, and needs internet |
| C. Second radio for APRS (cheap HT + Digirig) | Clean separation | Extra hardware |
| D. Run the node on 144.390 | — | **No.** Connected sessions don't belong on the APRS channel |

Leaning: **A + B** for stage 1, C later if it catches on.

## Hosts

```mermaid
flowchart LR
    subgraph U["Ubuntu host (192.168.1.211)"]
        Docs["Design notes (this site :8000)"]
        Dev["Dev + tests + loopback simulator<br/>(Hermes / Claude Code)"]
    end
    subgraph P["Raspberry Pi (station)"]
        DW["Direwolf<br/>APRS + AX.25 + DTMF"]
        Eng["Microsite engine + LAN UI"]
        X["XARA (stage 1c)"]
        Rig["rigctld"]
    end
    FT["FT-991A"]
    Dev -->|"git push / ssh deploy"| Eng
    P <-->|"one USB cable:<br/>audio codec + CAT serial"| FT
    Phone["LAN phone / PC"] --> Eng
    Phone --> Docs
```

- **Pi = the whole station:** Direwolf, the microsite engine and its LAN UI, rigctld, and later XARA.
- **Ubuntu host = workshop:** these notes, the code repo, tests, and the radio-free simulator. Deploy to the Pi over SSH.
- **Base OS options:** plain Raspberry Pi OS (Lite, 64-bit) plus our own setup, or **DigiPi** (ships Direwolf, XARA in 2.3-Beta,
  Pat, etc.). DigiPi gets you on air fast, but it's opinionated and its services may fight ours for the radio.
- Pi notes: SD cards wear out under constant SQLite and log writes, so prefer a USB SSD or keep logs in RAM. Use a solid power supply.
- [x] Pi model: **Pi 4, 1 GB.** Fine for Direwolf + engine. XARA should run, but **build it on the Ubuntu host
      (cross-compile for aarch64)**; a Rust build will struggle in 1 GB.
- [x] OS: **Raspberry Pi OS Lite 64-bit** (no desktop). DigiPi is great as delivered; a clean install keeps our stack predictable.
- [x] SSH: key-based from the Ubuntu host (`hermes@rf-microsite-dev`).

### Pi setup checklist

- [ ] Raspberry Pi Imager → **Raspberry Pi OS Lite (64-bit)**
- [ ] Imager settings: hostname (e.g. `rfpi`), username, Wi-Fi or **wired Ethernet (preferred)**, locale/timezone
- [ ] Services: enable SSH → **public-key only**, paste the dev host's key
- [ ] Boot, then give the agent the IP / hostname and username
- [ ] Agent: updates, Direwolf from apt, set up audio/CAT for the FT-991A, receive-only logging on 145.030

## Out of scope for stage 1

HF, JS8/PSK/CW responders, SDRplay, remote dial-out browsing, full hypertext client.

## Open questions

- [x] What is "XARA"? Open-source VARA-compatible modem (see above).
- [ ] Which XARA fork to track, and does it interoperate with current VARA FM releases?
- [ ] Which terminal clients can callers use over VARA FM for a text session?
- [ ] Part 97 §97.309: VARA's protocol isn't officially published. Do XARA's public source and the leaked spec count as public documentation?
- [ ] 1200 bd (universal, slow) vs 9600 bd (the FT-991A supports it, but fewer callers can)?
- [ ] **Frequency: 145.030 MHz (leading candidate).**
    - ARRL 2m plan: 145.01/.03/.05/.07/.09 are the packet channels; *"automatic/unattended operations should be conducted"* there.
      145.01 is set aside for inter-LAN use (locally it's the Winlink frequency), and the rest are *"determined by local user groups."*
    - 145.030 is next to the local Winlink 145.010 with 20 kHz spacing. That's fine, and packet users will already know it.
    - [ ] Listen on 145.030 for a few days (Direwolf can log everything it hears) to confirm it's quiet.
    - [ ] Ask the local Winlink / ARES folks if 145.03 is spoken for, and check with SERA (the coordinator for SC).
    - [ ] DTMF tones are short bursts of FM voice on a packet channel. Probably fine at this volume, but mention it when asking.
- [x] Direwolf AGW vs LinBPQ node? **Not LinBPQ.** Our own app instead: see [Microsite Client](client.md).
- [ ] Contact TARPN / local node operators: is there a node network nearby we could link into?
- [ ] Verify QtTermTCP's VARA support works with XARA.
- [ ] Is anyone local actually on packet? (Check aprs.fi / local club.)
- [x] Port clash: resolved. Direwolf runs on the Pi; the docs site stays on the Ubuntu host.
