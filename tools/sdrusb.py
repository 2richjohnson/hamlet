#!/usr/bin/env python3
"""SDR -> USB audio for one band (receive only). Writes 48 kHz mono S16 to stdout (pipe into aplay).

The RSP1A is tuned 20 kHz below the dial so its DC spike stays out of the passband; the dial is shifted to 0 Hz in
software and only the upper sideband (+100..+3100 Hz) is kept, like a radio in USB with a 3 kHz filter.
"""
import argparse, signal, sys, time
import numpy as np
import SoapySDR
from SoapySDR import SOAPY_SDR_RX, SOAPY_SDR_CF32
from scipy.signal import firwin, lfilter

ap = argparse.ArgumentParser()
ap.add_argument("--dial", type=float, default=14.078e6, help="dial frequency in Hz (USB)")
ap.add_argument("--rate", type=float, default=96000)
ap.add_argument("--offset", type=float, default=20000, help="tune this far below the dial (Hz)")
ap.add_argument("--gain", default="agc", help="'agc' or an IF gain reduction in dB (20-59)")
ap.add_argument("--lna", default="4", help="RF gain select 0-9 (RSP1A LNA state)")
ap.add_argument("--level", action="store_true", help="print audio level to stderr every 5 s")
ap.add_argument("--stereo", action="store_true", help="write 2 channels (the same audio in both)")
a = ap.parse_args()

dev = SoapySDR.Device("driver=sdrplay")
dev.setSampleRate(SOAPY_SDR_RX, 0, a.rate)
dev.setBandwidth(SOAPY_SDR_RX, 0, 200e3)
dev.setFrequency(SOAPY_SDR_RX, 0, a.dial - a.offset)
dev.writeSetting("rfgain_sel", a.lna)
if a.gain == "agc":
    dev.setGainMode(SOAPY_SDR_RX, 0, True)
else:
    dev.setGainMode(SOAPY_SDR_RX, 0, False)
    dev.setGain(SOAPY_SDR_RX, 0, "IFGR", float(a.gain))
st = dev.setupStream(SOAPY_SDR_RX, SOAPY_SDR_CF32)
dev.activateStream(st)

fs, N = a.rate, 8192
taps = firwin(255, 1550, fs=fs)            # +-1.55 kHz lowpass, used around 1.6 kHz -> 50..3150 Hz USB
zi = np.zeros(len(taps) - 1, dtype=np.complex64)
buf = np.empty(N, np.complex64)
n0 = 0                                      # running sample index for continuous mixing phase
w_in = -2j * np.pi * (a.offset + 1600) / fs  # dial+1.6 kHz -> 0 Hz
w_out = 2j * np.pi * 1600 / fs
agc, last = 0.05, time.time()
running = True
signal.signal(signal.SIGTERM, lambda *_: globals().__setitem__("running", False))
out = sys.stdout.buffer
try:
    while running:
        r = dev.readStream(st, [buf], N, timeoutUs=1000000)
        if r.ret <= 0:
            continue
        x = buf[: r.ret]
        n = np.arange(n0, n0 + len(x))
        y, zi = lfilter(taps, 1.0, x * np.exp(w_in * n), zi=zi)
        audio = np.real(y * np.exp(w_out * n))
        n0 += len(x)
        audio = audio[(0 - n0 + len(x)) % 2::2]  # 96k -> 48k (keeps phase across blocks)
        pk = float(np.percentile(np.abs(audio), 99)) if len(audio) else 0.0
        agc = 0.98 * agc + 0.02 * max(pk, 1e-6)  # slow AGC: 99th percentile -> about -12 dBFS
        pcm = np.clip(audio * (0.25 / agc) * 32767, -32767, 32767).astype("<i2")
        out.write((np.repeat(pcm, 2) if a.stereo else pcm).tobytes())
        if a.level and time.time() - last > 5:
            last = time.time()
            print(f"rf p99 {pk:.2e}  agc {agc:.2e}  out rms {np.sqrt(np.mean(pcm.astype(float)**2))/32767:.3f}",
                  file=sys.stderr, flush=True)
except BrokenPipeError:
    pass
finally:
    dev.deactivateStream(st)
    dev.closeStream(st)
