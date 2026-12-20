"""INPUT-OUTPUT BATTERY, step 2 (12-18): the band, the curves, the tests, the pages.

  python io2_pages.py -> Menus, etc/IO_Battery_121826/{IO_battery.pdf, io_*.png, io_stats.csv, io_curves.csv}

Reads io1_measure.py's events and maps. Groups: WT DS2 (7 mice), IED+ DS2, IED+ BT, IED+ IED (5 mice), and every event
together ("type-blind"). Per blade: input = the blade's sink (noise units; or the ICA generator's sink, same units);
output = fast power (the band chosen here) and Kilosort cells (log2 against the units' own baseline).

THE BAND. Fast power is kept 100-800 Hz per event. The band is where the event-locked rise tracks the input best,
type-blind and mouse by mouse (mean within-mouse Spearman of the rise against the mean sink): every frequency at >= 95% of
the best one. Below it the slow dentate-spike waveform itself fills the spectrum.

THE TESTS (one per question, chosen before looking; raw P, no correction):
  BT / IED against DS2 inside the IED+ mice, at MATCHED input: each mouse's own DS2 line (output on input, least
  squares); the BTs' (IEDs') distance above it, averaged per mouse, then over the five mice. Within-mouse permutation:
  the DS2 / BT labels shuffled inside each mouse (5,000 times), the line refitted each time.
  WT DS2 against IED+ DS2 (different mice): each mouse's DS2 line read at the WT median input (its output there) and
  its slope; exact Mann-Whitney, 7 against 5. Beside it, the spike-level mixed model (random intercept per mouse).
  Type-blind: within-mouse Spearman of output on input, mean over the 12 mice; within-mouse permutation.
"""
import json
import os
import sys
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import statsmodels.formula.api as smf  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from scipy import stats as st  # noqa: E402

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                            # noqa: BLE001
    pass
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
CACHE = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "io_battery")
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\IO_Battery_121826"
os.makedirs(OUT, exist_ok=True)
E = pd.read_csv(os.path.join(DATA, "io_events.csv"))
M = np.load(os.path.join(CACHE, "maps.npz"), allow_pickle=True)
META = json.load(open(os.path.join(DATA, "io_meta.json")))
FREQS = M["freqs"]
T = M["t"]
PT = M["psth_t"]
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
LABS = CTL + IEDP
GROUPS = [("WT DS2", "ctl", "DS", "#8c8c8c"), ("IED+ DS2", "ied", "DS", "#2f6db5"),
          ("IED+ BT", "ied", "BT", "#8e44ad"), ("IED+ IED", "ied", "IED", "#d62728")]
BLIND = "#1d2433"
MCOL = {"m2": "#b8b8b8", "m21": "#a3a3a3", "m22": "#8f8f8f", "m26": "#7a7a7a", "m59": "#666666", "m60": "#525252",
        "m61": "#3d3d3d", "m13": "#1f6f8b", "m28": "#b5651d", "m5": "#2a8c82", "m34": "#7a4fa3", "m3": "#a8326e"}
rng = np.random.default_rng(11)
F.FOOTER = ("Input-output battery \u00b7 7 WT and 5 IED+ recordings, %d events \u00b7 the two largest DS2 sinks, no "
            "layer labels \u00b7 exploratory, P values uncorrected \u00b7 2026-12-18" % len(E))

# ------------------------------------------------------------------ the band
E["in_mean"] = (E.up_in + E.lo_in) / 2
rho = []
for lab in LABS:
    hf = (M[lab + "|hf_up"] + M[lab + "|hf_lo"]) / 2
    x = E[E.lab == lab].in_mean.to_numpy()
    rho.append([st.spearmanr(x, hf[:, j])[0] for j in range(len(FREQS))])
RHO = np.nanmean(rho, axis=0)
okb = RHO >= 0.95 * np.nanmax(RHO)
jb = int(np.nanargmax(RHO))
lo_j, hi_j = jb, jb
while lo_j - 1 >= 0 and okb[lo_j - 1]:
    lo_j -= 1
while hi_j + 1 < len(FREQS) and okb[hi_j + 1]:
    hi_j += 1
BAND = (int(FREQS[lo_j]), int(FREQS[hi_j]))
print("fast-power band: %d-%d Hz (tracking peak %.2f at %d Hz)" % (BAND[0], BAND[1], np.nanmax(RHO), FREQS[jb]))
for lab in LABS:
    m = E.lab == lab
    for nm in ("up", "lo"):
        E.loc[m, "%s_hf" % nm] = M["%s|hf_%s" % (lab, nm)][:, lo_j:hi_j + 1].mean(axis=1)


# ------------------------------------------------------------------ the cells' window, from the data
# the type-blind population rate (every event, both blades, each mouse over its own -50..-30 ms), mouse-averaged; the
# window is where it stands above half its peak. Then every event's blade count in that window against the same
# units' count expected from -500..-100 ms before that event (io1's rule), log2((n + 1) / (expected + 1)).
_pr = []
for lab in LABS:
    H = M[lab + "|psth_up"] + M[lab + "|psth_lo"]
    _pr.append(H.mean(axis=0) / H[:, PT < -30].mean())
POP = np.mean(_pr, axis=0)
_pk = int(np.argmax(POP))
_half = 1 + (POP[_pk] - 1) / 2
_a, _b = _pk, _pk
while _a - 1 >= 0 and POP[_a - 1] >= _half:
    _a -= 1
while _b + 1 < len(POP) and POP[_b + 1] >= _half:
    _b += 1
CW = (float(PT[_a] - 0.5) / 1000, float(PT[_b] + 0.5) / 1000)
print("cells' window: %.0f to %+.0f ms (type-blind population rate above half its peak, %.1fx baseline at %+.1f ms)"
      % (CW[0] * 1000, CW[1] * 1000, POP[_pk], PT[_pk]))
