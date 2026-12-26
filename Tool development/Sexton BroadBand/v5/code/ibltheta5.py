"""Do IBL's labels agree with IBL's own physiology? A check that uses none of our detectors or models' inputs.

Theta-band LFP power in the dorsal hippocampus is largest near the hippocampal fissure (stratum
lacunosum-moleculare of CA1 meeting the dentate molecular layer). IBL publishes theta power for every channel
(ephys atlas release 2026_W50, raw_ephys_features.pqt, psd_theta). For each IBL probe in our cohort this finds
the depth of IBL's own theta-power peak inside the probe window and compares it with the fissure in IBL's
published labels (frames5 refs; label rows only). Sexton's score per probe (pns, new lab IBL, from
blend_pns_probes.json) is then grouped by that agreement. Our own theta landmark (frames5 anchor A04) is shown
beside it for comparison only.

Local diagnostic; writes results/ibl_theta_check.json.
"""
import json

import numpy as np
import pandas as pd

RES = r"c:\Users\Z390\Desktop\jeremystats\Tool development\Sexton BroadBand\v5\results"
SITES = r"\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data\catalogue\sites.parquet"
FEATS = r"E:\Sexton Data\raw\ibl\ephys_atlas_2026_W50\raw_ephys_features.pqt"
MARGIN = 500.
AGREE, GROSS = 150., 300.


def main():
    frames = {x["unit"]: x for x in json.load(open(RES + r"\frames\frames5.json"))["probes"] if x["source"] == "ibl"}
    blend = json.load(open(RES + r"\blend_pns_probes.json"))
    scored = {x["unit"]: x for x in blend["ibl"]}
    known = {x["unit"]: x for s in ("f0", "f1", "f2", "f3", "f4") for x in blend.get(s, [])}
    sites = pd.read_parquet(SITES, columns=["dataset", "insertion", "channel", "axial_um", "in_hpf"])
    sites = sites[sites.dataset == "ibl"]
    feats = pd.read_parquet(FEATS, columns=["psd_theta"])
    out = {}
    for unit, fr in frames.items():
        fis = fr["refs"].get("fissure")
        g = sites[sites.insertion == unit]
        h = g[g.in_hpf]
        if not len(h):
            continue
        lo, hi = h.axial_um.min() - MARGIN, h.axial_um.max() + MARGIN
        k = g[(g.axial_um >= lo) & (g.axial_um <= hi)]
        axial = np.array(sorted(k.axial_um.unique(), reverse=True))
        try:
            f = feats.loc[unit]["psd_theta"]
        except KeyError:
            continue
        theta = np.array([f[f.index.isin(k[k.axial_um == a].channel)].mean() for a in axial])
        if not np.isfinite(theta).any():
            continue
        depth = axial[0] - axial
        # light smoothing over 60 um (edges repeated, dB values) so a single channel cannot set the peak
        t = np.nan_to_num(theta, nan=np.nanmin(theta))
        sm = np.convolve(np.pad(t, 1, mode="edge"), np.ones(3) / 3, mode="valid")
        peak = float(depth[int(np.argmax(sm))])
        a04 = fr["anchors"].get("A04")
        s, kn = scored.get(unit), known.get(unit)
        out[unit] = dict(mouse=fr["mouse"], fold=fr["fold"], fissure_label=fis,
                         theta_peak_ibl=peak, theta_anchor_ours=a04, peak_at_edge=bool(peak in (depth[0], depth[-1])),
                         ibl_minus_label=None if fis is None else peak - fis,
                         ibl_minus_ours=None if a04 is None else peak - a04,
                         new_within1=None if s is None else s["scores"]["electrical"]["within1"],
                         new_within40=None if s is None else s["scores"]["electrical"]["within40"],
                         known_within1=None if kn is None else kn["scores"]["electrical"]["within1"],
                         known_within40=None if kn is None else kn["scores"]["electrical"]["within40"])
    rows = [v for v in out.values() if v["ibl_minus_label"] is not None]
    d = np.array([v["ibl_minus_label"] for v in rows])
    o = np.array([v["ibl_minus_ours"] for v in rows if v["ibl_minus_ours"] is not None])
    summary = dict(probes_with_label_fissure=len(rows), median_abs_ibl_minus_label=float(np.median(abs(d))),
                   share_within_150=round(float(np.mean(abs(d) <= AGREE)), 3),
                   share_beyond_300=round(float(np.mean(abs(d) > GROSS)), 3),
                   median_abs_ibl_minus_ours=float(np.median(abs(o))) if len(o) else None,
                   ours_share_within_150=round(float(np.mean(abs(o) <= AGREE)), 3) if len(o) else None)
    summary["peak_at_window_edge"] = int(sum(v["peak_at_edge"] for v in rows))
    groups = {}
    for proto in ("new", "known"):
        for half, hk in (("report", lambda v: v["fold"] >= 2), ("all", lambda v: True)):
            g = [v for v in rows if hk(v) and v[proto + "_within1"] is not None]
            res = {}
            for name, sel in (("every", lambda v: True),
                              ("IBL theta peak within 150 um of IBL fissure", lambda v: abs(v["ibl_minus_label"]) <= AGREE),
                              ("150 to 300 um", lambda v: AGREE < abs(v["ibl_minus_label"]) <= GROSS),
                              ("beyond 300 um", lambda v: abs(v["ibl_minus_label"]) > GROSS)):
                s = [v for v in g if sel(v)]
                res[name] = dict(probes=len(s),
                                 within1=round(100 * float(np.mean([v[proto + "_within1"] for v in s])), 2) if s else None,
                                 within40=round(100 * float(np.mean([v[proto + "_within40"] for v in s])), 2) if s else None)
            groups[f"{proto} lab, IBL, {half}"] = res
    w = np.array([v["new_within1"] for v in rows if v["new_within1"] is not None])
    a = np.array([abs(v["ibl_minus_label"]) for v in rows if v["new_within1"] is not None])
    summary["spearman_new_lab_score_vs_abs_disagreement"] = round(float(pd.Series(w).corr(pd.Series(a), method="spearman")), 3)
    print(json.dumps(summary, indent=1))
    print(json.dumps(groups, indent=1))
    json.dump(dict(summary=summary, groups=groups, probes=out), open(RES + r"\ibl_theta_check.json", "w"), indent=1)


if __name__ == "__main__":
    main()
