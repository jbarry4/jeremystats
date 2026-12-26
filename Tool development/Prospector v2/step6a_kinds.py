# -*- coding: utf-8 -*-
"""Prospector v2, step 6a: what kind of event each curated KCNT1 spike is
(DS, borderline transient, IED), and how the held-out models score each kind.

The kinds come from the KCNT1 poster's Root Canal run (the Tight KCNT1 IED
border, Lab Figures/KCNT1_DS_10Mice_IED_112826, b4data.rc("tight")), which
measured every event of each mouse's Lock entry. Lock moves stamps (up to
about 240 ms), so curated spikes are paired with Lock events one-to-one by the
smallest total shift, within 250 ms.

Nothing is refitted: the scores are step 3's held-out scores.

    python step6a_kinds.py   -> out/step6a_kinds.json (+ printout)
"""
import json
import os
import sys

import numpy as np
from scipy.optimize import linear_sum_assignment

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
SC = os.path.join(OUT, "step3_scores")
B4 = os.path.join(HERE, "..", "..", "_Jarvis", "Lab Figures",
                  "KCNT1_DS_10Mice_IED_112826", "code", "b4")
sys.path.insert(0, B4)
import b4data as BD  # noqa: E402

CAP = 0.25
MODELS = {"hgb": ["hgb"], "forest": ["forest"], "hgb + forest": ["hgb", "forest"]}


def pair(a, b):
    """One-to-one pairs (i into a, j into b) with the smallest total |shift|,
    each within CAP seconds."""
    if a.size == 0 or b.size == 0:
        return np.array([], int), np.array([], int)
    D = np.abs(a[:, None] - b[None, :])
    big = 1e6
    C = np.where(D <= CAP, D, big)
    i, j = linear_sum_assignment(C)
    ok = C[i, j] < big
    return i[ok], j[ok]


