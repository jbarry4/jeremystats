"""PTEN poster v10 (2026-11-30): Figure 6 A-B (violins of every DS, per-animal brackets, dots that never overlap) and L
(DS fast power after CNO, now as violins too). Rain and Jeremy on v9: keep the IED-/IED+ story; "focus on the stats per
animal"; "make sure ... each mouse's dot is distinct". The spike-level (mixed-model) results go to the readout.
v9's text, kept below for the method:

PTEN poster v9 (2026-11-29): the dentate-spike figure's A-B at the spike level, and the CNO panel.

The meeting of 11-29: break Figure 4 A-B down to the individual dentate spikes (violins), with one high/low knockout
grouping; the user: "Spike level, keep m7 in Hi". And one panel for DS fast power after CNO ("One panel in Fig 4").

  DS_ab9   A the DS sink, B the fast power for a standard sink: every DS of every mouse as a violin (each mouse weighted
           equally, so a mouse with 600 spikes counts as much as one with 70), by IED status and by knockout level (m7, 24%
           KO without IEDs, in Hi KO), with each mouse's own value as a dot; and against % KO (one dot per mouse, as v8).
           Brackets: a linear mixed model on every spike with each mouse its own level (random intercept), t tests with
           df = mice - groups. Pooling the spikes as if independent would give P values of 1e-6 to 1e-135 for every
           contrast; those are not used (spikes of one mouse are not independent).
  DS_cno   Root Canal fast power (240-420 Hz) of the DS in each mouse at baseline and after CNO (the CNO supplement,
           question B): the IED+ excess over control persists (Welch t, baseline P 8e-05, CNO P 0.004).

Data: the Jeremy menu's frozen battery (jeremy_battery_tight.pkl, the v6 DS set: every DS's sink and fast power), its
per-mouse table (q1_q2_per_mouse.csv), and the CNO supplement's q_fast_rc.json.

  python fig_ds9.py [ab] [cno]"""
import json
import os
import pickle
import sys
import warnings

import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from scipy import stats as st

import pstats as PS
import style as S

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
DATA = os.path.join(HERE, "data")
MEN = r"C:\Users\info\Desktop\JeremyStats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc"
Q1 = pd.read_csv(os.path.join(MEN, "Jeremy_Menu_TightLayers_112726", "tables", "q1_q2_per_mouse.csv"))
C_CTL, C_NEG, C_POS = S.PT_CTL, S.PT_NEG, S.PT_POS
GC = {"CTL": C_CTL, "IED-": C_NEG, "IED+": C_POS, "Lo": C_NEG, "Hi": C_POS}
GROUP = dict(zip(Q1.mouse, Q1.group))
KO = dict(zip(Q1.mouse, Q1.knockout_pct))
KOG = {m: ("CTL" if GROUP[m] == "CTL" else "Lo" if KO[m] < 15 else "Hi") for m in GROUP}
M7 = "m7"
PTEN = [m for m in GROUP if GROUP[m] != "CTL"]
STATS = {}


# ------------------------------------------------------------------------------------------------ every spike
def spikes():
    B = pickle.load(open(os.path.join(DATA, "jeremy_battery_tight.pkl"), "rb"))
    ref = float(B["ref"]["v6"])
    rows = []
    for lab, e in B["events_v6"].items():
        s, hf = np.asarray(e["sink"], float), np.asarray(e["hf"], float)
        x = np.log2(s / ref)
        ok = np.isfinite(x) & np.isfinite(hf) & (s > 0)
        sl, _ic, _a, _b = st.theilslopes(hf[ok], x[ok])            # the menu's es_fit slope (dB per doubling of the sink)
        for a, y in zip(x[ok], (hf - sl * x)[ok]):
            rows.append(dict(lab=lab, g=GROUP[lab], kog=KOG[lab], ls=a, fp=y))
    return pd.DataFrame(rows)


