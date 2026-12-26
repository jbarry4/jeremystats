"""Shared data and panels for the PTEN vs control DS battery menu (12-14). Pages are built by bm_pages_*.py.

Data: bat0_events.py (data/bat_events.pkl, data/bat_psth.npz) and bat1_battery.py (data/bat_permouse.csv,
data/bat_results.csv). Drawing: bat_fig.py (the story menus' house style).
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats as st

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bat_fig as F  # noqa: E402

D = os.path.join(os.path.dirname(HERE), "data")
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\DS_PTEN_vs_CTL_Menu_121426"
PAGES = os.path.join(OUT, "pages")
EV = pd.read_pickle(os.path.join(D, "bat_events.pkl"))
PER = pd.read_csv(os.path.join(D, "bat_permouse.csv"), index_col=0)
RES = pd.read_csv(os.path.join(D, "bat_results.csv")).set_index("measure")
PS = np.load(os.path.join(D, "bat_psth.npz"))
CTL = ["m26", "m61", "m60", "m59", "m22", "m21", "m2"]
PTEN = sorted(["m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"], key=lambda l: F.ko(l))
LABS = CTL + PTEN
REF = float(np.mean([np.nanmedian(EV[EV.lab == l].deep_amp) for l in CTL]))     # control average deepest sink = 1
UG = np.linspace(-0.6, 1.6, 89)
TX = 5.95                     # the text column's left edge (in)
TW = 2.05                     # its width


def ev(lab, types=(1, 2, 3)):
    d = EV[EV.lab == lab]
    return d[d.type.isin(types)]


def vals(measure):
    return {l: float(PER.loc[l, measure]) for l in LABS}


def r(measure):
    return RES.loc[measure]


def P(p):
    return F.pstr(p)


def uprofile(lab, types=(1, 2, 3), scale=True):
    """the mouse's mean CSD at the DS peak on the blade-to-blade axis u (0 = its upper DS sink, 1 = its lower), on
    the common scale (control average deepest sink = 1)."""
    at0 = PS["at0|" + lab].astype(float)
    u = PS["u|" + lab]
    t = EV[EV.lab == lab].type.to_numpy()
    m = at0[np.isin(t, types)].mean(axis=0)
    o = np.argsort(u)
    y = np.interp(UG, u[o], m[o], left=np.nan, right=np.nan)
    return y / REF if scale else y


UC = np.load(os.path.join(D, "bat_ucos.npz"))


def time_courses(lab, types=(1,)):
    """mean sink time course (sink up, common scale) at each DS's own upper- and lower-blade sink contact."""
    import sigcommon as C
    from drift1_estimate import correct
    r_ = C.R[lab]
    dr = np.load(os.path.join(D, "drift1.npz"))["d|" + lab]
    X = np.moveaxis(C.dsdata.fill_bad(np.moveaxis(np.asarray(r_.csd, float), 1, -1), list(r_.bad_rows)), -1, 1)
    X = correct(X, dr) * 2.5 / REF
    L = r_.landmarks
    span = L["L"] - L["U"]
    d = EV[EV.lab == lab]
    sel = np.flatnonzero(d.type.isin(types).to_numpy())
    up, lo = [], []
    for e in sel:
        ru, rl = d.up_pos.iloc[e], d.lo_pos.iloc[e]
        if np.isfinite(ru) and np.isfinite(rl):
            up.append(-X[e, int(round(L["U"] + ru * span))])
            lo.append(-X[e, int(round(L["U"] + rl * span))])
    return np.asarray(r_.t_ms, float), np.array(up), np.array(lo)


