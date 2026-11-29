"""The polarity test on every Lock event of one KCNT1 recording, on a VACC compute node.

Reads all 64 contacts, the whole recording, 1-300 Hz at 2 kHz (as wt_check.py), finds each event's peak on the measured
contact (largest |10-150 Hz| within 20 ms of the Lock time), and takes every live contact's deflection at that peak (+-2 ms,
against its median -300 to -150 ms). Two numbers, as shape_extra.py computes them:
  same_sign    share of live contacts deflecting the same way as the measured contact
  common_mode  median |deflection| over the largest
The proposed exclusion: same_sign >= 0.8 and common_mode >= 0.8 (the whole shank moving one way, no reversal).

  python polarity_all.py <all.json> <lab> <out folder>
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
lab = sys.argv[2]
OUT = sys.argv[3]
os.makedirs(OUT, exist_ok=True)
M = next(m for m in cfg["mice"] if m["lab"] == lab)
S = csc.open_session(M["path"], invert=True)
assert S.get("ok"), S
FS, DUR = float(S["fs"]), float(S["duration_s"])
CH = {int(c["number"]): c for c in S["channels"] if 1 <= int(c["number"]) <= 64}
Q = int(round(FS / 2000.0))
F2 = FS / Q
N2 = int(DUR * F2)
SOS_LFP = signal.butter(3, [1.0, 300.0], btype="band", fs=FS, output="sos")
SOS_DS = signal.butter(3, [10.0, 150.0], btype="band", fs=F2, output="sos")
ms = lambda v: int(round(v / 1000.0 * F2))


def whole(num):
    lf = np.zeros(N2, np.float32)
    step, pad, t = 60.0, 1.0, 0.0
    while t < DUR:
        x, a0, _ = csc._read_channel_window(S, CH[num], max(0.0, t - pad), min(DUR, t + step + pad))
        x = np.asarray(x, np.float64)
        i0 = int(round((t - a0) * FS))
        n = int(round(min(step, DUR - t) * FS))
        j0 = int(round(t * F2))
        y = signal.sosfiltfilt(SOS_LFP, x)[i0:i0 + n][::Q]
        m = min(len(y), N2 - j0)
        lf[j0:j0 + m] = y[:m]
        t += step
    return lf


bad = set(M["bad"])
LFP = np.zeros((64, N2), np.float32)
for c in sorted(CH):
    if c not in bad:
        LFP[c - 1] = whole(c)
live = [c for c in range(1, 65) if c not in bad and np.any(LFP[c - 1])]
li = np.array([c - 1 for c in live])
band = [c for c in M["band"] if c in CH and c not in bad]
lock_t = np.array([e["t"] for e in M["events"]], float)
idx = np.clip(np.round(lock_t * F2).astype(int), 0, N2 - 1)
DSB = {c: signal.sosfiltfilt(SOS_DS, LFP[c - 1].astype(np.float64)) for c in band}
loud = max(band, key=lambda c: np.median(np.abs(DSB[c][idx])))
s = DSB[loud]
res = []
for e in M["events"]:
    i = int(round(e["t"] * F2))
    a, b = max(ms(300), i - ms(20)), min(N2 - ms(300), i + ms(20) + 1)
    if b <= a:
        res.append(dict(e, same_sign=None, common_mode=None))
        continue
    k = a + int(np.argmax(np.abs(s[a:b])))
    base = np.median(LFP[li, k - ms(300):k - ms(150)], axis=1)
    pk = LFP[li, k - 4:k + 5].astype(np.float64) - base[:, None]
    defl = pk[np.arange(len(li)), np.abs(pk).argmax(1)]
    ref = defl[list(live).index(loud)]
    res.append(dict(e, t_peak=k / F2, same_sign=float(np.mean(np.sign(defl) == np.sign(ref))),
                    common_mode=float(np.median(np.abs(defl)) / np.abs(defl).max())))
json.dump({"lab": lab, "loud": loud, "n_live": len(live), "events": res}, open(os.path.join(OUT, lab + ".json"), "w"))
print("DONE", lab, len(res), flush=True)