def mixed(df, y, grp, levels):
    """y ~ group + (1 | mouse) on every spike; each pair of groups, t with df = mice - fixed effects."""
    import statsmodels.formula.api as smf
    d = df.copy()
    d["y"] = d[y]
    names = []
    for L in levels[1:]:
        n = "g_" + L.replace("-", "n").replace("+", "p")
        d[n] = (d[grp] == L).astype(float)
        names.append(n)
    fits = []
    for meth in ("lbfgs", "bfgs", "powell", "nm"):
        try:
            m = smf.mixedlm("y ~ " + " + ".join(names), d, groups=d["lab"]).fit(method=meth, reml=True, maxiter=4000)
            if np.all(np.isfinite(m.bse.values[:len(m.fe_params)])):
                fits.append(m)
        except Exception:  # noqa: BLE001
            pass
    conv = [m for m in fits if m.converged] or fits
    m = max(conv, key=lambda m: m.llf)
    dfr = d.lab.nunique() - len(m.fe_params)
    cov = m.cov_params()
    out = {}
    pairs = [(0, 1), (0, 2), (1, 2)]
    for i, j in pairs:
        if i == 0:
            b, se = m.fe_params[names[j - 1]], m.bse[names[j - 1]]
        else:
            a_, b_ = names[i - 1], names[j - 1]
            b = m.fe_params[b_] - m.fe_params[a_]
            se = np.sqrt(cov.loc[a_, a_] + cov.loc[b_, b_] - 2 * cov.loc[a_, b_])
        out[(i, j)] = dict(b=float(b), se=float(se), p=float(2 * st.t.sf(abs(b / se), dfr)), df=int(dfr))
    return out



# ------------------------------------------------------------------------------------------------ v10 helpers
def swarm(xc, ys, xs_in, ys_in, d_in, step_frac=0.55):
    """x positions for points at y values ys around centre xc so that no two markers (diameter d_in inches) overlap;
    xs_in / ys_in: inches per data unit along x / y."""
    order = np.argsort(ys)
    placed, out = [], np.zeros(len(ys))
    step = d_in * step_frac / xs_in
    for i in order:
        y = ys[i]
        for k in [0] + [s * n for n in range(1, 40) for s in (1, -1)]:
            x = xc + k * step
            if all(np.hypot((x - px) * xs_in, (y - py) * ys_in) >= d_in * 1.02 for px, py in placed):
                break
        placed.append((x, y))
        out[i] = x
    return out


def mouse_tests(permouse, groups, levels):
    """the menus' generous per-animal tests (one number per mouse; pstats.two) for every pair of groups."""
    out = {}
    for i in range(len(levels)):
        for j in range(i + 1, len(levels)):
            a = [permouse[m] for m in permouse if groups[m] == levels[i]]
            b = [permouse[m] for m in permouse if groups[m] == levels[j]]
            out[(i, j)] = dict(p=PS.two(a, b), n=(len(a), len(b)), med=(float(np.median(a)), float(np.median(b))))
    return out

# ------------------------------------------------------------------------------------------------ drawing
def violin(ax, x, vals, labs, color, half=0.36, lo_q=0.005, hi_q=0.995):
    """a violin of every spike, each mouse weighted equally (weighted Gaussian KDE)."""
    vals, labs = np.asarray(vals, float), np.asarray(labs)
    n_of = {l: (labs == l).sum() for l in np.unique(labs)}
    w = np.array([1.0 / n_of[l] for l in labs])
    w /= w.sum()
    order = np.argsort(vals)
    cw = np.cumsum(w[order])
    lo, hi = vals[order][np.searchsorted(cw, lo_q)], vals[order][min(np.searchsorted(cw, hi_q), len(vals) - 1)]
    kde = st.gaussian_kde(vals, weights=w)
    yy = np.linspace(lo, hi, 200)
    dd = kde(yy)
    dd = dd / dd.max() * half
    ax.fill_betweenx(yy, x - dd, x + dd, color=color, alpha=0.28, lw=0, zorder=1)
    ax.plot(np.r_[x - dd, (x + dd)[::-1], x - dd[0]], np.r_[yy, yy[::-1], yy[0]], c=color, lw=0.9, alpha=0.9, zorder=1)


