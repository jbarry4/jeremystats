"""FOUR IED BORDERS (2026-11-29). The user's rules: contacts 42 and 43 always made again; no IED is ever taken out of the pool (only
the IEDs a border is DRAWN from are chosen). On Root Canal's numbers made again with the contact fix (b4_rcread.py), the WT DS
border (a Snap hull around every WT event, 5% grace, as the 10-mouse run drew it) and four IED borders, each applied to EVERY event
with the Halo rule (reach 2, margin 1.5):

  1 Direct PTEN        PTEN's P-spike border (workflow 4e5ce690d4b1 v2), carried over unchanged
  2 Curated KCNT1      a Snap hull (5% grace) around all 87 of the user's hand-sorted Hom IEDs
  3 Tight KCNT1        the same around the 30 of them farthest from the WT DS (Mahalanobis distance on log amplitude, fast power
                       and half-width from the WT events inside the DS border; the score variant B used)
  4 Optimized search   the largest set of the 87 whose border meets the user's "moderate" targets: WT IED <= 0.5% and BT <= 2%;
                       Het IED 1-5% and BT 2-6%; Hom IED >= 5% and BT at least twice WT's. Searched by greedy removal from all 87
                       (each step drops the IED whose loss brings the border nearest the targets) and by every prefix of four
                       rankings (WT distance, narrowest, highest fast power, largest). It looks at Het and Hom counts, so its own
                       BT and IED rates are not a finding.

Before anything else, on the OLD numbers, this code's DS border and PTEN's border must give the 10-mouse run's Halo counts exactly:
the check that it classifies events as the workflow did.

  JAPP=<b4>/apprc KFILL43=1 python b4_borders.py <ids.json> <ied87.json> <out folder>
"""
import json
import os
import sys
import time

import numpy as np

import vaccpatch as V
from backend import rcborder

A = V.A
RW = A.rcworkflow
IDS, IEDF, OUT = sys.argv[1:4]
D = json.load(open(IDS))
GENO = {"m1619": "WT", "m526": "WT", "m531": "WT", "m1609": "Het", "m576": "Het", "m1606": "Het", "m530": "Het", "m1603": "Hom",
        "m306": "Hom", "m1604": "Hom"}
HALO = RW.halo_params({"reach": 2.0, "margin": 1.5})
GRACE = 0.05
ROUND1 = {"both": 58, "ds": 4100, "halo_amb": 94, "halo_ds": 428, "neither": 19, "pspike": 9}
BT, IED, DSC = ("both", "halo_amb"), ("pspike", "halo_pspike"), ("ds", "halo_ds")
TIGHT_K = 30
T0 = time.time()


def say(*a):
    print("[%5.0f s]" % (time.time() - T0), *a, flush=True)


def events(version):
    evs = RW.pool_events(A.ARTIFACTS.payload(D["pool_all"], version))
    for e in evs:
        e["lab"] = (e.get("session_label") or "? ?").split()[1]
    return evs


class Classer(object):
    """Every event against the DS border (fixed) and any IED border, with the Halo rule, exactly as a workflow run does
    (rcworkflow.classes_two, then halo_gauges on the run's rounded columns, then halo_classes)."""

    def __init__(self, evs, b_ds, g_ds):
        self.evs = evs
        self.ds_in = RW.inside_of(evs, b_ds, g_ds)
        cols = RW.columns(evs, [None] * len(evs))
        self.X = np.array([[np.nan if v is None else v for v in cols[k]] for k in ("amp", "hf", "hw")], float).T
        ga, _c = rcborder.gauge(self.X, b_ds, g_ds)
        self.ga = [None if not np.isfinite(v) else round(float(v), 4) for v in ga]

    def run(self, b_p, g_p):
        p_in = RW.inside_of(self.evs, b_p, g_p)
        gb, _c = rcborder.gauge(self.X, b_p, g_p)
        gb = [None if not np.isfinite(v) else round(float(v), 4) for v in gb]
        out = []
        for x, y, a, b in zip(self.ds_in, p_in, self.ga, gb):
            if x is None and y is None:
                c = None
            elif x and y:
                c = "both"
            elif x:
                c = "ds"
            elif y:
                c = "pspike"
            else:
                c = "neither"
            out.append(RW.halo_class(c, a, b, HALO["reach"], HALO["margin"]) or "none")
        return np.array(out)


