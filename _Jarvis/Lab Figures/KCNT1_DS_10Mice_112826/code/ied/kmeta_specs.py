"""The inputs of the KCNT1 Meta Workflow run, as small JSON for the VACC (meta_data/kmeta_specs.json): every read's role, events
and file name, the starting settings, and which Halo row each event is. Light; the search itself runs on the VACC
(kmeta_vacc.py), never on this PC.

  ctl   every WT Lock event, less the polarity artifact (m526 1271.8 s, listed twice)
  p     the user's 87 round-3 passes
  tgt   every Het and Hom Lock event

  python kmeta_specs.py <review folder>
"""
import glob
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd

APP = r"c:\Users\info\Desktop\JeremyStats\_Jarvis\app"
HERE = os.path.dirname(os.path.abspath(__file__))
REV = sys.argv[1]
OUT = os.path.join(HERE, "meta_data")
os.makedirs(OUT, exist_ok=True)
RC_MEASURE_KEYS = ("filt", "mains_out", "lo_hz", "hi_hz", "order", "win_ms", "cross_ms", "band_lo", "band_hi")
POOL = os.path.join(APP, "GUI_logs", "artifacts", "snap", "de9c0c173b91")
pay = json.load(open(sorted(glob.glob(os.path.join(POOL, "*.json")))[-1], encoding="utf-8"))
pay = pay.get("payload", pay)
members, evs = pay["members"], pay["events"]
measure = pay["params"]["measure"]
base = {k: measure[k] for k in RC_MEASURE_KEYS if measure.get(k) is not None}
D = pickle.load(open(os.path.join(HERE, "..", "prelude", "prelude.pkl"), "rb"))
rc = pd.DataFrame(D["rc"])
rc = rc[rc.wf == "halo"].reset_index(drop=True)
passed = np.array([p["p"] for p in json.load(open(os.path.join(REV, "borders.json")))["points"]])
lab_of = {D["gid"][l]: l for l in D["labs"]}
rows = []
for j, e in enumerate(evs):
    m = members[e["m"]]
    sub = rc[rc.gid == m["gid"]]
    k = (sub.t - float(e["t"])).abs().idxmin()
    assert abs(rc.t[k] - float(e["t"])) < 1e-3
    lab = lab_of[m["gid"]]
    rows.append({"m": e["m"], "row": int(k), "t": float(e["t"]), "geno": D["geno"][lab], "passed": bool(passed[k]),
                 "art": lab == "m526" and abs(float(e["t"]) - 1271.82) < 0.05})
specs, index = [], {"ctl": [], "p": [], "tgt": []}
for mi, m in enumerate(members):
    mine = [r for r in rows if r["m"] == mi and not r["art"]]
    for role, rr in (("ctl", [r for r in mine if r["geno"] == "WT"]), ("p", [r for r in mine if r["passed"]]),
                     ("tgt", [r for r in mine if r["geno"] != "WT"])):
        if rr:
            specs.append({"id": "%s:%d" % (role, mi), "role": role, "label": m.get("session_label"),
                          "file": "%s__%s.npz" % (m["gid"], m["pin"]["read"]),
                          "pos": list(range(len(index[role]), len(index[role]) + len(rr))), "times": [r["t"] for r in rr]})
            index[role] += [r["row"] for r in rr]
json.dump({"specs": specs, "base": base, "measure": measure, "index": index}, open(os.path.join(OUT, "kmeta_specs.json"), "w"))
print({r: len(v) for r, v in index.items()}, len(specs), "specs")
