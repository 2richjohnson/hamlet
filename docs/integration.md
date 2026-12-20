# Integration, Not Replacement (draft)

**Goal (Rich):** HAMLET doesn't supplant systems that work. It offers *additional connectivity* between them. It's an
**integration protocol**, and the HAMLET app is **one platform** built on it.

## Two halves

| | What it is | Who it's for |
|---|---|---|
| **The protocol** | Plain-text conventions any station can follow: callsign addressing, `?`/`MSG`/`R`/`WHERE`/`MODES`/`CALL`, `CAPS`, must-ignore, the Part 97 rules. Published, versioned profiles | Anyone: other software authors, BBS sysops, a ham typing by hand |
| **The platform** | The `hamlet` app: microsite, mailbox, guard, console, plus *bindings* to existing programs | Hams who want a ready-made hamlet |

A BBS, a Winlink gateway or someone else's app can join the network by **speaking the protocol**, without running our software.
The platform just makes that easy.

## "Plug and play" without the agent adapting things

The aim is for a new program to need **a profile file, not a code change**, written by anyone who knows that program.
That's principle #17 ("tie together through configuration rather than code changes"), and it's already how JS8Call and JF8Call plug in.

| Layer | Stays fixed (code, rarely changes) | Varies (data: a profile file per program) |
|---|---|---|
| **Interface families** | Frame link (KISS/AGW), message link (JSON over TCP/WebSocket), session link (VARA host), radio (rigctld), audio (ALSA). Planned: XML-RPC (fldigi), file/form exchange (flmsg, Winlink forms) | Which program, which port, the field names, the command templates |
| **Message formats** | Normalised events (`directed`, `spot`, `tx_done`, `error`) | How each program spells them (`when` rules on JSON paths) |
| **Protocol** | The thin waist (5 required things) | Profiles: `page:*`, `msg:*`, `dir:*`, `bind:*`, `x-CALL-*` experiments |

How a newcomer plugs in:

1. **Pick the family** their program already speaks.
2. **Write a profile** (a short TOML file) mapping the program's messages to HAMLET's events.
3. **Run the conformance kit**, a set of recorded test exchanges, to prove the profile works, *before* it goes on the air.
4. **Publish it** in the open registry. It's then built into the next release, or shared as a file.

Neither the agent nor the HAMLET maintainer is needed for steps 1–4.

## Pushback: limits to plug-and-play

- **Programs with no interface can't be plugged in.** VarAC and Winlink Express are Windows desktop programs with no API. HAMLET can work *alongside* them (on the same frequency, speaking the protocol), but it can't drive them.
- **A new family needs code, once.** fldigi's XML-RPC is a new family. After that, every fldigi-like program is just a profile.
- **Profiles need testing on the air.** The conformance kit catches mapping mistakes, not RF problems. Hence "two independent implementations working together on the air" before a profile is called common.
- **Don't bolt on everything.** Every binding is something that can break. Add one only when a real group asks for it.

## What this changes in practice

- **Website and wording:** "connects what you already use" ahead of "a new system". The cross-mode diagram already says this.
- **Gateways come before features:** Winlink (via Pat), NBEMS/flmsg (via fldigi), NTS radiograms, BBS forwarding, AREDN as a transport. Each is a binding or profile, not a parallel network.
- **The registry and conformance kit become first-class deliverables**, alongside the app. Together with an agent-ready guide they form the [Integration Kit](integration-kit.md).
