"""Event by event, before and after each dentate spike, from the before / after reads (around_read.py: every Halo-set event,
+-500 ms, 10 ms bins, 64 contacts). Run on the VACC (the reads are 1.3 GB); writes one small file.

Per event, the band's envelope averaged over the whole shank's contacts, then log2(after / before) for the near windows
(50 to 150 ms after over 150 to 50 ms before, as the battery's 'near') and the far ones (200 to 500 over 500 to 200), for
all seven bands (1-4, 4-12, 15-30, 30-60, 60-100, 100-250 Hz and multi-unit activity); and each window against the random
moments of the same recording (log2(event / random mean), '<band>_pre' -150 to -50 ms, '<band>_post' 50 to 150 ms).

  python ev_around.py <around folder> <out.npz>
"""
import glob
import os
import sys

import numpy as np

src, out = sys.argv[1], sys.argv[2]
t = np.arange(101) * 10 - 500.0
W = {"near": ((t >= 50) & (t <= 150), (t >= -150) & (t <= -50)), "far": ((t >= 200) & (t <= 500), (t >= -500) & (t <= -200))}
BANDS = {"d14": 0, "th": 1, "b15": 2, "g30": 3, "g60": 4, "rip": 5, "mua": 6}
res = {}
for f in sorted(glob.glob(os.path.join(src, "m*.npz"))):
    lab = os.path.basename(f)[:-4]
    z = np.load(f)
    env, kind, done = z["env"], z["kind"], z["done"]
    ev = (kind == 0) & done
    if ev.sum() < 5:
        continue
    E = env[ev].astype(np.float32)                     # n x 7 x 64 x 101
    RM = env[(kind == 1) & done].astype(np.float32).mean(axis=0)     # 7 x 64 x 101: the random moments' mean
    for nm, bi in BANDS.items():
        X = E[:, bi]                                    # n x 64 x 101
        good = np.isfinite(X).all(axis=(0, 2)) & (np.nanmean(X, axis=(0, 2)) > 0)
        S = X[:, good].mean(axis=1)                     # n x 101: whole shank
        Rs = RM[bi][good].mean(axis=0)                  # 101
        for wn, (a, b) in W.items():
            pa, pb = S[:, a].mean(axis=1), S[:, b].mean(axis=1)
            res["%s|%s_%s" % (lab, nm, wn)] = np.log2(np.maximum(pa, 1e-12) / np.maximum(pb, 1e-12)).astype(np.float32)
        a, b = W["near"]
        res["%s|%s_post" % (lab, nm)] = np.log2(np.maximum(S[:, a].mean(axis=1), 1e-12) / max(Rs[a].mean(), 1e-12)).astype(np.float32)
        res["%s|%s_pre" % (lab, nm)] = np.log2(np.maximum(S[:, b].mean(axis=1), 1e-12) / max(Rs[b].mean(), 1e-12)).astype(np.float32)
    res[lab + "|t"] = z["t"][ev]
    print(lab, int(ev.sum()), flush=True)
np.savez_compressed(out, **res)
print("wrote", out)
