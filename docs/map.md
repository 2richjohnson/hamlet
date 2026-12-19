# Network Map & Reporting (draft)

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

## Hosting W4ERJ.com (simplest to most self-hosted)

| Option | How | Cost / effort |
|---|---|---|
| **Static map + small serverless collector** | Map on GitHub Pages / Cloudflare Pages; collector as a Cloudflare Worker (+ D1/KV) | Free tier; least upkeep |
| **Small VPS** | `hamlet collect` (same Python codebase, FastAPI + SQLite) behind Caddy (HTTPS) | ~$5/month; full control |
| **From home** | The collector on a Pi, published with a Cloudflare Tunnel (no open ports) | Free; depends on home power/internet |

## Principles

- **Open format, many maps.** `report:map/1` is a published profile; W4ERJ.com is *one* collector. Anyone can run another, and hamlets can report to several.
- **Off-grid first.** No hamlet needs the website to work, and a hamlet without internet loses nothing but its dot on the map.
- **Security on the internet side only.** Node tokens / HTTPS protect the website from spoofed reports. Nothing on RF is encrypted. RF-relayed entries are marked *heard via* (unverified).

## Open questions

- [ ] Own W4ERJ.com already? Which hosting option?
- [ ] Also feed the map with non-hamlet nodes (BPQ nodes from their `MH`/beacons, Winlink RMS on 145.010) as a different marker type?
- [ ] Show the website's map inside each hamlet's console too (cached tiles for off-grid use)?
