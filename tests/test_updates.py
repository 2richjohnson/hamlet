"""Software updates: the daily check (never installs) and `hamlet upgrade` (backup, quiet wait, install, restart,
roll back). Everything outside (PyPI, GitHub, pip, systemctl, the console) is faked."""
import asyncio
import sqlite3
import subprocess
import types

import pytest
from fastapi.testclient import TestClient

from hamlet import updates
from hamlet.updates import UpdateChecker, Upgrader, UpgradeError, busy_reason, newer, todo_line, vkey

NOTES = """**HAMLET 0.4.1: a fix release.**

### What you need to do
- **Linux / Raspberry Pi:** `pipx upgrade hamlet-radio`, then restart HAMLET.
- **Windows:** run the new installer.

### Fixes
- Winlink on Windows.
"""


def fake_fetch(latest="0.4.1", versions=("0.3.0", "0.4.0", "0.4.1"), notes=NOTES, gh_fails=False):
    calls = []

    def fetch(url, timeout=15):
        calls.append(url)
        if "pypi.org" in url:
            return {"info": {"version": latest},
                    "releases": {v: [{"upload_time_iso_8601": "2026-12-21T01:00:00Z"}] for v in versions}}
        if gh_fails:
            raise OSError("rate limited")
        return {"body": notes, "html_url": f"https://github.com/x/releases/tag/v{latest}",
                "assets": [{"name": f"HAMLET-{latest}-windows-setup.exe", "browser_download_url": "https://dl/setup.exe"}]}
    fetch.calls = calls
    return fetch


def test_versions_compare_numerically_and_prereleases_sort_first():
    assert newer("0.4.1", "0.4.0") and newer("0.10.0", "0.9.9") and not newer("0.4.0", "0.4.0")
    assert newer("0.5.0", "0.5.0rc1") and newer("0.5.0rc1", "0.4.9")
    assert vkey("v1.2") == vkey("1.2.0")


def test_what_you_need_to_do_is_pulled_from_the_notes():
    t = todo_line(NOTES)
    assert t.startswith("**Linux / Raspberry Pi:**") and "Windows" in t and "Fixes" not in t
    assert todo_line("no such section") == ""


def test_check_finds_a_newer_version_and_caches_it(tmp_path):
    f = fake_fetch()
    u = UpdateChecker(tmp_path, {}, fetch=f, current="0.4.0", now=lambda: 1000.0)
    assert u.due()
    s = asyncio.run(u.check())
    assert s["available"] and s["show"] and s["latest"] == "0.4.1" and s["ok"]
    assert s["windows"] == "https://dl/setup.exe" and "Linux" in s["todo"] and s["released"] == "2026-12-21"
    assert not u.due()                                     # checked: next one in a day
    u2 = UpdateChecker(tmp_path, {}, fetch=f, current="0.4.0", now=lambda: 1000.0 + 25 * 3600)
    assert u2.status()["latest"] == "0.4.1" and u2.due()   # cached across restarts, due again after 24 h


def test_offline_check_never_raises_and_retries_in_an_hour(tmp_path):
    def down(url, timeout=15):
        raise OSError("[Errno -3] Temporary failure in name resolution")
    t = [5000.0]
    u = UpdateChecker(tmp_path, {}, fetch=down, current="0.4.0", now=lambda: t[0])
    s = asyncio.run(u.check())
    assert s["ok"] is False and s["error"] == "no internet" and not s["available"]
    t[0] += 1800
    assert not u.due()
    t[0] += 1900
    assert u.due()


def test_notes_are_optional(tmp_path):
    u = UpdateChecker(tmp_path, {}, fetch=fake_fetch(gh_fails=True), current="0.4.0")
    s = asyncio.run(u.check())
    assert s["available"] and s["notes"] == "" and s["url"].endswith("/tag/v0.4.1")