import kscommon as K  # noqa: E402
for lab in LABS:
    s = K.Sort(lab, "nlx")
    mt = META[lab]
    ur = s.unit_row
    us_ = {"up": [u for u in s.units if mt["up"] - 2 <= ur[u] < mt["mid"]],
           "lo": [u for u in s.units if mt["mid"] <= ur[u] <= mt["lo"] + 2]}
    m = (E.lab == lab).to_numpy()
    tp = E.t_pk.to_numpy()[m]
    for nm, us in us_.items():
        sel = np.isin(s.clu, us)
        ts = s.t[sel]
        a = np.searchsorted(ts, tp + CW[0])
        b = np.searchsorted(ts, tp + CW[1])
        a2 = np.searchsorted(ts, tp - 0.5)
        b2 = np.searchsorted(ts, tp - 0.1)
        exp_ = (b2 - a2) * (CW[1] - CW[0]) / 0.4
        E.loc[m, "%s_cells" % nm] = np.log2((b - a + 1) / (exp_ + 1))


def gsel(D, g):
    _n, grp, k, _c = GROUPS[g]
    return D[(D.grp == grp) & (D.kind == k)]


# ------------------------------------------------------------------ curves and tests
PANELS = [(b, o, inp) for inp in ("in", "ica") for b in ("up", "lo") for o in ("hf", "cells")]
OWORD = {"hf": "fast power, %d\u2013%d Hz (log\u2081\u2080 vs baseline)" % BAND,
         "cells": "Kilosort cells (log\u2082 vs baseline)"}
BWORD = {"up": "upper blade", "lo": "lower blade"}
IWORD = {"in": "sink", "ica": "ICA generator's sink"}


