"""Radios page: view and edit the station's radios, then apply safely.

hamlet.toml stays the single source of truth. Apply = validate -> back up -> write hamlet.toml ->
regenerate direwolf.conf (and the rigctld unit) -> restart -> verify -> roll everything back on failure.
"""
from __future__ import annotations

import asyncio
import re
import shutil
from pathlib import Path

from .config import Config, ConfigError, parse_config
from .config_edit import set_channel_fields, set_table_fields
from .direwolf import MODEMS, direwolf_conf
from .rig import MODES, PRESETS

BAUDS = (4800, 9600, 19200, 38400, 57600, 115200)
CHANNEL_FIELDS = ("name", "call", "freq", "modem", "audio", "ptt", "path")
RIG_FIELDS = ("name", "channel", "model", "device", "baud", "max_watts", "options")


def radios_view(cfg: Config) -> dict:
    chans = []
    for c in cfg.channels:
        d = {"key": c.key, "kind": c.kind, "port": c.port, "name": c.name, "call": c.call, "freq": c.freq,
             "modem": c.modem, "audio": c.audio, "ptt": c.ptt, "path": list(c.path)}
        chans.append(d)
    r = cfg.rig
    rig = {"name": r.get("name", ""), "channel": r.get("channel", ""), "model": r.get("model", 0),
           "device": r.get("device", ""), "baud": r.get("baud", 38400), "max_watts": r.get("max_watts", 100),
           "options": r.get("options", ""), "port": r.get("port", 4532),
           "presets": [{"label": l, "hz": hz, "mode": m} for l, hz, m in (r.get("presets") or PRESETS)]}
    return {"channels": chans, "rig": rig if r else None, "managed": cfg.system.get("manage") == "systemd-user",
            "listen_only": cfg.listen_only, "modes": list(MODES), "modems": sorted(MODEMS), "bauds": list(BAUDS)}


def apply_edit(text: str, edit: dict) -> str:
    """Return new hamlet.toml text for an edit from the Radios page. Raises ConfigError if it isn't sound."""
    old = parse_config(text)
    for c in edit.get("channels", []):
        try:
            ch = old.channel(c["key"])
        except KeyError:
            raise ConfigError(f"no channel {c.get('key')}")
        fields = {}
        for f in CHANNEL_FIELDS:
            if f not in c or (f == "path" and ch.kind != "aprs") or (f == "modem" and ch.kind == "js8"):
                continue
            v = c[f]
            v = [p.strip().upper() for p in v if p.strip()] if f == "path" else v
            v = v.strip().upper() if f == "call" else (v.strip() if isinstance(v, str) else v)
            if f == "modem":
                v = int(v)
                if v not in MODEMS:
                    raise ConfigError(f"{ch.name}: modem must be one of {sorted(MODEMS)}")
            if f == "audio" and ch.kind != "js8" and not v:
                raise ConfigError(f"{ch.name}: audio device is required")
            if v != getattr(ch, f):
                fields[f] = v
        if fields:
            text = set_channel_fields(text, ch.key, fields)
    r = edit.get("rig")
    if r is not None:
        keys = [c.key for c in old.channels]
        if r.get("channel") and r["channel"] not in keys:
            raise ConfigError(f"radio control: channel must be one of {', '.join(keys)}")
        if r.get("baud") and int(r["baud"]) not in BAUDS:
            raise ConfigError(f"radio control: baud must be one of {', '.join(map(str, BAUDS))}")
        if r.get("max_watts") and not 1 <= float(r["max_watts"]) <= 1500:
            raise ConfigError("radio control: max watts must be 1-1500")
        if r.get("model") and int(r["model"]) <= 0:
            raise ConfigError("radio control: Hamlib model is a positive number (e.g. 1035 for FT-991)")
        if r.get("options") and not re.fullmatch(r"[\w=.,:/ -]*", r["options"]):
            raise ConfigError("radio control: options may only contain letters, digits and = . , : / -")
        presets = []
        for p in r.get("presets", []):
            hz, mode, label = int(p.get("hz", 0)), str(p.get("mode", "")).upper(), str(p.get("label", "")).strip()
            if not label or not 1_800_000 <= hz <= 450_000_000:
                raise ConfigError(f"preset '{label}': needs a label and a frequency between 1.8 and 450 MHz")
            if mode not in MODES:
                raise ConfigError(f"preset '{label}': mode must be one of {', '.join(MODES)}")
            presets.append([label, hz, mode])
        fields = {}
        for f in RIG_FIELDS:
            if f in r and r[f] not in ("", None, 0):
                v = r[f]
                v = int(v) if f in ("model", "baud") else (float(v) if f == "max_watts" else str(v).strip())
                if old.rig.get(f) != v:
                    fields[f] = v
        cur = [list(p) for p in (old.rig.get("presets") or PRESETS)]
        if presets != cur:
            fields["presets"] = presets
        if fields:
            text = set_table_fields(text, "rig", fields)
    new = parse_config(text)  # the whole file must still load
    direwolf_conf(new)  # and still make a valid direwolf.conf
    return text


