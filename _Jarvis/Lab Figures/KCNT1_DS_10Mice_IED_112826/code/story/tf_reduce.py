"""Reduce ev_tf.py's per-event time-frequency file to what the story menu draws (light; a few MB in, under 1 MB out).

Per mouse: the mean map over events (log2 power over the random moments, whole shank), the depth-bin maps, the spread of single
random moments; per event: power after over before (log2, 50 to 150 ms over -150 to -50 ms) in each of the battery's bands
(4-12, 15-30, 30-60, 60-100, 100-250 Hz; mean over the wavelet frequencies inside the band), and the 'answer spectrum'
(after over before at every frequency).

  python tf_reduce.py <evtf.npz> <out.npz>
"""
import sys

import numpy as np

src, out = sys.argv[1], sys.argv[2]
z = np.load(src)
F, TB = z["freqs"], z["tb"]
labs = sorted({k.split("|")[0] for k in z.files if "|" in k})
A = (TB >= 50) & (TB <= 150)
B = (TB >= -150) & (TB <= -50)
BANDS = {"th": (4, 12), "b15": (15, 30), "g30": (30, 60), "g60": (60, 100), "rip": (100, 250)}
res = {"freqs": F, "tb": TB}
for l in labs:
    ev = z[l + "|ev"]                                    # n x F x T
    res[l + "|map"] = ev.mean(axis=0).astype(np.float32)
    res[l + "|map_med"] = np.median(ev, axis=0).astype(np.float32)
    res[l + "|n"] = np.array([ev.shape[0]])
    res[l + "|u"] = z[l + "|u"]
    res[l + "|ubins"] = z[l + "|ubins"]
    res[l + "|rd_sd"] = z[l + "|rd_sd"]
    res[l + "|types"] = z[l + "|types"]
    res[l + "|t"] = z[l + "|t"]
    spec = ev[:, :, A].mean(axis=2) - ev[:, :, B].mean(axis=2)       # n x F: after over before (log2)
    res[l + "|spec"] = spec.mean(axis=0).astype(np.float32)
    res[l + "|spec_med"] = np.median(spec, axis=0).astype(np.float32)
    res[l + "|pre"] = ev[:, :, B].mean(axis=2).mean(axis=0).astype(np.float32)      # F: before vs random moments
    res[l + "|post"] = ev[:, :, A].mean(axis=2).mean(axis=0).astype(np.float32)
    for nm, (lo, hi) in BANDS.items():
        m = (F >= lo) & (F <= hi)
        res["%s|%s_near" % (l, nm)] = spec[:, m].mean(axis=1).astype(np.float32)
    print(l, ev.shape)
np.savez_compressed(out, **res)
print("wrote", out)
