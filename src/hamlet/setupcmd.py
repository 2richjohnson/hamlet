"""`hamlet setup`: turn a fresh Linux install into a running station.

    sudo apt install direwolf libhamlib-utils pipx
    pipx install hamlet-radio
    hamlet setup            # then finish in the browser

Writes a starter hamlet.toml (receive-only, N0CALL) if there isn't one, user systemd services for HAMLET
and Direwolf, starts HAMLET, and prints anything that needs sudo (it never runs sudo itself).
"""
from __future__ import annotations

import getpass
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

from .config import load_config
from .config_edit import set_table_fields
from .direwolf import direwolf_conf

EXAMPLES = Path(__file__).parent / "examples"


class SystemOps:
    def run(self, *cmd: str) -> tuple[int, str]:
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return p.returncode, (p.stdout + p.stderr).strip()
        except (OSError, subprocess.TimeoutExpired) as e:
            return 127, str(e)

    def which(self, name: str) -> str | None:
        return shutil.which(name) or (f"/usr/bin/{name}" if Path(f"/usr/bin/{name}").exists() else None)


def hamlet_service(hamlet_bin: str, data: Path) -> str:
    return f"""[Unit]
Description=HAMLET station + console
After=direwolf.service network-online.target

[Service]
ExecStart={hamlet_bin} run --data {data}
Restart=always
RestartSec=5

[Install]
WantedBy=default.target
"""


def direwolf_service(direwolf_bin: str, conf: str) -> str:
    from .direwolf import unit_text
    return unit_text(direwolf_bin, conf)


def lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.0.2.1", 9))  # no packet is sent; just picks the outgoing interface
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "localhost"


