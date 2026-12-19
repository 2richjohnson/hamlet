# Long-Haul Relay: HF backbone + local VHF delivery (idea)

!!! note "Noodling"
    Big-picture idea, not a stage yet.

<object data="../assets/diagrams/longhaul.svg" type="image/svg+xml" class="rf-diagram" style="aspect-ratio:1200/740"></object>

## The gap

Reaching a specific ham **~470 miles away** (Johnston SC → Pittsburgh) over radio only, with no internet,
when that person only has a 2m/70cm radio. Today's choices each cover part of it:

| Existing | Covers | Missing |
|---|---|---|
| **JS8Call** relay (`>` relay, store-and-forward inbox) | HF long haul, keyboard-to-keyboard, lots of users | Both ends need HF + JS8; slow; no VHF last mile |
| **FSQ** relay | HF/NVIS keyboard relay | Same; small user base |
| **Winlink radio-only / Hybrid** (RMS Relay) | HF + VHF, store-and-forward, no internet | Email-only, gateway-centric, VARA-dependent, heavy setup |
| **APRS / packet** | Local VHF delivery, everyone has it | No long haul |
| **NTS / NBEMS radiograms** | Long haul via nets | Human operators at each hop |

**What's missing:** an automatic, open, unencrypted **hub-to-hub HF backbone** whose hubs also deliver to
**ordinary local APRS/packet users** at each end.

## The concept

```mermaid
flowchart LR
    subgraph SC["Johnston SC (EM93)"]
        Me["Me<br/>browser / APRS HT"] -->|"VHF/UHF<br/>APRS or packet"| HubA["Hub A<br/>(our app)"]
    end
    HubA <==>|"HF long haul ~750 km<br/>Mercury (bulk) or JS8 (short msgs)<br/>store-and-forward"| HubB
    subgraph PA["Pittsburgh (FN00)"]
        HubB["Hub B<br/>(someone running our app)"] -->|"VHF/UHF<br/>APRS msg / packet"| Them["W3ABC<br/>any APRS radio"]
    end
```

**Example:** I send `MSG W3ABC@PGH Are you OK after the storm?`. Hub A queues it and forwards it over HF to the Pittsburgh hub when the path is open.
Hub B **waits until it hears W3ABC on its local APRS channel**, then delivers it as an APRS message.
W3ABC replies `R` or `MSG ...`, and the reply rides back the same way.

### Design points

- **Store-and-forward, not a live circuit.** HF paths open and close, so every hub queues and retries.
  That's how JS8 and Winlink survive; a live "browse Pittsburgh's site" session is a bonus when the path is good.
- **Two HF transports:**
    - **JS8Call** (API on TCP :2442): very robust and slow; ideal for short messages, and **there's an existing user base**. A Pittsburgh JS8 operator could take part before running our app.
    - **Mercury**: fast ARQ for bulk, pages, files, and batched forwarding between hubs.
- **Local delivery** uses what we already planned: APRS message (+ ack) on the hub's local frequency, or a packet/app session.
- **Addressing:** `CALL@HUB` to start (like Winlink/JS8 relay). Later: hubs swap "heard locally" lists over HF so `W3ABC` alone can be routed.
- **Delivery receipts** back to the sender: `queued at A → forwarded to B → delivered to W3ABC`.

### Hardware reality: a hub needs two receivers

The **FT-991A is single-receive**: it can't sit on 40m and 145.030 at once.

| Option | Notes |
|---|---|
| FT-991A on HF + a **second cheap 2m radio** (mobile or HT + Digirig/AIOC) on the Pi | Cleanest; HF and VHF both always listening |
| FT-991A time-shared (scheduled HF windows, VHF otherwise) | One radio, but deaf on one side at a time |
| SDRplay for monitoring + FT-991A TX (from the original spec) | Wideband RX; complex T/R switching |

### Propagation for ~750 km

That's just beyond comfortable NVIS and short for 20m. Likely **40m daytime / 80m evening**, and **30m** (data-only, very good for this).
Real scheduling would pick bands by time of day; the app could learn from successful contacts.

### Part 97 (my reading, verify)

- **Hub ↔ hub automatic forwarding on HF** = both ends under automatic control, so it must use the **§97.221(b) automatic-control
  sub-bands** (where Winlink RMS stations live, e.g. 80m 3.585–3.600, 40m 7.100–7.105, 30m 10.140–10.150, 20m 14.095–14.0995 / 14.1005–14.112 MHz).
  These are narrow and shared, so be a good neighbour (busy detection, short sessions).
- **Outside those sub-bands**, a hub may auto-respond only to a **locally controlled** station and only at **≤500 Hz**.
  Mercury's **BW500** ladder and JS8 both fit that.
- Every forwarded message is **third-party traffic**: fine within the US, restricted for many countries. No business content.
- No encryption anywhere. Mercury's optional encryption must stay off.
- ID: callsigns are in every transmission; hubs also ID by schedule.

## Open questions

- [ ] Is anyone in the Pittsburgh area interested in running a hub? (JS8 groups and Mercury users are natural places to ask.)
- [ ] JS8Call first (existing users) or Mercury first (speed)?
- [ ] Second radio for the hub: which cheap 2m rig + interface on the Pi?
- [ ] Message format: borrow the radiogram / ICS-213 shape for emergencies?
- [ ] How do hubs discover each other: scheduled HF beacons, published directory?

*Location note: Johnston SC is grid **EM93** (the spec's `EM94` was a placeholder). Pittsburgh is **FN00**. Great-circle distance is ~752 km / 467 mi.*
