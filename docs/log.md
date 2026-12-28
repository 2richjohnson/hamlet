# Notes Log

Newest first.

## 2026-12-28 00:40Z Pause
- Built and live: transmit audio feedback (audio check per transmission + Apply, per mode, opt-in auto-lower).
- VARA only on 40 m on the SDR: WK9I EN61, N8UO EN72, KC0TAF EN25 beacons reached Traffic and the Map.
- Net 105 transmissions ALC 0.77/0.81 at −31 dB: too hot, not yet changed. Backups in `~/hamlet-pi-backup/2026-12-28-pause/`.

## 2026-12-27 VARA on the SDR monitor (built)
- Test: receive-only `xara-monitor` (no audio out, no PTT) on the FT-991A's shared input and on the SDR. In about an
  hour on 20 m it heard VarAC CQs (KF0CDR-9, KD9KYL-9, WD9DUI-13, FM4TI-15) and VarAC broadcast beacons (KJ0CFW DM78,
  N8NVL EN73, WR9R EM69, W0JPO EM18, KQ4QWH FM05, K7MRE CN88, KC4AP EL98). No BPQ node identified itself on VARA.
  SDR Pi CPU with only VARA running: ~1 core, load ~1.7/4, 69-72 C (soft temperature limit flag set since boot).
- VarAC beacon payload as heard (undocumented, 9 samples): 2 digits, a letter, 4-char grid, 2 chars, callsign
  (`20KEN73WRN8NVL` = N8NVL EN73). HAMLET reads call and grid only; anything else is shown as it came.
- `tools/sdrmulti.py`: `--monitors NAME=units@bands` sets (all = JS8/PSK31/Olivia/CW/packet on 20/40/80; vara =
  `vara-mon` on v20/v40/v80 = 14.105/7.105/3.595 USB), `!monitors`, `!rotate MIN` (5-240, 0 off), `!feed vara`
  (follows xara-monitor's JSON log, tagged with the band). Set and rotation survive a restart.
- HAMLET: channel `varasdr` (kind vara, driver monitor, receive only) reads the feed: VARA CQs, VarAC beacons and
  identified sessions go to Traffic (Decoded, Stations, Map at the grid). Dashboard SDR card: All modes / VARA only,
  and "rotate bands every 15 min" in VARA only. Tests: `test_sdr_vara.py`, 5 new in `test_sdrmulti_band.py`.
- Left on: SDR in all modes. The FT-991A listener (`vara-listen` on .68, logs to `~/varalisten/991.jsonl`) stops by
  itself after 12 h; it isn't wired into HAMLET.

## 2026-12-27 Console: five tabs + Setup (option B, built)
- 12 tabs → **Dashboard · Operate · Terminal · Traffic · Messages · ⚙ Setup**. Traffic holds Decoded (was Monitor),
  Stations (Recently heard), Map, Hamlets (Other hamlets), Station log (Activity). Setup holds Radios, Site editor,
  Switchboard rules, Checklist & status (was Workflow), Simulator. A bar under the tabs picks the page; each group
  remembers the last one.
- Switchboard's Needs you / Live now / Today moved to the Dashboard (Needs you only shows when something waits;
  its count badge is on the Dashboard tab). Chat tab → "Visitors in your hamlet" card at the top of the Terminal,
  shown when someone's connected or paging (badge on Terminal). Mail placeholder → one line on Messages.
- Old saved start tabs chat/mail open Terminal/Messages. Test `test_console_has_five_tabs_plus_setup`.

## 2026-12-27 Console simplification options (draft)
- Rich: the GUI has grown; wants options to cut redundancy without losing information. New page
  [Simplifying the Console](console-simplify.md) with mockup `mockup/console-simplify/`: **A** Trim (12 → 8 tabs),
  **B** five tabs + ⚙ Setup (Traffic and Setup merges), **C** one Talk tab. Mapping table for every current card.
  Nothing built.

## 2026-12-27 afternoon: JS8 decoding check, DATA OUT LEVEL 100 → 70
- "Clear JS8 not decoding": clock synced (−0.6 ms), CPU ~90 % idle, JF8Call decodes ~1 s after each 15 s slot and
  runs all five submodes; the SDR's decoder copied the same stations in the same slots. Likely FT4 (14.080+) in the
  top of the 14.078 USB passband.
- FT-991A menu 073 DATA OUT LEVEL 100 → **70** (CAT `EX073070;`, receive only). Over 15 s: median −35 dBFS,
  99.99th percentile −20 dBFS. The −0.6 dBFS "peak" is one isolated sample (a click), so the earlier "too hot"
  reading was mostly that.
- `63b69bd`: Tune read no meters since `7f1d958`: awaiting the aplay pipe drain took the whole tone. The tone is
  now fed in the background. Test plays it at real speed.
- `112c6b1`: APRS replies from someone the sysop just messaged are conversation (no menu card).

## 2026-12-27 HF packet to KU0HN-1; Tune fixes (`56f4b10`, `7f1d958`)
- Main Pi moved again: **192.168.1.68** (same host key).
- KU0HN-1 connect: 4 SABMs to connect, `BBS` I-frame sent 8 times before it was acked, its BBS reply never decoded
  here. Every packet TX read SWR 3.8–4.3, about 21 W of 30, ALC pegged. The FT-991A had been power-cycled at 07:59,
  so its USB codec came back at Linux's −26 dB, not the saved −32.
- Tune only made ~1 W at a 30 W setting: its tone was ~10 dB quieter than Direwolf (gen_packets peaks at full
  scale). Auto audio could only go down, so it said "clean". The tone ran out a moment before the timer, so each
  Tune ended "error".
- Fixes: Tune button never silently dead (says to tick both boxes); tone level 0.3 → 0.9; Auto audio raises a weak
  drive to the set power, backs off one step at ALC, and stops without changes if SWR > 2.5; tone ending at the
  limit is normal; the Tune log line now carries the error and Auto outcome; saved `tx_db` re-applied every 20 s if
  the card drifts (never mid-TX). Live check: set −30 dB by hand → back to −32 within 20 s, logged.
