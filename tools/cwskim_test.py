#!/usr/bin/env python3
"""Live CW skimmer test on the SDR monitor Pi: feed the wide 'cwwide' tap into csdr-cwskimmer for N seconds,
then summarise what it decoded (frequencies merged across neighbouring 100 Hz slots, callsigns found) and its CPU.

    python3 cwskim_test.py 900 14042000
"""
import collections, re, resource, socket, subprocess, sys, time

SECS, DIAL = int(sys.argv[1]), float(sys.argv[2])
SKIM = "/home/rich/src/csdr-skimmer/csdr-cwskimmer"
CALL = re.compile(r"\b(?:[A-Z]{1,2}|[A-Z][0-9]|[0-9][A-Z])[0-9][A-Z]{1,4}\b")

s = socket.create_connection(("127.0.0.1", 8073))
s.sendall(b"cwwide\n")
out = open("/tmp/cwskim.out", "w")
p = subprocess.Popen([SKIM, "-i", "-r", "48000", "-n", "16"], stdin=subprocess.PIPE, stdout=out)
t0, nbytes = time.time(), 0
while time.time() - t0 < SECS:
    b = s.recv(65536)
    if not b:
        break
    nbytes += len(b)
    p.stdin.write(b)
p.stdin.close()
p.wait()
out.close()
cpu = resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime
print(f"fed {nbytes / 2 / (time.time() - t0):.0f} samples/s for {SECS} s; skimmer CPU {cpu / SECS * 100:.1f}% of one core")

text, snr = collections.defaultdict(str), collections.defaultdict(list)
for line in open("/tmp/cwskim.out", errors="replace"):
    m = re.match(r"(\d+):(-?\d+):(.*)", line.rstrip("\n"))
    if m:
        f = int(m.group(1))
        text[f] += m.group(3)
        snr[f].append(int(m.group(2)))
groups, cur = [], []  # neighbouring 100 Hz slots carrying text = one signal; keep the slot with the most text
for f in sorted(f for f in text if len(text[f].strip()) > 3):
    if cur and f - cur[-1] > 100:
        groups.append(cur)
        cur = []
    cur.append(f)
if cur:
    groups.append(cur)
calls = collections.Counter()
print(f"signals with decoded text: {len(groups)}")
for g in groups:
    best = max(g, key=lambda f: len(text[f].strip()))
    t = re.sub(r"\s+", " ", text[best]).strip()
    c = sorted(set(CALL.findall(t)))
    calls.update(c)
    print(f"{(DIAL + best) / 1e6:.4f} MHz  snr {max(snr[best]):>3} dB  calls {','.join(c) or '-':<20} {t[-90:]}")
print("callsigns seen:", ", ".join(f"{k}x{v}" for k, v in calls.most_common(25)) or "none")
