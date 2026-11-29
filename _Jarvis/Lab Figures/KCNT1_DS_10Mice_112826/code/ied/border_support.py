"""Which of the user's passed IEDs hold the KCNT1 IED border open over the WT DS it calls IED? Leave each one out, refit the
border (Snap hull, 5% grace, as borders.py), reclassify every Lock event with the Halo rule, and count the WT events still in
the IED class; then the smallest greedy set whose removal empties it. The polarity artifact (m526 1271.8 s) is set aside.

  python border_support.py <review folder>      (writes wt_data/border_support.json)
"""
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd

APP = r"c:\Users\info\Desktop\JeremyStats\_Jarvis\app"
sys.path.insert(0, APP)
from backend import rcborder as RB, rcworkflow as RW  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REV = sys.argv[1]
D = pickle.load(open(os.path.join(HERE, "..", "prelude", "prelude.pkl"), "rb"))
rc = pd.DataFrame(D["rc"])
rc = rc[rc.wf == "halo"].reset_index(drop=True)
B = json.load(open(os.path.join(REV, "borders.json")))
passed = np.array([p["p"] for p in B["points"]])
geno = rc.lab.map(D["geno"]).to_numpy()
X = rc[["amp", "hf", "hw"]].to_numpy(float)
ART = os.path.join(APP, "GUI_logs", "artifacts", "snap")
import glob  # noqa: E402
ctl = json.load(open(sorted(glob.glob(os.path.join(ART, "9ff6798b0a33", "*.json")))[-1], encoding="utf-8"))
art = (rc.lab == "m526").to_numpy() & (np.abs(rc.t.to_numpy() - 1271.82) < 0.05)
a_in = RB._inside_level(X, RB.level_of(ctl, 0.05), ctl.get("shape") or "box")
ga, _ = RB.gauge(X, ctl, 0.05)
ga = [None if not np.isfinite(v) else v for v in ga]
WORD = {"ds": "DS", "halo_ds": "DS", "both": "BT", "halo_amb": "BT", "pspike": "IED", "halo_pspike": "IED", "neither": "outside"}
pidx = np.where(passed)[0]


def classify(rows):
    ev = [{"amp_uV": X[i, 0], "hf_db": X[i, 1], "hw_ms": X[i, 2], "cls_single": "ied"} for i in rows]
    bd = RB.envelope(ev, shape="hull")
    b_in = RB._inside_level(X, RB.level_of(bd, 0.05), bd.get("shape") or "box")
    cls = np.where(a_in & b_in, "both", np.where(a_in, "ds", np.where(b_in, "pspike", "neither")))
    gb, _ = RB.gauge(X, bd, 0.05)
    out = RW.halo_classes(list(cls), ga, [None if not np.isfinite(v) else v for v in gb], RW.HALO_DEFAULT)
    return np.array([WORD[c] for c in out])


def score(c):
    return {g: int(np.sum((c == "IED") & (geno == g) & ~art)) for g in ("WT", "Het", "Hom")}


base = classify(pidx)
print("all 87:", score(base))
loo = []
for j, i in enumerate(pidx):
    c = classify(np.delete(pidx, j))
    s = score(c)
    loo.append({"row": int(i), "lab": rc.lab[i], "t": float(rc.t[i]), "amp": X[i, 0], "hf": X[i, 1], "hw": X[i, 2], **s})
loo.sort(key=lambda r: r["WT"])
print("leave one out, the ones that matter (WT IED class when left out):")
for r in loo:
    if r["WT"] < score(base)["WT"]:
        print("  %-6s t %8.3f  %5.0f uV %5.1f dB %5.2f ms  -> WT %d Het %d Hom %d" % (r["lab"], r["t"], r["amp"], r["hf"], r["hw"], r["WT"], r["Het"], r["Hom"]))
# greedy: drop the IED whose removal cuts WT most (ties: keeps the most Hom), until WT is 0
keep = list(pidx)
gone = []
while True:
    s0 = score(classify(np.array(keep)))
    if s0["WT"] == 0 or len(gone) >= 20:
        break
    best = None
    for i in keep:
        s = score(classify(np.array([k for k in keep if k != i])))
        key = (s["WT"], -s["Hom"])
        if best is None or key < best[0]:
            best = (key, i, s)
    keep.remove(best[1])
    gone.append({"row": int(best[1]), "lab": rc.lab[best[1]], "t": float(rc.t[best[1]]), "amp": X[best[1], 0], "hf": X[best[1], 1],
                 "hw": X[best[1], 2], **best[2]})
    print("drop %-6s t %8.3f (%5.0f uV %5.1f dB %5.2f ms) -> %s" % (gone[-1]["lab"], gone[-1]["t"], gone[-1]["amp"], gone[-1]["hf"],
                                                                     gone[-1]["hw"], best[2]))
json.dump({"base": score(base), "loo": loo, "greedy": gone}, open(os.path.join(HERE, "wt_data", "border_support.json"), "w"),
          indent=0, default=float)