- Not yet tried on air: the louder Tune, and Auto going up. The real 20 m SWR at 30 W is still unknown.

## 2026-12-26 (night) Transmit audio from the console (to-do 46)
- New `txaudio.py`: each transmitting radio's sound-card playback level in dB, read and set with `amixer` (it picks
  the dB scale from `contents`; the CODEC uses PCM, the AIOC both "AIOC Audio Out Volume" indexes). `GET/POST
  /api/txaudio` (step or level, at most 12 dB a change). Saved as `[radios.<key>] tx_db` and put back at start.
  A `txaudio` event makes every console redraw.
- Console: **Transmit audio −32 dB [−3][−1][+1][+3]** under the meters on the Dashboard radio card and on the Tune
  card, with a hint from the meters (ALC > 0.40 "lower", power < 85 % of setting "raise", 0.15–0.40 "one more step").
- **Auto audio** (Tune card checkbox): 1 dB down per second while ALC > 0.15, backs off one step if the power drops,
  at most 15 steps, saved when Tune ends.
- Checked live: −1 then +1 from the Dashboard moved the CODEC −32 → −33 → −32 dB and saved `tx_db = -32`. Not yet
  tried on the air: Auto in a real Tune, and whether 0.15/0.40 match the FT-991A's ALC zone.

