"""Sysop console: REST + WebSocket for the browser UI."""
from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import secrets
import sys
import time
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from .. import __version__
from ..app import Hamlet
from ..hello import probe_text as hello_probe
from ..site import SiteError, parse_site

STATIC = Path(__file__).parent / "static"


class SendReq(BaseModel):
    to: str
    text: str
    route: str = "auto"


class WinlinkReq(BaseModel):
    force: bool = True


class DetectReq(BaseModel):
    model: int = 0


class RulesReq(BaseModel):
    kind: str
    freqs: list[str]
    preset: str = "psk31"
    bw: int = 2300


class TuneReq(BaseModel):
    on: bool
    watts: float | None = None
    auto: bool = False  # step the transmit audio down while ALC shows (txaudio.AutoLevel)


class GoReq(BaseModel):
    radio: str
    channel: str
    mhz: float | None = None
    side: str = ""
    force: bool = False


class RadioNameReq(BaseModel):
    radio: str
    name: str


class TxAudioReq(BaseModel):
    radio: str
    db: float | None = None     # set to this level, or
    step: float | None = None   # move by this many dB (-3, -1, +1 ...)
    auto_lower: bool | None = None  # lower 1 dB by itself after 3 hot transmissions in a row (off by default)


class AnnounceReq(BaseModel):
    channel: str
    text: str = ""


class MapReq(BaseModel):
    enabled: bool | None = None
    grid6: bool | None = None


class UpgradeReq(BaseModel):
    version: str


class ConsoleReq(BaseModel):
    start_tab: str | None = None
    announce_never: list[str] | None = None  # modes the after-Go announcement shouldn't offer (js8, keyboard, packet, vara)
    update_check: bool | None = None
    update_skip: str | None = None
    op_layout: str | None = None  # Operate: "side" (one pane per radio, side by side) or "one" (one radio at a time)
    op_listen: bool | None = None  # Operate: show the listen-only (SDR) panes


def _call_words(text: str) -> tuple[str, str]:
    """A CALL log line in plain words for the Switchboard: (what happened, how it went)."""
    import re
    m = re.match(r"^CALL (\S+) from (\S+): (\w+) ?(.*)$", text)
    if m:
        target, caller, how, rest = m.groups()
        where = (re.match(r"^(\S+(?: [A-Za-z]\S*)? [\d.]+)", rest) or re.match(r"^(\S+)", rest) or [None, ""])[1] if rest else ""
        res = {"none": "not heard here: offered to take a message",
               "held": f"waiting for you (Needs you): he was heard on {where}",
               "here": "on the same mode: told to call him direct",
               "far": f"last heard on {where}, not lately: offered a message"}.get(how, f"asked him on {where}" if where else "asked him")
        return f"{caller} called {target}", res
    m = re.match(r"^(.*?) \((.+)\)$", text)
    return (m.group(1), m.group(2)) if m else (text, "")


class SdrBandReq(BaseModel):
    monitor: str
    band: str


class SdrMonitorsReq(BaseModel):
    monitor: str
    set: str | None = None      # "all" (every mode) or "vara" (VARA only)
    rotate: int | None = None   # minutes per band, 0 = stay


class SwitchboardReq(BaseModel):
    relay: bool | None = None
    js8_visible: bool | None = None
    js8_hb_min: int | None = None


class NeedsReq(BaseModel):
    send: bool


class CloseReq(BaseModel):
    id: str
    force: bool = False


class TextReq(BaseModel):
    text: str


class VaracReq(BaseModel):
    every: float = 0


class ConnectReq(BaseModel):
    port: int
    call: str
    via: list[str] = []  # digipeaters, e.g. ["KP2L-10"]: "C K1AJD-7 VIA KP2L-10"
    bw: int | None = None  # VARA HF: this call's bandwidth (500 / 2300 / 2750), never wider than the mode's


class AttendReq(BaseModel):
    here: bool | None = None
    active: bool = False


class RigReq(BaseModel):
    hz: int = 0
    mode: str = ""
    watts: float = 0


class BeaconReq(BaseModel):
    text: str
    every: float = 0


class LookupReq(BaseModel):
    call: str


class LocReq(BaseModel):
    call: str
    where: str  # "EM93ab" or "33.83,-81.80"


class SimAprs(BaseModel):
    frm: str
    text: str
    port: int = 0


class SimPkt(BaseModel):
    frm: str
    port: int = 1
    text: str = ""


def _authorized(h: Hamlet, header: str | None) -> bool:
    pw = h.cfg.web_password
    if not pw:
        return True
    if not header or not header.lower().startswith("basic "):
        return False
    try:
        _, _, given = base64.b64decode(header[6:]).decode().partition(":")
    except Exception:
        return False
    return secrets.compare_digest(given, pw)


def _token(h: Hamlet) -> str:
    return hashlib.sha256(("hamlet-console:" + h.cfg.web_password).encode()).hexdigest()


class SimJs8(BaseModel):
    frm: str
    text: str = ""
    cmd: str = ""


from ..hostos import parse_asound  # noqa: E402  (kept importable from here)


def detect_devices() -> dict:
    """What's plugged in: serial ports (stable names where possible) and sound cards, on any OS."""
    from ..hostos import audio_devices, serial_ports
    from ..radiotools import device_lists
    from ..radiotools import radio_ports
    ports = radio_ports(serial_ports())
    return {"serial": [s["device"] for s in ports], "serial_labels": device_lists(ports, [])["serial"],
            "audio": audio_devices()}