def binned(D, x, y, nb):
    D = D[[x, y, "lab"]].dropna()
    if len(D) < nb * 4:
        nb = max(3, len(D) // 6)
    q = pd.qcut(D[x].rank(method="first"), nb, labels=False)
    edges = [D[x][q == b].max() for b in range(nb - 1)]
    xm = np.array([D[x][q == b].median() for b in range(nb)])
    ym = np.array([D[y][q == b].median() for b in range(nb)])
    boot = []
    labs = D.lab.unique()
    for _r in range(300):
        pick = rng.choice(labs, len(labs))
        parts = []
        for l in pick:
            dd = D[D.lab == l]
            parts.append(dd.iloc[rng.integers(0, len(dd), len(dd))])
        B = pd.concat(parts)
        bb = np.digitize(B[x], edges)
        boot.append([B[y][bb == b].median() if np.any(bb == b) else np.nan for b in range(nb)])
    boot = np.array(boot)
    return xm, ym, np.nanpercentile(boot, 2.5, axis=0), np.nanpercentile(boot, 97.5, axis=0)


def ols(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    k = np.isfinite(x) & np.isfinite(y)
    x, y = x[k], y[k]
    b = np.cov(x, y, bias=True)[0, 1] / np.var(x)
    return y.mean() - b * x.mean(), b


NPERM = 5000


def excess(x, y, k):
    """BT / IED (k) above each IED+ mouse's own DS2 line, averaged per mouse then over mice; within-mouse permutation."""
    per = []
    for lab in IEDP:
        q = E[(E.lab == lab) & E.kind.isin(["DS", k])][[x, y, "kind"]].dropna()
        per.append((q[x].to_numpy(float), q[y].to_numpy(float), (q.kind == k).to_numpy()))

    def stat(lbls):
        out = []
        for (xx, yy, _l0), l in zip(per, lbls):
            if l.sum() == 0:
                continue
            a, b = ols(xx[~l], yy[~l])
            out.append(np.mean(yy[l] - (a + b * xx[l])))
        return float(np.mean(out)), out

    obs, each = stat([l0 for *_r, l0 in per])
    null = np.array([stat([rng.permutation(l0) for *_r, l0 in per])[0] for _k in range(NPERM)])
    p = (1 + np.sum(np.abs(null) >= abs(obs))) / (NPERM + 1)
    return obs, float(p), int(sum(1 for e in each if e > 0)), len(each), each


def wt_vs_ied(x, y):
    xref = float(gsel(E, 0)[x].median())
    vals = {}
    for lab in LABS:
        q = E[(E.lab == lab) & (E.kind == "DS")][[x, y]].dropna()
        a, b = ols(q[x], q[y])
        vals[lab] = (a + b * xref, b)
    at_w = [vals[l][0] for l in CTL]
    at_i = [vals[l][0] for l in IEDP]
    sl_w = [vals[l][1] for l in CTL]
    sl_i = [vals[l][1] for l in IEDP]
    p_at = st.mannwhitneyu(at_w, at_i, alternative="two-sided", method="exact").pvalue
    p_sl = st.mannwhitneyu(sl_w, sl_i, alternative="two-sided", method="exact").pvalue
    D = E[E.kind == "DS"][["lab", "grp", x, y]].dropna().assign(g=lambda d: (d.grp == "ied").astype(int))
    D = D.rename(columns={x: "xx", y: "yy"})
    try:
        f = smf.mixedlm("yy ~ xx * g", D, groups=D["lab"]).fit(reml=True)
        p_mg, p_mi = float(f.pvalues["g"]), float(f.pvalues["xx:g"])
    except Exception:                                        # noqa: BLE001
        p_mg = p_mi = np.nan
    return {"xref": xref, "at_wt": float(np.median(at_w)), "at_ied": float(np.median(at_i)), "p_at": float(p_at),
            "slope_wt": float(np.median(sl_w)), "slope_ied": float(np.median(sl_i)), "p_slope": float(p_sl),
            "p_mixed_offset": p_mg, "p_mixed_slope": p_mi, "per_mouse": vals}


def blind(x, y):
    rs, zs = [], []
    for lab in LABS:
        q = E[E.lab == lab][[x, y]].dropna()
        r, p = st.spearmanr(q[x], q[y])
        rs.append(r)
        zs.append(np.sign(r) * st.norm.isf(max(p, 1e-300) / 2))
    return float(np.mean(rs)), int(sum(r > 0 for r in rs)), float(2 * st.norm.sf(abs(sum(zs) / np.sqrt(len(zs)))))


CURVES, STATS = {}, []
for b, o, inp in PANELS:
    x, y = "%s_%s" % (b, inp), "%s_%s" % (b, o)
    CURVES[(b, o, inp)] = {g: binned(gsel(E, g), x, y, 8 if g < 2 else 5) for g in range(4)}
    CURVES[(b, o, inp)]["blind"] = binned(E, x, y, 10)
    row = {"blade": BWORD[b], "output": o, "input": IWORD[inp]}
    for k in ("BT", "IED"):
        obs, p, nup, nm_, each = excess(x, y, k)
        row.update({"excess_%s" % k: obs, "p_excess_%s" % k: p, "up_%s" % k: nup, "n_%s" % k: nm_,
                    "each_%s" % k: " ".join("%.3f" % e for e in each)})
    w = wt_vs_ied(x, y)
    row.update({k_: v for k_, v in w.items() if k_ != "per_mouse"})
    r_, nup_, pz = blind(x, y)
    row.update({"blind_rho": r_, "blind_up": nup_, "blind_p": pz})
    STATS.append(row)
    print("%-12s %-6s %-4s | BT +%.3f P %.2g (%d/%d) | IED +%.3f P %.2g (%d/%d) | WT vs IED+ DS2 at %.1f: %.3f vs %.3f "
          "P %.3g, slope P %.3g, mixed %.3g/%.3g | blind rho %.2f (%d/12) P %.2g"
          % (BWORD[b], o, inp, row["excess_BT"], row["p_excess_BT"], row["up_BT"], row["n_BT"], row["excess_IED"],
             row["p_excess_IED"], row["up_IED"], row["n_IED"], w["xref"], w["at_wt"], w["at_ied"], w["p_at"],
             w["p_slope"], w["p_mixed_offset"], w["p_mixed_slope"], r_, nup_, pz), flush=True)
SD = pd.DataFrame(STATS)
SD.to_csv(os.path.join(OUT, "io_stats.csv"), index=False)
E.to_csv(os.path.join(OUT, "io_events.csv"), index=False)
pd.DataFrame([{"blade": b, "output": o, "input": inp, "group": (GROUPS[g][0] if g != "blind" else "type-blind"),
               "bin": i, "x": c[0][i], "y": c[1][i], "lo": c[2][i], "hi": c[3][i]}
              for (b, o, inp), cc in CURVES.items() for g, c in cc.items() for i in range(len(c[0]))]
             ).to_csv(os.path.join(OUT, "io_curves.csv"), index=False)

# ================================================================== pictures
UG = np.linspace(-0.7, 1.7, 121)
BAND_J = slice(lo_j, hi_j + 1)
EVT = (T >= -40) & (T <= 40)
TT = T[EVT]


def ev_maps(lab):
    """Per event: CSD at the peak on the recording's own V (noise units), fast power in the band over time, cells over
    time (rate against the mouse's own pre-event rate)."""
    mt = META[lab]
    C = M[lab + "|csd"].astype(float)
    rows = np.arange(C.shape[1])
    u = (rows - mt["up"]) / float(mt["lo"] - mt["up"])
    nz = 0.5 * (mt["noise_up"] + mt["noise_lo"])
    V = np.full((C.shape[0], len(UG)), np.nan)
    for e in range(C.shape[0]):
        ok = np.isfinite(C[e])
        V[e] = np.interp(UG, u[ok], C[e, ok], left=np.nan, right=np.nan) / nz
    Sp = M[lab + "|spec"].astype(np.float32)[:, BAND_J, :].mean(axis=1)[:, EVT]
    H = (M[lab + "|psth_up"] + M[lab + "|psth_lo"]).astype(float)
    H = H / max(H[:, PT < -30].mean(), 1e-9)
    return V, Sp, H


EVM = {lab: ev_maps(lab) for lab in LABS}


def running(A, w):
    k = np.ones(w)
    num = np.apply_along_axis(lambda v: np.convolve(np.nan_to_num(v), k, mode="same"), 0, A)
    den = np.apply_along_axis(lambda v: np.convolve(np.isfinite(v).astype(float), k, mode="same"), 0, A)
    return np.where(den > 0.5 * w, num / np.maximum(den, 1), np.nan)


def block(sel):
    """Stack the events of `sel` (a boolean over E), sorted by their mean sink, smallest first."""
    D = E[sel].copy()
    D["pos"] = D.groupby("lab").cumcount()
    idx = {lab: np.flatnonzero((E.lab == lab).to_numpy()) for lab in LABS}
    V, S, H, lab_, kind_, x_ = [], [], [], [], [], []
    for r in D.sort_values("in_mean").itertuples():
        j = int(np.searchsorted(idx[r.lab], r.Index))
        v, s_, h = EVM[r.lab]
        V.append(v[j])
        S.append(s_[j])
        H.append(h[j])
        lab_.append(r.lab)
        kind_.append(r.kind)
        x_.append(r.in_mean)
    return np.array(V), np.array(S), np.array(H), lab_, kind_, np.array(x_)


def heat(ax, A, ext, vmin, vmax, cmap):
    return ax.imshow(A, aspect="auto", cmap=cmap, vmin=vmin, vmax=vmax, origin="upper", extent=ext,
                     interpolation="nearest", rasterized=True)


def frame(ax, size=5.0):
    for s_ in ax.spines.values():
        s_.set_linewidth(0.5)
        s_.set_color(F.SOFT)
    ax.tick_params(labelsize=size, length=1.8, width=0.5, color=F.SOFT)


def cbar(fig, im, x, y, h, label, ticks):
    cax = F.axes_in(fig, x, y, 0.07, h)
    cb = fig.colorbar(im, cax=cax, ticks=ticks)
    cb.outline.set_linewidth(0.4)
    cax.tick_params(labelsize=4.8, length=1.5, width=0.4)
    cax.set_ylabel(label, fontsize=5.0, color=F.SOFT, labelpad=2)


def strip(fig, x, y, w, h, colors, name=None):
    b = F.axes_in(fig, x, y, w, h)
    b.imshow(np.array([matplotlib.colors.to_rgb(c) for c in colors])[None], aspect="auto",
             extent=[0, len(colors), 0, 1], interpolation="nearest", rasterized=True)
    b.set_xlim(0, len(colors))
    b.axis("off")
    if name:
        b.text(-0.01, 0.5, name, transform=b.transAxes, ha="right", va="center", fontsize=5.0, color=F.SOFT)


def logx(ax):
    lo_, hi_ = ax.get_xlim()
    tk = [t_ for t_ in (1, 2, 3, 5, 10, 20, 30, 50) if lo_ <= t_ <= hi_]
    ax.set_xticks(tk)
    ax.set_xticklabels(["%g" % t_ for t_ in tk])
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlim(lo_, hi_)


def ratio_txt(d, log_base):
    return "×%.1f" % (log_base ** d)


pdf = PdfPages(os.path.join(OUT, "IO_battery.pdf"))
S_ = SD.set_index(["blade", "output", "input"])
hf_up = S_.loc[("upper blade", "hf", "sink")]
hf_lo = S_.loc[("lower blade", "hf", "sink")]
ce_up = S_.loc[("upper blade", "cells", "sink")]
ce_lo = S_.loc[("lower blade", "cells", "sink")]
KC = {"DS": "#2f6db5", "BT": "#8e44ad", "IED": "#d62728"}

# ------------------------------------------------------------------ page 1: the picture
fig, y = F.page("Same sink, more output: an IED+ mouse's dentate spike buys %s the fast power of a WT one, and its BTs "
                "and IEDs add more on top" % ratio_txt(hf_up.at_ied - hf_up.at_wt, 10),
                "INPUT-OUTPUT BATTERY · 1 · THE PICTURE", 1)
y += 0.45
F.letter(fig, 0.5, y, "a", "Every event, sorted by the size of its two DS2 sinks, smallest to largest. Left: WT dentate "
         "spikes. Right: everything the IED+ mice make. Top: the input (each recording's own V, sink blue). Middle and "
         "bottom: the two outputs over time, each column averaged with its neighbors.", width=7.5)
y += 0.12
Bw = block(((E.grp == "ctl") & (E.kind == "DS")).to_numpy())
Bi = block((E.grp == "ied").to_numpy())
X0, WT_ = 1.05, 6.45
nw, ni = len(Bw[0]), len(Bi[0])
gap = 0.12
ww = (WT_ - gap) * nw / (nw + ni)
wi = (WT_ - gap) * ni / (nw + ni)
xs_ = [X0, X0 + ww + gap]
HV, HS, HH = 1.55, 1.15, 1.15
yS = y
for k, (Bb, w_, ttl) in enumerate(((Bw, ww, "WT · DS2 · %d events, 7 mice" % nw),
                                    (Bi, wi, "IED+ · DS2, BT, IED · %d events, 5 mice" % ni))):
    V, S, H, labs_, kinds_, xv = Bb
    x0 = xs_[k]
    strip(fig, x0, yS, w_, 0.07, [MCOL[l] for l in labs_], "mouse" if k == 0 else None)
    strip(fig, x0, yS + 0.085, w_, 0.07, [KC[c] for c in kinds_], "class" if k == 0 else None)
    fig.text((x0 + w_ / 2) / 8.5, 1 - (yS - 0.05) / 11, ttl, fontsize=6.2, ha="center", va="bottom",
             color=("#6b6b6b" if k == 0 else F.C_POS), weight="bold")
    yy = yS + 0.2
    ax = F.axes_in(fig, x0, yy, w_, HV)
    im1 = heat(ax, V.T, [0, len(V), UG[-1], UG[0]], -10, 10, "RdBu_r")
    ax.set_yticks([0, 0.5, 1] if k == 0 else [])
    if k == 0:
        ax.set_yticklabels(["upper sink", "midway", "lower sink"], fontsize=5.0)
    ax.set_xticks([])
    frame(ax)
    yy += HV + 0.08
    ax = F.axes_in(fig, x0, yy, w_, HS)
    im2 = heat(ax, running(S, 41).T, [0, len(S), TT[-1], TT[0]], 0, 2.0, "magma")
    ax.set_yticks([-40, -20, 0, 20, 40] if k == 0 else [])
    ax.set_xticks([])
    if k == 0:
        ax.set_ylabel("ms", fontsize=5.4, labelpad=1)
    frame(ax)
    yy += HS + 0.08
    ax = F.axes_in(fig, x0, yy, w_, HH)
    Hl = np.log2(np.maximum(running(H, 41), 1e-3))
    im3 = heat(ax, Hl.T, [0, len(H), PT[-1], PT[0]], 0, 4, "viridis")
    ax.set_ylim(40, -40)
    ax.set_yticks([-40, -20, 0, 20, 40] if k == 0 else [])
    if k == 0:
        ax.set_ylabel("ms", fontsize=5.4, labelpad=1)
    qs = [0, len(xv) // 2, len(xv) - 1]
    ax.set_xticks([q + 0.5 for q in qs])
    ax.set_xticklabels(["%.0f" % xv[q] for q in qs], fontsize=4.8)
    frame(ax)
    if k == 0:
        ax.set_xlabel("mean sink (× the recording's own noise), smallest → largest", fontsize=5.4, labelpad=1)
xc = X0 + WT_ + 0.1
cbar(fig, im1, xc, yS + 0.2, HV, "input: CSD at the peak, noise units", [-10, 0, 10])
cbar(fig, im2, xc, yS + 0.28 + HV, HS, "fast power %d–%d Hz\nlog10 vs baseline" % BAND, [0, 1, 2])
cbar(fig, im3, xc, yS + 0.36 + HV + HS, HH, "cells, log2 rate\nvs the mouse's own", [0, 2, 4])
for lab_y, txt in ((yS + 0.2 + HV / 2, "INPUT"), (yS + 0.28 + HV + HS / 2, "FAST POWER"),
                   (yS + 0.36 + HV + HS + HH / 2, "CELLS")):
    fig.text(0.2 / 8.5, 1 - lab_y / 11, txt, rotation=90, fontsize=6.0, weight="bold", color=F.INK, ha="center",
             va="center")
y = yS + 0.36 + HV + HS + HH + 0.62
from matplotlib.lines import Line2D as _L  # noqa: E402
hs = [_L([], [], ls="", marker="s", ms=4, mfc=KC[k], mec="none", label=w) for k, w in
      (("DS", "DS2"), ("BT", "borderline transient (BT)"), ("IED", "IED"))]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(X0 / 8.5, 1 - (y - 0.2) / 11), ncol=3, frameon=False,
           fontsize=5.4, handletextpad=0.3, columnspacing=1.0)
y += 0.2
F.letter(fig, 0.5, y, "b", "What the picture says, in numbers (page 2 has the curves).", width=7.5)
y += 0.12
facts = [
    ("At the same sink, IED+ DS2s carry more fast power than WT DS2s",
     "%s (upper blade), %s (lower)" % (ratio_txt(hf_up.at_ied - hf_up.at_wt, 10), ratio_txt(hf_lo.at_ied - hf_lo.at_wt, 10)),
     "every IED+ mouse above every WT mouse, P %s" % F.pnum(hf_up.p_at)),
    ("... and recruit more cells",
     "%s (upper), %s (lower)" % (ratio_txt(ce_up.at_ied - ce_up.at_wt, 2), ratio_txt(ce_lo.at_ied - ce_lo.at_wt, 2)),
     "P %s, %s (mice)" % (F.pnum(ce_up.p_at), F.pnum(ce_lo.p_at))),
    ("BTs carry more fast power than their own mouse's DS2s at the same sink",
     "%s (upper), %s (lower)" % (ratio_txt(hf_up.excess_BT, 10), ratio_txt(hf_lo.excess_BT, 10)),
     "%d/5 mice, within-mouse P %s" % (hf_up.up_BT, F.pnum(hf_up.p_excess_BT))),
    ("IEDs, the same",
     "%s (upper), %s (lower)" % (ratio_txt(hf_up.excess_IED, 10), ratio_txt(hf_lo.excess_IED, 10)),
     "%d/5 mice, within-mouse P %s" % (hf_up.up_IED, F.pnum(hf_up.p_excess_IED))),
    ("... but not more cells than the same sink buys a DS2",
     "BT %s, IED %s (upper)" % (ratio_txt(ce_up.excess_BT, 2), ratio_txt(ce_up.excess_IED, 2)),
     "P %s, %s" % (F.pnum(ce_up.p_excess_BT), F.pnum(ce_up.p_excess_IED))),
    ("Type-blind, bigger sink → more of both outputs, in every mouse",
     "Spearman %.2f (fast power), %.2f (cells), upper" % (hf_up.blind_rho, ce_up.blind_rho),
     "12/12 mice, Stouffer P %s" % F.pnum(ce_up.blind_p)),
]
for i, (a, b_, c_) in enumerate(facts):
    yy = y + 0.1 + i * 0.2
    F.put(fig, 0.6, yy, a, 3.6, size=6.0)
    F.put(fig, 4.3, yy, b_, 2.1, size=6.0, weight="bold")
    F.put(fig, 6.45, yy, c_, 1.75, size=5.6, color=F.SOFT)
pdf.savefig(fig, dpi=300)
fig.savefig(os.path.join(OUT, "io_p1.png"), dpi=200)
plt.close(fig)


# ------------------------------------------------------------------ page 2 / 3: the curves
def curve_page(inp, num, title, kicker):
    fig, y = F.page(title, kicker, num)
    y += 0.4
    W_, H_ = 3.2, 2.55
    for i, b in enumerate(("up", "lo")):
        for j, o in enumerate(("hf", "cells")):
            x0 = 0.95 + j * 3.75
            y0 = y + i * (H_ + 1.25)
            if j == 0:
                F.letter(fig, 0.5, y0 - 0.05, "ab"[i], "%s: %s against output" % (BWORD[b].capitalize(), IWORD[inp]),
                         width=7.4)
            ax = F.axes_in(fig, x0, y0 + 0.12, W_, H_)
            cc = CURVES[(b, o, inp)]
            for g in range(4):
                xm, ym, lo_, hi_ = cc[g]
                col = GROUPS[g][3]
                ax.fill_between(xm, lo_, hi_, color=col, alpha=0.16, lw=0, zorder=2)
                ax.plot(xm, ym, "-o", color=col, lw=1.6, ms=3.0, mec="white", mew=0.4, zorder=4)
            xm, ym, _l, _h = cc["blind"]
            ax.plot(xm, ym, color=BLIND, lw=1.0, ls=(0, (4, 2)), zorder=5)
            ax.set_xscale("log")
            logx(ax)
            ax.set_xlabel("%s, %s (× the recording's own noise)" % (BWORD[b], IWORD[inp]), fontsize=5.6)
            ax.set_ylabel(OWORD[o], fontsize=5.6)
            ax.set_title("fast power" if o == "hf" else "cells", fontsize=7, loc="left", color=F.INK, pad=3)
            for s_ in ("top", "right"):
                ax.spines[s_].set_visible(False)
            ax.tick_params(labelsize=5.2)
            r = S_.loc[(BWORD[b], o, IWORD[inp])]
            lb = 10 if o == "hf" else 2
            F.put(fig, x0, y0 + 0.12 + H_ + 0.36,
                  "IED+ DS2 vs WT DS2 at the WT median sink: %s (mice P %s; mixed %s). Above their own mouse's DS2 "
                  "line: BT %s (%d/5, P %s), IED %s (%d/5, P %s)."
                  % (ratio_txt(r.at_ied - r.at_wt, lb), F.pnum(r.p_at), F.pnum(r.p_mixed_offset),
                     ratio_txt(r.excess_BT, lb), r.up_BT, F.pnum(r.p_excess_BT), ratio_txt(r.excess_IED, lb),
                     r.up_IED, F.pnum(r.p_excess_IED)), W_ + 0.2, size=5.4, color=F.SOFT)
    hs = [Line2D([], [], color=GROUPS[g][3], lw=1.6, marker="o", ms=3, label=GROUPS[g][0]) for g in range(4)]
    hs.append(Line2D([], [], color=BLIND, lw=1.0, ls=(0, (4, 2)), label="type-blind, every event"))
    yl = y + 2 * (H_ + 1.25) + 0.1
    fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.95 / 8.5, 1 - yl / 11), ncol=5, frameon=False,
               fontsize=5.8, handletextpad=0.4, columnspacing=1.2)
    F.note(fig, 0.5, yl + 0.3,
           "Each curve: the group's events in bins of input (8 for DS2s, 5 for BTs and IEDs, 10 type-blind), the median "
           "output in each; the band is a 95%% interval from resampling mice, then events within them. Fast power: the "
           "%d–%d Hz band (page 4), log10 of the event window (−5 to +10 ms) over the same event's "
           "baseline. Cells: the blade's Kilosort units, %+.0f to %+.0f ms around the peak (page 5) against their count "
           "500–100 ms before, log2. A blade's units sit between its sink and halfway to the other. Tests: "
           "IED+ against WT, each mouse's DS2 line read at the WT median input, exact Mann-Whitney 7 vs 5 (the smallest "
           "P it can reach is 0.0025), and the mixed model; BT and IED, the distance above the same mouse's own DS2 "
           "line, within-mouse permutation (5,000 shuffles, smallest P 0.0002)." % (BAND + (CW[0] * 1000, CW[1] * 1000)),
           7.5, size=5.6)
    pdf.savefig(fig, dpi=300)
    fig.savefig(os.path.join(OUT, "io_p%d.png" % num), dpi=200)
    plt.close(fig)