def test_switched_off_or_skipped(tmp_path):
    u = UpdateChecker(tmp_path, {"update_check": False}, fetch=fake_fetch(), current="0.4.0")
    assert not u.due()
    con = {"update_skip": "0.4.1"}
    u = UpdateChecker(tmp_path, con, fetch=fake_fetch(), current="0.4.0")
    asyncio.run(u.check())
    assert u.status()["available"] and not u.status()["show"]   # hidden until something newer than 0.4.1
    u.fetch = fake_fetch(latest="0.4.2")
    asyncio.run(u.check())
    assert u.status()["show"]


def test_up_to_date(tmp_path):
    u = UpdateChecker(tmp_path, {}, fetch=fake_fetch(), current="0.4.1")
    assert not asyncio.run(u.check())["available"]


# ------------------------------------------------------------------ console API
CFG = """
[station]
call = "W4ERJ"
grid = "EM93"
[[channel]]
key = "aprs"
kind = "aprs"
port = 0
call = "W4ERJ-10"
"""


def test_api_update_and_console_settings(tmp_path):
    from hamlet.app import build
    from hamlet.config import load_config
    from hamlet.web.api import create_app
    (tmp_path / "site.txt").write_text("=== root\nhi\n")
    (tmp_path / "hamlet.toml").write_text(CFG)
    h = build(load_config(tmp_path / "hamlet.toml"), tmp_path)
    h.updates.fetch, h.updates.current = fake_fetch(), "0.4.0"
    c = TestClient(create_app(h))
    assert c.get("/api/state").json()["update"]["latest"] == ""          # nothing checked yet
    r = c.post("/api/update/check").json()
    assert r["show"] and r["method"]["kind"] in ("venv", "pipx", "pip", "dev")
    st = c.get("/api/state").json()["update"]
    assert st["show"] and "notes" not in st                              # the state poll stays small
    assert c.get("/api/update").json()["todo"]
    assert c.put("/api/console", json={"update_skip": "0.4.1"}).status_code == 200
    assert c.get("/api/state").json()["update"]["show"] is False
    assert c.put("/api/console", json={"update_check": False}).status_code == 200
    toml = (tmp_path / "hamlet.toml").read_text()
    assert 'update_skip = "0.4.1"' in toml and "update_check = false" in toml
    assert load_config(tmp_path / "hamlet.toml").console["update_check"] is False
    assert c.put("/api/console", json={"update_skip": "1; rm"}).status_code == 400
    assert c.put("/api/console", json={}).status_code == 400
    assert c.put("/api/console", json={"start_tab": "dash"}).json()["start_tab"] == "dash"   # still works alone


# ------------------------------------------------------------------ hamlet upgrade
def test_busy_reason():
    assert busy_reason({}) == ""
    assert busy_reason({"rig": {"ptt": True}}) == "the radio is transmitting"
    assert busy_reason({"status": {"sessions": [{"call": "K1ABC"}]}}) == "K1ABC is connected"
    assert "VARA" in busy_reason({"status": {"vara": {"vara": {"remote": "N0CALL"}}}})
    assert busy_reason({"status": {"keyboard": {"fldigi": {"tx": True}}}}) == "fldigi is transmitting"


