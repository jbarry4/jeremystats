"""KCNT1 10-mouse menu, the numbers. One value per mouse for every measure the menu shows, and its tests (kstats.py):
Jeremy's eight questions (as in the preliminary menu), what separates WT, Het and Hom in the frozen battery, DS2
specificity against the active-avoidance results, the hilus (the granule-layer source and where the sink of each event
class sits), and the DS / BT / IED-class ladder.

Run in the menus folder on the VACC after the battery (k5) and the menu data (k4):
  KBAT=<battery> KAA=<aa_per_mouse.csv> python kcompute2.py
Reads: jeremy_battery*.pkl, jeremy_freq*.pkl (j1 / j2), rc_events.pkl (m0_data), reads/<lab>.npz (m2_extract),
battery data/meta.json, merged*/measures.pkl, tests.pkl and omnibus.json. Writes kres2.pkl and tables/*.csv.
"""
import json
import os
import pickle
import sys
import warnings

import numpy as np
import pandas as pd
from scipy import stats as st

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
BAT = os.environ.get("KBAT", os.path.join(HERE, "..", "battery"))
sys.path.insert(0, BAT)
import kmice  # noqa: E402
import kstats as K  # noqa: E402

META = {m["lab"]: m for m in json.load(open(os.path.join(BAT, "data", "meta.json")))}
LABS = [l for l in kmice.LABS]
GENO, DOSE, SEX = dict(kmice.GENO), dict(kmice.DOSE), dict(kmice.SEX)
FBANDS = ["notch", "5-100", "1-100", "1-300", "5-300", "5-50", "10-40"]
LAYKEYS = [("upper", "MML"), ("upper", "OML"), ("lower", "MML"), ("lower", "OML")]
R = {"labs": LABS, "geno": GENO, "dose": DOSE, "sex": SEX, "meta": META, "m": {}, "t": {}}


def put(key, values, words, unit="", sec="", lower_is=""):
    v = {l: float(values.get(l, np.nan)) if values.get(l) is not None else np.nan for l in LABS}
    R["m"][key] = {"values": v, "words": words, "unit": unit, "sec": sec}
    R["t"][key] = K.run(v, GENO, DOSE, SEX)


def load(name):
    p = os.path.join(HERE, name)
    return pickle.load(open(p, "rb")) if os.path.exists(p) else None


# ================================================================= Root Canal classes, rates and features per mouse
rc = pd.read_pickle(os.path.join(HERE, "rc_events.pkl"))
KIND = {"ds": "DS", "halo_ds": "DS", "both": "BT", "halo_amb": "BT", "pspike": "IED", "halo_pspike": "IED", "neither": "outside"}
rc["kind"] = rc["cls"].map(KIND).fillna("outside")
cnt = {}
for wf in ("halo", "strict"):
    h = rc[rc.wf == wf]
    for l in LABS:
        k = h[h.lab == l]["kind"].value_counts().to_dict()
        cnt[(wf, l)] = {c: int(k.get(c, 0)) for c in ("DS", "BT", "IED", "outside")}
R["counts"] = cnt
dur = {l: META[l]["dur_min"] for l in LABS}
R["dur"] = dur
put("bt_rate", {l: cnt[("halo", l)]["BT"] / dur[l] for l in LABS}, "BTs per minute (Halo workflow)", "/min", "ladder")
put("ied_rate", {l: cnt[("halo", l)]["IED"] / dur[l] for l in LABS}, "IED-class events per minute (Halo workflow)", "/min", "ladder")
put("ds_rate", {l: cnt[("halo", l)]["DS"] / dur[l] for l in LABS}, "Dentate spikes per minute (Halo set)", "/min", "ladder")
put("bt_share", {l: cnt[("halo", l)]["BT"] / max(1, sum(cnt[("halo", l)].values())) for l in LABS},
    "BTs as a share of every Lock event (Halo workflow)", "share", "ladder")
put("nonds_share", {l: (cnt[("halo", l)]["BT"] + cnt[("halo", l)]["IED"] + cnt[("halo", l)]["outside"]) / max(1, sum(cnt[("halo", l)].values()))
                    for l in LABS}, "Share of Lock events that are not DS (BT, IED class or outside both)", "share", "ladder")
put("strict_outside_share", {l: cnt[("strict", l)]["outside"] / max(1, sum(cnt[("strict", l)].values())) for l in LABS},
    "Share of Lock events outside the strict DS border (Strict workflow)", "share", "ladder")
