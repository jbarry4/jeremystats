"""KS 1. Does the Kilosort clock line up with the battery's DS times, and where do the units sit?

  python ks1_align.py

1. Lag scan: all spikes within +-1 s of every DS, 1 ms bins, on two clocks (sample count / 30 kHz, and the Neuralynx
   clock from timestamps.mat); the population burst should peak near 0 ms. Checked on the first and the last third of
   the session separately (the two clocks drift apart by ~18 ms over 40 min).
2. Depth: spikes per battery row (Kilosort's y / 20 um) against the battery's granule-layer sources (GU, GL) and DS
   sinks (U, L).
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402
import kscommon as K  # noqa: E402

for lab in K.SESS:
    r = C.R[lab]
    times = np.asarray(r.times_s, float)
    for clock in ("samples", "nlx"):
        s = K.Sort(lab, clock)
        n = times.size
        for part, idx in (("first third", np.arange(n // 3)), ("last third", np.arange(n - n // 3, n))):
            h, c = K.peri(s, times[idx], -0.2, 0.2, 0.001)
            m = h.mean(axis=0)
            base = np.r_[m[:50], m[-50:]].mean()
            k = int(np.argmax(m))
            print(lab, clock, part, "peak at %+.1f ms, %.1fx baseline" % (c[k] * 1000, m[k] / base))
    s = K.Sort(lab)
    hist = np.bincount(np.clip(np.round(s.row).astype(int), 0, 63), minlength=64)
    lm = r.landmarks
    top = np.argsort(hist)[::-1][:6]
    print(lab, "busiest rows", sorted(top.tolist()), "| GU %.1f GL %.1f U %.1f L %.1f" % (lm["GU"], lm["GL"], lm["U"], lm["L"]),
          "| units good", len(s.good), "all", s.units.size)
    # DS-locked firing by depth: rows with the biggest rise at 0..10 ms
    h = np.zeros(64)
    hb = np.zeros(64)
    for t0 in times:
        a, b = s.window_idx(t0, -0.1, 0.1)
        dt = s.t[a:b] - t0
        rw = np.clip(np.round(s.row[a:b]).astype(int), 0, 63)
        np.add.at(h, rw[(dt >= 0) & (dt < 0.01)], 1)
        np.add.at(hb, rw[(dt < -0.05)], 1)
    ratio = (h / 0.01) / np.maximum(hb / 0.05, 1e-9)
    ok = hb > 20
    best = np.argsort(np.where(ok, ratio, 0))[::-1][:6]
    print(lab, "rows most DS-locked (rate 0-10 ms / baseline)", [(int(b), round(float(ratio[b]), 1)) for b in sorted(best)])
