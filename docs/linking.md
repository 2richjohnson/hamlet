# Hamlet-to-Hamlet Links (draft, not built)

**Idea (Rich):** when two HAMLET nodes share a channel (say, both listening on the same PSK31 frequency), they announce themselves
with a short "sync" message and form a link. It isn't a connection, just a **recent** one: soft state that fades if they stop hearing each other.

## Prior art (same idea, proven)

- **NET/ROM nodes broadcasts:** packet nodes announce who they can reach every ~30 minutes, and neighbours build routing tables from them.
- **ALE sounding (HF):** stations send short soundings, and every listener keeps a link-quality table of who it heard and how well.
- **Routing "hello" protocols (OSPF, OLSR):** a link counts as *two-way* once you hear a neighbour say it hears *you*.

HAMLET borrows the simplest parts of all three.

## The HELLO

One short, readable line in whatever mode the channel uses:

```text
HAMLET HELLO W4ERJ EM93 M=PSK31,JS8,VARA500 H=K3HUB,N4XYZ Q=2 DE W4ERJ
```

| Field | Meaning |
|---|---|
| `HAMLET HELLO` | What this is, so a human copying it understands |
| `W4ERJ EM93` | Who, and a 4-character grid (never more precise) |
| `M=` | Modes and channels this node runs (the same answer as `MODES`) |
| `H=` | Hamlets I've **heard** recently, most recent first, at most 5 |
| `Q=` | Messages I'm holding for users of other hamlets (a hint to pull mail) |
| `DE W4ERJ` | Station ID |

Unknown fields are ignored (must-ignore), so it can grow later. On PSK31 it takes about 15 seconds.

## Link states (soft, nothing to tear down)

| State | When | Expires |
|---|---|---|
| **Heard** | I've heard their HELLO | After 3 missed intervals |
| **Linked** (two-way) | I've heard their HELLO, **and** my call was in their `H=` list | Same |
| **Gone** | Not heard for 3 intervals | Dropped from the table, kept in history |

There are no acks and no connections: two-way is proven by the `H=` lists. That's the "recent, not stateful" behaviour you described.

**Getting linked quickly:** when a node hears a *new* hamlet, it sends its own HELLO after a random 10–60 s (listening first that
the channel is clear). Within a minute or two both are Linked, with no need to wait for the next scheduled HELLO.

**Interval (decided):** every **30 minutes**, ± a few minutes of random jitter.

**Start-up probe: like TCP's SYN (decided).** When a node starts, or its radio arrives on a link frequency, it listens briefly,
then sends a **probe**, a HELLO that asks for answers:

```text
HAMLET HELLO? W4ERJ EM93 M=PSK31,JS8,VARA500 DE W4ERJ
```

| Step | Like TCP | What happens |
|---|---|---|
| 1. `HELLO?` | SYN | "I'm here, who else is?" |
| 2. `HELLO` with `H=W4ERJ` | SYN-ACK | Each hamlet that heard it answers after a random 10–60 s (listening first), listing the prober. The prober now knows the link works both ways |
| 3. `HELLO` with `H=` the answerers | ACK | About 90 s later the prober sends one ordinary HELLO naming everyone who answered. Now they all count it as Linked |

The links are up within a couple of minutes instead of half an hour. Then everyone goes back to the 30-minute rhythm.
Guardrails:

- at most one probe per channel every 10 minutes, so restarts or retuning don't spam (the last probe time is remembered across restarts);
- a node never answers the same prober twice in that window.

## What a link is good for

- **Neighbour table:** the "ask your neighbours" `WHERE` from Cross-Mode Calls only asks Linked hamlets.
- **"Heard lately" sharing:** a Linked neighbour can be asked for its recent stations, which answers most `WHERE` questions.
- **Message forwarding:** "W2ABC is near K3HUB, and K3HUB is Linked to me on PSK31" → forward the message there.
- **The network map:** links become lines between hamlets on w4erj.com, labelled with mode, band and how recently they were heard.
- **Link quality:** a running count of HELLOs heard out of HELLOs expected, plus the signal report fldigi or JS8 gives.

## Part 97: where HELLOs can go unattended (important)