feat = {}
for l in LABS:
    h = rc[(rc.wf == "halo") & (rc.lab == l)]
    feat[l] = {c: {f: float(np.nanmedian(h[h.kind == c][f])) if (h.kind == c).sum() else np.nan for f in ("amp", "hf", "hw")}
               for c in ("DS", "BT", "IED", "outside")}
    feat[l]["n"] = {c: int((h.kind == c).sum()) for c in ("DS", "BT", "IED", "outside")}
R["rc_feat"] = feat
put("rc_hf_ds", {l: feat[l]["DS"]["hf"] for l in LABS}, "DS fast power (Root Canal, 240 to 420 Hz), median", "dB", "pv")
put("rc_amp_ds", {l: feat[l]["DS"]["amp"] for l in LABS}, "DS amplitude (Root Canal), median", "uV", "q1")
put("rc_hw_ds", {l: feat[l]["DS"]["hw"] for l in LABS}, "DS half-width (Root Canal), median", "ms", "sst")
# BT against the same mouse's DS on the three Root Canal numbers (mice with 5 BTs or more)
for f, w in (("amp", "amplitude"), ("hf", "fast power"), ("hw", "half-width")):
    put("bt_minus_ds_" + f, {l: (feat[l]["BT"][f] - feat[l]["DS"][f]) if feat[l]["n"]["BT"] >= 5 else np.nan for l in LABS},
        "BT minus the same mouse's DS, %s (mice with 5 BTs or more)" % w, "", "ladder")
_h = rc[rc.wf == "halo"]
R["rc_events_small"] = {c: _h[c].to_numpy() if c in ("amp", "hf", "hw") else _h[c].astype(str).to_numpy() for c in ("lab", "kind", "amp", "hf", "hw", "cls")}   # plain arrays: pandas versions differ between the VACC and the desk

# ================================================================= Jeremy's questions 1 to 5 and 7 (j1 / j2)
B = {"old": load("jeremy_battery.pkl"), "tight": load("jeremy_battery_tight.pkl")}
FQ = {"old": load("jeremy_freq.pkl"), "tight": load("jeremy_freq_tight.pkl")}
# KCNT1 IED-border run, 2026-11-28 (user: the tight layer rule only): j1 / j2 run under the tight rule alone, so the
# layer-free measures (q1, q2) come from the tight run (j1 changes only the MML / OML contacts between the two rules).
BASE = "tight" if B["tight"] is not None else "old"
FREQS = next(iter(FQ[BASE]["mice"].values()))["freqs"]


def fast_metrics(db, lo=100, hi=500, glo=250):
    fr = FREQS
    m = (fr >= lo) & (fr <= hi)
    ex = np.clip(10 ** (np.asarray(db, float)[m] / 10.0) - 1, 0, None)
    cen = float((ex * fr[m]).sum() / ex.sum()) if ex.sum() > 0 else np.nan
    g = (fr >= glo) & (fr <= hi)
    return cen, float(np.mean(np.asarray(db, float)[g]))


def es_fit(ev, ref, sel=None):
    x = np.log2(ev["sink"] / ref)
    yv = ev["hf"]
    ok = np.isfinite(x) & np.isfinite(yv) & (ev["sink"] > 0)
    if sel is not None:
        ok &= sel
    if ok.sum() < 8:
        return np.nan, np.nan
    sl, ic, _a, _b = st.theilslopes(yv[ok], x[ok])
    return float(ic), float(sl)


for rule in ("old", "tight"):
    b = B[rule]
    if b is None:
        continue
    for es in b["per"]:
        P, ref = b["per"][es], b["ref"][es]
        tag = "%s|%s" % (rule, es)
        for key, (blade, lay) in zip(("uMML", "uOML", "lMML", "lOML"), LAYKEYS):
            put("q3|%s|%s" % (tag, key), {l: P[l]["all"]["layers"][(blade, lay)] / ref for l in P if l in LABS},
                "%s blade %s sink (WT average deepest sink = 1)" % (blade.capitalize(), lay), "", "q3")
        if rule == BASE:
            put("q1|sink|%s" % es, {l: P[l]["all"]["sink"] / ref for l in P if l in LABS}, "DS sink at its peak (WT average = 1)", "", "q1")
            put("q1|slope|%s" % es, {l: P[l]["all"]["slope"] / ref for l in P if l in LABS}, "10-90% rise slope of the sink (WT = 1)", "", "q1")
            put("q1|rise|%s" % es, {l: P[l]["all"]["rise"] for l in P if l in LABS}, "10-90% rise time of the sink", "ms", "q1")
            put("q1|decay|%s" % es, {l: P[l]["all"]["decay"] for l in P if l in LABS}, "90-10% decay time of the sink", "ms", "sst")
