"""THE ACTIVE DENTATE BEFORE THE EVENT, A DRESSED FIGURE (12-23): MUA report page 2a with the E1 P values.

  python ki34_mua_e1_fig.py -> Menus, etc/IED_State_121826/IED_MUA_TimeCourse.pdf + .png
"""
import json
import os
import sys
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

warnings.filterwarnings("ignore")
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F_  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
OUTD = os.environ.get("OUTD_OVERRIDE", r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\IED_State_121826")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
MCOL = {"m13": "#1f6f8b", "m28": "#c47a2c", "m5": "#2a9d8f", "m34": "#7a4fa3", "m3": "#c2185b"}
WTC, DSC, LUMP, INK, FAINT, E1C = "#8a919e", "#1f6f8b", "#b2245a", F_.INK, "#b9bec7", "#fde68a"
GRP = [("wt", "WT DSs (7 mice, 1,857)", WTC), ("ds", "IED+ DSs (5 mice, 1,677)", DSC),
       ("tg", "IEDs + BTs (5 mice, 325)", LUMP)]
plt.rcParams.update({"font.family": "Arial", "axes.linewidth": 0.5, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
                     "xtick.major.size": 2.0, "ytick.major.size": 2.0, "pdf.fonttype": 42})
C = np.load(os.path.join(TRD, "mua_sum_curves.npz"))
BP = json.load(open(os.path.join(DATA, "ki_e1_pooled.json")))
T = C["t"]
win = (T >= -2.0) & (T <= -0.02)


def box(v, k=4):
    return np.convolve(v, np.ones(k) / k, mode="same")


def P(p):
    return "< 0.001" if p < 0.001 else F_.pnum(p)


def draw(fig, x0, y0, w, scale=1.0):
    """The three time courses; under each, the pooled E1 P values (ki35, the test as the curves are drawn)."""
    W, H = fig.get_size_inches()

    def axes(x, y, ww, hh):
        return fig.add_axes([x / W, 1 - (y + hh) / H, ww / W, hh / H])
    hs = [Line2D([], [], color=c, lw=1.6, label=n) for _, n, c in GRP]
    hs += [Patch(color=E1C, alpha=0.55, label="E1, 500\u2013300 ms"),
           Patch(color="#e5e7eb", label="fast window, 130\u201330 ms"),
           Line2D([], [], color=FAINT, lw=0.6, ls=(0, (2, 2)), label="session rate")]
    fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(x0 / W, 1 - y0 / H), ncol=6, frameon=False,
               fontsize=5.6 * scale, columnspacing=1.0)
    pw = (w - 0.45) / 3
    y1 = y0 + 0.5
    h1, h2 = 1.85, 1.25
    PARTS = (("all", "all dentate contacts"), ("up", "upper-blade contacts"), ("lo", "lower-blade contacts"))
    for k, (part, ttl) in enumerate(PARTS):
        ax = axes(x0 + 0.45 + k * pw, y1, pw - 0.4, h1)
        ax.axvspan(-0.5, -0.3, color=E1C, alpha=0.55, lw=0, zorder=0)
        ax.axvspan(-0.13, -0.03, color="#e5e7eb", alpha=0.9, lw=0, zorder=0)
        lo_, hi_ = [], []
        for g, nm, col in GRP:
            mu = box(C["v2_cnt%s_%s" % (part, g)])
            a_, b_ = box(C["v2_cnt%s_%s_lo" % (part, g)]), box(C["v2_cnt%s_%s_hi" % (part, g)])
            ax.fill_between(T[win], a_[win], b_[win], color=col, alpha=0.18, lw=0)
            ax.plot(T[win], mu[win], color=col, lw=1.4)
            lo_.append(a_[win].min())
            hi_.append(b_[win].max())
        ax.axhline(0, color=FAINT, lw=0.6, ls=(0, (2, 2)))
        ax.set_xlim(-2.0, 0)
        ax.set_ylim(min(lo_) - 0.05, max(hi_) + 0.08)
        ax.set_title(ttl, fontsize=6.6 * scale, color=INK, weight="bold", pad=3)
        ax.set_xlabel("time before the event peak (s)", fontsize=5.8 * scale, color="#4b5563")
        ax.set_ylabel("crossings vs session rate (log2)", fontsize=5.6 * scale, color="#4b5563")
        for s_ in ("top", "right"):
            ax.spines[s_].set_visible(False)
        ax.tick_params(labelsize=5.0 * scale, color="#6b7280", labelcolor="#4b5563")
        b = BP[part]
        ty = y1 + h1 + 0.36
        for j, (col2, key, nm) in enumerate(((DSC, "tg_vs_ds", "IED+ DSs"), (WTC, "tg_vs_wt", "WT DSs"))):
            r = b[key]
            fig.text((x0 + 0.45 + k * pw) / W, 1 - (ty + j * 0.3) / H,
                     "E1, IEDs + BTs vs %s: P %s\n(\u00d7%.2f the mean; %d vs %d events, pooled)"
                     % (nm, P(r["p_perm"]), r["ratio"], r["n_a"], r["n_b"]),
                     fontsize=5.3 * scale, color=col2, weight="bold", va="top", linespacing=1.25)
    return y1 + h1 + 0.36 + 0.62


if __name__ == "__main__" and os.environ.get("NOFRAME"):
    # panels only (no title, no caption), for the Greatest Hits report
    fig = plt.figure(figsize=(8.0, 3.35))
    draw(fig, 0.05, 0.02, 7.9)
    fig.savefig(os.path.join(OUTD, "IED_MUA_TimeCourse_panels.pdf"))
    print("written panels")
elif __name__ == "__main__":
    fig = plt.figure(figsize=(8.0, 4.0))
    H_ = 4.0
    fig.text(0.3 / 8.0, 1 - 0.15 / H_, "Before IEDs + BTs the dentate is more active than before the same mice's DSs",
             fontsize=10, weight="bold", color=INK, va="top")
    y = draw(fig, 0.3, 0.5, 7.6)
    fig.text(0.3 / 8.0, 1 - y / H_,
             "Multi-unit threshold crossings on the dentate contacts, mean against the session rate (log2), 100 ms running "
             "mean, band = 1 SE.\nP at E1, pooled as drawn: each event's mean count against the session rate over 500\u2013300 ms; "
             "log2 of one group's mean minus the other's, events of all mice together, labels shuffled across events (20,000). "
             "Exploratory, uncorrected.",
             fontsize=5.4, color="#374151", va="top")
    fig.savefig(os.path.join(OUTD, "IED_MUA_TimeCourse.pdf"))
    fig.savefig(os.path.join(OUTD, "IED_MUA_TimeCourse.png"), dpi=220)
    print("written")