## 2026-12-26 (night) Main Pi moved again; TX audio down
- **Main Pi is now 192.168.1.67** (was .187; same ed25519 host key, found through the SDR Pi's connections). A router
  DHCP reservation would stop this.
- ALC was ~0.94 on JS8 40 m. Pi CODEC playback **−26 → −32 dB** (`amixer -c CODEC sset PCM 6dB-`), for every FT-991A
  mode. Other knobs: JF8Call `txPowerPct` 50 (JS8 only), the radio's DT GAIN. SWR was 2.8 on 7.078 at the same time.

## 2026-12-26 (night) SDR band shown stale
- Rich moved the SDR to 80 m, but his Dashboard and Operate still said 40. Only the console that clicks redrew;
  other pages, and moves found by the 60 s `!band` poll, got just a "site" Activity line. Now `_sdr_apply` publishes
  **`sdr_band`** when the band really changes, and every console re-reads its on-air view (`oaLoad`) and state
  (`e1d4cc9`). A quiet SDR waterfall tile now says "nothing to decode on 80 m" instead of 14.105. Checked live with a
  second client switching 40 → 80: the open page followed both times.

## 2026-12-26 (night) JS8 SNR? took two frames
- Rich's `SNR?` to KF7MIX and VE3AVF each keyed 2 × 15 s. JF8Call's `transmitMessage()` appends ` ` + a 3-character
  CRC to every directed message except ACK, so `KF7MIX SNR?` spilled into a second frame. The other op probably
  saw the 3 stray characters too.
- Fixed (`6052485`, live): standard JS8Call queries and answers (`SNR? GRID? INFO? STATUS? HEARING? ACK`, and
  HAMLET's `SNR -18`/`GRID EM93`... replies) go through `tx.send` **with a `submode` field**, which skips the
  checksum. `"current"` falls back to JF8Call's configured speed (`parseSubmode`). Free text keeps the checksum. The
  fake JF8Call now models it (`sent_on_air()`).
- Also seen: SWR 2.8–2.9 on 7.078 with the long wire (26 W of 30 W set, ALC ~0.94).

## 2026-12-26 (night) SDR packet follows the band to Net 40
- SDR monitor (.232) 40 m preset: centre **7.055 → 7.063 MHz** and **pkt=7.104** (Net 40, LSB, 1600/1800). Every
  receiver passes sdrmulti's span checks; the window for the centre is only 7.0624–7.064. Backup
  `sdr-multi.service.pre-net40`. A restart can hit "no available RSP devices found" once; `Restart=always` gets it
  back in ~5 s.
- Net 80 (3.596 **USB**) not added. The pkt receiver is LSB-only. LSB dial 3.5994 would swap mark and space (fine
  under NRZI), but it would show a dial that doesn't match the published one, and the 80 m centre has to move ≥ 3.5576.
- Fixed (`8ebc587`): the on-air view wrote "quiet" into the saved state and never cleared it, so SDR · HF packet kept
  saying "nothing to decode on 40 m" after it got a 40 m frequency.
- Fixed (`a86d74f`): clicking an SDR card on the Dashboard hid the SDR band buttons.

## 2026-12-26 (night) KF7PSM-1 attempt, SDR vs FT-991A
- W4ERJ-7 → KF7PSM-1 (LVMESH node) **connected** at 22:39:17 and got `LVMESH:KF7PSM-7} Connected to KF7PSM-1`. At
  22:39:22 the **rig was retuned to 14.1047** (probably a waterfall click). That put both sides 300 Hz off: nothing
  decoded either way (the SDR lost our frames too), and Direwolf dropped the link at 22:41:57. Idea: block or confirm
  click-to-tune while a connected session is up on that radio.
- KF7PSM sends **FX.25**; Direwolf decodes it with error correction (SDR log: "FX.25", bytes fixed per decoder).
- 21:46–22:39Z, the FT-991A on the improved long wire decoded **37** frames, the SDR **20** (11 both, 26 FT-991A only,
  8 SDR only). In the afternoon on the vertical it was about 1 vs 15.

## 2026-12-26 (evening) Multi-decoder test: inconclusive, not switched
- Rich asked whether other TNCs do better on HF 300 baud. Short answer: only a little. With no FEC, a deep fade loses the frame
  on any TNC. UZ7HO SoundModem / QtSoundModem has a good HF reputation (word of mouth). It speaks KISS/AGW, so an A/B
  on the SDR monitor Pi is possible.
- `MODEM 300 1600:1800 7@30` on Direwolf 1.7: it warns "Demodulator + option can't be combined with multiple
  frequencies". So 7@30 means demodulator **A** instead of the default **A+** (multiple slicers). It's a trade, not
  a free gain. Direwolf already decimates 48 kHz by 3 by itself.
- Offline A/B (`dw_ab.py`: one recording through 5 setups: A+, 7@30 A, A+ with FIX_BITS 1, 7@30 with FIX_BITS 1,
  5@50 A). A 10 min recording at 21:49Z had **1 frame** for every setup (the SDR also heard 1). 20 m was closing.
  Re-run during a busy hour before changing the default. The code change was reverted, never deployed.

## 2026-12-26 (evening) KE0GB-1 attempt 3
- **Banner came through:** `[BPQ-6.0.26.1-B2FWIHJM$] Welcome to KE0GB's BPQ BBS on the Raspb…` (text #0, #1). Then
  none of KE0GB-1's frames #2 onward decoded in 2 minutes, though its short RR polls did, and it acked Rich's `I`.
  The link dropped after 10 retries (DM).
- The connect took 7 SABMs (~1.5 min). SABME got FRMR (BPQ doesn't do AX.25 v2.2) and Direwolf fell back to SABM.
- Even with FRACK 12, Direwolf's polls came every 3–9 s once connected. Direwolf adapts its retry timer to the round
  trip it measures, so FRACK only sets where it starts.
- **Found:** Direwolf 1.7 sends AGW `T` (own frames) for UI frames only (wb2osz/direwolf#585), so the Monitor's
  "sent frames" from `502ff17` never showed. They now come from the SDR monitor's copy, marked
  `TX (heard on SDR)` (`0696c81`). P/F now reads "poll" or "final" from the C bits. The old "calling … (attempt n)"
  Terminal counter depended on `T`, so it has never worked on real Direwolf.

## 2026-12-26 (evening) HF packet fixes, live on .187 (`502ff17`)
- The Terminal had sent `?`/`BBS`/`MH`/`I` (the server's event history shows the echoes), but KE0GB-1's text never
  decoded. Likely cause: **FRACK 5** made W4ERJ-7 poll every 6–7 s, keying up over KE0GB-1's long 300-baud replies.
  Now **FRACK 12** (generated config, so it sticks).
- **PKTLSB filter 500 → 1200 Hz** (code). The FT-991A gives 1200 for 1000; it passes ~800–2100 Hz, both tones within
  ~3 dB, no IF shift needed. IF shift set back to 0.
- **Monitor:** shows the connected-mode frames Direwolf sends for us (AGW `T`) as TX lines, and labels every
  frame: `[SABM connect]`, `[UA ok]`, `[text #0]`, `[RR ack, wants #1 · poll]`, `[DM not connected]`.
- **Terminal:** the station keeps the screen (`term_log`, 400 lines). The console rebuilds it on load and after a
  dropped WebSocket, so lines aren't lost.
- **Listen:** auto level (gain follows the audio to about −20 dBFS, ×0.3–×30, plus a limiter). The 500 Hz packet
  audio was much quieter than JS8's 3 kHz.
- Rich has the FT-991A on an improved long wire. 545 tests pass.

## 2026-12-26 FT-991A receive audio
- Rich: the FT-991A waterfall was too quiet. The USB CODEC has no capture control (only playback `PCM`), so the gain
  has to come from the radio: menu **073 DATA OUT LEVEL 50 → 100** (CAT `EX073100;`, receive only). On 14.105
  PKTLSB (Net 105 packet) the input went from −66 to −29 dBFS RMS (peak −14, no clipping). Preamp still IPO, ATT
  off, RF gain max. `jf8call` was stopped (since 09:17).
- Over longer samples the level was −42 to −53 dBFS, with a few signal bursts near −29 that the first reading caught. **Found a bug:** HAMLET sets
  `PKTLSB 500`, and the FT-991A centres that filter on 1500 Hz (EX065 OTHER SHIFT 1500), so it passes about 1250–1750
  Hz. The 300-baud mark tone at 1800 Hz was about 19 dB down. Live fix: **IF SHIFT +200** (CAT `IS0+0200;`), which
  moves the passband to 1450–1950 Hz. It doesn't change the dial or TX. It may reset on a mode change or when the knob is turned. Needs a
  code fix (rig.py: shift with the 500 Hz filter, or a wider PKTLSB passband). The console's "quiet" warning
  (< −45 dBFS) is misleading on a 500 Hz filter, because only 500 Hz of noise comes through.
- First Terminal connect on Net 105: **W4ERJ-7 → KE0GB-1** (BBS, Colorado Springs, ~1,400 mi). The SDR monitor's
  Direwolf (.232) copied the whole exchange: UA (connected), we sent `?` and then `BBS`, KE0GB-1 acked the `?`
  (RR n(r)=1), but **none of its data frames (I-frames) decoded**, on either the FT-991A or the SDR. Our RRs kept
  saying n(r)=0, and after 10 retries Direwolf dropped the link (DM). Short frames got through but long ones didn't,
  so the path was marginal. HAMLET worked correctly. Ideas: the Terminal could explain "connected, but none of their
  text has arrived"; try nearer or stronger stations; the FT-991A's vertical hears far fewer stations than the
  SDR's long wire (1 vs ~15 in the last hour).

## 2026-12-26 Games ideas
- New page [Games (idea)](games.md). **Link hunt** (Rich's idea): a player sends `HUNT` over JS8 and gets live
  targets (HAMLETs, BBSes, chatters HAMLET has heard); points for links HAMLET can confirm, most for a real
  person-to-person chat. First version: JS8 only, scored only when HAMLET hears both sides. Also a **treasure hunt**
  (the answer is the name of the next page on another station's microsite) and a **distributed MUD** (each station
  hosts a room, numbered menus instead of verbs).

## 2026-12-24 (day) Mast page
- New page [Station: Tilt-Up Wooden Mast (draft)](mast.md): a 32 ft laminated-2x4 tilt-up with a tabernacle, gin pole and
  brake winch; four-way guys with the side anchors on the pivot axis, so one person can raise it. Diagrams come from
  `tools/gen_mast_diagrams.py`. Added front/side views and a brake-winch section (pick one with no minimum load).
- Option A2 on the same page: three chain-link top rails (30'6", about 37 lb) on a terminal-post hinge, 4:1 tackle
  with a cam cleat (about 26 lb in hand at the start), T-post side anchors on the pivot line. Raising geometry, front/side
  views and a detail sheet from `tools/gen_pipe_mast_diagrams.py`. Then: a 4th rail as the gin pole (boulevard clamp,
  side away from the post) and a brake winch 15 ft out, about 69 lb at the start; the tackle stays as the cheap option.
- Option A3: a one-piece 30 ft, 4 in aluminum tube on a 4x6 hinge, with a 20 ft, 3 in tube riding on a stop bolt
  inside and hoisted to 47 ft (after WB4APR's irrigation-pipe mast). Winch about 87 lb at the start, three guy levels,
  anchors 30 ft out. Wall thickness assumed 0.050 in until measured. Drawings from `tools/gen_alu_mast_diagrams.py`.
  Added a no-concrete base: a staked hinge box (2x12 cheeks on four T-posts, pivot 4½ in up, gin pole at 3'6").

## 2026-12-24 (day) JS8 queries
- Found: JF8Call only auto-answers `@SNR?`; JS8Call sends `W4ERJ SNR?`, so KF7MIX's query (40 m, -25 dB) went
  unanswered by both JF8Call and HAMLET. **Fixed on main:** the profile key `app_answers` (JF8Call: `at-form`) says
  which queries the program answers; HAMLET answers the rest in JS8Call's wording (`SNR -25`, `GRID EM93`, `INFO HAMLET
  ... SEND W4ERJ MENU`, `STATUS HAMLET ON`, `HEARING` up to 4 calls), once a minute per caller and question, never to
  groups. The fake JF8Call now behaves like the real one (only "@" forms, real `raw` text). The earlier tests passed
  because the fake answered both forms.

## 2026-12-24 (night) Listen-only panes
- Rich asked for CW decodes somewhere useful: Operate now has an "RX only" pane per SDR mode with its decodes.
  The single-frequency CW decoder hears little; the skimmer is the way to real CW copy.

## 2026-12-24 Operator console rework, SDR growth
- JF8Call answers SNR?/INFO?/GRID?/STATUS?/HEARING? by itself (later found: only the `@SNR?` forms, see above); HAMLET now shows those replies (`[auto]`) and
  heartbeat replies in plain words. Fixed `@SNR?` getting the menu card too.
- SDR monitor: PSK31 restored, Olivia and CW added (CW listen-only), new address .231, CW skimmer test (long wire:
  9 signals, readable copy). Pluggable decoder profiles agreed (to-do 51); CW beacon idea parked (52).
- Console direction agreed with Rich: **Operate** = him on the air (one pane per radio), **Switchboard** = HAMLET
  working for others with him as admin (Needs you queue, live CALLs/relays, today, settings), a corner card for
  pending items, themes/customisation by moving all looks into named values (54). Built and deployed: Operate v2,
  read-only Switchboard, Needs you. Next: relay chat.

## 2026-12-18
- Sysop console spec: dashboard, live monitor, unified inbox, DMs with route choice (APRS/packet/HF), sysop chat (`CHAT` page), connect-out browser terminal, APRS chat, tiered site editor, presence, log, settings. LAN-only with a password; WebSocket live updates.
- Iteration 1 needs **no CAT control**: set frequencies by hand (FT-991A 14.105 DATA-L). PTT through the FT-991A's USB COM RTS, or Direwolf's own `PTT RIG 1035` CAT PTT; AIOC PTT on the HTs. rigctld comes later (scheduling, SDRplay QSY).
- Decision: **HF = packet via Direwolf only for now.** Later: SDRplay listens on several slices, and HAMLET QSYs the FT-991A by CAT to the calling frequency. The AX.25 retry after FRACK lets the FT-991A's own channel pick up the session.
- **Multi-modem HF:** one radio can *listen* with several modems on the same dial frequency (audio split), and whichever hears the connect request answers. A TX arbiter gives one modem the PTT and marks the others busy. Different frequencies need a schedule or another receiver (SDRplay multi-slice RX plus FT-991A QSY to answer: iteration 2). Mercury and VARA are too heavy for a 1 GB Pi. Prefer open modems. See [Pluggable Node](pluggable.md).
- **Delivery is best-effort.** The sender's confirmation is the receiving station's ACK (JS8Call ACK, APRS ack, packet reply). No push read-receipts for now. Possible later, pull-only and at no extra airtime: the hamlet already records delivered/read, so a sender's next `R` or `STATUS` could show "your msg to W3XYZ: delivered 1902Z".
- APRS delivery rule (`[mail] aprs = "live"`, the default): a waiting message that fits one APRS message (≤67 incl. sender) is sent live and marked delivered on ack; longer mail gets only a notice and waits for pickup. Other settings: `notice`, `off`.
- Clarified: **message text on APRS is fine** (`R` over APRS stays as is). It's *mail* (long, subject/body) that belongs on mail links. Rich: "position reporting only is a waste", which is the APRS-as-messaging spirit HAMLET builds on.
- **Callsign lookup** (`lookup.py`): stations with no position on the air are looked up on HamDB (US and Canada, free, no key), falling back to callook.info (US). Only the grid is kept, and stations are drawn at the **6-char grid-square centre**, never a street address. Ranked below APRS, manual and beacon grid. Runs automatically when online (`[lookup] auto`), never in the simulator, and offline is fine. First real use: VE3QBZ-7 (Net 105, heard 19:37Z) placed in FN03ef. Pi M1: Direwolf and HAMLET running listen-only; the FT-991A decodes 14.105 (level 8, needs more USB output); the UV-K6 on the AIOC isn't hearing 144.390 yet (antenna?).
- **Compliance guard built** (`guard.py`): every APRS, packet and JS8 transmission is checked. Attended means console activity within 10 min (`[web] attend_minutes`) **and** a browser heartbeat within 90 s (inside the §97.213 3-minute rule). HF outside the §97.221(b) segments, unattended: replies only, ≤500 Hz. Live chats end with "stepped away" when attendance lapses. Audit goes to the station log; the console has an ATTENDED/UNATTENDED switch.
- **Mail no longer goes over APRS:** stored messages wait for pickup, and APRS carries only a notice (`1 msg for you at W4ERJ-10. R=read or C W4ERJ-7 145.010`), once per new mail. `[mail] aprs = "notice" | "off"`.
- Tests hardened: slow station start-up under load caused the earlier flake; fixtures now wait up to 15 s. 114 tests on Python 3.11 and 3.14.
- **Existing installs (Direwolf, JS8Call, DigiPi): adopt, don't take over.** Detect programs, ports and configs; per component choose *use as-is* (connect only, with a checklist), *import* (pre-fill from their config) or *let HAMLET manage it* (generate, with a backup). Coexist with other clients, never double-beacon, avoid SSID clashes, work across machines. Naming: the software is **HAMLET** (all caps); the command stays `hamlet`.
- Idea: **no mode is lonely.** A hamlet lets you use a quiet or esoteric mode (JS8, later others) and still reach friends who don't run it: the hamlet translates to APRS or packet. Replies come back by **pull**: the JS8 operator asks `R` and gets them as a *reply*, which keeps unattended operation on 14.078 legal. Supports "people first": the hamlet connects people, it doesn't replace them.
- **Compliance guard** (design): one transmit gate for every mode. Control state is attended-local, attended-remote or unattended, with inactivity timeouts and a 3-minute control-link-loss cutoff for remote control (§97.213). Each request is tagged reply / unprompted / beacon / sysop, and a rules table covers VHF, HF inside the §97.221(b) segments, and HF outside them (unattended: reply only, ≤500 Hz). Attended-only gateway sessions close when attendance lapses. Plus ID and plain-text checks and an audit log. New modes just declare freq, bandwidth and self-ID. See [Part 97](part97.md).
- Cross-mode chat gateway: a JS8 (or APRS) user chats through the hamlet into a packet node or chat network, one person at a time, labelled "via W4ERJ (JS8)". On 14.078 the bridge only runs while attended (unprompted relays aren't replies under §97.221(c)); unattended it's fine on VHF or 14.105. Relaying for licensed hams, including foreign ones, is allowed under §97.115.
- Carolina packet tie-in: NCPACKET/TARPN (Raleigh–Durham, LinBPQ on Pis, dedicated point-to-point links, CHAT, no internet). Options: users `C W4ERJ-7` from nodes; hamlet as a BPQ **APPLICATION** on a willing operator's node (`HAMLET` at the node prompt); BBS forwarding for mail; chat bridge later; HF long haul to Johnston. Never use TARPN link frequencies. Draft in [Carolina Packet](carolina.md).
- **JS8 link built** (`kind = "js8"` channel): hamlet uses JS8Call's TCP API. Directed free text gets the card tier, JS8 `MSG` is stored silently, JS8-native commands and @groups are ignored, spots go on the heard map. Simulator has a JS8 ham and a fake JS8Call. 98 tests.
- **JS8Call as a modem:** run under Xvfb like DigiPi; hamlet uses only its API (:2442). JS8-native queries stay JS8Call's, HAMLET commands are hamlet's. CAT shared via rigctld. On 14.078 (outside the auto-control segments) replies go only to human-initiated queries.
- Console: **Mail tab placeholder** added (folders, CALL@GRID routing, receipts, optional LAN IMAP/SMTP). Mail, messages, map and chat all live in the one app.
- **Setup without the config nightmare**: a 5-step browser wizard (station, detect radios, presets, test, go). hamlet.toml is the only file you own; direwolf.conf, JS8Call settings, rigctld and services are generated, with health lights on the dashboard. Shareable preset packs. Draft in [Setup Wizard](setup.md).
- **Mail goes only over mail links** (connected-mode sessions, Winlink-style), **never over APRS**. APRS stays for short live messages and, at most, a "mail waiting" notice. The APRS-IS email gateway (`EMAIL-2`) won't be used. To change in code: stored mail is currently tried live over APRS. Console mail client ideas: threads, subjects, folders and delivery status as webmail, plus an optional LAN IMAP/SMTP server for Thunderbird and phone apps. Winlink interop later.
- Map: **one map, two views**: *My radios* (local heard map) and *Network* (W4ERJ.com feed, or RF-swapped directory records when offline), plus a combined view. Same data as the website.
- **Heard map built** (console tab). Decodes APRS positions (uncompressed, compressed, Mic-E), NET/ROM `NODES` broadcasts and beacon text, classifies stations (hamlet, Winlink, BBS, Net 105, node, digi, iGate, WX, mobile, station, packet user), and works out direct vs via from the AX.25 path. Placement order: APRS > sysop-entered > beacon grid > same callsign. Sim scenery runs with fictional calls. 90 tests, CI green.
- Heard map: show **everything the node hears** on APRS, 145.010 and Net 105: nodes of every kind (NET/ROM/BPQ, BBS, Winlink RMS, digis, HAMLETs) plus APRS stations, marked **direct** vs **via digi** from the AX.25 path, placed by APRS position > beacon grid > sysop entry > same-call position. Local console map first; the W4ERJ.com report uploads the same data.
- Idea: **network map / reporting** (e.g. W4ERJ.com). Hamlets with internet POST a `report:map/1` JSON every ~10 min (node, grid, channels/frequencies, delivery area, live stations, QRV), and also upload RF-only hamlets they hear as "heard via". A collector publishes `map.json` for a Leaflet/OSM map. Optional and open: many collectors are possible, no message contents are published, `NOMAP` opts out. Draft in [Network Map](map.md).
- Idea: **geographic routing `CALL@GRID`** (e.g. `MSG W3GRJ@FN01 …`). Pick a reachable hub near that Maidenhead square from HUB records (a Winlink-style station list and map with no internet), hand the message over, and let it try live and then store locally. HOME/HEARD override the grid hint; a delivery receipt comes back. Draft in [Pluggable Node](pluggable.md#4b-geographic-routing-callgrid-draft-2026-12-19).
- **2026-12-19, M0 built.** `hamlet` app (Python, `src/hamlet/`): site.txt tiers, AX.25/KISS/AGW codecs, baseline command engine, SQLite mailbox/heard/QRV, station runtime (APRS acks/retries/dedupe/rate limit, live-then-store mail, packet menu sessions, sysop chat, connect-out terminal, beacons), FastAPI sysop console with simulator tab, fake Direwolf, `direwolf-conf` generator. 63 tests pass on Python 3.11 and 3.14. Sim running at http://192.168.1.211:8090. Pushed to GitHub with CI.
- Finding: Direwolf with one sound card per radio numbers channels 0, 2, 4. Connected-mode params are global.
- 145.010 beacon: yes. Local Winlink stations beacon ~every 10 min, so it's the channel's culture. Plain AX.25 UI to `BEACON` (Direwolf CBEACON, no path) advertising `C W4ERJ-7`, every 10–20 min. Principle 15 reworded to match.
- 145.010 decided: 2–3 Winlink stations beacon ~every 10 min with light traffic. Nobody owns a simplex channel (§97.101(b)); same AX.25 collision domain, so normal CSMA/retries. VARA (if any) hears our AFSK and holds off. Answer-only plus short transmissions; courtesy note to the sysops.
- Principle 15 **"Quiet by default"**: beacon only where beaconing is the channel's culture (APRS, Net 105); everywhere else answer-only. The 145.010 hamlet is advertised via APRS status, not beacons on 145.010.
- Local packet frequency is **145.010** (shared with Winlink). First tester: a local packet ham W4ERJ already emails and has worked via a digipeater. Caution: Direwolf's carrier detect ignores VARA FM, so on a shared channel stay quiet unless spoken to; fall back to 145.030 if VARA is busy.
- Local survey: an 8-mile APRS digi (so HT power, no amp, WIDE2-1); local packet/VARA nodes reachable from a tree J-pole (potential testers; put W4ERJ-7 where their users are); 20 m **Network 105** (14.105 LSB, 300 bd AX.25, since 1986, inside the auto-control segment), giving the same hamlet code on HF via Direwolf MODEM 300 and an audience to evangelize. Pi A can run all three channels; Pi B is spare for JS8 later.
- Site: 10 acres. Networking remote Pis is the challenge. Option A: keep radios + Pis in the shack and run long coax to separated antennas. Option B: remote node with a Part 15 5 GHz point-to-point bridge (or fiber near towers), solar optional. Desense math: a 50 W amp 200 m away still arrives around −15 dBm, so test, use filters, or skip the amp.
- HT #2 is a **UV-K6**. V1 board (DP32G030) with bootloader 2.00.06 → quansheng-packet may work; V2 (PY32F030, bootloader 1.xx) → stock only. Stock + AIOC is fine for 1200 bd regardless.
- Iteration 1 hardware fixed: 2× Pi 4 1 GB; TD-H3+AIOC+amp → 144.390 APRS; UV-K5+AIOC (quansheng-packet fw candidate: ~16 ms PTT, flat audio) → 145.030 packet; Pi B HF = FT-991A + **JF8Call** headless (alpha; JS8Call armhf fallback). SDRplay/CW automation deferred to iteration 2. Caveat: UV-K5 TX with charger connected → noise.
- Iteration 1 plan: Pi A runs Direwolf on 2 channels (HT1+AIOC+amp on 144.390 APRS, HT2+AIOC on 145.030 packet + APRS try-it); Pi B runs FT-991A + JS8Call (auto-reply) and SDRplay → fldigi CW watch. Milestones M0 sim → M1 listen → M2 APRS → M3 packet → M4 JS8 → M5 CW. Part 97: no unattended 40 m CW beacon (10 m 28.20–28.30 only); JS8 heartbeats only when attended.
- Website mockup (`docs/mockup/index.html`): hero "Every station is a hamlet" with W4ERJ-7 shown four ways (APRS/CW/packet/browser), village sections, mode dial, people-first log, thin-waist hourglass, long-haul, starter kit, About with a W4ERJ QSL card (Rich Johnson, Johnston SC, licensed 1980).
- Extensibility: **thin waist, open edges.** The core is only callsign addressing, the human-readable baseline commands, `CAPS`, must-ignore, and the Part 97 invariants. Directory, message and page formats, routing and bindings are versioned profiles (`dir:qrv/1`, `x-<CALL>-name`). The directory is defined by its questions (`WHERE`/`HOME`/`QRV`), so it can be swapped. An open registry doubles as Part 97 public documentation; profiles graduate after two interoperating implementations.
- **Named it HAMLET.** Every station's microsite is its hamlet, a modern BBS: notice board (pages), post office (mail), square (presence and rendezvous). "Protocol Manifesto" renamed "HAMLET Protocol". Starter app named `hamlet`.
- Frequencies: no second national US 2m APRS channel. **144.990** (+600) is Bruninga's ALT-input convention, which suggests profile B: users TX on 144.99 and keep RX on 144.39, the node listens on .99 and replies on .39. LoRa APRS 433.775 is a future binding. Caution: NC ARES claims 144.99–145.09.
- Starter kit v0: a Python app speaking **APRS over KISS** (TCP/serial/Bluetooth), covering TH-D74/D75 and Mobilinkd directly and AIOC/Digirig/FT-991A through Direwolf. Commands ?/1-9/MSG/R/CALL/QRV/WHERE, site.txt, SQLite mailbox, web UI :8090, simulator. Android visitors use APRSdroid. On 144.390: never auto-reply to beacons. Drafted [Starter Kit](starter.md).
- Vision refined: people first (the network introduces, then steps out: `CALL`/`SKED` rendezvous), open to any protocol (open binding registry, incl. Meshtastic licensed mode, LoRa APRS, BBS user prompt and forwarding), off-grid first, use what's local (`GATEWAY` records). Example: Johnston → NC BBS network over NVIS (Charlotte ~178 km, Raleigh ~361 km).
- Protocol-first reframing: **HAMLET** (placeholder name), conventions any software can implement. Levels 0–3 (operator, existing app, node, hub). Compatible with packet-BBS hierarchical addresses and White Pages, radiogram-shaped envelope, `QRV` presence line, gemtext inverted-pyramid tiers, mode bindings. Drafted [HAMLET Protocol](protocol.md).
- Added illustrated diagrams: long-haul cross-section, pluggable node, last-hop delivery timeline, ham DNS (generator `tools/gen_diagrams.py`).
- Pluggable node: mode plug-ins declare capabilities and the core picks the tier. Common message envelope (radiogram-style). Last hop tries live (APRS ack), then stores; heard-triggered push plus "mail for" beacons. "Ham DNS": HUB/HOME/QRV/HEARD records gossiped between hubs, announced through APRS status and JS8. A CW node probably needs a control operator. Drafted [Pluggable Node & Ham DNS](pluggable.md).
- Long-haul idea: HF hub-to-hub store-and-forward (Mercury bulk, JS8 short messages), with hubs delivering locally by APRS/packet. Example Johnston SC (EM93) → Pittsburgh (FN00), ~752 km, probably 40m/30m/80m. A hub needs two receivers. HF auto-forwarding is limited to the §97.221(b) sub-bands. Drafted [Long-Haul Relay](longhaul.md).
- Relaying: only AX.25 and VARA FM/XARA digipeat in the modem (VARA's needs a paid licence to use). Mercury and Modem73 are point-to-point. Idea: a relay feature in our app (cross-band, with caching). Mercury 1.9.27 added optional encryption, which must stay off.
- Mercury (Rhizomatica, GPL, in DigiPi): VARA-compatible TCP and ARQ built in, so it uses the same adapter as XARA. HF-tuned (~3 kbps on FM; the MercuryFM fork reaches ~4.6). Strong HF-tier candidate. Added a modem comparison to [Microsite Client](client.md#fast-tier-modem-comparison).
- LinBPQ rejected (too clunky). New direction: our own **downloadable client/server app**. It talks AGW/KISS/VARA to the user's modem, serves a browser UI, and uses a gemtext-style plain-text protocol with caching, falling back to menus for plain terminals. Modem73 is a candidate fast tier. Drafted [Microsite Client](client.md).
- How packet users connect: a terminal (not an email client). Leaning **LinBPQ** as the node (AX.25, NET/ROM, VARA/XARA, telnet), with the engine as a plain TCP text app. Direwolf stays as the modem plus APRS/DTMF over AGW.
- Added [Visual Overview](visual.md): illustrated, clickable SVG diagrams (station + caller step-up ladder).
- Pi: Pi 4 1 GB, Raspberry Pi OS Lite 64-bit, clean install (not DigiPi), key-based SSH from the dev host.
- Station runs on a **Raspberry Pi** (Direwolf + everything we build). The Ubuntu host keeps the docs and dev work, so the port 8000 clash is gone.
- Frequency: 145.030 is the leading candidate (ARRL packet channel; 145.010 is the local Winlink frequency). To do: monitor it, then ask local users and SERA.
- DTMF navigation: Direwolf decodes touch tones and hands them to apps over AGW (`ttcalc` sample). DTMF carries no callsign, so a session code goes in the welcome card. Voice replies via `SPEECH` likely need a control operator present (§97.109(d)).
- APRS "try it" mode: callers QSY APRS to the microsite freq; a beacon gets a welcome card, messages navigate the menus. Also removes the need to monitor 144.390. Proposed ladder: APRS → packet → VARA/XARA.
- XARA = open-source VARA-compatible modem (original repo withdrawn; forks continue). Plan: engine speaks the VARA TCP API, so VARA, XARA, Data2G and Aether HF are interchangeable.
- Stage 1 idea: packet (later VARA FM / XARA) microsite, advertised on APRS. Drafted [Stage 1](stage1.md).

- Started noodling. Imported the original spec ([Original Spec](spec.md)).
- Flagged Part 97 constraints beyond "no encryption": automatic control (§97.221), station ID (§97.119), third-party traffic.
- Environment: Ubuntu 26.04, Python 3.14. No radio software installed yet.
- Set up this docs site.

## 2026-12-20 Bind by configuration
- Rich: "the idea of HAMLET is not to be overly bound to one piece of software... tie together thru configuration
  rather than code changes when possible... it would be nice to ultimately create an interface spec".
- Principle 17 **"Bind by configuration, not by code"**. Draft spec: [Interfaces](interfaces.md).
- JS8-family programs are now *message links* described by profiles (`js8call`, `jf8call`); a new program with a
  similar API = a profile file in `<data>/profiles/`.
- Rich prefers not to run GUI programs on a virtual display; JF8Call (headless, WebSocket API) is the first target.

## 2026-12-20 Windows release, XARA/VARA, JS8 transmit (paused here: see [Pick Up Here](resume.md))
- **0.2.0 released:** PyPI and a Windows installer (Direwolf + Hamlib bundled, built-in supervisor, tested in CI on Windows).
- **Monitor filter fixed;** filter widths per mode (JS8 needs 3 kHz).
- **VARA via XARA** on the Pi, driven over the VARA host interface.
    - The guard checks the occupied span.
    - One radio, one conversation.
    - 40 m at 7.105 USB, 500 Hz (Rich's choice).
- **Shared audio** per card with dmix, because Direwolf held the playback device.
- **CW ID** every 9 minutes in long sessions and after CQs (Rich: "trigger an id").
- **VARA CQ beacon;** heard map V marker plus a mode on every station.
- **JS8 transmit enabled:** @ALLCALL announcement from the console; JF8Call keys through rigctld.

## 2026-12-20 Cross-mode calls (draft)
- Rich asked about cross-mode chat: call W2ABC through the hamlet from CW or RTTY; the hamlet checks reachability, relays or says "not available", and asks other hamlets.
- Drafted [Cross-Mode Calls](crossmode.md). The order is: introduce first, relay live only when that's practical, otherwise store and forward. Neighbour-only `WHERE` with hop limit 2 and caching. The Part 97 limits are noted (CW legs attended-only; HF probes need the segments or an operator present).

## 2026-12-20 Emcomm (idea)
- Rich asked whether HAMLET could be a universal emergency-communications platform. Drafted [Emergency Communications](emcomm.md): where it fits (status board for any radio, cross-mode check-ins, resource map, off-grid) and the gateways to existing systems (Winlink via Pat, NBEMS/flmsg via fldigi, NTS, AREDN). It also records the pushback (drill-tested trust, accountability, no privacy on RF, spoofing) and the advice to talk to the county EC first.

## 2026-12-20 Mission: integration, not replacement
- Rich: HAMLET should "offer additional connectivity", "an integration protocol", and in his own offering "a platform", not compete with working systems. Recorded as the mission on the home page, with a new page [Integration, Not Replacement](integration.md). It covers plug-and-play through profiles and a conformance kit, and the limits (programs with no API, a new interface family needs code once).

## 2026-12-20 Integration Kit (draft)
- Rich: publish the interface spec plus a Markdown guide another ham can hand to their AI agent to connect to HAMLET (or build something compatible), creating a standard. He also wants fldigi kept simple. Drafted [Integration Kit](integration-kit.md): spec, examples, `HAMLET-INTEGRATION.md`, the `hamlet conform` test kit, `llms.txt`; fldigi as presets with one mode per channel.

## 2026-12-20 Hamlet-to-hamlet links (draft)
- Rich: nodes sharing a frequency (e.g. PSK31) should sync and form a "recent", not stateful, link. Drafted [Hamlet-to-Hamlet Links](linking.md): one HELLO line with a heard list (two-way when you see yourself in a neighbour's list), soft state expiring after 3 missed intervals, a triggered HELLO for quick linking. Part 97: unattended HELLOs only on VHF/UHF or inside the §97.221(b) segments, so a link frequency is needed per band.

## 2026-12-20 Links: decisions
- HELLO every 30 minutes. A start-up probe `HELLO?` (like SYN) is answered by HELLOs naming the prober (SYN-ACK), then the prober sends one HELLO naming them (ACK), so links form in about 2 minutes. At most one probe per channel per 10 minutes.

## 2026-12-20 Operate window (idea)
- Rich: a reduced chat window per mode (JS8, PSK31...) to send calls and chat. Drafted [Operate](operate.md): one layout for every mode (heard list, conversation, send box and macros, STOP TX). Threads are per callsign across modes. Build order: JS8 and PSK31 first, then move the Terminal tab in.

## 2026-12-20 Coexisting with the user's own fldigi / JS8Call
- **Problem:** HAMLET's fldigi used fldigi's default control port (7362), the same as a desktop fldigi, so HAMLET could end up driving the user's copy.
- **Fix:** HAMLET now spots any fldigi that isn't its own (it recognises its own by its settings folder), and any JS8Call window while the JS8 channel uses JF8Call. A JS8Call channel set to use JS8Call is fine and isn't flagged.
- **Dashboard banner:** [Close it and let HAMLET take over] [Leave it]. Closing is gentle (SIGTERM or taskkill without /F, so the program can save its settings) and targets one process id, re-checked first. Force close is offered only if it won't go. HAMLET then restarts its own copy.
- **Tested on the Pi:** a throwaway fldigi was spotted, closed from the dashboard, and HAMLET's PSK31 channel came back up.

## 2026-12-20 Workflow tab, Winlink last hop, website draft, 0.4.0 (paused here: see [Pick Up Here](resume.md))

- **Workflow diagrams 1–7** (`mockup/workflows/`): last hop to Winlink, the handoff swimlane, one radio taking turns, pause and
  catch-up, a message's life, the missed call (to do), and the APRS → JS8 bridge (idea).
- **Console Workflow tab**, mocked up first (`mockup/console-workflow/`), then built as the first tab, with an opening-tab setting.
- **Winlink last hop through Pat**, internet only and send-only. Found that Pat with no password offers to activate a *new*
  account and loops on its prompt, so HAMLET never connects without one. The UV-K6 has no CAT, so the radio route needs a
  second HT parked on 145.010 (KP2L-10 / KQ4YZA-3 near Aiken).
- **Net 40 / Net 30 presets** had no channel, which caused the "No channel is set up" warning. The defaults and the Pi config
  are fixed, with a test.
- **Logo:** antennas moved to the left, used in the console and the icons.
- **w4erj.com draft** (Zensical): on GitHub Pages, and at w4erj.com/preview/ on Bluehost behind Cloudflare. HAMLET is spelled
  out as *HAM Local Exchange & Transport*.
- **Released 0.4.0.**

## 2026-12-21 Easy upgrades: 0.4.1 and 0.5.0

- **0.4.1** shipped the Windows Winlink fixes.
- **Upgrades:** Rich expects many releases, so upgrading is now: notify automatically, upgrade only when the operator
  says so. Software that keys a transmitter shouldn't change by itself overnight. Mockup `mockup/console-upgrade/` first,
  then the Software tile, header badge and update panel, plus `hamlet upgrade` with backup, a quiet-radio wait,
  restart, health check and automatic rollback.
- **Released 0.5.0.** It was the last manual upgrade on the Pi; `hamlet upgrade` then ran there for real in 9 s.