b = B[BASE]
ref = b["ref"]["v6"]
EV = b["events_v6"]
put("q1|out", {l: es_fit(EV[l], ref)[0] for l in LABS if l in EV}, "Fast power for a standard sink (the WT-average sink)", "dB", "pv")
put("q1|gain", {l: es_fit(EV[l], ref)[1] for l in LABS if l in EV}, "Fast power gained per doubling of the sink", "dB", "pv")
for k in (1, 2):
    put("q1|out_ds%d" % k, {l: es_fit(EV[l], ref, EV[l]["types"] == k)[0] for l in LABS if l in EV},
        "DS%d fast power for a standard sink" % k, "dB", "pv")
    put("q1|sink_ds%d" % k, {l: b["per"]["v6"][l]["ds%d" % k]["sink"] / ref for l in LABS if l in b["per"]["v6"] and "ds%d" % k in b["per"]["v6"][l]},
        "DS%d sink (WT average DS = 1)" % k, "", "q2")
P6 = b["per"]["v6"]
have = [l for l in LABS if l in P6]
put("q2|si", {l: P6[l]["si"] for l in have}, "Separation index of DS1 and DS2 (the winner classifier)", "", "ds2")
put("q2|ds2_share", {l: P6[l]["n2"] / max(1, P6[l]["n1"] + P6[l]["n2"]) for l in have}, "DS2 share of typed DS", "share", "ds2")
put("q2|ds1_rate", {l: P6[l]["n1"] / P6[l]["dur_min"] for l in have}, "DS1 per minute", "/min", "q2")
put("q2|ds2_rate", {l: P6[l]["n2"] / P6[l]["dur_min"] for l in have}, "DS2 per minute", "/min", "q2")
R["types"] = {l: {"n1": P6[l]["n1"], "n2": P6[l]["n2"], "n": P6[l]["n"], "si": P6[l]["si"], "winner": P6[l]["winner"],
                  "both": bool(min(P6[l]["n1"], P6[l]["n2"]) >= max(5, 0.05 * P6[l]["n"]))} for l in have}
for k in (1, 2):
    put("q2|rise_ds%d" % k, {l: P6[l]["ds%d" % k]["rise"] for l in have if "ds%d" % k in P6[l]}, "DS%d sink rise time (own sink)" % k, "ms", "q2")

for rule in ("old", "tight"):
    fq = FQ[rule]
    if fq is None:
        continue
    for band in FBANDS:
        for blade, lay in LAYKEYS:
            kk = "%s%s" % (blade[0], lay)
            for cls in ("DS", "TZ"):
                vals_dom, vals_cen, vals_gain, vals_sink = {}, {}, {}, {}
                for l in LABS:
                    br = fq["mice"].get(l, {}).get("bands", {}).get(band, {})
                    w = br.get("whole", {}).get((cls, blade, lay, "csd"))
                    if w is not None:
                        vals_dom[l] = w[0]
                    s = br.get("fast_spec", {}).get((cls, blade, lay, "csd"))
                    if s is not None:
                        hi = 500 if band == "notch" else 300
                        lo, glo = (100, 250) if hi == 500 else (100, 200)
                        c, g = fast_metrics(s, lo, hi, glo)
                        vals_cen[l], vals_gain[l] = c, g
                    sk = br.get("sink", {}).get((cls, blade, lay))
                    if sk is not None:
                        vals_sink[l] = sk
                tag = "%s|%s|%s|%s" % (rule, band, cls, kk)
                put("q4|dom|" + tag, vals_dom, "%s dominant frequency, %s blade %s" % (cls, blade, lay), "Hz", "q4")
                put("q4|cen|" + tag, vals_cen, "%s fast-power center, %s blade %s" % (cls, blade, lay), "Hz", "q4")
                put("q4|gain|" + tag, vals_gain, "%s fast-power gain, %s blade %s" % (cls, blade, lay), "dB", "q4")
                put("q4|sink|" + tag, vals_sink, "%s sink, %s blade %s (2 kHz read)" % (cls, blade, lay), "", "q4")
