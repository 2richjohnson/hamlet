# Pick Up Here (paused 2026-12-20)

Session handoff: where everything stands, what's running, and what's next. Read this first when resuming.

## Where we are

**Released (2026-12-20):** HAMLET **0.3.0** on PyPI and GitHub Releases, with `HAMLET-0.3.0-windows-setup.exe`.
CI is green on Linux and Windows. The Pi runs 0.3.0 from PyPI. 0.3.0 adds everything below, plus:
PSK31 and the fldigi modes, the Operate tab, HELLO v1 (`docs/linking.md`), "talking now" on the map,
coexistence with the user's own fldigi or JS8Call, the Yaesu-CR APRS fix, and FT-991A sideband-on-band-change.
**Next:** first HELLO test with the second hamlet node (both on 0.3.0, same JS8 frequency).
Pi upgrade tip: `pip install --no-cache-dir --index-url https://pypi.org/simple hamlet-radio==X`,
because piwheels or pip's cache can lag a new release.

**Background:** what 0.3.0 brought over 0.2.0, as first written:

- **VARA channels** (`kind = "vara"`): HAMLET drives XARA (or VARA) over the VARA TCP host interface.
    - Callers get the microsite menu. The Terminal tab can call out.
    - `LISTEN ON` is sent only when all of these hold:
        - the guard allows an unattended reply for the *whole occupied span*;
        - the radio is on the channel's frequency **and sideband** (USB);
        - no other channel on the same radio (sound card) has a session.
    - While VARA has a session, Direwolf's calls on that radio are unregistered.
- **CW ID**: HAMLET plays CW into the radio's audio, with PTT through rigctld.
    - During VARA sessions it IDs every 9 minutes (XARA itself only IDs at the end of a session).
    - It also IDs after every VARA CQ.
    - If PTT isn't via rigctld, HAMLET instead tells the caller and ends the session at the ID time.
- **VARA CQ beacon** (`CQFRAME`): carries only the callsign and bandwidth. It's an interval or "Send CQ now" setting on the
  VARA card. Unattended CQs only go out inside the §97.221(b) segments.
- **JS8 transmit**:
    - an @ALLCALL announcement, sent from the console ("Send now", attended only);
    - JF8Call keys through rigctld (`radio.connect` rig_model 2) when the channel may transmit;
    - JS8 is refused unless the radio is on a JS8 dial frequency.
- **Shared audio, per card**:
    - one dsnoop and one **dmix** per sound card, with per-channel names on top;
    - the capture ipc key is kept from the old per-channel layout, so running programs keep sharing;
    - Apply restarts JF8Call when the layout changes.
- **Heard map**: a red **V** marker for VARA stations, and every station shows its mode (tooltip and popup).
- **Monitor tab**: the channel filter re-filters existing lines, plus a received/sent filter and a line count.
- **Rig presets** set the filter width per mode (PKTUSB 3 kHz, PKTLSB 500 Hz). New presets: VARA 20m and VARA 40m.
- **Windows**:
    - the Windows CI matrix;
    - the built-in supervisor, which also starts `xara-<key>` when `driver = "xara"`;
    - `/api/shutdown`, `hamlet stop`.

Tests: **231 pass** (Linux; the Windows CI job runs the same suite).

## Station state (Pi `rich@192.168.1.219`)

- **Pi:** a Pi 4 with 4 GB, running Debian 13 / Raspberry Pi OS. `~/hamlet-venv` has hamlet-radio from the `main` zip (it reports 0.2.0).
- **User services**, all active: `rigctld` (4532), `direwolf` (AGW 8000 / KISS 8001), `jf8call` (WS 2102),
  `xara-vara` (VARA cmd 8300 / data 8301), `hamlet` (:8090).
- **Channels** in `~/.local/share/hamlet/hamlet.toml`:

| key | what | notes |
|---|---|---|
| `aprs` | APRS 144.390, UV-K6 + AIOC, W4ERJ-10 | status beacon every 30 min |
| `net105` | HF packet 300 baud, FT-991A, W4ERJ-7, 14.105 LSB | answer-only (beacon_every 0) |
| `js8` | JF8Call, W4ERJ, 7.078 USB | **transmit enabled** now; announcement text set |
| `vara` | XARA, W4ERJ, **7.105 USB, 500 Hz** | answers unattended when the radio is there (§97.221(c), ≤500 Hz) |

- **Radio when paused:** **7.078 MHz PKTUSB, 3 kHz filter** (JS8 40m). VARA isn't answering ("radio is on 7.0780 MHz").
- **Backups on the Pi:** `hamlet.toml.m1-listen-only`, `.pre-js8`, `.pre-vara`, `.pre-js8tx`; `~/.asoundrc.pre-vara`.
- **Snapshot on the dev host:** `~/hamlet-pi-backup/20261220/pi-config.tgz`. It's outside the repo because it holds station details.
- **Programs built on the Pi:**
    - XARA: `~/src/xara` (NR5P fork `d4c1ef7`), built with
      `cargo build --release -p xara --no-default-features --features alsa` (no libpulse; "registered" left out), installed at `~/bin/xara`.
    - JF8Call: `~/src/jf8call` (`9f47f04`), at `~/bin/jf8call`.
- **Update the Pi from main:**
  `~/hamlet-venv/bin/pip install -q --force-reinstall --no-deps "hamlet-radio @ https://github.com/2richjohnson/hamlet/archive/refs/heads/main.zip" && systemctl --user restart hamlet`

## Not verified on the air yet

