"""tf_reduce.py for one border's DS: the per-event time-frequency file of EVERY event (ev_tf.py), reduced to what the story menu
draws, over only the events a border calls DS (their times in a small JSON, matched within 5 ms).

  python tf_reduce_mask.py <evtf_all.npz> <ds_times.json> <out.npz>
"""
import json
import sys

import numpy as np

src, mfile, out = sys.argv[1], sys.argv[2], sys.argv[3]
z = np.load(src)
M = json.load(open(mfile))
F, TB = z["freqs"], z["tb"]
labs = sorted({k.split("|")[0] for k in z.files if "|" in k})
A = (TB >= 50) & (TB <= 150)
B = (TB >= -150) & (TB <= -50)
BANDS = {"th": (4, 12), "b15": (15, 30), "g30": (30, 60), "g60": (60, 100), "rip": (100, 250)}
res = {"freqs": F, "tb": TB}
for l in labs:
    t = z[l + "|t"]
    want = np.sort(np.asarray(M.get(l, []), float))
    if not want.size:
        continue
    j = np.clip(np.searchsorted(want, t), 1, max(1, want.size - 1))
    j0, j1 = np.clip(j - 1, 0, want.size - 1), np.clip(j, 0, want.size - 1)
    near = np.minimum(np.abs(want[j0] - t), np.abs(want[j1] - t))
    keep = near <= 0.005
    ev = z[l + "|ev"][keep]
    res[l + "|map"] = ev.mean(axis=0).astype(np.float32)
    res[l + "|map_med"] = np.median(ev, axis=0).astype(np.float32)
    res[l + "|n"] = np.array([ev.shape[0]])
    res[l + "|rd_sd"] = z[l + "|rd_sd"]
    res[l + "|types"] = z[l + "|types"][keep]
    res[l + "|t"] = t[keep]
    spec = ev[:, :, A].mean(axis=2) - ev[:, :, B].mean(axis=2)
    res[l + "|spec"] = spec.mean(axis=0).astype(np.float32)
    res[l + "|spec_med"] = np.median(spec, axis=0).astype(np.float32)
    for nm, (lo, hi) in BANDS.items():
        m = (F >= lo) & (F <= hi)
        res["%s|%s_near" % (l, nm)] = spec[:, m].mean(axis=1).astype(np.float32)
    print(l, "all", t.size, "kept", int(keep.sum()), "of", want.size, "wanted", flush=True)
np.savez_compressed(out, **res)
print("wrote", out)