fq = FQ["tight"] or FQ["old"]
R["n_classes"] = {l: fq["mice"][l]["n"] for l in fq["mice"]}
q7 = {}
for band in FBANDS:
    for blade, lay in LAYKEYS:
        kk = "%s%s" % (blade[0], lay)
        rows = []
        for l in LABS:
            br = fq["mice"].get(l, {}).get("bands", {}).get(band, {})
            row = {"lab": l, "n_bt": fq["mice"].get(l, {}).get("n", {}).get("TZ", 0)}
            for cls in ("DS", "TZ"):
                sk = br.get("sink", {}).get((cls, blade, lay))
                s = br.get("fast_spec", {}).get((cls, blade, lay, "csd"))
                row["sink_" + cls] = sk if sk is not None else np.nan
                if s is not None:
                    hi = 500 if band == "notch" else 300
                    row["gain_" + cls] = fast_metrics(s, 100, hi, 250 if hi == 500 else 200)[1]
                else:
                    row["gain_" + cls] = np.nan
            rows.append(row)
        q7[(band, kk)] = rows
R["q7"] = q7
R["ref"] = {"v6": ref}
R["freqs"] = FREQS

# ================================================================= the frozen battery: what separates the genotypes
CONTRASTS = ["dose_all", "WT_vs_Het", "WT_vs_Hom", "Het_vs_Hom", "WT_vs_mutant", "trend_WT_Het_Hom", "dose_female"]
BT = {}
for tag, folder in (("main", "merged"), ("filters", "merged_filters"), ("around", "merged_around"), ("fix43", "merged_fix43")):
    p = os.path.join(BAT, folder)
    if not os.path.isfile(os.path.join(p, "tests.pkl")):
        continue
    M = pd.read_pickle(os.path.join(p, "measures.pkl"))
    T = pd.read_pickle(os.path.join(p, "tests.pkl"))
    T["p_min"] = T[["p", "p_alt", "p_alt2"]].min(axis=1, skipna=True)
    T["p_min_test"] = np.where(T["p_min"] == T["p"], T["test"], np.where(T["p_min"] == T["p_alt"], T["alt_kind"], T["alt2_kind"]))
    om = json.load(open(os.path.join(p, "omnibus.json"))) if os.path.isfile(os.path.join(p, "omnibus.json")) else {}
    BT[tag] = {"M": M, "T": T, "omnibus": om}
    print(tag, M.shape, T.shape, flush=True)
R["battery"] = {}
for tag, d in BT.items():
    T = d["T"]
    top = {}
    for c in CONTRASTS:
        tc = T[(T.contrast == c) & np.isfinite(T.p_min)].sort_values(["p_min"])
        top[c] = tc.head(60)[["id", "family", "name", "event_set", "classifier", "variant", "desc", "unit", "effect", "effect_kind",
                               "p_min", "p_min_test", "n_a", "n_b", "est_a", "est_b", "same_sign_other_set", "p_other_set"]].to_dict("records")
    fam = T.groupby(["contrast", "family"]).apply(lambda g: pd.Series({"n": len(g), "p05": int((g.p_min < 0.05).sum())})).reset_index()
    R["battery"][tag] = {"top": top, "omnibus": d["omnibus"], "families": fam.to_dict("records"),
                         "n_measures": int(d["M"].shape[0]), "n_tests": int(T.shape[0])}
MAIN = BT["main"]["M"]


MFIX = BT["fix43"]["M"] if "fix43" in BT else None


def bat(name, variant="all", es="v6", classifier=None, M=None):
    """One battery measure's per-mouse values (dict) or None (M: another battery table, e.g. the contact 43 check)."""
    M = MAIN if M is None else M
    q = M[(M.name == name) & (M.variant == variant) & (M.event_set == es)]
    if classifier is not None:
        q = q[q.classifier == classifier]
    if q.empty:
        return None
    row = q.iloc[0]
    return {l: float(row[l]) if l in row.index else np.nan for l in LABS}


R["battery_names"] = sorted(set(MAIN.name))
R["battery_values"] = {row["id"]: {l: float(row[l]) for l in LABS if l in row.index} for _, row in MAIN.iterrows()}
R["battery_desc"] = {row["id"]: {"desc": row["desc"], "unit": row["unit"], "family": row["family"], "variant": row["variant"],
                                 "event_set": row["event_set"]} for _, row in MAIN.iterrows()}

