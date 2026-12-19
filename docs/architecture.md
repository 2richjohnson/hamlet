# Architecture

Diagrams are [Mermaid](https://mermaid.js.org/) — plain text in the `.md` file, rendered in the browser.

## System overview (from spec)

```mermaid
flowchart TD
    subgraph T1["Home LAN"]
        Browser["Web browser<br/>(edit site, inbox, dial remote)"]
    end
    subgraph T2["Ubuntu host"]
        Engine["Microsite engine<br/>(FastAPI + SQLite)"]
        Arb["Rig arbiter<br/>(TX lock + Part 97 rules)"]
        APRS["Direwolf<br/>KISS :8001"]
        FL["fldigi<br/>XML-RPC :7362"]
        JS8["JS8Call<br/>TCP :2442"]
        FAST["Fast-data bridge"]
        CAT["rigctld :4532 / flrig :12345"]
        Engine --- APRS & FL & JS8 & FAST
        Engine --> Arb --> CAT
    end
    subgraph T3["RF"]
        Rig["FT-991A"]
        SDR["SDRplay (optional)<br/>behind T/R switch"]
    end
    Browser <-->|HTTP / WS| Engine
    CAT <-->|USB CAT| Rig
    APRS & FL & JS8 & FAST <-->|USB audio| Rig
    SDR -.->|virtual audio| APRS
```

## Content degradation

```mermaid
flowchart LR
    Node["site.yaml node"] --> Full["Fast data<br/>full Markdown + links"]
    Node --> Menu["PSK31 / JS8 / RTTY<br/>numbered menu"]
    Node --> Card["APRS<br/>≤67-char cards"]
    Node --> CW["CW<br/>DE CALL 1=NEWS K"]
```

## Caller session (sketch)

```mermaid
sequenceDiagram
    participant R as Remote ham (APRS)
    participant D as Direwolf
    participant E as Engine
    participant A as Arbiter
    R->>D: msg to N0CALL-10: "?"
    D->>E: KISS frame
    E->>E: lookup session(callsign) → root
    E->>A: request TX (2m, APRS)
    A-->>E: lock granted
    E->>D: card "1=News 2=WX 3=Msg"
    D->>R: APRS msg {ack id}
    R->>D: ack
    R->>D: "1"
    D->>E: frame
    E->>D: news card
```
