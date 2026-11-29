"""The WT Lock events that the new (KCNT1) IED border puts in the IED class, for a check on the VACC (wt.json beside this
file): each WT recording's staged folder, Lock DS band, every Lock event (so the reader can set each mouse's own scale),
and which events are the ones to check.

  python make_wt_json.py <review folder>      (needs borders.json there)
"""
import glob
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REV = sys.argv[1]
BRACES = r"c:\Users\info\Desktop\JeremyStats\_Jarvis\app\GUI_logs\braces"
STAGED = "/gpfs2/scratch/sakhava1/kcnt1_prelim/rec/"
D = pickle.load(open(os.path.join(HERE, "..", "prelude", "prelude.pkl"), "rb"))
rc = pd.DataFrame(D["rc"])
rc = rc[rc.wf == "halo"].reset_index(drop=True)
B = json.load(open(os.path.join(REV, "borders.json")))
assert len(B["points"]) == len(rc)
new = np.array([p["n"] for p in B["points"]])
old = np.array([p["o"] for p in B["points"]])
geno = rc.lab.map(D["geno"]).to_numpy()
hit = (geno == "WT") & (new == "IED")
print(int(hit.sum()), "WT events in the new IED class")
print(rc[hit][["lab", "gid", "t", "amp", "hf", "hw", "cls"]].to_string())
out = []
for gid, sub in rc[geno == "WT"].groupby("gid"):
    lab = sub.lab.iloc[0]
    f = sorted(glob.glob(os.path.join(BRACES, "%s_*@*.json" % gid)))
    a = json.load(open(f[0], encoding="utf-8"))
    ev = []
    for i, r in sub.iterrows():
        ev.append({"t": float(r.t), "rc_amp": float(r.amp), "rc_hf": float(r.hf), "rc_hw": float(r.hw), "old": old[i], "new": new[i],
                   "check": bool(hit[i])})
    out.append({"lab": lab, "gid": gid, "set_id": os.path.basename(f[0]).split("_", 1)[1].split("@")[0], "name": a["name"],
                "path": STAGED + gid, "bad": [59, 43], "band": a["params"]["channels"], "events": ev, "braces_files": len(f)})
    print(lab, gid, len(ev), "events,", sum(e["check"] for e in ev), "to check; braces files", len(f))
json.dump({"mice": out}, open(os.path.join(HERE, "wt.json"), "w"), indent=0)
