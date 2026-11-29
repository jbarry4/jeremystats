"""Variant B, the border sweep (2026-11-29). The user: "off my handpicked IEDs you choose some and create a border where Homs have a
lot of BTs, Hets have some and WT have very little BTs".

How the IEDs are chosen, so that the genotype comparison stays a test and is not built in: the choice looks at the WT mice only.
  1. Each of the user's 87 hand-sorted Hom IEDs is scored by how DS-like it is: its Mahalanobis distance from the WT mice's
     DS (the pool's WT events inside the WT DS border), on Root Canal's three numbers (log amplitude, fast power, half-width).
  2. The IED border (Snap hull, 5% grace, as the user's border) is drawn from the k most WT-distant IEDs, for k from 87 down.
  3. Each border is applied with the Halo rule (reach 2, margin 1.5) to the pool, which never holds any of the 87 (KDROP87).
  4. k is fixed by WT alone: the largest k whose WT events are at most 2% BT (inside both borders or in the extended
     Twilight Zone) and at most 0.5% IED class. Het and Hom are counted only after that, and every k is written out.
Light: Root Canal's numbers for ~4,600 events; no reads.

  KDROP87=<ied87.json> JAPP=<iedv>/app python iedv_sweepB.py <ied87.json> <out.json>
"""
import json
import sys

import numpy as np

import vaccpatch as V

assert V.DROP87, "KDROP87 must be set"
A = V.A
RW = A.rcworkflow
IED = json.load(open(sys.argv[1]))
OUT = sys.argv[2]
OLD = json.load(open("/gpfs2/scratch/sakhava1/kcnt1_n10/prelude/k1_ids.json"))
WT_BT_MAX, WT_IED_MAX = 0.02, 0.005
HALO = {"reach": 2.0, "margin": 1.5}
GENO = {"m1619": "WT", "m526": "WT", "m531": "WT", "m1609": "Het", "m576": "Het", "m1606": "Het", "m530": "Het", "m1603": "Hom",
        "m306": "Hom", "m1604": "Hom"}

pool = A.ARTIFACTS.payload(OLD["pool_all"], None)
allev = V._orig_pool_events(pool)                    # with the 87, to read their numbers
tgt = RW.pool_events(pool)                           # without them (KDROP87): what every border is applied to
labs = {m["gid"]: (m.get("session_label") or "").split()[1] for m in pool["members"]}
pick = []
for want in IED:
    best = min((e for e in allev if e["gid"] == want["gid"]), key=lambda e: abs(float(e["t"]) - want["t"]))
    assert abs(float(best["t"]) - want["t"]) < 1e-3, want
    pick.append(dict(best, cls_pool="ied", cls_single="ied"))
print("hand-sorted IEDs", len(pick), "| pool without them", len(tgt), flush=True)

ds5 = A._wf_run_of({"artifact_id": OLD["ds5"], "version": 2})
ds10 = A._wf_run_of({"artifact_id": OLD["ds10"], "version": 2})
lab_of = [labs.get(e["gid"]) for e in tgt]
geno_of = np.array([GENO.get(l, "?") for l in lab_of])


def feats(evs):
    return np.array([[np.log10(max(e["amp_uV"], 1e-6)), e["hf_db"], e["hw_ms"]] for e in evs], float)


inside_ds = np.array([bool(x) for x in RW.inside_of(tgt, ds5["border"], ds5["grace"])])
wt_ds = feats([e for e, g, i in zip(tgt, geno_of, inside_ds) if g == "WT" and i])
mu, C = wt_ds.mean(axis=0), np.cov(wt_ds.T)
Ci = np.linalg.inv(C)
F = feats(pick)
dist = np.sqrt(np.einsum("ij,jk,ik->i", F - mu, Ci, F - mu))
order = np.argsort(-dist)                             # the most WT-distant first
print("IED distance from the WT DS (Mahalanobis): median %.2f, range %.2f to %.2f" % (np.median(dist), dist.min(), dist.max()), flush=True)


def classify(subset, ds_run, halo):
    b = RW.define(subset, "ied", 0.05, "hull")
    cls = RW.classes_two(tgt, ds_run["border"], ds_run["grace"], b, 0.05)
    if halo:
        cols = RW.columns(tgt, cls)
        ga, gb, _c = RW.halo_gauges(cols, ds_run["border"], ds_run["grace"], b, 0.05)
        cls = RW.halo_classes(cls, ga, gb, halo)
    return np.array([c or "none" for c in cls]), b


