# Iteration 1: W4ERJ station build plan (draft)

!!! note "Draft"
    First real hamlet, using gear already on hand. Built in small steps, each useful on its own.

## Goals

1. **APRS presence**: people can message W4ERJ's hamlet from any APRS radio.
2. **Packet microsite**: a numbered-menu hamlet anyone can connect to with a terminal.
3. **HF presence on 20 m**: the same hamlet over **300 bd HF packet on Network 105 (14.105)**, which is also the audience to evangelize to.
   JS8Call and CW follow.
4. One **inbox + web UI** for everything (the `hamlet` app).

## Local survey (what's already around)

- **APRS:** a digipeater **~8 miles away** with better coverage than anything W4ERJ could build. Lean on it:
  the hamlet transmits at **HT power, no amp**, with path **`WIDE2-1`** (one hop) so replies reach anyone in that digi's footprint.
  No amp also removes most of the desense problem.
- **VHF packet / VARA nodes nearby.** A **wire J-pole high in a tree** should reach them. Put the hamlet where *their* users already are
  (with the sysops' blessing): callers can then reach **W4ERJ-7 through their local node**, not just simplex. The sysops are natural first testers.
- **HF: 20 m, Network 105.** Founded 1986 by VE1AMA (SK). AX.25 **300 bd HF packet on 14.105 LSB** (1600/1800 Hz tones; mark 14.1034, space 14.1032).
  Its culture ("packet is a sharing mode"), node SSID convention (**`-7` = node**, `-1` = PBBS) and beacon format fit a hamlet perfectly.
    - **Legal unattended:** 14.105 is inside the §97.221(b) automatic-control segment (**14.1005–14.112 MHz**).
    - **Same code as VHF:** Direwolf does 300 bd HF packet (`MODEM 300`), so the HF hamlet is just another Direwolf channel. Nothing new to build.
    - Net 105 norms: **PACLEN 60, MAXFRAME 1, FRACK 5** on HF; beacons **no faster than every 20 min**, first line like
      `Network 105: W4ERJ-7/N EM93 hamlet: C W4ERJ-7, ? for menu`; **don't digipeat connections** (connect to a node instead).

## Gear → roles

**On hand:** FT-991A · SDRplay · **2× Raspberry Pi 4 (1 GB)** · **TIDRADIO TD-H3** + AIOC · **Quansheng UV-K6** + AIOC · 2 m HT amp.

| Gear | Role in iteration 1 |
|---|---|
| **Pi A** (Pi 4, 1 GB) | **The whole station**: one Direwolf with **3 channels** (2× AIOC + FT-991A sound card) + `hamlet` app + web UI. Direwolf supports up to 3 sound cards |
| **TD-H3 + AIOC** | **144.390 APRS** at HT power via the 8-mile digi (`WIDE2-1`). No amp needed |
| **UV-K6 + AIOC + J-pole in a tree** | **VHF packet hamlet `W4ERJ-7`** on **145.010**, the local node/Winlink frequency. Shared, normal CSMA, local-style beacon advertising the microsite. Amp available if the node path needs it |
| **FT-991A** | **20 m HF packet hamlet `W4ERJ-7`** on 14.105 LSB, 300 bd (Network 105). USB audio; PTT via CAT/RTS |
| **Pi B** (Pi 4, 1 GB) | **Spare / iteration 1b:** JS8 (JF8Call headless) once a second HF radio or time-sharing makes sense |
| **2 m amp** | Held in reserve: only if the packet path to local nodes needs it |
| **SDRplay** | Iteration 2 (CW watch, wideband monitoring) |

### Notes on the specific radios

- **The UV-K6 is a UV-K5 sibling. Which board is inside decides the firmware options:**

    | Board | How to tell | Custom firmware |
    |---|---|---|
    | **V1** (DP32G030) | Bootloader **2.x–5.x**; no "V2" marking | quansheng-packet *only if* the bootloader is exactly **2.00.06** (its tool refuses others) |
    | **V2** (PY32F030) | **"V2" under the battery**; bootloader **1.xx** | **None.** Stay on stock |

    To check safely: power on while holding **PTT** (blank screen = bootloader mode), then let `k5ctl` or K5TOOL *read* the version.
    Neither flashes anything until told to. **Stock firmware + AIOC works for 1200 bd packet either way**, just with slower turnaround (TXDELAY ~300 ms).

- **UV-K5-family → dedicated packet radio (if V1 / 2.00.06).** M0LTE's [quansheng-packet](https://github.com/M0LTE/quansheng-packet) firmware turns a UV-K5 into a single-frequency
  packet radio: flat audio, no squelch/tones/battery save, **RF up ~16 ms after PTT** (stock ~50–60 ms), 1200/9600 decoded 100% on the bench with
  30–50 ms TXDELAY. It pairs with [aioc-packet](https://github.com/M0LTE/aioc-packet) firmware on the AIOC (CM108 PTT in Direwolf). That's ideal for
  **connected-mode packet**, where fast turnaround matters.
    - Only for V1-board radios with **bootloader 2.00.06**. Tested on one radio. Flash at your own risk; back up first (`k5ctl`).
    - (For reference only: **UV-K5 V3 / UV-K1** radios, not the K6, can run [uvk5_v3-tnc](https://github.com/ben-kuhn/uvk5_v3-tnc),
      which makes the radio itself a **KISS TNC over USB-C**.)
    - ⚠️ The firmware author found **transmitting with the charger connected put severe noise on the signal**. Plan 24/7 power carefully
      (battery eliminator from a clean supply) and test.
- **TD-H3**: standard K1 (Kenwood 2-pin) jack, so the AIOC should fit. Confirm PTT and audio levels with `direwolf -x` test tones.
  Run it from a DC eliminator/clean supply with power-save and auto-power-off disabled. (No amp planned on APRS now that the 8-mile digi is in reach.)
- **Desense:** cheap HTs have weak front ends. Even at HT power, keep the APRS and packet antennas well apart (10 acres helps) and APRS beacon rates low.

### JS8 on a headless 1 GB Pi

| Option | Pros | Cons |
|---|---|---|
| **JF8Call** (clean-room JS8-compatible) | **aarch64 Pi build, `--headless`, full WebSocket API** (`ws://localhost:2102`); tested on Pi 4 64-bit Bookworm. Made to be the HF layer inside bigger systems | **Early alpha** |
| JS8Call 2.2 (official) | Proven; huge user base; TCP API :2442 | Pi build is 32-bit `armhf` (awkward on 64-bit OS; known dependency issues); GUI app, so it needs a virtual display (Xvfb/VNC) on a headless Pi |

Plan: **try JF8Call first** (it suits headless 1 GB perfectly) and keep JS8Call as the fallback. The hamlet `bind:js8` should talk to either.

```mermaid
flowchart LR
    subgraph PiA["Pi A · the whole station"]
        DW["Direwolf · 3 channels<br/>ch0 APRS 1200 · ch1 VHF pkt 1200 · ch2 HF pkt 300"]
        H["hamlet app<br/>APRS node · W4ERJ-7 menus · inbox · web :8090"]
        DW <-->|"KISS / AGW"| H
    end
    TD["TD-H3 · HT power<br/>144.390"] <-->|AIOC| DW
    K6["UV-K6 · J-pole in tree<br/>145.010"] <-->|AIOC| DW
    FT["FT-991A · 20 m<br/>14.105 LSB · Net 105"] <-->|"USB audio + CAT"| DW
    TD -.->|"WIDE2-1"| DIGI["APRS digi ~8 mi<br/>(wide coverage)"]
    K6 -.-> NODES["Local packet / VARA nodes<br/>(test partners)"]
    FT -.-> N105["Network 105 stations<br/>(US / Canada)"]
    LAN["Phone / PC"] --> H
```

## Site layout & networking (10 acres)

Ten acres is roughly 200 m × 200 m, so there's plenty of room for antennas. The question is **where the radios and Pis live**, and how you reach them.

### Option A (simplest): radios + Pis in the shack, long coax to separated antennas

- Nothing remote to network: both Pis sit on the home LAN (wired).
- Feedline loss at 2 m is modest. Roughly **1.5 dB/100 ft for LMR-400**, ~3.3 dB/100 ft for RG-8X. A 300 ft LMR-400 run costs ~4.5 dB.
- Ground the feedlines at the entry point (lightning).
- The radios still sit close together, but most of the coupling happens between the **antennas**, which is what distance fixes.

### Option B: a remote node at the antenna, linked back by a point-to-point bridge

- **Outdoor 5 GHz bridge pair** (CPE-style dishes or panels, one at the house and one at the node), with line of sight → **Ethernet + PoE at the far end**.
  Far more reliable than a Pi's built-in Wi-Fi at 100–200 m.
- Run it as an ordinary **Part 15** Wi-Fi link (WPA, SSH and HTTPS are all fine there).
  *AREDN* (the ham mesh) is fun, but on Part 97 channels it can't carry encrypted traffic like SSH, so keep the station's own management on Part 15.
- **Fiber** instead of copper for runs near towers: no ground path for lightning, and no length limit.
- Fits the off-grid ethos: a remote node can run on **solar + battery**, just like a field hamlet would.
- Fallback: a USB Wi-Fi adapter with an external antenna on the Pi, or an outdoor access point / mesh node near the antennas.

### How much does separation help with desense?

Free-space path loss at 146 MHz (before antenna gains/patterns):

| Distance | Loss | A 50 W (+47 dBm) amp arrives at the other antenna as… |
|---|---|---|
| 10 m | ~36 dB | ~+11 dBm. Overwhelms any HT |
| 30 m | ~45 dB | ~+2 dBm |
| 100 m | ~56 dB | ~−9 dBm |
| 200 m | ~62 dB | ~−15 dBm. Still strong for a cheap HT front end 600 kHz away |

So **distance helps a lot but may not fully cure it** if an amp is ever used. With HT power on APRS (now the plan) it's ~10 dB better again. If needed:

1. Run the APRS side **without the amp**. ✅ Now the plan (8-mile digi).
2. Use antenna **pattern nulls**: verticals stacked on the same mast get substantial isolation from each other.
3. Add a **bandpass / cavity filter** on the packet receiver.
4. Measure: transmit on 144.390 and watch Direwolf's decode on the packet channel.

## Milestones (each one works on its own)

### M0: software first, no radio *(on the Ubuntu dev host)*
- [x] `hamlet --sim`: APRS commands (`?`, `1–9`, `0`, `MSG`, `R`, `QRV`, `WHERE`, `CAPS`, `CHAT`, `B`), `site.txt`, mailbox, sysop console *(2026-12-19)*
- [x] Packet menu server over Direwolf's **AGW** interface; APRS over **KISS**. Tested against a **fake Direwolf** that speaks both (63 tests, Python 3.11 + 3.14)
- [x] Mail: try **live** over APRS if the addressee was heard in the last hour, otherwise hold for `R` pickup
- [x] Sysop console on :8090: dashboard, monitor, messages (route choice), chat, connect-out terminal, site editor with tier preview, simulator tab
- [x] `hamlet direwolf-conf` generates direwolf.conf from hamlet.toml
- [ ] Deploy to Pi A (needs the Pi's address)
- **Direwolf channel numbering:** one sound card per radio means `ADEVICE0/1/2` feed channels **0, 2, 4** (not 0, 1, 2). hamlet's channel `port` values follow that.
  Direwolf's connected-mode settings (PACLEN/MAXFRAME/FRACK) are **global**, so the Net 105 values also apply on 145.010. Harmless, slightly slower.

### M1: listen *(Pi A, receive only)*
- [ ] Direwolf logs **144.390** (is the 8-mile digi heard well?), the **local node frequency** (which nodes, how strong?), and **14.105** (Net 105 activity)
- [ ] Ask local Winlink / ARES users; heads-up to SERA

### M2: APRS presence on 144.390 *(TD-H3, HT power)*
- [ ] Node answers **only messages addressed to it**; never auto-replies to beacons on .390
- [ ] Replies and status via **`WIDE2-1`** through the 8-mile digi
- [ ] Status every 30 min. **This is where the packet hamlet gets advertised:** `>Hamlet W4ERJ-7: msg ? · pkt C W4ERJ-7 145.010MHz`
- [ ] Mail push when the addressee is heard (max once/hour/callsign)

### M3: VHF packet hamlet *(UV-K6 + J-pole in a tree, 145.010)*
- [ ] First test partner: the local packet ham W4ERJ has already worked via a digipeater. Same path for the first `C W4ERJ-7`
- [ ] Ask him who runs the 145.010 nodes (courtesy heads-up)
- [ ] **Beacon on 145.010, matching local custom.** The Winlink stations there already beacon about every 10 min, so beaconing *is* this channel's culture
      (principle 15 allows it). A plain AX.25 "BEACON" UI frame (not APRS), no digipeater path, so it stays local and shows on anyone's monitor/`MHEARD`:

    ```text
    # direwolf.conf (ch1 = 145.010)
    CBEACON chan=1 delay=1 every=10 dest=BEACON info="W4ERJ-7 HAMLET: C W4ERJ-7 for menu, news & msgs. EM93"
    ```

    Every 10 min matches the locals; 15–20 min is a touch more polite and works just as well for discovery. Outside sessions the hamlet still only answers.
- [x] **Sharing 145.010 is fine.** No one owns a simplex channel (§97.101(b): all stations have equal rights to frequencies; coordination
      is voluntary courtesy). 2–3 local Winlink stations are there, mostly beaconing ~every 10 min, with very light traffic.
      Their beacons are AX.25, so the hamlet sits in the **same collision domain** and normal packet CSMA applies: Direwolf waits for a clear channel (DCD),
      then uses p-persistence/slot time; collisions are fixed by AX.25 retries. Hidden stations collide sometimes, as everywhere on packet.
- [ ] Direwolf channel settings for a shared channel: short **TXDELAY** (the K6 firmware helps), **MAXFRAME** small, PERSIST/SLOTTIME defaults, sensible FRACK, so transmissions stay short
- [ ] If any of those RMS stations also run **VARA FM** on 145.010: Direwolf's DCD doesn't recognise VARA, but VARA's busy detector *does* hear our AFSK and holds off.
      With answer-only operation and this little traffic, the residual risk is negligible
- [ ] Courtesy note to the RMS sysops (information, not permission). Bonus: Winlink users already monitor 145.010, so they're the hamlet's natural audience
- [ ] Direwolf connected mode (AGW) → `hamlet` menu server: `C W4ERJ-7`, directly **and via their nodes**
- [ ] Optional: APRS "try it" profile only if on a dedicated frequency (never on a shared node frequency)

### M4: 20 m HF packet hamlet on Network 105 *(FT-991A, Direwolf `MODEM 300`)*
- [ ] Receive-only first: log 14.105 for a week to learn the regulars and timing
- [ ] `W4ERJ-7` hamlet on HF: same menus, HF-sized (PACLEN 60, MAXFRAME 1, FRACK 5)
- [ ] Beacon ≤ every 20 min in Net 105 format; join the [network105 groups.io](https://groups.io/g/network105) and introduce HAMLET there
- [ ] Unattended OK (inside the 14.1005–14.112 automatic-control segment)

### M5: JS8 and CW *(iteration 1b / 2)*
- [ ] JS8 on 14.078 via JF8Call on Pi B. The FT-991A can't do 14.105 and 14.078 at once, so time-share or add a second HF radio
- [ ] SDRplay CW watch (needs a bigger Pi or PC, plus front-end protection); attended CW hamlet; optional 10 m beacon

## Part 97 checks for this setup (my reading, verify)

| Item | Status |
|---|---|
| APRS / packet on 2 m under automatic control | ✅ Data on VHF may be automatically controlled |
| **HF packet hamlet on 14.105** (300 bd) under automatic control | ✅ Inside the §97.221(b) segment 14.1005–14.112 MHz |
| JS8 **auto-reply** on 20/40/80 m | ✅ Responding to a locally controlled station with ≤500 Hz bandwidth (§97.221(c)) |
| JS8 **heartbeats** unattended on HF | ⚠️ They *initiate* transmissions, which isn't covered by §97.221(c). Send heartbeats only when attended |
| **Automatic CW beacon on 40/80 m** | ❌ Beacon stations are limited to specific segments (§97.203), e.g. **28.20–28.30 MHz** on 10 m. No unattended 40 m CW beacon |
| CW CQ / hamlet replies on 40 m | ✅ **when attended** (local control). CW isn't a data emission for §97.221 |
| ID | Callsign in every APRS/AX.25 frame; JS8 and CW include the call; announcements end with `DE W4ERJ` |

## Practical gotchas

- **Two 2 m transmitters at one site.** When one transmits, the other HT's receiver may be desensed. Mitigate with antenna separation (10 acres), HT power on APRS,
  and an amp only if the node path really needs it.
- **HTs on 24/7 duty:** use battery eliminators / DC supplies, turn off power save and APO, and set the squelch open or low as Direwolf prefers. APRS duty cycle is low; connected packet is higher, so check heat.
- **Two AIOCs on one Pi:** both look like CM108 devices. Pin each one in Direwolf by its USB path / `hidraw` device so PTT keys the right radio.
- **SDRplay near the FT-991A:** 100 W on a nearby HF antenna can damage the SDRplay front end. Use a **separate, well-separated RX antenna plus a limiter**,
  or the T/R switch from the original spec, before transmitting with both connected.
- **Pi sizing (1 GB):** Pi A (Direwolf ×3 channels + hamlet) is comfortable. Pi B later: JF8Call headless (or JS8Call under Xvfb) + rigctld. No desktop environment; fldigi/SDR on a bigger Pi or a PC.
- **FT-991A for 300 bd HF packet:** DATA mode (LSB/USB per Net 105 convention), narrow filter, low ALC. A **100% duty-cycle-safe power level** for long connected sessions. Check Direwolf's `MODEM 300` tone pair matches 1600/1800 Hz.

## Open questions

- [x] Pis: 2× Pi 4, 1 GB. HTs: TD-H3, UV-K6 (both with AIOC).
- [x] HT #2 is a **UV-K6**.
- [ ] UV-K6 board: V1 with bootloader 2.00.06 (→ try quansheng-packet), other V1, or V2 (→ stock)?
- [ ] Amp model / drive rating?
- [x] Space: 10 acres, so antennas can be well separated.
- [ ] Option A (coax back to the shack) or B (remote node + 5 GHz bridge)?
- [ ] HF antenna(s): one for the FT-991A; is there room for a separate SDRplay RX antenna? (yes, with 10 acres)
- [ ] CW watch frequency, and the hours you'd usually be attended?
- [x] Local packet frequency: **145.010** (also the local Winlink frequency).
- [ ] First local tester: the packet ham W4ERJ already emails with and has worked over packet (via a digipeater). Ask him to try `C W4ERJ-7`
      (direct or via the same digi), and who the 145.010 node sysops are.
- [x] Hamlet on **145.010** (shared; normal CSMA; local-style beacon every 10–20 min).


## CAT control in iteration 1? *(2026-12-19)*

**Not needed.** Set the radios by hand; only **PTT** has to be automatic.

| Radio | Frequency / mode | PTT for Direwolf |
|---|---|---|
| FT-991A (Net 105) | By hand: **14.105, DATA-L (LSB)**, data source = rear/USB | `PTT /dev/ttyUSB1 RTS` on the radio's *Standard* USB COM port (radio's data-PTT menu set to RTS), **or** `PTT RIG 1035 /dev/ttyUSB0 38400` (CAT PTT via Direwolf's built-in Hamlib, no separate CAT program) |
| TD-H3 / UV-K6 + AIOC | By hand on the HT | AIOC (`/dev/ttyACM*` DTR/RTS, or CM108) |

CAT (rigctld) becomes necessary later, for: sharing the FT-991A between Net 105 and JS8 on a schedule, SDRplay "listen wide, QSY to answer", showing the radio's frequency on the dashboard, and letting the setup wizard set the radio's menus.


## Troubleshooting: TD-H3 / UV-K6 + AIOC receive audio *(from Rich's earlier mobile-station build, May 2026)*

This bites every time, so here is what worked:

1. **The radio's volume knob is the real gain control.** The accessory path gave a max amplitude around 0.063 (far too low to decode).
   With the AIOC on the speaker/mic pins and the **radio volume turned well up**, it reached ~0.999 max / ~0.6 RMS.
   Then back the volume off until Direwolf reports **audio level ≈ 50** (it complained at 192).
2. **AIOC capture gain:** `amixer -c AllInOneCable cset numid=10 22118` and `cset numid=11 22118` (≈90% of 24576);
   persist with `sudo alsactl store`. (On the Pi now: both at 24576 = 100%.)
3. **Squelch low/open, battery save off.** Check with `arecord -D plughw:AllInOneCable,0 -f S16_LE -r 48000 -c 1 -V mono /dev/null`.
4. **Card number moves between reboots** (card 1 ↔ 3). Direwolf truncates long `/dev/snd/by-id/...` names.
   Fixes: use the ALSA card *name* (`plughw:AllInOneCable,0`, which HAMLET's direwolf-conf now writes), or a udev rule pinning USB 1209:7388 to a fixed ALSA id.
5. **Kenwood 2-pin:** 3.5 mm = speaker out (RX audio), 2.5 mm = mic in / PTT. Kit-built AIOCs with separate plugs are easy to get backwards.
6. **AIOC firmware 1.0** (this unit): no adjustable RX gain in firmware; PTT is DTR-only (`PTT /dev/ttyACM0 DTR`).
