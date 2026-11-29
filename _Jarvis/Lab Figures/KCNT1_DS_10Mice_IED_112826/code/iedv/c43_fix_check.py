"""Contact 43's fault and two remedies, on one KCNT1 recording, on a VACC compute node (read-only copies on scratch).

  gain        contact 43's voltage against the cubic prediction from its neighbours (41, 42, 44, 45: -1, 4, 4, -1 over 6),
              1-300 Hz at 2 kHz, every 60 s of the recording on its own: slope (the gain) and r^2. The same for two healthy
              contacts (30 and 52, with their own neighbours) as the yardstick: a sound contact should come out at 1.
  CSD         the average of every Lock event (the 1-300 Hz LFP, -50 to +50 ms, all 64 contacts, contact 59 filled from its
              neighbours), its CSD (second difference, 20 um, Jarvis's 3-point smoothing) three ways:
                as recorded / contact 43 divided by its gain / contact 43 made again from its neighbours (cubic)

  python c43_fix_check.py <all.json> <lab> <out folder>
"""
import json
import os
import sys

import numpy as np
from scipy import signal

APP = os.environ.get("JAPP", "/gpfs2/scratch/sakhava1/kcnt1_n10/app")
sys.path.insert(0, APP)
from backend import csc  # noqa: E402

cfg = json.load(open(sys.argv[1]))
lab, OUT = sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)
M = next(m for m in cfg["mice"] if m["lab"] == lab)
S = csc.open_session(M["path"], invert=True)
FS, DUR = float(S["fs"]), float(S["duration_s"])
CH = {int(c["number"]): c for c in S["channels"] if 1 <= int(c["number"]) <= 64}
Q = int(round(FS / 2000.0))
F2 = FS / Q
N2 = int(DUR * F2)
SOS = signal.butter(3, [1.0, 300.0], btype="band", fs=FS, output="sos")


def whole(num):
    lf = np.zeros(N2, np.float32)
    step, pad, t = 60.0, 1.0, 0.0
    while t < DUR:
        x, a0, _ = csc._read_channel_window(S, CH[num], max(0.0, t - pad), min(DUR, t + step + pad))
        x = np.asarray(x, np.float64)
        i0 = int(round((t - a0) * FS))
        n = int(round(min(step, DUR - t) * FS))
        j0 = int(round(t * F2))
        y = signal.sosfiltfilt(SOS, x)[i0:i0 + n][::Q]
        m = min(len(y), N2 - j0)
        lf[j0:j0 + m] = y[:m]
        t += step
    return lf


L = np.zeros((64, N2), np.float32)
for c in sorted(CH):
    if c != 59:
        L[c - 1] = whole(c)
L[58] = 0.5 * (L[57] + L[59])


def gain_of(c):
    seg = int(60 * F2)
    out = []
    for a in range(0, N2 - seg + 1, seg):
        y = L[c - 1, a:a + seg].astype(float)
        p = (-L[c - 3, a:a + seg] + 4 * L[c - 2, a:a + seg] + 4 * L[c, a:a + seg] - L[c + 1, a:a + seg]).astype(float) / 6.0
        g = float(p @ y / (p @ p))
        r2 = 1.0 - float(((y - g * p) ** 2).sum() / ((y - y.mean()) ** 2).sum())
        out.append((g, r2))
    G = np.array(out)
    return {"median_gain": float(np.median(G[:, 0])), "iqr": [float(np.percentile(G[:, 0], 25)), float(np.percentile(G[:, 0], 75))],
            "median_r2": float(np.median(G[:, 1])), "n_minutes": int(len(G)), "per_minute": G[:, 0].round(4).tolist()}


gains = {c: gain_of(c) for c in (43, 30, 52)}
g43 = gains[43]["median_gain"]
t_ev = np.array([e["t"] for e in M["events"]], float)
w = int(0.05 * F2)
idx = [int(round(t * F2)) for t in t_ev if w <= int(round(t * F2)) < N2 - w]
avg = np.mean([L[:, i - w:i + w + 1] for i in idx], axis=0).astype(float)          # 64 x 201


def csd(V):
    C = np.zeros_like(V)
    C[1:-1] = -(V[:-2] - 2 * V[1:-1] + V[2:]) / (20.0 ** 2)
    K = np.array([0.25, 0.5, 0.25])
    return np.apply_along_axis(lambda v: np.convolve(v, K, mode="same"), 0, C)


fixed = avg.copy()
fixed[42] = avg[42] / g43
filled = avg.copy()
filled[42] = (-avg[40] + 4 * avg[41] + 4 * avg[43] - avg[44]) / 6.0
res = {"lab": lab, "n_events": len(idx), "gains": gains, "fs_out": F2}
np.savez_compressed(os.path.join(OUT, lab + ".npz"), lfp=avg, csd_raw=csd(avg), csd_gain=csd(fixed), csd_fill=csd(filled))
json.dump(res, open(os.path.join(OUT, lab + ".json"), "w"))
print("DONE", lab, "gain 43 %.3f (IQR %.3f-%.3f, r2 %.3f) | contact 30 %.3f | contact 52 %.3f" % (
    g43, gains[43]["iqr"][0], gains[43]["iqr"][1], gains[43]["median_r2"], gains[30]["median_gain"], gains[52]["median_gain"]), flush=True)
