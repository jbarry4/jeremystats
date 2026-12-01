"""Root Canal's Meta Workflow (backend/rcmeta.py, 2026-11-11) on KCNT1, run with Jarvis's own engine and search in this
process: nothing is filed in Jarvis.

  ctl   the DS border's events: every WT Lock event (m1619, m526, m531), less the polarity artifact (m526 1271.8 s, twice)
  p     the IED border's events: the user's 87 round-3 passes
  tgt   the target: every Het and Hom Lock event
Starting point ("today"): the settings the KCNT1 pools were measured with (PTEN's Optimized parameters). The search changes
the amplitude filter, the peak window, the half-width search and the HF band to find the fewest events inside both boxes
(purple) at 5% grace, keeping at least 95% of today's measured events in every role. Reads are this PC's Root Canal reads.

  python kmeta.py <review folder>      (writes meta_data/kmeta.json and meta_data/features.npz)
"""
import glob
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd

APP = r"c:\Users\info\Desktop\JeremyStats\_Jarvis\app"
sys.path.insert(0, APP)
from backend import rcmeta  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "meta_data")
RC_MEASURE_KEYS = ("filt", "mains_out", "lo_hz", "hi_hz", "order", "win_ms", "cross_ms", "band_lo", "band_hi")
CACHE = os.path.join(APP, "GUI_logs", ".cache", "rootcanal")
POOL = os.path.join(APP, "GUI_logs", "artifacts", "snap", "de9c0c173b91")


def say(**k):
    w = k.get("words") or k.get("item")
    if w:
        print(w, {x: k[x] for x in ("done", "of", "best") if x in k}, flush=True)


def main():
    REV = sys.argv[1]
    os.makedirs(OUT, exist_ok=True)
    pay = json.load(open(sorted(glob.glob(os.path.join(POOL, "*.json")))[-1], encoding="utf-8"))
    pay = pay.get("payload", pay)
    members, evs = pay["members"], pay["events"]
    measure = pay["params"]["measure"]
    base = {k: measure[k] for k in RC_MEASURE_KEYS if measure.get(k) is not None}
    today = (rcmeta.filt_key(measure), float(measure["win_ms"]), float(measure["cross_ms"]),
             (float(measure["band_lo"]), float(measure["band_hi"])))
    D = pickle.load(open(os.path.join(HERE, "..", "prelude", "prelude.pkl"), "rb"))
    rc = pd.DataFrame(D["rc"])
    rc = rc[rc.wf == "halo"].reset_index(drop=True)
    B = json.load(open(os.path.join(REV, "borders.json")))
    passed = np.array([p["p"] for p in B["points"]])
    lab_of = {m["gid"]: next(l for l in D["labs"] if D["gid"][l] == m["gid"]) for m in members}
    # every pool event, matched to its Root Canal Halo row
    rows = []
    for j, e in enumerate(evs):
        m = members[e["m"]]
        sub = rc[rc.gid == m["gid"]]
        k = (sub.t - float(e["t"])).abs().idxmin()
        assert abs(rc.t[k] - float(e["t"])) < 1e-3, (m["gid"], e["t"])
        lab = lab_of[m["gid"]]
        art = lab == "m526" and abs(float(e["t"]) - 1271.82) < 0.05
        rows.append({"j": j, "m": e["m"], "row": int(k), "t": float(e["t"]), "lab": lab, "geno": D["geno"][lab], "art": art,
                     "passed": bool(passed[k])})
    print(len(rows), "pool events;", sum(r["art"] for r in rows), "artifact entries left out;", sum(r["passed"] for r in rows), "passed IEDs")
    specs, index = [], {"ctl": [], "p": [], "tgt": []}
    for mi, m in enumerate(members):
        path = os.path.join(CACHE, "%s__%s.npz" % (m["gid"], m["pin"]["read"]))
        assert os.path.isfile(path), path
        mine = [r for r in rows if r["m"] == mi and not r["art"]]
        groups = {"ctl": [r for r in mine if r["geno"] == "WT"], "tgt": [r for r in mine if r["geno"] != "WT"],
                  "p": [r for r in mine if r["passed"]]}
        for role, rr in groups.items():
            if not rr:
                continue
            pos = list(range(len(index[role]), len(index[role]) + len(rr)))
            index[role] += [r["row"] for r in rr]
            specs.append({"id": "%s:%d" % (role, mi), "role": role, "pos": pos, "label": m.get("session_label"), "path": path,
                          "times": [r["t"] for r in rr]})
    print({r: len(v) for r, v in index.items()}, "| today:", rcmeta.theta_words(today), flush=True)
    fp = rcmeta.fingerprint(specs, base)
    E = rcmeta.Engine(specs, base, say=say, cache_dir=os.path.join(OUT, "cache", fp))
    try:
        res = rcmeta.search(E, 0.05, today, say=say)
        want = _theta(res["best"])
        ak = next(k for k in E._amphw if _same(k, want[:3]))
        hk = next(k for k in E._hf if _same(k, want[3]))
        Ft, Fb = E.features(today), E.features((ak[0], ak[1], ak[2], hk))
    finally:
        E.close()
    np.savez(os.path.join(OUT, "features.npz"), **{"today_" + r: Ft[r] for r in Ft}, **{"best_" + r: Fb[r] for r in Fb},
             **{"row_" + r: np.array(v) for r, v in index.items()})
    json.dump(dict(res, base=base, index_n={r: len(v) for r, v in index.items()}), open(os.path.join(OUT, "kmeta.json"), "w"),
              indent=1, default=float)
    print("TODAY purple", res["today"]["score"]["purple"], "| BEST purple", res["best"]["score"]["purple"], "|", res["best"]["words"])
    print("seconds", res["seconds"], "evaluated", res["evaluated"])


def _same(a, b):
    fa = [x for x in (a if not isinstance(a[0], tuple) else (*a[0], *a[1:]))]
    fb = [x for x in (b if not isinstance(b[0], tuple) else (*b[0], *b[1:]))]
    return len(fa) == len(fb) and all((x == y) if isinstance(x, str) else abs(float(x) - float(y)) < 1e-6 for x, y in zip(fa, fb))


def _theta(d):
    f = d["filter"]
    fkey = (f[0],) if f[0] in ("none", "ds", "lfp") else ("custom", float(f[1]), float(f[2]))
    return fkey, float(d["win_ms"]), float(d["cross_ms"]), (float(d["band_lo"]), float(d["band_hi"]))


if __name__ == "__main__":
    main()