def ds_border(evs):
    wt = [e for e in evs if GENO.get(e["lab"]) == "WT"]
    return RW.define(wt, "ds", GRACE, "hull"), len(wt)


def counts(cls):
    u, n = np.unique(cls, return_counts=True)
    return {str(k): int(v) for k, v in zip(u, n)}


def tally(cls, labs, skip=None):
    """BT, IED, DS and outside shares by genotype and by mouse; `skip`: events left out of the count (the IEDs a border is drawn
    from, to show the rates without them)."""
    keep = np.ones(len(cls), bool) if skip is None else ~skip
    g_of = np.array([GENO.get(l, "?") for l in labs])
    out = {"geno": {}, "mouse": {}}
    for key, sel in [(g, g_of == g) for g in ("WT", "Het", "Hom")] + [(l, labs == l) for l in sorted(set(labs))]:
        m = sel & keep
        n = int(m.sum())
        row = {"n": n, "bt": int(np.isin(cls[m], BT).sum()), "ied": int(np.isin(cls[m], IED).sum()),
               "ds": int(np.isin(cls[m], DSC).sum()), "outside": int((cls[m] == "neither").sum())}
        for k in ("bt", "ied", "ds", "outside"):
            row[k + "_share"] = row[k] / max(1, n)
        out["geno" if key in ("WT", "Het", "Hom") else "mouse"][key] = row
    return out


def violation(t):
    w, h, m = t["geno"]["WT"], t["geno"]["Het"], t["geno"]["Hom"]
    v = max(0.0, w["ied_share"] - 0.005) / 0.005 + max(0.0, w["bt_share"] - 0.02) / 0.02
    v += max(0.0, 0.01 - h["ied_share"]) / 0.01 + max(0.0, h["ied_share"] - 0.05) / 0.05
    v += max(0.0, 0.02 - h["bt_share"]) / 0.02 + max(0.0, h["bt_share"] - 0.06) / 0.06
    v += max(0.0, 0.05 - m["ied_share"]) / 0.05
    v += max(0.0, 2 * w["bt_share"] - m["bt_share"]) / max(2 * w["bt_share"], 0.005)
    return v


def line(t):
    g = t["geno"]
    return "WT BT %.1f%% IED %.1f%% | Het BT %.1f%% IED %.1f%% | Hom BT %.1f%% IED %.1f%%" % (
        100 * g["WT"]["bt_share"], 100 * g["WT"]["ied_share"], 100 * g["Het"]["bt_share"], 100 * g["Het"]["ied_share"],
        100 * g["Hom"]["bt_share"], 100 * g["Hom"]["ied_share"])


# ------------------------------------------------------------------ PTEN's border, and the check on the old numbers
pten = A._wf_run_of({"artifact_id": "4e5ce690d4b1", "version": 2})
B_P, G_P = pten["border"], float(pten.get("grace", GRACE))
say("PTEN's P-spike border: group", B_P.get("group"), "fit", B_P.get("fit"), "grace", G_P)
old = events(D["pool_all_v_old"])
b_old, nwt = ds_border(old)
co = Classer(old, b_old, GRACE)
c1_old = co.run(B_P, G_P)
say("CHECK on the old numbers (%d events, DS border from %d WT events): %s" % (len(old), nwt, counts(c1_old)))
say("        the 10-mouse run's Halo set:                          %s" % ROUND1)
assert counts(c1_old) == ROUND1, "this code does not classify as the workflow did"
say("CHECK PASSED: the same classes as the 10-mouse run")

# ------------------------------------------------------------------ the new numbers
new = events(D["pool_all_v_new"])
labs = np.array([e["lab"] for e in new])
b_ds, nwt = ds_border(new)
cl = Classer(new, b_ds, GRACE)
say("new numbers: %d events; DS border from %d WT events" % (len(new), nwt))
okey = {(e["gid"], round(e["t"], 4)): i for i, e in enumerate(old)}
oidx = np.array([okey.get((e["gid"], round(e["t"], 4)), -1) for e in new])
assert (oidx >= 0).all()

# the 87 hand-sorted IEDs, found in the pool (nearest event of the recording, within 1 ms)
IEDS = json.load(open(IEDF))
pick = []
for w in IEDS:
    cand = [i for i, e in enumerate(new) if e["gid"] == w["gid"]]
    j = min(cand, key=lambda i: abs(new[i]["t"] - w["t"]))
    assert abs(new[j]["t"] - w["t"]) < 1e-3, w
    pick.append(j)
