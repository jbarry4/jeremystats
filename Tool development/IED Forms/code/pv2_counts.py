"""IED PROVENANCE 2 (12-18, rewritten). The counts and the tests behind the provenance figure.

  python pv2_counts.py   -> <fig folder>/IED_provenance_counts.csv, .../IED_provenance_stats.json

Reads data/pv_origins.csv (pv0_origins.py), which now covers all 5,100 events. Two origins, not three: a merged
event was found by both detectors, so it counts under each of them (`inc`, `dop`). The three-way word
(incisor-only / merged / doppler-only) is kept for the breakdowns, where it is the cross-detection flag.

THE QUESTION THIS ANSWERS: which of the IEDs we have could Incisor see? Exploratory: raw P, no correction, each
test named. No Jarvis import, so this runs in a second.
"""
import json
import os

import numpy as np
import pandas as pd
from scipy import stats as st

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
FIG = (r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc"
       r"\IED_Provenance_121726")
os.makedirs(FIG, exist_ok=True)

ORDER = ["incisor", "both", "doppler"]
WORD = {"incisor": "Incisor only", "both": "Both detectors", "doppler": "Doppler/Storm only"}
KINDS = ["DS", "BT", "IED", "far"]
MEAS = {"amp": "Largest amplitude (uV)", "hw": "Half-width (ms)", "hf": "Fast power (dB)"}

df = pd.read_csv(os.path.join(DATA, "pv_origins.csv"))
df["kind"] = df["kind"].fillna("none")
df["inc"] = df.origin.isin(["incisor", "both"])
df["dop"] = df.origin.isin(["doppler", "both"])
e = df[df.origin.notna() & df.kind.isin(KINDS)].copy()
print("%d of %d events carry an origin; %d of those are in a named class"
      % (df.origin.notna().sum(), len(df), len(e)))
assert df.origin.notna().all(), "an event with no origin should no longer be possible"


def beta_ci(k, n, lo=0.025, hi=0.975):
    """Jeffreys interval for a proportion -- a count, said with its uncertainty."""
    if n <= 0:
        return (float("nan"), float("nan"))
    return (float(st.beta.ppf(lo, k + 0.5, n - k + 0.5)), float(st.beta.ppf(hi, k + 0.5, n - k + 0.5)))


stats = {"n": {"run": int(len(df)), "classed": int(len(e)), "with_origin": int(df.origin.notna().sum())}}

# ------------------------------------------------------------------ the two detectors' lists
stats["detectors"] = {}
for who, flag in (("incisor", e.inc), ("doppler", e.dop)):
    sub = e[flag]
    stats["detectors"][who] = {
        "n": int(len(sub)), "pct_of_all": round(100.0 * len(sub) / len(e), 2),
        "alone": int((sub.origin == who).sum()), "cross": int((sub.origin == "both").sum()),
        "by_class": {k: int((sub.kind == k).sum()) for k in KINDS},
        "cross_by_class": {k: int(((sub.kind == k) & (sub.origin == "both")).sum()) for k in KINDS},
    }
print("\nIncisor found %d of %d events (%.1f%%); Doppler found %d (%.1f%%); %d were found by both."
      % (stats["detectors"]["incisor"]["n"], len(e), stats["detectors"]["incisor"]["pct_of_all"],
         stats["detectors"]["doppler"]["n"], stats["detectors"]["doppler"]["pct_of_all"],
         int((e.origin == "both").sum())))

# ------------------------------------------------------------------ THE QUESTION
ied = e[e.kind == "IED"]
k_inc, n_ied = int(ied.inc.sum()), len(ied)
lo, hi = beta_ci(k_inc, n_ied)
dop_ied = ied[ied.dop]
k_cross = int((dop_ied.origin == "both").sum())
clo, chi = beta_ci(k_cross, len(dop_ied))
stats["ied_detectability"] = {
    "n_ied": n_ied,
    "found_by_incisor": k_inc, "pct": round(100.0 * k_inc / n_ied, 1), "ci95": [round(100 * lo, 1), round(100 * hi, 1)],
    "incisor_alone": int((ied.origin == "incisor").sum()),
    "both": int((ied.origin == "both").sum()),
    "doppler_alone": int((ied.origin == "doppler").sum()),
    "found_by_doppler": int(ied.dop.sum()),
    "incisor_recall_of_doppler_ieds": {"k": k_cross, "n": int(len(dop_ied)),
                                       "pct": round(100.0 * k_cross / max(1, len(dop_ied)), 1),
                                       "ci95": [round(100 * clo, 1), round(100 * chi, 1)]},
    "test": "Jeffreys 95% interval on a binomial proportion",
}
print("\nTHE QUESTION -- which IEDs could Incisor see?")
print("  %d of %d IED-class events were found by Incisor: %.0f%% [%.0f, %.0f]"
      % (k_inc, n_ied, 100.0 * k_inc / n_ied, 100 * lo, 100 * hi))