def brackets(ax, pairs, top, step, fs=S.NOTE):
    y = top
    for (i, j), r in sorted(pairs.items(), key=lambda t: (abs(t[0][1] - t[0][0]), t[0][0])):
        if not (np.isfinite(r["p"]) and r["p"] < 0.05):
            continue
        ax.plot([i, i, j, j], [y - step * 0.25, y, y, y - step * 0.25], c=S.INK, lw=1.0, clip_on=False)
        ax.text((i + j) / 2, y - step * 0.05, PS.stars(r["p"]), ha="center", va="bottom", fontsize=fs + 1, clip_on=False)
        y += step
    return y


def group_panel(ax, df, col, grp, levels, labels, permouse, transform, scale):
    xs_in, ys_in = scale
    for i, g in enumerate(levels):
        sub = df[df[grp] == g]
        violin(ax, i, sub[col].values, sub.lab.values, GC[g])
        ms = [m for m in permouse if (GROUP if grp == "g" else KOG)[m] == g]
        v = np.array([transform(permouse[m]) for m in ms])
        ax.plot([i - 0.22, i + 0.22], [np.median(v)] * 2, c=S.INK, lw=2.2, zorder=3, solid_capstyle="butt")
        xs = swarm(i, v, xs_in, ys_in, 0.112)
        for m, x, y in zip(ms, xs, v):
            dot_col = C_CTL if GROUP[m] == "CTL" else C_NEG if GROUP[m] == "IED-" else C_POS
            ax.scatter(x, y, s=46 if m == M7 else 58, marker="D" if m == M7 else "o", color=dot_col, edgecolor="white", lw=0.8,
                       zorder=4)
    ax.set_xticks(range(len(levels)))
    ax.set_xticklabels(labels)
    ax.set_xlim(-0.55, len(levels) - 0.45)
    ax.tick_params(axis="x", length=0)


def scatter_ko(ax, permouse, transform):
    ctl = [m for m in permouse if GROUP[m] == "CTL"]
    cx = dict(zip(ctl, swarm(0.0, np.array([transform(permouse[m]) for m in ctl]), *SCATTER_SCALE, 0.112)))
    for m in permouse:
        c = C_CTL if GROUP[m] == "CTL" else C_NEG if GROUP[m] == "IED-" else C_POS
        ax.scatter(cx.get(m, KO[m]), transform(permouse[m]), s=46 if m == M7 else 58, marker="D" if m == M7 else "o", color=c,
                   edgecolor="white", lw=0.8, zorder=4)
    xs = np.array([KO[m] for m in PTEN])
    ys = np.array([transform(permouse[m]) for m in PTEN])
    xx = np.linspace(3, 29.5, 60)
    n_ = len(xs)
    b1, b0 = np.polyfit(xs, ys, 1)
    res = ys - (b0 + b1 * xs)
    s_e = np.sqrt(np.sum(res ** 2) / (n_ - 2))
    se = s_e * np.sqrt(1 / n_ + (xx - xs.mean()) ** 2 / np.sum((xs - xs.mean()) ** 2))
    tq = st.t.ppf(0.975, n_ - 2)
    ax.fill_between(xx, b0 + b1 * xx - tq * se, b0 + b1 * xx + tq * se, color=C_POS, alpha=0.13, lw=0, zorder=1)
    ax.plot(xx, b0 + b1 * xx, c=C_POS, lw=1.8, zorder=2)
    ax.axvline(15, c=S.FAINT, lw=0.9, ls=(0, (2, 2)), zorder=1)
    r_p, p_p = PS.corr(xs, [permouse[m] for m in PTEN])
    r_a, p_a = PS.corr([KO[m] for m in permouse], [permouse[m] for m in permouse])
    ax.text(0.03, 0.98, "PTEN \u03c1 %+.2f, P %s\nall mice \u03c1 %+.2f, P %s" % (r_p, PS.pfmt(p_p), r_a, PS.pfmt(p_a)),
            transform=ax.transAxes, ha="left", va="top", fontsize=S.NOTE, color=S.SOFT, linespacing=1.1)
    ax.set_xlim(-2, 31)
    ax.set_xticks([0, 10, 20, 30])
    return (r_p, p_p), (r_a, p_a)


