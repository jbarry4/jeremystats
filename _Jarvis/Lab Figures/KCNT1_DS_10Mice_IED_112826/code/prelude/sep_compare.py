"""DS1/DS2 separation, 11-28 run (PTEN border, automatic band, CSC 43 raw) vs now (KCNT1 border, hand bands, CSC 43 filled).
Light: reads the two prelude.pkl files and draws one PNG.  python sep_compare.py"""
import os
import pickle
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

H = os.path.dirname(os.path.abspath(__file__))
NEW = pickle.load(open(os.environ.get("SEP_NEW", os.path.join(H, "prelude.pkl")), "rb"))["halo"]
OLD = pickle.load(open(os.environ.get("SEP_OLD", os.path.join(H, "..", "..", "..", "KCNT1_DS_10Mice_112826", "code", "prelude", "prelude.pkl")), "rb"))["halo"]
TAG_OLD = os.environ.get("SEP_TAG_OLD", "11-28 run (PTEN border, automatic band, contact 43 raw)")
TAG_NEW = os.environ.get("SEP_TAG_NEW", "now (KCNT1 border, your bands, contact 43 filled)")
ORDER = ["m526", "m531", "m1619", "m530", "m576", "m1606", "m1609", "m306", "m1603", "m1604"]
GC = {"WT": "#555555", "Het": "#c07a00", "Hom": "#b0303a"}
UM = 20.0


def si(r):
    return r.get("winner_si") if r.get("winner") else None


def ntypes(r):
    t = r.get("types", {})
    return [int(np.sum(t.get(k, []))) if np.ndim(t.get(k, 0)) else int(t.get(k, 0)) for k in ("ds1", "ds2", "ds3")]


fig = plt.figure(figsize=(17, 13))
gs = fig.add_gridspec(3, 6, height_ratios=[1.1, 1, 1], hspace=0.45, wspace=0.35)
ax = fig.add_subplot(gs[0, :])
x = np.arange(len(ORDER))
for i, lab in enumerate(ORDER):
    o, n = si(OLD[lab]), si(NEW[lab])
    g = NEW[lab]["group"]
    if o is not None:
        ax.plot(i - 0.12, o, "o", ms=10, mfc="white", mec=GC[g], mew=2)
    if n is not None:
        ax.plot(i + 0.12, n, "o", ms=11, color=GC[g])
    if o is not None and n is not None:
        ax.annotate("", (i + 0.12, n), (i - 0.12, o), arrowprops=dict(arrowstyle="->", color=GC[g], lw=1.5))
    ax.text(i, -0.07, "old %s\nnow %s" % ("-" if o is None else "%.2f" % o, "none" if n is None else "%.2f" % n), ha="center", va="top", fontsize=8)
ax.axhline(0.45, ls="--", color="#2a6fb0", lw=1)
ax.text(len(ORDER) - 0.5, 0.46, "separable (0.45)", color="#2a6fb0", ha="right", va="bottom", fontsize=9)
ax.set_xticks(x)
ax.set_xticklabels(["%s\n%s" % (l, NEW[l]["group"]) for l in ORDER])
ax.set_ylim(-0.25, 1)
ax.set_ylabel("best DS1/DS2 separation index")
ax.set_title("DS1 vs DS2 separation per mouse, Halo set.  Open = " + TAG_OLD + ".  Filled = " + TAG_NEW, fontsize=10)

for s in ("top", "right"):
    ax.spines[s].set_visible(False)

# mean CSD at the DS peak, DS1 vs DS2, old (thin) vs new (thick), per mouse
for k, lab in enumerate(ORDER):
    a = fig.add_subplot(gs[1 + k // 5, k % 5 if k < 5 else k - 5])
    for src, lw, al, tag in ((OLD[lab], 1, 0.45, "old"), (NEW[lab], 2.2, 1, "now")):
        for key, c in (("mean_csd_peak_ds1", "#2a6fb0"), ("mean_csd_peak_ds2", "#d0442c")):
            v = src.get(key)
            if v is None or not np.all(np.isfinite(v)):
                continue
            a.plot(v, np.arange(64) + 1, color=c, lw=lw, alpha=al)
    lo, hi = NEW[lab]["band"]
    a.axhspan(lo + 1, hi + 1, color="#2a6fb0", alpha=0.06)
    a.axhline(43, color="#888", lw=0.6, ls=":")
    a.axvline(0, color="#999", lw=0.5)
    a.set_ylim(hi + 4, lo - 2)
    o, n = si(OLD[lab]), si(NEW[lab])
    a.set_title("%s %s   %s -> %s" % (lab, NEW[lab]["group"], "-" if o is None else "%.2f" % o, "none" if n is None else "%.2f" % n), fontsize=9)
    a.tick_params(labelsize=7)
    if k % 5 == 0:
        a.set_ylabel("contact (band shaded; dotted = 43)", fontsize=8)
fig.text(0.5, 0.035, "Bottom rows: mean CSD at the DS peak inside each recording's band. Blue DS1, red DS2.  Thin, faded = " + TAG_OLD.split(" (")[0] + "; thick = " + TAG_NEW.split(" (")[0] + ".  "
         "Sinks are negative (left).  A recording with no line for 'now' has no DS1/DS2 split (one type under 5 events).", ha="center", fontsize=9)
out = os.environ.get("SEP_OUT", os.path.join(H, "..", "..", "sep_compare.png"))
fig.savefig(out, dpi=110, bbox_inches="tight")
print(os.path.abspath(out))