class World:
    """pip, systemctl and the console, as a fake Pi."""

    def __init__(self, tmp_path, installed="0.4.0", comes_up=True, busy=0, pip_lag=0):
        self.data = tmp_path
        (tmp_path / "hamlet.toml").write_text('[station]\ncall = "W4ERJ"\n')
        db = sqlite3.connect(str(tmp_path / "hamlet.db"))
        db.execute("CREATE TABLE IF NOT EXISTS m(x)")
        db.execute("INSERT INTO m VALUES (1)")
        db.commit()
        db.close()
        self.installed, self.running, self.comes_up, self.busy, self.pip_lag = installed, installed, comes_up, busy, pip_lag
        self.cmds, self.said, self.t = [], [], 0.0

    def run(self, cmd, **kw):
        self.cmds.append(cmd)
        if cmd[1:3] == ["-m", "pip"]:
            v = cmd[-1].split("==")[1]
            if self.pip_lag:
                self.pip_lag -= 1
                return subprocess.CompletedProcess(cmd, 1, "", f"ERROR: No matching distribution found for hamlet-radio=={v}")
            self.installed = v
            return subprocess.CompletedProcess(cmd, 0, "", "")
        if cmd[1] == "-c":
            return subprocess.CompletedProcess(cmd, 0, self.installed + "\n", "")
        if cmd[0] == "systemctl":
            self.running = self.installed if (self.comes_up or self.installed == "0.4.0") else None
            return subprocess.CompletedProcess(cmd, 0, "", "")
        raise AssertionError(cmd)

    def console(self):
        if self.busy:
            self.busy -= 1
            return {"version": self.running, "status": {"sessions": [{"call": "K1ABC"}]}}
        return {"version": self.running} if self.running else None

    def sleep(self, s):
        self.t += s

    def upgrader(self, service="hamlet", answer="y", fetch=None):
        return Upgrader(data=self.data, out=self.said.append, ask=lambda q: (self.said.append(q), answer)[1],
                        run=self.run, fetch=fetch or fake_fetch(), sleep=self.sleep, now=lambda: self.t,
                        python="/home/rich/hamlet-venv/bin/python", current="0.4.0", service=service,
                        console=self.console)


@pytest.fixture(autouse=True)
def pip_install_method(monkeypatch):
    monkeypatch.setattr(updates, "install_method",
                        lambda: {"kind": "venv", "label": "pip in ~/hamlet-venv", "command": "~/hamlet-venv/bin/hamlet upgrade"})


def test_upgrade_backs_up_installs_restarts_and_checks(tmp_path):
    w = World(tmp_path)
    assert w.upgrader()() == 0
    pip = [c for c in w.cmds if c[1:3] == ["-m", "pip"]]
    assert pip == [["/home/rich/hamlet-venv/bin/python", "-m", "pip", "install", "--upgrade", "--no-cache-dir",
                    "--index-url", "https://pypi.org/simple", "hamlet-radio==0.4.1"]]
    assert ["systemctl", "--user", "restart", "hamlet"] in w.cmds and w.running == "0.4.1"
    b = next((tmp_path / "backups").iterdir())
    assert b.name.startswith("0.4.0-") and (b / "hamlet.toml").exists()
    assert sqlite3.connect(str(b / "hamlet.db")).execute("SELECT x FROM m").fetchone() == (1,)
    text = "\n".join(w.said)
    assert "What you need to do: **Linux" in text and "Upgrade 0.4.0 → 0.4.1 and restart the hamlet service?" in text
    assert "upgrade --to 0.4.0" in text


def test_upgrade_rolls_back_when_the_new_version_does_not_answer(tmp_path):
    w = World(tmp_path, comes_up=False)
    up = w.upgrader()
    orig = (tmp_path / "hamlet.toml").read_text()

    def install(v, _orig=up.pip_install):   # the new version "rewrites" the config before dying
        _orig(v)
        if v == "0.4.1":
            (tmp_path / "hamlet.toml").write_text("broken = true\n")
    up.pip_install = install
    assert up() == 2
    assert w.installed == "0.4.0" and w.running == "0.4.0"
    assert (tmp_path / "hamlet.toml").read_text() == orig
    assert any("Putting 0.4.0 back" in s for s in w.said) and any("Back on 0.4.0 and running" in s for s in w.said)


def test_upgrade_waits_for_a_quiet_moment(tmp_path):
    w = World(tmp_path, busy=3)
    assert w.upgrader()() == 0
    assert any("K1ABC is connected" in s for s in w.said) and w.t >= 15


def test_upgrade_gives_up_when_busy_too_long_and_changes_nothing(tmp_path):
    w = World(tmp_path, busy=10 ** 6)
    with pytest.raises(UpgradeError, match="still busy"):
        w.upgrader()()
    assert w.installed == "0.4.0" and not any(c[0] == "systemctl" for c in w.cmds)


def test_upgrade_retries_while_pypi_catches_up(tmp_path):
    w = World(tmp_path, pip_lag=1)
    assert w.upgrader()() == 0 and w.installed == "0.4.1"
    assert any("doesn't list 0.4.1 yet" in s for s in w.said)


