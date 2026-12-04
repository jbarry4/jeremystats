"""Every Lock event of the ten KCNT1 mice (Root Canal's Halo rows), for the polarity check on the VACC (all.json beside this
file): each recording's staged folder, Lock DS band, and every event's time, row number, genotype and class under the old and
new IED border.

  python make_all_json.py <review folder>      (needs borders.json there)
"""
import glob
import json
import os
import pickle
import sys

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
out = []
for gid, sub in rc.groupby("gid", sort=False):
    lab = sub.lab.iloc[0]
    f = sorted(glob.glob(os.path.join(BRACES, "%s_*@*.json" % gid)))
    a = json.load(open(f[0], encoding="utf-8"))
    ev = [{"row": int(i), "t": float(r.t), "old": B["points"][i]["o"], "new": B["points"][i]["n"], "passed": B["points"][i]["p"]}
          for i, r in sub.iterrows()]
    out.append({"lab": lab, "geno": D["geno"][lab], "gid": gid, "path": STAGED + gid, "bad": [59, 43], "band": a["params"]["channels"],
                "events": ev})
    print(lab, D["geno"][lab], gid, len(ev), "events")
json.dump({"mice": out}, open(os.path.join(HERE, "all.json"), "w"), indent=0)