- A real **VARA** contact, incoming or outgoing. Also unknown: how VarAC shows a plain-text menu.
- **CW ID** and **VARA CQ** over the air. The audio was checked into the shared device with PTT off.
  Test with Rich at the radio: Send CW ID, then Send CQ now, and watch power/ALC.
- A **JS8 announcement** over the air (JF8Call → rigctld PTT).
- **FT-991A HF TX via rigctld** in general. The earlier power/SWR poll result was lost.
- The **Windows installer** on a real PC with a radio. Rich has a Windows PC to test with.
- The **connect-attempt counter** with real Direwolf monitoring output.

## Next steps (in the order discussed)

1. **On-air checks** with Rich present: CW ID, VARA CQ, JS8 announcement, a VARA connect.
2. **Windows test** on Rich's PC with the FT-991A (the checklist is in the 0.2.0 release notes / chat).
3. ~~Release 0.3.0~~: done 2026-12-20.
4. The **APRS status text** could mention VARA (62-character limit). Offered, not decided.
5. **`hamlet install jf8call` / `xara`** helpers. Today's build steps are above.
6. The **Windows installer** doesn't include XARA or JF8Call yet. NR5P has a Windows test build of XARA.
7. **Monitor history across restarts** (asked, not answered).
8. **JS8 heartbeat + INFO text** (agreed, do first on resume):
    - an automatic @HB every 30 min, *only while attended* (guard already enforces it; JF8Call's own HB stays off);
    - set the JS8 INFO text to `HAMLET MICROSITE: SEND W4ERJ MENU`. JF8Call auto-answers `INFO?`, and replies are OK unattended.
9. **Flaky test:** `tests/test_js8.py::test_directed_query_gets_card_reply` fails about 1 run in 4 in the full suite
   ("condition not met in time" waiting for `fake.sent`), never alone. Likely interference from an earlier test.
10. **ALC/power/SWR readout** in the console during TX (via rigctld `l ALC`, `l RFPOWER_METER`, `l SWR`). Offered.
11. **First HELLO test** with the second hamlet node (both on 0.3.0, same JS8 frequency).
12. **TO DO: missed-call assistant, first version** (Rich: "cool idea, put it on a todo"). Diagram 6 in
    [workflows](mockup/workflows/index.html#missed).
    - Detect repeated directed JS8 calls with no answer (2–3 calls over 15 min or more, once per caller per day, never mid-QSO).
    - Look the callee up across modes, other hamlets and Winlink.
    - Dashboard card and phone notification, with a one-click offer sent by the sysop (attended).
    - No unattended HF sending; maybe a VHF version later.
13. **Last hop** (designed in [workflows](mockup/workflows/index.html), not built), in this order:
    1. phone notifications (ntfy, webhook, then APRS-IS);
    2. Pause / Back with a catch-up HELLO;
    3. message ID, TTL and "mail for" in HELLO;
    4. Winlink escalation through Pat: **internet route built 2026-12-20** (`eb8d887`). Pat 1.1.0 is in `~/bin/pat` on the Pi,
       with `[winlink]` in hamlet.toml (backup `hamlet.toml.pre-winlink`). Unread messages for W4ERJ go to W4ERJ@winlink.org after
       120 min, sent with send-only over telnet. **Rich sets his password** (`EDITOR=nano ~/bin/pat configure`), then presses
       *Send a test* (Messages tab). Radio routes come later and must go through the guard. The UV-K6 has no CAT, so it can't reach a
       2 m gateway: that needs a second VHF radio, or the FT-991A on 2 m, or VARA HF while he's attended;
    5. neighbour pull;
    6. Meshtastic.
15. ~~Console Workflow tab~~: built 2026-12-20 (`57d2084`, `10fd72a`). It's the first tab: radios, long-haul mode, direct links,
    status strip. "Open HAMLET on" sets the opening tab, saved in `hamlet.toml` `[console] start_tab` (default `flow`).
    Next ideas: second HF radio rows, a next ID/beacon tile.
14. **APRS → JS8 live bridge** (diagram 7, idea). A bridge session opened from Rich's HT: allow-listed calls plus a PIN, one bridge at a time,
    closed by `73` or 10 idle minutes, no status chatter.

## Radio setup notes (FT-991A, digital)

- **Transmit audio:** **DT GAIN** in F (M-LIST), not a numbered menu. The default 50 is far too high.
  Start around 5 and raise it until ALC just moves, at the power you'll use (20 W).
- **Numbered menu:** 062 DATA MODE = OTHERS; 064/065 = 0 Hz; 070 DATA IN = REAR; 072 DATA PORT = USB;
  073 DATA OUT LEVEL (receive audio to the Pi) about 50.
- **PTT:** by CAT through rigctld, so 071 doesn't matter.
- **JS8 groups need the `@`** (`@ALLCALL`). HAMLET adds it, so the announcement text is just the message.

## Deferred by Rich

- **AI/MCP integration:** "hold on the ai".
- **Per-band beacon text:** "we'll come back to that".

## Decisions to remember

- VARA is **USB** (not LSB like HF packet).
- **40 m VARA:** 7.105 USB at 500 Hz (Rich's choice). 2300 Hz there spills past 7.105, so it would answer only while attended.
- Station ID for long sessions: **trigger a CW ID** (Rich), not end sessions.
- Only one radio, so one band and mode at a time. Whichever channel matches the rig's real frequency and sideband is live.
- HAMLET can't put text in VARA CQs, and VarAC's beacon/broadcast format isn't published.
