# HAMLET for Emergency Communications (idea, not built)

The ham term is **emcomm** (emergency communications). The organised groups are:

| Group | What it is |
|---|---|
| **ARES** | ARRL's Amateur Radio Emergency Service, run county by county by an Emergency Coordinator (EC). It supports "served agencies": emergency management, Red Cross, hospitals |
| **RACES** | Radio Amateur Civil Emergency Service, activated by government (§97.407) |
| **AUXCOMM** | The federal/state training track for auxiliary communicators |
| **SKYWARN** | Weather spotting for the National Weather Service |
| **NTS** | The National Traffic System, which moves formal radiograms |

Can HAMLET be a *universal* emcomm platform? **As an integration layer, yes:** it adds connectivity between what emcomm groups already use, and replaces none of it (see [Integration, not replacement](integration.md)).

## Where HAMLET fits well

| Emcomm need | What HAMLET already has, or nearly has |
|---|---|
| **Getting the word out to anyone with any radio** | The microsite *is* a status board: shelters, road closures, net times and frequencies. An APRS handheld reads it as 67-character cards, packet as a menu, VARA as full pages |
| **Mixed equipment in the field** | Cross-mode messaging: a volunteer with only an HT and APRS sends a message that reaches an HF-connected hub. This is the core HAMLET idea, and real emcomm groups struggle with it |
| **Knowing who and what is available** | `MODES`, `WHERE`, the heard map and the network map add up to a resource map for an EOC: "which stations in the county are up, and on what" |
| **No internet, no power grid** | Off-grid by design: a Pi plus radio runs on a battery or solar. The internet is only an optional extra |
| **Running a net** | Check-ins arriving by any mode (APRS message, JS8 `@group`, packet), gathered in one list for net control |
| **Welfare ("I'm OK")** | A short `SAFE <note>` message stored at the hamlet and readable by any mode |

## What emcomm groups already use (join it, don't replace it)

| System | Used for | How HAMLET would tie in |
|---|---|---|
| **Winlink** (with ICS forms) | The standard for email-like traffic to served agencies | A gateway: hand mail to Winlink through **Pat** (a Winlink client with an API), never a competing system |
| **NBEMS**: fldigi + **flmsg** (forms) + flamp | Very common in ARES for forms over HF and VHF | The planned fldigi binding opens the door: read and send flmsg forms |
| **NTS radiograms** | Formal traffic | `msg:radiogram` is already a protocol profile. Hand off to NTS nets and stations |
| **JS8** | Weak-signal HF messaging | Already a HAMLET channel |
| **AREDN** (ham microwave mesh networks) | High-speed data inside a county | HAMLET could use AREDN as a fast link between hamlets |
| **Voice nets** | Still the backbone | HAMLET supports them (schedules, check-in lists). It doesn't replace them |

## Where it falls short today (pushback)

- **Trust takes time.** Emcomm tools must be dull, documented and drilled. HAMLET is version 0.2 from one developer. Present it as an **experimental add-on** until it has worked in drills: Field Day, ARRL's Simulated Emergency Test (October), county exercises.
- **Accountability.** Emcomm traffic needs message numbers, handling logs and proof of delivery. HAMLET's messaging is best-effort today. Formal traffic would need radiogram-style numbering, a station log, and receipts the sender can look up.
- **No privacy on RF.** Nothing can be encrypted (§97.113(a)(4)), so no medical or personal details. This is already a standard emcomm rule; HAMLET should warn about it on its forms.
- **Anyone can claim a callsign.** Plain-text callsigns can be spoofed. **Signing** messages would let receivers check who sent them. Signing is generally seen as allowed because the text stays readable. Meshtastic's licensed mode already signs. It needs a careful look before relying on it.
- **Who the messages are for.** Passing messages for the public or for agencies is third-party traffic (§97.115). Under automatic control it's allowed only for data emissions. Drills involving agency employees have their own §97.113 rules. Keep it simple: hams operate; HAMLET is a tool.
- **One radio, one mode.** A hub station during an emergency wants several radios. The Pi can run several channels; the hardware decides.

## What an "emcomm kit" might look like

1. **An emcomm preset:**
    - status-board pages (shelters, nets, frequencies), quick to edit from a phone;
    - a net check-in list;
    - the `SAFE` command.
2. **Forms:** ICS-213 (general message) and radiogram as structured messages. Each is also readable as plain text on small modes.
3. **Gateways:** Winlink via Pat, and NBEMS/flmsg via fldigi.
4. **An EOC view:** the map plus a list of stations and modes up now, from that county's hamlets.
5. **A go-kit image:** a ready-to-flash Pi SD card with the preset, which starts listen-only until it's configured.

## Before building any of this

**Ask the people who'd use it.** Talk to your county Emergency Coordinator and the South Carolina ARES section leadership. Ask:

- What do they use now?
- What breaks in drills?
- Would a cross-mode status board help them?

Their answers should decide what (if anything) gets built. Emcomm groups adopt tools that fill a gap they already feel, not ones that ask them to change.

## Open questions for Rich

1. Are you active with ARES or RACES locally, or would this be pitched to them cold?
2. First target: the **status board + cross-mode check-ins** (mostly what we have), or **forms/Winlink gateway** (what agencies ask for)?