# ================================================================= DS2 specificity
spec = {}
for key, name, variant, words, better in (
        ("ds2_width", "sink_width_um_median", "ds2x", "DS2 sink spread in depth within a blade (weighted SD)", "low"),
        ("ds2_outer", "outer_share_median", "ds2x", "Share of the DS2 sink beyond v 1.3 (spilling toward the outer layer)", "low"),
        ("ds2_cen", "cen_um_median", "ds2x", "DS2 sink centroid relative to the main-sink row (+ = farther out)", ""),
        ("ds1_width", "sink_width_um_median", "ds1x", "DS1 sink spread in depth within a blade", "low"),
        ("ds1_outer", "outer_share_median", "ds1x", "Share of the DS1 sink beyond v 1.3", ""),
        ("all_width", "sink_width_um_median", "all", "Sink spread in depth within a blade, every DS", "low"),
        ("all_outer", "outer_share_median", "all", "Share of the sink beyond v 1.3, every DS", "low")):
    v = bat(name, variant) or bat(name.replace("_median", ""), variant)
    if v is None and variant.endswith("x"):
        v = bat(name, variant[:-1])
    if v is not None:
        put("spec|" + key, v, words, "um" if "width" in key or "cen" in key else "share", "ds2")
        spec[key] = better
    if MFIX is not None:
        vf = bat(name, variant, M=MFIX) or (bat(name, variant[:-1], M=MFIX) if variant.endswith("x") else None)
        if vf is not None:
            put("spec|" + key + "|fix43", vf, words + " (contact 43 at its neighbours' gain)", "um" if "width" in key or "cen" in key else "share", "fix43")
R["spec_better"] = spec
# one composite: the mean of the z-scores (across mice) of DS1-DS2 separation, minus DS2 width, minus DS2 outer share
comp = {}
parts = [("q2|si", +1), ("spec|ds2_width", -1), ("spec|ds2_outer", -1)]
Z = []
for key, sign in parts:
    if key not in R["m"]:
        continue
    v = np.array([R["m"][key]["values"][l] for l in LABS], float)
    mu, sd = np.nanmean(v), np.nanstd(v)
    Z.append(sign * (v - mu) / sd if sd > 0 else np.full(v.size, np.nan))
if Z:
    Zm = np.nanmean(np.array(Z), axis=0)
    comp = {l: float(Zm[i]) if np.isfinite(Zm[i]) else np.nan for i, l in enumerate(LABS)}
    put("spec|composite", comp, "DS2 specificity score: mean z of DS1-DS2 separation, a narrow DS2 sink and little DS2 spill outward", "z", "ds2")
    Zf = []
    for key, sign in [("q2|si", +1), ("spec|ds2_width|fix43", -1), ("spec|ds2_outer|fix43", -1)]:
        if key not in R["m"]:
            continue
        v = np.array([R["m"][key]["values"][l] for l in LABS], float)
        mu, sd = np.nanmean(v), np.nanstd(v)
        Zf.append(sign * (v - mu) / sd if sd > 0 else np.full(v.size, np.nan))
    if len(Zf) == 3:
        Zm = np.nanmean(np.array(Zf), axis=0)
        put("spec|composite|fix43", {l: float(Zm[i]) if np.isfinite(Zm[i]) else np.nan for i, l in enumerate(LABS)},
            "DS2 specificity score, contact 43 at its neighbours' gain", "z", "fix43")

# ================================================================= behavior (active avoidance)
AA = os.environ.get("KAA", os.path.join(HERE, "aa_per_mouse.csv"))
R["aa"] = None
if os.path.isfile(AA):
    aa = pd.read_csv(AA)
    aa["lab"] = "m" + aa["mouse"].astype(str)
    R["aa"] = aa.to_dict("records")
    AAM = {"shocks|d2_minus_d1": "Shocks, day 2 minus day 1 (lower = learned more)",
           "shocks|overnight": "Shocks, first session of day 2 minus last of day 1 (higher = lost overnight)",
           "shocks|d2": "Shocks per session on day 2",
           "max_avoid_s|d2": "Longest avoidance on day 2 (s)",
           "time_in_zone_pct|d2": "Time in the shock zone on day 2 (%)",
           "entrances|d2_minus_d1": "Entrances, day 2 minus day 1 (lower = learned more)"}
    R["aa_measures"] = AAM
    beh = {}
    for col, words in AAM.items():
        if col not in aa.columns:
            continue
        vals = {r["lab"]: float(r[col]) for r in R["aa"] if r["lab"] in LABS}
        beh[col] = vals
    R["aa_vals"] = beh
    # every electrophysiology measure of the DS2 block against every behavior measure, mice with both
    link = []
    for ek in [k for k in R["m"] if k.startswith("spec|") or k in ("q2|si", "q2|ds2_share", "bt_rate", "bt_share", "q1|out", "rc_hf_ds")]:
        ev = R["m"][ek]["values"]
        for col, vals in beh.items():
            both = [l for l in vals if np.isfinite(vals[l]) and np.isfinite(ev.get(l, np.nan))]
            if len(both) >= 4:
                rho, p = K.spearman_perm([ev[l] for l in both], [vals[l] for l in both])
                link.append({"ephys": ek, "behavior": col, "n": len(both), "rho": rho, "p": p, "mice": both})
    R["aa_link"] = link

