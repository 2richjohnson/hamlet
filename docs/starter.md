# Starter Kit v0: the simplest thing people can try (draft)

!!! note "Draft"
    Proposal for the first downloadable piece. Goal: **on the air in ~15 minutes** with gear people already own.

## The key simplification: APRS over KISS first

- **APRS messaging needs no connections.** It's single packets (AX.25 UI frames) plus acks. That's a few hundred lines of code instead of a
  packet connected-mode stack.
- **KISS is the universal plug.** Direwolf, Modem73, the TH-D74/D75's built-in TNC, Mobilinkd and hardware TNCs all speak it, over **TCP, USB serial or Bluetooth**.
- **Visitors need nothing new.** Anyone with an APRS radio (or APRSdroid) can message a starter node: Level 1 in the [HAMLET protocol](protocol.md).

So v0 = **one small Python app that speaks APRS over KISS** and is an HAMLET Level 2 node with an APRS binding only.

## Hardware recipes

| You have | Connect | Needs Direwolf? |
|---|---|---|
| **TH-D74 / TH-D75** | USB or **Bluetooth KISS** straight to the app | ❌ No, the radio is the TNC |
| **Mobilinkd TNC** + any HT/mobile | Bluetooth or USB KISS | ❌ No |
| Any HT + **AIOC** cable (sound card + PTT in one) | USB → Direwolf → KISS TCP | ✅ |
| Any radio + **Digirig** / SignaLink | USB → Direwolf → KISS TCP | ✅ |
| **FT-991A** (built-in USB sound card + CAT) | USB → Direwolf (PTT via serial RTS or CAT) → KISS TCP | ✅ |
| Phone only + D74 or Mobilinkd | **APRSdroid** over Bluetooth | — Level 1 visitor; no app of ours needed |

**Android:** APRSdroid already does APRS messaging over Bluetooth KISS, so Android users can *visit* nodes today.
A dedicated Android app can wait. Phones can also open a node's web UI over Wi-Fi.

## What the app does (and doesn't) in v0

```mermaid
flowchart LR
    R["Radio / TNC<br/>D74 · Mobilinkd · Direwolf"] <-->|"KISS<br/>TCP · serial · Bluetooth"| A["hamlet<br/>(Python)"]
    A --- F[("site.txt<br/>mailbox.db")]
    B["Browser<br/>(PC / phone on LAN)"] <-->|"http :8090"| A
```

**In v0:**

- KISS client (TCP, serial, Bluetooth serial) with **auto-detect + setup wizard** in the browser.
- APRS message send/receive: acks, retries with back-off, de-duplication, 67-char splitting.
- **Commands any APRS user can send to the node:**

    | Send | Gets back |
    |---|---|
    | `?` or `INFO` | Site menu card (`1=News 2=WX 3=Msg…`) |
    | `1`, `2`… / `0` | That page's card / back to menu |
    | `MSG W3ABC hello` | Stored for W3ABC; pushed when W3ABC is heard (any packet) |
    | `R` | Read my waiting messages |
    | `CALL N0CALL` | Rendezvous request passed to the operator (and to N0CALL if heard) |
    | `QRV CW 7.045 TIL 2100Z` | Recorded as presence |
    | `WHERE W3ABC` | Last heard / QRV from this node's cache |

- **Site = one `site.txt` file** (gemtext, inverted pyramid: line 1 of each page is its ≤67-char card).
- **Mailbox + heard list + QRV cache** in SQLite (Python standard library).
- **Optional status beacon** carrying your `QRV` line.
- **Web UI:** inbox, compose, heard list, edit site, live packet log.
- **Simulator mode:** try everything with no radio.

**Not in v0:** connected packet, HF / Mercury / JS8, DTMF, hub-to-hub forwarding, BBS bindings. Those come later as plug-ins.

## Frequency etiquette (built into the defaults)

