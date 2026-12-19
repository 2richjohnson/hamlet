# Microsite Client: browser middleware (draft)

!!! note "Draft"
    Idea stage. Replaces the LinBPQ option. Nothing here is decided until it reaches the Decisions table.

## The idea

A small **downloadable app** that a ham runs next to their existing TNC or soundcard modem. It:

1. talks to the modem they already have (Direwolf, UZ7HO soundmodem, Modem73, XARA/VARA, a KISS TNC or radio),
2. "dials" a microsite by callsign over RF,
3. shows the result as **a normal web page in their browser** (`http://localhost:<port>`), with links, back button, bookmarks and an inbox.

**The same app runs the server side** (my station on the Pi). Anyone who downloads it to browse can also host their own microsite.
That's what makes it a network rather than one site.

```mermaid
flowchart LR
    subgraph Caller["Caller's PC / Pi / laptop"]
        B["Browser"] <-->|"HTTP localhost"| M1["Microsite app<br/>(browse mode)"]
        M1 <-->|"AGW · KISS · VARA TCP"| T1["Their modem<br/>Direwolf / Modem73 / XARA / TNC"]
    end
    T1 <-->|"RF · 145.030"| T2
    subgraph Station["My station (Pi)"]
        T2["Direwolf / Modem73 / XARA"] <-->|"AGW · KISS · VARA TCP"| M2["Microsite app<br/>(server mode)"]
        M2 --- S[("site content + inbox")]
        LAN["LAN browser"] <-->|HTTP| M2
    end
    P["Plain terminal caller<br/>(no app)"] -.->|"C N0CALL-7"| T2
```

## Transports (what "talks to the TNC" means)

| Modem / TNC | Interface | Reliable connection provided? | App must… |
|---|---|---|---|
| **Direwolf**, UZ7HO soundmodem | AGW TCP (:8000) | ✅ AX.25 connected mode | just send/receive text |
| **XARA / VARA FM/HF** | VARA TCP (:8300 cmd / :8301 data) | ✅ VARA's ARQ | just send/receive text |
| **Mercury** (Rhizomatica) | VARA-compatible TCP (:8300 / :8301), broadcast KISS (:8100) | ✅ adaptive ARQ | just send/receive text. **Same adapter as XARA** |
| **Modem73** | KISS TCP (:8001) + JSON control (:8073) | ❌ frames only | provide its own ARQ (AX.25 connected mode or a simple ARQ) |
| KISS TNCs / TH-D74/D75 / Direwolf KISS | KISS serial/TCP/BT | ❌ frames only | same as above |

So the app needs **three adapters (AGW, VARA, KISS)** plus one reliable-link layer for the KISS-only cases.
If that layer is standard **AX.25 connected mode**, plain packet terminals can still talk to it over KISS modems.

