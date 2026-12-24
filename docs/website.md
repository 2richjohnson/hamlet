# Website Mockup

A design mockup of a public HAMLET website: what the project is, how a hamlet looks in each mode, the protocol's thin waist,
and who's behind it.

[**Open the mockup full screen →**](mockup/index.html){ target=_blank }

<iframe src="../mockup/index.html" title="HAMLET website mockup" style="width:100%;height:1400px;border:1px solid var(--md-default-fg-color--lightest);border-radius:12px"></iframe>

!!! note "Draft"
    Copy and layout are drafts for discussion. Example callsigns other than W4ERJ are illustrative.

## Mockup 2: simple, drill-down

One screen at a time, with numbered choices, so the site works like a hamlet does on the air. Press 1–5 to choose and 0 to go back.
The trail on the left shows where you are, and every screen has its own link (`#visit`, `#r-win`...).

[**Open mockup 2 full screen →**](mockup/simple/index.html){ target=_blank }

**Animated demo:** a self-playing, nine-scene presentation of the concept (title, separate islands, a hamlet, any mode in,
any mode out, linking *(coming)*, the Part 97 gate, integration, try it). It has play/pause, scene dots and arrow keys, and is linked
from mockup 2's home screen. [**Open the demo →**](mockup/demo/index.html){ target=_blank }

**Workflows (proposed, not built):** five diagrams for the "last hop" and catch-up ideas: the escalation ladder ending in
Winlink, a minute-by-minute Winlink handoff through Pat, one radio taking turns, Pause / Back / catch-up, and a message's
life (ID, TTL, one keeper). [**Open the workflows →**](mockup/workflows/index.html){ target=_blank }

**Console: Workflow tab (mockup, not built):** a proposed first tab for the HAMLET console. It has three steps:
1. set up your radios;
2. pick the long-haul mode, one row per HF radio;
3. your direct links (other hamlets, two-way or heard, and live sessions).

A status strip below shows control, messages, phone alerts and station health. Every box links to the tab that does the
work. Switch between "a brand-new station" and "on the air" at the top. [**Open the console mockup →**](mockup/console-workflow/index.html){ target=_blank }

### Software updates in the console

The Workflow tab's **Software** tile and a header badge say when a newer HAMLET is out (one PyPI check a day, never
an automatic install). The panel shows what's new and the right way to upgrade this install: `hamlet upgrade` on
Linux and the Pi (backup → wait for a quiet radio → install → restart → check → roll back if it fails), the new
installer on Windows. Switch between a Pi, Windows, up to date and no internet at the top.
[**Open the updates mockup →**](mockup/console-upgrade/index.html){ target=_blank }

**Radio first (PROPOSED):** set radios up once on the Radios tab (CAT, sound card, push-to-talk, Detect/Test CAT/Tune,
which modes each may run), then pick radio → band → mode → frequency → Go on the Dashboard. One mode per radio.
[**Open the radio-first mockup →**](mockup/radio-first/index.html){ target=_blank }

**Conversations (PROPOSED, 2026-12-24):** one thread per station whatever the mode (Chat and Operate fold in),
mode badges, Reply on the mode he was last heard on (with the guard's reason for the others), the exact on-air text,
and short **relay chat** as an extension of CALL (two radios, ≤60 characters a line, 10 lines or 10 minutes, BYE ends).
Switch "at the station" / "away" at the top. [**Open the conversations mockup →**](mockup/conversations/index.html){ target=_blank }

**Operate + Switchboard (PROPOSED, replaces the conversations mockup):** Operate is you on the air, one pane per radio
that's on the air (its stations, conversation, macros, STOP TX; a visitor's CHAT lands here), plus SDR decodes worth
answering. The Switchboard is HAMLET working for others with you as admin: a *Needs you* queue of sends the guard holds
for you, CALLs and relay chats in progress (End/Cancel), today's activity, and the relay settings.
[**Open the Operate + Switchboard mockup →**](mockup/operate-switchboard/index.html){ target=_blank }

### Network map (proposed)

w4erj.com/map shows every hamlet that opts in: up, quiet or down; modes and frequencies; how to visit. The console has a
**Network map** tile with one checkbox and a box showing exactly what gets sent. Switch between the website and the
console at the top. [**Open the network-map mockup →**](mockup/network-map/index.html){ target=_blank }

<iframe src="../mockup/simple/index.html" title="HAMLET website mockup 2" style="width:100%;height:860px;border:1px solid var(--md-default-fg-color--lightest);border-radius:12px"></iframe>

## Logo options

Seven radio-flavoured marks (A, three radios, is the current pick), shown large, at night, beside the wordmark and at favicon size. Each one has a *Try it in the mockup* button.
Mockup 2 takes `?logo=radios|bars|mast|signal-h|dial|handheld|morse`.

[**Open the logo options →**](mockup/logos/index.html){ target=_blank }

## Site outline (wireframe)

The whole w4erj.com site, mainly about HAMLET, with room for other projects later. Pages: Home, What is HAMLET (mockup 2 goes here), Download, Wiki, Map, News, Projects, About.
It's a plain wireframe: yellow notes explain each block. Agree on the structure first, then polish.

[**Open the site outline →**](mockup/outline/index.html){ target=_blank }

## How the site gets built (decided 2026-12-20)

- **Posts go in two ways:**
    - Rich pastes text or pictures into chat, and the agent turns them into a post;
    - Rich adds a post himself on GitHub's website: *Add file*, paste, *Commit*.
- **Every change goes to staging first** (`staging.w4erj.com`, password-protected). Publishing to `w4erj.com` is a separate one-click step.
- **Plain files, no WordPress.** Posts and wiki pages are Markdown files in a `w4erj.com` GitHub repo.
- **Build tool:** **Zensical**, the maintained successor to Material for MkDocs, which reaches end of life in May 2027. It covers the blog, RSS, search and wiki pages.
- **Custom pages:** the custom home page, the HAMLET drill-down and the map are hand-built pages inside it.
- **Deploy:** a GitHub Action builds the site and copies it to Bluehost over SSH, using the deploy key.
