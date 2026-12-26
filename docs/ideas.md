# Ideas & Open Questions

## Open questions

- [ ] **Who is the audience?** Local 2m/70cm club, regional HF/NVIS, or anyone who stumbles on it?
- [ ] **Which mode first?** APRS is easiest to test (cheap, local, lots of traffic); JS8/PSK is the most "browsing-like" on HF.
- [ ] **Fast-data link layer:** plain AX.25 9600bd, VARA FM (closed, Windows/Wine), Mercury (open, HF), NPR? Which is actually available to callers?
- [ ] **Remote dial-out protocol:** what does "browse a remote microsite" look like on the wire? Need a tiny, documented, plain-text protocol other hams could implement.
- [ ] **Discovery:** how does anyone learn a microsite exists? APRS beacon / status text, JS8 heartbeat, a published directory?
- [ ] **Content tiers:** hand-written per tier (as in spec) vs. authored once with per-tier overrides. Hand-written is safer but tedious.
- [ ] **Inbox:** store-and-forward only to *me*, or relay between callers (third-party traffic implications)?
- [ ] **SDRplay wideband RX:** v1 or later? Adds the T/R switch and QSY handoff complexity.
- [ ] **Single-radio contention:** FT-991A can only be on one freq/mode at a time — which listener "owns" the radio by default?

## Unverified claims from the spec

