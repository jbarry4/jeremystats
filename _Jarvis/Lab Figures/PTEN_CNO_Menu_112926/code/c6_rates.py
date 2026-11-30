"""PTEN CNO supplement, question A: how IED rates differ after CNO. Every number of the IED page, from the Root Canal
runs (baseline: the Jeremy menu's Halo and Strict runs; CNO: the runs made 2026-11-29 with the same borders).

Per mouse: DS, BT and IED-class counts and rates in each session; the CNO rate against the baseline rate (exact
conditional test, rate ratio with its 95% interval). Per group (one number per mouse, the menu's generous tests): the
change against control, against % knockout, and within each group from baseline to CNO. Every event (Poisson counts,
each mouse its own baseline): the CNO rate ratio per group, its difference from control and its slope on % knockout.
Also the IED-class rate in 5-minute bins through each CNO recording.

Writes data/q_rates.json.
"""
import json
import os

import numpy as np

import cno_lib as L

OUT = os.path.join(L.DATA, "q_rates.json")
res = {"labs": L.LABS, "base_min": L.BASE_MIN, "cno_min": L.CNO_MIN, "ko": L.KO, "sets": {}}
for wf in ("halo", "strict"):
    cb, cc = L.counts("base", wf), L.counts("cno", wf)
    S = {"counts_base": {l: cb.get(l) for l in L.LABS + ["m1", "m3", "m7"]},
         "counts_cno": {l: cc.get(l) for l in L.LABS + ["m59s11", "m6"]}, "kinds": {}}
    for kind in ("IED", "BT", "DS", "far"):
        nb = {l: cb[l][kind] for l in L.LABS}
        nc = {l: cc[l][kind] for l in L.LABS}
        rb = {l: nb[l] / L.BASE_MIN[l] for l in L.LABS}
        rc = {l: nc[l] / L.CNO_MIN[l] for l in L.LABS}
        d = {l: rc[l] - rb[l] for l in L.LABS}
        lr = {l: L.log2_ratio(nb[l], L.BASE_MIN[l], nc[l], L.CNO_MIN[l]) for l in L.LABS}
        per = {l: L.rate_test(nb[l], L.BASE_MIN[l], nc[l], L.CNO_MIN[l]) for l in L.LABS}
        K = {"rate_base": rb, "rate_cno": rc, "diff": d, "log2_ratio": lr, "per_mouse": per,
             "within": L.within(rb, rc), "diff_tests": L.contrasts(d), "ratio_tests": L.contrasts(lr),
             "base_tests": L.contrasts(rb), "cno_tests": L.contrasts(rc),
             "events": L.poisson_models(nb, L.BASE_MIN, nc, L.CNO_MIN, L.LABS)}
        S["kinds"][kind] = K
    # BT and IED together ("abnormal" in the menu's question 6) and each as a share of all the recording's events, a
    # check on state: a rate per minute moves with how much the mouse rests, a share of events does not
    for kind, parts in (("BT+IED", ("BT", "IED")),):
        nb = {l: sum(cb[l][p] for p in parts) for l in L.LABS}
        nc = {l: sum(cc[l][p] for p in parts) for l in L.LABS}
        rb = {l: nb[l] / L.BASE_MIN[l] for l in L.LABS}
        rc = {l: nc[l] / L.CNO_MIN[l] for l in L.LABS}
        S["kinds"][kind] = {"rate_base": rb, "rate_cno": rc, "diff": {l: rc[l] - rb[l] for l in L.LABS},
                            "per_mouse": {l: L.rate_test(nb[l], L.BASE_MIN[l], nc[l], L.CNO_MIN[l]) for l in L.LABS},
                            "within": L.within(rb, rc), "diff_tests": L.contrasts({l: rc[l] - rb[l] for l in L.LABS}),
                            "events": L.poisson_models(nb, L.BASE_MIN, nc, L.CNO_MIN, L.LABS)}
    from scipy import stats as _st
    S["share"] = {}
    for kind, parts in (("IED", ("IED",)), ("BT+IED", ("BT", "IED"))):
        sb = {l: 100.0 * sum(cb[l][p] for p in parts) / cb[l]["n"] for l in L.LABS}
        sc = {l: 100.0 * sum(cc[l][p] for p in parts) / cc[l]["n"] for l in L.LABS}
        per = {}
        for l in L.LABS:
            a = sum(cb[l][p] for p in parts)
            b = sum(cc[l][p] for p in parts)
            tab = [[a, cb[l]["n"] - a], [b, cc[l]["n"] - b]]
            per[l] = {"p": float(_st.fisher_exact(tab)[1]) if a + b > 0 else float("nan")}
        S["share"][kind] = {"base": sb, "cno": sc, "diff": {l: sc[l] - sb[l] for l in L.LABS}, "per_mouse": per,
                            "within": L.within(sb, sc), "diff_tests": L.contrasts({l: sc[l] - sb[l] for l in L.LABS})}
    res["sets"][wf] = S

