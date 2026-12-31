"""Radios page: view and edit the station's radios, then apply safely.

hamlet.toml stays the single source of truth. Apply = validate -> back up -> write hamlet.toml ->
regenerate direwolf.conf (and the rigctld unit) -> restart -> verify -> roll everything back on failure.
"""
from __future__ import annotations

import asyncio
import re
import shutil
import sys
from pathlib import Path

from .config import Config, ConfigError, parse_config
from .config import _CALL
from .config_edit import append_channel, remove_channel, set_channel_fields, set_table_fields
from .direwolf import MODEMS, direwolf_conf, direwolf_confs, instance_units, stale_units
from .rig import MODES, PRESETS

BAUDS = (4800, 9600, 19200, 38400, 57600, 115200)
ADD_KINDS = {  # what the "Add a radio" form offers -> (channel kind, modem, suggested SSID)
    "aprs": ("aprs", 1200, 10), "vhf": ("packet", 1200, 7), "hf": ("packet", 300, 7),
    "vara": ("vara", 0, 0),  # VARA HF through XARA: the plain callsign, like Winlink/VarAC stations
    "fldigi": ("keyboard", 0, 0),  # PSK31 / Olivia / RTTY... through fldigi: the plain callsign
    "js8": ("js8", 0, 0),  # JS8 through JF8Call (headless, HAMLET runs it) or the ham's own JS8Call
}
CHANNEL_FIELDS = ("name", "call", "freq", "modem", "audio", "ptt", "path", "bw", "preset", "carrier", "width")
RIG_FIELDS = ("name", "channel", "model", "device", "baud", "max_watts", "options")


def radios_view(cfg: Config) -> dict:
    chans = []
    for c in cfg.channels:
        from .onair import WIDTH_DEFAULT
        d = {"key": c.key, "kind": c.kind, "port": c.port, "name": c.name, "call": c.call, "freq": c.freq,
             "modem": c.modem, "audio": c.audio, "ptt": c.ptt, "path": list(c.path),
             "width": c.width, "width_default": WIDTH_DEFAULT.get(c.kind, 0)}
        if c.kind == "vara":
            d["bw"] = c.bw
        if c.kind == "keyboard":
            d.update(preset=c.preset, carrier=c.carrier)
        chans.append(d)
    r = cfg.rig
    rig = {"name": r.get("name", ""), "channel": r.get("channel", ""), "model": r.get("model", 0),
           "device": r.get("device", ""), "baud": r.get("baud", 38400), "max_watts": r.get("max_watts", 100),
           "options": r.get("options", ""), "port": r.get("port", 4532),
           "presets": [{"label": l, "hz": hz, "mode": m} for l, hz, m in (r.get("presets") or PRESETS)]}
    station = {"call": cfg.call, "grid": cfg.grid, "sysop": cfg.sysop, "lat": cfg.lat, "lon": cfg.lon,
               "listen_only": cfg.listen_only}
    return {"station": station, "channels": chans, "rig": rig if r else None, "first_run": cfg.call == "N0CALL",
            "managed": cfg.system.get("manage") in ("systemd-user", "supervisor"), "platform": sys.platform,
            "listen_only": cfg.listen_only, "modes": list(MODES), "modems": sorted(MODEMS), "bauds": list(BAUDS),
            "default_presets": [{"label": l, "hz": hz, "mode": m} for l, hz, m in PRESETS],
            "keyboard_modes": _keyboard_modes()}


def _keyboard_modes() -> list[dict]:
    from .keyboard import MODES as KM
    return [{"key": k, "label": m.label, "bw": m.bw} for k, m in KM.items() if not m.rx_only]


