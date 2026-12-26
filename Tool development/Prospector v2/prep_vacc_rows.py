# -*- coding: utf-8 -*-
"""Prospector v2, step 5d: the rows each VACC fit trains and is tested on.

Step 3's exact rows and splits, written as (recording, event) pairs so the
cluster job needs nothing from Jarvis:

  recs            recording file names (out/long/<name>.npz), labeled first
  test_h          rows of held-out session h: rec id, event index, label,
                  not-pre-called-Spike flag
  train_h         its training rows, in step 3's order: rec id, event index,
                  label, inner fold

    python prep_vacc_rows.py   -> out/vacc/rows.npz
"""
import glob
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import step3_models as S3  # noqa: E402

LONG = os.path.join(S3.OUT, "long")


def main():
    K, P = S3.load()
    meta = dict(np.load(os.path.join(S3.SC, "meta.npz")))
    recs = ["K_" + S3.safe(k["label"]) for k in K] + \
           ["P_" + S3.safe(lab) for lab, _i in P["idx"]]
    import json
    with open(os.path.join(S3.OUT, "vacc", "tasks.json"), encoding="utf-8") as fh:
        tasks = json.load(fh)
    keys = {t["key"] for t in tasks}
    unl = sorted(t["key"] for t in tasks if t["kind"] == "U")
    recs += unl
    assert all(r in keys for r in recs), [r for r in recs if r not in keys]
    p_rec = np.concatenate([np.full(i.size, len(K) + r) for r, (_l, i) in enumerate(P["idx"])])
    p_ev = np.concatenate([i for _l, i in P["idx"]])
    out = {"recs": np.array(recs), "n_labeled": np.array(len(K) + len(P["idx"])),
           "n_test": np.array(len(K))}
    for h in range(len(K)):
        tr = [j for j in range(len(K)) if j != h]
        rec = np.concatenate([np.full(K[j]["y"].size, j) for j in tr] + [p_rec])
        ev = np.concatenate([K[j]["idx"] for j in tr] + [p_ev])
        y = meta["y_tr_%d" % h]
        assert rec.size == y.size
        out["train_%d" % h] = np.column_stack([rec, ev, y, meta["fold_tr_%d" % h]]).astype(np.int64)
        out["test_%d" % h] = np.column_stack([np.full(K[h]["y"].size, h), K[h]["idx"],
                                              K[h]["y"], K[h]["unprimed"]]).astype(np.int64)
    np.savez(os.path.join(S3.OUT, "vacc", "rows.npz"), **out)
    print("recordings: %d labeled, %d unlabeled" % (int(out["n_labeled"]), len(unl)))


if __name__ == "__main__":
    main()