!!! info "Modem73: worth a serious look"
    Open source, Linux/Mac/Windows/**Android**. OFDM from ~790 bps to ~17 kbps in 2.4 kHz, plus robust HF modes.
    Works over **plain FM with no flat-audio mod** (an HT + AIOC cable is enough). KISS on :8001, JSON control on :8073.
    Its waveform only talks to other Modem73 stations, which is fine when both ends run our app.
    **Port clash:** it defaults to KISS :8001 like Direwolf, so change one if both run on the Pi.
    [modem73.app](https://modem73.app/) · [GitHub](https://github.com/RFnexus/modem73)

## Fast-tier modem comparison

| | **Mercury** | **Modem73** | **XARA** | 1200 AFSK (Direwolf) |
|---|---|---|---|---|
| Licence | GPL-3.0, Rhizomatica (HERMES project) | Open source (RFnexus) | MIT, **original repo withdrawn**, forks only | GPL, very mature |
| Built for | **HF** (FreeDV OFDM DATAC + LDPC, adaptive rungs down to an MFSK floor) | HF *and* FM (OFDM up to QAM4096, robust HF modes, MFSK) | VARA HF/FM-compatible | VHF FM |
| Speed over 2m FM | ~3.1 kbps (`qam16c2`); ~4.6 kbps in the **MercuryFM** fork | ~790 bps → **~17 kbps** in 2.4 kHz | VARA FM-class (low speed unless registered) | ~1.2 kbps raw |
| Reliable link built in? | ✅ ARQ, VARA-style TCP | ❌ KISS frames only, so the app adds ARQ | ✅ VARA-style TCP | ✅ via AGW connected mode |
| Talks on-air to | Mercury only (not VARA) | Modem73 only | VARA stations | everyone on packet |
| Ecosystem | Pat/Winlink (as "VARA HF"), LinBPQ, RMS Trimode, Reticulum; **in DigiPi (experimental)** | KISS apps, Reticulum, HamIRC; Android build | Pat, VarAC, LinBPQ; in DigiPi 2.3-Beta | everything |
| Pi 4 | OK; run with `-W 0` (no waterfall) to save CPU. Later builds report Pi Zero 2W ~25% CPU | OK (headless mode) | runs on Pi | trivial |
| Ports | 8300/8301, 8100, UI WebSocket 10000 | KISS 8001, control 8073 | 8300/8301, KISS 8100 | AGW 8000, KISS 8001 |
| **Digipeat / relay** | ❌ point-to-point only; multi-hop via JNOS, BPQ or Reticulum on top | ❌ modem only; frames could be relayed by software above it | ✅ `--digi CALL` (VARA FM-style, up to 2 hops) | ✅ standard AX.25 digipeating (Direwolf) |
| Gotchas | **Optional session encryption (1.9.27+), must stay OFF** under Part 97. Versions often break compatibility (1.9.27 ≠ 1.9.26), so both ends must match | Port clash with Direwolf | repo risk | slow |

**Take-aways**

- **Mercury and XARA share the VARA TCP interface,** so one app adapter covers both, plus real VARA, Data2G and Aether HF.
  (They clash on ports, so run one at a time on the Pi.)
- **Mercury is the natural HF tier.** Adaptive ARQ that holds up in fading and noise is exactly what a later HF/NVIS regional microsite needs.
  Over 2m FM it works, but its waveforms are HF-tuned (~3 kbps).
- **Modem73 is the faster FM option** but needs our own ARQ on top.
- Mercury's **broadcast KISS port (8100)** could carry a periodic "front page" broadcast with no connection, as a later idea.

Sources: [Mercury GitHub](https://github.com/Rhizomatica/mercury) · [mercury.hermes.radio](https://mercury.hermes.radio) ·
[MercuryFM notes](https://github.com/Guru-RF/MercuryFM/blob/main/NOTES.md) · [DigiPi](https://digipi.org/) · [k3jsj modem board](https://k3jsj.net/modems/)

## Relaying / multi-hop

Only two of these do it **in the modem**:

- **AX.25 packet**: classic digipeating (`C N0CALL-7 VIA W4XYZ-1`). Any Direwolf station can be a digipeater.
- **VARA FM**: built-in digipeater, 1–2 hops (`DEST VIA DIGI1 DIGI2`). Running a digi needs no licence, but *connecting through* one needs a **paid VARA licence**.
  **XARA** mimics this (`--digi CALL`).
- **Mercury, Modem73**: point-to-point. Multi-hop needs software on top (JNOS, BPQ, Reticulum…).

**Our own option: relay in the app.** A middle station running the app accepts a session and opens the next leg,
like a node, but only for microsite traffic:

```mermaid
flowchart LR
    A["Caller<br/>Mercury on 40m HF"] -->|"leg 1"| R["Relay station<br/>(our app)"]
    R -->|"leg 2"| S["N0CALL microsite<br/>1200 bd / Modem73 on 2m"]
```

- **Cross-mode and cross-band** for free: HF Mercury in, 2m out. A same-frequency digipeater halves throughput; a cross-band relay doesn't.
- Can also **cache** popular pages at the relay, so remote callers don't need the far leg at all.
- Address form: `GET rfm://N0CALL-7/news via W4XYZ`.
- Part 97: relaying under automatic control is fine for data on VHF/UHF. On HF, §97.221 limits apply (sub-bands, or ≤500 Hz and
  responding to a locally controlled station). Mercury's 2.3 kHz modes would need the auto-control sub-bands.
  Relaying other people's messages is third-party traffic.

## On-air protocol (sketch)

Plain text, line-oriented, publicly documented, **never encrypted** (Part 97 §97.113(a)(4)).

```text
→ RFM1 HELLO KD4XYZ caps=gmi,deflate          # app identifies itself
← RFM1 OK N0CALL site=v12
→ GET / v=11                                  # "I have version 11 cached"
← 20 text/gemini len=412 v=12
← # N0CALL RF Microsite
← Operating from South Carolina on HF, 2m and 70cm.
← => /news   Station news
← => /wx     Weather
← => /msg    Leave a message
→ GET /news v=7
← 30 NOT-MODIFIED                             # cache hit: nothing resent
→ POST /msg len=26
→ Hi from KD4XYZ, nice site!
← 20 OK saved
→ BYE
```

- **Page format:** [gemtext](https://geminiprotocol.net/docs/gemtext.gmi)-style markup. It's tiny and line-based, `=>` lines are links, and it renders easily to HTML.
  We'd borrow Gemini's *markup* only; Gemini's *protocol* requires TLS, which is not allowed here.
- **Caching + versions** matter a lot at 1200 bd (~1 KB page ≈ 10–20 s): only changed pages get resent.
- **Fallback:** if a caller connects *without* `HELLO` (a plain terminal), the server answers with the numbered
  text menu. One server serves both kinds of caller.
- **Compression** (deflate) is publicly documented, so it should be fine under Part 97, but keep it optional and documented.
- Every frame carries callsigns in the AX.25/VARA header, which covers station ID; the app also announces its callsign in `HELLO`.

## Browser UI (caller side)

- Address bar = callsign (`N0CALL-7`) + transport picker → **Dial**
- Rendered page, link clicks → `GET`, back/forward, bookmarks ("phone book" of known microsites)
- Link status: connected / sending / receiving + bytes, ETA, signal (from the modem when available)
- Inbox / compose, local cache browser, "Hang up"
- Settings: my callsign, modem connection, frequency notes
- Binds to **localhost only** by default (it can key a transmitter)

## Packaging for download

| Option | Pros | Cons |
|---|---|---|
| **Go single binary** (web UI embedded) | One file per OS (Win/Mac/Linux/Pi), no installs, easy cross-compile | New codebase language for us |
| Python package (`pipx install`) + PyInstaller builds | Fastest to prototype; same language as the Pi server | Windows/Mac packaging is clunkier |
| Rust single binary | Same as Go, matches XARA | Slower to iterate |

## Where it fits in the plan

- **1a APRS** stays as the zero-install on-ramp and advert ("get the app at …").
- **1b** = plain terminal menus (works with no app) **plus** the app over Direwolf AGW at 1200 bd.
- **1c** = the app over faster modems: **Mercury** (open, VARA-style TCP, so no extra ARQ work) and/or **Modem73** (faster on FM).
- **Later HF stage** = the app over **Mercury** on HF (NVIS regional).

## Open questions

- [ ] Go vs Python for the app?
- [ ] AX.25 connected mode over KISS: write our own, or find a solid library?
- [ ] Fast tier on 2m: Mercury (simplest, VARA-style TCP) vs Modem73 (faster, needs our ARQ)? XARA probably drops off (repo risk).
- [ ] Try the MercuryFM fork's `qam16fm` mode on 2m?
- [ ] Name for the app and protocol (`RFM1` is a placeholder).
- [ ] Is anyone already doing a gemtext-over-packet browser? Check before building.
- [ ] Where to host downloads (GitHub releases?), and the licence (MIT?).