# ================================================================= the hilus: where the sink of each class sits (2 kHz reads)
import dsdata  # noqa: E402
recs = {r.lab: r for r in dsdata.load("v6")}
R["landmarks"] = {l: (recs[l].landmarks if l in recs else None) for l in LABS}
try:
    from backend import dspca as DSP  # noqa: E402
except Exception:  # noqa: BLE001
    DSP = None


def csd_of(band, nums, bad, fs):
    """Jarvis's CSD (second difference, Vaknin ends, 3-point Gaussian taper) of events x contacts x time."""
    x = np.asarray(band, float)
    if DSP is not None:
        class _P(object):
            cond, no_vaknin, h_power, f_order, f_sigma = 0.3, False, 1, 3, 1.0
        n_ev, n_ch, n_t = x.shape
        flat = x.transpose(1, 0, 2).reshape(n_ch, n_ev * n_t)
        c = DSP.toothy_csd(flat, 20.0, _P())[1]
        return c.reshape(n_ch, n_ev, n_t).transpose(1, 0, 2)
    d2 = np.zeros_like(x)
    d2[:, 1:-1] = x[:, :-2] - 2 * x[:, 1:-1] + x[:, 2:]
    return -d2


lam = {}
for l in LABS:
    p = os.path.join(HERE, "reads", "%s.npz" % l)
    r = recs.get(l)
    if not os.path.isfile(p) or r is None or r.landmarks is None:
        continue
    z = np.load(p, allow_pickle=True)
    band = z["band"]                       # events x contacts x time, 2 kHz, +-100 ms
    kind = z["kind"].astype(str)
    fs = float(z["fs"])
    t = (np.arange(band.shape[2]) - band.shape[2] // 2) / fs * 1000.0
    nums = [int(n) for n in z["nums"]]
    bad_rows = [nums.index(int(n)) for n in z["bad"] if int(n) in nums] if z["bad"].size else []
    bad_rows += [nums.index(int(c)) for c in os.environ.get("KBAD_CONTACTS", "").split(",") if c.strip() and int(c) in nums and nums.index(int(c)) not in bad_rows]   # the contact 43 check
    xb = band.astype(float).copy()
    good = np.array([i for i in range(xb.shape[1]) if i not in bad_rows])
    for bb in sorted(bad_rows):              # a straight line between the nearest good neighbours, as Jarvis fills them
        below, above = good[good < bb], good[good > bb]
        if below.size and above.size:
            g0, g1 = below[-1], above[0]
            w = (bb - g0) / float(g1 - g0)
            xb[:, bb, :] = (1 - w) * xb[:, g0, :] + w * xb[:, g1, :]
        else:
            xb[:, bb, :] = xb[:, (below[-1] if below.size else above[0]), :]
    C = csd_of(xb, nums, bad_rows, fs)
    pk = C[:, :, np.abs(t) <= 3].mean(axis=2)          # events x rows (the read's contact order)
    if list(nums) != [int(c) for c in r.contacts]:      # put the rows in the battery's order (its landmarks are rows)
        pk = np.stack([pk[:, nums.index(int(c))] if int(c) in nums else np.full(pk.shape[0], np.nan) for c in r.contacts], axis=1)
    k = r.landmarks
    gu, gl = int(round(k["GU"])), int(round(k["GL"]))
    hil = list(range(gu + 1, gl)) if gl - gu >= 2 else [int(round(0.5 * (k["GU"] + k["GL"])))]
    out = {"gu": gu, "gl": gl, "rowU": k["rowU"], "rowL": k["rowL"], "hilus_rows": hil, "classes": {}}
    for c in ("DS", "TZ", "IED", "far"):
        sel = kind == c
        if sel.sum() == 0:
            continue
        P = pk[sel]
        mu = np.nanmean(P, axis=0)
        ref_sink = max(1e-12, -min(mu[k["rowU"]], mu[k["rowL"]]))
        deep = int(np.nanargmin(mu))
        where = "upper molecular" if deep < gu else ("lower molecular" if deep > gl else "hilus or cell layers")
        out["classes"][c] = {"n": int(sel.sum()), "mean": mu.astype(np.float32), "deepest_row": deep, "where": where,
                             "hilus_over_sink": float(np.nanmean(mu[hil]) / ref_sink),
                             "per_event_hilus": (P[:, hil].mean(axis=1) / np.maximum(1e-12, -np.minimum(P[:, k["rowU"]], P[:, k["rowL"]]))).astype(np.float32),
                             "per_event_deep": np.nanargmin(np.where(np.isfinite(P), P, np.inf), axis=1).astype(np.int16)}
    if "DS" in out["classes"]:
        ds = out["classes"]["DS"]["mean"]
        for c in ("TZ", "IED", "far"):
            if c in out["classes"]:
                m2 = out["classes"][c]["mean"]
                lo, hi = max(0, k["rowU"] - 8), min(len(ds) - 1, k["rowL"] + 8)
                out["classes"][c]["r_with_ds"] = float(np.corrcoef(ds[lo:hi + 1], m2[lo:hi + 1])[0, 1])
    lam[l] = out
R["laminar_classes"] = lam
put("hil|ds_hilus", {l: lam[l]["classes"]["DS"]["hilus_over_sink"] for l in lam if "DS" in lam[l]["classes"]},
    "CSD in the hilus at the DS peak over the blades' sink (+ = net source)", "ratio", "hilus")
put("hil|bt_hilus", {l: lam[l]["classes"]["TZ"]["hilus_over_sink"] for l in lam if "TZ" in lam[l]["classes"] and lam[l]["classes"]["TZ"]["n"] >= 5},
    "CSD in the hilus at the BT peak over the blades' sink (mice with 5 BTs or more)", "ratio", "hilus")
put("hil|bt_r_ds", {l: lam[l]["classes"]["TZ"].get("r_with_ds", np.nan) for l in lam if "TZ" in lam[l]["classes"] and lam[l]["classes"]["TZ"]["n"] >= 5},
    "How alike the BT and DS depth profiles are (correlation of the mean CSD at the peak)", "r", "ladder")

# battery measures for the hilus / SST / PV page (whatever the battery has under these names)
HIL = [("net_between_median", "all", "Net CSD between the blades over the sink (+ = net source), every DS", "hilus"),
       ("source_over_sink_median", "all", "Granule-layer source over the blade sink, every DS", "hilus"),
       ("source_amp_median", "all", "Granule-layer source at the DS peak", "hilus"),
       ("lfp_src_median", "all", "LFP at the granule-layer source at the DS peak", "hilus"),
       ("blade_balance_median", "all", "Upper minus lower blade sink over their sum", "hilus"),
       ("outer_share_median", "ds1x", "Share of the DS1 sink beyond v 1.3 (the outer molecular layer, where SST cells' axons end)", "sst"),
       ("sink_fwhm_median", "all", "Sink duration (full width at half maximum)", "sst"),
       ("sink_post_median", "all", "Sink 10 to 30 ms after the peak over the peak (negative = a source follows)", "sst"),
       ("lfp_post_median", "all", "LFP 10 to 30 ms after the peak over the peak", "sst"),
       ("source_fwhm_median", "all", "Duration of the granule-layer source", "pv"),
       ("lat_source_minus_sink_median", "all", "Peak time of the source minus the sink", "pv")]
for name, variant, words, sec in HIL:
    v = bat(name, variant)
    if v is not None:
        put("bat|%s|%s" % (name, variant), v, words, "", sec)
    if MFIX is not None:
        vf = bat(name, variant, M=MFIX)
        if vf is not None:
            put("bat|%s|%s|fix43" % (name, variant), vf, words + " (contact 43 at its neighbours' gain)", "", "fix43")
# before / after (the around battery): local firing (MUA) and gamma after the DS against before, between the blades
if "around" in BT:
    MA = BT["around"]["M"]
    for name, words, sec in (
            ("prepost_MUA_near_u+0.0_+0.5", "Multi-unit power 50 to 150 ms after the DS over before, upper half between the blades", "hilus"),
            ("prepost_MUA_near_u+0.5_+1.0", "Multi-unit power 50 to 150 ms after the DS over before, lower half between the blades", "hilus"),
            ("prepost_MUA_far_u+0.0_+0.5", "Multi-unit power 200 to 500 ms after the DS over before, upper half between the blades", "hilus"),
            ("prepost_60-100_near_u+0.0_+0.5", "60-100 Hz power after the DS over before, upper half between the blades", "pv"),
            ("prepost_30-60_near_u+0.0_+0.5", "30-60 Hz power after the DS over before, upper half between the blades", "pv"),
            ("prepost_4-12_near_u+0.0_+0.5", "Theta (4-12 Hz) power after the DS over before, upper half between the blades", "sst")):
        q = MA[(MA.name == name) & (MA.variant == "all") & (MA.event_set == "v6")]
        if not q.empty:
            row = q.iloc[0]
            put("ba|" + name, {l: float(row[l]) for l in LABS if l in row.index}, words, "log2", sec)

# ================================================================= the CSC 43 check (battery rerun with contact 43 at its neighbours' gain)
if "fix43" in BT:
    MF = BT["fix43"]["M"]
    cmp_ = []
    for _, row in MAIN[MAIN.family == "laminar"].iterrows():
        q = MF[(MF.id == row["id"])]
        if q.empty:
            continue
        a = np.array([row.get(l, np.nan) for l in LABS], float)
        b2 = np.array([q.iloc[0].get(l, np.nan) for l in LABS], float)
        ok = np.isfinite(a) & np.isfinite(b2)
        if ok.sum() >= 5 and np.ptp(a[ok]) > 0 and np.ptp(b2[ok]) > 0:
            cmp_.append({"id": row["id"], "rho": float(st.spearmanr(a[ok], b2[ok]).correlation)})
    R["fix43_agree"] = cmp_
    gp = os.path.join(BAT, "data", "gains_43.json")
    R["fix43_gains"] = json.load(open(gp)) if os.path.isfile(gp) else None
    TT = BT["main"]["T"].merge(BT["fix43"]["T"][["id", "contrast", "p_min", "effect"]], on=["id", "contrast"], suffixes=("", "_fix"))
    R["fix43_tests"] = TT[["id", "family", "name", "variant", "contrast", "p_min", "p_min_fix", "effect", "effect_fix"]].to_dict("records")

with open(os.path.join(HERE, "kres2.pkl"), "wb") as fh:
    pickle.dump(R, fh, protocol=4)

# ================================================================= tables
os.makedirs(os.path.join(HERE, "tables"), exist_ok=True)
rows = []
for key, m in R["m"].items():
    t = R["t"][key]
    r_ = {"measure": key, "section": m["sec"], "words": m["words"], "unit": m["unit"]}
    r_.update({l: m["values"][l] for l in LABS})
    for c in ("dose", "WT_Het", "WT_Hom", "Het_Hom", "WT_mutant", "three", "female"):
        if c in t:
            r_["%s_p" % c] = t[c]["p"]
            r_["%s_test" % c] = t[c].get("test", "Spearman")
            if c == "dose" or c == "female":
                r_["%s_rho" % c] = t[c]["rho"]
            elif c != "three":
                r_["%s_g" % c] = t[c]["g"]
    rows.append(r_)
pd.DataFrame(rows).to_csv(os.path.join(HERE, "tables", "per_mouse_values_and_tests.csv"), index=False)
cr = []
for (wf, l), c in cnt.items():
    cr.append(dict(workflow=wf, mouse=l, genotype=GENO[l], sex=SEX[l], minutes=round(dur[l], 1), **c))
pd.DataFrame(cr).to_csv(os.path.join(HERE, "tables", "root_canal_classes_per_mouse.csv"), index=False)
for tag, d in R["battery"].items():
    allr = []
    for c, lst in d["top"].items():
        for r_ in lst:
            allr.append(dict(contrast=c, **r_))
    pd.DataFrame(allr).to_csv(os.path.join(HERE, "tables", "battery_top60_per_contrast_%s.csv" % tag), index=False)
print("measures", len(rows))
for key in ("q1|sink|v6", "q1|out", "q2|si", "q2|ds2_share", "spec|composite", "bt_rate", "ied_rate", "rc_hf_ds", "hil|ds_hilus"):
    if key in R["t"]:
        t = R["t"][key]
        bk, bp = K.best(t)
        print("%-16s" % key, " ".join("%s=%.3g" % (l, R["m"][key]["values"][l]) for l in LABS), "| best %s P %.3g" % (bk, bp))
