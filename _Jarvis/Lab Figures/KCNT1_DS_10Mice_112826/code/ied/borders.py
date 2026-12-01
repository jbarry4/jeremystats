"""The KCNT1 IED border, the control (WT DS) border, and the Halo 5% grace set of all ten mice under the old (PTEN) and the
new (KCNT1) IED border, with Jarvis's own Root Canal code (rcborder, rcworkflow), in this process only: nothing is filed.

  KCNT1 IED border   a Snap (convex hull) envelope around the IEDs the user passed in round 3 (87, all Lock events, measured
                     by Root Canal with PTEN's Optimized parameters), graces 0, 1% and 5%, as PTEN's was drawn
  control border     the WT DS envelope refitted from the WT mice's Lock events (Snap, 5%), checked against the one in Jarvis
  Halo 5% grace set  DS border at 5% + IED border at 5% + the halo (reach 2, margin 1.5), every Lock event of the ten mice

  python borders.py <review folder>      (writes <review folder>/borders.json)
"""
import glob
import json
import os
import pickle
import sys

import numpy as np

APP = r"c:\Users\info\Desktop\JeremyStats\_Jarvis\app"
sys.path.insert(0, APP)
from backend import rcborder as RB, rcworkflow as RW  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REV = sys.argv[1]
ART = os.path.join(APP, "GUI_logs", "artifacts", "snap")
D = pickle.load(open(os.path.join(HERE, "..", "prelude", "prelude.pkl"), "rb"))
import pandas as pd  # noqa: E402
rc = pd.DataFrame(D["rc"])
rc = rc[rc.wf == "halo"].reset_index(drop=True)
GENO = D["geno"]


def stored(aid):
    return json.load(open(sorted(glob.glob(os.path.join(ART, aid, "*.json")))[-1], encoding="utf-8"))


def ev(df, ident=None):
    return [{"amp_uV": r.amp, "hf_db": r.hf, "hw_ms": r.hw, "cls_single": ident} for r in df.itertuples()]


# --- the IEDs the user passed in round 3, matched to Root Canal's rows
dec = json.load(open(os.path.join(REV, "decisions.json")))
cards = {c["id"]: c for c in json.load(open(os.path.join(REV, "cards.json")))}
picks = {lab: json.load(open(os.path.join(HERE, "data", lab + ".json")))["pick"] for lab in ("m1603", "m306", "m1604")}
gid = {r["lab"]: r["gid"] for r in rc[["lab", "gid"]].drop_duplicates().to_dict("records")}
rows = []
for k, v in dec.items():
    if k.startswith("_") or v.get("call") != "pass":
        continue
    lab, i = k.split("_")
    t = float(picks[lab][int(i)]["t"])
    sub = rc[rc.gid == gid[lab]]
    j = (sub.t - t).abs().idxmin()
    if abs(rc.t[j] - t) < 0.003:
        rows.append(j)
ied_df = rc.loc[sorted(set(rows))]
print(len(ied_df), "passed IEDs matched to Root Canal rows", ied_df.lab.value_counts().to_dict())
kcnt1_ied = RB.envelope(ev(ied_df, "ied"), shape="hull")
kcnt1_ied.update({"grace_default": 0.05, "group": "ied"})

# --- the control border, refitted from the WT Lock events, beside the one in Jarvis
wt = rc[rc.lab.map(GENO) == "WT"]
ctl = RB.envelope(ev(wt, "ds"), shape="hull")
ctl_jarvis = stored("9ff6798b0a33")
pten_ied = stored("4469f9b1cb78")


def inside(border, X, g=0.05):
    return RB._inside_level(X, RB.level_of(border, g), border.get("shape") or "box")


X = rc[["amp", "hf", "hw"]].to_numpy(float)
same = float(np.mean(inside(ctl, X) == inside(ctl_jarvis, X)))
print("refitted control border agrees with Jarvis's on %.2f%% of events" % (100 * same))


def halo_set(ied_border):
    a, b = inside(ctl_jarvis, X), inside(ied_border, X)
    cls = np.where(a & b, "both", np.where(a, "ds", np.where(b, "pspike", "neither")))
    ga, _ = RB.gauge(X, ctl_jarvis, 0.05)
    gb, _ = RB.gauge(X, ied_border, 0.05)
    out = RW.halo_classes(list(cls), [None if not np.isfinite(v) else v for v in ga], [None if not np.isfinite(v) else v for v in gb],
                          RW.HALO_DEFAULT)
    word = {"ds": "DS", "halo_ds": "DS", "both": "BT", "halo_amb": "BT", "pspike": "IED", "halo_pspike": "IED", "neither": "outside"}
    return np.array(out), np.array([word[c] for c in out])


