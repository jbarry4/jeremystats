"""The tables that go out with the menu (the run folder's tables/), written from the same results the pages read: every test
made again on the nine mice with 20 Lock events or more (kload: m531 drawn, never tested) and DS2's share missing, not 0,
for a mouse with no DS types.

  per_mouse_values_and_tests.csv   every measure, every mouse, every test; one row per measure and version (as recorded,
                                   contact 43 treated as bad)
  battery_top60_<filter set>_<version>.csv   the frozen battery's strongest 60 measures per contrast (copied as made)
  root_canal_classes_per_mouse.csv  Root Canal's classes per mouse (Halo and Strict workflows)
  ml_runs.csv                      every ML run: models at the bar per target, the best held-out score, the placement-only model
  ml_label_sets.csv                every label set the ML battery ran (real and shuffled): how well it follows the band's start

  python ktables.py <out folder>
"""
import json
import os
import pickle
import re
import shutil
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kload  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "tables")
os.makedirs(OUT, exist_ok=True)
CONTRASTS = [("dose", "rho"), ("WT_Het", "g"), ("WT_Hom", "g"), ("Het_Hom", "g"), ("WT_mutant", "g"), ("three", None), ("female", "rho")]


def bt_words(s):
    return re.sub(r"\bTZ\b", "BT", str(s))


rows = []
for version, name in (("as recorded", "kres2.pkl"), ("contact 43 treated as bad", "kres2_c43.pkl")):
    S = kload.load(name)
    labs = S["labs"]
    for k, m in S["m"].items():
        r = {"version": version, "measure": k, "section": m.get("sec", ""), "words": bt_words(m.get("words", k)), "unit": m.get("unit", "")}
        for l in labs:
            v = m["values"].get(l, np.nan)
            r[l] = None if not np.isfinite(v) else float(v)
        t = S["t"].get(k) or {}
        for c, eff in CONTRASTS:
            x = t.get(c) or {}
            r[c + "_p"] = x.get("p")
            r[c + "_test"] = x.get("test")
            if eff:
                r[c + "_" + eff] = x.get(eff)
        rows.append(r)
pm = pd.DataFrame(rows)
pm.to_csv(os.path.join(OUT, "per_mouse_values_and_tests.csv"), index=False)
print("per_mouse_values_and_tests.csv", len(pm), "rows (m531 out of every test)")

# the frozen battery's own tables, as made (the battery's 20-event floor already leaves m531 out); never the abandoned gain fix
for src, tag in (("tables", "as_recorded"), ("tables_c43", "contact43_bad")):
    for f in sorted(os.listdir(os.path.join(HERE, src))):
        if f.startswith("battery_top60_per_contrast_") and "fix43" not in f:
            shutil.copy2(os.path.join(HERE, src, f), os.path.join(OUT, f.replace(".csv", "_%s.csv" % tag)))
shutil.copy2(os.path.join(HERE, "tables", "root_canal_classes_per_mouse.csv"), os.path.join(OUT, "root_canal_classes_per_mouse.csv"))

# the ML battery
ML = pickle.load(open(os.path.join(HERE, "..", "ml", "kml.pkl"), "rb"))
mr = []
for nm in ML["order"]:
    run = ML["runs"][nm]
    for key, s in sorted((run.get("summary") or {}).items()):
        b = s.get("best") or {}
        mr.append({"run": nm, "rid": run["rid"], "answered": run["answered"], "tasks": run["n"], "target": key, "models": s["n_models"],
                   "at_the_bar": s["n_pass"], "best_score": (b.get("score") or {}).get("main"), "best_view": b.get("view"),
                   "best_model": b.get("model"), "placement_only_best": s.get("nuisance_best")})
pd.DataFrame(mr).to_csv(os.path.join(OUT, "ml_runs.csv"), index=False)
T = json.load(open(os.path.join(HERE, "ktext.json"), encoding="utf-8"))
fl = [{"label_set": f["name"], "version": "contact 43 treated as bad" if f["version"] == "c43" else "as recorded", "shuffled": f["shuffled"],
       "het_hom_pairs_in_band_order": f["hvh_follow"], "dose_abs_rho_with_band_start": f["dose_follow"],
       "het_vs_hom_at_the_bar": f["hvh_pass"], "het_vs_hom_models": f["hvh_n"], "dose_at_the_bar": f["dose_pass"], "dose_models": f["dose_n"],
       "labels": ", ".join("%s %s" % (l, g) for l, g in sorted(f["labels"].items()))} for f in T.get("A3_follow") or []]
pd.DataFrame(fl).to_csv(os.path.join(OUT, "ml_label_sets.csv"), index=False)
print("tables in", os.path.abspath(OUT), sorted(os.listdir(OUT)))