def apply_edit(text: str, edit: dict) -> str:
    """Return new hamlet.toml text for an edit from the Radios page. Raises ConfigError if it isn't sound."""
    old = parse_config(text)
    st = edit.get("station")
    if st:
        fields = {}
        if "call" in st:
            call = str(st["call"]).strip().upper()
            if not re.fullmatch(r"[A-Z0-9]{3,7}", call) or not re.search(r"\d", call):
                raise ConfigError(f"station callsign '{call}' doesn't look right (no SSID here, e.g. W4ERJ)")
            fields["call"] = call
        for f in ("grid", "sysop"):
            if f in st:
                fields[f] = str(st[f] or "").strip()
        if fields.get("grid") and not re.fullmatch(r"[A-Ra-r]{2}\d{2}([A-Xa-x]{2})?", fields["grid"]):
            raise ConfigError(f"grid '{fields['grid']}' isn't a Maidenhead locator (e.g. EM93 or EM93cs)")
        for f in ("lat", "lon"):
            if st.get(f) not in (None, ""):
                fields[f] = float(st[f])
        if "listen_only" in st:
            fields["listen_only"] = bool(st["listen_only"])
        cur = {"call": old.call, "grid": old.grid, "sysop": old.sysop, "lat": old.lat, "lon": old.lon,
               "listen_only": old.listen_only}
        fields = {k: v for k, v in fields.items() if cur.get(k) != v}
        if fields:
            text = set_table_fields(text, "station", fields)
        call = fields.get("call", old.call)
        if call == "N0CALL" and not fields.get("listen_only", old.listen_only):
            raise ConfigError("set your callsign before turning transmit on")
    for key in edit.get("remove", []):
        try:
            text = remove_channel(text, key)
        except KeyError:
            raise ConfigError(f"no channel {key} to remove")
    for c in edit.get("channels", []):
        if c.get("key") in edit.get("remove", []):
            continue
        try:
            ch = old.channel(c["key"])
        except KeyError:
            raise ConfigError(f"no channel {c.get('key')}")
        fields = {}
        for f in CHANNEL_FIELDS:
            if f not in c or (f == "path" and ch.kind != "aprs") or (f == "modem" and not ch.uses_direwolf) \
                    or (f == "bw" and ch.kind != "vara") or (f in ("preset", "carrier") and ch.kind != "keyboard"):
                continue
            if f == "preset":
                from .keyboard import MODES as KM
                if c[f] not in KM:
                    raise ConfigError(f"{ch.name}: mode must be one of {', '.join(KM)}")
                if ch.preset in KM and KM[ch.preset].rx_only and not KM[c[f]].rx_only:
                    continue  # a decode-only mode (CW) isn't in the form's list: keep it, never make it a sending one
                if c[f] != ch.preset:
                    fields["preset"] = c[f]
                continue
            if f == "carrier":
                if not 200 <= int(c[f]) <= 2800:
                    raise ConfigError(f"{ch.name}: audio offset must be 200-2800 Hz")
                if int(c[f]) != ch.carrier:
                    fields["carrier"] = int(c[f])
                continue
            if f == "width":
                w = int(c[f] or 0)
                if w and not 200 <= w <= 4000:
                    raise ConfigError(f"{ch.name}: filter width must be 200-4000 Hz (empty = the mode's default)")
                if w != ch.width:
                    fields["width"] = w
                continue
            if f == "bw":
                if int(c[f]) not in (500, 2300, 2750):
                    raise ConfigError(f"{ch.name}: VARA bandwidth must be 500, 2300 or 2750")
                if int(c[f]) != ch.bw:
                    fields["bw"] = int(c[f])
                continue
            v = c[f]
            v = [p.strip().upper() for p in v if p.strip()] if f == "path" else v
            v = v.strip().upper() if f == "call" else (v.strip() if isinstance(v, str) else v)
            if f == "modem":
                v = int(v)
                if v not in MODEMS:
                    raise ConfigError(f"{ch.name}: modem must be one of {sorted(MODEMS)}")
            if f == "audio" and ch.kind != "js8" and not v and not ch.remote:  # remote: sound card on another computer
                raise ConfigError(f"{ch.name}: audio device is required")
            if v != getattr(ch, f):
                fields[f] = v
        if fields:
            text = set_channel_fields(text, ch.key, fields)
    mid = parse_config(text)
    used_ports = {c.port for c in mid.channels}
    used_keys = {c.key for c in mid.channels}
    added: list[str] = []  # keys given to the new modes, in order ('@new:0' in radio control = the first)
    for a in edit.get("add", []):
        if a.get("kind") not in ADD_KINDS:
            raise ConfigError(f"new radio: kind must be one of {', '.join(ADD_KINDS)}")
        kind, modem, _ = ADD_KINDS[a["kind"]]
        key, n = a["kind"], 2
        while key in used_keys:
            key, n = f"{a['kind']}{n}", n + 1
        port = next(p for p in range(0, 64, 2) if p not in used_ports)
        added.append(key)
        used_keys.add(key)
        used_ports.add(port)
        name = str(a.get("name") or key).strip()
        driver = str(a.get("driver") or "jf8call") if kind == "js8" else ""
        if kind == "js8" and driver not in ("jf8call", "js8call"):
            raise ConfigError(f"{name}: JS8 program must be jf8call or js8call")
        if not a.get("audio") and driver != "js8call":  # JS8Call picks its own sound card
            raise ConfigError(f"{name}: pick the sound card this radio is connected to")
        call = str(a.get("call") or "").strip().upper()
        if not _CALL.match(call):
            raise ConfigError(f"{name}: callsign-SSID '{call}' doesn't look right (e.g. W4ERJ-10)")
        fields = {"key": key, "name": name, "kind": kind, "port": port, "call": call,
                  "freq": str(a.get("freq") or "").strip(), "modem": modem,
                  "audio": str(a.get("audio") or "").strip(), "ptt": str(a.get("ptt") or "").strip()}
        if kind == "js8":  # the JS8 program keys the radio itself, through rigctld
            del fields["modem"], fields["ptt"]
            fields["driver"] = driver
            if driver == "js8call":
                del fields["audio"]
                fields.update(host="127.0.0.1", api_port=2442)
        if kind == "vara":
            bw = int(a.get("bw") or 2300)
            if bw not in (500, 2300, 2750):
                raise ConfigError(f"{name}: VARA bandwidth must be 500, 2300 or 2750")
            used_api = {c.api_port for c in mid.channels if c.kind == "vara"}
            del fields["modem"]
            fields.update(bw=bw, api_port=next(p for p in range(8300, 8400, 10) if p not in used_api))
        if kind == "keyboard":
            from .keyboard import MODES as KM
            preset = str(a.get("preset") or "psk31")
            if preset not in KM:
                raise ConfigError(f"{name}: mode must be one of {', '.join(KM)}")
            used_api = {c.api_port for c in mid.channels if c.kind == "keyboard"}
            del fields["modem"]
            fields.update(preset=preset, api_port=next(p for p in range(7362, 7462, 10) if p not in used_api))
        if kind == "aprs":
            fields["path"] = [p.strip().upper() for p in a.get("path") or ["WIDE2-1"] if p.strip()]
        text = append_channel(text, fields)
    r = edit.get("rig")
    if r and str(r.get("channel") or "").startswith("@new:"):  # radio control for a mode added in this same Apply
        try:
            r = {**r, "channel": added[int(r["channel"][5:])]}
        except (ValueError, IndexError):
            raise ConfigError("radio control: its home mode isn't in this change any more") from None
    keys = [c.key for c in parse_config(text).channels]
    if old.rig and old.rig.get("channel") and old.rig["channel"] not in keys and not (r and r.get("channel") in keys):
        raise ConfigError("that channel is used by radio control: point radio control at another channel first")
    if r is not None:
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
    if new.call != "N0CALL":
        for c in new.channels:
            if c.call.split("-")[0] == "N0CALL":
                raise ConfigError(f"{c.name}: callsign is still {c.call}; use your own (e.g. {new.call}-{c.call.split('-')[1] if '-' in c.call else '10'})")
    if new.system.get("manage") == "systemd-user" and not rigctld_unit(new.rig or {}):
        # PTT over CAT needs rigctld, which HAMLET only runs once radio control is set up: Direwolf would sit on
        # 'Retrying Hamlib Rig open' and the change would roll back (a fresh FTDX10 station, 2026-12-28)
        before = {c.key: c.ptt for c in old.channels}
        for c in new.channels:
            if c.uses_direwolf and c.ptt.upper().startswith("RIG") and not before.get(c.key, "").upper().startswith("RIG"):
                raise ConfigError(f"{c.name}: push-to-talk 'CAT via rigctld' needs radio control. Press 'Add radio "
                                  "control' (model, CAT port, baud) before Apply, or choose PTT None for now.")
    direwolf_confs(new)  # and still make valid Direwolf configs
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
TimeoutStopSec=3

