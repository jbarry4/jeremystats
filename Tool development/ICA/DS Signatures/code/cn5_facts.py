"""CNO 5 (12-17). The final report's measures for both sessions of the 13 CNO mice, and every comparison the menu asks
for: WT baseline, WT CNO, PTEN baseline, PTEN CNO, and the subgroups.

  python cn5_facts.py [refit|carry]   -> data/cno_facts.json (and a printed table)

One number per mouse per session, each measured exactly as the final report measures it, on DS2s only:
  up, lo     the upper and lower blade's mean DS2 sink, on the final report's scale (baseline controls' average
             deepest DS2 sink = 1)
  share      the upper blade's share of the sink, per DS2, averaged (balance; placement cancels)
  gain       fast power beyond what the sink predicts, in dB, on the baseline controls' own line and reference
  units      the share of the mouse's dentate Kilosort units recruited by its DS2s (the rate rule, 12-16)
  dist4      how far the mouse's typical DS2 sits from the baseline controls' pattern over balance, size, fast power
             and units together, each axis in baseline-control SDs

Both sessions are measured against the baseline controls, never against their own session's controls, so "after CNO"
and "at baseline" are points on one axis and a change is a change.

Typing: "refit" (the pipeline run again on the CNO recording, the default) or "carry" (the mouse's baseline model
applied to its CNO events). The refit is the default because a mouse's whole DS2 cloud can sit somewhere else in the
second recording - 20 um on average when the probe was never pulled, 52 um when it was - and the refit reads the
shifted cloud as that recording's DS2 population, while the carried model reads part of it as DS1.

Tests (exploratory, uncorrected, exact where a test can be):
  within a group, baseline against CNO: exact paired sign-flip permutation of the differences (all 2^n relabellings)
  between groups, on the change: the exact permutation test of the difference in means (the test the 12-16 three-test
  comparison picked), with Welch and exact Mann-Whitney alongside
  against % knockout: Spearman
A group needs 3 mice for a group test, as the CNO supplement's rule has it; IED- has 2 (m8, m33) and is described, not
tested. In CNO, High KO = IED+ and Low KO = IED-: m1, m3 and m7 have no Locked CNO recording.
"""
import itertools
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats as st

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cn0_common as N  # noqa: E402

D = os.path.join(os.path.dirname(HERE), "data")
PRIMARY = "refit"            # which typing the pages use; see the header and cn3_carry.py
TYPING = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in ("refit", "carry") else PRIMARY
BASE = pd.read_pickle(os.path.join(D, "bat_events.pkl"))
CNO = pd.read_pickle(os.path.join(D, "cno_events.pkl"))
CU = json.load(open(os.path.join(D, "cno_units.json")))
BU = json.load(open(os.path.join(D, "u1_units_audit.json")))
CTL, PTEN, LABS = N.CTL, N.PTEN, N.LABS
IEDN = [l for l in PTEN if N.SUB[l] == "IED-"]
IEDP = [l for l in PTEN if N.SUB[l] == "IED+"]
GROUPS = [("Control", CTL), ("PTEN", PTEN), ("IED-", IEDN), ("IED+", IEDP)]
MIN_DS2 = 5

# ---- the two event tables, in one shape: lab, up_amp, lo_amp, hf, DS2 only
B2 = BASE[(BASE.type == 2) & (BASE.lab.isin(LABS))].copy()
C2 = CNO[(CNO["type_" + TYPING] == 2)].copy()
for T in (B2, C2):
    T.drop(T.index[~((T.up_amp > 0) & (T.lo_amp > 0))], inplace=True)
REF2 = float(np.mean([B2[B2.lab == l].deep_amp.mean() for l in CTL]))      # the final report's common scale
# the baseline controls' own reference point and line, for the fast-power gain (fu2_compass.py's recipe)
RUP = float(np.mean([np.median(np.log2(B2[B2.lab == l].up_amp)) for l in CTL]))
RLO = float(np.mean([np.median(np.log2(B2[B2.lab == l].lo_amp)) for l in CTL]))
RHF = float(np.mean([np.median(B2[(B2.lab == l) & np.isfinite(B2.hf)].hf) for l in CTL]))


def gains(T):
    a = np.log2(T.up_amp) - RUP
    b = np.log2(T.lo_amp) - RLO
    return pd.DataFrame({"lab": T.lab, "s": (a + b) / 2, "h": T.hf - RHF})


from scipy.stats import theilslopes  # noqa: E402

_g = gains(B2)
_xs, _ys = [], []
for l in CTL:
    d = _g[_g.lab == l]
    _xs.append(d.s - d.s.median()); _ys.append(d.h - d.h.median())
SLOPE = float(theilslopes(np.concatenate(_ys), np.concatenate(_xs))[0])    # dB per doubling, within baseline controls


