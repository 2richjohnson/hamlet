# About HAMLET (evolving)

*Rich's and the assistant's current thinking, 2026-12-22. This is still evolving: expect it to change.*

## What it is, in one line

> **HAMLET makes your station reachable on every digital mode at once, shows who's around and where, and gets messages
> to you or onward, using the systems hams already run.**

It isn't mainly a mail system, and it isn't mainly a chat system. It's **reachability and awareness across modes**: your
station's front door, open on every mode at once, with you at the controls. Mail and chat are things people do once
they've come through the door.

## What it does that nothing else does

| | What | Why it matters |
|---|---|---|
| **One front door** | APRS, VHF packet, JS8, PSK31 and VARA visitors all reach the same station: the same microsite pages, the same mailbox, the same way to page you | Every other system stays inside one mode: a packet BBS, JS8's inbox, a VarAC mailbox, APRS messaging. HAMLET sits where they meet |
| **Presence** | HELLO, Recently heard, `WHERE`, QRV notes, the network map | "Is W2ABC around, and which mode can I reach him on right now?" Winlink can't answer that: it only knows mailboxes |
| **Reaching you, not just your station** | Paging, chat, phone notifications, the missed-call assistant, Winlink as the last hop for your own mail | A visitor on JS8 can actually get your attention |
| **A multi-mode station that's easy and legal** | One console for Direwolf, JS8, fldigi, VARA and rig control; the guard makes unattended operation follow Part 97 | Useful to one ham even if no other hamlet exists |

## Where real time and mail fit

- **Real time is where HAMLET is strongest.** It knows who it's hearing, on which mode, this minute, so it can page,
  introduce, connect and chat.
- **Mail is the fallback** when the person isn't around: the hamlet holds it, nudges him when he turns up on any mode,
  or hands it to Winlink for the long haul.
- **HAMLET doesn't need to become a mail network.** Winlink already is one: gateways pass mail to its central servers
  (CMS), and people collect it from any gateway. Real node-to-node store-and-forward would mean rebuilding Winlink or a
  BBS network: high complexity, fragile on HF, and against the "connect, don't replace" rule
  ([Integration, Not Replacement](integration.md)).

## Honest limits

- **Much of the value grows with the number of hamlets.** One hamlet alone gives the console, the front door and the
  guard. Discovery, "mail for" notices and the map pay off once others (Greg first) are on the air.
- **Real-time relaying between modes** (JS8 in, APRS out) runs into the HF automatic-control rules. It fits as an
  **attended cross-mode patch**, like an old phone patch: the sysop at the console while HAMLET bridges two stations.
  Designed in [Cross-Mode Calls](crossmode.md); not built.

## A practical case: W4A wants W4C, and W4B is a hamlet

W4A is on JS8. He wants W4C but doesn't know where W4C is. He knows W4B runs a hamlet.

**The rule to remember: talk to the hamlet, say who, say what.**

| W4A wants to… | He sends, to W4B | Status |
|---|---|---|
| see what the hamlet can do | `?` | built: the command list, on every mode |
| find W4C | `WHERE W4C` | built: last heard where and when, plus his QRV note |
| leave W4C a message | `MSG W4C meet 40m 2100Z` | built: stored, then W4C is told when the hamlet next hears him |
| reach W4C now | `CALL W4C` | designed ([Cross-Mode Calls](crossmode.md)), **not built** |
| read his own mail | `R` | built |
| finish | `73` | built |

On JS8 that means picking W4B as the destination in JS8Call and typing the words, so on the air it reads
`W4A: W4B MSG W4C MEET 40M 2100Z`. JS8Call's own store-and-forward form, `W4B MSG TO:W4C …`, works too (built), so
JS8 regulars don't have to learn anything new.

### Why so few words

Packet's problem is that hardly anyone remembers the commands, so people end up searching the web to use it. HAMLET's
answer:

- **The same handful of words on every mode:** `?`, `WHERE`, `MSG`, `CALL`, `R`, `73`. APRS, packet, JS8, PSK31:
  the words don't change, only how you reach the hamlet.
- **`?` always works**, and a half-typed command answers with its own form (`MSG` alone replies `MSG <call> <text>`).
- **Each mode's own habits are accepted too** (JS8Call's `MSG TO:`). A possible next one is JS8's relay form
  `W4B>W4C`, read as `MSG W4C` (idea, not built).

## Practical next steps (in order, all small)

1. **"Mail for" in HELLO:** each hamlet's HELLO names the calls it holds mail for, so any hamlet that hears W4C can tell
   him. The message stays where it was left (already on the list, item 13).
2. **`WHERE` across hamlets:** answer from what peer hamlets report, not only from this one ([Cross-Mode Calls](crossmode.md#asking-other-hamlets-where-is-w2abc)).
3. **Winlink for anyone** as the long-haul route, for hams known to use Winlink.
4. **`CALL`:** introduce first; relay live only when attended or legal.
5. **Later idea:** Winlink peer-to-peer through Pat for hamlet-to-hamlet mail with no internet, using a protocol that
   already exists.