[Install]
WantedBy=default.target
"""


def fldigi_unit(cfg: Config, ch, exe: str = "/usr/bin/fldigi") -> str:
    from .keyboard import fldigi_cmd
    import shlex
    return f"""[Unit]
Description=fldigi for {ch.name} (HAMLET; runs on an invisible display, driven over XML-RPC)
After=sound.target rigctld.service

[Service]
ExecStart={shlex.join(fldigi_cmd(cfg, ch, exe, "/usr/bin/xvfb-run"))}
Restart=always
RestartSec=10
SuccessExitStatus=130 143

[Install]
WantedBy=default.target
"""


def xara_unit(cfg: Config, ch, exe: str = "%h/bin/xara") -> str:
    from .supervisor import xara_args
    import shlex
    return f"""[Unit]
Description=XARA VARA-compatible modem for {ch.name} (HAMLET)
After=sound.target rigctld.service
Wants=rigctld.service

[Service]
ExecStart={exe} {shlex.join(xara_args(cfg, ch))}
Restart=always
RestartSec=5
# XARA exits 130 when stopped: a Dashboard Go stopping it is not a failure
SuccessExitStatus=130 143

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
    def __init__(self, cfg: Config, sysops=None, unit_dir: Path | None = None, settle_s: float = 6,
                 supervisor=None):
        self.cfg, self.sys, self.settle_s = cfg, sysops or SystemOps(), settle_s
        self.supervisor = supervisor  # set when HAMLET itself runs the helper programs (Windows, macOS...)
        self.unit_dir = unit_dir or Path.home() / ".config/systemd/user"

    def _files(self, new_text: str) -> dict[Path, str]:
        new = parse_config(new_text, self.cfg.path)
        files = {self.cfg.path: new_text}
        if new.system.get("manage") in ("systemd-user", "supervisor") and any(c.uses_direwolf for c in new.channels):
            files.update(direwolf_confs(new))  # one Direwolf, or one per radio
            if new.system.get("manage") == "systemd-user":
                files.update(instance_units(new, self.unit_dir))
            from .audio_share import asound_block, merge_asoundrc, shared
            if shared(new):
                rc = Path("~/.asoundrc").expanduser()
                files[rc] = merge_asoundrc(rc.read_text() if rc.exists() else "", asound_block(new))
            unit = rigctld_unit(new.rig) if new.system.get("manage") == "systemd-user" else None
            if unit:
                files[self.unit_dir / "rigctld.service"] = unit
        if new.system.get("manage") == "systemd-user":
            for ch in (c for c in new.channels if not c.remote):  # remote modes: nothing to write here
                if ch.kind == "vara" and ch.driver == "xara":
                    exe = new.programs.get("xara") or "%h/bin/xara"
                    exe = exe.get("path") if isinstance(exe, dict) else exe
                    files[self.unit_dir / f"xara-{ch.key}.service"] = xara_unit(new, ch, exe)
                if ch.kind == "js8" and ch.driver == "jf8call" and ch.audio:  # set up by HAMLET (Add a radio)
                    from .audio_share import device_for, shared
                    from .hostos import is_alsa_name
                    from .jf8install import find, merge_settings, settings_path, unit_text
                    exe = find(new)
                    if exe:
                        files[self.unit_dir / "jf8call.service"] = unit_text(exe)
                    sp = settings_path()
                    audio = device_for(ch) if shared(new) and is_alsa_name(ch.audio) else ch.audio
                    files[sp] = merge_settings(sp.read_text(encoding="utf-8") if sp.exists() else "", new, ch, audio)
                if ch.kind == "keyboard" and ch.driver == "fldigi":
                    from .keyboard import fldigi_config_dir, fldigi_device, merge_fldigi_defaults
                    exe = new.programs.get("fldigi") or "/usr/bin/fldigi"
                    exe = exe.get("path") if isinstance(exe, dict) else exe
                    files[self.unit_dir / f"fldigi-{ch.key}.service"] = fldigi_unit(new, ch, exe)
                    defs = fldigi_config_dir(new, ch) / "fldigi_def.xml"
                    files[defs] = merge_fldigi_defaults(defs.read_text() if defs.exists() else "", ch.call,
                                                        fldigi_device(new, ch), rsid=ch.rsid)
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
        if any(p.name == "settings.json" and p.parent.name == ".jf8call" for p in changed):
            await self.sys.run("systemctl", "--user", "stop", "jf8call")  # or it saves its old settings over ours
        for p in changed:
            if backup[p] is not None:
                shutil.copyfile(p, p.with_name(p.name + ".bak"))
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name(p.name + ".tmp")
            tmp.write_text(files[p])
            tmp.replace(p)
        mode = parse_config(new_text).system.get("manage")
        managed = mode in ("systemd-user", "supervisor")
        if not managed:
            return {"ok": True, "changed": True, "restart_self": False,
                    "message": "Saved hamlet.toml. This station isn't set to manage services, so run "
                               "`hamlet direwolf-conf > direwolf.conf`, restart Direwolf and HAMLET yourself."}
        new_cfg = parse_config(new_text)
        if mode == "supervisor":  # HAMLET runs the helpers: check the new config can start Direwolf, then reload
            err = await self._supervised_check(new_cfg)
            if err is None:
                return {"ok": True, "changed": True, "restart_self": True,
                        "message": "Applied. HAMLET is restarting its programs with the new settings."}
            for p, t in backup.items():
                if p in changed:
                    if t is None:
                        p.unlink(missing_ok=True)
                    else:
                        p.write_text(t)
            return {"ok": False, "rolled_back": True, "message": f"{err} Nothing was kept: the previous settings were rolled back."}
        if not any(c.uses_direwolf for c in new_cfg.channels):  # no radios (yet): Direwolf has nothing to run
            await self.sys.run("systemctl", "--user", "stop", "direwolf")
            for u in stale_units(new_cfg, self.unit_dir):
                await self.sys.run("systemctl", "--user", "disable", "--now", u)
            return {"ok": True, "changed": True, "restart_self": True,
                    "message": "Saved. No radios yet, so Direwolf stays off. HAMLET is restarting."}
        err = await self._restart(changed)
        if err is None:
            dw = "Direwolf is back up; " if getattr(self, "dw_restarted", True) else ""
            return {"ok": True, "changed": True, "restart_self": True,
                    "message": f"Applied. {dw}HAMLET is restarting to load the new settings."}
        for p, t in backup.items():  # roll back every file we touched
            if p in changed:
                if t is None:
                    p.unlink(missing_ok=True)
                else:
                    p.write_text(t)
        await self._restart(changed)
        return {"ok": False, "rolled_back": True,
                "message": f"{err} Nothing was kept: the previous settings were rolled back."}

    async def _supervised_check(self, new_cfg: Config) -> str | None:
        """Supervisor mode: restart Direwolf under the new config and make sure it comes back."""
        from .supervisor import programs_for
        if self.supervisor is None or not any(c.kind in ("aprs", "packet") for c in new_cfg.channels):
            return None
        progs = {p.name: p for p in programs_for(new_cfg)}
        if "direwolf" not in progs:
            return "Direwolf wasn't found (set [programs] direwolf = path to direwolf, or reinstall HAMLET)."
        insts = new_cfg.dw_instances()
        for name in [n for n in self.supervisor.programs if re.fullmatch(r"direwolf-\d+", n)]:
            if name not in progs:  # a radio was removed
                await self.supervisor.stop(name)
                self.supervisor.programs.pop(name, None)
        for d in insts:
            if d.unit in self.supervisor.programs:
                await self.supervisor.stop(d.unit)  # stop the old one before swapping in the new command line
            self.supervisor.programs[d.unit] = progs[d.unit]
            await self.supervisor.restart(d.unit)
        await asyncio.sleep(self.settle_s)
        bad = []
        for d in insts:
            if not self.supervisor.running(d.unit) or not await self.sys.port_open(d.kiss_port):
                log = self.supervisor.programs[d.unit].log
                hint = " ".join(ln for ln in log[-30:] if re.search(r"(?i)error|could not|fail|invalid", ln))[:300]
                who = " + ".join(c.name for _, g in d.groups for c in g) if len(insts) > 1 else ""
                bad.append(f"Direwolf{' for ' + who if who else ''} didn't come back up{': ' + hint if hint else ''}.")
        return " ".join(bad) or None

    async def _dw_why(self, cfg: Config, d) -> str:
        """Direwolf's own reason for not starting: from the journal, or (Pi OS Lite keeps no user journal) by
        stopping the unit and running Direwolf on the same config for a few seconds."""
        pat = r"(?i)error|could not|fail|invalid|busy|retrying hamlib|no such"
        _, log = await self.sys.run("journalctl", "--user", "-u", d.unit, "-n", "12", "--no-pager", "-o", "cat")
        lines = [ln for ln in log.splitlines() if re.search(pat, ln) and "No journal files" not in ln]
        if not lines:
            exe = cfg.programs.get("direwolf") or shutil.which("direwolf") or "direwolf"
            exe = exe.get("path") if isinstance(exe, dict) else exe
            await self.sys.run("systemctl", "--user", "stop", d.unit)
            _, out = await self.sys.run("timeout", "6", str(exe), "-t", "0", "-c", str(d.conf))
            lines = [ln.strip() for ln in out.splitlines() if re.search(pat, ln)]
        if any(re.search(r"(?i)retrying hamlib", ln) for ln in lines):
            return ("it can't reach rigctld for push-to-talk (PTT 'CAT via rigctld'): add radio control, or set PTT "
                    "to None for now")
        return " ".join(dict.fromkeys(lines))[:300]

    async def _restart(self, changed: set[Path]) -> str | None:
        xara = sorted(p.stem for p in changed if p.name.startswith(("xara-", "fldigi-")) and p.suffix == ".service")
        xara += sorted(f"fldigi-{p.parent.name[7:]}" for p in changed if p.name == "fldigi_def.xml"
                       and p.parent.name.startswith("fldigi-") and f"fldigi-{p.parent.name[7:]}" not in xara)
        if xara:
            await self.sys.run("systemctl", "--user", "daemon-reload")
            for u in xara:
                await self.sys.run("systemctl", "--user", "enable", u)
                await self.sys.run("systemctl", "--user", "restart", u)
        if any(p.name == ".asoundrc" for p in changed):  # other programs on the shared cards pick up the new layout
            for u in ("jf8call", *sorted(p.stem for p in self.unit_dir.glob("fldigi-*.service"))):
                if (self.unit_dir / f"{u}.service").exists():
                    await self.sys.run("systemctl", "--user", "try-restart", u)
        if any(p.name == "jf8call.service" or (p.name == "settings.json" and p.parent.name == ".jf8call") for p in changed):
            await self.sys.run("systemctl", "--user", "daemon-reload")
            await self.sys.run("systemctl", "--user", "enable", "jf8call")
            await self.sys.run("systemctl", "--user", "restart", "jf8call")
        unit_changed = any(p.name == "rigctld.service" for p in changed)
        if unit_changed:
            await self.sys.run("systemctl", "--user", "daemon-reload")
            await self.sys.run("systemctl", "--user", "enable", "rigctld")
            await self.sys.run("systemctl", "--user", "restart", "rigctld")
        new = parse_config(self.cfg.path.read_text(), self.cfg.path) if self.cfg.path else self.cfg
        if unit_changed:  # Direwolf keys through it (PTT RIG ...): give rigctld a moment to open its port first
            for _ in range(20):
                if await self.sys.port_open(int((new.rig or {}).get("port", 4532))):
                    break
                await asyncio.sleep(0.5)
        gone = [p.stem for p in changed if p.suffix == ".service" and p.stem.startswith("direwolf-") and not p.exists()]
        for u in [*stale_units(new, self.unit_dir), *gone]:  # a radio was removed (or a rollback undid one): it goes
            await self.sys.run("systemctl", "--user", "disable", "--now", u)
        # Restart only the Direwolfs whose own files changed (all of them if the sound-card layout or rigctld did), and
        # judge only those: e.g. a VARA bandwidth change doesn't touch Direwolf, so a radio whose cable is missing
        # can't get it rolled back.
        every = unit_changed or any(p.name == ".asoundrc" for p in changed)
        todo = [d for d in new.dw_instances()
                if every or d.conf in changed or (self.unit_dir / f"{d.unit}.service") in changed]
        self.dw_restarted = bool(todo)
        if any((self.unit_dir / f"{d.unit}.service") in changed for d in todo):
            await self.sys.run("systemctl", "--user", "daemon-reload")
        for d in todo:
            await self.sys.run("systemctl", "--user", "enable", d.unit)
            await self.sys.run("systemctl", "--user", "restart", d.unit)
        if todo:
            await asyncio.sleep(self.settle_s)
        bad = []
        for d in todo:
            rc, out = await self.sys.run("systemctl", "--user", "is-active", d.unit)
            if rc != 0 or out != "active" or not await self.sys.port_open(d.kiss_port):
                hint = await self._dw_why(new, d)
                who = " + ".join(c.name for _, g in d.groups for c in g) if len(new.dw_instances()) > 1 else ""
                bad.append(f"Direwolf{' for ' + who if who else ''} didn't come back up{': ' + hint if hint else ''}.")
        return " ".join(bad) or None


_MODELS: list[dict] | None = None


def hamlib_models(query: str, sysrun=None) -> list[dict]:
    """Search `rigctl -l` (model number, maker, model) so nobody has to read the list in a terminal."""
    global _MODELS
    if _MODELS is None:
        import subprocess
        try:
            out = (sysrun or (lambda: subprocess.run(["rigctl", "-l"], capture_output=True, text=True, timeout=10).stdout))()
        except (OSError, subprocess.TimeoutExpired):
            return []
        _MODELS = []
        for ln in out.splitlines():
            m = re.match(r"\s*(\d+)\s+(\S.*?)\s{2,}(\S.*?)\s{2,}", ln)
            if m and m[1] not in ("1", "2", "6"):  # skip dummy / netrigctl / dummy-no-vfo
                _MODELS.append({"model": int(m[1]), "maker": m[2].strip(), "name": m[3].strip()})
    q = query.lower().replace("-", "").split()
    hits = [x for x in _MODELS if all(w in (x["maker"] + " " + x["name"]).lower().replace("-", "") for w in q)]
    return hits[:25]
