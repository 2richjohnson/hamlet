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