curve_page("in", 2, "The input-output curves: IED+ curves sit above WT; BTs and IEDs sit above their own DS2s in fast "
           "power, on them in cells", "INPUT-OUTPUT BATTERY · 2 · THE CURVES, BLADE BY BLADE")

# ------------------------------------------------------------------ page 3: ICA
fig, y = F.page("ICA, event by event: one generator carries both blades in most recordings — and its input "
                "gives the same curves", "INPUT-OUTPUT BATTERY · 3 · THE ICA", 3)
y += 0.42
F.letter(fig, 0.5, y, "a", "Each recording's components (type-blind ICA over every event's CSD at the peak), loading "
         "against depth on its own V; the thick line is the generator picked for the blades' sinks.", width=7.5)
y += 0.15
pal = ["#1f6f8b", "#d98032", "#6aa84f", "#8e44ad", "#c0392b", "#7f8c8d"]
wq, hq = 1.05, 1.35
for k, lab in enumerate(LABS):
    rr, cc_ = divmod(k, 6)
    ax = F.axes_in(fig, 0.75 + cc_ * (wq + 0.2), y + rr * (hq + 0.42), wq, hq)
    mt = META[lab]
    A = M[lab + "|ica_A"]
    span = M[lab + "|ica_span"]
    u = (span - mt["up"]) / float(mt["lo"] - mt["up"])
    pick = set(mt["ica_pick"].values())
    for j in range(A.shape[1]):
        a_ = A[:, j] / np.max(np.abs(A[:, j]))
        ax.plot(a_, u, color=pal[j % len(pal)], lw=(1.8 if j in pick else 0.6), alpha=(1 if j in pick else 0.7))
    ax.axvline(0, color=F.FAINT, lw=0.4)
    for uu in (0, 1):
        ax.axhline(uu, color=F.FAINT, lw=0.4, ls=(0, (2, 2)))
    ax.set_ylim(1.45, -0.45)
    ax.set_xlim(-1.1, 1.1)
    ax.set_xticks([])
    ax.set_yticks([0, 1] if cc_ == 0 else [])
    if cc_ == 0:
        ax.set_yticklabels(["upper sink", "lower sink"], fontsize=4.8)
    frame(ax, 4.8)
    shared = mt["ica_pick"]["up"] == mt["ica_pick"]["lo"]
    ax.set_title("%s · %d comps\n%s" % (lab, mt["ncomp"], "one generator, both blades" if shared
                                            else "a generator per blade"),
                 fontsize=5.2, color=("#6b6b6b" if lab in CTL else F.C_POS), pad=2, linespacing=1.1)
