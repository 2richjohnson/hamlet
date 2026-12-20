# Network Map & Reporting (draft)

!!! success "Built 2026-12-19: the local heard map"
    The console's **Heard map** tab does the section below today (APRS positions incl. Mic-E/compressed, NET/ROM `NODES`, beacon text, direct vs via).
    The W4ERJ.com upload is still a design.

!!! note "Draft, 2026-12-19"
    An **optional** internet view of the HAMLET network, e.g. at W4ERJ.com: a map of hamlets, their frequencies,
    and who is live in each one's delivery area. RF stays the network; the website is a window onto it.

## How it works

```mermaid
flowchart LR
    subgraph RF["On the air (no internet needed)"]
        A["Hamlet A<br/>(has internet)"]
        B["Hamlet B<br/>(RF only)"]
        B -- "beacons / DIR records" --> A
    end
    A -- "HTTPS report every 10 min<br/>(own + 'heard via' B)" --> C["Collector<br/>W4ERJ.com/api"]
    C --> D[("SQLite /<br/>JSON feed")]
    D --> M["Map page<br/>Leaflet + OpenStreetMap"]
    D --> F["Public feed<br/>map.json"]
    F -.-> O["Anyone else's map / app"]
```

1. **Each hamlet sends a report** every ~10 minutes (and on change) if it has internet: a small JSON document, signed with its node token.
2. **RF-only hamlets still appear:** an internet-connected hamlet that hears their beacons/`DIR` records uploads them as *heard via* (like an APRS iGate).
3. **The collector** stores the latest report per node, expires stale data, and publishes `map.json`.
4. **The map page** is static HTML + Leaflet + OpenStreetMap tiles reading `map.json`: node markers, coverage shading, live stations, click for details.

## What a report contains

```json
{
  "profile": "report:map/1",
  "node": "W4ERJ-7", "grid": "EM93", "lat": null, "lon": null, "sysop": "W4ERJ",
  "channels": [
    {"mode": "APRS", "freq": "144.390", "call": "W4ERJ-10"},
    {"mode": "AX.25 1200", "freq": "145.010", "call": "W4ERJ-7"},
    {"mode": "AX.25 300", "freq": "14.105 LSB", "call": "W4ERJ-7", "net": "Network 105"}
  ],
  "services": ["site", "mail", "chat"],
  "area": {"radius_km": 30, "source": "heard"},
  "live": [
    {"call": "K4ABC-9", "via": "APRS", "last": "2026-12-19T19:02Z", "grid": "EM93ln"},
    {"call": "N4PKT", "via": "145.010", "last": "2026-12-19T18:55Z"}
  ],
  "qrv": [{"call": "W4ERJ", "text": "CW 7.045 til 2100Z"}],
  "sent": "2026-12-19T19:05Z"
}
```

- **"Live"** = heard within a window (e.g. 60 min APRS, 2 h packet/HF), from the hamlet's HEARD cache.
- **Delivery area:** drawn from the positions of stations actually heard (APRS positions), or a sysop-set radius until there's data.
- **Only on-air public facts:** calls, times, frequencies, grids. **Never message contents.** Opt-out by sending `NOMAP` to a hamlet.

## What my node hears: the "heard map" *(draft)*

The same map works **locally in the sysop console** (no website needed). The W4ERJ.com report is just this data uploaded.
Everything comes from passively decoding each channel: APRS 144.390, packet 145.010, and Net 105 on 14.105.

### Direct vs reachable

Every AX.25 frame carries its path. If no digipeater has marked it used (`*`), **I heard it direct**. Otherwise the last used hop is who relayed it.

