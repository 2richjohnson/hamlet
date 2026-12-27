# Simplifying the Console (draft)

!!! note "Option B built, 2026-12-27"
    Rich chose **B**. The console now has Dashboard · Operate · Terminal · Traffic · Messages · ⚙ Setup.
    Differences from the mockup: the tabs keep their old names (Dashboard, Messages) rather than Station and Mail,
    and Recently heard / Activity are Traffic → Stations / Station log.

The console has grown to 12 tabs: Workflow, Dashboard, Heard map, Monitor, Messages, Mail, Chat, Operate, Switchboard,
Terminal, Site editor and Radios. Some show the same thing twice, and one is a placeholder:

- **Mail** is only a "coming soon" page.
- **Chat** handles typing to a station, which Operate and Terminal also do (it covers packet/VARA visitors who page you).
- **Workflow** repeats the Radios list and the Dashboard's mode picker.
- Traffic shows in five places: **Monitor**, the Dashboard's **Recently heard** and **Activity**, the **Heard map**,
  Operate's conversation, and the Terminal's **Raw frames**.
- **Switchboard** mixes an alert queue ("Needs you") with settings that are rarely changed.

[**Open the mockup full screen →**](mockup/console-simplify/index.html){ target=_blank }

<iframe src="../mockup/console-simplify/index.html" style="width:100%;height:1400px;border:1px solid #23394d;border-radius:8px"></iframe>

## The three options

| | A · Trim | B · Five tabs + Setup | C · One "Talk" tab |
|---|---|---|---|
| Tabs | 8 | 5 + ⚙ Setup | 4 + ⚙ Setup |
| What changes | Mail and Chat go; Switchboard becomes an alert bar plus settings; Workflow checklist moves to Radios | A, plus **Traffic** (Monitor + Map + Heard + Hamlets + Activity) and **⚙ Setup** (Radios, Site, rules) | B, plus Operate + Terminal + Chat in one messaging-style tab |
| Effort | Small | Moderate | Large |
| Risk | Low | Medium | Higher: one screen for every mode |

The mockup's "Where everything goes" table lists every card in today's console and its home in each option.

**Suggested path:** do A first (each part of it is also part of B), then B's merges one at a time. Revisit C later.

## Open questions

- [ ] Which option, or which parts of each?
- [ ] Should the "Needs you" bar also make a sound or a browser notification (Chat pages do today)?
- [ ] Phone layout: should the five tabs in B become a bottom bar on narrow screens?