def test_no_answer_changes_nothing(tmp_path):
    w = World(tmp_path)
    assert w.upgrader(answer="")() == 1
    assert w.cmds == [] and not (tmp_path / "backups").exists()


def test_up_to_date_and_check_only(tmp_path):
    w = World(tmp_path)
    assert w.upgrader(fetch=fake_fetch(latest="0.4.0", versions=("0.4.0",)))() == 0
    assert "You're up to date." in w.said and w.cmds == []
    w2 = World(tmp_path)
    up = w2.upgrader()
    assert up(check=True) == 0 and w2.cmds == []


def test_going_back_with_to(tmp_path):
    w = World(tmp_path, installed="0.4.0")
    up = w.upgrader()
    assert up(to="0.3.0") == 0 and w.installed == "0.3.0"
    assert any("Downgrade 0.4.0 → 0.3.0" in s for s in w.said)
    with pytest.raises(UpgradeError, match="isn't on PyPI"):
        w.upgrader()(to="9.9.9")


def test_without_a_service_it_installs_and_says_restart(tmp_path):
    w = World(tmp_path)
    up = w.upgrader(service=None)
    up.console = None
    assert up() == 0 and w.installed == "0.4.1" and not any(c[0] == "systemctl" for c in w.cmds)
    assert any("Restart HAMLET" in s for s in w.said)


def test_windows_points_at_the_installer(tmp_path, monkeypatch):
    monkeypatch.setattr(updates, "install_method", lambda: {"kind": "windows", "label": "", "command": ""})
    opened = []
    monkeypatch.setitem(__import__("sys").modules, "webbrowser", types.SimpleNamespace(open=opened.append))
    w = World(tmp_path)
    assert w.upgrader()() == 0
    assert opened == ["https://dl/setup.exe"] and w.cmds == []


def test_cli_has_upgrade():
    from hamlet import cli
    with pytest.raises(SystemExit) as e:
        cli.main(["upgrade", "--help"])
    assert e.value.code == 0


def test_reinstalling_the_same_version_says_so(tmp_path):
    w = World(tmp_path)
    assert w.upgrader()(to="0.4.0") == 0
    assert any("Reinstall 0.4.0 → 0.4.0" in s for s in w.said) and w.running == "0.4.0"



# ------------------------------------------------------------------ "Upgrade now" from the console
def test_state_file_follows_the_upgrade(tmp_path):
    w = World(tmp_path)
    up = w.upgrader()
    up.state_file = tmp_path / "upgrade-state.json"
    assert up(to="0.4.1", yes=True) == 0
    import json
    st = json.loads(up.state_file.read_text())
    assert st["state"] == "done" and st["rc"] == 0 and st["current"] == "0.4.0"


def test_state_file_says_rolled_back_and_failed(tmp_path):
    import json
    w = World(tmp_path, comes_up=False)
    up = w.upgrader()
    up.state_file = tmp_path / "upgrade-state.json"
    assert up(yes=True) == 2
    assert json.loads(up.state_file.read_text())["state"] == "rolled_back"
    w2 = World(tmp_path, busy=10 ** 6)
    up2 = w2.upgrader()
    up2.state_file = tmp_path / "upgrade-state.json"
    with pytest.raises(UpgradeError):
        up2(yes=True)
    st = json.loads(up2.state_file.read_text())
    assert st["state"] == "failed" and "still busy" in st["error"]


def test_launch_runs_outside_the_service(tmp_path):
    seen = []

    def run(cmd, **kw):
        seen.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")
    updates.launch_from_console(tmp_path, "0.5.1", run=run, python="/v/bin/python")
    assert seen == [["systemd-run", "--user", "--unit", "hamlet-upgrade", "--collect", "--quiet", "/v/bin/python", "-m",
                     "hamlet", "upgrade", "--data", str(tmp_path), "--to", "0.5.1", "-y", "--log", str(tmp_path / "upgrade.log")]]
    p = updates.progress(tmp_path, run=lambda *a, **k: subprocess.CompletedProcess(a, 0, "active\n", ""))
    assert p["state"] == "starting" and p["target"] == "0.5.1" and p["log"] == []


