# Protocol audit: what's on the air vs what's written down

*2026-12-26. Goal (Rich): someone else, say Joe W3ABC, can write his **own fully compatible HAMLET**, the way Yaesu
wrote its own APRS. That means everything another station must **send or parse** has to be in the spec, not only in our
Python. This page lists every on-air behaviour in our code (`hamlet-radio` 0.6.3 + main) and where it stands against
[HAMLET Protocol](protocol.md), [Links](linking.md) and [Interfaces](interfaces.md).*

## How to read the status column

| Status | Meaning | Rows below |
|---|---|---|
| ✅ **Matches** | Written down, and the code does what it says | 5 |
| ⚠️ **Diverges** | Written down, but the code does something different: one of them must change | 11 |
| 📝 **Undocumented** | Built and on the air, only in the code | 11 |
| 💭 **Spec only** | Written down, not built (fine: mark it draft) | 5 |
| 🏠 **Our policy** | Our implementation's choice. Joe may differ and still be compatible. Not protocol | 6 |

The rule for deciding protocol vs policy: **if another program has to parse it or produce it for the two stations to
work together, it's protocol.** If it only changes how a human-readable answer is worded, or when we choose to act,
it's policy.

## 1. Baseline commands (engine.py)

| Item | What the code does | Spec | Status |
|---|---|---|---|
| `?` help / root page | Also `H`, `HELP`, `M`, `MENU` | `?` only | 📝 aliases undocumented |
| Numbered choice, `0` back, `B` bye | `B`, `BYE`, `73` end; reply `73 de W4ERJ` | menu convention: `0` back, `?` help, `B` bye | ✅ (add `BYE`/`73`) |
| `MSG <call> <text>` | No call = to the sysop. Call = `^[A-Z0-9]{1,3}[0-9][A-Z]{1,4}(-\d{1,2})?$` | `MSG W3ABC@K3HUB …` | ⚠️ `@HUB` addressing not parsed (taken as text) |
| `R` read next | `FROM 12/26 1405Z: text (2 more, R)` | `R` named, reply not | 📝 reply format |
| `QRV [text]` | Free text stored; no text = list | `QRV <mode> <freq> [TIL hhmmZ] [@node]` with caching until TIL | ⚠️ free text, no TIL/expiry parsing |
| `WHERE <call>` | `CALL QRV … (time) heard <channel> <time>` | answers QRV + HOME + last heard | ⚠️ no HOME; reply format unspecified |
| `CAPS` | `HAMLET/0 core/0 site/0 mail/0 dir:qrv/0` | `CAPS N0CALL-7 page:gemtext/1,menu/1 msg:short/1 …` | ⚠️ different names and shape |
| `CHAT` | Pages the operator (connected modes) | not in spec | 📝 |
| Unknown input | Never an error: you get the current page | must-ignore principle | ✅ |

## 2. Rendezvous: CALL (calls.py)