| Setting | 144.390 (national APRS) | Own frequency (e.g. 145.030) |
|---|---|---|
| Answer messages addressed to the node | ✅ normal APRS use | ✅ |
| Auto "welcome card" when a beacon is heard | ❌ **never**: would spam the channel | ✅ (once per callsign per 30 min) |
| Push stored mail when the addressee is heard | ✅ max once per hour per callsign | ✅ |
| Reply path | none / `WIDE1-1` (local) | none |
| Status beacon | ≥ 30 min | **Only if that channel's culture expects beacons**; otherwise none (answer-only) |

On **144.390 people can try it with no QSY at all**. That's the lowest possible barrier.

### Alternative: 144.990, Bruninga's "ALT input"

There's no second *national* US 2m APRS channel. But **144.990 MHz** (144.39 **+600 kHz**) is WB4APR's documented
**alternate APRS input** convention:

- Local/low-power users transmit on **144.99**, a quiet channel. A split "alt-input" digi hears them there and re-transmits on 144.39.
  This was used for events such as the Appalachian Trail hikes, where hit rate went from ~30% to ~100%.
- Any APRS radio can reach it by simply setting a **+600 offset** on its 144.39 setting.
- Band plans list 144.99 as weak signal / FM simplex / packet with no high-site digis. Bruninga's 2004 survey even listed an
  alt-input digi in **Sumter SC** (KD4RDB-2), long out of date, so verify.

**For a microsite node, this suggests a nice option:**

| Profile | Users TX | Users RX | Node | Notes |
|---|---|---|---|---|
| A. 144.390 | 144.39 | 144.39 | simplex 144.39 | Zero friction; directed messages only |
| **B. Alt-input style** | **144.99** (+600 offset) | **144.39** (unchanged) | listens 144.99, replies on 144.39 | Users never leave the APRS channel; queries go out of band. The FT-991A can run split; replies are normal directed APRS messages |
| C. 144.990 simplex | 144.99 | 144.99 | simplex 144.99 | Quiet dedicated channel; welcome-on-beacon allowed |
| D. 145.030 simplex | 145.03 | 145.03 | simplex | Packet channel; shared with connected packet later |

Cautions: 144.99 may be in local use (weak-signal, or e.g. **NC ARES claims 144.99–145.09**). Check SERA / local users and listen first.
Profile B's node can't hear 144.39 before transmitting with one receiver. Bruninga argued that's acceptable for low-volume alt-input traffic.

**Other APRS-ish frequencies (not for this):** 145.825 = ISS / satellite APRS (don't use terrestrially).
**LoRa APRS 433.775 MHz** is common in the US and a candidate *binding* later.

Sources: [Bruninga, ALT-input channel](http://wa8lmf.net/bruninga/aprs/altchannel.txt) · [aprs.org 144.99 status](https://www.aprs.org/alt-99digis.txt) ·
[Hike Across Maryland split digis](https://www.aprs.org/HAMsupport.html) · [aprs.world US frequency guide](https://aprs.world/guides/aprs-frequency-usa)

## Install story

| Platform | Steps |
|---|---|
| **Raspberry Pi / Linux** | `sudo apt install direwolf pipx` (Direwolf only if no D74/Mobilinkd) → `pipx install hamlet-radio` → `hamlet setup` → open `http://<pi>:8090` → wizard |
| **Windows / macOS** | Same via `pipx`, or a downloadable single-file build later (PyInstaller). Direwolf has Windows builds |
| **Try without a radio** | `hamlet --sim` |

**The setup wizard asks only:** callsign · connection (auto-detected list) · frequency profile (144.390 or own) · optional QRV text.
For Direwolf users it can also **write a starter `direwolf.conf`** for AIOC / Digirig / FT-991A.

## Why Python for v0

Readable by hams who want to tinker, preinstalled on the Pi, cross-platform, and the only dependency is `pyserial`.
The Go single-binary idea stays open for a later "app for everyone" release.

## Open questions

- [x] Name: **`hamlet`** (the app runs your hamlet).
- [ ] Default to 144.390 (zero friction), with the own-frequency profile optional?
- [ ] Web UI port 8090 OK? (Avoids Direwolf 8000/8001, Modem73 8073, VARA/Mercury 8300/8301/8100.)
- [ ] Licence: MIT?
