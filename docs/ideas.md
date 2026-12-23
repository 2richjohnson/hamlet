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

