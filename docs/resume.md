# Pick Up Here (2026-12-28: VARA on the SDR, transmit audio feedback)

Session handoff: where everything stands, what's running, and what's next. Read this first when resuming.
Paused 2026-12-27 night (00:40Z 12-28) after transmit audio feedback. Older history is further down.

## Now (2026-12-28)

- **Addresses:** unchanged. Main Pi `rich@192.168.1.68` (console `http://192.168.1.68:8090`), SDR monitor Pi
  **.232**. DHCP reservations for both still to do.
- **Released: 0.6.4** (2026-12-28, tag v0.6.4 at `Release 0.6.4`): PyPI, GitHub release with notes + Windows
  installer (SHA-256 503c7c6d…a0a7b), w4erj.com news post + Download (`1e952fc`, deployed). .68 runs 0.6.4.
  Includes to-do 58 **conversation hold** (`13c2e6e`, `hamlet/hold.py`, tests `test_conversation_hold.py`):
  Dashboard shows "beacon held: in conversation (…)"; not yet seen on a live chat. Windows CI fixed (`973ee73`,
  `21c3fde` flaky AGW-registration test; the v0.6.4 tag's Windows test run failed on that flake only).
- **Station state at pause:** FT-991A on **14.105 PKTLSB** (Net 105), power set 30 W, CODEC transmit audio
  **−31 dB** (auto-lower off). hamlet, rigctld, direwolf, direwolf-1 active; jf8call, xara-vara, fldigi inactive.
  The receive-only `vara-listen` on .68 (logging to `~/varalisten/991.jsonl`) stops itself after 12 h.
  **SDR monitor in VARA only on 40 m** (v40, 7.105, rotate off; Rich set it), `sdr-multi` + `vara-mon` active.
  SDR Pi 65 °C, `throttled=0x80000` (soft temperature limit hit since boot).
- **Built today (live):** SDR monitor sets (All modes / VARA only), band rotation, VARA log feed, `varasdr`
  channel: VarAC CQs and beacons in Traffic + Map (`9db38b0`, `2caa9d6`). Transmit audio feedback: an audio check
  after each real transmission with a one-click Apply, latest ALC per mode, opt-in auto-lower (3 hot in a row → −1
  dB, max 6 dB/h, never up), ALC colours on the 0.15/0.40 scale (`b5d7caa`, `849ec5d`). Tests: 590 passed.
- **On the air:** VARA only on 40 m delivered real VarAC beacons into HAMLET end to end: WK9I EN61, N8UO EN72,
  KC0TAF EN25 (SN −13 to −15). Net 105 packet transmissions judged **too hot** (ALC 0.77, 0.81, one 0.38) at −31
  dB: lower 2–3 dB next session. 22:51Z connect to KE0GB-1 got FRMR (likely v2.2 refused by a v2.0 mailbox),
  then no answer to the v2.0 retries (weak path). Rich logged in to a BPQ BBS and was told HOMEBBS/QTH/ZIP.
- **Not verified on the air:** auto-lower (never switched on); the per-mode line with JS8 or VARA transmissions;
  band rotation on the live SDR; VARA CQ (not beacon) lines through the live feed; the Visitors card with a real
  CHAT caller.
- **Offered, not built:** `V20 KE0GB-1` in the HF Direwolf, or HAMLET adding a call to V20 automatically after an
  FRMR; Map as a central feature (three directions offered); APRS → hamlet → packet → hamlet → APRS forwarding
  (`MSG D@Y`, see Forwarding); APRS user to HF BBS via HAMLET (packet or VARA). Audio-check history is in memory
  only (lost on restart).
- **Backups:** `~/hamlet-pi-backup/2026-12-28-pause/` (pi68-config.tgz 37 entries, pi232-monitor-config.tgz 48;
  includes `vara-mon.service`). Repo copy of the unit: `tools/vara-mon.service`.

## Earlier (2026-12-27)

- **Addresses:** main Pi is now **`rich@192.168.1.68`** (moved .187 → .67 → .68, same host key; find it via the SDR
  Pi's `ip neigh`/`ss`), console `http://192.168.1.68:8090`. SDR monitor Pi **.232**. DHCP reservations still to do.
  Update with `tools/pi_update.sh rich@192.168.1.68`. Its idle check now authenticates and counts Terminal links
  (before, a 401 read as "idle").
- **Released:** still **0.6.3** on PyPI. main (`7b66a10`) is live on .68. **0.6.4 is overdue.**
- **Station state at pause:** FT-991A on **JS8 14.078 PKTUSB**, power set 20 W. Pi CODEC playback **−31 dB**
  (saved `tx_db`). Menu 073 DATA OUT LEVEL **70** (was 100). JF8Call `txPowerPct` 50. Both chokes on the USB
  cable. SDR monitor on **20 m**. Relay ON. Net 105 beacon every 20 min.
- **Antenna lesson:** the FT-991A's internal tuner must be **stored on each exact frequency** (pressed TUNE on
  14.105 and 14.078). SWR ~4 on packet was the untuned match at 14.105, not a meter fault. JS8 at 14.078 after
  tuning: ~20 W, SWR 1.0, ALC 0.2–0.47. Still to tune: 7.078, 7.104, 7.105, 7.070, 14.070.
- **Built today (all live):** Tune button never silently dead; Tune tone 0.3 → 0.9 (≈ Direwolf); Auto audio goes
  up as well as down, stops on SWR > 2.5; Tune reads meters during the tone (`63b69bd`; the pipe drain blocked
  for the whole tone); Tune log has error + Auto result; saved `tx_db` re-applied after the radio is power-cycled;
  Terminal: one link per radio + **Raw frames** pane; Site editor preview runs on a browser-restored textarea +
  script errors shown as a toast; APRS replies from someone the sysop just messaged = conversation (no menu card);
  **Operate JS8 "On the air now"** (JF8Call `message.frame`, new link kind `frame`).
- **On the air:** N0HI-7 (BPQ, Parker CO) connected on 14.105, banner and commands came through. KU0HN-1 and
  KB5YZB-7 were hard work (two calls at once collided: now blocked). APRS chat with KM4PHT-5 (Johnston).
- **JS8 receive checked:** clock −0.6 ms, decodes ~1 s after each slot, all five speeds, the FT-991A decodes 8–11 dB
  better than the SDR. One unexplained 18:09Z slot where the SDR got 3 heartbeats the FT-991A didn't.
- **site.txt:** `hamlet` page mentions w4erj.com in all three forms. Suggested how-to/why sub-pages not added.
- **Offered, not built:** Net 105 beacon text that says how to connect (Rich to choose); BPQ-style aliases
  (BBS/L/LM/SP); preview follows the cursor in the Site editor; per-slot decode comparison 991A vs SDR; Monitor
  lines for JS8 partial frames (the Operate view covers it).
- **Facebook post:** `docs/mockup/promo/hamlet-testers-facebook.png` (+ html), text in chat. Packet worded "when
  the radio is free".
- **Backups:** `~/hamlet-pi-backup/2026-12-27-pause/` (pi68-config.tgz, pi232-monitor-config.tgz).

## Earlier (2026-12-26)

- **Addresses:** main Pi is now **`rich@192.168.1.67`** (was .187, same host key; found through the SDR Pi's
  connections), console `http://192.168.1.67:8090`. SDR monitor Pi **.232**. Rich to reserve both in the router.
  Update only with `tools/pi_update.sh rich@192.168.1.67`.
- **Released:** still **0.6.3** on PyPI. main is far ahead and all of it is live on .67. **0.6.4 is due.**
- **Station state at pause:** FT-991A on JS8 7.078 PKTUSB, on the **improved long wire**. It now out-hears the SDR
  on HF packet: 37 vs 20 frames in an hour. FT-991A menu 073 DATA OUT LEVEL **100**, IF shift 0. Pi CODEC playback
  **−32 dB**, saved as `[radios.CODEC] tx_db`. SWR **2.8** on 7.078. SDR monitor on **80 m** (40 m preset now centre
  7.063 with Net 40 at 7.104 LSB). Relay still ON.
- **Built today (all live):** PKTLSB filter 500 → **1200 Hz** (500 cut the 1800 Hz tone ~19 dB); **FRACK 12**;
  Monitor shows our own connected-mode frames from the SDR copy, `TX (heard on SDR)` (Direwolf 1.7's AGW `T` is UI
  only), plus frame labels; Terminal screen survives reloads (`term_log`); listen auto-level; SDR band buttons on
  SDR cards; SDR "quiet" no longer sticks; every console follows SDR band changes (`sdr_band`); JS8 standard
  queries skip JF8Call's checksum (one frame); **transmit audio −3/−1/+1/+3 + Auto audio in Tune** (`f5a853d`).
  Notes page **Games** (link hunt, treasure hunt, MUD).
- **HF packet results:** KE0GB-1 (BPQ BBS, CO) connected and its banner came through, then fades. KF7PSM-1
  connected fine, but a waterfall click retuned the rig 300 Hz mid-session and the link died.
- **Not verified on the air:** Auto audio in a real Tune; the ALC hint thresholds 0.15/0.40 (Rich to compare with
  the radio's ALC zone); `SNR?` now one frame; TX-heard-on-SDR lines during a connect; Net 40 decodes on the SDR.
- **Offered, not built:** guard against retuning while a connected session is up (confirm on waterfall click);
  FX.25 transmit (check Net 105 compatibility first); Net 80 (3.596 **USB**) on the SDR (pkt receiver is LSB-only);
  short JS8 HAMLET macro (now 85 chars = 8 frames); re-run `tools/dw_ab.py` in a busy hour (7@30 vs A+, FIX_BITS),
  maybe QtSoundModem A/B on the SDR Pi.
- **Backups tonight:** `~/hamlet-pi-backup/2026-12-26-pause/` (pi67-config.tgz, pi232-monitor-config.tgz).

## Earlier (2026-12-24)

- **JS8 queries (2026-12-24 day):** real JF8Call only answers `@SNR?`; JS8Call's `SNR?` went unanswered (KF7MIX on 40 m).
  HAMLET now answers JS8Call-style SNR?/GRID?/INFO?/STATUS?/HEARING? itself (profile `app_answers`). See the log.
- **Released:** still **0.6.3** on PyPI. **main is well ahead** (all deployed to the main Pi): Radios v2 switches +
  ready-made helpers (to-do 48), JF8Call auto-replies shown (50), SDR fixes (remote modes skip the audio check, CW tile
  shows 14.060), CW as a listen-only preset, **Operate v2** (one pane per radio, APRS from Operate, layout switch),
  **Switchboard** tab, **Needs you** queue + corner card. 472 tests pass. 0.6.4 isn't urgent (Greg away a few days);
  Rich still to try the Radios switches.
- **Main Pi `rich@192.168.1.228`:** HAMLET main; FT-991A on JS8 14.078 (antennas swapped 2026-12-24: the FT-991A now
  has the intermittent 20 m **vertical**, the SDR has the **long wire**); UV-K6 on APRS 144.390. SDR modes point at
  **.231**. Update only with `tools/pi_update.sh rich@192.168.1.228` (waits for PTT 0 / no sessions, 3 readings).
- **Monitor Pi `rich@192.168.1.231`** (was .220; got a new DHCP address after a reboot; Rich to reserve it in the
  router): sdr-multi `--center 14066000` with js8/psk/pkt/oli/cw receivers + `--wide cwwide=14042000` (tap only);
  services sdr-multi, jf8call, fldigi-psk, fldigi-oli (7363), fldigi-cw (7364), direwolf-pkt. Wi-Fi power save off;
  journald still volatile until Rich adds `/etc/systemd/journald.conf.d/50-hamlet-keep-logs.conf` (command in chat).
  CW skimmer built in `~/src` (to-do 51; CW work paused).
- **Backups tonight:** `~/hamlet-pi-backup/2026-12-24-pause/` (both Pis).
- **Not verified on the air:** an APRS message sent from the new Operate pane; a real held CALL + Send; JF8Call
  auto-reply lines; the CW skimmer in HAMLET (not built); plus the older list further down.
- **Listen-only panes in Operate** (`c465ec9`..`b326326`): one small "RX only" pane per SDR mode (CW, PSK31, Olivia,
  JS8, HF packet) with its decodes, CQs/calls to you highlighted, Answer… -> Go, raw/clean (CW raw by default),
  Show/Hide = `[console] op_listen`. fldigi modes now show their recent receive window after a reconnect
  (`text.get_rx`, display only, never answered). **CW is thin:** fldigi-cw copies one signal at 14.060 with squelch 30,
  so mostly noise; the real CW source is the skimmer (to-do 51), which can feed the same pane. Olivia copied a real
  N0AN/K5US QSO 2026-12-24.
- **RSID on the SDR Olivia** (`6675cd7`, live 2026-12-26): `rsid = true` on `olisdr` (listen-only channels only;
  config refuses it elsewhere). fldigi-oli on .232 has RSIDWIDESEARCH 1 + DISABLE_RSID_WARNING_DIALOG_BOX 1
  (backup `fldigi_def.xml.pre-rsid`); .187 config backup `hamlet.toml.pre-rsid`. HAMLET polls fldigi every 5 s:
  another Olivia format -> shown ("... (RSID)", log kind `rsid`); another family -> put back; 15 quiet min -> home.
- **SDR monitor band switch** (`c1c582a`, live; monitor Pi now **.232**): Dashboard "SDR monitor" bar with
  20/40/80 m buttons. sdrmulti `--band` presets (40: centre 7.055, JS8 7.078, PSK 7.070, Olivia 7.072, CW 7.0293;
  80: centre 3.557, JS8 3.578, PSK 3.580, Olivia 3.5815, CW 3.5293; HF packet quiet off 20 m), live retune via
  `!band NAME` on tap port 8073, saved in ~/.config/sdrmulti-band. HAMLET polls `!band` every 60 s and moves the
  SDR modes' freqs. Backups `~/bin/sdrmulti.py.pre-bands`, `sdr-multi.service.pre-bands`. Left on 20 m.
- **Visible on JS8** (`34bcfd8`, on .228, **off until Rich switches it on** in Switchboard settings):
  `[switchboard] js8_visible`, `js8_hb_min` (30). Attended only: heartbeat every 30 min, HEARTBEAT SNR acks
  (1/station/10 min, not during others' directed traffic, not acks or relays). `@ALLCALL SNR?` stays unanswered
  (JS8Call dropped that in 0.7). Also 2026-12-25: alternating beacons (`status_more`, w4erj.com ad live on .228),
  CALL finds any JS8 station heard + map hearings, CALL answers fit one APRS message, to-do 55 mesh gateway.
- **Relay chat** is built and on .228, and **switched ON** (found `[switchboard] relay = true` at the night pause; Rich's switch). To try on air: switch on, an
  APRS station sends `CALL <a JS8 station heard>`; the first JS8 line needs Rich at the console (else Needs you).
- **Next:** Rich tries the Radios switches + Operate/Switchboard on air -> 0.6.4 (lots on main since 0.6.3) ->
  54 themes tab by tab -> Chat tab folds into Operate. Later on 53: agreement-country list, editable limits.
  Open questions for Rich: router reservations (.228, .231); journald drop-in on .231.

## Where we are

**Released:** HAMLET **0.6.3** (2026-12-23, `5d308ab`, tag v0.6.3) on PyPI and GitHub Releases
(`HAMLET-0.6.3-windows-setup.exe`), CI green (tests, release, windows); notes `$TMPDIR/rel063.md`. w4erj.com news post +
Download/home links updated and deployed. Pi .227 still runs main (same code, reports 0.6.2): `hamlet upgrade` to
0.6.3 when convenient. Note: w4erj.com sits behind a Cloudflare bot check, so `curl` gets 403 "Just a moment"; check
the site in a real browser. Map reports go to report.w4erj.com (not challenged; working).

- **0.6.3:** one Direwolf per radio, cable-missing messages, Apply only what changed, VARA any HF spot, median meters.

- **0.6.2:** one Direwolf channel per radio; `direwolf.refresh_conf` at start; 🔊 listen per waterfall.
- **0.6.1:** `CALL <call>` first version. **0.6.0:** radio first (Dashboard Radio/Mode/Band/Go), network map.

**In 0.6.3** (`a751936`, `4b57cb0`, `3ef02fe`). Tests: 408 pass, 1 skipped. Contents:

- **One Direwolf process per radio** (item 42 step 2) when HAMLET runs Direwolf and there are 2+ radios:
  `direwolf.conf`/`direwolf.service` (first radio, KISS 8001/AGW 8000), `direwolf-1.conf`/`direwolf-1.service`
  (next, 8011/8010). Upgraded stations split at start (`refresh_direwolf`); one-radio and hand-run stations unchanged.
  Windows supervisor runs `direwolf`, `direwolf-1`; also fixed: Apply in supervisor mode used to leave the old Direwolf
  running.
- **Apply** restarts and judges only programs whose files changed; a rollback says so in red and reloads the form.
- **Radio cards say what's wrong:** "UV-K6: the computer can't see its cable · sound card AllInOneCable and PTT port …
  missing. Replug; if it doesn't come back, reboot" (`hostos.missing_hardware`, status `missing`/`dw_down`; a missing
  cable counts as down even if its Direwolf briefly opens KISS while restart-looping).
- **VARA listens on any HF spot once VARA is the radio's mode** (e.g. 3.596); the guard still decides unattended.
- **Meters:** after a transmission = median SWR/ALC/watts, peaks kept (`rig.tx_summary`): no more "SWR 5.0" spikes.
- **Waterfall** in MHz with "dial" at the left edge; hover on the dashed lines; map legend wording; Station health
  ignores modes whose radio is on another mode. Also: Terminal connect via digipeaters (`b726ae6`).

**Pi moved to 192.168.1.227 (Wi-Fi, 2026-12-23)**: it went unreachable overnight while HAMLET kept running (beacons
all night); Wi-Fi power save was on. Rich to turn it off (NetworkManager `wifi.powersave = 2`) and reserve the address.
**Checked on .219:** with the AIOC missing, only the TidRadio's Direwolf restart-looped; FT-991A's `direwolf-1` stayed
up (0 restarts). After Rich's reboot (2026-12-23) the AIOC is back: both Direwolfs up, nothing missing, VARA answering
on 3.596 (§97.221(b) segment). Pre-split Pi backup: `~/hamlet-pi-backup/2026-12-23-pre-split/`.

**Website:** w4erj.com **live** (`tools/deploy_live.sh`, never writes into `api/` or `preview/`), "In development"
notice; Download points at 0.6.2.

## Discussed 2026-12-23 (answers only, nothing decided)

- **Being found on VARA:** VARA has no beacon, so callers must already know you're there. Offered (awaiting Rich's OK
  to put on the to-do list): (1) APRS status/object "HAMLET · VARA 3.596 listening" (fits item 40; also item 4 below),
  (2) the w4erj.com map showing each hamlet's current mode + frequency ("the HAMLET directory"), (3) a regular
  schedule. No unattended VARA CQs (Rich's rule; Part 97).
- **Why BBS/BPQ didn't move to VARA wholesale:** closed and paid, Windows-only, one-to-one (no shared channel/digi);
  it did win for Winlink HF and long BBS forwarding links. XARA (open) could change that: a HAMLET selling point.
- **The pitch vs BPQ:** BPQ is network infrastructure for sysops; HAMLET is a station for operators, cross-mode,
  guarded, browser-set-up, and a friendly front end *to* BPQ nodes (Terminal → KP2L-10, K1AJD-7). BPQ has and HAMLET
  doesn't: NET/ROM node networking, bulletin flood/BBS forwarding (FBB/B2, NTS), RMS gateway, telnet/AXIP, APRS
  digi/IGate, hardware TNCs/Pactor/ARDOP, chat network, decades of use. Draft pitch line:
  *"Packet and BBS software was built for sysops running networks. HAMLET is for the rest of us: your station on
  APRS, JS8, packet and VARA, set up in a browser, with the Part 97 rules built in. It connects to the BBS and node
  network you already have; it doesn't replace it."* Offered: a "How HAMLET fits with BBS/BPQ" page for w4erj.com
  (draft for review, not written). Caution recorded: HAMLET must stay small or it becomes what Rich dislikes in BPQ.

## Discussed 2026-12-23 daytime (paused again)

- **Pi off the network again** (.227, "No route to host", ~midday): same Wi-Fi drop pattern; HAMLET itself kept running
  overnight. Rich to reboot and set `wifi.powersave = 2` (NetworkManager conf.d), reserve addresses in the AT&T router.
  He may move it to Ethernet over **powerline adapters**: warned they add HF noise and can drop on HF transmit; test the
  40 m noise floor with them unplugged/plugged and a JS8 transmission. Ethernet = a new address (reserve both).
- **Rich ordered an Alinco DR-135** for 2 m packet: rear DB-9 data port (check the version's pinout before a cable),
  13.8 V supply, no CAT, so a fixed radio with its own Direwolf. Will replace or join the TidRadio.
- **"What to run" page mockup:** `docs/mockup/radio-guide/` (`6dd06c7`): station recipes, cheap options per job (tabs),
  radio-elsewhere-on-the-property A/B/C. Waiting for Rich: prices (placeholders), radio list, where it goes on the site.
- **Remote radio elsewhere on the property:** A) move the antenna (works), B) radio + small Pi over the LAN (item 37,
  coming; today only if all Direwolf radios are on that host since `[tnc] host` is global), C) single-frequency
  digipeater on 145.010 (works, halves throughput). **Managing a remote Pi over RF only:** offered (not on the to-do
  yet): health beacons/APRS telemetry + a few fixed commands over connected packet with clear-text challenge-response
  auth and automatic undo; no arbitrary config editing over the air.
- **VARA FM:** HAMLET already runs XARA with `--fm narrow` for a VARA mode on a VHF frequency (never tested on air).
  NR5P's main may lack x0rro's 0.1.3 FM "reply window" fixes (on branch `upstream-0.1.3-fixes`); check before testing.
- **Resilience:** what's on GitHub vs only on this host, see "If this host dies" below.

## If this host dies (what's where)

- **On GitHub (safe):** `2richjohnson/hamlet` (code, docs, this page, mockups), `2richjohnson/w4erj.com` (site);
  releases on PyPI/GitHub.
- **Only on this host (back up separately):** Hermes itself (memory, skills incl. the ham-radio skill, chat history):
  `hermes backup -o file.zip`, restore with `hermes import file.zip`; `~/hamlet-pi-backup/` (Pi config snapshots,
  kept out of git on purpose); `~/.config/w4erj/api-config.php` (map admin token); `~/.ssh/id_ed25519` (Pi) and
  `~/.ssh/w4erj_bluehost` (site SFTP), or just make new keys and re-authorise them; `~/w4erj-backup/`.
- **Elsewhere:** the Pi's own state (backed up here), the map database on Bluehost (`api/`), gh CLI login (re-login).

## SDR monitor Pi (built 2026-12-23 evening)

Rich's second Pi **192.168.1.220** (Pi 4, 8 GB, Pi OS Lite, user rich; was a W3GJR test install: HAMLET and Direwolf
there are **disabled**, config backed up in `~/hamlet-pi-backup/2026-12-23-pi220/`). RSP1A on a small 20 m vertical.
Everything on it is **receive only**; linger is on.