def tally(cls):
    out = {}
    for g in ("WT", "Het", "Hom"):
        m = geno_of == g
        n = int(m.sum())
        bt = int(np.isin(cls[m], ["both", "halo_amb"]).sum())
        ied = int(np.isin(cls[m], ["pspike", "halo_pspike"]).sum())
        out[g] = {"n": n, "bt": bt, "ied": ied, "bt_share": bt / max(1, n), "ied_share": ied / max(1, n)}
    per = {}
    for l in sorted(set(lab_of)):
        m = np.array([x == l for x in lab_of])
        n = int(m.sum())
        per[l] = {"n": n, "bt": int(np.isin(cls[m], ["both", "halo_amb"]).sum()), "ied": int(np.isin(cls[m], ["pspike", "halo_pspike"]).sum()),
                  "outside": int(np.isin(cls[m], ["neither"]).sum())}
    return out, per


rows = []
ks = [k for k in (87, 80, 75, 70, 65, 60, 55, 50, 45, 40, 35, 30, 25, 20, 16, 12, 10, 8, 6) if k <= len(pick)]
for k in ks:
    sub = [pick[i] for i in order[:k]]
    try:
        cls, b = classify(sub, ds5, HALO)
    except Exception as exc:                          # noqa: BLE001
        print("k", k, "no border:", exc, flush=True)
        continue
    tot, per = tally(cls)
    rows.append({"k": k, "min_dist": float(dist[order[k - 1]]), "geno": tot, "per_mouse": per})
    print("k %2d (dist >= %.2f): WT BT %.1f%% IED %.1f%%" % (k, dist[order[k - 1]], 100 * tot["WT"]["bt_share"], 100 * tot["WT"]["ied_share"]),
          flush=True)
ok = [r for r in rows if r["geno"]["WT"]["bt_share"] <= WT_BT_MAX and r["geno"]["WT"]["ied_share"] <= WT_IED_MAX]
chosen = max(ok, key=lambda r: r["k"]) if ok else None
print("CHOSEN by the WT rule (WT BT <= %.0f%%, WT IED <= %.1f%%): k = %s" % (100 * WT_BT_MAX, 100 * WT_IED_MAX, chosen and chosen["k"]), flush=True)
print("every k, all genotypes (BT share %, IED share %):", flush=True)
for r in rows:
    g = r["geno"]
    print("  k %2d  WT %.1f / %.1f   Het %.1f / %.1f   Hom %.1f / %.1f%s" % (
        r["k"], 100 * g["WT"]["bt_share"], 100 * g["WT"]["ied_share"], 100 * g["Het"]["bt_share"], 100 * g["Het"]["ied_share"],
        100 * g["Hom"]["bt_share"], 100 * g["Hom"]["ied_share"], "   <- chosen" if chosen and r["k"] == chosen["k"] else ""), flush=True)
if chosen:
    for l, d in sorted(chosen["per_mouse"].items(), key=lambda kv: ("WT", "Het", "Hom").index(GENO.get(kv[0], "WT"))):
        print("    %-6s %-3s n %4d  BT %3d (%.1f%%)  IED %3d  outside %3d" % (l, GENO.get(l), d["n"], d["bt"], 100.0 * d["bt"] / max(1, d["n"]),
                                                                      d["ied"], d["outside"]), flush=True)
json.dump({"rule": {"wt_bt_max": WT_BT_MAX, "wt_ied_max": WT_IED_MAX, "halo": HALO, "grace": 0.05, "shape": "hull"},
           "order": [{"gid": pick[i]["gid"], "t": pick[i]["t"], "lab": labs.get(pick[i]["gid"]), "dist": float(dist[i])} for i in order],
           "rows": rows, "chosen_k": chosen and chosen["k"],
           "chosen": [{"gid": pick[i]["gid"], "t": pick[i]["t"], "lab": labs.get(pick[i]["gid"]),
                       "amp": pick[i]["amp_uV"], "hf": pick[i]["hf_db"], "hw": pick[i]["hw_ms"]} for i in order[:chosen["k"]]] if chosen else []},
          open(OUT, "w"), indent=1)
print("SWEEP DONE", OUT, flush=True)