SCATTER_SCALE = (1.0, 1.0)


def ds_ab():
    global SCATTER_SCALE
    df = spikes()
    sink = dict(zip(Q1.mouse, Q1.sink_control_eq_1))
    fpow = dict(zip(Q1.mouse, Q1.fast_power_at_standard_sink_dB))
    W, H = 14.75, 6.42
    fig = S.figure(W, H)
    x0, w1, w2, gap = 0.98, 3.75, 3.75, 0.5
    w3 = W - x0 - w1 - w2 - 2 * gap - 0.12
    AH = 2.32
    rows = [("ls", sink, np.log2, "DS sink\n(control average = 1)", (np.log2(0.08), np.log2(14)), 0.62, 0.12),
            ("fp", fpow, lambda v: v, "Fast power for a\nstandard sink (dB)", (-1, 41), 3.1, 3.0)]
    for k, (col, permouse, tf, ylabel, ylim, step, y) in enumerate(rows):
        a1 = S.ax_at(fig, x0, y, w1, AH)
        a2 = S.ax_at(fig, x0 + w1 + gap, y, w2, AH)
        a3 = S.ax_at(fig, x0 + w1 + w2 + 2 * gap, y, w3, AH)
        ys_in = AH / (ylim[1] - ylim[0])
        group_panel(a1, df, col, "g", ["CTL", "IED-", "IED+"], ["Control", "IED−", "IED+"], permouse, tf, (w1 / 3.1, ys_in))
        group_panel(a2, df, col, "kog", ["CTL", "Lo", "Hi"], ["Control", "Lo KO", "Hi KO"], permouse, tf, (w2 / 3.1, ys_in))
        SCATTER_SCALE = (w3 / 33.0, ys_in)
        r_ko = scatter_ko(a3, permouse, tf)
        m1 = mouse_tests(permouse, GROUP, ["CTL", "IED-", "IED+"])          # per animal: on the poster
        m2 = mouse_tests(permouse, KOG, ["CTL", "Lo", "Hi"])
        p1 = mixed(df, col, "g", ["CTL", "IED-", "IED+"])                   # spike level: for the readout
        p2 = mixed(df, col, "kog", ["CTL", "Lo", "Hi"])
        STATS[col] = {"per animal": {"IED status": {"%d-%d" % kk: v for kk, v in m1.items()},
                                     "KO level": {"%d-%d" % kk: v for kk, v in m2.items()}},
                      "spike level": {"IED status": {"%d-%d" % kk: v for kk, v in p1.items()},
                                      "KO level": {"%d-%d" % kk: v for kk, v in p2.items()}},
                      "rho PTEN": r_ko[0], "rho all": r_ko[1]}
        for a in (a1, a2, a3):
            a.set_ylim(*ylim)
        top = ylim[1] - step * 1.6
        brackets(a1, m1, top, step)
        brackets(a2, m2, top, step)
        a1.set_ylabel(ylabel, fontsize=S.LABEL)
        for a in (a2, a3):
            a.set_yticklabels([])
        if col == "ls":
            for a in (a1, a2, a3):
                a.set_yticks(np.log2([0.125, 0.25, 0.5, 1, 2, 4, 8]))
                a.axhline(0, c=S.FAINT, lw=0.8, ls=(0, (2, 2)), zorder=0)
            a1.set_yticklabels(["⅛", "¼", "½", "1", "2", "4", "8"])
            a3.set_xticklabels([])
        else:
            for a in (a1, a2, a3):
                a.set_yticks([0, 10, 20, 30])
            a1.set_yticklabels(["0", "10", "20", "30"])
            a3.set_xlabel("PTEN knockout (% of granule cells)", fontsize=S.LABEL)
        for a in (a1, a2, a3):
            a.tick_params(labelsize=S.TICK)
    hs = [Line2D([], [], ls="", marker="o", ms=8, mfc=C_CTL, mec="white", label="Control"),
          Line2D([], [], ls="", marker="o", ms=8, mfc=C_NEG, mec="white", label="PTEN IED−"),
          Line2D([], [], ls="", marker="o", ms=8, mfc=C_POS, mec="white", label="PTEN IED+"),
          Line2D([], [], ls="", marker="D", ms=7, mfc=C_NEG, mec="white", label="m7 (24% KO, no IEDs)"),
          Line2D([], [], ls="", marker="s", ms=10, mfc=(0.6, 0.6, 0.6, 0.28), mec=(0.5, 0.5, 0.5),
                 label="every DS (each mouse weighted equally)")]
    fig.legend(handles=hs, loc="lower center", ncol=5, fontsize=S.NOTE, bbox_to_anchor=(0.53, -0.01), handletextpad=0.3,
               columnspacing=1.3)
    S.save(fig, os.path.join(OUT, "DS_ab10.png"))
    with open(os.path.join(DATA, "ds_ab_stats_v10.json"), "w") as f:
        json.dump(STATS, f, indent=1, default=float)
    for col, d in STATS.items():
        for lev in ("per animal", "spike level"):
            print(col, lev, {g: {k: "%.3g" % v["p"] for k, v in d[lev][g].items()} for g in ("IED status", "KO level")})
    print("DS_ab10")


