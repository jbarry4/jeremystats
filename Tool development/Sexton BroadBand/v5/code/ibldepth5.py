"""Do our IBL rows sit at the depths of IBL's own channels?

The network's per-contact band powers (dumpx5.py, its own input) against IBL's published per-channel features
(ephys atlas release 2026_W50, raw_ephys_features.pqt), along each probe, with ours slid by -10 to +10 rows
(20 um each). If our rows are read from the right channels at the right depths, the agreement peaks at lag 0.
Labels are not used. Local diagnostic; writes results/ibl_depth_check.json.
"""
import json
from collections import Counter

import numpy as np
import pandas as pd

RES = r"c:\Users\Z390\Desktop\jeremystats\Tool development\Sexton BroadBand\v5\results"
SITES = r"\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data\catalogue\sites.parquet"
FEATS = r"E:\Sexton Data\raw\ibl\ephys_atlas_2026_W50\raw_ephys_features.pqt"
MARGIN = 500.
LAGS = np.arange(-10, 11)
# our band (index into features.BANDS) against IBL's feature
PAIRS = {"theta 5-11 Hz vs psd_theta": (1, "psd_theta"), "delta 1.5-5 Hz vs psd_delta": (0, "psd_delta"),
         "60-95 Hz vs psd_gamma": (4, "psd_gamma"), "240-300 Hz vs rms_ap": (6, "rms_ap"),
         "125-230 Hz vs rms_ap": (5, "rms_ap")}


def corr(a, b):
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 12 or np.std(a[ok]) == 0 or np.std(b[ok]) == 0:
        return np.nan
    return float(np.corrcoef(a[ok], b[ok])[0, 1])


def lagged(ours, theirs):
    out = []
    n = len(ours)
    for L in LAGS:
        if L >= 0:
            out.append(corr(ours[:n - L], theirs[L:]))
        else:
            out.append(corr(ours[-L:], theirs[:n + L]))
    return np.array(out)


def main():
    pw = json.load(open(RES + r"\powers_ibl.json"))
    sites = pd.read_parquet(SITES, columns=["dataset", "insertion", "channel", "axial_um", "in_hpf"])
    sites = sites[sites.dataset == "ibl"]
    cols = sorted({v for _, v in PAIRS.values()})
    feats = pd.read_parquet(FEATS, columns=cols)
    feats = feats[feats.index.get_level_values(0).isin(list(pw))]
    if "rms_ap" in cols:
        feats["rms_ap"] = 20 * np.log10(np.maximum(feats["rms_ap"], 1e-9))
    result, skipped = {}, Counter()
    best = {k: [] for k in PAIRS}
    at0 = {k: [] for k in PAIRS}
    atbest = {k: [] for k in PAIRS}
    for unit, rec in pw.items():
        g = sites[sites.insertion == unit]
        h = g[g.in_hpf]
        lo, hi = h.axial_um.min() - MARGIN, h.axial_um.max() + MARGIN
        k = g[(g.axial_um >= lo) & (g.axial_um <= hi)]
        axial = sorted(k.axial_um.unique(), reverse=True)
        if len(axial) != len(rec["depth"]):
            skipped["row count differs"] += 1
            continue
        d = np.asarray(rec["depth"])
        if not np.allclose(axial[0] - np.asarray(axial), d - d[0], atol=1.):
            skipped["row spacing differs"] += 1
            continue
        try:
            f = feats.loc[unit]
        except KeyError:
            skipped["no IBL features"] += 1
            continue
        rows = [f.loc[f.index.isin(k[k.axial_um == a].channel)].mean() for a in axial]
        theirs = pd.DataFrame(rows)
        bad = np.asarray(rec["bad"], bool)
        entry = {}
        for name, (band, col) in PAIRS.items():
            ours = np.asarray(rec["power"][band], float)
            ours[bad] = np.nan
            c = lagged(ours, theirs[col].to_numpy(float))
            if not np.isfinite(c).any():
                continue
            j = int(np.nanargmax(c))
            entry[name] = dict(r0=round(float(c[LAGS == 0][0]), 3), best_lag=int(LAGS[j]), r_best=round(float(c[j]), 3))
            best[name].append(int(LAGS[j]))
            at0[name].append(float(c[LAGS == 0][0]))
            atbest[name].append(float(c[j]))
        result[unit] = entry
    summary = {}
    for name in PAIRS:
        b = np.array(best[name])
        if not len(b):
            continue
        summary[name] = dict(probes=len(b), median_r_at_lag0=round(float(np.nanmedian(at0[name])), 3),
                             median_r_best=round(float(np.nanmedian(atbest[name])), 3),
                             best_lag_median_rows=float(np.median(b)),
                             best_lag_within_1_row=round(float(np.mean(abs(b) <= 1)), 3),
                             best_lag_within_2_rows=round(float(np.mean(abs(b) <= 2)), 3),
                             best_lag_counts={int(k): int(v) for k, v in sorted(Counter(b.tolist()).items())})
        print(name, summary[name])
    print("skipped", dict(skipped))
    json.dump(dict(lags_rows=LAGS.tolist(), row_um=20, summary=summary, skipped=dict(skipped), probes=result),
              open(RES + r"\ibl_depth_check.json", "w"), indent=1)


if __name__ == "__main__":
    main()
