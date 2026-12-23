"""THE DECOUPLING AT THE PEAK, A STANDALONE FIGURE (12-23).

Same-25 ms-bin r of upper-blade fast power (100-220 Hz) with dentate firing, inside each IED+ mouse, IED+ DSs against
IEDs + BTs, 200 ms before to 100 ms after the peak (from ki31). Left: sorted units; right: multi-unit count.
P in the peak bin (and every bin): is r lower before/at IEDs + BTs than at IED+ DSs? IED/BT and DS labels shuffled
inside each mouse (5,000), r recomputed both groups; two-sided. Also each mouse's r in the peak bin.

  python ki32_peak_decoupling_fig.py -> Menus, etc/IED_State_121826/IED_Peak_Decoupling.pdf + .png,
                                         IED Forms/data/ki_peak_decoupling.json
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
from matplotlib.lines import Line2D  # noqa: E402

warnings.filterwarnings("ignore")
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F_  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
OUTD = os.environ.get("OUTD_OVERRIDE", r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\IED_State_121826")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
MCOL = {"m13": "#1f6f8b", "m28": "#c47a2c", "m5": "#2a9d8f", "m34": "#7a4fa3", "m3": "#c2185b"}
DSC, LUMP, INK, FAINT = "#1f6f8b", "#b2245a", F_.INK, "#b9bec7"
NPERM = 5000
rng = np.random.default_rng(32)
plt.rcParams.update({"font.family": "Arial", "axes.linewidth": 0.5, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
                     "xtick.major.size": 2.0, "ytick.major.size": 2.0, "pdf.fonttype": 42})
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
T = np.load(os.path.join(TRD, "m13_traces.npz"))["t"]
TM = (T > -0.2 - 1e-9) & (T < 0.1 + 1e-9)
TT = T[TM]
U, C, F, K, L = [], [], [], [], []
for lab in IEDP:
    z = np.load(os.path.join(TRD, "%s_mua.npz" % lab))
    U.append(np.load(os.path.join(TRD, "%s_traces.npz" % lab))["cells_dg"].astype(float)[:, TM])
    C.append((np.nan_to_num(z["cross"]).sum(axis=1) / float(z["rate"].sum() * 0.025))[:, TM])
    F.append(np.log10(z["fast_up"] / float(z["fmed"]))[:, TM])
    K.append(E[E.lab == lab].kind.to_numpy())
    L.append(np.array([lab] * len(K[-1])))
U, C, F, K, L = map(np.concatenate, (U, C, F, K, L))
keep = np.isin(K, ["DS", "IED", "BT"])
U, C, F, K, L = U[keep], C[keep], F[keep], K[keep], L[keep]
Y = np.isin(K, ["IED", "BT"])


def rz(v):
    md = np.nanmedian(v)
    mad = 1.4826 * np.nanmedian(np.abs(v - md))
    return ((v - md) / (mad if mad > 0 else np.nanstd(v))).clip(-5, 5)


def zcol(X):
    out = np.zeros_like(X)
    for l in IEDP:
        m = L == l
        for j in range(X.shape[1]):
            out[m, j] = rz(X[m, j])
    return np.nan_to_num(out)


ZF, ZU, ZC = zcol(F), zcol(np.log2(U + 0.25)), zcol(np.log2(C + 0.05))
LI = np.searchsorted(IEDP, L, sorter=np.argsort(IEDP))


def r_groups(zf, zs, y):
    """r inside each mouse (mouse means removed), for y==0 and y==1; vectorized over bins (zf, zs: ev x bins)."""
    out = []
    for g in (False, True):
        m = y == g
        a, b, li = zf[m], zs[m], LI[m]
        n = np.bincount(li, minlength=5)[:, None]
        ma = np.zeros((5, a.shape[1]))
        mb = np.zeros((5, a.shape[1]))
        np.add.at(ma, li, a)
        np.add.at(mb, li, b)
        a = a - (ma / n)[li]
        b = b - (mb / n)[li]
        out.append((a * b).sum(0) / np.sqrt((a * a).sum(0) * (b * b).sum(0)))
    return out[0], out[1]


OUT = {"t": TT.tolist()}
groups = [np.where(L == l)[0] for l in IEDP]
for nm, ZS in (("units", ZU), ("count", ZC)):
    r_ds, r_tg = r_groups(ZF, ZS, Y)
    obs = r_tg - r_ds
    null = np.empty((NPERM, len(TT)))
    yy = Y.copy()
    for i in range(NPERM):
        for g in groups:
            yy[g] = Y[g][rng.permutation(len(g))]
        a, b = r_groups(ZF, ZS, yy)
        null[i] = b - a
    p = (1 + (np.abs(null) >= np.abs(obs)).sum(0)) / (NPERM + 1)
    pm = {}
    j0 = int(np.argmin(np.abs(TT)))
    for l in IEDP:
        for gk, gv in (("ds", False), ("tg", True)):
            m = (L == l) & (Y == gv)
            pm.setdefault(gk, {})[l] = float(np.corrcoef(ZF[m, j0], ZS[m, j0])[0, 1])
    OUT[nm] = {"r_ds": r_ds.tolist(), "r_tg": r_tg.tolist(), "diff": obs.tolist(), "p": p.tolist(),
               "peak": {"r_ds": float(r_ds[j0]), "r_tg": float(r_tg[j0]), "diff": float(obs[j0]), "p": float(p[j0])},
               "per_mouse_peak": pm}
    print(nm, "peak r DS %.2f, IEDs+BTs %.2f, diff %+.2f, P %.4f; per bin P:" % (r_ds[j0], r_tg[j0], obs[j0], p[j0]),
          np.round(p, 4))
json.dump(OUT, open(os.path.join(DATA, "ki_peak_decoupling.json"), "w"), indent=1)

# ---------------------------------------------------------------- the figure
PC = np.load(os.path.join(TRD, "peri_event.npz"))
tp = PC["t"]
zm = (tp > -0.2 - 1e-9) & (tp < 0.1 + 1e-9)


def pstr(p):
    return "P < 0.001" if p < 0.001 else "P = %s" % F_.pnum(p)


fig = plt.figure(figsize=(7.2, 3.85))
W, H = fig.get_size_inches()


def axes(x, y, w, h):
    return fig.add_axes([x / W, 1 - (y + h) / H, w / W, h / H])


NOFRAME = bool(os.environ.get("NOFRAME"))
if not NOFRAME:
    fig.text(0.35 / W, 1 - 0.28 / H, "Fast power and dentate firing come apart inside IEDs and BTs", fontsize=10,
         weight="bold", color=INK, va="top")
if not NOFRAME:
    fig.text(0.35 / W, 1 - 0.55 / H, "Same 25 ms bin, event by event inside each IED+ mouse: r of upper-blade fast power "
         "(100\u2013220 Hz) with dentate firing. Band = 95% interval; P = IEDs + BTs vs IED+ DSs, labels shuffled inside "
         "each mouse (5,000).", fontsize=6.2, color="#374151", va="top", wrap=True)
for k, (nm, ttl) in enumerate((("units", "fast power vs sorted units"), ("count", "fast power vs multi-unit count"))):
    ax = axes(0.75 + k * 2.75, 1.05, 2.15, 1.95)
    ax.axvline(0, color=INK, lw=0.7, ls=(0, (3, 2)))
    ax.axhline(0, color=FAINT, lw=0.6)
    for g, col in (("ds", DSC), ("tg", LUMP)):
        key = "units" if nm == "units" else "count"
        ax.fill_between(tp[zm], PC["r_%s_%s_lo" % (key, g)][zm], PC["r_%s_%s_hi" % (key, g)][zm], color=col,
                        alpha=0.2, lw=0)
        ax.plot(tp[zm], PC["r_%s_%s" % (key, g)][zm], color=col, lw=1.4, marker="o", ms=2.4)
    pk = OUT[nm]["peak"]
    ax.annotate("%s\nIEDs + BTs r %.2f\nIED+ DSs r %.2f" % (pstr(pk["p"]), pk["r_tg"], pk["r_ds"]), xy=(0, pk["r_tg"]),
                xytext=(0.018, pk["r_tg"] - 0.05 if nm == "units" else -0.45), fontsize=6.0, color=INK,
                weight="bold", arrowprops=dict(arrowstyle="-", color="#6b7280", lw=0.5))
    ax.set_xlim(-0.2, 0.1)
    ax.set_ylim(-0.8, 1.0)
    ax.set_title(ttl, fontsize=7, color=INK, weight="bold", pad=4)
    ax.set_xlabel("time from the event peak (s)", fontsize=6.2, color="#4b5563")
    ax.set_ylabel("r, same 25 ms bin, inside each mouse", fontsize=6.2, color="#4b5563")
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)
    ax.tick_params(labelsize=5.8, color="#6b7280", labelcolor="#4b5563")
ax = axes(6.25, 1.05, 0.75, 1.95)
pm = OUT["units"]["per_mouse_peak"]
for l in IEDP:
    ax.plot([0, 1], [pm["ds"][l], pm["tg"][l]], color=MCOL[l], lw=0.9, marker="o", ms=3.2)
ax.axhline(0, color=FAINT, lw=0.6)
ax.set_xlim(-0.4, 1.4)
ax.set_ylim(-0.8, 1.0)
ax.set_xticks([0, 1])
ax.set_xticklabels(["IED+\nDSs", "IEDs\n+ BTs"], fontsize=5.6)
ax.set_title("each mouse,\nunits, peak bin", fontsize=6.4, color=INK, weight="bold", pad=4, linespacing=1.2)
ax.set_ylabel("r inside the mouse", fontsize=6.2, color="#4b5563")
for s_ in ("top", "right"):
    ax.spines[s_].set_visible(False)
ax.tick_params(labelsize=5.8, color="#6b7280", labelcolor="#4b5563")
fig.legend(handles=[Line2D([], [], color=DSC, lw=1.4, marker="o", ms=2.6, label="IED+ DSs (1,677)"),
                    Line2D([], [], color=LUMP, lw=1.4, marker="o", ms=2.6, label="IEDs + BTs (325)"),
                    Line2D([], [], color=INK, lw=0.7, ls=(0, (3, 2)), label="event peak")] +
           [Line2D([], [], color=MCOL[l], lw=0.9, marker="o", ms=3, label=l) for l in IEDP],
           loc="lower left", bbox_to_anchor=(0.7 / W, 0.04), ncol=8, frameon=False, fontsize=5.8, columnspacing=1.0)
if not NOFRAME:
    fig.text(1 - 0.2 / W, 0.012, "5 IED+ mice \u00b7 exploratory, P uncorrected \u00b7 2026-12-23", fontsize=5.2,
         color=FAINT, ha="right")
if NOFRAME:
    fig.savefig(os.path.join(OUTD, "IED_Peak_Decoupling_panels.pdf"))
else:
    fig.savefig(os.path.join(OUTD, "IED_Peak_Decoupling.pdf"))
    fig.savefig(os.path.join(OUTD, "IED_Peak_Decoupling.png"), dpi=220)
print("written")
