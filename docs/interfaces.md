# HAMLET Interfaces (draft v0.1)

How HAMLET talks to the software and hardware around it. The goal (principle 17, **bind by configuration,
not by code**): any program that does one of these jobs can be plugged in by **settings and, at most, a profile
file**, without changing HAMLET.

```mermaid
flowchart LR
    subgraph HAMLET core
      E[Engine: pages, menus, mail, chat]
      G[Transmit gate: Part 97]
    end
    E <--> F[Frame links<br/>KISS / AGW]
    E <--> M[Message links<br/>JSON profiles]
    E <--> S[Session links<br/>planned: VARA-style TCP]
    G --- F & M & S
    F <--> DW[Direwolf, any KISS TNC,<br/>XARA's KISS port, hardware TNCs]
    M <--> JS[JS8Call, JF8Call,<br/>anything with a JSON API]
    S <--> VA[VARA, XARA]
    R[Radio control<br/>Hamlib rigctld protocol] <--> RIG[rigctld, flrig-compat., any Hamlib rig]
    A[Audio<br/>ALSA devices] <--> SND[sound cards, shared via dsnoop]
```

Every link carries traffic **through the transmit gate**: no interface can transmit around the Part 97 rules.

## 1. Interface families

| Family | What it carries | Standard used | Swap by | Status |
|---|---|---|---|---|
| **Frame link** | AX.25 frames (APRS, UI beacons) and connected-mode sessions | **KISS over TCP**, **AGWPE** | `[tnc] host / kiss_port / agw_port` | working (Direwolf) |
| **Keyboard link** | free-text keyboard modes (PSK, Olivia, RTTY...) | **XML-RPC**, described by a profile | `[[channel]] kind = "keyboard"`, `driver = "fldigi"` | working (fldigi), §3b |
| **Message link** | directed text messages, heartbeats/spots (JS8-style keyboard modes) | **JSON over TCP lines or WebSocket**, described by a **profile** | `[[channel]] driver = "<profile>"` | working (JS8Call, JF8Call) |
| **Session link** | ARQ connected streams (VARA HF/FM-style) | VARA TCP host interface (command + data ports) | planned | design |
| **Radio control** | frequency, mode, PTT, power, meters | **Hamlib `rigctld` network protocol** | `[rig] host / port / model / device` | working |
| **Audio** | receive audio for the waterfall; Direwolf's audio | **ALSA device names**; HAMLET writes shared (`dsnoop`) devices | `[[channel]] audio` | working |
| **Console API** | everything the web console does | HTTP JSON + WebSocket events (`/api/*`, `/ws`, `/ws/audio/<ch>`) | n/a (HAMLET's own) | working, to be documented |

## 2. Message links (profiles)

A **message link** connects one channel to one program. HAMLET's core only sees **normalized events** and
asks for **named commands**. The profile translates.

### 2.1 Normalized events (program -> HAMLET)

| `kind` | Meaning | Fields HAMLET uses |
|---|---|---|
| `directed` | a decoded message (to someone, or a broadcast with empty `to`) | `from`, `to`, `cmd`, `text`, `grid`, `snr`, `audio_hz` |
| `spot` | a station was heard (heartbeat, CQ, activity) | `from`, `grid`, `snr`, `text`, `audio_hz` |
| `tx_started` / `tx_finished` | the program keyed / unkeyed | none |
| `error` | the program reported a problem | `text` |
| `status` | periodic status (reserved) | none |

HAMLET cleans `text` the same way for every program: removes the `strip` characters, a leading `FROM:` header and
the addressee, upper-cases it, and if the first word is a JS8 command (`MSG`, `SNR?`, `GRID?`, `@HB`, ...) moves it
to `cmd`. Grids are found in heartbeat text when there's no `grid` field.

### 2.2 Named commands (HAMLET -> program)

| Command | When HAMLET uses it | Values available to the template |
|---|---|---|
| `send` **(required)** | every transmission (menu replies, ACKs, sysop messages) | `{to}`, `{text}` |
| `heartbeat` | a heartbeat, only when the transmit gate allows it | `{grid4}` |
| anything else | listed in `[on_connect]`, sent once after connecting | `{on}` |

### 2.3 Profile format

TOML. Built-in profiles ship in `hamlet/profiles/`; **your own go in `<data>/profiles/<name>.toml`** and take
precedence (to fix a changed API without waiting for a release).

```toml
name = "JF8Call"
family = "message"
transport = "websocket"          # or "tcp-jsonl" (one JSON object per line)
url = "ws://127.0.0.1:2102"      # websocket; tcp-jsonl uses `port` (channel host/api_port override)
strip = []                        # characters to remove from text (JS8Call: its end-of-message diamond)
app_acks_msg = false              # does the program itself ACK "MSG"? If not, HAMLET replies "ACK MSG STORED"
app_answers = "at-form"           # SNR?/GRID?/INFO?/STATUS?/HEARING? the program answers itself: all | at-form | none.
                                  # The rest HAMLET answers, in JS8Call's wording ("SNR -12"). JF8Call: only "@SNR?"

[[event]]                         # first matching rule wins
when = { type = "event", event = "message.decoded" }      # dotted paths must equal these values
kind = "directed"
fields = { from = "data.from", to = "data.to", text = "data.body", snr = "data.snr_db", audio_hz = "data.freq_hz" }

[on_connect]                      # command name = value for {on}
app_heartbeat = false             # the program's own unprompted heartbeats OFF: HAMLET decides, through the gate
auto_reply = true

[commands]                        # JSON templates; a string that is exactly "{name}" keeps the value's type
send = { type = "cmd", cmd = "tx.send", data = { text = "{to} {text}" } }
heartbeat = { type = "cmd", cmd = "tx.hb" }
auto_reply = { type = "cmd", cmd = "config.set", data = { autoReply = "{on}" } }
app_heartbeat = { type = "cmd", cmd = "config.set", data = { heartbeatEnabled = "{on}" } }
```

Channel settings that pick it:

```toml
[[channel]]
key = "js8"
kind = "js8"
call = "W4ERJ"
freq = "14.078 USB"
driver = "jf8call"                # or "js8call", or your own profile's name
# url = "ws://127.0.0.1:2102"     # override the profile's address
# host = "127.0.0.1"; api_port = 2442   # for tcp-jsonl programs
```

### 2.4 Built-in profiles

| Profile | Program | Transport | Notes |
|---|---|---|---|
| `js8call` | JS8Call 2.x / JS8Call-improved 3.x | tcp-jsonl :2442 | needs JS8Call's window running (virtual display on a headless Pi) |
| `jf8call` | JF8Call (N0GQ) WebSocket API 1.0 | websocket :2102 | runs `--headless`; early alpha |

### 2.5 Rules every message link follows

- **Part 97:** every `send` and `heartbeat` passes the transmit gate first. Profiles turn the program's *own*
  unprompted transmissions (heartbeats, beacons) **off** at connect wherever the program allows it, so the only
  unprompted transmissions come from HAMLET, through the gate.
- **Robustness:** an unreadable message is reported and skipped; it never drops the link. Links reconnect every 5 s.
- **No program-specific code paths** in HAMLET's core. If a program can't be described by a profile, the profile
  format grows (versioned) rather than the core gaining a special case.

## 3. Frame links (KISS / AGW)

Any TNC speaking **KISS over TCP** (frames: APRS, UI beacons) and **AGWPE** (connected mode) works. Direwolf is
the reference; HAMLET generates a matching `direwolf.conf` when it manages the station. Ports: `[tnc]`.

## 3a. Session modems (VARA host interface)

A `kind = "vara"` channel drives any modem that speaks the VARA TCP host interface: XARA, VARA HF/FM,
and newer open modems that use the same socket. Commands go to `api_port` (default 8300) as text lines ending
in CR; session data goes to `api_port + 1`.

- **HAMLET sends:** `MYCALL`, `BW500|BW2300|BW2750`, `CWID ON`, `LISTEN ON|OFF`, `CONNECT <me> <them>`,
  `DISCONNECT`, `ABORT`.
- **HAMLET acts on:** `CONNECTED`, `DISCONNECTED`, `PENDING`, `PTT`, `BUSY`, `BUFFER`, `SN`, `BITRATE`.
- **Who decides what:** the modem keys the radio itself (ACKs, retries). HAMLET controls only whether it answers
  (`LISTEN`) and whether it calls (`CONNECT`).
- **`LISTEN ON` is sent only when all of these hold:**
  - the compliance guard allows an unattended reply for the *whole occupied span*. On USB that is dial + 1500 ± bw/2 Hz,
    and it must fall inside a §97.221(b) segment, unless `bw = 500` (§97.221(c)) or the operator is attended;
  - the radio is on the channel's frequency and sideband;
  - no other channel on the same radio (same sound card) has a session up.
- **Packet on the same radio:** while a VARA session is up, Direwolf's calls on that radio are unregistered (AGW `x`),
  so it can't accept connects. They are registered again (`X`) afterwards.
- **Callers get the microsite menu,** the same one AX.25 connects get. Winlink clients expecting an RMS won't find one.
- **`driver = "xara"`:** HAMLET starts XARA itself (a systemd user unit, or the built-in supervisor). Its command line
  comes from the channel. A listen-only station or a `receive_only` channel starts XARA without `--radio`,
  so it can't key the transmitter at all.

## 3b. Keyboard links (fldigi XML-RPC)

Free-text keyboard modes: PSK31/63, Olivia, RTTY, MFSK16, THOR16. Code: `src/hamlet/keyboard.py`; profile: `profiles/fldigi.toml`.

| | |
|---|---|
| **Program** | fldigi, run as `xvfb-run -a fldigi --config-dir <data>/fldigi-<key> --xmlrpc-server-port <api_port>` (systemd user unit `fldigi-<key>.service`, or the built-in supervisor). The user never opens it |
| **Settings HAMLET writes** | `fldigi_def.xml` in that config dir: `MYCALL`, PortAudio in/out device (the channel's shared ALSA name), no exit/save dialogs, RSID off. Every other key fldigi saved is kept |
| **On connect** | `modem.get_names` → pick the preset's mode from the profile's spellings → `modem.set_by_name`, `modem.set_carrier`, RSID and TXID off, squelch on. Discard old received text |
| **Receive** | Poll `rx.get_data` (bytes since the last call) every 0.5 s. The framer finds overs addressed to the channel's call: `W4ERJ DE K1ABC <text> K` (also KN/BK/SK/AR, or 6 s of silence) |
| **Transmit** | `text.clear_tx`, `text.add_tx("<over>^r")`, HAMLET keys PTT (rigctld), `main.tx`, poll `main.get_trx_state` until `RX`, unkey. A transmission still running after its expected time plus margin is stopped with `main.abort` and unkeyed |
| **Reply format** | `K1ABC DE W4ERJ` / reply text / `K1ABC DE W4ERJ K`: identified at both ends |
| **Gate** | The guard (occupied span = dial + carrier ± width/2), plus: the radio on the channel's frequency and sideband. Answer-only; there are no keyboard beacons |

Channel config:

```toml
[[channel]]
key = "psk"
name = "PSK31 40m (fldigi)"
kind = "keyboard"
preset = "psk31"          # psk31 | psk63 | olivia-8-250 | olivia-16-500 | rtty45 | mfsk16 | thor16
freq = "7.070 USB"
carrier = 1500            # audio offset, Hz
audio = "plughw:CARD=CODEC,DEV=0"
ptt = "RIG 2 localhost:4532"
port = 20                 # HAMLET's channel number
# driver = "fldigi", api_port = 7362 (defaults)
```

A different program with an XML-RPC keyboard API is a new profile (`family = "keyboard"`, `transport = "xmlrpc"`), not new code.

## 4. Radio control (rigctld)

HAMLET speaks Hamlib's **`rigctld` network protocol** (`f`, `m`, `t`, `l RFPOWER_METER_WATTS`, `F`, `M`, `L`).
Anything that serves it works: `rigctld` for any Hamlib-supported rig (pick the model in the Radios tab), or other
programs that emulate it. One `rigctld` owns the CAT port; Direwolf, HAMLET and message-link programs all share it.

## 5. Audio

Channels name an **ALSA device**. When HAMLET manages the station it writes a marked section in `~/.asoundrc` that
shares each sound card (`dsnoop`) so Direwolf, the waterfall and other modems can listen at once; transmit audio
goes to the card directly.

## 6. Versioning

This document is **v0.1 (draft)**. Profiles will gain a `spec = "0.1"` line; HAMLET will refuse profiles that ask
for a newer spec than it understands, with a clear message. Changes are additive where possible.

## Open items

- Session links (VARA/XARA TCP host interface): design, then a profile-style description of its command set.
- Document the console API (HTTP + WebSocket) so other front-ends (and AI tools, later) can use it.
- `status` events: map program status (transmitting, connected rig) into the console.
