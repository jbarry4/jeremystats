"""What the polarity exclusion (same_sign >= 0.8 and common_mode >= 0.8) removes, per mouse, genotype and class, from
pol_data/<lab>.json (polarity_all.py). Writes pol_data/summary.json.

  python polarity_summary.py
"""
import json
import os
import pickle

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
D = pickle.load(open(os.path.join(HERE, "..", "prelude", "prelude.pkl"), "rb"))
E = []
for lab in D["labs"]:
    p = os.path.join(HERE, "pol_data", lab + ".json")
    for e in json.load(open(p))["events"]:
        E.append(dict(e, lab=lab, geno=D["geno"][lab]))
ss = np.array([np.nan if e["same_sign"] is None else e["same_sign"] for e in E])
cm = np.array([np.nan if e["common_mode"] is None else e["common_mode"] for e in E])
out = {"n": len(E)}


def rule(th):
    return (ss >= th) & (cm >= th)


cut = rule(0.8)
print("events", len(E), "unmeasured", int(np.isnan(ss).sum()), "excluded", int(cut.sum()))
print("\nby mouse")
rows = []
for lab in D["labs"]:
    m = np.array([e["lab"] == lab for e in E])
    dur = D["meta"][lab]["dur_min"]
    r = {"lab": lab, "geno": D["geno"][lab], "n": int(m.sum()), "cut": int((cut & m).sum())}
    for nm in ("old", "new"):
        cl = np.array([e[nm] for e in E])
        for k in ("DS", "BT", "IED", "outside"):
            r["%s_%s" % (nm, k)] = int(((cl == k) & m).sum())
            r["%s_%s_cut" % (nm, k)] = int(((cl == k) & m & cut).sum())
    r["ied_per_min_before"] = r["new_IED"] / dur
    r["ied_per_min_after"] = (r["new_IED"] - r["new_IED_cut"]) / dur
    rows.append(r)
    print("%-6s %-3s n %4d cut %3d | new IED %3d -> %3d (%.2f -> %.2f /min) | new BT cut %3d DS cut %3d outside cut %3d" % (
        lab, r["geno"], r["n"], r["cut"], r["new_IED"], r["new_IED"] - r["new_IED_cut"], r["ied_per_min_before"], r["ied_per_min_after"],
        r["new_BT_cut"], r["new_DS_cut"], r["new_outside_cut"]))
print("\nby genotype")
G = {}
for g in ("WT", "Het", "Hom"):
    rr = [r for r in rows if r["geno"] == g and r["lab"] != "m531"]
    n = sum(r["n"] for r in rr)
    c = sum(r["cut"] for r in rr)
    ib = sum(r["new_IED"] for r in rr)
    ia = ib - sum(r["new_IED_cut"] for r in rr)
    G[g] = {"n": n, "cut": c, "ied_before": ib, "ied_after": ia, "share_before": ib / n, "share_after": ia / (n - c),
            "rate_before": float(np.mean([r["ied_per_min_before"] for r in rr])), "rate_after": float(np.mean([r["ied_per_min_after"] for r in rr]))}
    print("%-3s n %5d cut %3d (%.2f%%) | IED class %3d -> %3d | share %.2f%% -> %.2f%% | mean rate %.2f -> %.2f /min" % (
        g, n, c, 100 * c / n, ib, ia, 100 * ib / n, 100 * ia / (n - c), G[g]["rate_before"], G[g]["rate_after"]))
pas = np.array([e["passed"] for e in E])
print("\nyour passed IEDs:", int(pas.sum()), "cut", int((pas & cut).sum()), "| max same_sign %.2f max common_mode %.2f" % (
    np.nanmax(ss[pas]), np.nanmax(cm[pas])))
print("\nwhat else nearby: counts by threshold (both numbers at or above)")
for th in (0.6, 0.7, 0.75, 0.8, 0.85, 0.9):
    r = rule(th)
    print("  %.2f: %4d events; WT %d Het %d Hom %d; passed IEDs %d" % (th, r.sum(), *[int((r & np.array([e["geno"] == g for e in E])).sum()) for g in ("WT", "Het", "Hom")],
                                                                       int((r & pas).sum())))
print("\nthe excluded events")
for i in np.where(cut)[0]:
    e = E[i]
    print("  %-6s %-3s t %8.3f  same %.2f cm %.2f  old %-7s new %-7s" % (e["lab"], e["geno"], e["t"], ss[i], cm[i], e["old"], e["new"]))
out.update({"mice": rows, "geno": G, "cut": [E[i] for i in np.where(cut)[0]]})
json.dump(out, open(os.path.join(HERE, "pol_data", "summary.json"), "w"), indent=0, default=float)
