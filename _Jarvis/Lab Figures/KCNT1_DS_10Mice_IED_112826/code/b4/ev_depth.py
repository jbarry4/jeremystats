"""Event by event and depth by depth, before and after each event (from the before / after reads, around_read.py, every event):
for each of the seven bands (1-4, 4-12, 15-30, 30-60, 60-100, 100-250 Hz, multi-unit activity), the band's envelope averaged over
the good contacts of a depth bin, then log2(50 to 150 ms after over 150 to 50 ms before). Depth bins as the battery's: the whole
shank and u from -1.5 to 1.5 in steps of 0.5 (u: 0 at the upper blade's main sink, 1 at the lower blade's), with the layers held
fixed per recording (a JSON of U and L, in rows).

  python ev_depth.py <around folder> <layers.json> <out.npz>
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
DEPTHS = [("shank", None)] + [("u%+.1f_%+.1f" % (lo, lo + 0.5), (lo, lo + 0.5)) for lo in np.arange(-1.5, 1.5, 0.5)]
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
    k = LAY[lab]
    u = (np.arange(E.shape[2]) - k["U"]) / (k["L"] - k["U"])
    for bi, bn in enumerate(BANDS):
        X = E[:, bi]
        good = np.isfinite(X).all(axis=(0, 2)) & (np.nanmean(X, axis=(0, 2)) > 0)
        for dn, rng in DEPTHS:
            m = good if rng is None else good & (u >= rng[0]) & (u < rng[1])
            if m.sum() < 1:
                continue
            S = X[:, m].mean(axis=1)
            res["%s|%s|%s" % (lab, bn, dn)] = np.log2(np.maximum(S[:, AFT].mean(axis=1), 1e-12) /
                                                      np.maximum(S[:, BEF].mean(axis=1), 1e-12)).astype(np.float32)
    res[lab + "|t"] = z["t"][ev]
    print(lab, int(ev.sum()), flush=True)
np.savez_compressed(out, **res)
print("wrote", out)
