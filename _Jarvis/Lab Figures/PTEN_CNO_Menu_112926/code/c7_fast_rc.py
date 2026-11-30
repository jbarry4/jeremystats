"""PTEN CNO supplement, question B, part 1: Root Canal's fast power (240-420 Hz; each event's +-25 ms against the
40 ms centred 150 ms before it, 5 kHz read, best contact: the measure of Story 1 and of the menu's questions 6 and 7),
at baseline and after CNO, for the DS of every mouse and for the BT and IED class of the mice that have them.

One number per mouse = the median over its events (the menu's rule). Tests: the change (CNO minus baseline) against
control, against % knockout and within each group (paired); every event: y ~ CNO x group + (1 + CNO | mouse).

Writes data/q_fast_rc.json.
"""
import json
import os

import numpy as np

import cno_lib as L

OUT = os.path.join(L.DATA, "q_fast_rc.json")
eb, ec = L.events("base", "halo"), L.events("cno", "halo")
res = {"labs": L.LABS, "kinds": {}}
for kind in ("DS", "BT", "IED"):
    per_ev, mb, mc = {}, {}, {}
    for l in L.LABS:
        b = eb["hf"][(eb["lab"] == l) & (eb["kind"] == kind)]
        c = ec["hf"][(ec["lab"] == l) & (ec["kind"] == kind)]
        b, c = b[np.isfinite(b)], c[np.isfinite(c)]
        per_ev[l] = (b, c)
        # one number per mouse needs 5 events in each session (fewer: left out, the menu's floor for a class)
        if b.size >= 5 and c.size >= 5:
            mb[l], mc[l] = float(np.median(b)), float(np.median(c))
    d = {l: mc[l] - mb[l] for l in mb}
    K = {"base": mb, "cno": mc, "diff": d, "n_base": {l: int(per_ev[l][0].size) for l in L.LABS},
         "n_cno": {l: int(per_ev[l][1].size) for l in L.LABS}, "within": L.within(mb, mc), "diff_tests": L.contrasts(d),
         "base_tests": L.contrasts(mb), "cno_tests": L.contrasts(mc)}
    labs_ev = [l for l in L.LABS if per_ev[l][0].size >= 5 and per_ev[l][1].size >= 5]
    K["events"] = L.mixed({l: per_ev[l] for l in labs_ev}, labs_ev)
    # each mouse's own CNO against baseline, every event (Mann-Whitney)
    from scipy import stats as st
    K["per_mouse"] = {}
    for l in labs_ev:
        b, c = per_ev[l]
        K["per_mouse"][l] = {"p": float(st.mannwhitneyu(c, b, alternative="two-sided").pvalue),
                             "diff": float(np.median(c) - np.median(b))}
    res["kinds"][kind] = K

H = res["kinds"]["DS"]
print("DS fast power (dB, median per mouse): baseline -> CNO; each mouse's own Mann-Whitney")
for l in L.LABS:
    if l in H["base"]:
        print("  %-4s %-4s KO %4.1f  %5.1f -> %5.1f  (%+.1f)  n %d -> %d  P %s" % (
            l, L.MICE[l]["subgroup"], L.KO[l], H["base"][l], H["cno"][l], H["diff"][l], H["n_base"][l], H["n_cno"][l],
            L.pnum(H["per_mouse"][l]["p"])))
print("within:", {g: (v["n"], v["n_up"], v["n_down"], round(v["mean_diff"], 2), L.pnum(v["p"]), v["test"]) for g, v in H["within"].items()})
print("change tests:", {k: (L.pnum(v["p"]), v["test"], round(v["effect"], 2)) for k, v in H["diff_tests"].items()})
print("baseline tests (menu check):", {k: (L.pnum(v["p"]), round(v["effect"], 2)) for k, v in H["base_tests"].items()})
print("CNO tests:", {k: (L.pnum(v["p"]), round(v["effect"], 2)) for k, v in H["cno_tests"].items()})
for k, v in H["events"].items():
    print("events", k, {n: ("%+.2f [%+.2f, %+.2f]" % (x["b"], x["lo"], x["hi"]), L.pnum(x["p"]), "df %d" % x["df"]) for n, x in v.items()})
for kind in ("BT", "IED"):
    K = res["kinds"][kind]
    print(kind, {l: "%.1f->%.1f" % (K["base"][l], K["cno"][l]) for l in K["base"]}, "within",
          {g: (v["n"], L.pnum(v["p"])) for g, v in K["within"].items()})
    for k, v in K["events"].items():
        print("   events", k, {n: ("%+.2f" % x["b"], L.pnum(x["p"])) for n, x in v.items()})
json.dump(res, open(OUT, "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o))