old_raw, old = halo_set(pten_ied)
new_raw, new = halo_set(kcnt1_ied)
# check the old reproduces Root Canal's own Halo run
KIND = {"ds": "DS", "halo_ds": "DS", "both": "BT", "halo_amb": "BT", "pspike": "IED", "halo_pspike": "IED", "neither": "outside"}
jar = rc.cls.map(KIND).to_numpy()
print("old border reproduces Jarvis's Halo run on %.2f%% of events" % (100 * np.mean(jar == old)))


def mesh(border, g=0.05):
    sh = RB.level_of(border, g)["shape"]
    return {"v": [[round(x, 3) for x in p] for p in sh["vertices"]], "f": sh["faces"]}


passed = np.zeros(len(rc), bool)
passed[ied_df.index] = True
labs = D["labs"]
tab = []
for l in labs:
    m = (rc.lab == l).to_numpy()
    dur = D["meta"][l]["dur_min"]
    r = {"lab": l, "geno": GENO[l], "n": int(m.sum()), "min": dur}
    for nm, cc in (("old", old), ("new", new)):
        for k in ("DS", "BT", "IED", "outside"):
            r[nm + "_" + k] = int(np.sum(cc[m] == k))
    tab.append(r)
moves = pd.crosstab(pd.Series(old, name="old"), pd.Series(new, name="new"))
print(moves)
out = {
    "points": [{"lab": l, "g": GENO[l], "a": round(a, 1), "h": round(h, 2), "w": round(w, 2), "o": o, "n": n, "p": bool(p)}
               for l, a, h, w, o, n, p in zip(rc.lab, rc.amp, rc.hf, rc.hw, old, new, passed)],
    "mesh": {"ds": mesh(ctl_jarvis), "pten": mesh(pten_ied), "kcnt1": mesh(kcnt1_ied), "kcnt1_0": mesh(kcnt1_ied, 0.0)},
    "table": tab,
    "moves": {o: {n: int(moves.loc[o, n]) if (o in moves.index and n in moves.columns) else 0 for n in ("DS", "BT", "IED", "outside")}
              for o in ("DS", "BT", "IED", "outside")},
    "ranges": {
        "pten": {k: [round(RB.level_of(pten_ied, 0.05)["edges"][k]["lo"], 2), round(RB.level_of(pten_ied, 0.05)["edges"][k]["hi"], 2)] for k in ("amp_uV", "hf_db", "hw_ms")},
        "kcnt1": {k: [round(RB.level_of(kcnt1_ied, 0.05)["edges"][k]["lo"], 2), round(RB.level_of(kcnt1_ied, 0.05)["edges"][k]["hi"], 2)] for k in ("amp_uV", "hf_db", "hw_ms")}},
    "n_ied": int(len(ied_df)), "n_ied_by_mouse": ied_df.lab.value_counts().to_dict(), "ctl_agree": same,
    "reproduce": float(np.mean(jar == old)),
    "ied_inside_new": int(np.sum(new[passed] == "IED")), "ied_inside_old": int(np.sum(old[passed] == "IED")),
    "ied_bt_new": int(np.sum(new[passed] == "BT")), "ied_bt_old": int(np.sum(old[passed] == "BT")),
}
json.dump(out, open(os.path.join(REV, "borders.json"), "w"))
json.dump({"kcnt1_ied_border": kcnt1_ied, "control_border_refit": ctl}, open(os.path.join(HERE, "kcnt1_ied_border.json"), "w"), default=float)
for r in tab:
    print("%-6s %-3s old DS %4d BT %3d IED %3d out %3d | new DS %4d BT %3d IED %3d out %3d" % (
        r["lab"], r["geno"], r["old_DS"], r["old_BT"], r["old_IED"], r["old_outside"], r["new_DS"], r["new_BT"], r["new_IED"], r["new_outside"]))
print("passed IEDs: IED class old %d new %d; BT old %d new %d" % (out["ied_inside_old"], out["ied_inside_new"], out["ied_bt_old"], out["ied_bt_new"]))
print("ranges", out["ranges"])
