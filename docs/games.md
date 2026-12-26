# Games: Link Hunt, Treasure Hunt, MUD (idea)

!!! note "Draft, ideas only (2026-12-26)"
    Nothing here is decided or built. Games stay an **add-on, not core** (see
    [Ideas: Games](ideas.md#games-an-add-on-not-core), where chess and the licence quiz are already noted).

**Ground rules for every game:**

- Turn-based and latency-tolerant. A lost or late message never breaks the game; the node remembers state and you
  can resend.
- Few, short commands. Anything that needs more than about four is off the air.
- Plain text, identified, no wagering or commercial prizes ([Part 97](part97.md)). Puzzle answers are words, not codes
  that hide meaning.
- The game sends people **to** existing systems (BBSes, nodes, chatters) and never replaces them
  ([Integration, Not Replacement](integration.md)).

---

## 1. Link Hunt (Rich's idea, the favourite so far)

A contest where HAMLET is the referee. A player connects to a HAMLET (for example over JS8) and asks for a hunt.
HAMLET hands out targets picked from stations it has **actually heard recently**: other HAMLETs, BBSes, nodes and
people chatting on various modes. The player goes and makes those links, and HAMLET awards points for the ones it
can confirm. A real person-to-person chat scores most.

It also solves a newcomer problem: "I've got JS8 or packet running, now who do I talk to?"

```mermaid
sequenceDiagram
    participant P as Player (K1ABC)
    participant H as HAMLET (W4ERJ)
    participant T as Target (W4XYZ)
    P->>H: HUNT
    H-->>P: 1) W4XYZ JS8 chat 2) K4ABC-4 BBS 3) any human in EM84
    P->>T: (QSO on the same JS8 passband)
    T-->>P: (chat, several exchanges)
    Note over H: hears both sides: human chat confirmed, +5
    P->>H: SCORE
    H-->>P: K1ABC 7 PTS (2 of 3), rank 3
```

### Commands
| Command | Reply |
|---|---|
| `HUNT` | 3–5 live targets (a new list, or your current one) |
| `SCORE` | Your points, what's left on your list, your rank |

That's all a player needs. The leaderboard is a page on the microsite.

### Points (draft)
| Link | Points |
|---|---|
| Connect to an automated node or BBS | 1 |
| Connect to another HAMLET | 2 |
| Real person-to-person chat | 5 |
| Bonus: a new grid for you | +1 |
| Bonus: a different mode from the one you joined on | +2 |
| Bonus: your first-ever contact with that op (rewards welcoming new hams) | +3 |

### Verification: HAMLET scores only what it can confirm
| Level | How | Reliability |
|---|---|---|
| A. HAMLET hears both sides | JS8: one 2.5 kHz passband carries many stations, so HAMLET decodes player **and** target | Best. Start here |
| B. The target is another HAMLET | It logs the connect and reports it to the referee HAMLET | Good, and works on any mode |
| C. A BBS, someone else's node, or another band | HAMLET can't see it. Self-report plus some confirmation, or don't score it | Weak. Later or never |

**"Real human chat"** = HAMLET heard at least 3 free-text exchanges each way between the pair, with no automatic
replies (`[auto]`, heartbeat, `SNR?`/`INFO?` answers) counted. Don't try to be cleverer than that. An optional
stronger check is for the other op to send `CONFIRM <call>`, but that adds a command for the target.

### Pitfalls
- **One radio watches one frequency.** Monitoring every mode needs several rigs or SDR slices, which adds complexity
  and fragility. Score only what the station already hears.
- **Consent.** Don't list random chatters without asking; a popular op could get swamped. Use an **opt-in target
  list** plus generic targets ("any human in EM84", "any BBS on 2 m").
- **Score gaming.** Two friends ping-ponging each other: cap points per station pair per day.
- **Part 97.** `HUNT`/`SCORE` replies answer a station that called, at JS8's well-under-500 Hz bandwidth, so
  §97.221(c) is satisfied outside the automatic sub-bands (same as the existing `reply`-only rule).

### Suggested first version
1. JS8 only, one frequency, verification level A only.
2. Targets: stations heard in the last ~2 h plus the opt-in list.
3. `HUNT`, `SCORE`, and a leaderboard page.
4. Next: HAMLET-to-HAMLET reporting (level B), which opens up cross-mode hunts.

---

## 2. Treasure Hunt

A hunt master writes a chain of clues. Each clue is a page on a **different station's microsite**.

- **The answer is the name of the next page.** If the answer is "ZEPP", you fetch page `ZEPP` from the next
  station. A wrong guess gets "page not found". There's no new protocol and no answer-checking code.
- **Clues can test radio skill:** "next clue is at the station in EM84, heard on 40 m after sunset", a Morse
  snippet, a Q-code riddle, a page served only in a time window or only on one mode.
- **Passport:** each page carries a stamp word. Send the list to the final station, which logs finishers. That
  page is the leaderboard.
- **Size:** works with 3–5 stations as a weekend event (e.g. W4ERJ, the .220 Pi, Greg's station).
- **Station offline = broken chain.** Fix with a mirror per clue or a "stuck? try W4ERJ" fallback.
- People will share answers. That's fine.
- **Effort:** very low. Mostly authoring pages, maybe a small hunt template tool.

---

## 3. MUD (text world)

You move through rooms, pick things up, and meet other players.

- **Speed sets the style.** VHF packet or VARA FM (seconds per reply): close to a real MUD, locally. HF (minutes per
  reply): a **slow MUD**, play-by-mail style, one move per turn, with the world advancing once a day.
- **Numbered menus, not verbs.** A classic MUD has dozens of commands. Instead, every reply ends with
  `1) north  2) open chest  3) talk to hermit` and you send `2`. Nothing to remember, and short on the air.
- **Distributed MUD (the HAMLET twist).** Each station hosts a room or region on its microsite. Walking north means
  connecting to another station, so the world map *is* the real radio network. The room in EM93 is reached by
  working EM93.
- **Keep the state local.** Don't keep one shared world in sync across stations; that's complex and fragile. Each
  room keeps only its own state ("chest already opened"), and the player carries an inventory as a token list (like
  the hunt passport). No global consistency, and that's acceptable.
- **Part 97.** An automatic responder on HF needs the automatic-control sub-bands or the §97.221(c) rule; VHF has no
  such limit.

---

## How they fit together
1. **Treasure hunt**: static pages, almost no code.
2. **Link hunt**: HAMLET as referee over what it already hears. Needs heard-station tracking and scoring.
3. **Distributed MUD**: hunt pages plus numbered menus plus per-room state.

## Open questions
- [ ] Which goes first: link hunt or treasure hunt?
- [ ] Link hunt: per-player rolling lists, or a weekly hunt where everyone gets the same targets?
- [ ] Opt-in target list: where does it live (a page on each HAMLET, or the referee's config)?
- [ ] Should BBS links (level C) ever score, and if so how are they confirmed?
- [ ] Leaderboard: on each HAMLET only, or rolled up on w4erj.com?
