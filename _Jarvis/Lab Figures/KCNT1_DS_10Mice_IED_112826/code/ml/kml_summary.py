"""The KCNT1 ML battery in one small file for the menu (kml.pkl beside this file): per run, the count of models at the bar
per target, the best model per target with its held-out call of every mouse, the MOST IMPORTANT lists, and the
yardsticks (label-shuffled runs; random twins beside the one-type-at-a-time runs).

  python kml_summary.py
"""
import json
import os
import pickle
import sys

import numpy as np

APP = r"c:\Users\info\Desktop\JeremyStats\_Jarvis\app"
sys.path.insert(0, APP)
from backend import er2run as R  # noqa: E402

S = os.path.dirname(os.path.abspath(__file__))
st = json.load(open(os.path.join(S, "k_ml_state.json")))
out = {"runs": {}, "order": []}
for x in st["runs"]:
    rid = x["rid"]
    res = R.results(rid)
    lb_path = os.path.join(R._dir(rid), "leaderboard.json")
    lb = json.load(open(lb_path, encoding="utf-8")) if os.path.isfile(lb_path) else R.leaderboard(rid)
    rows = [r for r in res if "score" in r]
    by_t = {}
    for r in rows:
        from backend.er2 import typed as TY
        b, sub, con = TY.parse_view(r["view"])
        key = r["target"] + ("@" + sub if sub else "") + (" contrast" if con else "")
        by_t.setdefault(key, []).append(r)
    summ = {}
    for key, rs in by_t.items():
        good = [r for r in rs if r.get("passes") and r["view"] != "nuisance"]
        ok = [r for r in rs if np.isfinite(r["score"]["main"]) and r["view"] != "nuisance"]
        best = max(ok, key=lambda r: r["score"]["main"]) if ok else None
        nuis = [r for r in rs if r["view"] == "nuisance" and np.isfinite(r["score"]["main"])]
        summ[key] = {"n_models": len([r for r in rs if r["view"] != "nuisance"]), "n_pass": len(good),
                     "best": None if best is None else {"view": best["view"], "model": best["model"], "score": best["score"],
                                                        "calls": best.get("calls"), "n_mice": best.get("n_mice"), "classes": best.get("classes"),
                                                        "per_mouse": best.get("per_mouse")},
                     "scores": sorted([float(r["score"]["main"]) for r in ok], reverse=True),
                     "nuisance_best": max([r["score"]["main"] for r in nuis]) if nuis else None,
                     "passing": [{"view": r["view"], "model": r["model"], "main": r["score"]["main"]} for r in good]}
        # every passing model's held-out calls, for the per-mouse table
        summ[key]["passing_calls"] = [r.get("calls") for r in good]
        bv = {}
        for r in ok:
            vname = r["view"].split("@")[0].replace("contrast:", "")
            bv[vname] = max(bv.get(vname, -9), float(r["score"]["main"]))
        summ[key]["by_view"] = bv
    out["runs"][x["name"]] = {"rid": rid, "amber": x.get("amber"), "n": x["n"], "answered": len(res),
                              "errors": [r for r in res if "error" in r][:5], "n_errors": len([r for r in res if "error" in r]),
                              "summary": summ, "most_important": lb.get("most_important"), "bar": lb.get("bar")}
    out["order"].append(x["name"])
    print(x["name"], rid, len(res), "answered;", {k: (v["n_pass"], v["n_models"]) for k, v in sorted(summ.items())})
pickle.dump(out, open(os.path.join(S, "kml.pkl"), "wb"), protocol=4)
print("saved kml.pkl")