- `sdr-multi` (user unit): `~/bin/sdrmulti.py --rate 96000 --center 14090000 --rx js8=14078000@0 --rx psk=14070000@1
  --rx vara=14105000@2`: one SoapySDR stream -> USB receivers -> `hw:Loopback,0,N`; programs read `sdr_js8` / `sdr_psk`
  / `sdr_vara` (`~/.asoundrc`, Loopback 1,N). ~35% of one core. SoapySDRPlay3 built into `~/.local` (no sudo), needs
  `SOAPY_SDR_PLUGIN_PATH=~/.local/lib/SoapySDR/modules0.8`. Logs `~/sdrmon/`.
- `jf8call` (headless, tx off, auto-reply off, WS on 0.0.0.0:2102), `fldigi-psk` (xvfb, XML-RPC 0.0.0.0:7362,
  config `~/sdrmon/fldigi-psk/`). `xara-monitor` (`--monitor`) **disabled**: XARA's 2300 Hz passive decoder can't keep
  up on one Pi 4 core (needs a Pi 5 / faster box).
- Main hamlet (.228): receive-only modes `js8sdr` (url ws://192.168.1.220:2102) and `psksdr` (host .220, 7362);
  radios named "SDR · JS8", "SDR · PSK31". Code: `Channel.remote` (`238643f`, `05315c4`, `1a3af34`): remote modes are
  their own radios, get no local program/unit/settings, aren't judged by the rig; the JS8 link uses the mode's host.
  Backup before: `~/hamlet-pi-backup/2026-12-23-pre-sdr-monitor/`.
- Verified: WWV 10/15 MHz 40-50 dB over noise, freq within 6 Hz; one JS8 decode (WJ7CA, 40 m) on the 20 m vertical;
  sensitivity limited by house RF noise. **To check tomorrow:** overnight/morning decode counts on 20 m JS8 + PSK31.
- **HF packet (added later 2026-12-23):** receiver `pkt=14105000@2:lsb` (Net 105, 14.105 LSB, 1600/1800) ->
  `direwolf-pkt` on .220 (receive only: no PTT, `ADEVICE sdr_pkt null`, KISS 8001/AGW 8000, `~/sdrmon/direwolf-pkt.conf`).
  Main hamlet mode `pktsdr` (host .220, api_port 8001, receive_only, monitor tcp/pkt): read-only KISS reader
  (`Station._remote_kiss_loop`, `remote_kiss` in status), never answers; `Channel.uses_direwolf` is False for remote
  modes so the local Direwolf configs don't change (`a5b686a`). All three loopback capture PCMs (`sdr_js8`, `sdr_psk`, `sdr_pkt`) are `type plug` pinned to S16/48k/2ch in
  `.asoundrc` (2026-12-24: after a reboot JF8Call/fldigi opened first as FLOAT and sdr-multi restart-looped 204 times). **Waterfall/🔊:** `monitor = "tcp://host:8073/<rx>"`, served by
  `sdrmulti.py --tap-port 8073` (`eb59f81`).
- Rich may move the **long wire** to the SDR (the vertical is intermittent): if it's the FT-991A's antenna, put
  HAMLET in listen-only first (VARA auto-answer and JF8Call auto-replies would transmit into no antenna).
- Next: band picker for the monitor (only listening, so any time), VARA monitor on faster hardware, CW decoders
  (ggmorse, CW Skimmer on the Surface; record-and-replay IQ for fair comparison), HF packet once remote Direwolf exists.

## Next (suggested order)

1. Rich's answers: findability items on the to-do list? BBS/BPQ page draft? (0.6.3 published 2026-12-23.)
2. **Radios v2 + free band choice** (item 41; mockup `mockup/radios-v2/` waiting for Rich's OK). Also fixes Setup step 2
   saying "the radio isn't on any of these" when VARA is on an unlisted spot like 3.596.
3. **Transmit audio slider + live meters** (item 46), needs Rich at the radio.
4. On-air checks (below), and Greg's .220 on the new build once released.

## Test session 2026-12-22: what happened

- **Greg's/2nd node .220** (W3GJR, sysop Greg, APRS only, AIOC 713b68ba): upgraded to 0.6.2 by me via
  `/api/update/install` (Rich's own click didn't reach the server: no upgrade-state.json; unclear why). No SSH key on
  .220 (Rich hasn't added `~/.ssh/id_ed25519.pub`).
- **.219 TidRadio AIOC (serial 7f49404e) dropped off USB twice** (15:39 and 18:31 EST). The Pi 4 USB controller wedges
  (`WARN: invalid context state for evaluate context command`, descriptor read -110/-71); only a **reboot** clears it.
  The 18:31 drop coincided with VARA 40 m transmissions: suspect HF RF into the AIOC/USB. **Cleared by Rich's reboot 2026-12-23.** Ferrites / shorter lead suggested.
- **KP2L-10** = Winlink RMS packet node, EM93cn, 145.010, digipeats. Rich reached K1AJD before through it.
  **K1AJD-7** = TPRFN hub (LinBPQ BBS + Winlink, Hephzibah GA, ~40 mi): VARA HF scans 80 m 00-10Z (3.586/3.587/3.593/
  3.596), 40/30/20 by day (7.1013/7.1022/7.1032/7.115, 10.147, 14.1065), also 145.010 packet. Hub directory:
  https://tprfn-health-dashboard.lovable.app/hubs . No VARA connect succeeded yet.
- **VARA bandwidth was 500 Hz** (hubs use 2300): Rich's two Applies were **rolled back** because Apply restarts and checks
  Direwolf, which couldn't start (missing AIOC). I set `bw = 2300` directly (hamlet.toml + xara unit via `xara_unit`,
  restarted only xara-vara and hamlet; backup `~/hamlet-pi-backup-20261222-1940-bw`). Waterfall lines now 350/2650 Hz.
- **XARA stops listening when the dial isn't on one of the mode's frequencies** (3.596 isn't in VARA's list) — Rich
  tuned 80 m by hand; answering incoming VARA is off there until the frequency is added.
- **SWR 5.0 / ALC 1.0 readings are probably HAMLET's peak-hold catching key-up spikes** (radio meter not red; rigctld
  reads SWR 1 idle). Pi CODEC playback lowered **−20 → −26 dB** (`amixer -c CODEC sset PCM 6dB-`) for ALC.
- Pi .219 is on main (0.6.2 + via) installed from the GitHub zip.

## Station state (Pi `rich@192.168.1.219`)

- **Pi:** a Pi 4 with 4 GB, running Debian 13. `~/hamlet-venv` runs **0.6.2 + main** (installed from the GitHub zip).
- **User services**, all active:
    - `rigctld` (4532);
    - `direwolf` (TidRadio: AGW 8000 / KISS 8001) and `direwolf-1` (FT-991A: AGW 8010 / KISS 8011), since 2026-12-23;
    - `jf8call` (WS 2102);
    - `xara-vara` (8300/8301);
    - `fldigi-fldigi` (XML-RPC 7362);
    - `hamlet` (:8090).
- **Pat 1.1.0** at `~/bin/pat`. Its config `~/.config/pat/config.json` has W4ERJ and EM93, but **no password yet**: Rich is
  recovering it. Then he runs `EDITOR=nano ~/bin/pat configure`, then *Send a test* (Messages tab).
- **Channels** in `~/.local/share/hamlet/hamlet.toml`:

| key | what | frequencies |
|---|---|---|
| `aprs` | APRS, UV-K6/TidRadio + AIOC 7f49404e, W4ERJ-10 | 144.390 |
| `vhf` | Packet, same radio/AIOC, W4ERJ-7 | 145.010 (shares Direwolf channel 0 with `aprs`) |
| `net105` | HF packet 300 bd, W4ERJ-7 | 14.105 LSB, 7.104 LSB, 10.144 LSB (Net 105/40/30) |
| `js8` | JF8Call, W4ERJ | 7.078 USB, 14.078 USB |
| `vara` | XARA, W4ERJ, **2300 Hz** (since 2026-12-22) | 7.105 USB, 14.105 USB |
| `fldigi` | PSK31, no PTT configured | 7.070 USB, 14.070 USB |

- `[winlink]`: enabled, to W4ERJ, after 120 min. `[console]`: `start_tab` defaults to `flow`.
- **Backups on the Pi:** `hamlet.toml.pre-fldigi`, `.pre-js8-20m`, `.pre-winlink`, `.pre-net40` (and older).
- **Snapshot on the dev host:** `~/hamlet-pi-backup/2026-12-20-v040/pi-config.tgz`. It's outside the repo because it holds
  station details, including Pat's config.
- **Programs built on the Pi:** XARA (`~/src/xara`, NR5P fork, alsa only) and JF8Call (`~/src/jf8call`), both in `~/bin`.
- **Update the Pi:** `~/hamlet-venv/bin/hamlet upgrade`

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
11. **First HELLO test** with the second hamlet node (both on 0.3.0 or later, same JS8 frequency).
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
16. **Winlink radio route** (Rich: a second HT + AIOC parked on the gateway frequency, no CAT needed). The gateways near
    Aiken are on 145.010: **KP2L-10** (EM93cn) and **KQ4YZA-3** (EM93dl). The route is Pat `ax25+agwpe` via a second Direwolf
    channel, and Pat's keying must go through the guard first. Do a one-off attended test connect to KP2L-10 first.
17. **Pat web mail** (`pat http`) as a LAN user service on :8080. Ask first whether the Pi becomes his main Winlink client,
    because Pat's normal connect downloads the inbox.
18. **"Via Winlink" route** in Messages, and visitors' `MSG` to absent hams over Winlink (after his own test works).
19. **Preset editor check:** warn when a new preset's frequency and sideband aren't on any channel, and offer to add it (offered).
20. **Update the HAMLET repo README** (it still says "not yet on the air" and mentions a 145.010 node that doesn't exist; offered).
22. **Upgrade polish:** make `backups/` mode 0700; a real rollback drill on a throwaway venv.
25. **Simpler radio setup: BUILT on main (b336713), not released.** Mockup `mockup/radios-setup/`; code
    `radiotools.py` + the Radios tab.
    - **Device dropdowns:** sound card, CAT port and PTT, with "Other…" and ↻ Rescan. `/dev/ttyS*` built-in UARTs
      are hidden.
    - **Detect** (`/api/radios/detect`): rigctld is paused (no-block stop + SIGKILL; the unit now has
      `TimeoutStopSec=3`). It sends exactly `ID;` on each port × baud (38400 first), RTS low then raised (raised
      first on rigctld's own port). Yaesu IDs map to Hamlib models via `YAESU_IDS` (from Hamlib newcat.h); there's a
      rigctl fallback for model ≥ 3000 (Icom). Ports used for PTT, and if01 of a dual-port cable, are never opened.
      **Verified on the Pi:** it found the FT-991A (ID0670, 1035, 38400, RTS raised: CAT RTS is on) in 9 s and
      rigctld came back.
    - **Test CAT:** a read-only refresh of the running rigctld. Verified on the Pi: 7.078 PKTUSB, 15 W, 6 ms.
    - **"Add a radio" band picker:** rows from `radiotools.BANDPLAN`, tags from the real guard via
      `/api/radios/rules`.
    - **Tune:** a WSJT-X-style toggle with a red button, 15 s limit, Esc, attended only, `guard.check(kind="test")`,
      keyed before "on", CW ID after, power restored. **NOT yet tried on air: needs Rich attending.**
      Linux only (aplay); Windows refuses clearly, and CW ID has the same Windows gap.
    - Pitfalls found: a leading `;` makes an FT-991A answer `?;`, and rigctld ignores SIGTERM for the whole 90 s
      systemd timeout.
27. **Radio first: BUILT on main (`525fdd8`, `03069e6`, `dc8d089`), not released; on the Pi since 2026-12-22.**
    Mockup `mockup/radio-first/`. Code `onair.py`, `guard.inactive`, `/api/onair*`, Dashboard and Radios tab.
    - **No config change.** Radios are derived from the existing `[[channel]]` entries, one per sound card. The CAT
      radio is the `[rig]` card; JS8 without a card belongs to it. Names come from optional `[radios.<card>] name`
      (Rename button), else the rig name, else "(UV-K6)" from a channel name. A `[[radio]]` migration is NOT needed.
    - **Dashboard:** radio cards (live mode and frequency) → Radio ▾ → band chips → modes with the guard's
      tag → frequency ± 1 kHz (CAT) or fixed (no CAT) → **Go**. The picker starts on the mode the radio is tuned to.
    - **Go** = tune (CAT), start that mode's program, stop the radio's other mode programs, close sessions on those
      channels, and the guard refuses sending on them ("off" on the channel cards). Saved in `<data>/onair.json` and
      restored on restart. **Until the first Go, nothing changes:** every mode listens, as before.
    - **Announcement pop-up after Go:** CAT radios only, through the guard (attended). JS8 @ALLCALL HELLO, packet
      UI HELLO, PSK31 text, VARA CQ (fixed text). Once per mode+band per 30 min; "don't ask for this mode" goes in
      `[console] announce_never`. The old HELLO banner stays quiet for that channel.
    - **Radios tab:** one card per radio (sound card, PTT, modes with Details/Remove, "+ Add a mode"), with the CAT
      and Tune sections inside the CAT radio's card. Per-mode settings are folded under "Mode details".
    - **NOT tried on air yet:** pressing Go on the Pi (it restarts services), and the pop-up's Send.
    - **Rich to decide:** the Pi has a second APRS channel `aprs2` ("APRS", W4ERJ-10, port 12, same AIOC) that shows
      up as a duplicate APRS on the UV-K6. It looks like a leftover; remove it?
    - **Later:** a "shared spot" option (Net 105: packet LSB + VarAC USB, eventually Mercury / Modem73), an
      **SDR receiver** watching several frequencies, CW as a mode (HIGH risk).
26. **JS8 in "Add a radio": BUILT on main, not released.** Greg (FTDX10, fresh Pi OS Lite) is the first user.
    - **Programs:** JF8Call run by HAMLET (Linux service stations), or the ham's own JS8Call through its TCP API
      on 2442 (the console shows the JS8Call settings to tick).
    - **Install:** `hamlet install jf8call` or the console's Install button (a transient unit
      `hamlet-install-jf8call`). It builds `jf8install.PINS` (gfsk8 bd6457e + jf8call 9f47f04, v0.6.6-ALPHA) with
      the **Qt 6.8 fix** `#include <QJsonDocument>` in mainwindow.cpp (upstream bug: worth reporting to N0GQ), into
      `~/.local/bin/jf8call`. **Measured on the Pi 4: 349 s.**
    - **System packages:** need sudo. The console shows `sudo apt install -y git cmake ninja-build g++ qt6-base-dev
      qt6-websockets-dev libhamlib-dev portaudio19-dev`.
    - **Apply** (only for JS8 channels that have `audio`, i.e. made by Add a radio): writes `~/.jf8call/settings.json`
      (callsign, grid4, hamlet_<key> audio, NET rigctl 127.0.0.1:4532, heartbeats off, txEnabled), stopping
      jf8call first so it can't save over the file. Also writes `jf8call.service`. JS8 channels now join the shared
      card in .asoundrc.
    - W4ERJ's hand-made JS8 channel (no audio field) is never touched.
24. **Network map: BUILT on main, not released (0.6.0 waits for Rich's OK).** Mockup `mockup/network-map/`.
    - **HAMLET side:** `netmap.py` + `[map]` (`enabled`, `grid6`, `url`). The Network map tile and panel show exactly
      what's sent; the API is `/api/netmap` (`/api/map` is the Heard map). It reports every 10 min and on change, and
      never from the simulator or without a grid. The first report returns a key (`<data>/map-key`, 0600); later
      reports are HMAC-signed; unticking sends a signed leave. Identical channels are merged.
    - **Collector:** `~/w4erj.com/api/` (PHP 8.3 + SQLite: report.php, admin.php, lib.php; tests in `tests/test_api.py`
      with a static PHP at `~/.local/php/php`), deployed by `tools/deploy_api.sh` to `website_447f6270/api/`. The admin
      token is in `~/.config/w4erj/api-config.php` (never committed). `map.json` is public (no-cache, CORS *).
    - **Route around Cloudflare:** reports go to **https://report.w4erj.com/api/report.php**. The subdomain was made
      in cPanel (Domains → Create, docroot `public_html/website_447f6270`), has an unproxied A record to 50.6.19.97,
      and its own Let's Encrypt cert via AutoSSL. w4erj.com and www. go through Cloudflare, which gives programs a 403
      challenge. The map page reads `/api/map.json` on w4erj.com, and report.w4erj.com elsewhere. `mail.w4erj.com`
      reaches the same server too (fallback).
    - **W4ERJ is the first dot** (the Pi runs main; its config backup is `hamlet.toml.pre-map`). The page is live at
      w4erj.com/preview/map/ and on GitHub staging.
    - **Pi config note for Rich:** net105 lists only 14.105 LSB again (Net 40/30 dropped, probably through the Radios
      tab), and a new `vhf` 145.010 packet channel and `aprs2` channel share the AIOC.
    - **Bluehost quirk:** some missing paths return 500 instead of 404 (e.g. `cgi-bin/x`). It isn't ours; ignore.
    - **Later:** a cleaner `report.w4erj.com` (a cPanel subdomain plus an unproxied A record) if wanted; "heard via"
      only for stations that sent a HELLO.
23. **macOS (Rich has a Mac; on hold by his choice).** Do it in levels:
    1. pipx install plus a macOS job in CI, about a day.
    2. Real radio on a Mac: Hamlib/rigctld and Direwolf from Homebrew (confirm Direwolf there), Mac sound-device
       names instead of ALSA, launchd instead of systemd. JS8Call has a Mac app; JF8Call on Mac is unknown. No VARA
       (Windows-only; XARA is ALSA-only).
    3. A signed and notarized .dmg, which needs a $99/yr Apple developer account: defer until there's demand.
    4. Upgrade now via launchd.
21. **Website:** publish to the root with an approval step; Rich reviews the draft wording (About, home).
14. **APRS → JS8 live bridge** (diagram 7, idea). A bridge session opened from Rich's HT: allow-listed calls plus a PIN, one bridge at a time,
    closed by `73` or 10 idle minutes, no status chatter.

28. **Dashboard v2: BUILT on main (`0571494`), on the Pi 2026-12-22, not released.** Mockup `mockup/dashboard-v2/`.
    Verified on the Pi: both waterfalls show live audio (FT-991A and UV-K6 through the AIOC). Rich removed `aprs2`.
    Presets: gone from the console; any saved in hamlet.toml are kept untouched.
29. **"Mode", not "channel", on screen: BUILT (`5f6eafc`), on the Pi.** Rich asked whether channels are needed: they stay
    as the internal per-mode record and `[[channel]]` in hamlet.toml (call/SSID, frequencies, port, sound card, PTT,
    beacon), but no tab shows the word any more (checked every tab on the Pi). The Dashboard's per-mode cards became one
    "Modes running" card: one line per mode, Beacon/Announcement/CQ editors folded, switched-off modes in one line.
30. **One mode per radio from the start: BUILT (`b3d661e`, `da08a31`, `a331d93`), on the Pi 2026-12-22.** Before, a radio
    nobody had pressed Go for ran every mode, which is wrong for a no-CAT radio: the UV-K6 can only be on one frequency,
    and the guard can't see its knob (a 145.010 beacon could go out on 144.390).
    - At start (`OnAir.restore` → `pick_default`): CAT radio = the mode it's tuned to (none if on no mode's frequency);
      no-CAT radio = its first mode. Marked `"auto"`: they follow the radio on every restart until the sysop presses Go.
      Never retunes on its own. Dashboard shows a one-time note of what it picked (OK hides it, localStorage).
    - No-CAT radio: picking another mode says "Turn the UV-K6 to 145.010 first, then press Go".
    - Pi now: FT-991A → JS8 (auto, where it was tuned), UV-K6 → APRS (auto). xara-vara and fldigi-fldigi stopped.
    - XARA exits 130 on SIGTERM, so a stopped xara-vara showed "failed": units now have `SuccessExitStatus=130 143`
      (generator + Pi units patched, `.bak` kept).
    - Workflow tab: off modes aren't "to look at"; step 2 mode cards now switch through Go, not just retune.
    - Backup before this: `hamlet.toml.pre-onemode` (config unchanged; state is `onair.json`).
31. **TO DO: waterfalls the same size** (Rich, 2026-12-22). The CAT radio's is 192 px + a 22 px Hz scale, the others
    170 px with no scale. Make them one height (192 / 170 phone / 260 enlarged), the same 0–3,500 Hz scale under each,
    and the same header and level rows so tops and bottoms line up. Console only.
32. **TO DO (after 0.6.0): VARA slot etiquette.** VarAC calls CQ on the calling frequency (14.105 / 7.105 USB) and talks on a
    nearby slot; HAMLET's VARA mode holds sessions on the calling frequency itself. Announce there, listen on a slot.
    Notes: [Cross-Mode Reach](reach.md#6-vara-frequencies-and-varac-etiquette).
33. **Direction (draft):** JS8 is the starting backbone, pull-style (every unattended send is a reply). Single-mode hamlets
    keep the microsite and message store; cross-mode hamlets bridge. Notes: [Cross-Mode Reach](reach.md).
    Decided 2026-12-22: `CALL W4C` (no bare-call shortcut); no APRS-IS yet; day/night schedule set by the user.
35. **0.6.0 RELEASED 2026-12-22** (PyPI + Windows installer, `d194bc8`, release notes on GitHub). The Pi was upgraded with
    `hamlet upgrade` from 0.5.1 (backup `backups/0.5.1-20261222-1447Z`, plus `hamlet.toml.pre-060`): it worked end to end.
    Greg: console **Upgrade now** (Software tile) or `hamlet upgrade`; then Workflow → Network map; JS8 via Radios → Add a radio.
    **Still not tried on air:** Go, Tune, the announcement's Send.
36. **Website (preview) updated for 0.6.0** (`~/w4erj.com` `f280343`, `ac6d356`): news post, wiki (radios, operating, modes,
    install), **Where HAMLET is heading** (`hamlet/ideas.md`, the three diagrams), **Comments** page. Map Mode filter uses the
    modes a hamlet is on *now* (report field `"on"`, HAMLET 0.6+; collector keeps it; older reports count as on).
    - **Comments:** `api/comment.php` (honeypot, 3 s minimum, 5/hour per hashed IP, 200/day, no IP stored), review page
      `w4erj.com/preview/review/` with a comments-only **review_token** in `~/.config/w4erj/api-config.php` (admin token still
      separate; review token can't touch the map). Form and review talk to `report.w4erj.com` directly: Cloudflare challenges
      posts to w4erj.com, and mod_security returns 406 to a HeadlessChrome user agent (real browsers are fine).
34. **Rule (Rich): automatic band/mode changes only with the operator at the keyboard, with a warning on every change**
    (check the radio is tuned, SWR sane, not stuck transmitting). **FIXED in 0.6.0 (`218867f`):** before, after a restart,
    `OnAir.restore()` retunes the CAT radio back to the sysop's saved spot by itself. It should only do that while attended,
    with the warning; otherwise show "radio is on X, your mode wants Y: switch?". Automatic picks at start already never retune.
    - Why: on the Pi, HF packet is only on 20 m, so the band-first picker hid it on 40 m ("4 modes, 3 options").
    - Picker in one row: Radio ▾ → **Mode ▾ → Band ▾** (bands of that mode only) → frequency ± 1 kHz → Go.
    - The guard tag becomes a quiet explained line ("can answer on its own" / "only while you're here").
    - **Presets removed** (they retune without telling HAMLET the mode); the frequency dial stays.
    - **One small waterfall per radio**, side by side (stacked on a phone), click to enlarge. Click-to-tune only with
      CAT; the UV-K6 shows its FM audio, look only. One audio stream per sound card, only while watched.
    - **Recently heard** scrolls in a 360 px box like Activity, sticky column titles, keeps 100.
37. **TO DO: radio heads over the LAN** (Rich, 2026-12-22: "a whole bunch of transceivers… a cluster"). One brain, several
    radio heads: a second Pi runs only the modem programs for its radios (Direwolf, JF8Call, rigctld, all TCP already),
    and the main HAMLET uses them over the LAN, keeping the only message store, guard, identity and console. **Not** a
    cluster of equal hamlets (store sync, who answers, one guard across boxes, failover: too fragile). First step: check
    which channel kinds already honour `host` (JS8 API, rigctld, Direwolf KISS/AGW) and what Direwolf needs to accept LAN
    clients; then a "this radio is on another Pi" option in Add a radio. Test bed: Rich's second node at .220 (AIOC).
38. **TO DO: external KISS TNC (USB, serial or Bluetooth)** (Rich, 2026-12-22: TH-D74 / Bluetooth TNC). A mode whose
    modem is outside HAMLET: KISS over a serial port (`/dev/rfcomm0`, `/dev/ttyACM0`, Windows COM) or TCP, instead of
    Direwolf + a sound card. Covers TH-D74/D75 and Mobilinkd TNC3 (classic Bluetooth SPP), NinoTNC, TNC-Pi, Kantronics.
    Quiet auto-reconnect and "TNC offline" on the radio card; no waterfall, no CAT (frequency is declared, like the UV-K6).
    Pairing stays in the OS (bluetoothctl / Windows Settings), HAMLET only explains it. BLE-only TNCs (TNC4?) later.
    Packet/APRS only. Effort: a day or two plus the Add a radio card.
39. **TO DO: touch tone (DTMF) from any HT** (Rich, 2026-12-22; on w4erj.com ideas as an idea). Callsigns in APRStt
    two-key form (`9A` = W) with its checksum; codes `*call#` me, `1#` mail (read out), `2call#` WHERE, `3#` CHAT,
    `4call#n` canned message (1 call me, 2 QRV here, 3 73…), `0#` spoken menu. Direwolf decodes DTMF/APRStt and has a
    speech hook; voice with Piper (espeak-ng fallback), or CW. **Part 97:** voice/CW replies aren't data (§97.221), so on
    simplex attended only (guard); unattended only on a repeater with its owner. Optional PIN for reading your own mail.
    Fiddly bit: playing speech into Direwolf's sound card. Effort about a week; mockup the key card first.
40. **TO DO: Local Info object on APRS** (WB4APR's Local Info Initiative, Rich 2026-12-22). The hamlet sends itself as an
    APRS object, e.g. `;W4ERJ-HL*` with a frequency in the comment ("hamlet JS8 7.078 msg ? to W4ERJ-10"), so APRS radio
    screens list it and Kenwood/Yaesu can tune from it (check the frequency-object format, aprs.org/localinfo.html).
    Keep it local: our own path only (no WIDE2-2), slow (30 min), and only when the channel is clear (Direwolf does
    that). Fits protocol.md's "local info" record. Credit + quote of his Universal Text Messaging goal: done on
    w4erj.com (What is HAMLET, About).
41. **Radios v2: tick the modes. MOCKUP, waiting for Rich's OK** (`mockup/radios-v2/`, 2026-12-22). Rich: "is it necessary
    to really add a mode… check boxes for modes the radio can accommodate… set frequency or select from a dropdown of
    previously used". Each radio card lists the modes its coverage allows (HF / 6 m / 2 m-70 cm, asked once when adding
    a radio, read from the model with CAT); tick = available on the Dashboard (one runs at a time); frequency chips with a
    dropdown "Used before on this radio" + band plan (guard tag per row) or type + Enter; SSID automatic; one Save per
    card (Direwolf restarts); warnings: APRS off 144.390, packet on 144.390. Unticking keeps settings. Add a radio is
    hardware only. Same `[[channel]]` underneath (no config migration); needs per-mode "used" history and the radio's
    coverage stored. Why: on .220 Rich's packet add was never applied (Apply step) and APRS ended up "on" 145.010.
    Listen button (🔊 per waterfall) BUILT `1f46c4f`/`3e28925`, on the Pi, not released.
    **2026-12-24, merged with to-do 48** (Rich: "do we still need the add a mode button?" ... "yes, proceed"): second
    mockup `mockup/modes-checklist/` adds: programs come with HAMLET (setup/Upgrade fetch JF8Call+XARA+libs; fldigi
    asked once at setup, else installed when its switch is turned on); switch fills sound card/PTT/CAT from the radio
    and frequencies from the band plan (attended-only bands dashed); VHF radios list only VHF modes; upgrades
    ANNOUNCE a new mode on the radio card, never switch it on. Build the two mockups as one Radios v2.
42. **Step 1 BUILT (`da41aea`, on the Pi 2026-12-22): one Direwolf CHANNEL per radio.** A radio's packet/APRS modes
    share its sound card's channel (Config.dw_channels/dw_port/from_dw; the station translates at the KISS/AGW wire and
    files traffic under the mode the radio is on, via guard.inactive). Found because Direwolf 1.7 has only channels 0-5:
    the TidRadio's Packet mode was written as ADEVICE4/CHANNEL 8, silently ran on APRS, and KP2L-10 (Winlink RMS packet
    node, EM93cn, 145.010) "connected on APRS" and was hung up by the guard. One radio's modes must share a speed for
    now (clear ConfigError). Pi backup ~/hamlet-pi-backup-20261222-1659. **Step 2 BUILT (2026-12-23, `a751936`, on
    .219): one Direwolf *process* per radio** when HAMLET runs Direwolf and there are 2+ radios (`Config.dw_instances`:
    `direwolf.conf`/`direwolf.service` for the first, `direwolf-1.conf`/`direwolf-1.service` on KISS/AGW +10 for the
    next; the radio is channel 0 on its own Direwolf; HAMLET's channel numbers unchanged, translated at the wire).
    An upgraded station splits by itself at start (`refresh_direwolf`). Hand-run Direwolf and one-radio stations
    (Greg's) unchanged. Checked on .219 with the AIOC missing: TidRadio's Direwolf restart-loops alone, FT-991A's
    `direwolf-1` up (0 restarts). Pre-split backup ~/hamlet-pi-backup/2026-12-23-pre-split.
43. **BUILT (2026-12-23): say what's really wrong on the radio card** (Rich, 2026-12-22). Setup step 1 and Station
    health now say "UV-K6: the computer can't see its cable · sound card AllInOneCable and PTT port … missing. Replug;
    if it doesn't come back, reboot" (`hostos.missing_hardware`, status `missing`/`dw_down`). Still to do: the
    "stuck transmitting" hint. Original note: Instead of "Direwolf not connected": "TidRadio:
    the Pi can't see its cable (All-In-One-Cable)" when the configured sound card / serial port is missing; also hint
    "radio may be stuck transmitting" when receive audio flatlines or the cable resets right after a transmission.
44. **REVIEW LATER: forwarding between modes** (Rich, 2026-12-22: "save all this for a later review and deep dive").
    Added 2026-12-23: **live APRS ↔ JS8 chat relay** (not built; pace, 67-char split, attended-only JS8, start via
    CALL, worth it?) in [forwarding](forwarding.md) item 2.
    Notes page `forwarding.md`: what's built (one store; MSG in on 5 modes; R pull on all; push only over APRS; CALL
    introduces) and not (store-and-tell on every mode, connect greeting "1 message for you", live relay, hamlet-to-
    hamlet forwarding, TTL), with open questions.
    Added: Rich's use case JS8 → APRS (one hop via his wide-coverage digi) → friend's hamlet → HF packet, and the proposed
    first hamlet-to-hamlet step `MSG D@B text` (one hop over APRS, attributed to the sender, dedupe, no re-forwarding,
    per-hour limit). Test the digi path first with a plain APRS message to the friend.
45. **0.6.2 RELEASED 2026-12-22** (`66c3cfa`, PyPI + Windows installer, notes on GitHub, w4erj.com news post + download).
    One Direwolf channel per radio (42 step 1), `direwolf.refresh_conf` rewrites a HAMLET-made direwolf.conf at start
    (keeps .bak, never touches a hand-made one, restarts Direwolf once with --no-block), listen button, no lookups of
    garbled calls. Pi .219 upgraded with the real `hamlet upgrade` path (PyPI lagged ~1 min: upgrade retried, fine).
    Greg's .220 still 0.6.1 (Rich and Greg testing tonight).
46. **BUILT 2026-12-26 (`f5a853d`, live on .67): Transmit audio control** (meters part done earlier in 47). Not yet tried on the air: Auto during a real Tune; the ALC thresholds (0.15 / 0.40) are a first guess. **Original:** (Rich, 2026-12-22: "yes on to do"). A "Transmit audio" slider on
    each radio card (dB steps, the Pi's playback level for that sound card: one knob for every mode on it), live ALC /
    power / SWR while Tune runs (attended), "ALC moving: lower the audio" hint, optional Auto step-down; saved in
    hamlet.toml and re-applied at start; per-mode offset later. **With it:** rig.py meters show the typical reading of a
    transmission, not the max (key-up spikes gave "SWR 5.0", "ALC 1.0").
47. **Mostly BUILT 2026-12-23 (`a751936`): Apply restarts and judges only the programs whose files changed, and a
    rollback is shown loudly with the form reset to what's in effect; XARA listens on any HF spot once VARA is the
    radio's mode; waterfall in MHz with "dial" at the left edge and hover text on the dashed lines; map legend; SWR/ALC
    after a transmission = median with peaks kept (`rig.tx_summary`). Left: free band choice (41), the .220 upgrade
    click. Original list (small fixes found 2026-12-22):**
    - Apply should only verify the programs it changed (a VARA change was rolled back because Direwolf couldn't start
      for an unrelated missing cable), and a rollback must show next to the form (it looked saved). (Part of 43.)
    - XARA listening is turned off when the dial isn't on a listed frequency: with free band choice (41) any band-plan
      spot for the mode should count (the guard still decides unattended).
    - Waterfall scale: MHz like the radio (7.1042), left edge labelled "dial"; dashed lines say what they are on hover.
    - Heard map legend: dashed ring = "looked up online, or borrowed from the same call with another SSID".
    - Dashboard: free band choice (Mode → every band-plan frequency on bands the radio covers, "used before" first; Go
      just goes): fold into Radios v2 (41).
    - "Upgrade now" click that didn't start anything on .220: find out what Rich saw.
    - VARA in HAMLET = the big pipe (full microsite, long messages, later hamlet-to-hamlet like TPRFN hubs); VARA itself
      has no beacon; finding happens on other modes + the map + VarAC-style CQ. No unattended scanning (Rich's rule).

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
- **DMR text messaging** (Rich, 2026-12-22: "deferred is fine"). Internet-network based (BrandMeister/TGIF), no sound-card
  decode (needs a hotspot/MMDVM), SMS formats differ by maker (ETSI/Motorola/Hytera). Least-bad route later: talk to a
  local hotspot's MMDVM. Revisit if a DMR user asks or an internet gateway lands.

## Decisions to remember

- VARA is **USB** (not LSB like HF packet).
- **40 m VARA:** 7.105 USB at 500 Hz (Rich's choice). 2300 Hz there spills past 7.105, so it would answer only while attended.
- Station ID for long sessions: **trigger a CW ID** (Rich), not end sessions.
- Only one radio, so one band and mode at a time. Whichever channel matches the rig's real frequency and sideband is live.
- HAMLET can't put text in VARA CQs, and VarAC's beacon/broadcast format isn't published.
48. **PART 1 BUILT 2026-12-24 (`4c1e41a`, on main, not released): install helper programs without compiling**
    - `helpers.py`: catalog of ready-made JF8Call 0.6.6-ALPHA / XARA 0.1.2 for `debian13-arm64`, SHA-256 pinned,
      from GitHub release **`helpers-1`** (files in `~/hamlet-helpers/helpers-1/`, incl. JF8Call source tarball for
      GPL; packed from .228's tested binaries). Free-space checks (download ~80 MB; build 1500 MB). `status()` drives
      the console box. Verified on .220: both install via the real code, run, no missing libs.
    - `pkghelper.py` + `hamlet setup packages [--remove]`: root-owned `/usr/local/sbin/hamlet-pkg` (fixed bundles
      jf8call / jf8call-build / xara / fldigi) + `/etc/sudoers.d/hamlet-pkg` (that script only, NOPASSWD).
    - Console: one box for JF8Call (JS8), XARA (VARA) and fldigi in Add a radio; `/api/helpers/{name}[/install|/packages]`.
    - **Done 2026-12-24:** `helpers-1` release PUBLISHED (not latest; real download + SHA check verified on .220);
      `hamlet setup packages` run by Rich on .220 (helper works without a password, refuses other args); main
      (`eee1c5a`) on the main Pi .228 (backup `~/hamlet-pi-backup/2026-12-24-pre-radios-v2/`, configs unchanged).
    - **Still to do:** Rich tries the switches on .228; release 0.6.4; website install guide (32 GB, setup packages); the first install
      step's apt line could add the run-time libraries.
    - **Part 2 BUILT 2026-12-24 (on main, not released):** Radios cards have a Modes checklist (`mlRows` etc. in
      index.html): existing modes = switches (off = remove on Apply), offered modes from the radio's coverage (HF if
      CAT or HF freqs; VHF otherwise; "show all modes" link; none for receive-only/remote radios); switch on = an add
      with the radio's sound card/PTT (CAT -> RIG 2) and band-plan freqs as chips (attended dashed, via
      /api/radios/rules); Apply first fetches JF8Call/XARA and installs packages via the helper
      (`mlEnsurePrograms`), asks if something needs SSH. "New: also available" note per radio (localStorage by sound
      card). Add a radio form kept, retitled for new hardware. `hamlet setup` fetches JF8Call/XARA on a Pi and lists
      their libraries + `hamlet setup packages` in Still to do. Checked in a browser against the simulator.
    - **Part 2 (agreed 2026-12-24):** fetch JF8Call/XARA and their libraries during `hamlet setup` and Upgrade on a Pi
      (no Install buttons for them); ask about fldigi at setup; per-radio Modes checklist instead of Add a mode
      (see 41, mockups `radios-v2/` and `modes-checklist/`).
    - Original note: **TO DO: install helper programs without compiling** (Rich, 2026-12-23: "do!"). Greg's JF8Call install failed
    on a 4 GB USB flash drive (out of space; the build was also very slow). Plan:
    - Download a prebuilt JF8Call for Pi OS 64-bit (Debian 13 arm64) from the HAMLET GitHub release, plus only
      the run-time libraries (libqt6core6t64 libqt6gui6 libqt6widgets6 libqt6network6 libqt6websockets6
      libqt6sql6 libqt6dbus6 libportaudio2 libhamlib4t64). Keep compiling as the fallback for other systems.
    - Same for XARA (an "Install XARA" button like JF8Call's; today it has to be copied to ~/bin/xara by hand).
    - Check free space before any install and say plainly how much is needed. Recommend 32 GB media in the docs.
    - Workaround given to Greg: copy W4ERJ's ~/bin/jf8call to ~/.local/bin/jf8call, install the run-time libraries
      first, then purge the build packages (qt6-base-dev qt6-websockets-dev libhamlib-dev portaudio19-dev g++ cmake
      ninja-build) and the half-built sources.
49. **DECIDED (2026-12-23): SDR monitor = a separate receive-only computer (extra Pi or PC/Mac), all control in
    HAMLET.** Rich leans to SDRangel (headless server, REST API). First a hand test on .220: decoders working from
    its audio, CPU on a Pi 4, band set through the API. Fallback: give sdrmulti.py a small control API of our own.

50. **BUILT 2026-12-24 (on main): show JF8Call's own auto-replies.** `Station._js8_own_tx` pairs a tx.started HAMLET
    didn't ask for with the oldest query to us (<75 s); else "JF8Call transmitted (not from the console)"; one line per
    20 s; monitor `auto=True`, store.log kind `auto`; Operate shows `[auto]`, Monitor `TX (auto)`; heartbeat replies to
    us read "K1ABC heard your heartbeat at -12 dB". FIXED alongside: `@SNR?` (JF8Call's form) was free text, so HAMLET
    would also have sent the menu card; links.py strips the @. Original plan: JF8Call answers SNR?/INFO?/GRID?/
    STATUS?/HEARING? addressed to us by itself (autoReply; legal unattended under §97.221(c), JS8 ~50 Hz) and only sends
    HAMLET `tx.started`/`tx.finished` without text, so replies are missing from Monitor, Operate and the log (and the
    guard never sees them). Plan: on a tx_started that HAMLET didn't ask for, within ~60 s of a query to us, publish a
    monitor TX line + Operate line + store.log: `W4ERJ → K1ABC: SNR -12 dB (JF8Call auto-reply)` (SNR = what we
    measured on the query); otherwise "JF8Call transmitted (not from the console)". Rich: "especially for the
    operating tab... and for any other requests from callers". Tests first.
    **HB (Rich, same day):** include heartbeats. Already: heard HBs show in Monitor and Operate; a HB sent from the console
    goes through the guard and shows as TX. Add: any HB JF8Call sends itself shows like the auto-replies; HB acks
    addressed to us are labelled as such in Operate. JF8Call doesn't ack other stations' HBs (no code for it); keep it
    that way unattended (an ack to an automatic HB isn't a reply to a station under control, §97.221(c)); maybe an
    "ack heartbeats while I'm attended" option later.

### CW skimmer test build (2026-12-24, monitor Pi .231)
- Built luarvique `csdr` 0.18.2 + `csdr-skimmer` (b1dc9e3, GPL-3.0) in `~/src` WITHOUT sudo: headers from
  `apt-get download libfftw3-dev libsamplerate0-dev` unpacked into `~/src/deps/root`; csdr installed to `~/src/deps/csdr`
  (rpath). Build needs `CPATH=~/src/deps/root/usr/include LIBRARY_PATH=~/src/deps/root/usr/lib/aarch64-linux-gnu`.
  Binaries `~/src/csdr-skimmer/csdr-cwskimmer`, `csdr-rttyskimmer`.
- Synthetic 48 kHz test (4 stations, 15-25 WPM, light noise): all decoded perfectly; 14 % of one core in real time.
  Output lines `freq_Hz:snr_dB:text`, 100 Hz slots; each signal shows on 3 neighbouring slots (merge in HAMLET).
- Live test on the existing 8 kHz CW tap (14.0593-14.063) for 2 min: 0.7 % CPU, no decodes (quiet/weak there).
- NEXT (needs Rich, restarts sdr-multi): sdrmulti `--center 14070000` (covers 14.022-14.118, all current rx stay in range)
  + a wide receiver option (~24 kHz USB slice at 48 kHz, e.g. 14.024-14.048 and 14.046-14.070) feeding the skimmer;
  then a HAMLET "CW skimmer" remote mode (table: freq, callsign, text; callsigns into heard). Replaces fldigi-cw.
- WIDE LIVE TEST done (2026-12-24 afternoon): sdr-multi now `--center 14066000` (14.070 would put the DC spike in
  PSK31's passband) + `--wide cwwide=14042000` (tap-only 48 kHz, 14.0423-14.0643, runs only while a client listens).
  15 min into csdr-cwskimmer: 14.4 % of one core; 3 signals (14.045, 14.046, 14.061; SNR 11-16 dB); fragments only
  ("TU 57N" ≈ TU 5NN), no full callsign. Pipeline works; reception is the limit. CORRECTION (Rich): the SDR has the intermittent 20 m VERTICAL, the long wire is on the FT-991A; Rich will swap them and retest.
  Backups `~/bin/sdrmulti.py.pre-wide`, `sdr-multi.service.pre-wide`. Known: each sdr-multi restart hits the js8
  aplay FLOAT_LE race once, then self-heals (NRestarts +1). HAMLET CW tile shows 14.060 CW (dial + carrier).
  Decision pending (Rich): build the HAMLET skimmer tile now, or wait for a better SDR antenna.
- RETEST on the LONG WIRE (antennas swapped): 15 min, 9 signals (was 3), best 34 dB SNR (was 16); readable copy, e.g.
  "CQ W1AW/0IA CQ W1AW/0IA ... K", "UR 5NN ... BK ... 73". Callsign extraction from raw text is noisy (fragments
  like A1AW/M1AW/R1AW from W1AW): a HAMLET tile must only count calls seen repeatedly or after CQ/DE. 14.4 % CPU.

51. **TO DO (agreed 2026-12-24): CW skimmer tile with pluggable decoders (profiles, settings only).** Like
    `profiles/fldigi.toml`: (a) audio decoders on the monitor Pi = command + sample rate + output-line pattern, fed by
    sdrmulti `--wide` (first: csdr-cwskimmer; then csdr-rttyskimmer, ggmorse); (b) one reader for DX-cluster spot
    lines (`DX de ...`) from any computer (CW Skimmer Server, RBN Aggregator, RBN). Swap or run side by side. Callsign
    cleanup in HAMLET (count only repeated or after CQ/DE) before anything reaches heard. Profiles never run scripts,
    never transmit. Order: tile + csdr-cwskimmer, spot reader, then RTTY/ggmorse to prove swapping. Replaces fldigi-cw.

52. **NOODLE (Rich, 2026-12-24; CW work PAUSED after this): CW "HAMLET advertising" beacon.** Quarter-hour
    `QTC <up to 3-5 calls> DE W4ERJ` (~10-15 s at 20 WPM, notices only), hourly `CQ HAMLET DE W4ERJ QRV JS8 7.078 K`.
    CW is the signpost, pickup happens on JS8/packet/web (machine CW copy too error-prone for commands). Listen first:
    signal check 30-60 s on the beacon freq (FT-991A audio or SDR) + `QRL?`; busy -> retry, then skip the slot. §97.203:
    HF beacons need the operator attending (auto only 28.2-28.3 MHz and VHF+; don't fill the 10 m beacon band). Key
    via rigctld/CAT (FT-991A KY), no audio. Quiet frequency, never 14.060. Mockup of messages first.

53. **MOCKUP (2026-12-24): Conversations tab + short cross-mode relay chat** (`docs/mockup/conversations/`). One
    thread per callsign across modes (Chat + Operate merge; Monitor stays raw; Messages stays the mailbox), mode badges,
    Reply on the last-heard mode we can send on (guard reason for the rest, never switches a radio: Go), exact on-air
    preview (JS8 sanitizer, APRS 67), `[auto]` lines, HB acks in words, SDR-heard lines receive-only. Relay = CALL
    extension after `Y`, only across two radios (else introduce), ≤60 chars, 10 lines/10 min, BYE; labels
    `N0XYZ (JS8): …` on APRS, `FM K1ABC APRS - …` on JS8 (no `:`/`(` on JS8); first unprompted HF line attended;
    §97.115 US/agreement countries. Waiting for Rich's review. Cross-checks with other goals: see the reply of the day
    (0.6.4 first; missed-call assistant, sysop bridge, hamlet-to-hamlet MSG, skimmer/CW beacon, HAMLET client, spec).
    **REVISED same day (Rich: Operate = his own operating, chat/relay = HAMLET's service he administers):** new mockup
    `docs/mockup/operate-switchboard/`. Operate: one pane per radio on the air (stations, conversation, macros, STOP
    TX, guard line, on-air preview; visitor CHAT lands here; Chat tab goes), "Listening only" SDR decodes with an
    Answer button through Go. Switchboard (new tab): *Needs you* queue (every attended-only send: CALL probes, first HF
    relay line, missed-call offers, later the CW beacon; Send/Don't, expire; away = caller told "stand by"), Live now
    (relay chats + CALLs, End/Cancel), Today, settings (relay on/off, HF relay, take messages, quiet hours, limits
    60 chars/10 lines/10 min/2 per hour, third-party US+agreement, blocked calls). 0.6.4 not urgent (Greg away a few days).
    **Agreed additions (same day, mockup updated):** an Outlook-style corner card on every tab (not the Switchboard)
    for the oldest *Needs you* item (Send / Don't / Open Switchboard; stays until handled; x hides until the next item;
    page gets bottom room so it never covers controls), `(n)` in the browser tab title, later the same event to his
    phone. Switchboard tab shown only when CALL/relay are on or something is pending. Operate layout switch "Side by
    side / One radio at a time" (radio tabs with unread dots), saved in hamlet.toml `[console]`. Build order (agreed):
    multi-radio Operate + read-only Switchboard -> Needs you queue + corner card -> relay chat.

54. **TO DO (agreed 2026-12-24): styling as data, themes, customisation.** Today index.html is 235 KB with 277 inline
    `style=` and 146 hard-coded colours in the JS templates. Rule from now on: code emits structure + semantic classes
    only; every colour/size/spacing/density is a named CSS value in one theme file. Themes = value sets (Dark, Light,
    High contrast, Night red), picked in Settings, saved in hamlet.toml; `<data>/custom.css` loaded last for power users
    (survives upgrades); layout prefs (pane layout, density, start tab) in `[console]`. Guardrail: STOP TX, the TX lamp
    and guard verdict lines keep a fixed minimum style, with a test that they're visible/readable under every theme.
    Do it tab by tab as each is reworked (Operate + Switchboard first), never one big restyle. Mockup shows the 4 themes.

55. **TO DO (agreed 2026-12-25): mesh gateway (Meshtastic / MeshCore) as a HAMLET mode.** Seen locally on APRS:
    KR4FHJ-1 (CSRA Mesh, csramesh.org: Augusta-Aiken, Meshtastic + MeshCore) and K1LVA-1 ("SC Mesh Node", scmesh.us,
    mostly Meshtastic). Both are position beacons, not message gateways; no community APRS<->mesh address like
    EMAIL-2 found here. Idea: one LoRa node on the Pi (serial/BLE/TCP), HAMLET as the connector so CALL/MSG reach mesh
    users. Reuse, don't rebuild: aprstastic (Meshtastic, registered callsigns), mc-aprs (MeshCore, `DEST: text`,
    MESHID-01 registry), MeshPRS (interface standard), Highbridge. **Part 97 is the design question:** the public
    mesh is ISM, encrypted, unlicensed; nothing from it goes onto ham RF; only registered licensed users cross, and
    only via APRS-IS / HAMLET store-and-forward. A 70 cm ham mesh (Meshtastic 2.8 licensed mode, 433.650 MHz,
    no encryption, callsign IDs; or MeshCom) is ham-to-ham and could cross freely. No 433 LoRa activity seen locally
    yet (our 144.39 receiver can't hear LoRa anyway). Mockup + Rich's OK before building.

57. **AUDIT DONE (2026-12-26): code vs spec, so others can write a compatible HAMLET** (Rich: "Joe W3ABC builds his
    own, like Yaesu's APRS"). [Protocol audit](protocol-audit.md): 11 divergences, 11 undocumented on-air items,
    ~10 items to freeze for HAMLET 1.0, then a shared test-vector suite and one `wire.py` module for all formats.
    Waiting on Rich's calls on the divergences. Also discussed (not agreed yet): replaceable parts (versioned
    `/api/v1`, per-tab override folder, conformance tests per interface, guard not casually swappable) and a
    bring-your-own-modem protocol (KISS first, then JSON lines; guard gates every TX).

56. **TO DO (agreed 2026-12-26): report the SDR monitor's decodes to PSKReporter.** Spots heard by the monitor Pi
    (Olivia, PSK31, JS8, CW; whichever band the SDR band switch is on) sent as W4ERJ, receiver locator EM93cs,
    antenna "long wire / RSP1A". Receive only: fine unattended. Reuse the existing heard events (`HeardScanner` hits,
    JS8 spots) with the dial + audio offset as the frequency; PSKReporter's UDP IPFIX format (report.pskreporter.info
    :4739), batched every ~5 min, one report per call/band/mode per 30 min (their rule). Switch in Switchboard,
    default off. CW only with the twice-seen rule; skip calls that fail the callsign shape. Small add-on, not a
    subsystem: tests against a fake collector first.


    **PIECE 1 BUILT + DEPLOYED to .228 (2026-12-24, `7ff2717`):** Operate v2 = one pane per radio whose current mode is
    JS8/fldigi/APRS (derived from `/api/onair` state; follows Go, never retunes), side by side or one at a time
    (`[console] op_layout`), stations as chips, on-air preview (JS8 sanitizer, APRS split), macros, per-pane STOP TX,
    "Listening only" SDR CQs/calls with Answer -> Dashboard. APRS from Operate: `operate_send` kind `sysop`,
    `aprs.chunk`, retried; STOP drops that mode's queue (`aprs_failed` reason "cancelled from Operate"). Switchboard
    tab (read-only): `/api/switchboard` live CALLs + offers, today (CALL lines in plain words via `_call_words`,
    auto-replies, messages), built-in limits. New CSS is op-/sb- classes on named values. Chat tab still there (goes
    when a visitor's CHAT lands in Operate). 466 tests. NEXT: piece 2 = Needs-you queue + corner card.
    **PIECE 2 BUILT + DEPLOYED (`4e8967e`):** "Needs you". `Where.needs_op` (station `_needs_op`: refused now, allowed if
    attended) -> CallDesk holds the call (`state="held"`, `HOLD_S` 10 min, caller told "Asking the operator to call
    him: stand by, up to 10 min"); `needs()/approve()/decline()`; expiry or Don't -> caller offered a message. API
    `/api/switchboard` `needs` + `POST /api/switchboard/needs/{caller} {send}` (marks attended). Console: Switchboard
    card, corner card on every other tab (× hides until a new item), Switchboard tab badge, `(n)` in the page title,
    JS8 on-air preview through `js8Safe`. Verified end to end in the sim (away -> held -> Send -> probe on JS8 -> live).
    Missed-call offers and the CW beacon will feed the same queue later. NEXT: piece 3 = relay chat.
    **PIECE 3 BUILT + DEPLOYED (`cbd4c49`): relay chat.** On a CALL answered Y, `CallDesk._answered` opens a `Relay`
    when `station._relay_ok`: `[switchboard] relay = true` (Switchboard switch; **off by default, off on .228** until
    Rich switches it on), the two legs on different radios (`onair.radios` by sound card), both calls US (`US_CALL`,
    §97.115), no other relay. Lines ≤60 chars (longer refused, not cut), 10 lines / 10 min, BYE/73/QRT/SK ends; HAMLET
    is quiet while passing (empty replies are never sent on any mode now). Labels `station.relay_text`: APRS
    `N0XYZ (JS8): …` (can split into 2 APRS messages with the label), JS8 `FM K1ABC APRS - …`, fldigi `FM K1ABC (APRS): …`,
    sessions `*** …`. Relayed lines are kind `reply`. Switchboard: live relays + End, `PUT /api/switchboard/settings`,
    `POST /api/switchboard/relay/{caller}/end`. **Bug fixed:** JS8 lines starting with a JS8 word (QSL, YES, NO, 73, RR,
    SK…) were dropped as "the program's business", so a JS8 `NO` to a CALL was never heard; now lines from a ham we're
    waiting on (`CallDesk.waiting_on`) reach HAMLET whole. Verified in the sim both ways + End. 485 tests.
    Not built: agreement-country list, editable limits, relay between two hamlets.

58. **BUILT 2026-12-28 (0.6.4): conversation hold for beacons and announcements, all modes.** Problem (Rich): the
    HAMLET advert beacon goes out in the middle of an APRS chat; same risk on packet, JS8 and fldigi modes. Rule, in
    the beacon scheduler (politeness, not the guard): before a scheduled beacon / @ALLCALL / heartbeat / advert, ask
    "is this channel in conversation?" and defer if so. **Counts as conversation, especially Rich's own:** his
    messages from Operate/Dashboard or his HT through HAMLET, his terminal/packet or VARA sessions (incoming or
    outgoing), relay chat, a CALL in progress, a visitor's session, a pending APRS ack, a directed JS8 or keyboard
    exchange. Send only after the channel is quiet (~3 min APRS/packet, 2-3 cycles JS8); a slot missed during a chat
    is skipped, not caught up (restart the interval at the chat's end); cap the hold (~1 h, then next quiet moment).
    Never holds: station ID (it rides in the traffic: APRS/AX.25 frames carry the call, JS8/keyboard overs end
    "DE W4ERJ", VARA CW ID unchanged), replies, acks. Each mode reports "busy"; HAMLET already knows most of it
    (sessions, acks, relay chat, CALL). Show "beacon held: in conversation" on the Dashboard. Tests first.

59. **TO DO (agreed 2026-12-28): Answer a VARA CQ in one click.** Today: Dashboard Go to the radio's VARA pick (14.105 /
    7.105 USB), then Terminal tab -> VARA channel -> call -> Connect. Wanted: an **Answer** button on a VarAC CQ line in
    Traffic/Operate (from the 991 or the `varasdr` SDR feed) that offers Go to VARA on a radio that can transmit (with
    the usual band/mode warning and confirm), then connects to the caller and opens the Terminal session. Same for a
    heard VARA BBS/node ("Connect"). Open questions to settle first: VarAC's CQ moves the QSO to a slot (follow it, or
    connect on the calling frequency?); bandwidth (VarAC mostly 500 Hz, ours 2300: per-connect BW?); how a VarAC
    station shows plain text. Winlink RMS stays Pat's job (B2F, not text). First real VARA contact still untested
    (XARA vs genuine VARA).

60. **TO DO (2026-12-28): Windows, find helper programs where they normally install, then a real Windows test.**
    Today HAMLET only finds fldigi on PATH or in its `programs` folder; the w4erj.com Install page (`406dfcb`) tells
    Windows users to add `[programs] fldigi = 'C:\...\fldigi.exe'`. Look in Program Files / Program Files (x86)
    for fldigi (and JS8Call, VARA HF for the status checks). Open question for the test: VARA HF PTT on the 991A's
    Standard COM port while Direwolf also uses that port's RTS. Then correct the Install page from what happened.

61. **BUILT 2026-12-28 (main `3d83e44`, live on .68; not on the air yet): VARA in the Terminal.** When the Terminal's
    mode is VARA: "Bandwidth for this call" (500/2300/2750, only up to the mode's `bw`; wider refused with a pointer to
    Radios, because the guard judges band edges from `bw`; `BW<n>` before CONNECT, the mode's BW sent back on
    disconnect or no answer), Send CQ (`/api/beacon?key=`), Abort (`/api/term/{call}/close?abort=true` -> ABORT),
    a live line (connected/listening, Hz, S/N, bitrate, bytes to send, TX; `vara_state.bw_now`/`buffer`), and
    "Heard on VARA (7 days)" quick picks from every VARA mode incl. `varasdr`. Tests `test_vara_terminal.py` (7).
    Still unknown: how a VarAC station treats a plain-text connect (to-do 59 questions).

62. **BUILT 2026-12-28 (main `c5d0039`, live on .68): Decoded history survives refreshes and restarts.** Bus tap ->
    `Station._mon_buf` -> `store.add_monitor` every 2 s (table `monitor(ts, ev JSON)`), pruned hourly to
    `[console] monitor_keep_days` (default 3, 0.04-30). `GET /api/monitor?hours=&limit=` (oldest first, newest
    `limit`). Decoded tab: range picker (1 h / 6 h / 24 h / 3 days, remembered per browser), 5000 lines on screen,
    de-duplicated against the live feed; Clear only clears the screen. Measured on .68: ~9,400 lines/day, ~2.5 MB/day.
    Closes old item 7 ("Monitor history across restarts").

63. **BUILT 2026-12-28 (main `417b024`, live on .68; not sent on the air yet): VarAC beacon + 500 Hz on VarAC
    calling frequencies.** `vara.varac_beacon_payload` = `20@<grid6><call>` padded to 20 bytes (status '@' = no
    services claimed; meaning of the '0' and of the service bits unknown), sent as KISS command 2 to XARA's KISS port
    (`kiss_port`, default command port - 200 = 8100; `xara_args` now `--kiss-port 8100`; .68 unit edited by hand,
    backup `xara-vara.service.pre-kiss`, XARA restarted while idle). `Station.varac_beacon` (manual: not while BUSY;
    scheduled `varac_every` 15+ min: attended only, 30 s clear since the last BUSY, conversation hold), BW500 around
    it on calling freqs, CW ID after. CQFRAME bw = 500 on `on_varac_calling` (3.595/7.105/10.133/14.105/... +/-5 slots
    of 750 Hz). UI: Terminal VARA card "Send VarAC beacon"; Dashboard "CQ, VarAC beacon & ID". Station grid is
    "EM93" so the beacon says EM93ll (middle of the square) until [station] grid = "EM93cs". Check with the SDR
    monitor (40/20 m) that our beacon decodes as a VarAC beacon, and ideally a VarAC user's list. Windows/real VARA:
    VARA's KISS port must be turned on (default 8100). Broadcast-to-ALL announcement waits for a captured VarAC
    broadcast to copy its layout.

64. **RELEASED 0.6.5 2026-12-28** (tag on `419baf9`; PyPI 0.6.5; Windows installer 37722146 B, SHA-256
    `9ffe3ff0cb2a97f9b24e410921fb0341cfaa5a703fce6086e7c654012c2f48fd`; w4erj.com news post + Download `8ee841d`,
    deployed; .68 on 0.6.5). Contents: Decoded history (62), VARA Terminal (`3d83e44`), BITRATE labels, refused
    beacons not logged as sent, VarAC beacon + 500 Hz (63; payload now `21@...`, as every beacon heard), and the
    fresh-HF-station fixes from Greg's FTDX10 setup on 0.6.4 (`50f4e1c`, tests/test_fresh_radio.py):
    radio control can point at a pending mode (`rig.channel = "@new:N"`, resolved in `apply_edit`); PTT `RIG ...`
    on a newly added/changed Direwolf mode without a rigctld unit is a ConfigError (systemd-user only); rigctld's port
    is waited for before Direwolf restarts; `Applier._dw_why` gets Direwolf's reason from the journal or, when there
    is none (Pi OS Lite keeps no user journal), by stopping the unit and running `timeout 6 direwolf -t 0 -c conf`;
    'Retrying Hamlib Rig open' -> "can't reach rigctld for push-to-talk".
    **Greg's station state:** his FTDX10 mode was pasted by hand into hamlet.toml (direct `plughw:CARD=CODEC,DEV=0`,
    no ~/.asoundrc), so Direwolf holds the card and JF8Call can't open it (JS8 pill red). Fix: re-pick the sound
    card in Mode details and Apply on 0.6.5 so the sharing layer is written. FTDX10's CODEC has no ALSA capture
    control: RX level is the radio's DATA OUT level. Not yet done: HAMLET reading received VarAC beacons from XARA's
    KISS port (normal modem passes them at ~6 % CPU; measured 2026-12-28); `xara --monitor` costs ~1.8 cores on .68.

65. **DONE 2026-12-31 (main `2bcf7e1`, `ec91ba7`; live on .68):** (a) Radios Apply no longer rewrites a listen-only
    CW decoder to PSK31 (Mode details shows the current rx-only preset; `apply_edit` keeps it). (b) Decoded: the mode
    filter fetches that mode's history (`/api/monitor?channel=`, `json_extract`), so APRS can't push a quiet mode past
    5,000 lines. (c) `ax25.decode` refuses addresses with characters outside A-Z 0-9 (blank is allowed: real stations
    send blank destinations); `Station.junk_frames` counts them. Only 3 such frames in .68's whole history: an earlier
    "~660 noise frames" estimate was wrong (real BBS beacons with MAIL/MBX/NET105/BPQWX destinations).
    .68 tidy (backup `~/hamlet-pi-backup-20261231-*` on the Pi): duplicate packet mode `hf` removed, `net105` freq =
    7.104/10.144/14.105 LSB, `cwsdr` preset back to cw (fldigi-cw on .232 reports CW); HAMLET picked net105 on the
    991A (14.105 PKTLSB). Finding: on 20 m packet the 991A + vertical copied ~10x the SDR (1,259 vs 109 frames, 30 h).

66. **2026-12-31 JS8 on the 991A decoded nothing 13:42-15:03Z (SDR fine).** Cause: a very strong JS8 signal at
    14.07916 (+35 dB, every slot, wideband splatter at each key-up) that JF8Call couldn't decode either, plus loud
    FT4 at 14.0803-14.0811 in a 3 kHz passband; decodes returned when it stopped. Ruled out on the way: JF8Call
    settings/binary/sample rate, clock, CPU, card sharing (decodes 15:12-15:15Z with Direwolf sharing). Tools left
    in $TMPDIR/wsjtx (jt9 + libs unpacked from Ubuntu debs with debx.py; `jt9 -8 -p 15` on 15 s 12 kHz WAVs, `-5`
    for 7.5 s FT4). The "stop the radio's own Direwolf on non-packet modes" change is PARKED on branch
    `parked/onair-direwolf-stop` (built on the wrong diagnosis; tests pass there). Ideas still open: per-mode
    filter width on Go (JS8 2400 Hz), tighter "radio moved" check for JS8/PSK (+-200 Hz), per-mode TX level,
    "no power out" verdict instead of "too hot".

67. **BUILT 2026-12-31 (main `0dacb2b`, live on .68): filter width per mode, set by Go.** `Channel.width` (200-4000,
    0 = default), `onair.filter_width` = width or `WIDTH_DEFAULT` (js8: 2000) or `rig.PASSBAND[mode]`; `Rig.tune(...,
    width=)` sends `M <mode> <width>`; Mode details "Filter width (Hz)" for SSB-side modes. Hour-long check before it
    (preamp off, 2000 Hz): 991A 28 JS8 decodes vs SDR 34; FT4 still +13-20 dB at the 2.3-2.8 kHz edge (991A centres the
    data filter on 1500). Next ideas offered, not agreed: "991A copying far fewer than the SDR" Dashboard note; "one
    strong signal fills the passband" note.


68. **RELEASED 0.6.6 2026-12-31** (tag on `a451f84`; PyPI 0.6.6; Windows installer 37723642 B, SHA-256
    `1d00f8f35ffb19a10f608856561ddd16140e8b5d53e9ea66209c6ca66039b7d5`; w4erj.com news + Download deployed; .68 on
    0.6.6). Contents: filter width per mode (67) + Dashboard width, Decoded mode-filter fetch + noise frames (65),
    listen-only CW preset fix.

69. **FIXED 2026-12-31 (main `cc637d1`, live on .68, not released yet): incoming packet connects got no welcome.**
    Real Direwolf 1.7 says "CONNECTED To Station X" when the other end called and "With Station X" when we did; HAMLET
    and fakedw had it backwards, so every incoming connect (W6OAV, W3GJR-7 on Net 105) became a Terminal chat.
    `station.connect_is_ours()`. Also: call-in while our Terminal calls them -> visitor; Terminal picker greys modes
    that are off (Dashboard decides) and term_connect refuses them; `hamlet.log` (1 MB x 3) beside hamlet.toml with
    AGW connect/disconnect lines. Separate on-air finding: W6OAV and W3GJR-7 repeated SABM though we sent UA each
    time at ~48 W (SDR copied it), so they were not hearing us. Greg needs 0.6.7 for the fix on his side.