# the IED-class rate through each CNO recording (5-minute bins) and through each baseline recording
TL = {}
for sess, mins in (("cno", L.CNO_MIN), ("base", L.BASE_MIN)):
    e = L.events(sess, "halo")
    TL[sess] = {}
    for l in L.LABS:
        sel = (e["lab"] == l)
        T = mins[l]
        edges = np.arange(0, T + 1e-9, 5.0)
        if edges[-1] < T:
            edges = np.append(edges, T)
        row = {}
        for kind in ("IED", "BT", "DS"):
            t = e["t"][sel & (e["kind"] == kind)] / 60.0
            h, _ = np.histogram(t, edges)
            row[kind] = (h / np.diff(edges)).tolist()
        row["edges"] = edges.tolist()
        TL[sess][l] = row
res["timeline"] = TL
json.dump(res, open(OUT, "w"), indent=1, default=float)

# ------------------------------------------------------------------ a readable summary
H = res["sets"]["halo"]["kinds"]["IED"]
print("IED class per minute (Halo set): baseline -> CNO, exact P, rate ratio [95%]")
for l in L.LABS:
    p = H["per_mouse"][l]
    print("  %-4s %-4s KO %4.1f  %5.2f -> %5.2f  (%3d in %4.1f min -> %3d in %4.1f min)  P %s  RR %s" % (
        l, L.MICE[l]["subgroup"], L.KO[l], p["rate_base"], p["rate_cno"], p["n_base"], L.BASE_MIN[l], p["n_cno"],
        L.CNO_MIN[l], L.pnum(p["p"]), "%.2f [%.2f, %.2f]" % (p["rr"], p["lo"], p["hi"]) if np.isfinite(p["p"]) else "-"))
print("within groups (paired, rates):", {g: (v["n"], v["n_up"], v["n_down"], L.pnum(v["p"]), v["test"]) for g, v in H["within"].items()})
print("change (CNO - baseline) tests:", {k: (L.pnum(v["p"]), v["test"], round(v["effect"], 2)) for k, v in H["diff_tests"].items()})
print("log2 ratio tests:", {k: (L.pnum(v["p"]), v["test"], round(v["effect"], 2)) for k, v in H["ratio_tests"].items()})
ev = H["events"]
for k in ("by_group", "vs_control", "pten_vs_control", "ko_slope"):
    if k in ev:
        print("events", k, {n: ("RR %.2f [%.2f, %.2f]" % (v["rr"], v["lo"], v["hi"]), L.pnum(v["p"]), "df %d scale %.2f" % (v["df"], v["scale"]))
                            for n, v in ev[k].items()})
for kind in ("BT", "DS"):
    K = res["sets"]["halo"]["kinds"][kind]
    print(kind, "per minute:", {l: "%.2f->%.2f" % (K["rate_base"][l], K["rate_cno"][l]) for l in L.LABS})
    print("   within:", {g: (v["n_up"], v["n_down"], L.pnum(v["p"])) for g, v in K["within"].items()})
    print("   events:", {n: ("RR %.2f" % v["rr"], L.pnum(v["p"])) for n, v in (K["events"].get("by_group") or {}).items()})
S = res["sets"]["strict"]["kinds"]["IED"]
print("Strict IED per minute:", {l: "%.2f->%.2f" % (S["rate_base"][l], S["rate_cno"][l]) for l in L.LABS})
print("baseline counts check (Halo):", {l: res["sets"]["halo"]["counts_base"][l] for l in ("m2", "m8", "m13", "m28", "m5", "m34")})