def per_mouse(T, units_of):
    out = {}
    for l in LABS:
        d = T[T.lab == l]
        if len(d) < MIN_DS2:
            out[l] = {k: np.nan for k in ("up", "lo", "share", "gain", "units", "n")}
            out[l]["n"] = len(d)
            continue
        g = gains(d)
        out[l] = dict(n=len(d), up=float(d.up_amp.mean() / REF2), lo=float(d.lo_amp.mean() / REF2),
                      share=float((d.up_amp / (d.up_amp + d.lo_amp)).mean()),
                      gain=float(np.median((g.h - SLOPE * g.s)[np.isfinite(g.h)])) if np.isfinite(d.hf).any() else np.nan,
                      units=units_of(l))
    return out


def base_units(l):
    us = [u for u in BU[l]["units"] if -0.6 <= u["u"] <= 1.6 and u["rate"] > 0.05]
    return float(np.mean([u["cw"] >= 2 * u["cb_sess"] for u in us])) if us else np.nan


V = {"base": per_mouse(B2, base_units),
     "cno": per_mouse(C2, lambda l: CU[l][TYPING] if CU[l][TYPING] is not None else np.nan)}
# ---- the four axes together, each in baseline-control SDs, against the baseline controls' centre
AX = ["balance", "size", "fast", "units"]


def axes_of(v):
    return {"balance": v["share"], "size": (v["up"] + v["lo"]) / 2, "fast": v["gain"], "units": v["units"]}


_bc = {k: np.array([axes_of(V["base"][l])[k] for l in CTL], float) for k in AX}
MU = {k: float(np.nanmean(_bc[k])) for k in AX}
SD = {k: float(np.nanstd(_bc[k], ddof=1)) for k in AX}
for sess in ("base", "cno"):
    for l in LABS:
        z = {k: (axes_of(V[sess][l])[k] - MU[k]) / SD[k] for k in AX}
        V[sess][l]["z"] = z
        V[sess][l]["dist4"] = float(np.sqrt(np.nansum([q ** 2 for q in z.values()])))


