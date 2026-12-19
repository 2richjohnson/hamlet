# Mode-Agnostic Amateur Radio Microsite Architecture & Implementation Spec

*Prepared for Claude Code, Hermes Agent, and Antigravity CLI (`agy`) — December 18, 2026*

## 1. Project Overview & Regulatory Constraints
This document serves as the complete architectural specification and conversation record for building an **FCC Part 97–compliant, unencrypted amateur radio "microsite" system** on Ubuntu.

### Core Objectives
1. **Unencrypted RF Micro-Web (Part 97 Compliant):** Replicate the hypertext browsing, menu navigation, and direct messaging experience of Reticulum / Nomad Network without encryption, ensuring 100% compliance with FCC Part 97 on amateur HF, VHF (2m), and UHF (70cm / 440 MHz) bands.
2. **Omnichannel / Mode-Agnostic Content Engine:** Host a single canonical content tree (`site.yaml` / Markdown) that automatically degrades gracefully to fit any caller's RF mode:
   * **Fast Data (Mercury, XARA, VARA FM, 9600-baud AX.25):** Full interactive hypertext micro-web pages, forms, and small file transfers.
   * **Keyboard / Chat Modes (PSK31, JS8Call, RTTY, Olivia):** Interactive numbered text menus (`1=News, 2=Weather, 3=Leave Msg`).
   * **APRS (2m / 70cm / LoRa):** Directed APRS messages returning chunked, ACK-verified `<= 67`-character micro-cards.
   * **CW (Morse Code):** Ultra-condensed prosign prompts (`DE <CALL> 1=NEWS 2=MAIL K`) with short 10–15 word responses.
3. **Home LAN Browser UI:** Provide a responsive web interface accessible from any phone, tablet, or PC on the local LAN to edit local microsite content, read incoming messages, and initiate "Winlink-style" dial-up connections by callsign to browse remote ham microsites.
4. **Single-Radio & Wideband SDR Hardware Integration:**
   * Support simultaneous multi-mode decoding on a single **Yaesu FT-991A** via PipeWire/PulseAudio USB audio splitting (`DATA-FM` on VHF/UHF, `DATA-USB` on HF).
   * Support optional wideband/multi-slice monitoring via an **SDRplay** receiver (e.g., RSP1B, RSPdx, RSPduo) protected by a **hardware RF T/R switch** (`TX GND` keyed), handing off TX to the FT-991A via CAT (`flrig` or `rigctld`) to QSY to the caller's band and mode.

---

## 2. System Architecture Diagram (Mermaid)

```mermaid
flowchart TD
    subgraph T1["TIER 1: HOME LAN (Phone, Tablet, PC)"]
        Browser["LAN Web Browser<br/>(Edit microsite, read inbox, dial remote stations)"]
        Agents["Hermes Agent & AI Coding Tools<br/>(Claude Code / Antigravity CLI managing codebase)"]
    end

    subgraph T2["TIER 2: UBUNTU SERVER / VM"]
        Engine["CORE MICROSITE ENGINE (FastAPI + SQLite)<br/>• Content Tree: Full -> Menu -> APRS -> CW<br/>• Per-Callsign Session State & Inbox<br/>• CAT & TX Arbiter (Collision Prevention)"]

        FastData["Fast-Data Bridge<br/>(Mercury / XARA / 9600bd Packet)"]
        FldigiAdp["Keyboard & CW Adapter<br/>(fldigi XML-RPC :7362)"]
        AprsAdp["APRS / Packet Adapter<br/>(Direwolf KISS TCP :8001)"]
        Js8Adp["JS8Call Adapter<br/>(TCP JSON :2442)"]

        Audio["PipeWire / PulseAudio Splitter<br/>(USB RX / TX Audio Routing)"]
        Cat["flrig / rigctld (Hamlib)<br/>(CAT Freq/Mode QSY & PTT Control)"]

        Engine <--> FastData
        Engine <--> FldigiAdp
        Engine <--> AprsAdp
        Engine <--> Js8Adp

        FastData <--> Audio
        FldigiAdp <--> Audio
        AprsAdp <--> Audio
        Js8Adp <--> Audio

        Engine --> Cat
        FldigiAdp --> Cat
        AprsAdp --> Cat
        Js8Adp --> Cat
    end

    subgraph T3["TIER 3: RF HARDWARE"]
        FT991A["Yaesu FT-991A Transceiver<br/>(USB Audio + USB CAT, Multi-Band RX/TX)"]
        TRSwitch["Hardware RF T/R Switch<br/>(TX GND Protected)"]
        SDRplay["SDRplay Receiver<br/>(Wideband / Multi-Slice RX)"]

        FT991A <--> TRSwitch
        TRSwitch <--> SDRplay
    end

    subgraph T4["TIER 4: OVER-THE-AIR REMOTE HAM STATIONS (Part 97 Unencrypted)"]
        R_Fast["Fast Data<br/>Full Hypertext Micro-Web"]
        R_Chat["PSK31 / JS8Call<br/>Numbered Text Menus"]
        R_Aprs["APRS<br/>67-Char ACK Micro-Cards"]
        R_Cw["CW<br/>Condensed Prosign Prompts"]
    end

    Browser <-->|"HTTP / WebSockets"| Engine
    Agents -.->|"Code & Config Management"| T2
    Audio <-->|"USB Audio"| FT991A
    Cat <-->|"USB CAT"| FT991A
    SDRplay -->|"Virtual Audio Slices"| Audio

    FT991A <==>|"RF"| R_Fast
    FT991A <==>|"RF"| R_Chat
    FT991A <==>|"RF"| R_Aprs
    FT991A <==>|"RF"| R_Cw
```