class Setup:
    def __init__(self, data: Path, unit_dir: Path | None = None, hamlet_bin: str | None = None, sysops=None,
                 groups: set[str] | None = None, dry_run: bool = False, out=print, helpers: bool | None = None,
                 tag: str | None = None):
        self.data, self.dry_run, self.out = Path(data), dry_run, out
        # Ready-made JF8Call/XARA come with HAMLET on a Pi (helpers.py). None = when real (not with test sysops).
        self.helpers = (sysops is None) if helpers is None else helpers
        self.tag = tag
        self.unit_dir = unit_dir or Path.home() / ".config/systemd/user"
        self.sys = sysops or SystemOps()
        self.hamlet_bin = hamlet_bin or self.sys.which("hamlet") or os.path.abspath(sys.argv[0])
        if groups is None:
            import grp  # Unix only; `hamlet setup` is the Linux path (Windows uses the installer)
            groups = {grp.getgrgid(g).gr_name for g in os.getgroups()}
        self.groups = groups
        self.todo: list[str] = []

    def _write(self, path: Path, text: str) -> None:
        if path.exists() and path.read_text() == text:
            self.out(f"  unchanged  {path}")
            return
        self.out(f"  {'would write' if self.dry_run else 'wrote'}  {path}")
        if self.dry_run:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            shutil.copyfile(path, path.with_name(path.name + ".bak"))
        path.write_text(text)

    def run(self) -> str:
        user = getpass.getuser()
        self.out("HAMLET setup\n")
        # 1. prerequisites
        dw = self.sys.which("direwolf")
        if not dw:
            self.todo.append("Install Direwolf (and Hamlib for radio control):\n    sudo apt install direwolf libhamlib-utils")
        if not self.sys.which("rigctld"):
            self.out("  note: rigctld (Hamlib) not found; only needed for CAT radio control: sudo apt install libhamlib-utils")
        missing = {"audio", "dialout"} - self.groups
        if missing:
            self.todo.append(f"Let your user reach sound cards and serial ports, then log out and back in:\n"
                             f"    sudo usermod -aG {','.join(sorted(missing | {'plugdev'}))} {user}")
        rc, _ = self.sys.run("systemctl", "--user", "show-environment")
        if rc != 0:
            self.todo.append("No systemd user session found. Run HAMLET by hand instead: hamlet run")
        # 2. config
        toml = self.data / "hamlet.toml"
        if toml.exists():
            text = toml.read_text()
            cfg = load_config(toml)
            if cfg.system.get("manage") != "systemd-user":
                self._write(toml, set_table_fields(text, "system", {"manage": "systemd-user",
                                                                    "direwolf_conf": "~/direwolf.conf"}))
        else:
            self._write(toml, (EXAMPLES / "starter.toml").read_text())
        site = self.data / "site.txt"
        if not site.exists():
            self._write(site, (EXAMPLES / "site.txt").read_text())
        cfg = load_config(toml) if toml.exists() else None
        conf = (cfg.system.get("direwolf_conf") if cfg else None) or "~/direwolf.conf"
        has_radios = bool(cfg and any(c.uses_direwolf for c in cfg.channels))
        if has_radios:
            from .audio_share import asound_block, merge_asoundrc, shared
            if shared(cfg):
                asoundrc = Path("~/.asoundrc").expanduser()
                self._write(asoundrc, merge_asoundrc(asoundrc.read_text() if asoundrc.exists() else "",
                                                     asound_block(cfg)))
            from .direwolf import direwolf_confs, instance_units
            for p, text in direwolf_confs(cfg):  # one, or one per radio
                self._write(p, text)
            extra = instance_units(cfg, self.unit_dir) if has_radios else {}
            for p, text in extra.items():
                self._write(p, text)
        # 2b. helper programs for JS8 and VARA HF: ready-made on a Pi, so there's no separate install later
        if self.helpers:
            self._helper_programs()
        # 3. services
        self._write(self.unit_dir / "hamlet.service", hamlet_service(self.hamlet_bin, self.data))
        self._write(self.unit_dir / "direwolf.service",
                    direwolf_service(dw or "/usr/bin/direwolf", str(Path(conf).expanduser())))
        if not self.dry_run and rc == 0:
            self.sys.run("systemctl", "--user", "daemon-reload")
            if has_radios and dw:
                self.sys.run("systemctl", "--user", "enable", "--now", "direwolf")
                for p in extra:
                    self.sys.run("systemctl", "--user", "enable", "--now", p.stem)
            else:
                self.sys.run("systemctl", "--user", "enable", "direwolf")  # starts with the first radio you add
            self.sys.run("systemctl", "--user", "enable", "--now", "hamlet")
            self.sys.run("systemctl", "--user", "restart", "hamlet")
        _, linger = self.sys.run("loginctl", "show-user", user, "-p", "Linger")
        if "Linger=yes" not in linger:
            self.todo.append(f"Keep the station running when you're not logged in (and after a reboot):\n"
                             f"    sudo loginctl enable-linger {user}")
        # 4. report
        port = cfg.web_port if cfg else 8090
        lines = ["", f"Console: http://{lan_ip()}:{port}   (open it from any phone or PC on your network)"]
        if not has_radios:
            lines.append("Finish in the browser: callsign, then Radios -> add your radio(s).")
        if self.todo:
            lines += ["", "Still to do (these need sudo, so HAMLET leaves them to you):"]
            lines += [f"  {i}. {t}" for i, t in enumerate(self.todo, 1)]
        report = "\n".join(lines)
        self.out(report)
        return report


    def _helper_programs(self) -> None:
        from . import helpers as H
        from . import pkghelper as P
        tag = self.tag if self.tag is not None else H.platform_tag()
        need: list[str] = []
        for name in ("jf8call", "xara"):
            p = H.prebuilt(name, tag)
            if p is None:
                continue
            have = H.find(name)
            if have:
                self.out(f"  have       {have}")
            elif self.dry_run:
                self.out(f"  would get  {name} {p.version} ({p.size / H.MB:.1f} MB, ready-made for this Pi)")
            else:
                try:
                    path = H.install_prebuilt(p, self.data, log=lambda s: None)
                    self.out(f"  got        {path} ({name} {p.version})")
                except H.HelperError as e:
                    self.out(f"  note: {name} wasn't downloaded ({e}); the console can try again later")
                    continue
            need += [x for x in H.missing_packages(p.runtime, self.sys_run) if x not in need]
        if need:
            self.todo.append("Libraries for JS8 and VARA HF (JF8Call and XARA):\n    " + P.sudo_command(need))
        if not P.available(self.sys_run)["ok"] and (need or tag):
            self.todo.append("Optional: let the console install the packages its modes need with a button "
                             "(fldigi, libraries), so you won't need SSH for them later:\n    hamlet setup packages")

    def sys_run(self, cmd, **kw):
        """subprocess.run-shaped, through SystemOps (so tests can fake it)."""
        import types
        rc, out = self.sys.run(*cmd)
        return types.SimpleNamespace(returncode=rc, stdout=out, stderr="")


def setup_portable(data: Path, programs: Path | None = None, dry_run: bool = False, out=print) -> Path:
    """Windows / macOS: no systemd. A starter config in supervisor mode; HAMLET runs its helpers itself."""
    data = Path(data)
    toml = data / "hamlet.toml"
    if not dry_run:
        data.mkdir(parents=True, exist_ok=True)
    if toml.exists():
        out(f"kept existing {toml}")
    else:
        text = (EXAMPLES / "starter.toml").read_text()
        fields = {"manage": "supervisor", "direwolf_conf": (data / "direwolf.conf").as_posix()}
        if programs:
            fields["programs_dir"] = Path(programs).as_posix()
        text = set_table_fields(text, "system", fields)
        text = text.replace('manage = "supervisor"  # HAMLET writes', 'manage = "supervisor"  # HAMLET runs Direwolf/rigctld itself and writes')
        if not dry_run:
            toml.write_text(text)
        out(f"{'would write' if dry_run else 'wrote'} {toml}")
    site = data / "site.txt"
    if not site.exists() and not dry_run:
        site.write_text((EXAMPLES / "site.txt").read_text())
    out("Start HAMLET, then finish in the browser: callsign, then Radios -> add your radio(s).")
    return toml
