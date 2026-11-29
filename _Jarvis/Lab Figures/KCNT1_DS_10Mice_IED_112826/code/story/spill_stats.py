"""The outer reach of the DS sink, mouse by mouse and event by event, from ev_spill.py's file. Light (numpy on a few MB).

For each event and blade: its CSD at the DS peak on the folded axis v (0 cell-layer source, 1 main sink), and where its sink
ends on the outer side (the first v above 1 where the CSD turns to zero or above: the sink's outer reach). Per mouse: the
median reach over events (both blades), the share of events whose sink still runs at v 1.4, the mean profile.

  python spill_stats.py <spill.npz> [set]       -> prints a table, returns nothing
  import spill_stats as SS; SS.table(path, set) -> dict per mouse
"""
import sys

import numpy as np
from scipy import stats as st

GENO = {"m1619": "WT", "m526": "WT", "m531": "WT", "m1609": "Het", "m576": "Het", "m1606": "Het", "m530": "Het", "m1603": "Hom",
        "m306": "Hom", "m1604": "Hom"}
ORDER = ["m1619", "m526", "m1609", "m576", "m1606", "m530", "m1603", "m306", "m1604"]
DOSE = {"WT": 0, "Het": 1, "Hom": 2}


def reach(P, V):
    """Per row of P (events x v grid): where the sink ends on the outer side, the first v at or above 1 where the profile
    turns to zero or above, interpolated linearly between the grid points (1 when the event has no sink at v 1; NaN if it
    never turns inside the grid)."""
    i1 = int(np.argmin(np.abs(V - 1.0)))
    out = np.full(P.shape[0], np.nan)
    for e in range(P.shape[0]):
        row = P[e, i1:]
        ok = np.where(np.isfinite(row) & (row >= 0))[0]
        if not ok.size:
            continue
        j = ok[0]
        if j == 0 or not np.isfinite(row[j - 1]):
            out[e] = V[i1 + j]
            continue
        a, b = row[j - 1], row[j]
        out[e] = V[i1 + j - 1] + (V[i1 + j] - V[i1 + j - 1]) * (0.0 - a) / (b - a)
    return out


def table(path, es="v6"):
    z = np.load(path)
    V = z["v"]
    i14 = int(np.argmin(np.abs(V - 1.4)))
    T = {}
    for lab in ORDER:
        k = "%s|%s|upper" % (es, lab)
        if k not in z.files:
            continue
        U, L = z[k], z["%s|%s|lower" % (es, lab)]
        ty = z["%s|%s|types" % (es, lab)]
        ru, rl = reach(U, V), reach(L, V)
        both = np.nanmean(np.vstack([ru, rl]), axis=0)
        at14 = np.nanmean(np.vstack([U[:, i14], L[:, i14]]), axis=0)
        T[lab] = {"n": U.shape[0], "reach_med": float(np.nanmedian(both)), "reach_upper": float(np.nanmedian(ru)),
                  "reach_lower": float(np.nanmedian(rl)), "share_sink_at_1.4": float(np.nanmean(at14 < 0)),
                  "mean_profile": np.nanmean(np.vstack([U, L]), axis=0), "reach_all": both, "at14": at14, "types": ty,
                  "upper_profile": np.nanmean(U, axis=0) if np.isfinite(U).any() else np.full(V.size, np.nan),
                  "lower_profile": np.nanmean(L, axis=0) if np.isfinite(L).any() else np.full(V.size, np.nan)}
    return T, V


if __name__ == "__main__":
    es = sys.argv[2] if len(sys.argv) > 2 else "v6"
    T, V = table(sys.argv[1], es)
    print("%-6s %-3s %5s  reach med (upper / lower)   share with sink at v 1.4" % ("mouse", "", "n"))
    for lab, d in T.items():
        print("%-6s %-3s %5d  %.2f (%.2f / %.2f)   %.2f" % (lab, GENO[lab], d["n"], d["reach_med"], d["reach_upper"], d["reach_lower"],
                                                         d["share_sink_at_1.4"]))
    labs = [l for l in ORDER if l in T]
    for key in ("reach_med", "share_sink_at_1.4"):
        x = [T[l][key] for l in labs]
        g = [DOSE[GENO[l]] for l in labs]
        r, p = st.spearmanr(g, x)
        wt = [T[l][key] for l in labs if GENO[l] == "WT"]
        mu = [T[l][key] for l in labs if GENO[l] != "WT"]
        u = st.mannwhitneyu(mu, wt, alternative="two-sided")
        print("%-18s dose rho %+.2f P %.3f | WT %s vs mutants %s, Mann-Whitney P %.3f, every mutant above every WT: %s" % (
            key, r, p, np.round(wt, 2), np.round(mu, 2), u.pvalue, min(mu) > max(wt)))