def main():
    kds = json.load(open(os.path.join(OUT, "kcnt1_dataset.json"), encoding="utf-8"))
    meta = dict(np.load(os.path.join(SC, "meta.npz")))
    S = {}
    for m in ("hgb", "forest"):
        with np.load(os.path.join(SC, m + ".npz")) as z:
            S[m] = {"inner": [z["inner_%d" % h] for h in range(len(kds))],
                    "test": [z["test_%d" % h] for h in range(len(kds))]}
    E = BD.events()
    kind = BD.kind("tight")
    types = BD.types_tight()
    drawn = np.array(BD.borders()["borders"]["3_tight"]["drawn_from"], int)
    print("border drawn from %d events, kinds %s" % (drawn.size, dict(zip(*np.unique(kind[drawn], return_counts=True)))))

    res = {"sessions": [], "pooled": {}}
    pooled = {mn: {} for mn in MODELS}
    for h, s in enumerate(kds):
        lab = s["label"].split()[1]
        rows = s["rows"]
        y = np.array([-1 if r["y"] is None else r["y"] for r in rows])
        rd = np.array([bool(r["readable"]) for r in rows])
        keep = rd & (y >= 0)
        assert keep.sum() == meta["y_te_%d" % h].size, (lab, keep.sum())
        t = np.array([r["t"] for r in rows])[keep]
        yk = y[keep]
        assert (yk == meta["y_te_%d" % h]).all()
        by = np.array([str(r.get("by") or "") for r in rows])[keep]
        call = np.array([str(r.get("shipped_call") or "") for r in rows])[keep]

        sel = np.where(E["lab"] == lab)[0]
        i, j = pair(t[yk == 1], E["t"][sel])
        spike_rows = np.where(yk == 1)[0]
        k = np.full(yk.size, "", object)
        k[yk == 0] = "garbage"
        k[spike_rows] = "not in Lock"
        k[spike_rows[i]] = kind[sel[j]]
        ty = np.zeros(yk.size, int)
        ty[spike_rows[i]] = types[sel[j]]
        shift = np.abs(t[spike_rows[i]] - E["t"][sel[j]])
        # Lock events no curated spike paired with: garbage stamps? check.
        gi, gj = pair(t[yk == 0], np.delete(E["t"][sel], j))

        r = {"session": lab, "lock_events": int(sel.size), "spikes": int((yk == 1).sum()),
             "garbage": int((yk == 0).sum()), "paired": int(i.size),
             "lock_unpaired": int(sel.size - i.size),
             "lock_unpaired_near_garbage": int(gi.size),
             "shift_ms_median": round(1000 * float(np.median(shift)), 2) if shift.size else None,
             "shift_ms_max": round(1000 * float(shift.max()), 1) if shift.size else None,
             "kinds": {kk: int((k == kk).sum()) for kk in ("DS", "BT", "IED", "outside", "not in Lock")},
             "ds_types": {str(v): int(((k == "DS") & (ty == v)).sum()) for v in (0, 1, 2, 3)},
             "not_in_lock_shipped_spike": int(((k == "not in Lock") & (call == "spike")).sum()),
             "in_lock_shipped_spike": int(((k != "not in Lock") & (k != "garbage") & (call == "spike")).sum()),
             "models": {}}
        g_inner = meta["isk_tr_%d" % h] & (meta["y_tr_%d" % h] == 0)
        for mn, mem in MODELS.items():
            inn = np.mean([S[m]["inner"][h] for m in mem], 0)
            te = np.mean([S[m]["test"][h] for m in mem], 0)
            bar = float(inn[g_inner].max()) + 1e-9
            bar99 = float(np.quantile(inn[g_inner], 0.99)) + 1e-9
            mr = {"bar0": bar, "garbage_through0": int(((te >= bar) & (yk == 0)).sum())}
            for kk in ("DS", "BT", "IED", "outside", "not in Lock", "garbage"):
                mk = k == kk
                if mk.any():
                    mr[kk] = {"n": int(mk.sum()), "median": round(float(np.median(te[mk])), 4),
                              "confirmed0": int((te[mk] >= bar).sum()),
                              "confirmed99": int((te[mk] >= bar99).sum())}
                pl = pooled[mn].setdefault(kk, {"n": 0, "confirmed0": 0, "confirmed99": 0, "scores": []})
                pl["n"] += int(mk.sum())
                pl["confirmed0"] += int((te[mk] >= bar).sum())
                pl["confirmed99"] += int((te[mk] >= bar99).sum())
                pl["scores"] += te[mk].tolist()
            # The garbage that sets this session's bar is in training; record
            # the test-session garbage nearest the top instead.
            gtop = np.argsort(-te * (yk == 0))[:5]
            mr["top_test_garbage"] = [{"t": round(float(t[q]), 3), "score": round(float(te[q]), 4),
                                       "by": by[q]} for q in gtop if yk[q] == 0]
            r["models"][mn] = mr
        res["sessions"].append(r)
        print("%-6s Lock %4d | spikes %4d paired %4d (shift median %s ms, max %s ms) | %s | DS types %s"
              % (lab, sel.size, (yk == 1).sum(), i.size, r["shift_ms_median"], r["shift_ms_max"],
                 r["kinds"], r["ds_types"]))
        print("        not in Lock: %d (shipped Spike %d); in Lock and shipped Spike %d; Lock events unpaired %d"
              % (r["kinds"]["not in Lock"], r["not_in_lock_shipped_spike"], r["in_lock_shipped_spike"],
                 r["lock_unpaired"]))

    from sklearn.metrics import roc_auc_score
    for mn in MODELS:
        g = np.array(pooled[mn]["garbage"]["scores"])
        out = {}
        for kk, pl in pooled[mn].items():
            sc = np.array(pl["scores"])
            o = {"n": pl["n"], "confirmed0": pl["confirmed0"], "confirmed99": pl["confirmed99"],
                 "share0": round(pl["confirmed0"] / max(1, pl["n"]), 4),
                 "share99": round(pl["confirmed99"] / max(1, pl["n"]), 4)}
            if kk != "garbage" and sc.size and g.size:
                yy = np.r_[np.ones(sc.size), np.zeros(g.size)]
                o["auc_vs_all_garbage"] = round(float(roc_auc_score(yy, np.r_[sc, g])), 4)
                o["median"] = round(float(np.median(sc)), 4)
            out[kk] = o
        res["pooled"][mn] = out
        print("\n%s (held-out scores, pooled over 10 sessions)" % mn)
        for kk, o in out.items():
            print("   %-12s n %5d | zero-garbage bar: %4d (%5.1f%%) | 99%% bar: %4d (%5.1f%%) | AUC vs garbage %s"
                  % (kk, o["n"], o["confirmed0"], 100 * o["share0"], o["confirmed99"], 100 * o["share99"],
                     o.get("auc_vs_all_garbage")))
    with open(os.path.join(OUT, "step6a_kinds.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)


if __name__ == "__main__":
    main()