print("  %d by Incisor alone, %d by both, %d by Doppler alone"
      % (stats["ied_detectability"]["incisor_alone"], stats["ied_detectability"]["both"],
         stats["ied_detectability"]["doppler_alone"]))
print("  of the %d IEDs Doppler found, Incisor also found %d (%.0f%% [%.0f, %.0f])"
      % (len(dop_ied), k_cross, 100.0 * k_cross / len(dop_ied), 100 * clo, 100 * chi))

# per mouse
per_ied = []
for lab, q in ied.groupby("lab"):
    a, b = int(q.inc.sum()), len(q)
    l_, h_ = beta_ci(a, b)
    per_ied.append({"lab": lab, "n_ied": b, "found_by_incisor": a, "pct": round(100.0 * a / b, 1),
                    "lo": round(100 * l_, 1), "hi": round(100 * h_, 1),
                    "incisor_alone": int((q.origin == "incisor").sum()),
                    "both": int((q.origin == "both").sum()),
                    "doppler_alone": int((q.origin == "doppler").sum())})
per_ied.sort(key=lambda r: -r["n_ied"])
stats["ied_detectability"]["per_mouse"] = per_ied
print("\n  per mouse:")
for r in per_ied:
    print("    %-5s %3d IEDs -> Incisor %3d (%5.1f%%)   [inc only %2d, both %2d, dop only %2d]"
          % (r["lab"], r["n_ied"], r["found_by_incisor"], r["pct"], r["incisor_alone"], r["both"],
             r["doppler_alone"]))

# is a mouse's IED count related to how many of them Incisor misses?
pm = pd.DataFrame(per_ied)
if len(pm) > 2:
    rho = st.spearmanr(pm.n_ied, 100.0 - pm.pct)
    stats["ied_detectability"]["miss_vs_count"] = {"test": "Spearman, per mouse: IED count vs % Incisor missed",
                                                   "rho": float(rho[0]), "p": float(rho[1]), "n_mice": int(len(pm))}
    print("  IED count vs %% Incisor missed, %d mice: Spearman rho %.2f, P %.3g" % (len(pm), rho[0], rho[1]))

# ------------------------------------------------------------------ what Incisor misses looks like
print("\nwhat Incisor misses -- Doppler-only IEDs against the ones both found:")
stats["missed_ieds"] = {}
for col, name in MEAS.items():
    a = ied[ied.origin == "both"][col].dropna().to_numpy(float)
    b = ied[ied.origin == "doppler"][col].dropna().to_numpy(float)
    if len(a) < 3 or len(b) < 3:
        continue
    U, p = st.mannwhitneyu(a, b, alternative="two-sided")
    rb = 2.0 * U / (len(a) * len(b)) - 1.0
    stats["missed_ieds"][col] = {"measure": name, "test": "Mann-Whitney, both vs Doppler-only, IED class",
                                 "both": {"n": len(a), "median": float(np.median(a)),
                                          "q1": float(np.percentile(a, 25)), "q3": float(np.percentile(a, 75))},
                                 "doppler_only": {"n": len(b), "median": float(np.median(b)),
                                                  "q1": float(np.percentile(b, 25)),
                                                  "q3": float(np.percentile(b, 75))},
                                 "U": float(U), "p": float(p), "rank_biserial": float(rb)}
    print("  %-24s both %.3g  vs  Doppler-only %.3g   Mann-Whitney P = %.3g"
          % (name, np.median(a), np.median(b), p))

# ------------------------------------------------------------------ where the three sit in the space
print("\nmedian [IQR] per origin, and a Kruskal-Wallis across the three:")
for col, name in MEAS.items():
    g = [e[e.origin == o][col].dropna().to_numpy(float) for o in ORDER]
    H, p = st.kruskal(*g)
    line = {"measure": name, "test": "Kruskal-Wallis across the three origins; Mann-Whitney for each pair",
            "kruskal_H": float(H), "kruskal_p": float(p), "by_origin": {}, "pairs": {}}
    for o, v in zip(ORDER, g):
        line["by_origin"][o] = {"n": int(len(v)), "median": float(np.median(v)),
                                "q1": float(np.percentile(v, 25)), "q3": float(np.percentile(v, 75))}
    for a_ in range(3):
        for b_ in range(a_ + 1, 3):
            U, pp = st.mannwhitneyu(g[a_], g[b_], alternative="two-sided")
            line["pairs"]["%s_vs_%s" % (ORDER[a_], ORDER[b_])] = {
                "U": float(U), "p": float(pp),
                "rank_biserial": float(2.0 * U / (len(g[a_]) * len(g[b_])) - 1.0)}
    stats[col] = line
    print("  %-24s %s" % (name, "  ".join("%s %.3g" % (WORD[o][:10], line["by_origin"][o]["median"])
                                          for o in ORDER)))
    print("      Kruskal-Wallis H = %.1f, P = %.3g" % (H, p))

