# Cross-Mode Calls (draft, not built)

The idea: you're on CW (or RTTY, JS8 or APRS) and you send `CALL W2ABC` to W4ERJ's hamlet. HAMLET works out whether it can reach
W2ABC. Then it introduces you, relays the conversation, or tells you W2ABC isn't available and offers to take a message.
If it doesn't know where W2ABC is, it asks the hamlets it has links to.

This builds on what the protocol already has: `CALL`, `WHERE`, `HOME`, `GATEWAY` and the "introduce, then step out" rendezvous
([Protocol](protocol.md#people-first-rendezvous)). The new piece is a **live relay**, used only when an introduction can't work.

## The order HAMLET tries things

1. **Introduce.** "W2ABC is on APRS near you and says Y. Meet on 7.045 CW?" The two hams then work each other directly and the node steps out.
   This is the people-first default.
2. **Relay live, when that's practical.** Use it when the two of you share no mode or band that both can reach. HAMLET passes lines back and forth, labelled with who said what.
3. **Store and forward.** "No answer from W2ABC. Leave a message: MSG W2ABC <text>." This already works today, across modes.

## What the caller sees

```text
K1XYZ (CW)        : CALL W2ABC
W4ERJ hamlet      : W2ABC HEARD 12 MIN AGO ON APRS. ASKING, STBY
   (to W2ABC, APRS): K1XYZ ON CW WANTS TO CHAT VIA W4ERJ. Y/N/SKED
W2ABC (APRS)      : Y
W4ERJ hamlet      : W2ABC SAYS Y. GO AHEAD, YOU ARE RELAYED. END WITH 73
K1XYZ (CW)        : GM OM UR 579 HR IN CT BK
   (to W2ABC)     : K1XYZ: GM OM UR 579 HR IN CT
W2ABC (APRS)      : TNX FB SIGS HR SC 73
   (to K1XYZ, CW) : W2ABC: TNX FB SIGS HR SC 73 K
```

If W2ABC doesn't answer: `NO ANSWER FROM W2ABC (APRS, 2 TRIES). MSG W2ABC <TEXT> TO LEAVE ONE.`

If the node knows nothing about W2ABC: `W2ABC NOT HEARD HERE. ASKING NEARBY HAMLETS, ANSWER IN ~5 MIN, OR MSG W2ABC <TEXT>`.

## Is it reachable? What the node knows

| Answer | Based on | What HAMLET does |
|---|---|---|
| **Here now** | Heard in the last few minutes on a channel this node can transmit on, legally, now | Ask W2ABC: `Y/N/SKED` |
| **Around** | Heard in the last few hours, or a fresh `QRV` | Try once, then fall back to storing the message |
| **Lives elsewhere** | `HOME W2ABC` = another hamlet, or a neighbour's answer to `WHERE` | Introduce ("send to W2ABC@K3HUB"). Forward the message there; that hamlet delivers live when it hears W2ABC |
| **Unknown** | Nothing anywhere | Store the message; it's delivered if W2ABC turns up |

## When a live relay is practical

| Situation | Live relay? | Why |
|---|---|---|
| The two legs are on **different radios** (CW on the FT-991A, W2ABC on the VHF APRS radio) | Yes | Both legs can be up together |
| Both legs on **one HF radio**, different frequencies or modes | No: store and forward, or introduce | One radio can be in only one place at a time |
| Both legs on the **same channel** (both on Net 105) | Introduce instead | They can already hear each other; there's nothing to relay |
| A leg on **slow HF** (JS8) | Turn-based only | A line takes about a minute; make the handover explicit (`BK`, `K`) |
| W2ABC is at **another hamlet** | Not live: introduce and forward | Multi-hop HF links take minutes per turn. Live relay only over fast links (VHF packet) and only if both nodes support it |

## Part 97: what allows it

| Rule | What it means for a relay |
|---|---|
| **Third-party traffic (§97.115)** | Both ends are licensed hams, so a relay between them isn't third-party traffic. Never relay non-hams (for example unlicensed Meshtastic) onto amateur RF |
| **Automatic control (§97.221)** | The node's message *to* W2ABC isn't a reply to W2ABC, so on HF that leg needs the automatic-control segments, or you at the console. VHF/UHF is fine unattended. Answering the caller is a reply (≤500 Hz anywhere on HF) |
| **CW is not RTTY/data** | §97.221 covers RTTY and data only. A CW leg the node *sends* needs a control operator present, so CW relays are attended-only. Taking CW in (decoding) is fine. RTTY falls under §97.221 like data |
| **Station ID (§97.119)** | The node identifies on every leg it transmits on, and labels relayed text `W2ABC:`. An ID at least every 10 minutes in long relays (HAMLET uses 9, as on VARA) |
| **Plain text, logged** | Both legs go in the station log and show in the console Monitor |

## Asking other hamlets ("where is W2ABC?")

- **Ask your neighbours, not the whole network.** A `WHERE W2ABC` query goes only to hamlets this node already has a link to, with a hop limit of 2.
  Each query has an id, so a hamlet that sees it twice drops the copy.
- **Answers are small, stale-stamped facts:** `W2ABC HEARD 1855Z AT K3HUB VIA APRS`, or `HOME W2ABC = K3HUB`. They're cached for an hour.
  "Not known" is cached too, so the same question isn't asked again right away.
- **Mostly passive.** Hamlets that already forward mail to each other piggyback a short "heard lately" list on that session.
  Most `WHERE` questions get answered from this cache, with no extra transmissions.
- **Where it goes over the air:** between hamlets, on VHF packet or inside the HF automatic-control segments (Net 105 at 14.105 qualifies). Elsewhere on HF, only while attended.
- **Privacy:** answers are coarse (which hamlet, which mode, how long ago), never a position. A ham can set `UNLISTED` at their home hamlet.
- **Abuse limits:** a few `CALL` and `WHERE` requests per caller per hour. A probe to W2ABC isn't repeated if they said N, until they speak again.

## New verbs (all optional, so older nodes simply ignore them)

| Verb | Meaning |
|---|---|
| `CALL <call>` | Already in the protocol. Now it starts the flow above |
| `Y` / `N` / `SKED <time> <freq>` | W2ABC's answer to a probe |
| `73` or `B` | End the relay; either side can |
| `WHERE <call> [id] [hops]` | Node-to-node form of the existing `WHERE` |
| `CAPS ... relay/0` | "This node can do live relays" |
| `MODES` | "What are you running?" The reply lists each channel and marks the one the radio is on now, e.g. `W4ERJ: APRS 144.390 · PKT 14.105 · JS8 7.078 · VARA 7.105 (on now)`. It's the same data that goes in the map report. On APRS it's sent as one or two cards |

## Decisions and pushback (2026-12-20)

| Question | Answer |
|---|---|
| Introduce first or relay first | **Introduce first.** Relay only when the two hams share no mode or band |
| Who may start a relay | **Anyone**: no sign-up, the same as everything else in HAMLET |
| One relay at a time | **Yes**, with a 20-minute limit (Rich) |
| Keyboard modes (RTTY, PSK, Olivia, FSQ, CW...) | **fldigi through its XML-RPC API** (port 7362). One integration covers every fldigi mode, including its CW decoder. fldigi needs a display, so it runs under `xvfb-run`; that's the method fldigi's own manual documents. This replaces the earlier minimodem idea |

**Low risk:**

- `CALL` with a reachability check;
- introduce or store and forward;
- `WHERE` answered from what this node has already heard.

It reuses the heard list, the guard and the mailbox, and adds one short exchange.

**Medium risk:**

- live relay, only between channels on **different radios**, with the time limit and one relay at a time;
- an fldigi channel: one fldigi mode per channel, starting with PSK31 and Olivia; RTTY comes with it.

**High risk, build only once there are real users:**

- **CW in:** machine copy of hand-sent CW on a noisy band is unreliable.
- **CW out unattended:** not allowed anyway (§97.221 covers RTTY and data, not CW).
- **Multi-hop live relays.**
- **Network-wide `WHERE` queries:** start with the passive "heard lately" lists that ride on sessions the hamlets already have.

Suggested order: (1) `CALL` + check + introduce/store, (2) neighbour `WHERE` from those passive lists, (3) live relay across radios, (4) the fldigi channel (PSK31, Olivia, RTTY), (5) CW, via fldigi's decoder.

## fldigi modes worth offering

| Mode | Width | Why |
|---|---|---|
| **PSK31** | about 60 Hz | The most-used fldigi keyboard mode, and quick to type with. Weak in deep fading |
| **Olivia 8/250 or 16/500** | 250 or 500 Hz | Very robust and slow. Used for HF nets. Within the ≤500 Hz reply limit |
| **FSQ** | about 300 Hz | Built for messaging: directed calls, queries, relay. Closest in spirit to JS8 and HAMLET; a smaller user base |
| **RTTY 45** | about 250 Hz shift | The largest legacy user base |
| **THOR / MT63** | THOR narrow; MT63-2K too wide | Popular with ARES/emcomm. MT63-2K is attended-only outside the segments |

fldigi's **RSID** can recognise which mode a caller is using. A later option is to listen with RSID on and answer in whatever mode the caller used. That's more complex, so it isn't the first step.