y += 2 * (hq + 0.42) + 0.15
n_shared = sum(META[l]["ica_pick"]["up"] == META[l]["ica_pick"]["lo"] for l in LABS)
rs = {lab: (st.spearmanr(E[E.lab == lab].up_in, E[E.lab == lab].up_ica)[0],
            st.spearmanr(E[E.lab == lab].lo_in, E[E.lab == lab].lo_ica)[0]) for lab in LABS}
F.note(fig, 0.5, y, "In %d of 12 recordings a single component carries both blades' sinks, so the ICA input of the two "
       "blades moves together there. The picked generator's sink tracks the raw sink event by event: Spearman %.2f "
       "(upper) and %.2f (lower), median over mice. The curves below use that generator's sink as the input."
       % (n_shared, np.median([v[0] for v in rs.values()]), np.median([v[1] for v in rs.values()])), 7.5, size=5.8)
y += 0.55
W_, H_ = 1.55, 1.55
for i, b in enumerate(("up", "lo")):
    for j, o in enumerate(("hf", "cells")):
        x0 = 0.95 + (i * 2 + j) * 1.85
        ax = F.axes_in(fig, x0, y + 0.2, W_, H_)
        cc = CURVES[(b, o, "ica")]
        for g in range(4):
            xm, ym, lo_, hi_ = cc[g]
            ax.fill_between(xm, lo_, hi_, color=GROUPS[g][3], alpha=0.16, lw=0)
            ax.plot(xm, ym, "-o", color=GROUPS[g][3], lw=1.3, ms=2.4, mec="white", mew=0.3)
        xm, ym, _l, _h = cc["blind"]
        ax.plot(xm, ym, color=BLIND, lw=0.9, ls=(0, (4, 2)))
        ax.set_xscale("log")
        logx(ax)
        for s_ in ("top", "right"):
            ax.spines[s_].set_visible(False)
        ax.tick_params(labelsize=4.8)
        ax.set_title("%s · %s" % (BWORD[b], "fast power" if o == "hf" else "cells"), fontsize=5.8, loc="left",
                     pad=2)
        ax.set_xlabel("ICA generator's sink", fontsize=5.0)
        r = S_.loc[(BWORD[b], o, IWORD["ica"])]
        lb = 10 if o == "hf" else 2
        F.put(fig, x0, y + 0.2 + H_ + 0.32, "IED+ vs WT %s (P %s)\nBT %s, IED %s (P %s, %s)"
              % (ratio_txt(r.at_ied - r.at_wt, lb), F.pnum(r.p_at), ratio_txt(r.excess_BT, lb),
                 ratio_txt(r.excess_IED, lb), F.pnum(r.p_excess_BT), F.pnum(r.p_excess_IED)), W_ + 0.2, size=5.0,
              color=F.SOFT)