A HELLO is unprompted, like a beacon. Answering another *node's* automatic message isn't a "reply to a station under local
control" either (§97.221(c)). So **node-to-node traffic without an operator present is only allowed where automatic control is**:

- **VHF/UHF** data;
- **inside the §97.221(b) HF segments**: 3.585–3.600, 7.100–7.105, 10.140–10.150, 14.095–14.0995, 14.1005–14.112 and so on. Net 105 at 14.105 is one.

The usual PSK31 frequencies (7.070, 14.070) are **outside** the segments. There, HELLOs only go out while an operator is at the
console, and the guard already enforces that. So HAMLET should have a **link frequency inside a segment** for each band where
hamlets meet. It needs choosing carefully, because Winlink and VARA gateways crowd 7.100–7.105.

## Same HELLO, every mode

| Mode | How the HELLO goes out |
|---|---|
| PSK31 / Olivia / RTTY | The line above, as typed text |
| JS8 | To the group **`@HAMLET`**: JS8 groups exist for exactly this |
| Packet (Net 105, VHF) | A UI frame to `HAMLET`, the way NET/ROM uses `NODES` |
| VARA | Not used: VARA is connect-only, so a hamlet heard on VARA is learned when it connects |
| APRS 144.390 | Not used: it isn't our channel. HAMLET stays an answer-only guest there |

## Pushback

- **One radio:** a node only hears HELLOs on the frequency it's tuned to. Links are per frequency. If hamlets hop around, a
  later idea is a shared **link schedule** (for example, the first 5 minutes of each hour on the link frequency), like ALE scanning plans.
- **Spoofing:** anyone can send a fake HELLO. That's harmless for display. Before *forwarding mail* based on links, consider
  signed HELLOs (the text stays readable, so it isn't encryption).
- **Keep it tiny:** HELLO is the only new message. Everything else (`WHERE`, `MODES`, `MSG`) already exists and rides on top.

## ALE: borrow the ideas now, maybe a binding later

**ALE** (Automatic Link Establishment, MIL-STD-188-141) is the military/government HF standard for exactly this problem.
Ham ALE is organised by HFLink.

| | |
|---|---|
| **Signal (2G ALE)** | 8-FSK, 125 baud, tones 750–2500 Hz: about 2 kHz wide. Golay error correction |
| **How it works** | Radios **scan** a channel list. Each one **sounds** (short "I'm here" bursts) on each channel now and then. Listeners keep an **LQA table** (link-quality scores per station and channel). To call, a radio picks the best channel from its table and runs a 3-way handshake. Once linked, operators use voice or data |
| **Short text** | AMD messages, about 90 characters |
| **Ham channels (HFLink HFN, USB)** | 3596, 5371.5, 7102, 10145.5, 14109, 18106, 21096, 24926, 28146 kHz. All sit inside the automatic-control segments |
| **Software** | PCALE (Windows, the classic ham program); **PC-ALE 2.0** (MIT licence, open-source rewrite, Linux/Pi, new, by AAM402/KY4OLB); LinuxALE (decode only, old); gr-ale (GNU Radio decoder) |
| **Activity** | Small. HFLink's log showed no reported calls between Dec 8 and Dec 20, 2026 |

**For HAMLET:**

- **Borrow now:** sounding (= HELLO), the link-quality table (= Heard/Linked plus quality), and channel plans and scanning (= the later link schedule).
- **Bind later, maybe:** an "ALE binding" through PC-ALE would let any ALE station call a hamlet by callsign and send `MODES` or `MSG` in an AMD message.
  That fits *integration, not replacement*. Hold off until PC-ALE proves out, though: the user base is small, the signal is
  2 kHz wide (segments only when unattended), and scanning needs the radio to itself, which conflicts with one radio
  serving JS8, VARA and fldigi.
- **Etiquette:** HFN channels belong to ALE. HAMLET HELLOs shouldn't go there in another mode.

## Open questions for Rich

1. ~~Interval~~: decided, 30 minutes plus a start-up probe.
2. Should HAMLET pick a default link frequency inside a segment on 40 m and 20 m (to be chosen carefully, away from Winlink/VARA gateways)?
3. Show Linked hamlets in the console now (a neighbour list on the dashboard), before any forwarding is built?