| Item | What the code does | Spec | Status |
|---|---|---|---|
| `CALL <call>` | Just the call; the hamlet decides how to reach him | `CALL <call>` with where I'm QRV | ⚠️ no "where I am" part |
| Ask the target | `K1ABC (APRS 144.390) wants you via W4ERJ. Y, N or SKED <when>?` | similar sentence | 📝 the **answers** are protocol, the wording isn't |
| Target's answers | `Y`/`YES`/`YEP`/`OK`, `N`/`NO`/`NOPE`, `SKED <free text>` | `Y` / `N` / counter-proposal | 📝 accepted words must be specified |
| Caller's "Leave a message? Y/N" | Y → next line stored; N → nothing | not in spec | 📝 |
| `SKED <call> <time> <freq>` from the caller | not built (only the target's SKED reply) | specified | 💭 |
| `crossmode.md` | still headed "draft, not built" | | ⚠️ stale page: CALL is built |
| 3 CALLs/hour, 1 h after an N, wait 4–6 min, 60 min "heard lately" | | | 🏠 |

## 3. Relay chat (calls.py, station.py)

Entirely 📝 undocumented (only the mockup). On-air formats another implementation must produce/recognise:

| Mode the line goes out on | Format |
|---|---|
| APRS | `K1ABC (JS8): text` |
| JS8 | `FM K1ABC APRS - text` (JS8's alphabet has no `:` or `(`) |
| Packet / VARA | `*** K1ABC (APRS): text` |
| Keyboard | `FM K1ABC (APRS): text` |
| Ends a relay | a line that is just `BYE`, `73`, `QRT`, `SK` or `END` |

Protocol: the label formats and the end words. 🏠 Policy: 60 characters, 10 lines / 10 minutes, one relay at a
time, US calls only (that last one is our reading of §97.115; another implementation must do *its own* Part 97 check).

## 4. Mail notices and replies

| Item | Code | Status |
|---|---|---|
| APRS "you have mail" | `2 msgs for you at W4ERJ. R=read or C W4ERJ-1 145.010` | 📝 the `R=read` / `C <call>` hints matter; wording is policy |
| When it's sent (on hearing him, at most every N h) | | 🏠 |
| Full envelope `HAMLET/1 MSG` with ID/TTL/TRACE, receipts `RCPT …` | not built | 💭 |
| Node-to-node forwarding, `HOME`, `GATEWAY`, `dir:wp` | not built | 💭 |

## 5. Mode bindings

| Binding | Code | Spec | Status |
|---|---|---|---|
| **APRS** messages | APRS101 + reply-ack `{MM}AA`; long text split with ` (1/3)` suffix | "split `1/3 2/3 3/3`" | ⚠️ suffix form differs (pick one) |
| **Keyboard** framing | `W4ERJ DE K1ABC <text> K` (KN/BK/SK/AR or 6 s silence); reply `K1ABC DE W4ERJ` / text / `K1ABC DE W4ERJ K` | in [Interfaces 3b](interfaces.md) | ✅ but it's on-air protocol living in the local-interfaces doc: move it |
| Keyboard tier per mode | Olivia gets the 67-char card, PSK/RTTY the menu | | 🏠 |
| **JS8** | Directed `W4ERJ MSG …`, `W4ERJ MENU`; `INFO HAMLET 0.6.3 EM93. SEND W4ERJ MENU`; answers SNR?/GRID?/INFO? in JS8Call's wording when the program won't; `HEARTBEAT SNR +05` acks (Visible on JS8); text mapped to JS8's alphabet (`=`→`-`, `,`/`:`/`;`→space, `&`→`+`) | one row: "maps onto JS8 MSG / QUERY MSGS / relay" | 📝 almost all of it |
| **Packet** connected | Greeting `W4ERJ-1 HAMLET de W4ERJ (EM93)` + menu; closing `*** W4ERJ: <why>. 73`; `*** <op> stepped away. Leave a message: MSG <text>` | "text session; menus" | 📝 greeting line is how a program knows it reached a hamlet |
| `HAMLET/1 HELLO` to switch a session to full form | not built | | 💭 |
| **VARA** | CQ via VARA's own `CQFRAME`; CW ID by HAMLET every 10 min | | ✅ (VARA's own protocol; CW ID is compliance) |

## 6. HELLO (hello.py vs linking.md)

| | Code (on the air today) | linking.md |
|---|---|---|
| Probe | `HAMLET HELLO? DE W4ERJ EM93 M=JS8,PSK31 ` | `HAMLET HELLO? W4ERJ EM93 M=… DE W4ERJ` |
| Answer | `HAMLET HELLO DE K4QRS EM84 M=JS8,APRS H=W4ERJ` | `… H=K3HUB,N4XYZ Q=2 DE W4ERJ` |
| JS8 variant | `HAMLET HELLO? EM93 M-JS8+PSK31 H-W4ERJ` (no `=` `,`; sender from JS8) | not described |
| Trailing human text | `. Visit: C W4ERJ-1`, keyboard `CQ CQ … To visit, send: W4ERJ DE YOURCALL MENU K` | not described |
| `Q=` quality, periodic HELLOs, Linked state | not built | described |

Status ⚠️: the call position differs. **The code is what's on the air**, so the spec should follow it (plus the JS8
variant), and `Q=` / periodic HELLO stay 💭.

## 7. Things that cut across everything

| Item | Finding | Status |
|---|---|---|
| **Callsign grammar** | Four different regexes: engine (no `/P`, 1–4 letter suffix), hello, keyboard (allows `/P`), US-only for relay | ⚠️ one grammar in the spec; US-only stays policy |
| **Version on the air** | CAPS says `HAMLET/0`; HELLO has no version; spec talks of `HAMLET/1` | ⚠️ decide: put `V=1` in HELLO, `HAMLET/1` in CAPS |
| **Site file** (`site.txt`) | `=== page`, card ≤ 67, `=> key page label`, `@cw:`, unknown `@` ignored | spec says gemtext (`# `, `=> 1 label`) | ⚠️ local file format: arguably not protocol at all (only the *served* tiers are). Suggest: spec the tiers, leave the file format to each implementation |
| Page tiers | card ≤ 67; CW = first 12 words (or `@cw:`) + ` K`; menu ends `? Help  B Bye` / `0 Back  B Bye` | ✅ matches the tier convention |
| **Map report** to w4erj.com | JSON `{"v":1, call, grid, version, channels…}`, key from first report, HMAC-SHA256 signed, `leave` | 📝 only in the netmap.py docstring: write `map-report/1` |
| Heard scanning of others' QSOs (`HeardScanner`), JS8 heard map | | 🏠 receive-side, nothing to agree on |
| Guard, attended rules, when to beacon, `status_more` beacon text | | 🏠 each implementation's own Part 97 job (but the *principles* stay in the spec) |

## The size of the job

- **Freeze for HAMLET 1.0 (write exactly, with test vectors), about 10 items:** baseline commands + aliases, the
  CALL answer words and the Y/N offer, relay labels and end words, keyboard framing, JS8 binding (commands, INFO
  line, alphabet mapping), packet greeting line, APRS split suffix, HELLO (as built, + JS8 form), callsign
  grammar, version marker, map-report/1.
- **Decide (code or spec changes) on the divergences that matter on the air:** `@HUB` in MSG, QRV with TIL, WHERE/HOME, CAPS shape,
  CALL "where I am", APRS `(1/3)`, HELLO call position. My lean: the code wins wherever it's already on the air
  (HELLO, `(1/3)`, CAPS shape can stay `HAMLET/1 …` with profile names fixed); the spec wins where the code is
  just unfinished (`@HUB`, QRV TIL, HOME), and those stay marked draft.
- **Leave as draft:** full envelope, receipts, forwarding, GATEWAY/HOME, periodic HELLO.
- **Code tidy that makes it stick:** gather the formats above into one module (`hamlet/wire.py`, one section per
  spec section) and generate the test vectors from it, so spec and code can't drift.

Rough effort: the spec text is a few sessions; the shared test-vector suite ("receive this line, answer with that")
is the bigger piece and the one that actually lets Joe prove compatibility.