F.letter(fig, 0.5, y + 0.05, "b", "The same curves with the ICA generator's sink as the input.", width=7.5)
pdf.savefig(fig, dpi=300)
fig.savefig(os.path.join(OUT, "io_p3.png"), dpi=200)
plt.close(fig)

# ------------------------------------------------------------------ page 4: the band
fig, y = F.page("The fast-power band, from the data: %d–%d Hz is where the output tracks the input best" % BAND,
                "INPUT-OUTPUT BATTERY · 4 · THE OUTPUT'S BAND", 4)
y += 0.42
F.letter(fig, 0.5, y, "a", "How far each frequency rises at the event, by group.", width=3.5)
F.letter(fig, 4.4, y, "b", "How well each frequency tracks the sink, type-blind.", width=3.5)
y += 0.15
ax = F.axes_in(fig, 0.95, y, 3.0, 2.2)
for g in range(4):
    per = []
    for lab in LABS:
        q = E[E.lab == lab].reset_index(drop=True)
        hf_ = (M[lab + "|hf_up"] + M[lab + "|hf_lo"]) / 2
        m = ((q.grp == GROUPS[g][1]) & (q.kind == GROUPS[g][2])).to_numpy()
        if m.sum() >= 5:
            per.append(np.median(hf_[m], axis=0))
    ax.plot(FREQS, np.mean(per, axis=0), color=GROUPS[g][3], lw=1.6, label=GROUPS[g][0])