def single_case(ax, measure, ylabel, log=False, names=True, fmt="%.2g", order=None):
    """Each PTEN mouse alone against the 7 controls: the controls' 95% single-case band (Crawford & Howell: where a new
    control would fall), each PTEN mouse in knockout order, a star where its own P < 0.05."""
    v = vals(measure)
    f = (lambda x: np.log2(x)) if log else (lambda x: x)
    fi = (lambda x: 2.0 ** x) if log else (lambda x: x)
    c = np.array([f(v[l]) for l in CTL if np.isfinite(v[l])])
    n = c.size
    m, s = c.mean(), c.std(ddof=1)
    half = st.t.ppf(0.975, n - 1) * s * np.sqrt(1 + 1.0 / n)
    order = order or PTEN
    if log:
        ax.set_yscale("log")
    ax.axhspan(fi(m - half), fi(m + half), color="#e9ebee", zorder=0, lw=0)
    ax.axhline(fi(m), color=F.FAINT, lw=0.7, zorder=1)
    rng = np.random.RandomState(4)
    xs = (rng.rand(len(CTL)) - 0.5) * 0.36
    for x, l in zip(xs, CTL):
        if np.isfinite(v[l]):
            F.mouse_dot(ax, x, v[l], l)
    rr = r(measure)
    pts = []
    for k, l in enumerate(order):
        x = k + 1.2
        if not np.isfinite(v[l]):
            continue
        F.mouse_dot(ax, x, v[l], l, s=30 if l != "m7" else 34)
        p = rr.get("ch_" + l, np.nan)
        if np.isfinite(p) and p < 0.05:
            pts.append((x, v[l], F.stars(p)))
    F.note_y(ax, [v[l] for l in LABS if np.isfinite(v[l])] + [fi(m - half), fi(m + half)])
    ax._stars = pts
    ax.set_xticks([0] + [k + 1.2 for k in range(len(order))])
    ax.set_xticklabels(["%d\ncontrols" % n] + ["%s\n%.0f%%" % (l, F.ko(l)) for l in order], fontsize=5.8)
    ax.tick_params(axis="x", length=0)
    ax.set_xlim(-0.55, len(order) + 0.75)
    ax.set_ylabel(ylabel)
    return m, half


def draw_stars(fig):
    """stars for single-case panels, once the limits are final (called after F.finish via save)."""
    for ax in fig.axes:
        for x, y, s in getattr(ax, "_stars", []):
            ax.annotate(s, (x, y), xytext=(0, 4.5), textcoords="offset points", ha="center", va="bottom", fontsize=6.6,
                        color=F.INK, zorder=7)


def either_panel(ax, measure, log=False, ylabel="distance from the\ncontrol center (robust z)"):
    """|robust z| of each mouse against the controls' median and MAD (a control against the other six)."""
    v = vals(measure)
    f = (lambda x: np.log2(x)) if log else (lambda x: x)

    def rz(x, ref):
        ref = np.asarray(ref, float)
        md = np.median(ref)
        sd = 1.4826 * np.median(np.abs(ref - md))
        sd = sd if sd > 0 else np.std(ref, ddof=1)
        return abs(x - md) / sd
    cl = [l for l in CTL if np.isfinite(v[l])]
    z = {l: rz(f(v[l]), [f(v[q]) for q in cl if q != l]) for l in cl}
    c = np.array([f(v[l]) for l in cl])
    z.update({l: rz(f(v[l]), c) for l in PTEN if np.isfinite(v[l])})
    grp = {l: ("CTL" if l in CTL else "PTEN") for l in z}
    F.dots(ax, z, grp, ["CTL", "PTEN"], xlabels=["Control", "PTEN"], ylabel=ylabel, log=False)
    F.defer_brackets(ax, [(0, 1, float(r(measure).either_p))])
    return z


def ecdf(ax, col, types=(1, 2, 3), transform=None, mice=None, xlabel="", log=False, lw=1.0, label_mice=()):
    """Every DS of every mouse as an ECDF: controls thin gray, PTEN in their colors."""
    tf = transform or (lambda x: x)
    for l in (mice or LABS):
        x = tf(ev(l, types)[col].to_numpy(float))
        x = np.sort(x[np.isfinite(x)])
        if x.size < 5:
            continue
        y = np.arange(1, x.size + 1) / x.size
        if l in CTL:
            ax.step(x, y, where="post", color=F.C_CTL, lw=0.7, alpha=0.75, zorder=2)
        else:
            ax.step(x, y, where="post", color=F.color_of(l), lw=lw, zorder=3, ls="--" if l == "m7" else "-")
            if l in label_mice:
                k = int(0.5 * x.size)
                F.defer_labels(ax, [(x[k], y[k])], [l])
    if log:
        ax.set_xscale("log")
    ax.set_ylim(0, 1.02)
    ax.set_ylabel("share of the mouse's DSs below x")
    ax.set_xlabel(xlabel)


def text_column(fig, y0, blocks):
    """The right-hand narrative: [(heading, text)]."""
    y = y0
    for h, t in blocks:
        F.put(fig, TX, y, h, TW, size=8.2, weight="bold")
        y += 0.2
        y += F.put(fig, TX, y, t, TW, size=6.9, color="#333333", line=1.32) + 0.2
    return y


def save(fig, name):
    os.makedirs(PAGES, exist_ok=True)
    F.finish(fig)
    draw_stars(fig)
    fig.savefig(os.path.join(PAGES, name + ".png"), dpi=300)
    fig.savefig(os.path.join(PAGES, name + ".pdf"), dpi=600)
    import matplotlib.pyplot as plt
    plt.close(fig)
    print(name, flush=True)


def kpos(x, y, s, fig, size=7.5):
    F.put(fig, x, y, s, 5.3, size=size, weight="bold")
