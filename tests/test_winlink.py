"""Winlink as the last hop: unread messages for the sysop go to Winlink through Pat (tested with a fake Pat)."""
import asyncio
import json
import sys
from pathlib import Path

import pytest

from hamlet.sim import fakepat
from hamlet.store import Store
from hamlet.winlink import Winlink

PAT = f"{sys.executable} {fakepat.__file__}"


class Clock:
    def __init__(self):
        self.t = 1_800_000_000.0

    def __call__(self):
        return self.t


def make(tmp_path, password="secret", **over):
    clock = Clock()
    store = Store(tmp_path / "h.db", now=clock)
    cfg = {"enabled": True, "pat": PAT, "config": str(tmp_path / "pat" / "config.json"),
           "mbox": str(tmp_path / "mbox"), "after_min": 120}
    cfg.update(over)
    w = Winlink(cfg, store, call="W4ERJ", grid="EM93cs", now=clock)
    if password is not None:
        w.ensure_config()
        c = json.loads(Path(cfg["config"]).read_text(encoding="utf-8"))
        c["secure_login_password"] = password  # the sysop types this himself in real life
        Path(cfg["config"]).write_text(json.dumps(c))
    return w, store, clock


def outbox(tmp_path, box="out"):
    return sorted((tmp_path / "mbox" / "W4ERJ" / box).glob("*.b2f"))


def connects(tmp_path):
    p = tmp_path / "mbox" / "connects.log"
    return p.read_text().splitlines() if p.exists() else []


def run(coro):
    return asyncio.run(coro)


def test_ensure_config_writes_call_and_grid_but_no_password(tmp_path):
    w, _, _ = make(tmp_path, password=None)
    w.ensure_config()
    c = json.loads((tmp_path / "pat" / "config.json").read_text(encoding="utf-8"))
    assert c["mycall"] == "W4ERJ" and c["locator"] == "EM93cs" and c["secure_login_password"] == ""
    s = w.status()
    assert s["ready"] is False and "password" in s["why"]


def test_never_connects_without_a_password(tmp_path):
    """Pat with no password offers to activate a NEW account and loops on its prompt: never go there."""
    w, store, clock = make(tmp_path, password=None)
    w.ensure_config()
    store.add_message("K4ABC", "W4ERJ", "call me", "JS8")
    clock.t += 3 * 3600
    r = run(w.run())
    assert r["ok"] is False and "password" in r["why"]
    assert connects(tmp_path) == [] and outbox(tmp_path) == []


def test_waits_then_sends_one_digest_send_only(tmp_path):
    w, store, clock = make(tmp_path)
    store.add_message("K4ABC", "W4ERJ", "CALL ME 7.078 AT 0100Z", "JS8")
    store.add_message("N3HAM", "W4ERJ-10", "hi rich", "APRS")
    store.add_message("W4ERJ", "K4ABC", "not for the sysop", "APRS")
    clock.t += 60 * 60  # 1 h: too early
    assert run(w.run())["sent"] == 0 and connects(tmp_path) == []
    clock.t += 61 * 60  # past 2 h
    r = run(w.run())
    assert r["ok"] and r["sent"] == 2
    sent = outbox(tmp_path, "sent")
    assert len(sent) == 1 and outbox(tmp_path) == []
    text = sent[0].read_text()
    assert "To: W4ERJ" in text and "K4ABC" in text and "CALL ME 7.078" in text and "N3HAM" in text
    assert "not for the sysop" not in text
    assert len(connects(tmp_path)) == 1 and "send_only=True" in connects(tmp_path)[0]
    # each message is handed over once; still unread in the console
    rows = {m["frm"]: m for m in store.all_messages()}
    assert rows["K4ABC"]["winlink"].startswith("sent") and rows["K4ABC"]["read"] == 0
    assert run(w.run())["sent"] == 0 and len(connects(tmp_path)) == 1


def test_read_messages_are_not_escalated(tmp_path):
    w, store, clock = make(tmp_path)
    i = store.add_message("K4ABC", "W4ERJ", "seen it", "JS8")
    store.mark_read(i)
    clock.t += 3 * 3600
    assert run(w.run())["sent"] == 0 and connects(tmp_path) == []


def test_failed_connect_keeps_the_message_queued_and_retries_without_recomposing(tmp_path, monkeypatch):
    w, store, clock = make(tmp_path)
    store.add_message("K4ABC", "W4ERJ", "call me", "JS8")
    clock.t += 3 * 3600
    monkeypatch.setenv("FAKEPAT_FAIL", "1")
    r = run(w.run())
    assert r["ok"] is False and "no such host" in r["why"]
    assert len(outbox(tmp_path)) == 1
    assert store.all_messages()[0]["winlink"] == "queued"
    monkeypatch.delenv("FAKEPAT_FAIL")
    clock.t += w.retry_s + 1
    r = run(w.run())
    assert r["ok"] and len(outbox(tmp_path, "sent")) == 1 and outbox(tmp_path) == []
    assert store.all_messages()[0]["winlink"].startswith("sent")


def test_force_sends_now_and_test_message(tmp_path):
    w, store, clock = make(tmp_path)
    store.add_message("K4ABC", "W4ERJ", "fresh one", "JS8")
    assert run(w.run(force=True))["sent"] == 1
    r = run(w.test())
    assert r["ok"]
    assert any("Subject: HAMLET W4ERJ: test" in p.read_text() for p in outbox(tmp_path, "sent"))


def test_disabled_does_nothing(tmp_path):
    w, store, clock = make(tmp_path, enabled=False)
    store.add_message("K4ABC", "W4ERJ", "x", "JS8")
    clock.t += 3 * 3600
    assert run(w.run())["ok"] is False and connects(tmp_path) == []


@pytest.mark.parametrize("url", ["varahf:///K4XYZ", "ax25:///W4XYZ-10", "ardop:///K4XYZ"])
def test_radio_transports_are_refused_until_the_guard_handles_them(tmp_path, url):
    """Over RF Pat would key the radio without the Part 97 guard: only internet (telnet) for now."""
    w, store, clock = make(tmp_path, connect=url)
    assert w.status()["ready"] is False and "telnet" in w.status()["why"]
    store.add_message("K4ABC", "W4ERJ", "x", "JS8")
    clock.t += 3 * 3600
    assert run(w.run())["ok"] is False and connects(tmp_path) == []


def test_status_reports_pending_and_last(tmp_path):
    w, store, clock = make(tmp_path)
    store.add_message("K4ABC", "W4ERJ", "x", "JS8")
    s = w.status()
    assert s["ready"] and s["waiting"] == 1 and s["to"] == "W4ERJ" and s["after_min"] == 120
    clock.t += 3 * 3600
    run(w.run())
    s = w.status()
    assert s["waiting"] == 0 and s["last_ok"] and s["handed"] == 1



def test_pat_command_keeps_windows_backslashes(monkeypatch):
    from hamlet import winlink
    monkeypatch.setattr(winlink.os, "name", "nt")
    assert winlink._split_cmd(r'"C:\Program Files\pat\pat.exe"') == [r"C:\Program Files\pat\pat.exe"]
    assert winlink._split_cmd(r"C:\Python\python.exe C:\x\fakepat.py") == [r"C:\Python\python.exe", r"C:\x\fakepat.py"]
    assert winlink._split_cmd(["a b", "c"]) == ["a b", "c"]
