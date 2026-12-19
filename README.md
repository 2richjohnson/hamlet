# HAMLET

**Every station is a hamlet.** An open, any-mode protocol for amateur radio: each station runs a small
microsite (a modern packet BBS) with a notice board, a post office and a place to meet. Other hams visit by whatever
mode they have (APRS, packet, HF packet, JS8, CW…). No internet required.

> **Status: early design + first build (iteration 1).** Nothing is released yet.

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
| `hamlet/` | The reference implementation *(coming: iteration 1, M0)* |

### Read the notes locally

```bash
python3 -m venv .venv-docs && .venv-docs/bin/pip install mkdocs-material
.venv-docs/bin/mkdocs serve -a 0.0.0.0:8000
```

## First station

W4ERJ, Johnston SC (EM93): APRS on 144.390, a packet hamlet `W4ERJ-7` on 145.010, and HF packet on
20 m **Network 105** (14.105). See `docs/iteration1.md`.

## License

MIT. See [LICENSE](LICENSE). 73 de W4ERJ.
