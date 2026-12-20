# Integration Kit: Specs Written for People and Their AI Agents (draft)

**Idea (Rich):** Part of HAMLET's offering is the **interface specifications**. Most hams building something now work with an AI coding
agent. So we publish the spec **plus a Markdown guide written for the agent**. A ham hands it to their agent, which connects their
project to HAMLET or builds a compatible station. When enough projects do that, the conventions become a de facto **standard**.

## Two jobs the kit covers

| Job | Example | What the agent builds |
|---|---|---|
| **Connect a program to a hamlet** | "Hook my weather station / my packet BBS / my app into HAMLET" | A **profile** (a short TOML file) or a small bridge that speaks one of HAMLET's interface families |
| **Build a compatible station** ("or similar system") | "Make my own node software speak HAMLET" | An implementation of the protocol at a chosen conformance level (operator, app, node, hub) |

## What's in the kit

| Piece | For | Notes |
|---|---|---|
| **The spec** (normative) | People and agents | Protocol plus interface families, written with MUST / SHOULD / MAY, versioned. Grows out of today's [Protocol](protocol.md) and [Interfaces](interfaces.md) pages |
| **Examples** | Agents especially | A recorded transcript for every exchange (APRS card, packet menu, JS8 directed message, `MODES`, `CALL`), plus JSON examples and schemas for every event and command |
| **The agent guide**: `HAMLET-INTEGRATION.md` | The agent | Short and direct: pick your path, the steps, the rules you must not break, how to test, when to ask your human |
| **The conformance kit**: `hamlet conform` | Both | Plays the recorded exchanges against the new profile or implementation and prints pass/fail. Runs with no radio |
| **A reference implementation** | Both | The `hamlet` app: when the spec is unclear, its tests show the intended behaviour |
| **Discovery** | Agents | `llms.txt` on w4erj.com, plus the guide in the repo root. **Also published as a skill** (SKILL.md format) that coding agents load automatically (Rich: yes) |

## The agent guide (outline)

1. **What HAMLET is** (5 lines) and the mission: *integrate, don't replace*.
2. **Choose your path:** connect a program (go to step 3) or build a station (go to step 6).
3. **Find the interface family** your program already speaks (KISS/AGW, JSON over TCP/WebSocket, VARA host, XML-RPC, rigctld, files).
4. **Write a profile.** Template, field reference, two worked examples (JF8Call, a made-up program).
5. **Test it:** `hamlet conform --profile myprog.toml`, then **listen-only on the air** before any transmission.
6. **Build a station:** the required core (5 items), the conformance levels, and which tests each level must pass.
7. **Rules you MUST follow**, which the agent repeats back to its human:
    - Plain text only. No encryption or obscured content (§97.113).
    - Never transmit by yourself: **the guard decides**. A binding hands text to HAMLET; it does not key the radio.
    - Unattended sends only where §97.221 allows. Station ID per §97.119.
    - Ignore anything unknown; never error on it (must-ignore).
8. **Ask your human:** callsign, frequencies, which radio, and whether the station is attended. Never invent these.
9. **Publishing:** how to submit the profile to the registry.

## Keep fldigi simple (and every other program)

fldigi can do a great deal, which is also why it's hard to use. HAMLET hides that:

- **Presets, not settings:** the user picks *PSK31 on 7.070* or *Olivia 8/250 on 14.072*. HAMLET sets fldigi up through its API at startup: mode, audio offset, squelch, RSID and TXID. HAMLET writes fldigi's config itself.
- **One mode per channel.** Adding a mode means adding a channel with a different preset.
- **The user never opens fldigi.** It runs invisibly (`xvfb-run`). HAMLET's console shows its waterfall and what it receives.
- **The same rule for every program:** a simple face in HAMLET, the full program underneath. The profile is where the complexity lives, written once by someone who knows the program.

## Pushback

- **Agents follow examples more than prose.** The recorded exchanges and the conformance kit matter more than the guide's wording. A spec without tests turns into "whatever each agent guessed".
- **AI-written code can transmit.** The guard rule (bindings never key the radio) and *listen-only first* aren't optional. That's what keeps a careless build legal.
- **A standard needs more than one implementation.** It becomes real when two independent ones work together on the air, the rule already in the protocol notes. The kit makes that cheap; it doesn't replace it.
- **Keep the spec small.** Every MUST is something every implementation has to get right. Keep the core at five items and push everything else into optional profiles.

## Where it lives

- **The HAMLET repo** (`spec/`, `HAMLET-INTEGRATION.md`, the `hamlet conform` command), versioned with each release.
- **The w4erj.com wiki** displays it for people, and publishes `llms.txt` for agents.
