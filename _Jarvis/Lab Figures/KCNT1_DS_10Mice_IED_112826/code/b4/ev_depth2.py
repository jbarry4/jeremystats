"""Event by event, before and after each event, in ANATOMICAL depth bands (2026-11-29, for a poster: the shank axis u was
unreadable). Each recording's own layers (held fixed: U and L the upper and lower blades' DS main sinks, GU and GL the granule
cell layers' current sources, in contact rows) cut the shank into:
  shank         every good contact
  beyond_upper  past the upper blade's main sink, as far again as that blade's granule-layer-to-sink distance (toward CA1)
  upper_ml      the upper blade: from its main sink to its granule cell layer
  hilus         between the two granule cell layers (the nearest contact when the two sources merge)
  lower_ml      the lower blade: from its granule cell layer to its main sink
  beyond_lower  past the lower blade's main sink, as far again as that blade's granule-layer-to-sink distance
For each of the seven bands (1-4, 4-12, 15-30, 30-60, 60-100, 100-250 Hz, multi-unit activity): the band's envelope averaged over
the good contacts of the depth band, then log2(50 to 150 ms after over 150 to 50 ms before).

  python ev_depth2.py <around folder> <layers.json> <out.npz>
"""
import glob
import json
import os
import sys

import numpy as np

src, lfile, out = sys.argv[1], sys.argv[2], sys.argv[3]
LAY = json.load(open(lfile))
t = np.arange(101) * 10 - 500.0
AFT, BEF = (t >= 50) & (t <= 150), (t >= -150) & (t <= -50)
BANDS = ["d14", "th", "b15", "g30", "g60", "rip", "mua"]


def regions(k, n):
    r = np.arange(n, dtype=float)
    U, GU, GL, L = k["U"], k["GU"], k["GL"], k["L"]
    hil = (r >= GU) & (r <= GL)
    if hil.sum() < 1:
        hil = np.abs(r - 0.5 * (GU + GL)) == np.min(np.abs(r - 0.5 * (GU + GL)))
    return {"shank": np.ones(n, bool), "beyond_upper": (r < U) & (r >= U - (GU - U)), "upper_ml": (r >= U) & (r < GU),
            "hilus": hil, "lower_ml": (r > GL) & (r <= L), "beyond_lower": (r > L) & (r <= L + (L - GL))}


res = {}
for f in sorted(glob.glob(os.path.join(src, "m*.npz"))):
    lab = os.path.basename(f)[:-4]
    if lab not in LAY:
        continue
    z = np.load(f)
    env, kind, done = z["env"], z["kind"], z["done"]
    ev = (kind == 0) & done
    if ev.sum() < 5:
        continue
    E = env[ev].astype(np.float32)                       # n x 7 x 64 x 101
    R = regions(LAY[lab], E.shape[2])
    for bi, bn in enumerate(BANDS):
        X = E[:, bi]
        good = np.isfinite(X).all(axis=(0, 2)) & (np.nanmean(X, axis=(0, 2)) > 0)
        for rn, rm in R.items():
            m = good & rm
            if m.sum() < 1:
                continue
            S = X[:, m].mean(axis=1)
            res["%s|%s|%s" % (lab, bn, rn)] = np.log2(np.maximum(S[:, AFT].mean(axis=1), 1e-12) /
                                                      np.maximum(S[:, BEF].mean(axis=1), 1e-12)).astype(np.float32)
    res[lab + "|t"] = z["t"][ev]
    print(lab, int(ev.sum()), {rn: int(rm.sum()) for rn, rm in R.items()}, flush=True)
np.savez_compressed(out, **res)
print("wrote", out)