def rigctld_unit(rig: dict) -> str | None:
    if not (rig.get("model") and rig.get("device")):
        return None
    opts = f" -C {rig['options']}" if rig.get("options") else ""
    return f"""[Unit]
Description=Hamlib rigctld for {rig.get('name') or 'radio'} (HAMLET)
Before=direwolf.service

[Service]
ExecStart=/usr/bin/rigctld -m {int(rig['model'])} -r {rig['device']} -s {int(rig.get('baud', 38400))} -T 127.0.0.1 -t {int(rig.get('port', 4532))}{opts}
Restart=always
RestartSec=5

[Install]
WantedBy=default.target
"""


class SystemOps:
    async def run(self, *cmd: str) -> tuple[int, str]:
        p = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        out, _ = await p.communicate()
        return p.returncode, out.decode(errors="replace").strip()

    async def port_open(self, port: int) -> bool:
        try:
            _, w = await asyncio.wait_for(asyncio.open_connection("127.0.0.1", port), 3)
            w.close()
            return True
        except (OSError, asyncio.TimeoutError):
            return False


class Applier:
    def __init__(self, cfg: Config, sysops=None, unit_dir: Path | None = None, settle_s: float = 6):
        self.cfg, self.sys, self.settle_s = cfg, sysops or SystemOps(), settle_s
        self.unit_dir = unit_dir or Path.home() / ".config/systemd/user"

    def _files(self, new_text: str) -> dict[Path, str]:
        new = parse_config(new_text, self.cfg.path)
        files = {self.cfg.path: new_text}
        if new.system.get("manage") == "systemd-user":
            files[Path(new.system.get("direwolf_conf", "~/direwolf.conf")).expanduser()] = direwolf_conf(new)
            unit = rigctld_unit(new.rig)
            if unit:
                files[self.unit_dir / "rigctld.service"] = unit
        return files

    async def apply(self, edit: dict) -> dict:
        if self.cfg.path is None:
            return {"ok": False, "message": "this station has no hamlet.toml path"}
        old_text = self.cfg.path.read_text()
        try:
            new_text = apply_edit(old_text, edit)
        except ConfigError as e:
            return {"ok": False, "message": str(e)}
        if new_text == old_text:
            return {"ok": True, "changed": False, "message": "No changes."}
        files = self._files(new_text)
        backup = {p: (p.read_text() if p.exists() else None) for p in files}
        changed = {p for p, t in files.items() if backup[p] != t}
        for p in changed:
            if backup[p] is not None:
                shutil.copyfile(p, p.with_name(p.name + ".bak"))
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name(p.name + ".tmp")
            tmp.write_text(files[p])
            tmp.replace(p)
        managed = parse_config(new_text).system.get("manage") == "systemd-user"
        if not managed:
            return {"ok": True, "changed": True, "restart_self": False,
                    "message": "Saved hamlet.toml. This station isn't set to manage services, so run "
                               "`hamlet direwolf-conf > direwolf.conf`, restart Direwolf and HAMLET yourself."}
        err = await self._restart(changed)
        if err is None:
            return {"ok": True, "changed": True, "restart_self": True,
                    "message": "Applied. Direwolf is back up; HAMLET is restarting to load the new settings."}
        for p, t in backup.items():  # roll back every file we touched
            if p in changed:
                if t is None:
                    p.unlink(missing_ok=True)
                else:
                    p.write_text(t)
        await self._restart(changed)
        return {"ok": False, "message": f"{err} Nothing was kept: the previous settings were rolled back."}

    async def _restart(self, changed: set[Path]) -> str | None:
        unit_changed = any(p.name == "rigctld.service" for p in changed)
        if unit_changed:
            await self.sys.run("systemctl", "--user", "daemon-reload")
            await self.sys.run("systemctl", "--user", "restart", "rigctld")
        await self.sys.run("systemctl", "--user", "restart", "direwolf")
        await asyncio.sleep(self.settle_s)
        rc, out = await self.sys.run("systemctl", "--user", "is-active", "direwolf")
        if rc != 0 or out != "active" or not await self.sys.port_open(self.cfg.kiss_port):
            _, log = await self.sys.run("journalctl", "--user", "-u", "direwolf", "-n", "8", "--no-pager", "-o", "cat")
            hint = " ".join(ln for ln in log.splitlines() if re.search(r"(?i)error|could not|fail", ln))[:300]
            return f"Direwolf didn't come back up{': ' + hint if hint else ''}."
        return None
