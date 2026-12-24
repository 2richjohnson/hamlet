from pathlib import Path

from hamlet.config import load_config
from hamlet.setupcmd import Setup


class FakeSys:
    def __init__(self, linger="no", have=("direwolf", "rigctld")):
        self.cmds, self.linger, self.have = [], linger, have

    def run(self, *cmd):
        self.cmds.append(" ".join(cmd))
        if cmd[:2] == ("loginctl", "show-user"):
            return 0, f"Linger={self.linger}"
        if cmd[:3] == ("systemctl", "--user", "show-environment"):
            return 0, "PATH=/usr/bin"
        return 0, ""

    def which(self, name):
        return f"/usr/bin/{name}" if name in self.have else None


def mk(tmp_path, **kw):
    sysops = FakeSys(**kw)
    s = Setup(data=tmp_path / "data", unit_dir=tmp_path / "units", hamlet_bin="/home/u/.local/bin/hamlet",
              sysops=sysops, groups={"audio", "dialout"}, out=lambda *a: None)
    return s, sysops


def test_fresh_setup_writes_starter_config_and_hamlet_service(tmp_path):
    s, sysops = mk(tmp_path)
    report = s.run()
    cfg = load_config(tmp_path / "data/hamlet.toml")
    assert cfg.call == "N0CALL" and cfg.listen_only and cfg.channels == []
    assert cfg.system["manage"] == "systemd-user"
    unit = (tmp_path / "units/hamlet.service").read_text()
    assert "ExecStart=/home/u/.local/bin/hamlet run --data " + str(tmp_path / "data") in unit
    assert "Restart=always" in unit
    assert (tmp_path / "units/direwolf.service").exists()
    assert any("enable --now hamlet" in c for c in sysops.cmds)
    assert not any("enable --now direwolf" in c for c in sysops.cmds)  # no radios yet: Direwolf waits
    assert "sudo loginctl enable-linger" in report
    assert (tmp_path / "data/site.txt").exists()


def test_existing_config_is_kept_and_direwolf_started_when_it_has_channels(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))  # direwolf.conf goes to ~/direwolf.conf
    data = tmp_path / "data"
    data.mkdir()
    (data / "site.txt").write_text("=== root\nHi\n")
    (data / "hamlet.toml").write_text('[station]\ncall = "W4ERJ"\n\n[web]\nport = 8090\n\n[[channel]]\nkey = "aprs"\n'
                                      'kind = "aprs"\nport = 0\ncall = "W4ERJ-10"\naudio = "plughw:CARD=X,DEV=0"\n'
                                      'ptt = "CM108"\n')
    s, sysops = mk(tmp_path, linger="yes")
    report = s.run()
    cfg = load_config(data / "hamlet.toml")
    assert cfg.call == "W4ERJ" and cfg.system["manage"] == "systemd-user"  # [system] added, rest kept
    assert "MYCALL W4ERJ-10" in Path(cfg.system["direwolf_conf"]).expanduser().read_text()
    assert any("enable --now direwolf" in c for c in sysops.cmds)
    assert "enable-linger" not in report


def test_missing_direwolf_and_groups_are_reported(tmp_path):
    s, sysops = mk(tmp_path, have=())
    s.groups = set()
    report = s.run()
    assert "sudo apt install direwolf" in report and "usermod -aG" in report


def test_dry_run_changes_nothing(tmp_path):
    s, sysops = mk(tmp_path)
    s.dry_run = True
    s.run()
    assert not (tmp_path / "data").exists() and not (tmp_path / "units").exists()
    assert not any("enable" in c for c in sysops.cmds)


def test_setup_on_a_pi_fetches_the_ready_made_helpers_and_lists_their_libraries(tmp_path, monkeypatch):
    """To-do 48 part 2: JF8Call and XARA come with HAMLET, so a new station never sees an Install button for them."""
    from hamlet import helpers as H
    from hamlet import pkghelper as P
    from hamlet.setupcmd import Setup
    got = []
    monkeypatch.setattr(H, "find", lambda name, cfg=None: None)
    monkeypatch.setattr(H, "install_prebuilt", lambda p, data, **kw: got.append(p.name) or f"/home/u/bin/{p.name}")
    monkeypatch.setattr(H, "missing_packages", lambda pkgs, run=None: [x for x in pkgs if x in ("libqt6core6t64", "libasound2t64")])
    monkeypatch.setattr(P, "available", lambda run=None: {"ok": False, "why": "not set up"})
    s = Setup(data=tmp_path / "data", unit_dir=tmp_path / "units", hamlet_bin="/home/u/.local/bin/hamlet",
              sysops=FakeSys(), groups={"audio", "dialout"}, out=lambda *a: None, helpers=True, tag="debian13-arm64")
    report = s.run()
    assert got == ["jf8call", "xara"]
    assert "sudo apt install -y libqt6core6t64 libasound2t64" in report
    assert "hamlet setup packages" in report


def test_setup_elsewhere_skips_the_helpers(tmp_path, monkeypatch):
    from hamlet import helpers as H
    from hamlet.setupcmd import Setup
    monkeypatch.setattr(H, "install_prebuilt", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no download")))
    s = Setup(data=tmp_path / "data", unit_dir=tmp_path / "units", hamlet_bin="/x/hamlet", sysops=FakeSys(),
              groups={"audio", "dialout"}, out=lambda *a: None, helpers=True, tag="")
    assert "JF8Call" not in s.run()
