# Part 97 Compliance Notes

!!! warning "Not legal advice"
    Working notes. Verify against the current [47 CFR Part 97](https://www.ecfr.gov/current/title-47/chapter-I/subchapter-D/part-97) before going on the air.

| Rule | Topic | Design impact |
|---|---|---|
| §97.113(a)(4) | No messages encoded to obscure meaning | No encryption anywhere on RF. Compression/protocol formats must be publicly documented. |
| §97.119 | Station identification | Callsign at least every 10 min and at end of exchange — bake into every reply template. |
| §97.221 | Automatically controlled digital stations | **HF:** auto-control only in the listed sub-bands, *or* anywhere if responding to a locally/remotely controlled station **and** bandwidth ≤ 500 Hz (PSK31, JS8 OK; wide modes not). Covers data emissions only: **CW/voice responders need a control operator.** |
| §97.109(d) | Automatic control | Generally fine for data on VHF/UHF (above 50 MHz) — check band plans. |
| §97.203 | Beacon stations | Automatic beacons only in listed segments (e.g. 28.20–28.30 MHz). No unattended 40/80 m CW beacon. |
| §97.115 | Third-party traffic | Relaying messages between other people = third-party traffic. OK domestically; watch international. |
| §97.305 / §97.307 | Emission types & bandwidth per band | Arbiter must know which modes are legal where. |

## Design consequence

The **rig arbiter** should refuse to transmit when a band/mode/control-type combination isn't permitted
— enforced in code, not just documented.

```mermaid
flowchart LR
    Req[Incoming request] --> Band{HF?}
    Band -- No --> OK[Transmit reply + ID]
    Band -- Yes --> Sub{In 97.221b<br/>auto sub-band?}
    Sub -- Yes --> OK
    Sub -- No --> Narrow{≤500 Hz AND caller<br/>under local/remote control?}
    Narrow -- Yes --> OK
    Narrow -- No --> Deny[Do not transmit]
```


## Compliance guard: one gate every transmission passes through *(built 2026-12-19)*

!!! success "Built"
    `src/hamlet/guard.py`. Every APRS, packet and JS8 transmission goes through it. Console header shows **ATTENDED / UNATTENDED** (click to toggle); the browser heartbeats every 30 s. Refusals appear as toasts and in the station log (`/api/guard`).

Rather than each mode remembering the rules, **every transmission request goes through one gate**, which says *send*, *hold* or *refuse*, and logs why.

### Control state, with timeouts

| State | Meaning | How it's entered / lost |
|---|---|---|
| **Attended (local)** | I'm at the console on the home LAN (§97.109(b)) | Console open and active. Lapses after **N minutes** of no activity (default 10), with a warning first ("still there?") |
| **Attended (remote)** | Console over VPN = remote control (§97.109(c)) | Heartbeat from the browser every 30 s. **If the control link drops, attended-only transmissions stop within 3 minutes** (§97.213(b)) |
| **Unattended (automatic)** | Nobody at the controls (§97.109(d)) | Default whenever the above lapse |

### What each request is

`reply` (answering a station that queried us) · `unprompted` (forwarding, relays, gateway traffic, mail push) · `beacon` · `sysop` (typed by me).

### Rules (per channel: frequency, mode, bandwidth)

| Situation | Unattended | Attended |
|---|---|---|
| VHF/UHF (above 30 MHz) | all types | all types |
| HF **inside** an automatic-control segment (§97.221(b), e.g. 14.0950–14.0995, 14.1005–14.112) | all types | all types |
| HF **outside** those segments (e.g. JS8 on 14.078) | **`reply` only**, and only if ≤ 500 Hz (§97.221(c)) | all types |
| Any channel | beacons no faster than its configured minimum | same |

- **Gateway / chat-bridge sessions** that need attendance are **closed automatically** when attendance lapses: "W4ERJ stepped away; leave a message with MSG."
- **Session timeouts** everywhere: idle packet sessions, gateway sessions, retries.
- **Identification:** packet and JS8 carry the callsign in every transmission; any future mode without that gets an automatic ID at least every 10 minutes and at the end (§97.119).
- **Plain text only:** the gate refuses anything not in a published, plain format (§97.113(a)(4)).
- **Audit log:** each decision (`sent / held / refused`, rule, control state) goes to the station log, a record of how the station was operated.

### Future modes

A new mode (binding) only has to declare **frequency, emission bandwidth, and whether its frames self-identify**. The gate applies the same table, so the rules are written once.
