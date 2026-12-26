"""SEPARATION MENU 0 (12-14). Per-mouse numbers on how DS1 and DS2 separate, on top of the battery (bat1), with the
same three lenses (group, either direction, single case).

  python sep0_measures.py   -> data/sep_permouse.csv, data/sep_results.csv

  sep_old / sep_ica / sep_step3   the separation index of the old types, of ICA alone and of step 3 (ICA + Kilosort)
  agree_ica                       share of DSs that ICA alone and step 3 type the same (DS1 / DS2)
  stable / stable_ds1             share of DSs (and of DS1s) that keep their step-3 type in >= 95% of 200 bootstrap refits
  rule_ds1 / rule_ds2             a rule made from the OTHER controls only (each DS's own-frame profile goes to whichever
                                  control average, DS1 or DS2, it matches better): share of this mouse's DS1s it calls
                                  DS1, and of its DS2s it calls DS2
  ds1_match / ds2_match           median cosine of the mouse's DS1s (DS2s) to the other controls' DS1 (DS2) average, own
                                  frame
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats as st

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bat_stats as S  # noqa: E402

D = os.path.join(os.path.dirname(HERE), "data")
EV = pd.read_pickle(os.path.join(D, "bat_events.pkl"))
PS = np.load(os.path.join(D, "bat_psth.npz"))
UC = np.load(os.path.join(D, "bat_ucos.npz"))
E4 = np.load(os.path.join(D, "pipe_ev4_ks_m26+m61_s30.npz"))
S8 = np.load(os.path.join(D, "pipe_sig8.npz"))
SEPS = json.load(open(os.path.join(D, "pipe_seps.json")))
SEPS.update(json.load(open(os.path.join(D, "pipe_seps_PTEN.json"))))
CTL = ["m26", "m61", "m60", "m59", "m22", "m21", "m2"]
PTEN = ["m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"]
LABS = CTL + PTEN
GRID = UC["grid"]


def uprof(lab):
    at0 = PS["at0|" + lab].astype(float)
    u = PS["u|" + lab]
    o = np.argsort(u)
    X = np.array([np.interp(GRID, u[o], a[o], left=np.nan, right=np.nan) for a in at0])
    return X / np.linalg.norm(np.nan_to_num(X), axis=1, keepdims=True)


def cos(X, T):
    ok = ~np.isnan(X) & ~np.isnan(T)[None, :]
    A = np.where(ok, X, 0.0); B = np.where(ok, T[None, :], 0.0)
    return (A * B).sum(1) / np.maximum(np.linalg.norm(A, axis=1) * np.linalg.norm(B, axis=1), 1e-12)


V = {}
for lab in LABS:
    t = EV[EV.lab == lab].type.to_numpy()
    sB = E4["sB|" + lab]
    ti = S8["types|raw|" + lab]
    k = np.isin(t, [1, 2]) & np.isin(ti, [1, 2])
    X = uprof(lab)
    c1, c2 = cos(X, UC["tpl1|" + lab]), cos(X, UC["tpl2|" + lab])
    call = np.where(c1 > c2, 1, 2)
    n1 = (t == 1).sum()
    sp = SEPS[lab]
    f = lambda s: np.nan if s is None else float(s)
    V[lab] = dict(
        sep_old=f(sp[0]), sep_ica=f(sp[2]), sep_step3=f(sp[3]),
        agree_ica=float(np.mean(ti[k] == t[k])),
        stable=float(np.mean(sB >= 0.95)), stable_ds1=float(np.mean(sB[t == 1] >= 0.95)) if n1 >= 3 else np.nan,
        rule_ds1=float(np.mean(call[t == 1] == 1)) if n1 >= 3 else np.nan, rule_ds2=float(np.mean(call[t == 2] == 2)),
        rule_ds1_share=float(np.mean(call == 1)),
        ds1_match=float(np.median(c1[t == 1])) if n1 >= 3 else np.nan, ds2_match=float(np.median(c2[t == 2])),
        n_ds1=int(n1), n_ds2=int((t == 2).sum()), n_ds3=int((t == 3).sum()))
per = pd.DataFrame(V).T
per.index.name = "mouse"
per.to_csv(os.path.join(D, "sep_permouse.csv"))


def either(vals):
    c = np.array([vals[l] for l in CTL if np.isfinite(vals[l])])
    p = np.array([vals[l] for l in PTEN if np.isfinite(vals[l])])
    if c.size < 4 or p.size < 4:
        return dict(p=np.nan)

    def rz(x, ref):
        m = np.median(ref)
        s = 1.4826 * np.median(np.abs(ref - m))
        s = s if s > 0 else np.std(ref, ddof=1)
        return np.abs(x - m) / s if s > 0 else np.full(np.shape(x), np.nan)
    cl = [l for l in CTL if np.isfinite(vals[l])]
    zc = np.array([rz(vals[l], np.array([vals[q] for q in cl if q != l])) for l in cl], float)
    zp = np.asarray(rz(p, c), float)
    ps = {}
    if np.all(np.isfinite(zc)) and np.all(np.isfinite(zp)):
        ps["MW |z|"] = st.mannwhitneyu(zp, zc, alternative="greater").pvalue
        t = st.ttest_ind(zp, zc, equal_var=False)
        ps["Welch |z|"] = t.pvalue / 2 if t.statistic > 0 else 1 - t.pvalue / 2
    if np.var(p, ddof=1) > np.var(c, ddof=1):
        ps["Brown-Forsythe"] = st.levene(p, c, center="median").pvalue / 2
        ps["Fligner"] = st.fligner(p, c).pvalue / 2
    ps = {k_: v for k_, v in ps.items() if np.isfinite(v)}
    return dict(p=float(min(ps.values()))) if ps else dict(p=np.nan)


rows = []
for name in per.columns:
    vals = {l: float(per.loc[l, name]) for l in LABS}
    T = {r["contrast"]: r for r in S.contrasts(vals)}
    c = np.array([vals[l] for l in CTL if np.isfinite(vals[l])])
    row = dict(measure=name, family="separation", words=name, unit="", scale="lin", either_p=either(vals)["p"])
    for cid in ("PTEN_vs_CTL", "IEDneg_vs_CTL", "IEDpos_vs_CTL", "IEDpos_vs_IEDneg", "IED3", "lowKO_vs_CTL", "highKO_vs_CTL",
                "highKO_vs_lowKO", "KO3", "KO_dose_all", "KO_dose_PTEN"):
        row[cid + "_p"] = T.get(cid, {}).get("p", np.nan)
        row[cid + "_effect"] = T.get(cid, {}).get("effect", np.nan)
    for l in PTEN:
        x = vals[l]
        if c.size >= 4 and np.isfinite(x) and c.std(ddof=1) > 0:
            tt = (x - c.mean()) / (c.std(ddof=1) * np.sqrt((c.size + 1) / c.size))
            row["ch_" + l], row["t_" + l] = float(2 * st.t.sf(abs(tt), c.size - 1)), float(tt)
        else:
            row["ch_" + l], row["t_" + l] = np.nan, np.nan
    rows.append(row)
res = pd.DataFrame(rows)
res.to_csv(os.path.join(D, "sep_results.csv"), index=False)
pd.set_option("display.width", 250)
print(per.round(3).to_string())
print(res[["measure", "PTEN_vs_CTL_p", "IED3_p", "highKO_vs_CTL_p", "either_p"]].round(4).to_string())
