"""KS 2. What do the units do at a DS1 and at a DS2? (descriptive; all four matched controls)

  python ks2_describe.py

Clock: the Neuralynx clock (ks1: the battery's DS times are on it; the sample count drifts ~12 ms over a session).
Per mouse, with sig8's types (ICA; m2 = one family, so its old types too):
  - every unit (Kilosort good and mua): spikes in -10..+15 ms of each DS; mean per type; AUC DS1 against DS2
  - the population: all spikes in that window; and by depth (battery rows, Kilosort y / 20 um)
  - m26 (perfect separation): a cross-validated logistic regression from the units' counts alone (DS1 against DS2)
"""
import json
import os
import sys

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402
import kscommon as K  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = np.load(os.path.join(ROOT, "data", "sig8.npz"))
LO, HI = -0.010, 0.015


def counts(s, times, lo=LO, hi=HI):
    """events x units spike counts in the window"""
    ui = {u: i for i, u in enumerate(s.units)}
    M = np.zeros((len(times), s.units.size))
    for e, t0 in enumerate(times):
        a, b = s.window_idx(t0, lo, hi)
        np.add.at(M[e], [ui[u] for u in s.clu[a:b]], 1)
    return M


def auc(y, x):
    try:
        return roc_auc_score(y, x)
    except ValueError:
        return np.nan


for lab in ("m26", "m22", "m2", "m21"):
    r = C.R[lab]
    s = K.Sort(lab, "nlx")
    times = np.asarray(r.times_s, float)
    M = counts(s, times)
    B = counts(s, times, -0.5, -0.1) * (HI - LO) / 0.4          # baseline expectation for the same window length
    for tname, typ in (("ICA", np.asarray(Z["types|raw|%s" % lab], int)), ("old", C.old_types(r))):
        m = (typ == 1) | (typ == 2)
        y = (typ[m] == 1).astype(int)
        if y.sum() < 2 or (1 - y).sum() < 2:
            print(lab, tname, "fewer than 2 of a type: skipped")
            continue
        pop = M.sum(axis=1)
        print("==", lab, tname, "DS1 %d DS2 %d" % (y.sum(), (1 - y).sum()),
              "| population spikes per DS: DS1 %.1f  DS2 %.1f  baseline %.1f  AUC(DS1 high) %.2f" % (
                  pop[m][y == 1].mean(), pop[m][y == 0].mean(), B.sum(axis=1).mean(), auc(y, pop[m])))
        rows = []
        for i, u in enumerate(s.units):
            a = auc(y, M[m, i])
            rows.append((u, s.unit_row[u], u in s.good, M[m][y == 1, i].mean(), M[m][y == 0, i].mean(), B[:, i].mean(), a))
        rows.sort(key=lambda q: -abs(q[6] - 0.5) if np.isfinite(q[6]) else 0)
        for u, rw, g, a1, a2, bb, a in rows[:10]:
            print("   unit %3d row %5.1f %s  DS1 %.2f  DS2 %.2f  base %.2f  AUC %.2f" % (u, rw, "good" if g else "mua ", a1, a2, bb, a))
        # by depth (2-row bins)
        db = np.zeros((len(times), 32))
        for e, t0 in enumerate(times):
            a_, b_ = s.window_idx(t0, LO, HI)
            np.add.at(db[e], np.clip((s.row[a_:b_] // 2).astype(int), 0, 31), 1)
        line = []
        for k in range(32):
            if db[:, k].sum() > 50:
                line.append("r%d-%d %.2f/%.2f (%.2f)" % (2 * k, 2 * k + 1, db[m][y == 1, k].mean(), db[m][y == 0, k].mean(), auc(y, db[m, k])))
        print("   depth DS1/DS2 (AUC):", "; ".join(line))
        if lab == "m26" or y.sum() >= 10:
            X = np.log1p(M[m])
            X = (X - X.mean(axis=0)) / (X.std(axis=0) + 1e-9)
            cv = StratifiedKFold(5, shuffle=True, random_state=0)
            p = cross_val_predict(LogisticRegression(C=0.1, class_weight="balanced", max_iter=5000), X, y, cv=cv,
                                  method="predict_proba")[:, 1]
            print("   units alone, 5-fold logistic regression: AUC %.2f" % auc(y, p))