---

## 3. Recommended Repository Structure for Claude Code

When scaffolding this project on Ubuntu, organize the codebase cleanly so mode adapters and CAT hardware control remain decoupled from content rendering:

```text
rf-microsite/
├── AGENTS.md                  # Architecture & operational instructions for Hermes, Claude Code, and agy
├── pyproject.toml             # Python 3.11+ dependencies (fastapi, uvicorn, pyyaml, aiosqlite, httpx)
├── config/
│   ├── site.yaml              # Canonical multi-tier microsite content tree
│   └── station.yaml           # Callsign, SSIDs, CAT backend (flrig/rigctld), freq/mode profiles
├── src/
│   ├── main.py                # Entrypoint launching FastAPI + background mode adapter workers
│   ├── core/
│   │   ├── content_engine.py  # Parses site.yaml & renders mode-specific payloads
│   │   ├── session_store.py   # SQLite persistence for per-callsign menu state & message inbox
│   │   └── rig_arbiter.py     # Async TX lock + flrig/rigctld CAT QSY & PTT coordination
│   ├── adapters/
│   │   ├── fldigi_xmlrpc.py   # Polls fldigi (:7362) RX buffer for PSK31/RTTY/Olivia/CW commands
│   │   ├── direwolf_kiss.py   # KISS TCP (:8001) AX.25/APRS frame parser & 67-char chunked responder
│   │   ├── js8call_tcp.py     # JS8Call (:2442) JSON API directed message handler
│   │   └── fastdata_bridge.py # Dial-out / dial-in session handler for Mercury, XARA, & 9600bd AX.25
│   └── web/
│       ├── api.py             # REST & WebSocket endpoints for LAN UI & remote dial-out
│       └── static/            # Mobile-friendly LAN browser UI (HTML/JS/CSS)
└── tests/
    ├── test_content_engine.py # Unit tests for truncation (APRS <= 67 chars, CW prosigns)
    ├── test_session_state.py  # Multi-step menu traversal & inbox write tests
    └── test_rig_arbiter.py    # Mocked CAT QSY & TX collision lock tests
```

---

## 4. Canonical Content Schema (`config/site.yaml`)

Each node in the microsite defines tiered representations so the engine never relies on brittle automatic summarization for low-bandwidth modes:

