"""FOUR IED BORDERS: the three stories on each (2026-11-29). Light: numpy and small mixed models on a few MB made on the VACC.

Every event of the pool was read once with contacts 42 and 43 made again (b4_job.sbatch); each border only decides which events
are DS. Per border, on its DS (DS inside the border, and DS the halo captured):
  Story 1  the DS sink reaching the outer molecular layer: per event, where its sink ends past the main sink on the folded blade
           axis v and whether it still runs at v 1.4 (spill_stats.reach, as ev_spill.py / the story menu); the layers are set
           ONCE per recording on the Direct PTEN border's DS and held for all four borders, so a border changes which events
           count, never where the layers are.
  Story 2  30-60 Hz power after over before each DS (log2, 50-150 ms after over 150-50 ms before, whole shank; ev_around.py),
           with 15-30 and 100-250 Hz beside it.
  Story 3  DS half-width (Root Canal, read again with the contact fix).
Spike level (the main test, the user's call): every DS with its mouse as a random effect (evstats.mixed_number; half-width on the
log). Mouse level (a bonus): Spearman with gene dose over the nine tested mice, exact P over all 1,260 relabelings.

  python b4_stories.py <folder with borders4.json, csd_all.npz, evar_all.npz>      -> prints, and writes b4_results.json there
"""
import json
import os
import sys
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "story"))
sys.path.insert(0, os.path.join(HERE, "..", "battery"))
import dsdata  # noqa: E402
import evstats as ES  # noqa: E402
import perm  # noqa: E402
import spill_stats as SS  # noqa: E402

SRC = sys.argv[1]
B = json.load(open(os.path.join(SRC, "borders4.json")))
Z = np.load(os.path.join(SRC, "csd_all.npz"))
EV = np.load(os.path.join(SRC, "evar_all.npz"))
E = B["events"]
LABS = np.array(E["lab"])
T = np.array(E["t"], float)
HW = np.array(E["hw"], float)
TESTED = ES.TESTED
GENO = ES.GENO
DOSEV = np.array([ES.DOSE[GENO[l]] for l in TESTED], float)
VG = np.linspace(-0.6, 2.4, 61)
I14 = int(np.argmin(np.abs(VG - 1.4)))
DSC = ("ds", "halo_ds")
ORDER = ["1_direct_pten", "2_curated", "3_tight", "4_optimized"]


def match(tp, to, tol=0.005):
    """For each time in tp, the index of the nearest time in to (within tol s), else -1."""
    if to.size == 0:
        return np.full(tp.size, -1)
    o = np.argsort(to)
    ts = to[o]
    j = np.clip(np.searchsorted(ts, tp), 1, max(1, ts.size - 1))
    j0 = np.clip(j - 1, 0, ts.size - 1)
    j1 = np.clip(j, 0, ts.size - 1)
    jj = np.where(np.abs(ts[j0] - tp) <= np.abs(ts[j1] - tp), j0, j1)
    return np.where(np.abs(ts[jj] - tp) <= tol, o[jj], -1)


# ------------------------------------------------------------------ per-event measures, aligned to the pool's events
IDX_CSD = np.full(T.size, -1)
IDX_EV = np.full(T.size, -1)
for l in sorted(set(LABS)):
    m = LABS == l
    if l + "|t" in Z.files:
        IDX_CSD[m] = match(T[m], Z[l + "|t"])
    if l + "|t" in EV.files:
        IDX_EV[m] = match(T[m], EV[l + "|t"])
print("matched: CSD %d of %d, before/after %d of %d" % ((IDX_CSD >= 0).sum(), T.size, (IDX_EV >= 0).sum(), T.size))


def band_vals(name):
    out = np.full(T.size, np.nan)
    for l in sorted(set(LABS)):
        k = "%s|%s" % (l, name)
        if k not in EV.files:
            continue
        m = (LABS == l) & (IDX_EV >= 0)
        out[m] = EV[k][IDX_EV[m]]
    return out


G30, B15, RIP = band_vals("g30_near"), band_vals("b15_near"), band_vals("rip_near")