pick = np.array(pick)
say("hand-sorted IEDs found:", len(pick), "distinct events", len(set(pick.tolist())))
F = np.array([[np.log10(max(new[i]["amp_uV"], 1e-6)), new[i]["hf_db"], new[i]["hw_ms"]] for i in range(len(new))], float)
inside_ds = np.array([bool(x) for x in cl.ds_in])
wt_ds = F[inside_ds & np.array([GENO.get(l) == "WT" for l in labs])]
mu, C = wt_ds.mean(axis=0), np.cov(wt_ds.T)
Ci = np.linalg.inv(C)
dist = np.sqrt(np.einsum("ij,jk,ik->i", F - mu, Ci, F - mu))


def border_of(sub_idx):
    return RW.define([new[i] for i in sub_idx], "ied", GRACE, "hull")


def evaluate(sub_idx):
    b = border_of(sub_idx)
    cls = cl.run(b, GRACE)
    return cls, tally(cls, labs), b


R = {"rule": {"halo": HALO, "grace": GRACE, "shape": "hull", "targets": "WT IED <= 0.5%, WT BT <= 2%; Het IED 1-5%, Het BT 2-6%; "
                                                                         "Hom IED >= 5%, Hom BT >= 2x WT BT"},
     "events": {"gid": [e["gid"] for e in new], "lab": labs.tolist(), "t": [e["t"] for e in new],
                "amp": [e["amp_uV"] for e in new], "hf": [e["hf_db"] for e in new], "hw": [e["hw_ms"] for e in new],
                "amp_old": [old[i]["amp_uV"] for i in oidx], "hf_old": [old[i]["hf_db"] for i in oidx],
                "hw_old": [old[i]["hw_ms"] for i in oidx], "wt_dist": dist.tolist()},
     "ied87": pick.tolist(), "borders": {}}

# ------------------------------------------------------------------ 1. Direct PTEN
c1 = cl.run(B_P, G_P)
R["borders"]["1_direct_pten"] = {"name": "Direct PTEN Border", "drawn_from": [], "cls": c1.tolist(), "tally": tally(c1, labs),
                                 "cls_old_numbers": c1_old[oidx].tolist(), "counts": counts(c1)}
say("1 Direct PTEN:", line(tally(c1, labs)), counts(c1))
say("  the 87 under it:", counts(c1[pick]))

# ------------------------------------------------------------------ 2. Curated KCNT1 (all 87)
c2, t2, _b = evaluate(pick)
skip = np.zeros(len(new), bool)
skip[pick] = True
R["borders"]["2_curated"] = {"name": "Curated KCNT1 IED Border", "drawn_from": pick.tolist(), "cls": c2.tolist(), "tally": t2,
                             "tally_without_drawn": tally(c2, labs, skip), "counts": counts(c2)}
say("2 Curated KCNT1 (87):", line(t2))
say("  without the 87 themselves:", line(tally(c2, labs, skip)))

# ------------------------------------------------------------------ 3. Tight KCNT1 (30 farthest from the WT DS)
order = pick[np.argsort(-dist[pick])]
tight = order[:TIGHT_K]
c3, t3, _b = evaluate(tight)
skip3 = np.zeros(len(new), bool)
skip3[tight] = True
R["borders"]["3_tight"] = {"name": "Tight KCNT1 IED Border", "drawn_from": tight.tolist(), "cls": c3.tolist(), "tally": t3,
                           "tally_without_drawn": tally(c3, labs, skip3), "counts": counts(c3),
                           "min_dist": float(dist[tight].min())}
say("3 Tight KCNT1 (30, WT distance >= %.2f):" % dist[tight].min(), line(t3))
say("  without the 30 themselves:", line(tally(c3, labs, skip3)))

# ------------------------------------------------------------------ 4. Optimized search
tried = {}


def score(sub):
    key = tuple(sorted(int(i) for i in sub))
    if key in tried:
        return tried[key]
    try:
        cls, t, _b = evaluate(np.array(key))
    except Exception as exc:                          # noqa: BLE001
        tried[key] = None
        return None
    rec = {"k": len(key), "sub": list(key), "v": violation(t), "t": t}
    tried[key] = rec
    return rec


paths = {}
rank = {"wt_distance": pick[np.argsort(-dist[pick])], "narrowest": pick[np.argsort(F[pick, 2])],
        "highest_fast_power": pick[np.argsort(-F[pick, 1])], "largest": pick[np.argsort(-F[pick, 0])]}
