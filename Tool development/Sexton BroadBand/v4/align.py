"""Train-side registration experiment. The evaluation labels and inputs never move."""
from collections import defaultdict
import numpy as np

from features import PER_BAND


def align(rows):
    estimates = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["tier"] not in ("B", "C") or r["nyquist"] < 230:
            continue
        d, y = r["depth"], r["y"]
        border = np.flatnonzero((y[:-1] == 6) & (y[1:] == 7))
        if not len(border) or 4 not in y:
            continue
        sp = d[y == 4].mean()
        fissure = (d[border[0]] + d[border[0]+1])*.5
        offsets = []
        for center, band in ((sp, 5), (fissure, 1)):
            near = (abs(d-center) <= 300) & ~r["bad"]
            if near.sum() < 6:
                break
            v = r["x"][:, near, PER_BAND*band]
            peaks = d[near][v.argmax(1)]
            if abs(peaks-np.median(peaks)).mean() > 100:
                break
            offsets.append(np.median(peaks) - center)
        if len(offsets) == 2:
            estimates[r["source"]][r["mouse"]].append(offsets)
    rule = {}
    for src, mice in estimates.items():
        a = np.array([np.median(o, axis=0) for o in mice.values()])
        sp, dg = np.median(a, axis=0)
        boot = np.random.default_rng(4).choice(a.mean(1), size=(1000, len(a)))
        lo, hi = np.percentile(np.median(boot, axis=1), [5,95])
        shift = float(np.median(a.mean(1)))
        clean = len(mice) >= 6 and abs(sp-dg) <= 60 and lo*hi > 0 and abs(shift) >= 20
        rule[src] = dict(mice=len(mice), ca1=float(sp), dg=float(dg), shift=shift if clean else 0.)
    result = []
    for r in rows:
        shift = rule.get(r["source"], {}).get("shift", 0.)
        if not shift:
            result.append(r)
            continue
        d = r["depth"]
        j = np.abs((d-shift)[:, None]-d).argmin(1)
        valid = (d-shift >= d[0]) & (d-shift <= d[-1])
        result.append(dict(r, y=np.where(valid, r["y"][j], -1),
                           sub=np.where(valid, r["sub"][j], -1)))
    return result, rule
