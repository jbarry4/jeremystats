"""Calibrate cell-layer decisions on fit-side mice. Leave posterior probabilities alone."""
from collections import Counter

import numpy as np

from engine import path, Model


def decide(p, depth, transition, gain=1.):
    q = p.copy()
    q[:, (4, 8)] *= gain
    return path(q, depth, transition)


def fit_gain(folders, calibration):
    """Choose a shared action for each three-member ensemble without opening evaluation labels."""
    models = [Model(f / "model.npz") for f in folders]
    posterior = []
    for r in calibration:
        if len(r["depth"]) < 16:
            continue
        p = np.mean([m.predict(r["x"], r["depth"], r["bad"])[0] for m in models], 0)
        posterior.append((p, r))
    counts = Counter(r["mouse"] for _, r in posterior)
    trans = models[0].w["transition"]
    if not all(np.array_equal(m.w["transition"], trans) for m in models):
        raise ValueError("Member priors differ")
    candidates = []
    for gain in (1., 1.15, 1.35, 1.6, 2.):
        totals = np.zeros(6)
        for p, r in posterior:
            a = decide(p, r["depth"], trans, gain)
            y = r["y"]
            valid = y >= 0
            cell = np.isin(y, (4, 8))
            proposed = np.isin(a, (4, 8)) & valid
            # Precision and recall each allow one contact of displacement.
            def near(u, v):
                return (u == v) | (u == np.r_[v[0], v[:-1]]) | (u == np.r_[v[1:], v[-1]])
            correct = near(a, y)
            mass = 1 / (counts[r["mouse"]] * valid.sum())
            totals += mass * np.array([correct[valid].sum(), valid.sum(), correct[proposed].sum(),
                                        proposed.sum(), near(y, a)[cell].sum(), cell.sum()])
        w, prec, rec = totals[::2]/np.maximum(totals[1::2], 1.e-6)
        f1 = 2*prec*rec/max(prec+rec, 1.e-6)
        candidates.append(dict(gain=gain, within1=float(w), precision=float(prec),
                               recall=float(rec), f1=float(f1)))
    safe = [c for c in candidates if c["within1"] >= candidates[0]["within1"]-.01]
    return dict(gain=max(safe, key=lambda c: c["f1"])["gain"], grid=candidates,
                records=len(posterior), mice=len(counts))