def create_app(h: Hamlet, dw=None, start_station: bool = False, js8=None) -> FastAPI:
    @contextlib.asynccontextmanager
    async def lifespan(app):
        scen = None
        if dw is not None:
            await dw.start()
            dw.listeners.append(lambda ev: h.bus.publish("sim", **ev))
        if start_station and dw is None:  # after an upgrade, Direwolf may need the newer layout (one channel per radio)
            from ..direwolf import refresh_direwolf
            units = Path.home() / ".config/systemd/user"
            got = refresh_direwolf(h.cfg, units if h.cfg.system.get("manage") == "systemd-user" else None)
            if got["status"] == "updated":
                h.store.log("system", "direwolf", "Direwolf files rewritten for this version (old ones: *.bak): "
                            + ", ".join(f"{k} {', '.join(v)}" for k, v in got.items() if k != "status" and v))
                if h.cfg.system.get("manage") == "systemd-user":
                    async def sc(*a):
                        with contextlib.suppress(OSError, asyncio.TimeoutError):
                            p = await asyncio.create_subprocess_exec("systemctl", "--user", *a)
                            await asyncio.wait_for(p.wait(), 30)
                    if got["new"] or got["stop"]:
                        await sc("daemon-reload")
                    for u in got["stop"]:
                        await sc("disable", "--now", "--no-block", u)
                    for u in got["new"]:
                        await sc("enable", u)
                    for u in dict.fromkeys(got["restart"] + got["new"]):
                        await sc("restart", "--no-block", u)
            elif got["status"]:
                h.bus.publish("error", text=got["status"])
        if start_station and h.cfg.system.get("manage") == "supervisor" and dw is None:
            from ..supervisor import Supervisor, programs_for
            h.supervisor = Supervisor(programs_for(h.cfg), h.bus)
            h.supervisor.start()
        if start_station:
            await h.station.start()
            asyncio.get_running_loop().create_task(onair.restore())
            if dw is None:  # put back each radio's saved transmit audio (a reboot resets the sound card)
                from ..txaudio import apply_saved
                asyncio.get_running_loop().create_task(
                    apply_saved(h.cfg, log=lambda t: h.store.log("system", "txaudio", t)))
                # ...and again whenever a radio is turned off and on (its USB sound card comes back at Linux's level)
                from ..txaudio import watch_saved
                asyncio.get_running_loop().create_task(watch_saved(
                    h.cfg, log=lambda t: h.store.log("system", "txaudio", t), publish=h.bus.publish,
                    busy=lambda: bool(tuner.state.get("on")) or bool(h.rig is not None and h.rig.state.get("ptt"))))
            if h.rig is not None:
                h.rig.start()
            if h.winlink is not None:
                h.winlink.start()
            if h.updates is not None:
                h.updates.start()
            if h.netmap is not None:
                h.netmap.start()
            if dw is not None:
                from ..sim.scenery import run_scenery
                scen = asyncio.create_task(run_scenery(dw, h.cfg, js8=js8))
        yield
        if scen:
            scen.cancel()
        if js8 is not None:
            await js8.stop()
        if h.rig is not None:
            await h.rig.stop()
        if h.winlink is not None:
            await h.winlink.stop()
        if h.updates is not None:
            await h.updates.stop()
        if h.netmap is not None:
            await h.netmap.stop()
        if tuner.state.get("on"):
            await tuner.stop()
        await app.state.taps.stop()
        if start_station:
            await h.station.stop()
        if getattr(h, "supervisor", None) is not None:
            await h.supervisor.stop()
        if dw is not None:
            await dw.stop()

    app = FastAPI(title="HAMLET console", version=__version__, lifespan=lifespan)

    def auth(request: Request):
        if not _authorized(h, request.headers.get("authorization")):
            raise HTTPException(401, "password required", headers={"WWW-Authenticate": 'Basic realm="hamlet"'})

    A = [Depends(auth)]

    @app.get("/", dependencies=A)
    def index():
        r = FileResponse(STATIC / "index.html")
        if h.cfg.web_password:  # lets the WebSocket authenticate (browsers don't send Basic auth there)
            r.set_cookie("hamlet", _token(h), httponly=True, samesite="strict")
        return r

    @app.get("/manifest.webmanifest")  # "Add to Home Screen": public, nothing secret in these
    def manifest():
        return FileResponse(STATIC / "manifest.webmanifest", media_type="application/manifest+json")

    @app.get("/icon.svg")
    def icon_svg():
        return FileResponse(STATIC / "icon.svg", media_type="image/svg+xml")

    @app.get("/icon-{size}.png")
    def icon_png(size: int):
        if size not in (180, 192, 512):
            raise HTTPException(404)
        return FileResponse(STATIC / f"icon-{size}.png", media_type="image/png")

    @app.post("/api/shutdown", dependencies=A)
    async def shutdown(request: Request):
        """Stop HAMLET (the Start menu's "Stop HAMLET"). Only from this computer."""
        if request.client and request.client.host not in ("127.0.0.1", "::1", "localhost", "testclient"):
            raise HTTPException(403, "shutdown is only allowed from the HAMLET computer itself")
        server = getattr(app.state, "server", None)
        if server is None:
            raise HTTPException(409, "not running under `hamlet run`")
        asyncio.get_running_loop().call_later(0.5, setattr, server, "should_exit", True)
        h.bus.publish("site", text="HAMLET is shutting down")
        return {"ok": True}

    @app.get("/api/state", dependencies=A)
    def state():
        c = h.cfg
        return {
            "version": __version__,
            "station": {"call": c.call, "grid": c.grid, "sysop": c.sysop},
            "listen_only": c.listen_only,
            "console": {"start_tab": c.console.get("start_tab", "flow"), "announce_never": c.console.get("announce_never", []),
                        "op_layout": c.console.get("op_layout", "side"), "op_listen": c.console.get("op_listen", True)},
            "winlink": h.winlink.status() if h.winlink is not None else None,
            "update": h.updates.status() if h.updates is not None else None,
            "netmap": h.netmap.status() if h.netmap is not None else None,
            "channels": [{"key": x.key, "name": x.name, "kind": x.kind, "port": x.port, "call": x.call,
                          "freq": x.freq, "path": x.path, "status": x.status, "status_every": x.status_every,
                          "status_more": x.status_more, "beacon_more": x.beacon_more,
                          "beacon": x.beacon, "beacon_every": x.beacon_every, "net": h.station.net_of(x.key),
                          "modem": x.modem, "varac_every": x.varac_every, "waterfall": monitor_ok(x), "carrier": x.carrier, "preset": x.preset, "bw": x.bw,
                          "on_rig": bool(h.rig and getattr(h.rig, "on_rig", None) and h.rig.on_rig(x)),
                          "ptt": x.ptt, "audio": x.audio, "receive_only": x.receive_only, "band": x.band,
                          "sdr_band": next((m["band"] for m in h.station.sdr_monitors() if x.key in m["channels"]), None),
                          "sdr_off": h.station.sdr_off.get(x.key)}
                         for x in c.channels],
            "status": h.station.status(),
            "heard": h.store.heard(300),
            "qrv": h.store.qrv_list(20),
            "messages": h.store.all_messages(300),
            "events": list(h.bus.history)[-300:],
            "term_log": list(h.station.term_log),
            "sim": dw is not None,
            "sim_js8": js8 is not None,
            "rig": rig_info(),
            "programs": h.supervisor.status() if getattr(h, "supervisor", None) else [],
            "hamlets": sorted(h.station.peers.values(), key=lambda p: -p["last"]),
            "hello": {x.key: hello_probe(h.cfg, x) for x in c.channels if x.kind in ("js8", "keyboard", "packet")},
        }

    def monitor_ok(ch) -> bool:
        from ..audio_share import monitor_device
        return bool(getattr(app.state, "monitor_override", None) or monitor_device(h.cfg, ch))

    def rig_info():
        if h.rig is None:
            return None
        from ..rig import MODES
        return {**h.rig.state, "presets": [{"label": l, "hz": hz, "mode": m} for l, hz, m in h.rig.presets],
                "modes": list(MODES), "max_watts": h.rig.max_watts}

    @app.get("/api/rig", dependencies=A)
    def rig_get():
        if h.rig is None:
            raise HTTPException(404, "no [rig] in hamlet.toml")
        return rig_info()

    @app.post("/api/rig", dependencies=A)
    async def rig_set(req: RigReq):
        from ..rig import RigError
        if h.rig is None:
            raise HTTPException(404, "no [rig] in hamlet.toml")
        h.station.guard.activity()  # touching the radio = the operator is here
        try:
            if req.hz:
                await h.rig.tune(req.hz, req.mode or None)
                h.store.log(h.rig.channel or "rig", "rig", f"tuned to {req.hz / 1e6:.4f} MHz {req.mode or ''}")
            if req.watts:
                await h.rig.set_power(req.watts)
                h.store.log(h.rig.channel or "rig", "rig", f"power set to {req.watts:g} W")
        except RigError as e:
            raise HTTPException(400, str(e))
        except Exception as e:
            raise HTTPException(503, f"radio not reachable: {e}")
        return rig_info()

    @app.post("/api/attend", dependencies=A)
    def attend(req: AttendReq):
        """Browser heartbeat (every ~30 s while the console is open) and the 'I'm here / leaving' switch."""
        g = h.station.guard
        if req.here is True:
            g.activity()
        elif req.here is False:
            g.release()
        else:
            g.heartbeat(active=req.active)
        return {"control": g.state(), "lapse_in": round(g.lapse_in())}

    @app.get("/api/guard", dependencies=A)
    def guard_log():
        return {"control": h.station.guard.state(), "audit": list(h.station.guard.audit)[-100:]}

    @app.get("/api/map", dependencies=A)
    def heard_map(hours: float = 6):
        snap = h.heard.snapshot(hours)
        snap["home"] = dict(snap["home"] or {}, call=h.cfg.call) if snap["home"] else None
        snap["channels"] = [{"key": c.key, "name": c.name, "band": c.band, "freq": c.freq, "call": c.call}
                            for c in h.cfg.channels]
        return snap

    @app.post("/api/map/lookup", dependencies=A)
    async def map_lookup(req: LookupReq):
        res = await h.station.lookup_call(req.call)
        if not res:
            raise HTTPException(404, f"no grid found for {req.call} (or no internet)")
        return res

    @app.post("/api/map/location", dependencies=A)
    def set_location(req: LocReq):
        from ..aprs_pos import find_grid, grid_to_latlon
        w = req.where.strip()
        try:
            if "," in w:
                lat, lon = (float(x) for x in w.split(","))
            elif find_grid(w.upper()[:4] + w[4:].lower()):
                lat, lon = grid_to_latlon(w)
            else:
                raise ValueError
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError
        except ValueError:
            raise HTTPException(400, "give a grid (EM93ab) or lat,lon")
        h.heard.set_location(req.call, lat, lon)
        return {"ok": True, "lat": lat, "lon": lon}

    @app.get("/api/site", dependencies=A)
    def get_site():
        return {"text": h.site_text()}

    @app.put("/api/site", dependencies=A)
    def put_site(req: TextReq):
        try:
            h.save_site(req.text)
        except SiteError as e:
            return JSONResponse({"error": str(e)}, status_code=400)
        return {"ok": True}

    @app.post("/api/preview", dependencies=A)
    def preview(req: TextReq):
        try:
            s = parse_site(req.text)
        except SiteError as e:
            return {"error": str(e)}
        return {"pages": {pid: {"card": s.card(pid), "card_len": len(s.card(pid)), "cw": s.cw(pid),
                                "menu": s.menu(pid), "links": p.links}
                          for pid, p in s.pages.items()}}

    @app.post("/api/send", dependencies=A)
    async def send(req: SendReq):
        if not req.to.strip() or not req.text.strip():
            raise HTTPException(400, "to and text required")
        route = await h.station.send_message(req.to.strip(), req.text.strip(), req.route)
        return {"route": route}

    @app.post("/api/read/{mid}", dependencies=A)
    def mark_read(mid: int):
        h.store.mark_read(mid, "console")
        return {"ok": True}

    @app.post("/api/qrv", dependencies=A)
    def qrv(req: TextReq):
        h.store.set_qrv(h.cfg.call, req.text)
        h.bus.publish("qrv", call=h.cfg.call, text=req.text)
        return {"ok": True}

    @app.get("/api/monitor", dependencies=A)
    async def monitor_history(hours: float = Query(gt=0, le=24 * 30), limit: int = Query(5000, ge=1, le=20000),
                              channel: str = ""):
        """Decoded lines from the last `hours` (oldest first), from the station database; `channel`: one mode's."""
        h.station.flush_monitor()
        return {"events": h.store.monitor_since(__import__("time").time() - hours * 3600, limit, channel),
                "keep_days": h.station.monitor_keep_days()}

    @app.post("/api/beacon", dependencies=A)
    async def beacon(key: str | None = None):
        await h.station.beacon_now(key, manual=True)
        return {"ok": True}

    @app.post("/api/vara/{key}/id", dependencies=A)
    async def vara_id(key: str):
        """Send a CW ID now on a VARA channel's radio (operator action at the console)."""
        if key not in h.station.vara:
            raise HTTPException(404, f"no VARA mode {key}")
        ch = h.cfg.channel(key)
        d = h.station.guard.check(ch, "sysop")
        if not d.allow:
            raise HTTPException(409, d.rule)
        if h.station.vara_state[key].get("ptt"):
            raise HTTPException(409, "the modem is transmitting right now")
        await h.station._do_id(ch, "sent from the console")
        return {"ok": True}

    @app.post("/api/vara/{key}/varac", dependencies=A)
    async def varac_beacon_now(key: str):
        """Send a VarAC beacon (call + grid) now on a VARA mode: operator action, then a CW ID."""
        if key not in h.station.vara:
            raise HTTPException(404, f"no VARA mode {key}")
        h.station.guard.activity()  # pressed at the console: the operator is here
        ok, why = await h.station.varac_beacon(h.cfg.channel(key), manual=True)
        if not ok:
            raise HTTPException(409, why)
        return {"ok": True, "text": why}

    @app.put("/api/channel/{key}/varac", dependencies=A)
    def set_varac(key: str, req: VaracReq):
        """VarAC beacon schedule for a VARA mode: every N minutes (0 = off, else 15+), attended only."""
        from ..config_edit import set_channel_fields
        try:
            ch = h.cfg.channel(key)
        except KeyError:
            raise HTTPException(404, f"no mode {key}")
        if ch.kind != "vara":
            raise HTTPException(400, "VarAC beacons are for VARA modes")
        if req.every and req.every < 15:
            raise HTTPException(400, "VarAC beacons at most every 15 minutes (0 = off)")
        if h.cfg.path is not None:
            new = set_channel_fields(h.cfg.path.read_text(), key, {"varac_every": req.every})
            tmp = h.cfg.path.with_suffix(".tmp")
            tmp.write_text(new)
            tmp.replace(h.cfg.path)
        ch.varac_every = req.every
        h.station._varac_next.pop(key, None)
        return {"ok": True, "every": req.every}

    @app.put("/api/channel/{key}/beacon", dependencies=A)
    def set_beacon(key: str, req: BeaconReq):
        """Edit a channel's beacon from the console. APRS channels: the status text; others: the UI beacon."""
        from ..config import ConfigError
        from ..config_edit import set_channel_fields, validate_beacon
        try:
            ch = h.cfg.channel(key)
        except KeyError:
            raise HTTPException(404, f"no mode {key}")
        field = "status" if ch.kind == "aprs" else "beacon"
        texts = [" ".join(t.split()) for t in req.text.splitlines()]
        texts = [t for t in texts if t] or [""]  # one per line: they take turns
        if len(texts) > 5:
            raise HTTPException(400, f"{len(texts)} texts; up to 5 take turns")
        try:
            for t in texts:
                validate_beacon(ch.kind, field, t, req.every)
        except ConfigError as e:
            raise HTTPException(400, str(e))
        text, more = texts[0], texts[1:]
        if h.cfg.path is not None:  # keep hamlet.toml the single source of truth
            new = set_channel_fields(h.cfg.path.read_text(), key, {field: text, f"{field}_more": more, f"{field}_every": req.every})
            tmp = h.cfg.path.with_suffix(".tmp")
            tmp.write_text(new)
            tmp.replace(h.cfg.path)
        setattr(ch, field, text)
        setattr(ch, f"{field}_more", more)
        h.station._beacon_turn.pop((ch.key, field), None)  # start again at the first
        setattr(ch, f"{field}_every", req.every)
        if req.every:
            h.station._next_beacon[ch.key] = __import__("time").time() + req.every * 60
        h.bus.publish("site", text=f"{ch.name}: beacon updated" + ("" if req.every else " (automatic beacon off)"))
        return {"ok": True, "field": field, "text": text, "more": more, "every": req.every}

    # ---- Operate window: the sysop chatting on JS8 / fldigi (counts as attended)
    def _op_channel(key: str):
        try:
            ch = h.cfg.channel(key)
        except KeyError:
            raise HTTPException(404, f"no mode {key}")
        if ch.kind not in ("js8", "keyboard", "aprs"):
            raise HTTPException(400, "the Operate window covers JS8, fldigi and APRS modes; use Terminal for VARA and packet")
        return ch

    @app.get("/api/operate/{key}", dependencies=A)
    def operate_get(key: str):
        ch = _op_channel(key)
        ok, why = h.station.operate_ready(ch)
        kb = h.station.keyboards.get(key)
        return {"key": key, "kind": ch.kind, "call": ch.call, "ready": ok, "why": why,
                "text": h.station.kb_text.get(key, ""), "tx": bool(kb and kb.transmitting),
                "can_tx": not (ch.receive_only or h.cfg.listen_only) and (ch.kind == "js8" or bool(ch.ptt))}

    @app.post("/api/operate/{key}/send", dependencies=A)
    async def operate_send(key: str, req: SendReq):
        _op_channel(key)
        ok, why = await h.station.operate_send(key, req.to, req.text)
        if not ok:
            raise HTTPException(409, why)
        return {"ok": True, "detail": why}

    @app.post("/api/operate/{key}/stop", dependencies=A)
    async def operate_stop(key: str):
        _op_channel(key)
        await h.station.operate_stop(key)
        return {"ok": True}

    # ---- the user's own fldigi / JS8Call running beside HAMLET's (never closed without the operator's say-so)
    @app.get("/api/conflicts", dependencies=A)
    async def conflicts_get():
        from ..conflicts import find, list_procs
        return {"conflicts": find(h.cfg, await asyncio.to_thread(list_procs))}

    @app.post("/api/conflicts/close", dependencies=A)
    async def conflicts_close(req: CloseReq):
        from .. import conflicts
        found = {c["id"]: c for c in conflicts.find(h.cfg, await asyncio.to_thread(conflicts.list_procs))}
        ok, why = await conflicts.close(h.cfg, req.id, req.force)
        if not ok:
            raise HTTPException(409, why)
        c = found.get(req.id)
        restarted = ""
        if c:  # now let HAMLET's own copy have the radio, sound card and port
            name = conflicts.helper_name(h.cfg, c)
            sup = getattr(h, "supervisor", None)
            if sup is not None and name in sup.programs:
                await sup.restart(name)
                restarted = name
            elif sys.platform.startswith("linux"):
                p = await asyncio.create_subprocess_exec("systemctl", "--user", "try-restart", name,
                                                         stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
                if await p.wait() == 0:
                    restarted = name
        h.bus.publish("program", name=c["program"] if c else "?", text=f"{why}" + (f"; HAMLET restarted {restarted}" if restarted else ""))
        return {"ok": True, "detail": why, "restarted": restarted}

    @app.post("/api/hello/{key}", dependencies=A)
    async def hello_send(key: str):
        try:
            h.cfg.channel(key)
        except KeyError:
            raise HTTPException(404, f"no mode {key}")
        ok, why = await h.station.send_hello(key)
        if not ok:
            raise HTTPException(409, why)
        return {"ok": True, "detail": why}

    @app.get("/api/winlink", dependencies=A)
    def winlink_status():
        return h.winlink.status()

    @app.post("/api/winlink/run", dependencies=A)
    async def winlink_run(req: WinlinkReq):
        """Hand the sysop's unread messages to Winlink now (force) or as the timer would."""
        return await h.winlink.run(force=req.force)

    @app.post("/api/winlink/test", dependencies=A)
    async def winlink_test():
        return await h.winlink.test()

    # ---- the Switchboard: what HAMLET is doing for others (read-only for now)
    @app.get("/api/switchboard", dependencies=A)
    def switchboard():
        from .. import calls as C
        now = time.time()
        live = [dict(x, waited=round(now - x["since"])) for x in h.station.calls.view()]
        offers = [{"caller": k, "target": o["target"], "until": o["until"]} for k, o in h.station.calls.offers.items()]
        today = []
        for r in h.store.recent_log(400):
            if now - r["ts"] > 86400:
                break
            if r["kind"] == "call":
                d, res = _call_words(r["text"])
                today.append({"ts": r["ts"], "what": "CALL", "detail": d, "result": res})
            elif r["kind"] == "auto":
                today.append({"ts": r["ts"], "what": "Auto-reply", "detail": r["text"], "result": "sent by the JS8 program"})
        for m in h.store.all_messages(200):
            if now - m["ts"] > 86400:
                continue
            res = m["delivered"] or ("read" if m["read"] else "held")
            today.append({"ts": m["ts"], "what": "Message", "detail": f"{m['frm']} left a message for {m['to_call']} ({m['via']})",
                          "result": res})
        today.sort(key=lambda t: -t["ts"])
        needs = [dict(n, expires_in=max(0, round(n["expires"] - now))) for n in h.station.calls.needs()]
        return {"live": live, "offers": offers, "today": today[:100], "needs": needs, "relays": h.station.calls.relays(),
                "settings": {"calls_per_hour": C.CALLS_PER_HOUR, "declined_min": C.DECLINED_S // 60,
                             "offer_min": C.OFFER_S // 60, "waits_s": C.WAIT_S, "relay": bool(h.cfg.switchboard.get("relay", False)),
                             "js8_visible": bool(h.cfg.switchboard.get("js8_visible", False)),
                             "js8_hb_min": int(h.cfg.switchboard.get("js8_hb_min", 30)),
                             "relay_lines": C.RELAY_LINES, "relay_min": C.RELAY_S // 60, "relay_chars": C.RELAY_CHARS}}

    @app.put("/api/switchboard/settings", dependencies=A)
    def switchboard_settings(req: SwitchboardReq):
        """Switchboard settings kept in hamlet.toml [switchboard]."""
        f = {}
        if req.relay is not None:
            f["relay"] = bool(req.relay)
        if req.js8_visible is not None:
            f["js8_visible"] = bool(req.js8_visible)
        if req.js8_hb_min is not None:
            if not 10 <= req.js8_hb_min <= 60:
                raise HTTPException(400, "heartbeat every 10 to 60 min")
            f["js8_hb_min"] = int(req.js8_hb_min)
        if not f:
            raise HTTPException(400, "nothing to change")
        if h.cfg.path is not None:
            from ..config_edit import set_table_fields
            new = set_table_fields(h.cfg.path.read_text(encoding="utf-8"), "switchboard", f)
            tmp = h.cfg.path.with_suffix(".tmp")
            tmp.write_text(new, encoding="utf-8")
            tmp.replace(h.cfg.path)
        h.cfg.switchboard.update(f)
        return {"ok": True, "settings": dict(h.cfg.switchboard)}

    @app.get("/api/sdr", dependencies=A)
    def sdr_list():
        return {"monitors": h.station.sdr_monitors()}

    @app.post("/api/sdr/band", dependencies=A)
    async def sdr_band(req: SdrBandReq):
        """Retune an SDR monitor Pi to another band (receive only: nothing transmits)."""
        if req.monitor not in [m["monitor"] for m in h.station.sdr_monitors()]:
            raise HTTPException(404, f"no SDR monitor {req.monitor}")
        try:
            ok, st = await h.station.sdr_set_band(req.monitor, req.band)
        except OSError as e:
            raise HTTPException(502, f"SDR monitor not reachable: {e}")
        if not ok:
            raise HTTPException(400, st.get("error", "refused"))
        return st

    @app.post("/api/sdr/monitors", dependencies=A)
    async def sdr_monitors_set(req: SdrMonitorsReq):
        """All modes / VARA only on an SDR monitor Pi, and band rotation (receive only: nothing transmits)."""
        if req.monitor not in [m["monitor"] for m in h.station.sdr_monitors()]:
            raise HTTPException(404, f"no SDR monitor {req.monitor}")
        try:
            ok, st = await h.station.sdr_set_monitors(req.monitor, req.set, req.rotate)
        except OSError as e:
            raise HTTPException(502, f"SDR monitor not reachable: {e}")
        if not ok:
            raise HTTPException(400, st.get("error", "refused"))
        return st

    @app.post("/api/switchboard/relay/{caller}/end", dependencies=A)
    def switchboard_relay_end(caller: str):
        ok, why = h.station.calls.end_relay(caller)
        if not ok:
            raise HTTPException(409, why)
        return {"ok": True}

    @app.post("/api/switchboard/needs/{caller}", dependencies=A)
    def switchboard_needs(caller: str, req: NeedsReq):
        """The operator's Send / Don't on a held item. Pressing it means he's at the console."""
        h.station.guard.activity()
        ok, why = (h.station.calls.approve if req.send else h.station.calls.decline)(caller)
        if not ok:
            raise HTTPException(409, why)
        return {"ok": True, "detail": why}

    START_TABS = {"flow", "dash", "map", "mon", "heard", "hamlets", "log", "msg", "mail", "chat", "op", "sb", "term", "site", "radios"}  # mail/chat: old saves (now Messages/Terminal)

    @app.put("/api/console", dependencies=A)
    def console_settings(req: ConsoleReq):
        """Console preferences kept in hamlet.toml [console], so every browser and phone gets them."""
        f = {}
        if req.start_tab is not None:
            if req.start_tab not in START_TABS:
                raise HTTPException(400, f"unknown tab {req.start_tab}")
            f["start_tab"] = req.start_tab
        if req.update_check is not None:
            f["update_check"] = req.update_check
        if req.op_listen is not None:
            f["op_listen"] = bool(req.op_listen)
        if req.op_layout is not None:
            if req.op_layout not in ("side", "one"):
                raise HTTPException(400, "op_layout: side or one")
            f["op_layout"] = req.op_layout
        if req.announce_never is not None:
            if not set(req.announce_never) <= {"js8", "keyboard", "packet", "vara"}:
                raise HTTPException(400, "announce_never: js8, keyboard, packet or vara")
            f["announce_never"] = sorted(set(req.announce_never))
        if req.update_skip is not None:
            if req.update_skip and not __import__("re").match(r"^\d+(\.\d+)*\w*$", req.update_skip):
                raise HTTPException(400, "bad version")
            f["update_skip"] = req.update_skip
        if not f:
            raise HTTPException(400, "nothing to change")
        if h.cfg.path is not None:
            from ..config_edit import set_table_fields
            new = set_table_fields(h.cfg.path.read_text(encoding="utf-8"), "console", f)
            tmp = h.cfg.path.with_suffix(".tmp")
            tmp.write_text(new, encoding="utf-8")
            tmp.replace(h.cfg.path)
        h.cfg.console.update(f)
        return {"ok": True, **{k: h.cfg.console.get(k) for k in f}}

    @app.get("/api/update", dependencies=A)
    def update_status():
        """Newest HAMLET version, its notes, and how to upgrade this install (hamlet upgrade)."""
        return h.updates.status(full=True)

    @app.post("/api/update/check", dependencies=A)
    async def update_check():
        return await h.updates.check()

    @app.post("/api/update/install", dependencies=A)
    def update_install(req: UpgradeReq):
        """The panel's "Upgrade now": runs `hamlet upgrade --to VERSION -y` as its own user unit (Linux service
        installs only), and only while the sysop is at the console."""
        from .. import updates as U
        if h.station.guard.state() != "attended":
            raise HTTPException(409, "Only while you're at the console: mark yourself attended first")
        m = U.install_method()
        if m["kind"] not in ("venv", "pipx", "pip") or not m.get("service"):
            raise HTTPException(409, "This install can't upgrade itself from the console: "
                                     + ("run the new Windows installer" if m["kind"] == "windows" else f"run {m['command'] or 'hamlet upgrade'}"))
        st = h.updates.status()
        if req.version not in (st["latest"], st["current"]) or not st["latest"]:
            raise HTTPException(409, f"{req.version} isn't the newest version ({st['latest'] or 'not checked yet'})")
        if U.unit_active():
            raise HTTPException(409, "An upgrade is already running")
        try:
            U.launch_from_console(h.data_dir, req.version)
        except U.UpgradeError as e:
            raise HTTPException(500, f"couldn't start the upgrade: {e}") from e
        h.bus.publish("site", text=f"Upgrading HAMLET to {req.version}")
        return {"ok": True}

    @app.get("/api/netmap", dependencies=A)
    def map_status():
        """The w4erj.com network map: settings, last report, and exactly what would be sent."""
        return {**h.netmap.status(), "preview": h.netmap.report()}

    @app.put("/api/netmap", dependencies=A)
    async def map_settings(req: MapReq):
        f = {k: v for k, v in (("enabled", req.enabled), ("grid6", req.grid6)) if v is not None}
        if not f:
            raise HTTPException(400, "nothing to change")
        was = h.netmap.enabled
        if h.cfg.path is not None:
            from ..config_edit import set_table_fields
            new = set_table_fields(h.cfg.path.read_text(encoding="utf-8"), "map", f)
            tmp = h.cfg.path.with_suffix(".tmp")
            tmp.write_text(new, encoding="utf-8")
            tmp.replace(h.cfg.path)
        h.cfg.map.update(f)
        h.netmap.blocked = False
        if was and not h.netmap.enabled:
            await h.netmap.leave()
        elif h.netmap.enabled and not h.netmap.sim:
            await h.netmap.send(force=True)
        return {**h.netmap.status(), "preview": h.netmap.report()}

    @app.post("/api/netmap/send", dependencies=A)
    async def map_send():
        return await h.netmap.send(force=True)

    @app.get("/api/update/progress", dependencies=A)
    def update_progress():
        from ..updates import progress
        return progress(h.data_dir)

    @app.get("/api/radios", dependencies=A)
    def radios_get():
        from ..radios import radios_view
        return {**radios_view(h.cfg), "devices": detect_devices()}

    @app.get("/api/radios/models", dependencies=A)
    def radios_models(q: str = ""):
        from ..radios import hamlib_models
        return {"models": hamlib_models(q) if len(q) >= 2 else []}

    # ------------------------------------------------------------- radio setup helpers (radiotools.py)
    from ..radiotools import Tuner, TuneError
    tuner = Tuner(h)
    from ..txaudio import TxLog
    txlog = h.txlog = getattr(h, "txlog", None) or TxLog()

    def _tx_end(tx: dict, st: dict) -> None:
        """A transmission ended: judge its meters for the transmit audio card; maybe auto-lower (opt-in)."""
        import time as _t
        from ..txaudio import radio_cards, radio_of_channel
        if tuner.state.get("on") or (tx.get("samples") or 0) < 3:  # Tune judges itself; a short ack can't be judged
            return
        try:
            ro = radio_of_channel(h.cfg, h.cfg.channel(h.rig.channel))
        except KeyError:
            ro = None
        radio = ro[0] if ro else next(iter(radio_cards(h.cfg)), None)
        if radio is None:
            return
        label = st.get("net") or f"{st.get('mode', '')} {st.get('freq', 0) / 1e6:.3f}".strip()
        db = (h.cfg.radios.get(radio) or {}).get("tx_db")
        now = _t.time()
        row = txlog.add(radio, label, tx, st.get("power_set_w"), db, now)
        h.bus.publish("txjudge", radio=radio, verdict=row["level"], text=f"{label}: ALC {round((tx.get('alc') or 0) * 100)}%, {row['text']}")
        if (h.cfg.radios.get(radio) or {}).get("auto_lower") and dw is None:
            d = txlog.auto_step(radio, now)
            if d:
                asyncio.get_running_loop().create_task(_auto_lower(radio, d))

    async def _auto_lower(radio: str, d: float) -> None:
        from ..txaudio import TxAudio, radio_cards, save_db, FLOOR_DB
        cards = radio_cards(h.cfg)
        ok, _ = TxAudio.available()
        if radio not in cards or not ok:
            return
        ta = _txaudio()
        cur = await asyncio.to_thread(ta.read, cards[radio]["card"])
        if not cur.get("ok") or cur["db"] - d < max(FLOOR_DB, cur["db_min"]):
            return
        res = await asyncio.to_thread(ta.set_db, cards[radio]["card"], cur["db"] - d)
        if res.get("ok"):
            save_db(h.cfg, radio, res["db"])
            name = (h.cfg.radios.get(radio) or {}).get("name") or cards[radio]["name"]
            h.store.log("system", "txaudio", f"Auto-lower: {name} transmit audio {cur['db']} -> {res['db']} dB "
                                             f"(3 transmissions in a row with ALC high)")
            h.bus.publish("txaudio", radio=radio, db=res["db"], text=f"{name} transmit audio lowered to {res['db']} dB (ALC high)")

    if h.rig is not None:
        h.rig.on_tx_end = _tx_end
    det = {"running": False}

    def need_attended():
        g = h.station.guard
        g.activity()
        if g.state() != "attended":
            raise HTTPException(409, "This needs you at the console (attended).")

    # ------------------------------------------------------------- radio first: one mode per radio (onair.py)
    from ..onair import OnAir, OnAirError
    onair = OnAir(h)
    if h.netmap is not None:
        h.netmap.off = lambda: dict(h.station.guard.inactive)
    app.state.onair = onair

    @app.get("/api/onair", dependencies=A)
    def onair_get():
        v = onair.view()
        # SDR modes follow the monitor's band: show where each receiver is now, or that it's quiet on this band
        chans = {c.key: c for c in h.cfg.channels}
        for r in v.get("radios", []):
            if r["modes"] and all(m.get("receive_only") for m in r["modes"]):
                st = v.get("state", {}).get(r["key"])
                c = chans.get((st or {}).get("channel") or r["modes"][0]["channel"])
                if c is not None and c.freqs:
                    st = v.setdefault("state", {})[r["key"]] = dict(st or {"channel": c.key, "auto": True},
                                                                    mhz=c.freqs[0][0], side=c.freqs[0][1])
                    if h.station.sdr_off.get(c.key):
                        st["quiet"] = f"nothing to decode on {h.station.sdr_off[c.key]} m"
                    else:  # (the view can share dicts with the saved state: an old "quiet" must not stick)
                        st.pop("quiet", None)
        return v

    @app.post("/api/onair", dependencies=A)
    async def onair_go(req: GoReq):
        try:
            return await onair.go(req.radio, req.channel, req.mhz, req.side, req.force)
        except OnAirError as e:
            raise HTTPException(e.code, str(e))

    @app.put("/api/onair/radio", dependencies=A)
    def onair_rename(req: RadioNameReq):
        """What the console calls a radio: [radios.<key>] name in hamlet.toml."""
        import re as _re
        name = " ".join(req.name.split())[:40]
        if not name or not _re.fullmatch(r"[\w .,()/+#'-]+", name):
            raise HTTPException(400, "a name like FT-991A or UV-K6 (letters, digits, spaces, . , ( ) / + # ' -)")
        if req.radio not in {r["key"] for r in onair.view()["radios"]}:
            raise HTTPException(404, f"no radio {req.radio}")
        if h.cfg.path is not None:
            from ..config_edit import set_table_fields
            new = set_table_fields(h.cfg.path.read_text(encoding="utf-8"), f"radios.{req.radio}", {"name": name})
            tmp = h.cfg.path.with_suffix(".tmp")
            tmp.write_text(new, encoding="utf-8")
            tmp.replace(h.cfg.path)
        h.cfg.radios.setdefault(req.radio, {})["name"] = name
        return onair.view()

    # ---- transmit audio: the Pi's playback level into each radio (one knob per radio, every mode on it)
    def _txaudio():
        from ..txaudio import TxAudio
        if getattr(h, "txaudio", None) is None:
            h.txaudio = TxAudio()
        return h.txaudio

    def _txaudio_view() -> dict:
        from ..txaudio import ALC_HIGH, ALC_OK, TxAudio, radio_cards
        ok, why = TxAudio.available()
        out = []
        for key, r in radio_cards(h.cfg).items():
            row = {"radio": key, "name": (h.cfg.radios.get(key) or {}).get("name") or r["name"], "card": r["card"],
                   "saved": (h.cfg.radios.get(key) or {}).get("tx_db"),
                   "auto_lower": bool((h.cfg.radios.get(key) or {}).get("auto_lower")),
                   "recent": txlog.rows.get(key, []), "per_mode": txlog.per_mode(key)}
            if dw is not None:
                row.update(ok=False, why="the simulator has no sound cards")
            elif not ok:
                row.update(ok=False, why=why)
            else:
                try:
                    row.update(_txaudio().read(r["card"]))
                except Exception as e:  # noqa: BLE001
                    row.update(ok=False, why=f"couldn't read {r['card']}: {e}")
            out.append(row)
        return {"radios": out, "alc_ok": ALC_OK, "alc_high": ALC_HIGH}

    @app.get("/api/txaudio", dependencies=A)
    async def txaudio_get():
        return await asyncio.to_thread(_txaudio_view)

    @app.post("/api/txaudio", dependencies=A)
    async def txaudio_set(req: TxAudioReq):
        from ..txaudio import TxAudio, radio_cards
        cards = radio_cards(h.cfg)
        if req.radio not in cards:
            raise HTTPException(404, f"no transmitting radio {req.radio}")
        if dw is not None:
            raise HTTPException(409, "the simulator has no sound cards")
        ok, why = TxAudio.available()
        if not ok:
            raise HTTPException(409, why)
        if req.auto_lower is not None and req.db is None and req.step is None:
            from ..config_edit import set_table_fields
            if h.cfg.path is not None:
                new = set_table_fields(h.cfg.path.read_text(encoding="utf-8"), f"radios.{req.radio}", {"auto_lower": req.auto_lower})
                tmp = h.cfg.path.with_suffix(".tmp")
                tmp.write_text(new, encoding="utf-8")
                tmp.replace(h.cfg.path)
            h.cfg.radios.setdefault(req.radio, {})["auto_lower"] = req.auto_lower
            txlog.hot[req.radio] = 0  # count hot transmissions from now on
            h.store.log("system", "txaudio", f"Auto-lower {'on' if req.auto_lower else 'off'} for {req.radio}")
            h.bus.publish("txaudio", radio=req.radio, text=f"Auto-lower {'on' if req.auto_lower else 'off'}")
            return {"ok": True, "auto_lower": req.auto_lower}
        if (req.db is None) == (req.step is None):
            raise HTTPException(400, "give either db or step")
        h.station.guard.activity()  # the sysop is at the console
        card = cards[req.radio]["card"]
        ta = _txaudio()
        cur = await asyncio.to_thread(ta.read, card)
        if not cur.get("ok"):
            raise HTTPException(409, cur.get("why", "can't read the level"))
        want = req.db if req.db is not None else cur["db"] + float(req.step or 0)
        if abs(want - cur["db"]) > 12:
            raise HTTPException(400, "change it at most 12 dB at a time")
        res = await asyncio.to_thread(ta.set_db, card, want)
        if res.get("ok"):
            from ..txaudio import save_db
            save_db(h.cfg, req.radio, res["db"])
        name = (h.cfg.radios.get(req.radio) or {}).get("name") or cards[req.radio]["name"]
        h.store.log("system", "txaudio", f"Transmit audio for {name}: {cur['db']} -> {res.get('db')} dB")
        h.bus.publish("txaudio", radio=req.radio, db=res.get("db"), text=f"{name} transmit audio {res.get('db')} dB")
        return res

    @app.get("/api/onair/announce/{channel}", dependencies=A)
    def onair_announcement(channel: str):
        try:
            return onair.announcement(channel)
        except KeyError:
            raise HTTPException(404, f"no mode {channel}")

    @app.post("/api/onair/announce", dependencies=A)
    async def onair_announce(req: AnnounceReq):
        try:
            return {"ok": True, "detail": await onair.announce(req.channel, req.text)}
        except KeyError:
            raise HTTPException(404, f"no mode {req.channel}")
        except OnAirError as e:
            raise HTTPException(e.code, str(e))

    @app.get("/api/radios/bandplan", dependencies=A)
    def radios_bandplan():
        from ..radiotools import bandplan
        return bandplan()

    @app.post("/api/radios/rules", dependencies=A)
    def radios_rules(req: RulesReq):
        from ..radiotools import rules_for
        return {"rules": rules_for(req.kind, req.freqs[:20], req.preset, req.bw)}

    @app.get("/api/radios/detect", dependencies=A)
    def radios_detect_status():
        return det

    @app.post("/api/radios/detect", dependencies=A)
    async def radios_detect(req: DetectReq):
        from ..radiotools import RigctldPause, candidate_ports, detect
        need_attended()
        if det.get("running"):
            return det
        if tuner.state.get("on"):
            raise HTTPException(409, "Tune is on: stop it first.")
        if h.rig is not None and h.rig.state.get("ptt"):
            raise HTTPException(409, "The radio is transmitting: try again in a moment.")
        ports = candidate_ports(device_lists_now(), h.cfg.channels)
        if not any(not p.skip for p in ports):
            raise HTTPException(400, "No serial ports to try: is the radio's USB cable plugged in?")
        det.clear()
        det.update(running=True, i=0, n=0, label="", baud=0, result=None, started=time.time())

        def progress(i, n, label, baud):
            det.update(i=i + 1, n=n, label=label, baud=baud)

        async def run():
            try:
                async with RigctldPause(h.cfg, getattr(h, "supervisor", None)):
                    det["result"] = await detect(ports, model=req.model, progress=progress,
                                                 current=(h.cfg.rig or {}).get("device", ""))
            except Exception as e:  # noqa: BLE001
                det["result"] = {"found": False, "error": str(e)}
            finally:
                det["running"] = False
                if det.get("result", {}).get("found"):
                    r = det["result"]
                    h.store.log("rig", "rig", f"Detect: {r.get('name') or 'radio'} on {r['device']} at {r['baud']} baud")
        asyncio.get_running_loop().create_task(run())
        return det

    def device_lists_now():
        from ..hostos import serial_ports
        from ..radiotools import radio_ports
        return radio_ports(serial_ports())

    @app.post("/api/radios/testcat", dependencies=A)
    async def radios_testcat():
        if h.rig is None:
            raise HTTPException(404, "HAMLET isn't running radio control: the simulator never talks to radios."
                                if h.cfg.rig and h.cfg.sim else "Radio control isn't running yet: add it, press Apply, then test.")
        t0 = time.monotonic()
        try:
            st = await h.rig.refresh()
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e) or "no answer", "model": (h.cfg.rig or {}).get("model"),
                    "device": (h.cfg.rig or {}).get("device"), "baud": (h.cfg.rig or {}).get("baud")}
        return {"ok": True, "ms": round((time.monotonic() - t0) * 1000), "freq": st.get("freq"), "mode": st.get("mode"),
                "power_set_w": st.get("power_set_w"), "name": h.rig.name}

    # ------------------------------------------------------------- helper programs (helpers.py, pkghelper.py)
    def helpers_can() -> bool:
        from ..hostos import IS_MAC, IS_WINDOWS
        return not (IS_WINDOWS or IS_MAC) and h.cfg.system.get("manage") == "systemd-user"

    def helper_status(name: str) -> dict:
        from .. import helpers as H
        if name not in H.PROGRAMS:
            raise HTTPException(404, f"unknown program {name}")
        return H.status(name, h.data_dir, h.cfg, can=helpers_can())

    @app.get("/api/helpers/{name}", dependencies=A)
    def helpers_get(name: str):
        """A helper program (jf8call, xara, fldigi): installed? ready-made copy? packages missing? room for it?"""
        return helper_status(name)

    @app.post("/api/helpers/{name}/install", dependencies=A)
    def helpers_install(name: str):
        """Download the ready-made program (or build JF8Call where there's no ready-made copy), in the background."""
        from .. import helpers as H
        from .. import jf8install as J
        need_attended()
        st = helper_status(name)
        if not st["can_install"]:
            raise HTTPException(400, "Installing helper programs is for Linux stations running as a service (a Pi).")
        if st["how"] == "packages":
            raise HTTPException(409, f"{st['label']} comes from the system packages: install those")
        if st["how"] == "none":
            raise HTTPException(409, f"There's no ready-made {st['label']} for this computer: build it from source")
        if st["space"]:
            raise HTTPException(409, st["space"])
        if st["how"] == "build" and st["missing"]:
            raise HTTPException(409, "The build needs system packages first: " + st["sudo"])
        try:
            return H.start_background(h.data_dir, name) if st["how"] == "download" else J.start_background(h.data_dir)
        except (H.HelperError, J.InstallError) as e:
            raise HTTPException(500, str(e))

    @app.post("/api/helpers/{name}/packages", dependencies=A)
    def helpers_packages(name: str):
        """Install the system packages the program needs, through the package helper (hamlet setup packages)."""
        from .. import pkghelper as P
        need_attended()
        st = helper_status(name)
        if not st["missing"]:
            return st["packages"]
        if not st["helper"].get("ok"):
            raise HTTPException(409, "Run this once over SSH: " + st["sudo"]
                                + " (or run `hamlet setup packages` once, and this button does it from here)")
        try:
            return P.start_background(h.data_dir, st["bundle"])
        except (RuntimeError, ValueError) as e:
            raise HTTPException(500, str(e))

    @app.get("/api/radios/js8", dependencies=A)
    def radios_js8():
        """Kept for older pages: JF8Call's state in the old shape, plus the new fields."""
        st = helper_status("jf8call")
        return {**st, "progress": st["progress"]}

    @app.post("/api/radios/js8/install", dependencies=A)
    def radios_js8_install():
        return helpers_install("jf8call")

    @app.get("/api/radios/tune", dependencies=A)
    def radios_tune_status():
        return tuner.status()

    @app.post("/api/radios/tune", dependencies=A)
    async def radios_tune(req: TuneReq):
        if not req.on:
            return await tuner.stop()
        if det.get("running"):
            raise HTTPException(409, "Detect is running: wait for it to finish.")
        try:
            return await tuner.start(req.watts, auto=req.auto)
        except TuneError as e:
            raise HTTPException(400, str(e))
        except Exception as e:  # noqa: BLE001 (rigctld down...)
            raise HTTPException(503, f"radio not reachable: {e}")

    @app.post("/api/radios/apply", dependencies=A)
    async def radios_apply(edit: dict):
        from ..radios import Applier
        g = h.station.guard
        g.activity()
        if g.state() != "attended" and not h.cfg.listen_only:
            raise HTTPException(409, "Changing radio settings needs you attended (console open and active).")
        res = await Applier(h.cfg, supervisor=getattr(h, "supervisor", None)).apply(edit)
        if res.get("ok") and res.get("changed"):
            h.store.log("radios", "config", res["message"])
            h.bus.publish("site", text="Radio settings: " + res["message"])
            if res.get("restart_self"):
                restart_self()
        return res

    def restart_self():
        """Reload with the new hamlet.toml. `hamlet run` restarts in-process (any OS); otherwise exit and let
        the service manager (systemd Restart=always) bring us back."""
        server = getattr(app.state, "server", None)
        if server is not None:
            def go():
                app.state.restart_requested = True
                server.should_exit = True
            asyncio.get_running_loop().call_later(1.5, go)
        else:
            import os
            asyncio.get_running_loop().call_later(1.5, os._exit, 0)

    app.state.restart_self = restart_self

    @app.post("/api/chat/{call}/accept", dependencies=A)
    async def chat_accept(call: str):
        try:
            await h.station.chat_accept(call)
        except KeyError:
            raise HTTPException(404, f"{call} is not connected")
        return {"ok": True}

    @app.post("/api/chat/{call}", dependencies=A)
    async def chat_say(call: str, req: TextReq):
        try:
            await h.station.chat_say(call, req.text)
        except KeyError:
            raise HTTPException(404, f"{call} is not connected")
        return {"ok": True}

    @app.post("/api/term/connect", dependencies=A)
    async def term_connect(req: ConnectReq):
        try:
            await h.station.term_connect(req.port, req.call, req.via, bw=req.bw)
        except (KeyError, ValueError) as e:
            raise HTTPException(400, str(e.args[0]) if e.args else str(e))
        return {"ok": True}

    @app.post("/api/term/{call}", dependencies=A)
    async def term_send(call: str, req: TextReq):
        try:
            await h.station.term_send(call, req.text)
        except KeyError:
            raise HTTPException(404, f"not connected to {call}")
        return {"ok": True}

    @app.post("/api/term/{call}/close", dependencies=A)
    async def term_close(call: str, abort: bool = False):
        await h.station.term_close(call, abort=abort)
        return {"ok": True}

    # ------------------------------------------------------------- simulator controls
    def _need_sim():
        if dw is None:
            raise HTTPException(404, "not in simulator mode")

    @app.post("/api/sim/aprs", dependencies=A)
    async def sim_aprs(req: SimAprs):
        _need_sim()
        aprs_ch = next((c for c in h.cfg.channels if c.kind == "aprs"), None)
        if not aprs_ch:
            raise HTTPException(400, "no APRS mode set up")
        sim_aprs.n = getattr(sim_aprs, "n", 0) + 1
        await dw.rx_aprs(h.cfg.dw_port(aprs_ch), req.frm.upper(), aprs_ch.call, req.text, msgid=str(sim_aprs.n))
        return {"ok": True}

    @app.post("/api/sim/beacon", dependencies=A)
    async def sim_beacon(req: SimAprs):
        _need_sim()
        await dw.rx_raw(_dw(req.port), req.frm.upper(), "APRS", req.text.encode())
        return {"ok": True}

    def _dw(port: int) -> int:  # a mode's HAMLET port -> its radio's Direwolf channel (what the fake Direwolf speaks)
        ch = h.cfg.by_port(port)
        return h.cfg.dw_port(ch) if ch is not None and ch.uses_direwolf else port

    def _pkt_target(port: int) -> str:
        ch = h.cfg.by_port(port)
        if not ch or ch.kind != "packet":
            raise HTTPException(400, f"no packet mode on port {port}")
        return ch.call

    @app.post("/api/sim/connect", dependencies=A)
    async def sim_connect(req: SimPkt):
        _need_sim()
        ok = await dw.connect(_dw(req.port), req.frm, _pkt_target(req.port))
        return {"ok": ok}

    @app.post("/api/sim/send", dependencies=A)
    async def sim_send(req: SimPkt):
        _need_sim()
        await dw.send(_dw(req.port), req.frm, _pkt_target(req.port), req.text + "\r")
        return {"ok": True}

    @app.post("/api/sim/disconnect", dependencies=A)
    async def sim_disconnect(req: SimPkt):
        _need_sim()
        await dw.disconnect(req.port, req.frm, _pkt_target(req.port))
        return {"ok": True}

    @app.post("/api/sim/js8", dependencies=A)
    async def sim_js8(req: SimJs8):
        _need_sim()
        ch = next((c for c in h.cfg.channels if c.kind == "js8"), None)
        if js8 is None or ch is None:
            raise HTTPException(400, "no JS8 mode set up")
        await js8.directed(req.frm.upper(), ch.call, req.text.upper(), cmd=req.cmd.upper())
        return {"ok": True}

    @app.get("/api/sim/screen/{call}", dependencies=A)
    def sim_screen(call: str):
        _need_sim()
        return {"text": dw.screen(call)}

    # ------------------------------------------------------------- live events
    from ..audiomon import AudioTaps
    taps = AudioTaps()
    app.state.taps = taps

    @app.websocket("/ws/audio/{key}")
    async def ws_audio(sock: WebSocket, key: str):
        """Raw 8 kHz 16-bit mono receive audio for the waterfall (binary frames)."""
        from ..audio_share import monitor_device
        if h.cfg.web_password and not (_authorized(h, sock.headers.get("authorization"))
                                       or secrets.compare_digest(sock.cookies.get("hamlet", ""), _token(h))):
            await sock.close(code=4401)
            return
        try:
            ch = h.cfg.channel(key)
        except KeyError:
            await sock.close(code=4404)
            return
        dev = getattr(app.state, "monitor_override", None) or monitor_device(h.cfg, ch)
        await sock.accept()
        if dev is None:
            await sock.send_json({"error": "This radio's sound card isn't shared, so the waterfall can't listen "
                                           "while Direwolf does. Shared audio needs [system] manage = \"systemd-user\"."})
            await sock.close()
            return
        tap = taps.tap(key, dev)
        q = await tap.join()

        async def pump():
            while True:
                data = await q.get()
                if data is None:
                    await sock.send_json({"error": tap.error or "audio stopped"})
                    return
                await sock.send_bytes(data)

        async def watch():  # returns when the browser goes away
            while (await sock.receive())["type"] != "websocket.disconnect":
                pass

        tasks = [asyncio.create_task(pump()), asyncio.create_task(watch())]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        except (WebSocketDisconnect, RuntimeError, asyncio.CancelledError):
            pass
        finally:
            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await tap.leave(q)

    @app.websocket("/ws")
    async def ws(sock: WebSocket):
        if h.cfg.web_password and not (_authorized(h, sock.headers.get("authorization"))
                                       or secrets.compare_digest(sock.cookies.get("hamlet", ""), _token(h))):
            await sock.close(code=4401)
            return
        await sock.accept()
        q = h.bus.subscribe()
        try:
            while True:
                ev = await q.get()
                await sock.send_json(ev)
        except (WebSocketDisconnect, RuntimeError, asyncio.CancelledError):
            pass
        finally:
            h.bus.unsubscribe(q)

    return app
