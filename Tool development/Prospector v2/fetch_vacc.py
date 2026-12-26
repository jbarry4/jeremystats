# -*- coding: utf-8 -*-
"""Prospector v2, step 5d: bring the VACC transformer's scores home and score
them exactly as every other model (step 3's summarize, bars and splits).

    python fetch_vacc.py   -> out/step3_scores/rec_*.npz, out/step5d_results.json
"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import step3_models as S3  # noqa: E402

REMOTE = "sakhava1@login.vacc.uvm.edu"
DIR = "/gpfs2/scratch/sakhava1/prospector_v2"
KEY = os.path.expanduser("~/.ssh/id_ed25519")
SSH = ["ssh", "-i", KEY, "-o", "BatchMode=yes", REMOTE]
TPY = ("env LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib "
       + DIR + "/venv/bin/python")


def main():
    out = subprocess.run(SSH + ["cd %s && %s vacc_rectf.py gather" % (DIR, TPY)],
                         capture_output=True, text=True, stdin=subprocess.DEVNULL)
    print(out.stdout.strip(), out.stderr.strip()[-400:])
    meta = dict(np.load(os.path.join(S3.SC, "meta.npz")))
    labels = list(meta["labels"])
    H = len(labels)
    K = [{"label": labels[h], "y": meta["y_te_%d" % h],
          "unprimed": meta["unp_te_%d" % h].astype(bool)} for h in range(H)]
    path = os.path.join(S3.OUT, "step5d_results.json")
    res = {"models": {}}
    for v in ("rec_wide", "rec_all"):
        dst = os.path.join(S3.SC, v + ".npz")
        got = subprocess.run(["scp", "-i", KEY, "-o", "BatchMode=yes", "-q",
                              "%s:%s/runs/scores/%s.npz" % (REMOTE, DIR, v), dst],
                             stdin=subprocess.DEVNULL)
        if got.returncode != 0 or not os.path.exists(dst):
            print(v, "not ready")
            continue
        with np.load(dst) as z:
            inner = [z["inner_%d" % h] for h in range(H)]
            scores = [z["test_%d" % h] for h in range(H)]
        bars = [S3.bars_from(inner[h][meta["isk_tr_%d" % h] & (meta["y_tr_%d" % h] == 0)])
                for h in range(H)]
        r = S3.summarize(K, scores, bars)
        r["unprimed"] = S3.summarize(K, scores, bars, unprimed=True)["total"]
        res["models"][v] = r
        t = r["total"]
        print("%-9s AUC %.3f (median %.3f) | zero-garbage: %.1f%%, %d through | "
              "99%%: %.1f%%, %d through | unprimed AUC %.3f"
              % (v, t["auc_pooled"], t["auc_median_session"],
                 100 * t["t1.0"]["recall"], t["t1.0"]["garbage_through"],
                 100 * t["t0.99"]["recall"], t["t0.99"]["garbage_through"],
                 r["unprimed"]["auc_pooled"]))
        for s in r["sessions"]:
            print("   %-28s AUC %.3f" % (s["session"], s["auc"]))
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)


if __name__ == "__main__":
    main()