```yaml
station:
  callsign: "N0CALL"
  aprs_ssid: "N0CALL-10"
  grid: "EM94"

nodes:
  root:
    title: "N0CALL RF Microsite"
    full_md: |
      # Welcome to N0CALL's RF Microsite
      Operating from South Carolina on HF, 2m, and 70cm.
      * [1] Latest Station News & Propagation Notes
      * [2] Local Weather & Telemetry
      * [3] Leave a Direct Message
    menu_txt: "DE N0CALL: 1=News 2=Weather 3=Msg (Reply # or MSG <text>)"
    aprs_cards:
      - "N0CALL Site: 1=News 2=WX 3=Msg. Reply # or MSG <txt>"
    cw_prompt: "DE N0CALL 1=NEWS 2=WX 3=MSG K"
    children:
      "1": "news"
      "2": "weather"
      "3": "inbox_prompt"

  news:
    title: "Station News"
    full_md: |
      ## Station News
      Testing Mercury HF and 9600bd 70cm micro-web links on FT-991A.
      Reply `0` to return to main menu.
    menu_txt: "NEWS: Testing Mercury HF & 70cm packet links. 0=Back"
    aprs_cards:
      - "NEWS: Testing Mercury HF & 70cm packet on FT-991A. 0=Menu"
    cw_prompt: "NEWS TESTING MERCURY HF AND 70CM PKT 0=MENU K"
    children:
      "0": "root"
```

---

## 5. Hardware & Linux Audio/CAT Integration Notes

### Yaesu FT-991A Single-Radio Multi-Mode Operation
* **VHF/UHF FM Simplex (e.g., 145.050 MHz or 441.000 MHz):** Set mode to `DATA-FM` (Menu 070/072 configured for `REAR` / `USB` audio, wide flat discriminator response). Route the `USB Audio CODEC` input via PipeWire/PulseAudio simultaneously to `Direwolf`, `fldigi`, and `Mercury`/`XARA`.
* **HF SSB/Digital (e.g., 40m / 20m):** Set mode to `DATA-USB` with 3.0 kHz filter width so `fldigi`, `JS8Call`, and `Modem73` can concurrently decode signals across the audio passband.
* **CAT Control:** Use `flrig` (XML-RPC port `12345`) or Hamlib `rigctld` (TCP port `4532`, rig model `1035` for FT-991A) for thread-safe frequency QSY, mode switching (`DATA-FM`, `DATA-USB`, `CW-USB`), and PTT keying.

### Optional SDRplay Wideband RX + FT-991A TX Handoff
* **Hardware Protection:** Always isolate the SDRplay receiver front-end with a **hardware RF T/R switch** (e.g., MFJ-1708B-SDR or ELAD ASW-2) triggered by the FT-991A's `TX GND` pin so transmit RF never reaches the SDRplay SMA input.
* **Multi-Slice Routing:** Use `SDRconnect` / `SoapySDR` to output independent virtual audio sinks per monitored frequency slice (e.g., Slice 1 on `144.390 MHz` APRS -> Direwolf; Slice 2 on `145.050 MHz` -> XARA/Packet; Slice 3 on `7.078 MHz` -> JS8Call). When a slice triggers an incoming request, `rig_arbiter.py` maps the slice ID to its target frequency/mode, QSYs the FT-991A, transmits the reply, and releases the TX lock.

---

## 6. AI Coding Workflow (Hermes Agent + Claude Code + Antigravity CLI)
* **Hermes Agent:** Acts as the persistent orchestrator and memory layer on Ubuntu.
* **Claude Code:** Primary interactive CLI for building, running `pytest`, and debugging live Linux audio (`aplay -l`), Hamlib (`rigctl`), and socket interfaces.
* **Antigravity CLI (`agy`):** Installed via `curl -fsSL https://antigravity.google/cli/install.sh | bash` and wired into Hermes via `hermes skills install official/autonomous-ai-agents/antigravity-cli` for secondary code review, diff verification, and background implementation tasks.

---

## 7. Complete Conversation Reference (Key Decisions)
1. **Protocol Selection:** Evaluated Reticulum / Nomad Network, Modem73, Mercury, XARA, Gemini/Gopher over RF TCP/IP, LinBPQ, and New Packet Radio (NPR). Confirmed Reticulum's default encryption conflicts with FCC Part 97 on amateur bands (except single-hop `RNS.Destination.PLAIN`), motivating a custom Part 97–compliant unencrypted architecture.
2. **Band & Multi-Hop Reality Check:** HF (300–1,200 bps) suits store-and-forward messaging and regional NVIS bridging; 440 MHz / 70cm (9600-baud packet or NPR) supports responsive interactive browsing and local multi-hop.
3. **UX Paradigm:** Modeled on a Winlink-style callsign dial-up workflow driven from a mobile/desktop web browser on the user's home LAN, combined with automated multi-mode responders (`fldigi`, `Direwolf` APRS, `JS8Call`, CW) serving a single canonical microsite tree.
