# Operate: One Chat Window for Every Mode (built: v1, JS8 + fldigi)

**Idea (Rich):** a place in the console to *operate*, not just watch HAMLET answer: send calls and chat on JS8, PSK31 and
the rest, in a cut-down version of each program's own interface.

## One layout, every mode

```text
┌ Operate ─ [JS8 40m ▾]  7.078 USB · slot 0:09 · radio here ✓ ─────────────────── [■ STOP TX] ┐
│ Heard (click to address)   │ Conversation                                                    │
│  K1ABC  FN41  -12 dB  2m   │  13:02  K1ABC → W4ERJ   SNR? MENU                               │
│  N3XYZ  FM19  -18 dB  9m   │  13:03  W4ERJ → K1ABC   HAMLET: 1=NEWS 2=STATION…  (auto)       │
│  @ALLCALL                  │  13:05  you → K1ABC     GM, NICE SIGNAL INTO SC                 │
│                            │                                                                 │
│  [mini waterfall ▁▃▇▃▁]    │ To: [K1ABC ▾]  [type here…                          ] [Send]    │
│                            │ [CQ] [Reply] [SNR?] [Name/QTH] [73] [@ALLCALL]                  │
└────────────────────────────┴─────────────────────────────────────────────────────────────────┘
```

- **The same three parts everywhere:** who's heard, the conversation, and a send box with a handful of macro buttons.
- **The mode picker** switches channel. If that means retuning the radio, it says so first ("this takes the radio off VARA").
- **HAMLET's automatic replies appear in the same conversation**, marked *(auto)*, so you see everything your station said.
- **A big STOP TX button**, always visible.

## Per mode (only what's needed)

| Mode | What the window adds | Already built underneath |
|---|---|---|
| **JS8** | Directed messages, @ALLCALL, SNR?/INFO?, slot timer, SNR and grid in the heard list | JF8Call link (`tx.send`), heard map |
| **PSK31 / Olivia / RTTY** | A **clean view** (only lines with callsigns, which hides noise junk) or **raw** text. Click the waterfall to tune the offset. Macros: CQ, `<call> de W4ERJ`, name/QTH, 73 SK | fldigi link, console waterfall |
| **VARA, packet** | **Stay in the Terminal tab** (Rich, 2026-12-20). They're connected sessions, already well served there | Terminal tab |
| **APRS** | Message thread per station | APRS messaging |

## Why it helps

- **One place to operate**: no switching between JS8Call, fldigi and a terminal.
- **Cross-mode by default:** a conversation is with a *callsign*, not a mode. If K1ABC was on PSK31 this morning and is on
  APRS now, the thread continues, with a mode badge on each line.
- **Remote shack:** it works from your phone or laptop anywhere in the house, which suits a rig in another room.
- **Same safety:** what you type is a sysop transmission (you're attended), and it still passes the frequency, sideband and band-plan checks.

## Pushback: keep it small

- **Don't rebuild JS8Call or fldigi.** No logging, contest features, image modes or full macro editors. A handful of buttons.
- **Free-text modes print junk** in noise. The clean view is the default. Raw is one click away.
- **One radio:** the window shows which mode the radio is really on. Sending on a mode the radio isn't tuned to is refused, with a
  "Tune there" button.
- **Scope (decided):** JS8 and the fldigi modes only. VARA and packet keep the Terminal tab.

## Later

- A simple contact log with ADIF export, filled in from conversations.
- Linked hamlets (HELLOs) shown in the heard list with a "hamlet" badge.

## Built (2026-12-20, v1)

- **Operate tab:** a channel picker that follows the radio, a heard list (click to address), the conversation, and for fldigi a clean or raw view. It has fill-in macros (CQ, SNR?, Name/QTH, HAMLET, 73), STOP TX, and "Tune to" with a warning when that takes the radio off another channel.
- **Sends count as attended.** JS8 goes through JF8Call: blank To = @ALLCALL. fldigi: addressed sends are framed `K1ABC DE W4ERJ ... K`; blank To sends the text as typed, with our call added if missing.
- **STOP TX:** fldigi `main.abort` plus rigctld `T 0`. JF8Call has no stop command, so PTT is dropped at the radio.
- **API:** `GET /api/operate/{key}`, `POST /api/operate/{key}/send`, `POST /api/operate/{key}/stop`.
- **Later:** threads per callsign across modes, and a simple log.
