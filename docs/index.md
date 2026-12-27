# HAMLET: Design Notes

A scratchpad for noodling on an **unencrypted, Part 97–compliant amateur radio "micro-web"**:
one canonical content tree served to whoever calls in, degraded to fit their mode —
full hypertext on fast data, numbered menus on PSK31/JS8, 67-char cards on APRS, prosign prompts on CW.

!!! abstract "Mission (Rich, 2026-12-20)"
    **HAMLET is an integration protocol, not a competitor.** It adds connectivity *between* the systems hams already use
    (APRS, packet BBSes, Winlink, JS8, VARA, fldigi/NBEMS, mesh networks) across modes, without replacing any of them.
    The HAMLET app is **one reference platform** that speaks the protocol. Others can speak it too, with or without our software.
    See [Integration, not replacement](integration.md).

!!! info "Status"
    **Released 0.3.0** (PyPI and a Windows installer). The design notes continue here. Nothing is decided until it lands in [Decisions](#decisions).

## Pages

| Page | What's there |
|---|---|
| [HAMLET Protocol (draft)](protocol.md) | Every station is a hamlet: microsite (modern BBS) + post office + square. Principles, levels, envelope, bindings |
| [Starter Kit v0 (draft)](starter.md) | Simplest first download: APRS over KISS, Python, any radio |
| [Website Mockup](website.md) | Public-facing HAMLET site mockup introducing W4ERJ |
| [Iteration 1 Build Plan](iteration1.md) | W4ERJ's first hamlet: APRS + packet on Pi A, JS8 + CW on Pi B, milestones M0–M5 |
| [Sysop Console (draft)](console.md) | Browser UI on the Pi: dashboard, unified inbox, DMs per band, sysop chat, connect-out terminal, site editor |
| [Visual Overview](visual.md) | Illustrated, clickable station and caller diagrams |
| [Stage 1 (draft)](stage1.md) | APRS → packet → XARA plan, frequency, Pi setup |
| [Microsite Client (draft)](client.md) | Downloadable app: modem ↔ browser, on-air protocol sketch |
| [Long-Haul Relay (idea)](longhaul.md) | HF hub-to-hub backbone + local APRS/packet delivery |
| [Pluggable Node & Ham DNS (idea)](pluggable.md) | Any-mode plug-ins, try-live-then-store delivery, presence directory |
| [Games: Link Hunt, Treasure Hunt, MUD (idea)](games.md) | Link hunt with HAMLET as referee, treasure hunt across microsites, distributed MUD |
| [Ideas & Open Questions](ideas.md) | Raw thinking, questions to resolve, things to try |
| [Architecture](architecture.md) | Diagrams (Mermaid — edit as text) |
| [Part 97 Compliance](part97.md) | Regulatory constraints that shape the design |
| [Station: Tilt-Up Mast, Wood, Pipe or Aluminum (draft)](mast.md) | One-person tilt-up: 32 ft laminated 2x4, 30 ft chain-link rail, or a 4 in aluminum tube with a 3 in top hoisted to 47 ft |
| [Notes Log](log.md) | Dated running notes |
| [Original Spec](spec.md) | The starting spec, kept verbatim for reference |

## Decisions

| # | Date | Decision | Why |
|---|---|---|---|
| 1 | 2026-12-18 | Station runs on a Raspberry Pi 4 (Raspberry Pi OS Lite 64-bit), not DigiPi | Clean, predictable install |
| 2 | 2026-12-18 | Not LinBPQ; build our own client/server app with a browser UI | LinBPQ too clunky; downloadable app grows a network |
| 3 | 2026-12-18 | Protocol and project name: **HAMLET**. Every station's microsite is its hamlet (a modern BBS) | Memorable, has HAM in it, the village metaphor covers site + mail + meeting |
| 4 | 2026-12-18 | Protocol first: conventions any software can implement; our app is one reference implementation | Bruninga/APRS lesson; inclusive |
| 5 | 2026-12-18 | Thin waist: minimal required core; everything else is a swappable, versioned profile with `x-CALL-` experiments | Room for experimentation; better ideas replace old ones without disruption |

## How to edit

Files live in `~/rf-microsite/docs/` on this host. Edit any `.md` file and the page reloads
in your browser automatically. Or just tell Hermes "add a note: …".
