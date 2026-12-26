"""tools/sdrmulti.py band presets (Rich, 2026-12-25: "can we monitor 80 and 40 on olivia?").

One RSP1A sees a 96 kHz slice, so the monitor Pi listens on one band at a time. `--band NAME=CENTRE:rx=dial,...`
presets retune the SDR and every receiver live; a receiver with no frequency on a band goes silent (its program
keeps running). Asked over the tap port: "!band" (where are you?) and "!band 40" (go there). The choice survives a
restart (--band-file). Runs here against a stand-in SDR; skipped where numpy/scipy aren't installed.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / "tools" / "sdrmulti.py"
PY = os.environ.get("SDRMULTI_PY") or next(
    (p for p in (sys.executable, str(Path.home() / ".hermes/cache/scratch/sdrvenv/bin/python"))
     if Path(p).exists() and subprocess.run([p, "-c", "import numpy, scipy"], capture_output=True).returncode == 0), None)
pytestmark = pytest.mark.skipif(PY is None, reason="needs numpy + scipy")

STUB = '''
import time, numpy as np
SOAPY_SDR_RX, SOAPY_SDR_CF32 = 0, "CF32"
class _R:
    def __init__(self, n): self.ret = n
class Device:
    def __init__(self, *a): self.f = None
    def setSampleRate(self, *a): pass
    def setBandwidth(self, *a): pass
    def setFrequency(self, d, c, f):
        self.f = f
        open(__import__("os").environ["STUB_FREQ"], "a").write(f"{int(f)}\\n")
    def writeSetting(self, *a): pass
    def setGainMode(self, *a): pass
    def setGain(self, *a): pass
    def setupStream(self, *a): return 1
    def activateStream(self, *a): pass
    def deactivateStream(self, *a): pass
    def closeStream(self, *a): pass
    def readStream(self, st, bufs, n, timeoutUs=0):
        time.sleep(n / 96000)
        bufs[0][:n] = (np.random.randn(n) + 1j * np.random.randn(n)).astype(np.complex64) * 1e-3
        return _R(n)
'''

BANDS = ["20=14066000:js8=14078000,psk=14070000,pkt=14105000,oli=14071000,cw=14059300,cwwide=14042000",
         "40=7055000:js8=7078000,psk=7070000,oli=7072000,cw=7029300,cwwide=7018000",
         "80=3557000:js8=3578000,psk=3580000,oli=3581500,cw=3529300,cwwide=3520000"]


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def start(tmp_path, bands=BANDS):
    (tmp_path / "stub").mkdir(exist_ok=True)
    (tmp_path / "stub" / "SoapySDR.py").write_text(STUB)
    aplay = tmp_path / "stub" / "aplay"
    aplay.write_text("#!/bin/sh\nexec cat > /dev/null\n")
    aplay.chmod(0o755)
    port = free_port()
    env = dict(os.environ, PYTHONPATH=str(tmp_path / "stub"), PATH=f"{tmp_path / 'stub'}:{os.environ['PATH']}",
               STUB_FREQ=str(tmp_path / "freqs"))
    args = [PY, str(TOOL), "--rate", "96000", "--center", "14066000",
            "--rx", "js8=14078000@0", "--rx", "psk=14070000@1", "--rx", "pkt=14105000@2:lsb", "--rx", "oli=14071000@3",
            "--rx", "cw=14059300@4", "--wide", "cwwide=14042000", "--tap-port", str(port),
            "--band-file", str(tmp_path / "band")] + [x for b in bands for x in ("--band", b)]
    p = subprocess.Popen(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p, port


def ask(port, cmd, timeout=10):
    t = time.time() + timeout
    while True:
        try:
            with socket.create_connection(("127.0.0.1", port), 2) as s:
                s.sendall(cmd.encode() + b"\n")
                s.settimeout(5)
                data = b""
                while not data.endswith(b"\n"):
                    c = s.recv(4096)
                    if not c:
                        break
                    data += c
                return json.loads(data)
        except (ConnectionRefusedError, OSError):
            if time.time() > t:
                raise
            time.sleep(0.2)


@pytest.fixture
def sdr(tmp_path):
    p, port = start(tmp_path)
    yield p, port, tmp_path
    p.terminate()
    p.wait(5)


def test_says_where_it_is(sdr):
    p, port, tmp = sdr
    r = ask(port, "!band")
    assert r["band"] == "20" and r["bands"] == ["20", "40", "80"] and r["rx"]["oli"] == 14071000


def test_goes_to_40_and_mutes_what_has_no_frequency_there(sdr):
    p, port, tmp = sdr
    r = ask(port, "!band 40")
    assert r["ok"] and r["band"] == "40" and r["center"] == 7055000
    assert r["rx"]["oli"] == 7072000 and r["rx"]["pkt"] is None
    time.sleep(0.6)
    assert (tmp / "freqs").read_text().split()[-1] == "7055000"  # the SDR itself retuned
    assert (tmp / "band").read_text().strip() == "40"
    assert ask(port, "!band")["band"] == "40" and p.poll() is None  # still running, still feeding


def test_unknown_band_is_refused(sdr):
    p, port, tmp = sdr
    r = ask(port, "!band 15")
    assert not r["ok"] and "15" in r["error"] and ask(port, "!band")["band"] == "20"


def test_restart_comes_back_on_the_saved_band(tmp_path):
    (tmp_path / "band").write_text("80\n")
    p, port = start(tmp_path)
    try:
        assert ask(port, "!band")["band"] == "80"
        assert (tmp_path / "freqs").read_text().split()[0] == "3557000"
    finally:
        p.terminate()
        p.wait(5)


def test_a_bad_preset_stops_it_at_start(tmp_path):
    p, port = start(tmp_path, BANDS + ["bad=7300000:oli=7072000"])  # 228 kHz away: outside the 96 kHz slice
    assert p.wait(15) != 0
    assert b"bad" in p.stderr.read()
