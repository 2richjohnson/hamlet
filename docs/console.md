# Sysop Console (draft)

!!! note "Draft"
    The browser UI served by the hamlet Pi (`http://<pi>:8090`). It's a modern replacement for a TNC terminal plus BBS sysop screen.
    Works on phone, tablet or PC on the home LAN.

## What it does

| Area | What you can do | Bands/channels |
|---|---|---|
| **Dashboard** | Channel status (APRS · 145.010 · 14.105), who's connected right now and what menu they're in, recently heard stations, beacon timers | all |
| **Live monitor** | Decoded traffic per channel, readable (not raw hex), with filters | all |
| **Messages** | One **unified inbox**: each message tagged with the band/mode it arrived on. Threads per callsign | APRS, packet mailbox, HF packet (JS8 later) |
| **Direct message** | Compose to a callsign and **pick the route**: APRS message (acked), leave in a packet mailbox, or send on HF. "Auto" picks the best route from where the station was last heard | 144.390 · 145.010 · 14.105 |
| **Chat** | **Sysop chat (break-in):** a connected caller types `CHAT` to page the sysop. You get a browser notification and talk to them live, like an old BBS "page sysop" | 145.010 · 14.105 |
| **Connect out** | A **terminal in the browser**: connect to another station or node (e.g. your friend's node on 145.010, a Net 105 node on 20 m), with node hopping | 145.010 · 14.105 |
| **APRS chat** | APRSdroid-style message threads with ack status | 144.390 |
| **Site editor** | Edit `site.txt` with a **live preview of every tier**: APRS card (≤67), CW form, menu, full page | — |
| **Presence** | Set your `QRV` line ("on CW 7.045 til 2100Z"); see who's QRV nearby | APRS status, beacons |
| **Station log** | Automatic log of sessions, messages and beacons. Doubles as an ID/operations record | all |
| **Settings** | Callsign/SSIDs, beacon text and intervals per channel, Direwolf levels, PTT test, HF packet parameters (PACLEN 60 / MAXFRAME 1 / FRACK 5) | — |

## How it fits

```mermaid
flowchart LR
    Phone["Phone / tablet / PC<br/>(home LAN)"] <-->|"HTTP + WebSocket :8090"| H["hamlet app on Pi A"]
    H <-->|"AGW (connected sessions)<br/>KISS (APRS, beacons)"| DW["Direwolf"]
    DW <--> C0["ch0 · TD-H3 · 144.390 APRS"]
    DW <--> C1["ch1 · UV-K6 · 145.010 packet"]
    DW <--> C2["ch2 · FT-991A · 14.105 HF packet"]
```

## Notes

- **Control operator:** sending from the console is you operating the station (local control over your LAN). Automatic replies follow the Part 97 rules already worked out.
  Remote access from outside the house (VPN) would be *remote control*, which is also allowed.
- **Security:** LAN-only by default, with a sysop password. Anything that can key three transmitters shouldn't be open to the internet.
  Encryption on the LAN/VPN is fine; it's Part 15, not on the air.
- **One HF radio:** HF chat and messages are on 14.105 packet in iteration 1. JS8 is added when there's a second HF radio or a time-share schedule.
- **Live updates** use WebSocket, so the monitor, chat and inbox update instantly without refreshing.