# ------------------------------------------------------------------ class mix
tab = pd.crosstab(e.origin, e.kind).reindex(ORDER)
chi2, p, dof, _ = st.chi2_contingency(tab.to_numpy())
stats["class_mix"] = {"test": "chi-square of independence, origin x class (4 classes)",
                      "chi2": float(chi2), "dof": int(dof), "p": float(p),
                      "table": {o: {k: int(tab.loc[o, k]) for k in tab.columns} for o in ORDER}}
print("\nclass mix across the three origins: chi-square = %.1f, df = %d, P = %.3g" % (chi2, dof, p))
ied_row = tab[["IED"]].to_numpy().ravel()
rest = tab.drop(columns=["IED"]).sum(axis=1).to_numpy()
chi2b, pb, dofb, _ = st.chi2_contingency(np.vstack([ied_row, rest]))
stats["ied_vs_rest"] = {"test": "chi-square, IED class against the rest, by origin",
                        "chi2": float(chi2b), "dof": int(dofb), "p": float(pb)}
print("IED against the rest, by origin: chi-square = %.1f, df = %d, P = %.3g" % (chi2b, dofb, pb))

# the IED rate inside each detector's own list -- "how often is what this detector found an IED?"
stats["ied_rate"] = {}
for name, sel in (("incisor_all", e.inc), ("doppler_all", e.dop),
                  ("incisor_only", e.origin == "incisor"), ("both", e.origin == "both"),
                  ("doppler_only", e.origin == "doppler")):
    sub = e[sel]
    kk = int((sub.kind == "IED").sum())
    l_, h_ = beta_ci(kk, len(sub))
    stats["ied_rate"][name] = {"k": kk, "n": int(len(sub)), "pct": round(100.0 * kk / max(1, len(sub)), 2),
                               "ci95": [round(100 * l_, 2), round(100 * h_, 2)]}
print("\nhow often an event is called an IED, inside each list:")
for name, r in stats["ied_rate"].items():
    print("  %-14s %4d / %5d = %5.2f%% [%.2f, %.2f]" % (name, r["k"], r["n"], r["pct"], *r["ci95"]))

# ------------------------------------------------------------------ the counts table
rows = []
for scope, sub in [("ALL", e)] + [(lab, e[e.lab == lab]) for lab in sorted(e.lab.unique())]:
    for key, q, word in [("incisor_origin", sub[sub.inc], "Incisor origin (found by Incisor)"),
                         ("doppler_origin", sub[sub.dop], "Doppler origin (found by Doppler)"),
                         ("incisor", sub[sub.origin == "incisor"], "  of which Incisor only"),
                         ("both", sub[sub.origin == "both"], "  of which both detectors"),
                         ("doppler", sub[sub.origin == "doppler"], "  of which Doppler only"),
                         ("TOTAL", sub, "every event")]:
        r = {"scope": scope, "group": key, "group_word": word, "n": len(q),
             "pct_of_scope": round(100.0 * len(q) / max(1, len(sub)), 2)}
        for k in KINDS:
            r["n_" + k] = int((q.kind == k).sum())
        r["pct_of_scope_IED"] = round(100.0 * (q.kind == "IED").sum() / max(1, (sub.kind == "IED").sum()), 2)
        r["IED_rate_within_group"] = round(100.0 * (q.kind == "IED").sum() / max(1, len(q)), 2)
        for col in MEAS:
            r["median_" + col] = round(float(np.median(q[col].dropna())), 3) if q[col].notna().any() else None
        rows.append(r)
pd.DataFrame(rows).to_csv(os.path.join(FIG, "IED_provenance_counts.csv"), index=False)

json.dump(stats, open(os.path.join(FIG, "IED_provenance_stats.json"), "w"), indent=1)
print("\nwrote", os.path.join(FIG, "IED_provenance_counts.csv"))
print("wrote", os.path.join(FIG, "IED_provenance_stats.json"))