ax.axvspan(BAND[0], BAND[1], color="#f6d7a7", alpha=0.6, lw=0, zorder=0)
ax.set_xlabel("frequency (Hz)", fontsize=5.8)
ax.set_ylabel("event over baseline, log10 power", fontsize=5.8)
ax.legend(fontsize=5.2, frameon=False)
frame(ax, 5.2)
ax = F.axes_in(fig, 4.75, y, 3.0, 2.2)
for r_ in rho:
    ax.plot(FREQS, r_, color=F.FAINT, lw=0.6)
ax.plot(FREQS, RHO, color=F.INK, lw=1.8)
ax.axvspan(BAND[0], BAND[1], color="#f6d7a7", alpha=0.6, lw=0, zorder=0)
ax.axhline(0.95 * np.nanmax(RHO), color=F.C_POS, lw=0.7, ls=(0, (3, 2)))
ax.text(FREQS[-1], 0.95 * np.nanmax(RHO), "95% of the best", fontsize=5.0, color=F.C_POS, ha="right", va="bottom")
ax.set_xlabel("frequency (Hz)", fontsize=5.8)
ax.set_ylabel("Spearman, rise against the sink (within mouse)", fontsize=5.8)
frame(ax, 5.2)
y += 2.75
F.letter(fig, 0.5, y, "c", "The average event's spectrum over time, by group (each mouse's mean, then the mice's).",
         width=7.5)
y += 0.15
for g in range(4):
    per = []
    for lab in LABS:
        q = E[E.lab == lab].reset_index(drop=True)
        m = ((q.grp == GROUPS[g][1]) & (q.kind == GROUPS[g][2])).to_numpy()
        if m.sum() >= 5:
            per.append(M[lab + "|spec"][m].astype(np.float32).mean(axis=0))
    A = np.mean(per, axis=0)[:, EVT]
    ax = F.axes_in(fig, 0.95 + g * 1.68, y, 1.5, 2.0)
    im = heat(ax, A, [TT[0], TT[-1], FREQS[0], FREQS[-1]], 0, 2.5, "magma")
    ax.set_ylim(FREQS[0], FREQS[-1])
    for f_ in BAND:
        ax.axhline(f_, color="white", lw=0.5, ls=(0, (3, 2)))
    ax.set_title(GROUPS[g][0], fontsize=6.2, color=GROUPS[g][3], weight="bold", pad=3)
    ax.set_yticks([100, 250, 500, 800] if g == 0 else [])
    ax.set_xticks([-40, 0, 40])
    if g == 0:
        ax.set_ylabel("Hz", fontsize=5.6)
    frame(ax, 5.0)
cbar(fig, im, 0.95 + 4 * 1.68 - 0.1, y, 2.0, "log10 vs baseline", [0, 1, 2])
y += 2.45
F.note(fig, 0.5, y,
       "Morlet wavelets (7 cycles), 100–800 Hz every 25 Hz, on the 2 kHz reads (their anti-alias filter starts near "
       "850 Hz), the blade's contacts averaged. The event window is −5 to +10 ms, the baseline −75 to "
       "−45 ms of the same event. The band is every frequency within 5%% of the best type-blind tracking (thin "
       "lines: each mouse). Below ~250 Hz the rise is mostly the dentate spike's own slow waveform, which is why the "
       "WT curve peaks there. A sharp IED edge also spreads some power upward; that is a caveat for the BT and IED "
       "excess in fast power, less so for the IED+ against WT DS2 comparison.", 7.5, size=5.8)
pdf.savefig(fig, dpi=300)
fig.savefig(os.path.join(OUT, "io_p4.png"), dpi=200)
plt.close(fig)

# ------------------------------------------------------------------ page 5: the cells
fig, y = F.page("The cells: a burst %+.0f to %+.0f ms around the peak, then quiet; the IED+ burst is bigger"
                % (CW[0] * 1000, CW[1] * 1000), "INPUT-OUTPUT BATTERY · 5 · THE CELLS", 5)
y += 0.42
F.letter(fig, 0.5, y, "a", "The blade's Kilosort units around the event, by group (rate against the mouse's own "
         "pre-event rate; each mouse's mean, then the mice's).", width=7.5)