# ---------------------------------------------------------------- tests
def perm_exact(a, b, cap=200000):
    """two-sided exact permutation test of the difference in means (every relabelling)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    x = np.r_[a, b]
    n, k = x.size, b.size
    d0 = abs(b.mean() - a.mean())
    tot = x.sum()
    hits = cnt = 0
    for idx in itertools.combinations(range(n), k):
        sb = x[list(idx)].sum()
        hits += abs(sb / k - (tot - sb) / (n - k)) >= d0 - 1e-12
        cnt += 1
        if cnt > cap:
            return float("nan")
    return hits / cnt


def paired_exact(d):
    """two-sided exact sign-flip permutation of paired differences (all 2^n sign patterns)."""
    d = np.asarray([q for q in d if np.isfinite(q)], float)
    n = d.size
    if n < 3:
        return float("nan")
    m0 = abs(d.mean())
    hits = 0
    for signs in itertools.product((1, -1), repeat=n):
        hits += abs((d * np.array(signs)).mean()) >= m0 - 1e-12
    return hits / 2 ** n


def three(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if a.size < 3 or b.size < 3:
        return {"welch": float("nan"), "mw": float("nan"), "perm": float("nan")}
    return dict(welch=float(st.ttest_ind(b, a, equal_var=False).pvalue),
                mw=float(st.mannwhitneyu(b, a, alternative="two-sided", method="exact").pvalue),
                perm=float(perm_exact(a, b)))


MEAS = [("up", "upper-blade sink"), ("lo", "lower-blade sink"), ("share", "upper share (balance)"),
        ("gain", "fast power beyond its sink"), ("units", "units recruited"), ("dist4", "distance, 4 axes")]
res = {"typing": TYPING, "ref2": REF2, "slope_db_per_doubling": SLOPE, "mu": MU, "sd": SD,
       "mice": {l: {"group": "CTL" if l in CTL else "PTEN", "subgroup": N.SUB[l], "ko": N.KO[l],
                    "base": V["base"][l], "cno": V["cno"][l]} for l in LABS},
       "within": {}, "within_sameday": {}, "within_still": {}, "between": {}, "ko": {}}
res["gap_days"] = {l: N.GAP[l] for l in LABS}
# recordings whose DS geometry walks during the session (cn1c_stationary.py): one typical DS2 does not describe them
_st = json.load(open(os.path.join(D, "cno_stationary.json")))
res["stationary"] = _st["mice"]
WALKERS = sorted(set(_st["walkers_cno"]) | set(_st["walkers_base"]))
STILL = [l for l in LABS if l not in WALKERS]
# where the DS2 sinks sit, in um outward from each recording's own granule-layer source: a check on placement, not a
# result. A mouse recorded again days later had its probe pulled and put back, and its sinks can land somewhere else.
_cj = json.load(open(os.path.join(D, "cno_carry.json")))["mice"]
res["sink_position_um"] = {l: dict(gap_days=N.GAP[l], base=_cj[l]["base_mu_ds2"], cno=_cj[l]["cno_mu_ds2"],
                                   shift=[float(c - b) for b, c in zip(_cj[l]["base_mu_ds2"], _cj[l]["cno_mu_ds2"])])
                           for l in LABS if l in _cj and _cj[l]["base_mu_ds2"] and _cj[l]["cno_mu_ds2"]}
for _l, _s in res["sink_position_um"].items():
    _s["move"] = float(np.hypot(*_s["shift"]))
_mv = {l: s["move"] for l, s in res["sink_position_um"].items()}
_g = np.array([N.GAP[l] for l in _mv], float)
_m = np.array(list(_mv.values()), float)
res["move_vs_gap"] = dict(same_day=float(_m[_g == 0].mean()), n_same_day=int((_g == 0).sum()),
                          later_day=float(_m[_g > 0].mean()) if (_g > 0).any() else None,
                          n_later_day=int((_g > 0).sum()),
                          rho=float(st.spearmanr(_g, _m).statistic), p=float(st.spearmanr(_g, _m).pvalue))
SAMEDAY = [l for l in LABS if N.GAP[l] == 0]
for key, name in MEAS:
    res["within"][key] = {}
    res["within_sameday"][key] = {}
    res["within_still"][key] = {}
    for g, mice in GROUPS:
        for sel, where in ((SAMEDAY, "within_sameday"), (STILL, "within_still")):
            d = [V["cno"][l][key] - V["base"][l][key] for l in mice if l in sel]
            fin = [q for q in d if np.isfinite(q)]
            res[where][key][g] = dict(n=len(fin), mean=float(np.mean(fin)) if fin else None, p=paired_exact(d))
    for g, mice in GROUPS:
        d = [V["cno"][l][key] - V["base"][l][key] for l in mice]
        fin = [q for q in d if np.isfinite(q)]
        res["within"][key][g] = dict(n=len(fin), mean=float(np.mean(fin)) if fin else None,
                                     n_up=int(np.sum(np.array(fin) > 0)), p=paired_exact(d),
                                     base=float(np.mean([V["base"][l][key] for l in mice])),
                                     cno=float(np.mean([V["cno"][l][key] for l in mice])))
    ch = {l: V["cno"][l][key] - V["base"][l][key] for l in LABS}
    res["between"][key] = {}
    for g, mice in GROUPS[1:]:
        res["between"][key][g + " vs Control, change"] = three([ch[l] for l in CTL], [ch[l] for l in mice])
        res["between"][key][g + " vs Control, CNO"] = three([V["cno"][l][key] for l in CTL],
                                                            [V["cno"][l][key] for l in mice])
        res["between"][key][g + " vs Control, baseline"] = three([V["base"][l][key] for l in CTL],
                                                                 [V["base"][l][key] for l in mice])
    # what this design could have seen: the control mice's own session-to-session spread, and the PTEN-specific
    # effect that the exact permutation test would catch 4 times in 5 (simulated on normal changes with that spread)
    cch = np.array([V["cno"][l][key] - V["base"][l][key] for l in CTL], float)
    cch = cch[np.isfinite(cch)]
    sd_c = float(np.std(cch, ddof=1))
    rng = np.random.default_rng(0)
    det = None
    for mult in np.arange(0.5, 6.01, 0.25):
        hits = 0
        for _ in range(200):
            a = rng.normal(0, sd_c, len(CTL))
            b = rng.normal(mult * sd_c, sd_c, len(PTEN))
            hits += perm_exact(a, b) < 0.05
        if hits >= 160:
            det = float(mult * sd_c)
            break
    # and the other way round: how many mice per group it would take to catch the effect these mice showed
    eff = float(np.mean([V["cno"][l][key] - V["base"][l][key] for l in PTEN])) - float(np.mean(cch))
    need = None
    if sd_c > 0 and abs(eff) > 1e-9:
        for n in (6, 8, 10, 12, 15, 20, 25, 30, 40, 50, 65, 80, 100, 130, 160, 200):
            hits = 0
            for _ in range(120):
                a = rng.normal(0, sd_c, n)
                b = rng.normal(abs(eff), sd_c, n)
                hits += (float(st.ttest_ind(b, a, equal_var=False).pvalue) < 0.05)
            if hits >= 96:
                need = n
                break
    res.setdefault("detectable", {})[key] = dict(control_change_sd=sd_c, detectable_80=det, effect_vs_control=eff,
                                                 n_per_group_80=need,
                                                 pten_change=float(np.mean([V["cno"][l][key] - V["base"][l][key]
                                                                            for l in PTEN])))
    x = np.array([N.KO[l] for l in LABS], float)
    y = np.array([ch[l] for l in LABS], float)
    m = np.isfinite(y)
    rho, p = st.spearmanr(x[m], y[m])
    res["ko"][key] = dict(rho=float(rho), p=float(p), n=int(m.sum()))
json.dump(res, open(os.path.join(D, "cno_facts_%s.json" % TYPING), "w"), indent=1)
if TYPING == PRIMARY:                                          # the pages read cno_facts.json
    json.dump(res, open(os.path.join(D, "cno_facts.json"), "w"), indent=1)

# ---------------------------------------------------------------- the table
print("typing: %s | scale: baseline controls' deepest DS2 sink = %.2f uA/mm^2 | fast-power line %.2f dB per doubling"
      % (TYPING, REF2, SLOPE))
print("\n%-5s %-5s %5s %-6s %s" % ("lab", "sub", "KO", "DS2s", "  ".join("%-15s" % n for _, n in MEAS)))
for l in LABS:
    b, c = V["base"][l], V["cno"][l]
    cells = []
    for k, _ in MEAS:
        cells.append("%6.2f>%6.2f" % (b[k], c[k]) if np.isfinite(b[k]) and np.isfinite(c[k]) else "%15s" % "-")
    print("%-5s %-5s %4.0f%% %3d>%-4d %s" % (l, N.SUB[l], N.KO[l], b["n"], c["n"], "  ".join(cells)))
print("\nbaseline -> CNO within each group (mean change, mice up, exact paired P):")
for key, name in MEAS:
    print("  %-28s %s" % (name, " | ".join(
        "%s %+.3f %d/%d P %.3f" % (g, res["within"][key][g]["mean"], res["within"][key][g]["n_up"],
                                   res["within"][key][g]["n"], res["within"][key][g]["p"])
        for g, _ in GROUPS if res["within"][key][g]["mean"] is not None)))
print("\nchange against control (exact permutation / Welch / exact Mann-Whitney), and against %% knockout:")
for key, name in MEAS:
    row = res["between"][key]
    bits = []
    for g, _ in GROUPS[1:]:
        t = row[g + " vs Control, change"]
        if np.isfinite(t["perm"]):
            bits.append("%s P %.3f (W %.3f, MW %.3f)" % (g, t["perm"], t["welch"], t["mw"]))
    k = res["ko"][key]
    print("  %-28s %s | KO rho %+.2f P %.3f" % (name, " | ".join(bits), k["rho"], k["p"]))
print("\nmice whose DS geometry holds still in both recordings (%d of %d; %s walk):" % (
    len(STILL), len(LABS), ", ".join(WALKERS) or "none"))
for key, name in MEAS:
    print("  %-28s %s" % (name, " | ".join(
        "%s %+.3f (n %d) P %.3f" % (g, res["within_still"][key][g]["mean"], res["within_still"][key][g]["n"],
                                    res["within_still"][key][g]["p"])
        for g, _ in GROUPS if res["within_still"][key][g]["mean"] is not None)))
print("\nsame-day mice only (%d of %d: the probe was never pulled between the two recordings):" % (len(SAMEDAY), len(LABS)))
for key, name in MEAS:
    print("  %-28s %s" % (name, " | ".join(
        "%s %+.3f (n %d) P %.3f" % (g, res["within_sameday"][key][g]["mean"], res["within_sameday"][key][g]["n"],
                                    res["within_sameday"][key][g]["p"])
        for g, _ in GROUPS if res["within_sameday"][key][g]["mean"] is not None)))
print("\nwhere the DS2 sinks sit (um outward from the granule-layer source), baseline -> CNO:")
for l in LABS:
    s = res["sink_position_um"].get(l)
    if s:
        print("  %-5s gap %d days  upper %4.0f -> %4.0f (%+5.0f)  lower %4.0f -> %4.0f (%+5.0f)  moved %3.0f um" % (
            l, s["gap_days"], s["base"][0], s["cno"][0], s["shift"][0], s["base"][1], s["cno"][1], s["shift"][1],
            s["move"]))
_v = res["move_vs_gap"]
print("  the cloud moves %.0f um when the probe stayed in (n %d) and %s when it was pulled (n %d); rho %+.2f, P %.3f"
      % (_v["same_day"], _v["n_same_day"], "n/a" if _v["later_day"] is None else "%.0f um" % _v["later_day"],
         _v["n_later_day"], _v["rho"], _v["p"]))
print("\nsaved data/cno_facts.json")