# ------------------------------------------------------------------------------------------------ CNO, as violins
def cno_events():
    return json.load(open(os.path.join(DATA, "cno_ds_events.json")))


def cno_mixed(ev, session, levels=("CTL", "IED-", "IED+")):
    """spike level: every DS of one session, y ~ group + (1 | mouse)."""
    rows = [dict(lab=l, g=ev["group"][l], val=v) for l in ev[session] for v in ev[session][l]]
    return mixed(pd.DataFrame(rows), "val", "g", list(levels))


def ds_cno():
    q = json.load(open(os.path.join(DATA, "q_fast_rc.json")))["kinds"]["DS"]
    ev = cno_events()
    base, cno = q["base"], q["cno"]
    groups = [("CTL", ["m2", "m21", "m22", "m26", "m59", "m60", "m61"], "Control"), ("IED-", ["m8", "m33"], "IED−"),
              ("IED+", ["m13", "m28", "m5", "m34"], "IED+")]
    W, H = 5.6, 3.6
    fig = S.figure(W, H)
    AH = 2.15
    AW = 4.65
    ax = S.ax_at(fig, 0.8, 0.82, AW, AH)
    ylim = (0, 41)
    xlim = (-0.45, 2 * 1.55 + 0.72 + 0.45)
    xs_in, ys_in = AW / (xlim[1] - xlim[0]), AH / (ylim[1] - ylim[0])
    xpos = {}
    for k, (g, ms, _lab) in enumerate(groups):
        xb, xc = k * 1.55, k * 1.55 + 0.72
        xpos[g] = (xb, xc)
        col = GC[g]
        for x, sess, src in ((xb, "base", base), (xc, "cno", cno)):
            vals = np.concatenate([ev[sess][m] for m in ms])
            labs = np.concatenate([[m] * len(ev[sess][m]) for m in ms])
            violin(ax, x, vals, labs, col, half=0.3)
            ax.plot([x - 0.17, x + 0.17], [np.median([src[m] for m in ms])] * 2, c=S.INK, lw=2.0, zorder=4, solid_capstyle="butt")
        bx = swarm(xb, np.array([base[m] for m in ms]), xs_in, ys_in, 0.09)
        cx = swarm(xc, np.array([cno[m] for m in ms]), xs_in, ys_in, 0.09)
        for m, x1, x2 in zip(ms, bx, cx):
            ax.plot([x1, x2], [base[m], cno[m]], c=col if g != "IED-" else S.PT_NEG_LINE, lw=0.9, alpha=0.8, zorder=3)
            ax.scatter([x1, x2], [base[m], cno[m]], s=30, color=col, edgecolor="white", lw=0.6, zorder=5)
    # per animal (the CNO supplement's tests on one number per mouse): IED+ against control, at baseline and after CNO
    tb, tc, td = (q[k]["IEDpos_vs_CTL"]["p"] for k in ("base_tests", "cno_tests", "diff_tests"))
    y0 = 32.0
    for (xa, xb_), p, y, lab in (((xpos["CTL"][0], xpos["IED+"][0]), tb, y0, "baseline "),
                                 ((xpos["CTL"][1], xpos["IED+"][1]), tc, y0 + 4.0, "after CNO ")):
        ax.plot([xa, xa, xb_, xb_], [y - 0.8, y, y, y - 0.8], c=S.INK, lw=1.0, clip_on=False)
        ax.text((xa + xb_) / 2, y - 0.1, lab + PS.stars(p), ha="center", va="bottom", fontsize=S.SMALL + 0.5, clip_on=False)
    ax.set_xticks([v for g, _ms, _l in groups for v in xpos[g]])
    ax.set_xticklabels(["base", "CNO"] * 3, fontsize=S.SMALL)
    ax.tick_params(axis="x", length=0, pad=2)
    for g, _ms, lab in groups:
        ax.text(np.mean(xpos[g]), -0.16, lab, transform=ax.get_xaxis_transform(), ha="center", va="top", fontsize=S.NOTE,
                color=S.INK if g == "CTL" else S.PT_NEG_LINE if g == "IED-" else S.PT_POS, fontweight="bold")
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_yticks([0, 10, 20, 30])
    ax.set_ylabel("DS fast power (dB)", fontsize=S.NOTE)
    ax.tick_params(axis="y", labelsize=S.SMALL + 1)
    S.text_at(fig, 0.05, 0.03, "IED+ DS fast power stays high after CNO", fontsize=S.NOTE + 1, fontweight="bold")
    S.text_at(fig, 0.05, 0.31, "violins: every DS (each mouse weighted equally); dots: each mouse", fontsize=S.SMALL - 0.5,
              color=S.SOFT)
    S.text_at(fig, 0.05, 0.52, "the change with CNO, IED+ against control: P %.2f" % td, fontsize=S.SMALL - 0.5, color=S.SOFT)
    S.save(fig, os.path.join(OUT, "DS_cno10.png"))
    sb, sc = cno_mixed(ev, "base"), cno_mixed(ev, "cno")
    res = {"per animal": {"base IED+ vs CTL": tb, "cno IED+ vs CTL": tc, "change IED+ vs CTL": td},
           "spike level": {"base": {"%d-%d" % k: v for k, v in sb.items()}, "cno": {"%d-%d" % k: v for k, v in sc.items()}},
           "spike level change (CNO supplement mixed model)": q["events"]}
    json.dump(res, open(os.path.join(DATA, "ds_cno_stats_v10.json"), "w"), indent=1, default=float)
    print("DS_cno10: per animal base %.2g cno %.2g change %.2g; spike level base %s cno %s" % (
        tb, tc, td, {k: "%.2g" % v["p"] for k, v in sb.items()}, {k: "%.2g" % v["p"] for k, v in sc.items()}))


if __name__ == "__main__":
    want = sys.argv[1:] or ["ab", "cno"]
    if "ab" in want:
        ds_ab()
    if "cno" in want:
        ds_cno()
