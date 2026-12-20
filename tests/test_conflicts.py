"""Spotting the user's own fldigi / JS8Call beside HAMLET's, and closing one only when asked."""
from fastapi.testclient import TestClient

from hamlet import conflicts
from hamlet.app import build
from hamlet.config import load_config
from hamlet.conflicts import Proc, find
from hamlet.web.api import create_app

from test_station import SITE

CFG = """
[station]
call = "W4ERJ"

[[channel]]
key = "psk"
name = "PSK31 (fldigi)"
kind = "keyboard"
preset = "psk31"
port = 20
freq = "7.070 USB"

[[channel]]
key = "js8"
name = "JS8"
kind = "js8"
port = 10
driver = "{driver}"
freq = "7.078 USB"
"""


def make(tmp_path, driver="jf8call"):
    (tmp_path / "hamlet.toml").write_text(CFG.format(driver=driver))
    (tmp_path / "site.txt").write_text(SITE)
    cfg = load_config(tmp_path / "hamlet.toml")
    return cfg, build(cfg, data_dir=tmp_path)


def procs(tmp_path, extra=()):
    ours = Proc(100, "fldigi", f"fldigi --config-dir {tmp_path}/fldigi-psk --xmlrpc-server-port 7362")
    return [ours, Proc(101, "jf8call", "jf8call --headless"), *extra]


def test_hamlets_own_programs_are_not_conflicts(tmp_path):
    cfg, _ = make(tmp_path)
    assert find(cfg, procs(tmp_path)) == []


def test_users_own_fldigi_and_js8call_are_spotted(tmp_path):
    cfg, _ = make(tmp_path)
    found = find(cfg, procs(tmp_path, [Proc(200, "fldigi", "/usr/bin/fldigi"), Proc(201, "js8call", "js8call")]))
    assert [(c["id"], c["channel"]) for c in found] == [("fldigi:200", "psk"), ("js8call:201", "js8")]
    assert "PSK31 (fldigi)" in found[0]["text"]


def test_js8call_is_fine_when_the_channel_uses_it(tmp_path):
    cfg, _ = make(tmp_path, driver="js8call")
    assert find(cfg, procs(tmp_path, [Proc(201, "js8call", "js8call")])) == []


def test_windows_names(tmp_path):
    assert conflicts._base("C:\\Program Files\\fldigi\\fldigi.exe") == "fldigi"
    assert conflicts._base("JS8Call.exe") == "js8call"


async def test_close_asks_gently_once_and_waits(tmp_path):
    cfg, _ = make(tmp_path)
    running = procs(tmp_path, [Proc(200, "fldigi", "/usr/bin/fldigi")])
    asked = []
    def ask(pid, force):
        asked.append((pid, force)); running[:] = [p for p in running if p.pid != pid]
    ok, why = await conflicts.close(cfg, "fldigi:200", procs=lambda: list(running), ask=ask)
    assert ok and asked == [(200, False)] and "closed" in why


async def test_close_never_touches_a_recycled_pid(tmp_path):
    cfg, _ = make(tmp_path)
    running = procs(tmp_path, [Proc(200, "bash", "bash")])  # pid 200 is now something else
    asked = []
    ok, why = await conflicts.close(cfg, "fldigi:200", procs=lambda: list(running), ask=lambda p, f: asked.append(p))
    assert ok and asked == [] and "no longer running" in why


async def test_close_reports_a_program_that_wont_go(tmp_path):
    cfg, _ = make(tmp_path)
    running = procs(tmp_path, [Proc(200, "fldigi", "/usr/bin/fldigi")])
    ok, why = await conflicts.close(cfg, "fldigi:200", wait_s=1, procs=lambda: list(running), ask=lambda p, f: None)
    assert not ok and "Force close" in why


def test_api_lists_and_closes(tmp_path, monkeypatch):
    cfg, h = make(tmp_path)
    running = procs(tmp_path, [Proc(200, "fldigi", "/usr/bin/fldigi")])
    monkeypatch.setattr(conflicts, "list_procs", lambda: list(running))
    monkeypatch.setattr(conflicts, "_ask_to_close", lambda pid, force: running.__setitem__(slice(None), [p for p in running if p.pid != pid]))
    c = TestClient(create_app(h))
    assert [x["id"] for x in c.get("/api/conflicts").json()["conflicts"]] == ["fldigi:200"]
    r = c.post("/api/conflicts/close", json={"id": "fldigi:200"})
    assert r.status_code == 200 and "closed" in r.json()["detail"]
    assert c.get("/api/conflicts").json()["conflicts"] == []


def test_windows_style_command_line_is_recognised_as_ours(tmp_path):
    cfg, _ = make(tmp_path)
    d = str(tmp_path / "fldigi-psk").replace("/", "\\").upper()
    ours = Proc(100, "fldigi", f'"C:\\Program Files\\fldigi\\fldigi.exe" --config-dir "{d}" --xmlrpc-server-port 7362')
    assert find(cfg, [ours]) == []