for nm, ordr in rank.items():
    rows = []
    for k in range(87, 7, -1):
        r = score(ordr[:k])
        if r:
            rows.append({"k": k, "v": r["v"], "line": line(r["t"])})
    paths[nm] = rows
    feas = [r for r in rows if r["v"] == 0]
    say("ranking %-18s best v %.3f at k %d; feasible k: %s" % (nm, min(r["v"] for r in rows), min(rows, key=lambda r: r["v"])["k"],
                                                                [r["k"] for r in feas][:12]))
# greedy removal from all 87
S = list(pick)
greedy = []
r = score(S)
greedy.append({"k": len(S), "v": r["v"], "line": line(r["t"]), "dropped": None})
while len(S) > 8:
    best = None
    for j in S:
        cand = [i for i in S if i != j]
        rr = score(cand)
        if rr is None:
            continue
        key = (rr["v"], -rr["t"]["geno"]["Hom"]["ied_share"], -rr["t"]["geno"]["Hom"]["bt_share"])
        if best is None or key < best[0]:
            best = (key, j, rr)
    if best is None:
        break
    S = [i for i in S if i != best[1]]
    greedy.append({"k": len(S), "v": best[2]["v"], "line": line(best[2]["t"]), "dropped": int(best[1])})
    if len(S) % 5 == 0 or best[2]["v"] == 0:
        say("greedy k %2d v %.3f  %s" % (len(S), best[2]["v"], line(best[2]["t"])))
paths["greedy"] = greedy
feasible = [r for r in tried.values() if r is not None and r["v"] == 0]
if feasible:
    chosen = max(feasible, key=lambda r: (r["k"], r["t"]["geno"]["Hom"]["ied_share"], -r["t"]["geno"]["WT"]["bt_share"]))
    how = "the largest set that meets every target"
else:
    chosen = min((r for r in tried.values() if r is not None), key=lambda r: (r["v"], -r["k"]))
    how = "NO set met every target; the nearest (smallest shortfall), largest of those"
sub4 = np.array(chosen["sub"])
c4, t4, _b = evaluate(sub4)
skip4 = np.zeros(len(new), bool)
skip4[sub4] = True
R["borders"]["4_optimized"] = {"name": "Optimized Rationale Search Border", "drawn_from": sub4.tolist(), "cls": c4.tolist(),
                               "tally": t4, "tally_without_drawn": tally(c4, labs, skip4), "counts": counts(c4),
                               "how": how, "violation": chosen["v"], "n_tried": len(tried)}
say("4 Optimized (%s): k %d, shortfall %.3f; %s" % (how, len(sub4), chosen["v"], line(t4)))
say("  without the drawn IEDs themselves:", line(tally(c4, labs, skip4)))
R["search"] = paths


# the nature of the IEDs the search kept, against the ones it left
def describe(idx):
    idx = np.asarray(idx, int)
    if not idx.size:
        return {}
    return {"n": int(idx.size), "amp_med": float(np.median(10 ** F[idx, 0])), "hf_med": float(np.median(F[idx, 1])),
            "hw_med": float(np.median(F[idx, 2])), "wt_dist_med": float(np.median(dist[idx])),
            "by_mouse": {l: int((labs[idx] == l).sum()) for l in ("m1603", "m306", "m1604")},
            "amp_iqr": [float(np.percentile(10 ** F[idx, 0], q)) for q in (25, 75)],
            "hf_iqr": [float(np.percentile(F[idx, 1], q)) for q in (25, 75)],
            "hw_iqr": [float(np.percentile(F[idx, 2], q)) for q in (25, 75)]}


left = np.array(sorted(set(pick.tolist()) - set(sub4.tolist())), int)
R["nature"] = {"kept": describe(sub4), "left": describe(left), "all87": describe(pick), "tight30": describe(tight),
               "wt_ds": {"amp_med": float(np.median(10 ** wt_ds[:, 0])), "hf_med": float(np.median(wt_ds[:, 1])),
                         "hw_med": float(np.median(wt_ds[:, 2]))}}
for k_, v_ in R["nature"].items():
    say("nature %-7s %s" % (k_, json.dumps(v_)))
json.dump(R, open(os.path.join(OUT, "borders4.json"), "w"))
say("BORDERS DONE", os.path.join(OUT, "borders4.json"))