- [x] "XARA" — confirmed: open-source VARA-compatible modem. See [Stage 1](stage1.md#vara-xara).
- [ ] Antigravity CLI (`agy`) install command and Hermes skill path.

## Ideas to try

- A **loopback simulator** so the whole thing can be exercised without a radio.
- Gopher-like simplicity: maybe the "full" tier is literally Gopher/Gemini-style text with numbered links, so the menu tier is nearly free.
- Callsign-keyed sessions with a short timeout (e.g. 10 min) so a caller can `0` back to the menu.

## Parking lot

*Ideas that are interesting but out of scope for now.*


## No mode is lonely *(2026-12-19)*

Operate JS8 (or any quiet, esoteric mode) and still reach a friend who only has APRS or packet: the hamlet translates.
His reply waits at the hamlet and comes back when you ask (`R`). That pull keeps unattended HF operation legal and stays friendly to slow modes.
A small mode stays fun even when few people run it, because every hamlet is a station that answers and passes the word on to a person.

## SDR wide listening (noodled 2026-12-23)

Listen on several bands with an SDR (receive only, 24/7), transmit on the one radio.
1. **Step 1:** receive-only JS8 mode on another band, fed by an SDR on a separate machine (Surface Pro i7 to prototype:
   SDRplay + SDRuno/SDR++ + VB-Cable + one JS8Call per band, API opened to the LAN; HAMLET channel with that `host`,
   `receive_only = true`). Existing wiring, untested combination. Gives a **missed-calls log**.
2. **Step 2:** "W1ABC is calling you on 20 m JS8 — switch?" (one click, needs band presets, item 41).
3. **Step 3:** hourly announcement round across bands, attended only, cancellable countdown per switch.
4. Later: permanent monitor on a Pi 5 / mini-PC; more bands.

Notes: separate SDR antenna (no sharing), a cheap limiter; Rich runs ~10 W on JS8 so coupling is mW-level. Ignore SDR
decodes while PTT is on (front-end overload). SDR covers only the bands the transceiver isn't on. VARA can't be
monitored this way (needs a modem per band). Pi 4 too slow for a wide multi-band stream; narrow slices only.

**Update 2026-12-23:** target = monitor listens to the whole digital segment of one band (one SDR stream, a decoder
per mode: JS8, PSK31, VARA HF monitor via XARA `--monitor`, later HF packet and CW decoders), band picked in the
console. Built: JS8 + PSK31 on 20 m (see resume "SDR monitor Pi"). VARA monitor too heavy for a Pi 4.

## Noodled 2026-12-26 (not agreed; ideas only)

### Bring your own modem ("modem 99")
A new mode plugs into HAMLET instead of hunting for users on a calling frequency: it gets MSG, CALL, relay chat, the
map and Monitor at once, and APRS/JS8 hams can reach its users. Two ways in: **KISS** if it carries AX.25 (nearly
free), or a small **JSON-lines modem protocol** (`hello`, `rx`, `tx`, `tx_done`/`tx_fail`, `busy`, `stop`).
The modem runs as its own program; **the guard approves every transmission**; HAMLET can do the station ID. Ship a
written spec, a fake reference modem and a conformance test, not a plug-in system.

### Replaceable parts
Every piece replaceable through published interfaces: rigctld (rig), KISS / modem protocol (modems), a versioned
`/api/v1` + event stream (web pages), per-tab override folder (`~/.local/share/hamlet/web/map/` replaces the map),
conformance tests per interface (`hamlet test rig`), scoped tokens for add-ons. The **guard is not casually
swappable** (it carries the Part 97 load). Keep the core one program; separate only at the published interfaces.
See also [Protocol audit](protocol-audit.md) and the draft spec on w4erj.com/spec.

### Waterfall ID ("Video ID")
fldigi can paint the mode name or a short text (`W4ERJ HAMLET`) on the waterfall at the start of an over, in PSK31,
Olivia or any fldigi mode; anyone reads it by eye. Needs: a per-mode setting (off by default), its 500 Hz limit,
the guard counting the wider start (§97.221(c) ≤ 500 Hz for unattended replies), and TX timing allowing the extra
seconds. Same family as the CW beacon (to-do 52). Full pictures painted on the waterfall are an *image* emission:
phone/image segments only, so not on the data frequencies.

### Pictures
- **Best fit:** an image attachment over **VARA** (or packet) as a file: minutes, error-free. Small feature.
- fldigi's own picture modes (FSQ, MFSK16/32, THOR, IFKP) work today with no HAMLET code: analog-style, noisy but
  graceful.
- Not over JS8: ~5-15 bit/s, a thumbnail takes 15-45 min and ties up 14.078.
- **Text pictures** (below) for the slow modes.

### Text pictures for slow modes
Pictures made of characters, so they ride any text mode and stay readable without software:
**ASCII art** (the old RTTY-art tradition; a 40x16 picture is ~650 characters: ~2 min on PSK31, ~5 min Olivia
8/250), **vector drawing commands** (a page says `LINE 0,0 40,10 / CIRCLE 20,8 5 / TEXT 2,2 EM93` and a client
draws it: a simple map is ~200 characters; prior art: NAPLPS, the 1980s videotex format), and a tiny **1-bit
bitmap** as run-length text for icons. Fits the microsite: a page could carry an optional `@art:` block served only
on fast modes, and a drawing block a client renders. Decide later whether it's worth it.

### Games (an add-on, not core)
Turn-based games over any mode with HAMLET as referee and post office: **chess** first (`CHESS K1ABC NEW`,
`CHESS e4`, `CHESS BOARD`; moves checked by a chess library, games saved as PGN), then checkers, tic-tac-toe,
Battleship, a daily word puzzle, a **ham licence quiz**, a grid-square hunt. Playable by typing (no client), with an
optional board page using the API. Correspondence pace (store-and-forward, not relay chat); keep rapid play off
144.390. Messages between hams: no wagering, plain text, identified; HF outside the automatic-control segments only
while attended. Build as the **first add-on** once the extensibility work exists (`x-W4ERJ-chess/0`).
More game ideas (link hunt, treasure hunt, MUD): [Games](games.md).

### Other ideas from today
- PSKReporter reporting from the SDR monitor: on the to-do list (56).
- Pi Zero (no Wi-Fi) jobs: fill-in digipeater for W4ERJ only (`DIGIPEAT 0 0 ^WIDE1-1$ ^WIDE1-1$` + `FILTER 0 0
  b/W4ERJ*`), APRS tracker, APRS weather/telemetry, a small 2 m packet node, a test beacon, a GPS time server.
  Build the card on the .220 Pi (32-bit OS), read-only filesystem, then move it.
- A second SDR in the workshop: one network (workshop router as an access point), watch for powerline-adapter noise
  on HF.

