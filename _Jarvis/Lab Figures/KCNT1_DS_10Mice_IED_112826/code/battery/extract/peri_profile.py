"""The peri-DS time course of every band and of multi-unit activity, per mouse, from the before / after reads (around_read.py:
every Halo-set event and as many random moments, +-500 ms, 10 ms bins, 64 contacts). Run on the VACC (the reads are 1.3 GB);
writes one small file to bring home.

Per mouse: the mean envelope over the events and over the random moments (band x contact x time), and for each event the mean
multi-unit envelope 200 to 500 ms after it on every contact (over the random moments' own mean), so the share of events
followed by a burst and its spread can be drawn.

  python peri_profile.py <around folder> <out.npz>
"""
import glob
import os
import sys

import numpy as np

src, out = sys.argv[1], sys.argv[2]
res = {}
for f in sorted(glob.glob(os.path.join(src, "m*.npz"))):
    lab = os.path.basename(f)[:-4]
    z = np.load(f)
    env, kind, done = z["env"], z["kind"], z["done"]
    ev = (kind == 0) & done
    rn = (kind == 1) & done
    if ev.sum() < 5 or rn.sum() < 5:
        continue
    E = env[ev].astype(np.float32)               # n x 7 x 64 x 101
    Rm = env[rn].astype(np.float32)
    t = np.arange(101) * 10 - 500.0
    post = (t >= 200) & (t <= 500)
    near = (t >= 50) & (t <= 150)
    pre = (t >= -500) & (t <= -200)
    base = Rm.mean(axis=(0, 3))                  # 7 x 64: the random moments' mean level
    res[lab + "|ev_mean"] = E.mean(axis=0)
    res[lab + "|rnd_mean"] = Rm.mean(axis=0)
    res[lab + "|ev_sem"] = E.std(axis=0) / np.sqrt(ev.sum())
    # per event, MUA (band 6) and 30-60 Hz (band 3) in three windows, over the random moments' mean, every contact
    for bi, nm in ((6, "mua"), (3, "g30"), (4, "g60"), (2, "b15")):
        b = base[bi][None, :]
        res[lab + "|%s_post" % nm] = (E[:, bi][:, :, post].mean(axis=2) / b).astype(np.float32)
        res[lab + "|%s_near" % nm] = (E[:, bi][:, :, near].mean(axis=2) / b).astype(np.float32)
        res[lab + "|%s_pre" % nm] = (E[:, bi][:, :, pre].mean(axis=2) / b).astype(np.float32)
        rb = Rm[:, bi]
        res[lab + "|%s_rnd_post" % nm] = (rb[:, :, post].mean(axis=2) / b).astype(np.float32)
    res[lab + "|t_ev"] = z["t"][ev]
    res[lab + "|n"] = np.array([ev.sum(), rn.sum()])
    print(lab, "events", int(ev.sum()), "random", int(rn.sum()), flush=True)
res["bands"] = np.array([str(x) for x in np.load(f)["bands"]])
np.savez_compressed(out, **res)
print("wrote", out)