y += 0.15
for i, b in enumerate(("up", "lo")):
    ax = F.axes_in(fig, 0.95 + i * 3.75, y, 3.1, 2.1)
    for g in range(4):
        per = []
        for lab in LABS:
            q = E[E.lab == lab].reset_index(drop=True)
            m = ((q.grp == GROUPS[g][1]) & (q.kind == GROUPS[g][2])).to_numpy()
            if m.sum() >= 5:
                H = M["%s|psth_%s" % (lab, b)].astype(float)
                per.append(H[m].mean(axis=0) / max(H[:, PT < -30].mean(), 1e-9))
        ax.plot(PT, np.mean(per, axis=0), color=GROUPS[g][3], lw=1.5, label=GROUPS[g][0])
    ax.axvspan(CW[0] * 1000, CW[1] * 1000, color="#d9ead3", alpha=0.7, lw=0, zorder=0)
    ax.axhline(1, color=F.FAINT, lw=0.5, ls=(0, (2, 2)))
    ax.set_xlim(-40, 40)
    ax.set_xlabel("ms from the event's peak", fontsize=5.8)
    ax.set_ylabel("rate × the pre-event rate", fontsize=5.8)
    ax.set_title(BWORD[b], fontsize=7, loc="left", pad=3)
    frame(ax, 5.2)
    if i == 0:
        ax.legend(fontsize=5.2, frameon=False)
y += 2.6
F.letter(fig, 0.5, y, "b", "How many units each blade has, mouse by mouse.", width=7.5)
y += 0.15
ax = F.axes_in(fig, 0.95, y, 6.8, 1.4)
xx = np.arange(len(LABS))
ax.bar(xx - 0.2, [META[l]["units_up"] for l in LABS], 0.38, color="#9ab7d3", label="upper blade")
ax.bar(xx + 0.2, [META[l]["units_lo"] for l in LABS], 0.38, color="#2f6db5", label="lower blade")
ax.set_xticks(xx)
ax.set_xticklabels(LABS, fontsize=5.4)
for t_ in ax.get_xticklabels():
    t_.set_color("#6b6b6b" if t_.get_text() in CTL else F.C_POS)
ax.set_ylabel("Kilosort units", fontsize=5.8)
ax.legend(fontsize=5.2, frameon=False, ncol=2)
frame(ax, 5.2)
y += 1.85
F.note(fig, 0.5, y,
       "The lab's Kilosort sorts of these very sessions, on the Neuralynx clock (checked: the population burst peaks "
       "within 2.5 ms of the sink peak in all 12). Every unit, good and multi-unit, at its median depth. The window "
       "(green) is where the type-blind population rate stands above half its peak (%.1f× baseline at %+.1f ms); "
       "it was set before any group was compared. After the burst the rate falls back toward baseline, faster after BTs "
       "and IEDs." % (POP[_pk], PT[_pk]), 7.5, size=5.8)
pdf.savefig(fig, dpi=300)
fig.savefig(os.path.join(OUT, "io_p5.png"), dpi=200)
plt.close(fig)

# ------------------------------------------------------------------ page 6: numbers
fig, y = F.page("Every test", "INPUT-OUTPUT BATTERY · 6 · THE NUMBERS", 6)
y += 0.35
cols = [0.5, 1.45, 2.15, 2.85, 3.75, 4.6, 5.45, 6.35, 7.2]
heads = ["blade", "output", "input", "IED+ vs WT\nDS2, same sink", "P mice", "P mixed", "BT above\nown DS2",
         "IED above\nown DS2", "type-blind\nSpearman"]
for x_, h in zip(cols, heads):
    F.put(fig, x_, y, h, 0.95, size=5.6, weight="bold", color=F.SOFT)
y += 0.36
for r in SD.itertuples():
    lb = 10 if r.output == "hf" else 2
    cells_ = [r.blade, "fast power" if r.output == "hf" else "cells", r.input,
              ratio_txt(r.at_ied - r.at_wt, lb), F.pstr(r.p_at), F.pstr(r.p_mixed_offset),
              "%s, %d/5\n%s" % (ratio_txt(r.excess_BT, lb), r.up_BT, F.pstr(r.p_excess_BT)),
              "%s, %d/5\n%s" % (ratio_txt(r.excess_IED, lb), r.up_IED, F.pstr(r.p_excess_IED)),
              "%.2f, %d/12\n%s" % (r.blind_rho, r.blind_up, F.pstr(r.blind_p))]
    ps_ = [None, None, None, None, r.p_at, r.p_mixed_offset, r.p_excess_BT, r.p_excess_IED, r.blind_p]
    for x_, c_, p_ in zip(cols, cells_, ps_):
        F.put(fig, x_, y, c_, 0.9, size=5.4, color=(F.C_POS if (p_ is not None and p_ < 0.05) else F.INK))
    y += 0.42
y += 0.15
F.note(fig, 0.5, y,
       "Ratios: fast power as × power (10 to the log difference), cells as × spikes (2 to the log difference). "
       "IED+ vs WT: each mouse's own DS2 line (least squares, output on input) read at the WT DS2s' median input; "
       "median IED+ mouse over median WT mouse; P mice = exact Mann-Whitney 7 vs 5 on those per-mouse values (smallest "
       "possible 0.0025); P mixed = every DS2 event, output ~ input × group with a random intercept per mouse (the "
       "group term). BT / IED above own DS2: within each IED+ mouse, the distance of its BTs (IEDs) above its own DS2 "
       "line, averaged per mouse then over mice; how many of the 5 mice sit above; within-mouse permutation, 5,000 "
       "shuffles (smallest P 0.0002). Type-blind: Spearman within each mouse over all its events, mean of the 12; how "
       "many are positive; Stouffer. Slopes (gain) are in io_stats.csv: no slope difference between WT and IED+ DS2 "
       "reaches 0.05 at the mouse level except lower-blade fast power with the ICA input (P %.3f) — the curves "
       "move up, they do not get steeper. Raw P, no correction." % SD[(SD.blade == "lower blade") & (SD.output == "hf")
                                                                      & (SD.input == IWORD["ica"])].p_slope.iloc[0],
       7.5, size=5.8)
pdf.savefig(fig, dpi=300)
fig.savefig(os.path.join(OUT, "io_p6.png"), dpi=200)
plt.close(fig)
pdf.close()
print("wrote", os.path.join(OUT, "IO_battery.pdf"))
