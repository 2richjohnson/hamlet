# HAMLET

**Every station is a hamlet.** An open, any-mode protocol for amateur radio: each station runs a small
microsite (a modern packet BBS) with a notice board, a post office and a place to meet. Other hams visit by whatever
mode they have (APRS, packet, HF packet, JS8, CW…). No internet required.

> **Status: M0, simulator works; not yet on the air.** Early days. Expect changes.

## Principles (short version)

- **People first.** The network introduces hams, then gets out of the way. Messages are the fallback, not the goal.
- **Any mode in.** Pages are written once and served at the size each mode can carry: APRS card, CW, menu, full page.
- **Thin waist, open edges.** A tiny required core (callsign addressing, human-readable baseline commands, `CAPS`,
  must-ignore, Part 97 invariants). Everything else is a swappable, versioned profile, and experiments are welcome (`x-CALL-name`).
- **Quiet by default.** Beacon only where beaconing is the channel's culture; elsewhere, answer-only.
- **Off-grid first.** No internet, central server or mains power in the critical path.
- **Part 97 by design.** Plaintext, publicly documented, identified. No encryption on the air, ever.

## Repository layout

| Path | What |
|---|---|
| `docs/` | Design notes (MkDocs): protocol, iteration plans, diagrams, website mockup |
| `docs/mockup/` | Public website mockup |
| `tools/gen_diagrams.py` | Generates the illustrated SVG diagrams |
| `src/hamlet/` | The reference implementation (Python): engine, Direwolf KISS/AGW link, sysop console |
| `tests/` | `pytest` suite (runs against a fake Direwolf, no radio needed) |

## Try it (no radio needed)

Linux, macOS or a Raspberry Pi with Python 3.11+:

```bash
git clone https://github.com/2richjohnson/hamlet && cd hamlet
python3 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/hamlet --sim          # console at http://localhost:8090
```

The **Simulator** tab plays the other hams: send APRS messages, connect as a packet station, page the sysop for a chat.

## Put it on the air (Raspberry Pi OS, Debian, Ubuntu)

```bash
sudo apt install direwolf libhamlib-utils pipx
pipx install hamlet-radio        # the package is hamlet-radio; the command is `hamlet`
hamlet setup                     # config + background services; prints anything that needs sudo
```

Then open the address it prints (e.g. `http://192.168.1.50:8090`) from any phone or PC on your network.
A first-run banner walks you through it: your callsign and grid, then **Radios -> Add a radio**
(pick the sound card and push-to-talk from what's plugged in), and optional **radio control** for an
HF rig (search your model by name). New stations start **receive-only**; tick *Transmit enabled* once
audio and PTT are working. `hamlet setup --dry-run` shows what it would do without changing anything.

Until the first PyPI release, install from GitHub instead:
`pipx install git+https://github.com/2richjohnson/hamlet`

Windows: not yet (planned: an installer that bundles Direwolf and Hamlib).

What it does today:

- **APRS:** answers messages to your APRS call with the right page as a ≤67-char card. Acks, retries, de-duplication, multi-part replies.
- **Packet (connected mode via Direwolf AGW):** visitors `C YOURCALL-7` and browse the full menu, leave mail, read mail, page you to chat.
- **Messages & mail:** `MSG <call> <text>` is held for pickup (`R`). If the addressee was heard on APRS recently, short messages (≤67 chars) are delivered live; longer mail gets only a "mail waiting" notice.
- **JS8Call as a modem:** answers directed JS8 messages through JS8Call's API; JS8 stations appear on the heard map.
- **Compliance guard:** every transmission passes one Part 97 gate (attended/unattended with timeouts, §97.221 HF segments, plain text only).
- **Heard map:** everything your radios decode, direct vs via, by station type.
- **Directory:** `QRV` presence and `WHERE <call>`.
- **Sysop console:** dashboard, live monitor, messages with route choice, chat, connect-out terminal, site editor with a live preview of every tier.
- **Quiet by default:** beacons only where configured, never faster than every 10 min.

### Read the design notes locally

```bash
python3 -m venv .venv-docs && .venv-docs/bin/pip install mkdocs-material
.venv-docs/bin/mkdocs serve -a 0.0.0.0:8000
```

## First station

W4ERJ, Johnston SC (EM93): APRS on 144.390, a packet hamlet `W4ERJ-7` on 145.010, and HF packet on
20 m **Network 105** (14.105). See `docs/iteration1.md`.

## License

MIT. See [LICENSE](LICENSE). 73 de W4ERJ.