# the layers, once per recording, on the Direct PTEN border's DS
DS1 = np.isin(np.array(B["borders"]["1_direct_pten"]["cls"]), DSC)
REACH = np.full(T.size, np.nan)
AT14 = np.full(T.size, np.nan)
LAYERS = {}
for l in sorted(set(LABS)):
    if l + "|csd_peak" not in Z.files:
        continue
    X = np.asarray(Z[l + "|csd_peak"], float)
    bad = Z[l + "|bad_rows"].tolist()
    cut = int(Z[l + "|cut"][0])
    ns = types.SimpleNamespace(band=tuple(int(x) for x in Z[l + "|band"]), hump_cut_row=None if cut < 0 else cut)
    rows_ds = IDX_CSD[(LABS == l) & DS1 & (IDX_CSD >= 0)]
    mean = dsdata.fill_bad(np.nanmean(X[rows_ds], axis=0), bad)
    k = dsdata.Rec._landmarks(ns, mean)
    if k is None:
        print(l, "no layers (%d DS)" % rows_ds.size)
        continue
    LAYERS[l] = {kk: float(k[kk]) for kk in ("U", "GU", "GL", "L")}
    rows = np.arange(X.shape[1])
    prof = {}
    for blade, src, snk, ref in (("upper", k["GU"], k["U"], -float(mean[k["rowU"]])), ("lower", k["GL"], k["L"], -float(mean[k["rowL"]]))):
        v = (rows - src) / (snk - src)
        o = np.argsort(v)
        P = np.full((X.shape[0], VG.size), np.nan)
        for i in range(X.shape[0]):
            y = X[i, o]
            ok = np.isfinite(y)
            if ok.sum() > 5:
                P[i] = np.interp(VG, v[o][ok], y[ok] / max(ref, 1e-12), left=np.nan, right=np.nan)
        prof[blade] = P
    ru, rl = SS.reach(prof["upper"], VG), SS.reach(prof["lower"], VG)
    with np.errstate(all="ignore"):
        both = np.nanmean(np.vstack([ru, rl]), axis=0)
        at14 = np.nanmean(np.vstack([prof["upper"][:, I14], prof["lower"][:, I14]]), axis=0)
    m = (LABS == l) & (IDX_CSD >= 0)
    REACH[m] = both[IDX_CSD[m]]
    AT14[m] = at14[IDX_CSD[m]]


# ------------------------------------------------------------------ the tests
def mouse_level(per_event, mask, how="median"):
    vals = {}
    for l in TESTED:
        v = per_event[mask & (LABS == l)]
        v = v[np.isfinite(v)]
        vals[l] = (np.nan if not v.size else float(np.median(v)) if how == "median" else float(np.mean(v < 0)))
    x = np.array([vals[l] for l in TESTED])
    if not np.isfinite(x).all():
        return vals, np.nan, np.nan
    r, p = perm.dose_rho(DOSEV, x)
    return vals, r, p


def spike_level(per_event, mask, log=False):
    per = {}
    for l in TESTED:
        v = per_event[mask & (LABS == l)]
        v = v[np.isfinite(v)]
        if log:
            v = np.log(v[v > 0])
        per[l] = v
    return ES.mixed_number(ES.frame(per))


def gsum(vals):
    return " ".join("%s %s" % (g, ",".join("%.2f" % vals[l] for l in TESTED if GENO[l] == g)) for g in ("WT", "Het", "Hom"))


