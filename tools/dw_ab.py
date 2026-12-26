#!/usr/bin/env python3
"""Offline A/B of Direwolf 300-baud setups on one recording: decodes per setup, plus frames unique to each."""
import re, subprocess, sys, wave

wav = sys.argv[1]
w = wave.open(wav)
ch, rate = w.getnchannels(), w.getframerate()
raw = w.readframes(w.getnframes())
if ch == 2:  # keep the left channel
    import array
    a = array.array("h", raw); raw = a[0::2].tobytes()

SETUPS = {
    "now (A+, one freq)": ["MODEM 300 1600:1800"],
    "7@30 (A)": ["MODEM 300 1600:1800 7@30 A"],
    "A+ + FIX_BITS 1": ["MODEM 300 1600:1800", "FIX_BITS 1"],
    "7@30 + FIX_BITS 1": ["MODEM 300 1600:1800 7@30 A", "FIX_BITS 1"],
    "5@50 (A)": ["MODEM 300 1600:1800 5@50 A"],
}
res = {}
for name, lines in SETUPS.items():
    conf = "\n".join(["ADEVICE - null", f"ARATE {rate}", "ACHANNELS 1", "CHANNEL 0", "MYCALL N0CALL",
                      *lines, "AGWPORT 0", "KISSPORT 0", ""])
    open("/tmp/ab.conf", "w").write(conf)
    p = subprocess.run(["direwolf", "-c", "/tmp/ab.conf", "-t", "0", "-q", "hd", "-r", str(rate), "-"],
                       input=raw, capture_output=True)
    out = p.stdout.decode("latin1")
    frames = re.findall(r"^\[0[^\]]*\]\s*(\S+>\S+?:.*)$", out, re.M)
    res[name] = frames
    info = re.findall(r"^Channel 0: .*$", out, re.M)
    print(f"{name:22s} {len(frames):4d} frames   {info[0] if info else ''}")
base = set(res["now (A+, one freq)"])
for name, fr in res.items():
    extra = set(fr) - base
    if extra:
        print(f"\n{name}: {len(extra)} not decoded by 'now':")
        for x in sorted(extra)[:8]:
            print("   ", x[:110])