- **Direct** stations: a solid line from my node.
- **Via a digi/node:** drawn hanging off that digi (e.g. stations heard through the 8-mile digi). That is exactly "reachable by APRS with `WIDE2-1`".
- **Known only from a node table** (NET/ROM `NODES` broadcasts list each node's neighbours): dashed, shown only if "direct only" is off.

### What kind of station is it?

| Marker | Recognised from |
|---|---|
| APRS station (home / mobile / WX) | APRS position or status packets, symbol |
| APRS digi / iGate | Digi or iGate symbol, or seen marking paths with `*` |
| Packet node (NET/ROM, BPQ, JNOS…) | `NODES` broadcasts (PID 0xCF), `ID` frames, `-7` convention, alias |
| BBS / PBBS | Beacon text, `-1` convention (Net 105) |
| Winlink RMS / gateway | Beacon text (e.g. "Winlink", "RMS"), `-10` |
| HAMLET | `HAMLET` in beacons / APRS status, or `CAPS` |
| Net 105 station | Heard on the 14.105 channel; `Network 105: CALL-7/N GRID` beacons |
| Packet user | Seen in connected sessions, unknown type |

### Where to put it on the map (best source wins)

1. APRS position (incl. compressed and Mic-E, which most HTs and mobiles send)
2. A location the sysop entered for a known node (grid or lat,lon, from the console)
3. A Maidenhead grid in a beacon (Net 105 beacons include one)
4. The same base call's APRS position (e.g. W4XYZ-9 places W4XYZ-7, flagged as approximate)
5. Otherwise listed in an **"unplaced"** table beside the map

### Up / live

- **Live station:** heard in the last 60 min (APRS) or 2 h (packet / HF). Selectable 1 h / 6 h / 24 h.
- **Node up:** heard within about 2× its usual beacon interval; then it greys out, then drops off.

### Layers

APRS · 145.010 packet · Net 105 (HF, mostly hundreds of miles away, so its own layer) · direct only · node links (from `NODES` tables).

## One map, two views (in the app) *(draft)*

The console's map has a toggle, so the app and W4ERJ.com show the same thing:

| View | Shows | Source |
|---|---|---|
| **My radios** | Only what this station's radios actually decode: direct vs via, live vs stale | Local heard map (built) |
| **Network** | Every reporting hamlet, its frequencies, modes and delivery area, plus the stations live in each area | The W4ERJ.com feed (`map.json`) when online; directory records swapped over RF when not; last copy cached |
| **Both** | Network view with *my radios* highlighted: solid = I hear it, hollow = known from the network | Both |

- **Offline still works:** the network layer falls back to the last cached feed plus whatever HUB/DIR records came in over the air, marked with their age.
- **Useful for routing:** "who can reach W3GRJ?" becomes visible: his last-heard hamlet, or the hamlets covering FN01, and which of them *my* radios can reach.

## Hosting W4ERJ.com (simplest to most self-hosted)

| Option | How | Cost / effort |
|---|---|---|
| **Bluehost (shared hosting)** | The site as plain HTML/JS (the mockup, with a Leaflet map) plus a ~100-line PHP collector that saves reports to MySQL and serves `map.json`. Upload through cPanel; no WordPress needed | Whatever the plan costs. Fine at hamlet scale. It can't run the Python collector as a long-running program |
| **Static map + small serverless collector** | Map on GitHub Pages / Cloudflare Pages; collector as a Cloudflare Worker (+ D1/KV) | Free tier; least upkeep |
| **Small VPS** | `hamlet collect` (same Python codebase, FastAPI + SQLite) behind Caddy (HTTPS) | ~$5/month; full control |
| **From home** | The collector on a Pi, published with a Cloudflare Tunnel (no open ports) | Free; depends on home power/internet |

## Principles

- **Open format, many maps.** `report:map/1` is a published profile; W4ERJ.com is *one* collector. Anyone can run another, and hamlets can report to several.
- **Off-grid first.** No hamlet needs the website to work, and a hamlet without internet loses nothing but its dot on the map.
- **Security on the internet side only.** Node tokens / HTTPS protect the website from spoofed reports. Nothing on RF is encrypted. RF-relayed entries are marked *heard via* (unverified).

## Open questions

- [ ] Own W4ERJ.com already? Which hosting option? (Rich is leaning towards Bluehost: OK, with a PHP collector)
- [x] Show non-hamlet nodes too (BPQ/NET/ROM nodes, BBSes, Winlink RMS, digis, Net 105 stations), as their own marker types.
- [ ] Show the website's map inside each hamlet's console too (cached tiles for off-grid use)?