RES = {"layers": LAYERS, "borders": {}}
for key in ORDER:
    b = B["borders"][key]
    cls = np.array(b["cls"])
    ds = np.isin(cls, DSC)
    t = b["tally"]["geno"]
    out = {"name": b["name"], "n_drawn_from": len(b["drawn_from"]),
           "n_ds": {g: int((ds & np.isin(LABS, [l for l in GENO if GENO[l] == g])).sum()) for g in ("WT", "Het", "Hom")},
           "classes": {g: {k: round(100 * t[g][k + "_share"], 2) for k in ("bt", "ied", "ds", "outside")} for g in t}}
    if b.get("tally_without_drawn"):
        tw = b["tally_without_drawn"]["geno"]
        out["classes_without_drawn"] = {g: {k: round(100 * tw[g][k + "_share"], 2) for k in ("bt", "ied")} for g in tw}
    share, r1, p1 = mouse_level(AT14, ds, how="share")
    out["s1"] = {"share": share, "rho": r1, "p": p1, "mixed_reach": spike_level(REACH, ds),
                 "gee_at14": ES.gee_binary(ES.frame({l: (AT14[ds & (LABS == l)] < 0).astype(float)[np.isfinite(AT14[ds & (LABS == l)])]
                                                     for l in TESTED}))}
    for nm, arr in (("s2", G30), ("s2_b15", B15), ("s2_rip", RIP)):
        med, r2, p2 = mouse_level(arr, ds)
        out[nm] = {"median": med, "rho": r2, "p": p2, "mixed": spike_level(arr, ds)}
    med3, r3, p3 = mouse_level(HW, ds)
    out["s3"] = {"median": med3, "rho": r3, "p": p3, "mixed": spike_level(HW, ds, log=True)}
    RES["borders"][key] = out
    pf = ES.pf
    print("\n=== %s (drawn from %d IEDs); DS: WT %d, Het %d, Hom %d" % (b["name"], len(b["drawn_from"]), out["n_ds"]["WT"],
                                                                     out["n_ds"]["Het"], out["n_ds"]["Hom"]))
    print("    classes %% (BT / IED): %s" % "  ".join("%s %.1f / %.1f" % (g, out["classes"][g]["bt"], out["classes"][g]["ied"])
                                                    for g in ("WT", "Het", "Hom")))
    if "classes_without_drawn" in out:
        print("    without the drawn IEDs:  %s" % "  ".join("%s %.1f / %.1f" % (g, out["classes_without_drawn"][g]["bt"],
                                                                              out["classes_without_drawn"][g]["ied"])
                                                         for g in ("WT", "Het", "Hom")))
    s = out["s1"]
    print("  S1 outer layer: share at v 1.4 %s | mouse rho %+.2f P %s | spike (reach) WT-Het %s WT-Hom %s Het-Hom %s dose %s | "
          "spike (yes/no at 1.4, GEE) WT-Hom %s dose %s" % (gsum(s["share"]), s["rho"], pf(s["p"]), pf(s["mixed_reach"].get("WT_Het")),
                                                          pf(s["mixed_reach"].get("WT_Hom")), pf(s["mixed_reach"].get("Het_Hom")),
                                                          pf(s["mixed_reach"].get("dose")), pf(s["gee_at14"].get("WT_Hom")),
                                                          pf(s["gee_at14"].get("dose"))))
    for nm, lab in (("s2", "S2 30-60 Hz"), ("s2_b15", "   15-30 Hz"), ("s2_rip", "   100-250 Hz")):
        s = out[nm]
        print("  %s: medians %s | mouse rho %+.2f P %s | spike WT-Het %s WT-Hom %s Het-Hom %s dose %s (%s)" % (
            lab, gsum(s["median"]), s["rho"], pf(s["p"]), pf(s["mixed"].get("WT_Het")), pf(s["mixed"].get("WT_Hom")),
            pf(s["mixed"].get("Het_Hom")), pf(s["mixed"].get("dose")), s["mixed"].get("model")))
    s = out["s3"]
    print("  S3 half-width: medians %s | mouse rho %+.2f P %s | spike (log) WT-Het %s WT-Hom %s Het-Hom %s dose %s" % (
        gsum(s["median"]), s["rho"], pf(s["p"]), pf(s["mixed"].get("WT_Het")), pf(s["mixed"].get("WT_Hom")),
        pf(s["mixed"].get("Het_Hom")), pf(s["mixed"].get("dose"))))

# the nature of the IEDs border 4 was drawn from, against the ones it left (and every hand-sorted IED's own sink and answer)
pick = np.array(B["ied87"], int)
kept = np.array(B["borders"]["4_optimized"]["drawn_from"], int)
left = np.array(sorted(set(pick.tolist()) - set(kept.tolist())), int)
nat = {}
for nm, idx in (("kept", kept), ("left", left), ("all87", pick), ("tight30", np.array(B["borders"]["3_tight"]["drawn_from"], int))):
    if not idx.size:
        continue
    nat[nm] = {"n": int(idx.size), "reach_med": float(np.nanmedian(REACH[idx])), "at14_share": float(np.nanmean(AT14[idx] < 0)),
               "g30_med": float(np.nanmedian(G30[idx])), "hw_med": float(np.nanmedian(HW[idx])),
               "amp_med": float(np.nanmedian(np.array(E["amp"], float)[idx])), "hf_med": float(np.nanmedian(np.array(E["hf"], float)[idx])),
               "wt_dist_med": float(np.nanmedian(np.array(E["wt_dist"], float)[idx])),
               "mice": {l: int((LABS[idx] == l).sum()) for l in ("m1603", "m306", "m1604")},
               "pten_class": {c: int((np.array(B["borders"]["1_direct_pten"]["cls"])[idx] == c).sum())
                              for c in set(np.array(B["borders"]["1_direct_pten"]["cls"])[idx].tolist())}}
    print("IEDs %-8s %s" % (nm, json.dumps(nat[nm])))
wt_ds = DS1 & np.isin(LABS, ["m1619", "m526", "m531"])
nat["wt_ds"] = {"reach_med": float(np.nanmedian(REACH[wt_ds])), "g30_med": float(np.nanmedian(G30[wt_ds])),
                "hw_med": float(np.nanmedian(HW[wt_ds])), "amp_med": float(np.nanmedian(np.array(E["amp"], float)[wt_ds])),
                "hf_med": float(np.nanmedian(np.array(E["hf"], float)[wt_ds]))}
print("WT DS (Direct PTEN)", json.dumps(nat["wt_ds"]))
RES["nature"] = nat
RES["nature_border"] = B.get("nature")


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.integer):
        return int(o)
    return o


json.dump(clean(RES), open(os.path.join(SRC, "b4_results.json"), "w"), indent=1)
print("wrote", os.path.join(SRC, "b4_results.json"))
