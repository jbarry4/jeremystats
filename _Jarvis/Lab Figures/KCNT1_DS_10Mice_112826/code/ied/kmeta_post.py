"""Before and after the Meta Workflow: the Halo 5% grace set of the ten KCNT1 mice at today's settings and at the meta's
best, each with its own borders (Snap hull, 5% grace, Root Canal's own code): the control border around the WT Lock events,
the IED border around the user's 87 passes, the Halo rule (reach 2, margin 1.5). The polarity artifact is left out of both.

  python kmeta_post.py <review folder>      (writes <review folder>/meta.json)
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
M = json.load(open(os.path.join(HERE, "meta_data", "kmeta.json")))
Z = np.load(os.path.join(HERE, "meta_data", "features.npz"))
D = pickle.load(open(os.path.join(HERE, "..", "prelude", "prelude.pkl"), "rb"))
rc = pd.DataFrame(D["rc"])
rc = rc[rc.wf == "halo"].reset_index(drop=True)
B = json.load(open(os.path.join(REV, "borders.json")))
passed = np.array([p["p"] for p in B["points"]])
WORD = {"ds": "DS", "halo_ds": "DS", "both": "BT", "halo_amb": "BT", "pspike": "IED", "halo_pspike": "IED", "neither": "outside"}


def ev(F, ident):
    return [{"amp_uV": a, "hf_db": h, "hw_ms": w, "cls_single": ident} for a, h, w in F if np.isfinite([a, h, w]).all()]


def mesh(border, g=0.05):
    sh = RB.level_of(border, g)["shape"]
    return {"v": [[round(x, 3) for x in p] for p in sh["vertices"]], "f": sh["faces"]}


def setting(tag):
    rows = np.r_[Z["row_ctl"], Z["row_tgt"]]
    X = np.vstack([Z[tag + "_ctl"], Z[tag + "_tgt"]])
    ctl = RB.envelope(ev(Z[tag + "_ctl"], "ds"), shape="hull")
    ied = RB.envelope(ev(Z[tag + "_p"], "ied"), shape="hull")
    ok = np.isfinite(X).all(1)
    Xs = np.where(ok[:, None], X, 0.0)
    a = RB._inside_level(Xs, RB.level_of(ctl, 0.05), "hull") & ok
    b = RB._inside_level(Xs, RB.level_of(ied, 0.05), "hull") & ok
    cls = np.where(a & b, "both", np.where(a, "ds", np.where(b, "pspike", "neither")))
    ga, _ = RB.gauge(Xs, ctl, 0.05)
    gb, _ = RB.gauge(Xs, ied, 0.05)
    nn = lambda v, o: None if (not o or not np.isfinite(v)) else float(v)
    out = RW.halo_classes(list(cls), [nn(v, o) for v, o in zip(ga, ok)], [nn(v, o) for v, o in zip(gb, ok)], RW.HALO_DEFAULT)
    c = np.array([WORD[x] if o else "unmeasured" for x, o in zip(out, ok)])
    return rows, X, c, {"ds": mesh(ctl), "ied": mesh(ied)}, {
        k: {s: [round(RB.level_of(bd, 0.05)["edges"][k]["lo"], 2), round(RB.level_of(bd, 0.05)["edges"][k]["hi"], 2)]
            for s, bd in (("control", ctl), ("ied", ied))} for k in ("amp_uV", "hf_db", "hw_ms")}


res = {}
for tag in ("today", "best"):
    rows, X, c, ms, rg = setting(tag)
    order = np.argsort(rows)
    res[tag] = {"rows": rows[order], "X": X[order], "c": c[order], "mesh": ms, "ranges": rg}
assert (res["today"]["rows"] == res["best"]["rows"]).all()
rows = res["today"]["rows"]
lab = rc.lab.to_numpy()[rows]
geno = np.array([D["geno"][l] for l in lab])
pas = passed[rows]
tab = []
for l in D["labs"]:
    m = lab == l
    r = {"lab": l, "geno": D["geno"][l], "n": int(m.sum()), "min": D["meta"][l]["dur_min"]}
    for tag in ("today", "best"):
        for k in ("DS", "BT", "IED", "outside", "unmeasured"):
            r["%s_%s" % (tag, k)] = int(np.sum(res[tag]["c"][m] == k))
    tab.append(r)
    print("%-6s %-3s n %4d | before DS %4d BT %4d IED %3d out %3d | after DS %4d BT %4d IED %3d out %3d unmeas %d" % (
        l, r["geno"], r["n"], r["today_DS"], r["today_BT"], r["today_IED"], r["today_outside"], r["best_DS"], r["best_BT"],
        r["best_IED"], r["best_outside"], r["best_unmeasured"]))
K = ["DS", "BT", "IED", "outside", "unmeasured"]
moves = {o: {n: int(np.sum((res["today"]["c"] == o) & (res["best"]["c"] == n))) for n in K} for o in K}
G = {}
for g in ("WT", "Het", "Hom"):
    m = geno == g
    G[g] = {tag: {k: int(np.sum(res[tag]["c"][m] == k)) for k in K} for tag in ("today", "best")}
    print(g, G[g])
print("passed IEDs in IED class: before %d after %d; in BT before %d after %d" % (
    np.sum(res["today"]["c"][pas] == "IED"), np.sum(res["best"]["c"][pas] == "IED"), np.sum(res["today"]["c"][pas] == "BT"),
    np.sum(res["best"]["c"][pas] == "BT")))
out = {
    "points": [{"lab": l, "g": g, "p": bool(p), "b": [round(float(v), 2) for v in xb], "a": [round(float(v), 2) for v in xa],
                "cb": cb, "ca": ca} for l, g, p, xb, xa, cb, ca in
               zip(lab, geno, pas, np.nan_to_num(res["today"]["X"]), np.nan_to_num(res["best"]["X"]), res["today"]["c"], res["best"]["c"])],
    "mesh": {"today": res["today"]["mesh"], "best": res["best"]["mesh"]},
    "ranges": {"today": res["today"]["ranges"], "best": res["best"]["ranges"]},
    "table": tab, "moves": moves, "geno": G,
    "meta": {"today": M["today"]["filter_words"] + " · peak ±%g ms · half-width search ±%g ms · HF %g–%g Hz" % (
        M["today"]["win_ms"], M["today"]["cross_ms"], M["today"]["band_lo"], M["today"]["band_hi"]),
        "best": M["best"]["words"], "purple_today": M["today"]["score"]["purple"], "purple_best": M["best"]["score"]["purple"],
        "trail": M["trail"], "near": M["near"], "evaluated": M["evaluated"], "seconds": M["seconds"],
        "n": M["index_n"], "score_today": M["today"]["score"], "score_best": M["best"]["score"]},
    "passed": {"today": {k: int(np.sum(res["today"]["c"][pas] == k)) for k in K}, "best": {k: int(np.sum(res["best"]["c"][pas] == k)) for k in K}},
}
json.dump(out, open(os.path.join(REV, "meta.json"), "w"), default=float)
print("wrote meta.json")