def test_launch_failure_is_reported(tmp_path):
    def run(cmd, **kw):
        return subprocess.CompletedProcess(cmd, 1, "", "Failed to connect to bus: No medium found")
    with pytest.raises(UpgradeError, match="bus"):
        updates.launch_from_console(tmp_path, "0.5.1", run=run)
    assert updates.progress(tmp_path)["state"] == "failed"


def test_progress_notices_a_vanished_unit(tmp_path):
    import json
    (tmp_path / "upgrade-state.json").write_text(json.dumps({"state": "running", "at": 0}))
    (tmp_path / "upgrade.log").write_text("a\nb\n")
    p = updates.progress(tmp_path, run=lambda *a, **k: subprocess.CompletedProcess(a, 3, "inactive\n", ""))
    assert p["state"] == "failed" and p["log"] == ["a", "b"]
    assert updates.progress(tmp_path / "nothing")["state"] == "none"


def test_cmd_upgrade_writes_the_log(tmp_path, monkeypatch):
    monkeypatch.setattr(updates, "service_name", lambda: None)
    monkeypatch.setattr(updates, "latest_release", lambda fetch=None: {"latest": "0.4.0", "on_pypi": ["0.4.0"], "url": "u", "todo": ""})
    monkeypatch.setattr(updates, "__version__", "0.4.0")
    monkeypatch.setattr(updates.Upgrader, "current", "0.4.0")
    log = tmp_path / "upgrade.log"
    assert updates.cmd_upgrade(tmp_path, None, True, False, False, log=log) == 0
    assert "You're up to date." in log.read_text()


def test_api_upgrade_now_rules(tmp_path, monkeypatch):
    from hamlet.app import build
    from hamlet.config import load_config
    from hamlet.web.api import create_app
    (tmp_path / "site.txt").write_text("=== root\nhi\n")
    (tmp_path / "hamlet.toml").write_text(CFG)
    h = build(load_config(tmp_path / "hamlet.toml"), tmp_path)
    h.updates.fetch, h.updates.current = fake_fetch(), "0.4.0"
    c = TestClient(create_app(h))
    c.post("/api/update/check")
    launched = []
    monkeypatch.setattr(updates, "launch_from_console", lambda data, v: launched.append((data, v)))
    monkeypatch.setattr(updates, "unit_active", lambda run=None: False)
    monkeypatch.setattr(updates, "install_method", lambda: {"kind": "venv", "label": "", "command": "hamlet upgrade", "service": "hamlet"})
    r = c.post("/api/update/install", json={"version": "0.4.1"})
    assert r.status_code == 409 and "attended" in r.json()["detail"]          # not at the console
    c.post("/api/attend", json={"here": True})
    assert c.post("/api/update/install", json={"version": "9.9.9"}).status_code == 409   # only the newest
    monkeypatch.setattr(updates, "unit_active", lambda run=None: True)
    assert "already running" in c.post("/api/update/install", json={"version": "0.4.1"}).json()["detail"]
    monkeypatch.setattr(updates, "unit_active", lambda run=None: False)
    monkeypatch.setattr(updates, "install_method", lambda: {"kind": "windows", "label": "", "command": "", "service": ""})
    assert "Windows installer" in c.post("/api/update/install", json={"version": "0.4.1"}).json()["detail"]
    monkeypatch.setattr(updates, "install_method", lambda: {"kind": "venv", "label": "", "command": "hamlet upgrade", "service": ""})
    assert c.post("/api/update/install", json={"version": "0.4.1"}).status_code == 409     # no service to restart
    monkeypatch.setattr(updates, "install_method", lambda: {"kind": "venv", "label": "", "command": "hamlet upgrade", "service": "hamlet"})
    assert c.post("/api/update/install", json={"version": "0.4.1"}).json() == {"ok": True}
    assert launched == [(tmp_path, "0.4.1")]
    assert c.get("/api/update/progress").json()["state"] == "none"
