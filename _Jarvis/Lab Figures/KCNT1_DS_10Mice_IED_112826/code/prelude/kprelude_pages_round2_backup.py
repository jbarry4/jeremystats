"""KCNT1 dentate spikes, 10 mice: the prelude. What the three steps inside Jarvis made (Root Canal, X-ray, Extraction
Room) for every mouse, and which DS1 / DS2 classifier won in each recording, drawn as the PTEN quality-check pages were.

  python kprelude_pages.py      (reads prelude.pkl and qc/*.png beside it; writes OUT/pages and the merged PDF)
"""
import os
import pickle
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "menus"))
os.environ.setdefault("KBAT", os.path.join(HERE, "..", "battery"))
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import FixedFormatter, FixedLocator, NullFormatter, PercentFormatter  # noqa: E402

plt.rcParams.update({"font.family": "Arial", "font.size": 6.5, "axes.linewidth": 0.6, "xtick.major.width": 0.6,
                     "ytick.major.width": 0.6, "xtick.major.size": 2.5, "ytick.major.size": 2.5, "axes.spines.top": False,
                     "axes.spines.right": False, "pdf.fonttype": 42})
D = pickle.load(open(os.path.join(HERE, "prelude.pkl"), "rb"))
OUT = os.environ.get("KOUT", os.path.join(HERE, "out"))
PAGES = os.path.join(OUT, "prelude_pages")
os.makedirs(PAGES, exist_ok=True)
DATE = "2026-11-28"
INK, SOFT, FAINT, GRID = "#1d2433", "#5a6273", "#9aa1ad", "#e6e8ec"
GCOL = {"WT": "#8c8c8c", "Het": "#e08a1e", "Hom": "#6a3d9a"}
KCOL = {"DS": "#2f6db5", "BT": "#8e44ad", "IED": "#d62728", "outside": "#b0b0b0"}
KWORD = {"DS": "DS", "BT": "BT (borderline transient)", "IED": "IED class", "outside": "outside both"}
CSD_CMAP = LinearSegmentedColormap.from_list("csd", ["#0B3C7A", "#2F79B9", "#A9CCE6", "#FAFAFA", "#F0B49A", "#CC4B37", "#7A0F1C"])
LABS, GENO, SEX = D["labs"], D["geno"], D["sex"]
H, S = D["halo"], D["strict"]
# Round 2 (2026-11-28 night): the KCNT1 IED border (87 curated Hom IEDs), the user's hand-drawn bands, and contacts 42 and 43
# made again from 40, 41, 44 and 45 in every read. Beside it: round 1 (the same, but contact 43 alone made again; the user's
# review found a faint false sink left at 42 / 43) and the 11-28 run as recorded (for each contact's gain before any rebuild).
D43 = pickle.load(open(os.path.join(HERE, "prelude_round1.pkl"), "rb"))
H43 = D43["halo"]
_RAW = os.path.join(HERE, "..", "..", "..", "KCNT1_DS_10Mice_112826", "code", "prelude", "prelude.pkl")
HRAW = pickle.load(open(_RAW, "rb"))["halo"]
FLOOR = [l for l in LABS if (H.get(l) or {}).get("types") and min(H[l]["types"]["ds1"], H[l]["types"]["ds2"]) < 5]
QC = {"halo": os.path.join(HERE, "qc", "DS1_DS2_classification_Halo.pdf"), "strict": os.path.join(HERE, "qc", "DS1_DS2_classification_Strict.pdf")}
from pypdf import PdfReader, PdfWriter  # noqa: E402
QCN = {k: len(PdfReader(v).pages) for k, v in QC.items()}
KIND = {"ds": "DS", "halo_ds": "DS", "both": "BT", "halo_amb": "BT", "pspike": "IED", "halo_pspike": "IED", "neither": "outside"}
import pandas as pd  # noqa: E402
rc = pd.DataFrame(D["rc"])
rc["kind"] = rc["cls"].map(KIND).fillna("outside")
NAMES = {"bite": "Bite line", "pca": "PCA", "pca_gap": "PCA + gap", "delta": "Delta", "delta_mid": "Delta middle",
         "pca_gmm_line": "PCA mixture, line", "pca_gmm_curve": "PCA mixture, curve", "opt_line": "Index-optimized, line",
         "opt_curve": "Index-optimized, curve"}
ROWW = {"": "both sinks", "_top": "upper sink", "_bottom": "lower sink"}
CLF = ["bite", "bite_top", "bite_bottom", "pca", "pca_top", "pca_bottom", "pca_gap", "pca_gap_top", "pca_gap_bottom", "delta", "delta_top",
       "delta_bottom", "delta_mid", "delta_mid_top", "delta_mid_bottom", "pca_gmm_line", "pca_gmm_curve", "opt_line", "opt_curve"]


def clf_name(k):
    for b in sorted(NAMES, key=len, reverse=True):
        if k.startswith(b):
            suf = k[len(b):]
            return NAMES[b] + ("" if b.startswith(("pca_gmm", "opt_")) else ", " + ROWW.get(suf, suf))
    return k


def wrap(text, width_in, size):
    import textwrap
    cpl = max(10, int(width_in * 72.0 / (size * 0.50)))
    out = []
    for para in str(text).split("\n"):
        out += textwrap.wrap(para, cpl) or [""]
    return "\n".join(out)


def put(fig, x, y, text, w, size=7.0, color=INK, weight="normal", style="normal"):
    s = wrap(text, w, size)
    fig.text(x / 8.5, 1 - y / 11, s, fontsize=size, color=color, weight=weight, va="top", ha="left", style=style, linespacing=1.25)
    return (s.count("\n") + 1) * size * 1.25 / 72.0


def ax_in(fig, x, y, w, h, **kw):
    return fig.add_axes([x / 8.5, 1 - (y + h) / 11, w / 8.5, h / 11], **kw)


def head(fig, x, y, s, title, w=7.3):
    fig.text(x / 8.5, 1 - y / 11, s, fontsize=8.5, weight="bold", va="bottom", ha="left", color=INK)
    fig.text((x + 0.17) / 8.5, 1 - y / 11, wrap(title, w - 0.2, 7.4), fontsize=7.4, weight="bold", va="bottom", ha="left", color=INK)


_N = [0]


def new_page(kicker, title):
    fig = plt.figure(figsize=(8.5, 11))
    _N[0] += 1
    put(fig, 0.5, 0.42, kicker, 7.5, size=7, color=GCOL["Hom"], weight="bold")
    h = put(fig, 0.5, 0.62, title, 7.5, size=12.5, weight="bold")
    fig.text(1 - 0.5 / 8.5, 1 - 10.72 / 11, "%d" % _N[0], fontsize=6.5, color=FAINT, ha="right", va="bottom")
    fig.text(0.5 / 8.5, 1 - 10.72 / 11, "KCNT1 dentate spikes, 10 mice · the prelude: Root Canal, X-ray, Extraction Room · %s" % DATE,
             fontsize=6.5, color=FAINT, ha="left", va="bottom")
    return fig, 0.62 + h + 0.15


def save(fig, name):
    fig.savefig(os.path.join(PAGES, name + ".png"), dpi=220)
    fig.savefig(os.path.join(PAGES, name + ".pdf"))
    plt.close(fig)


def amp_axis(ax, ticks):
    """A log amplitude axis labeled in plain microvolts (200, 500, 1,000), not powers of ten."""
    t = list(ticks)                          # matplotlib draws only those inside the final limits
    ax.xaxis.set_major_locator(FixedLocator(t))
    ax.xaxis.set_major_formatter(FixedFormatter(["{:,}".format(v) for v in t]))
    ax.xaxis.set_minor_formatter(NullFormatter())


def dot_legend(ax, items, **kw):
    """A legend whose dots are all one size, whatever size each class is drawn at."""
    hs = [Line2D([], [], marker="o", ls="", ms=4.2, color=c, mew=0) for _, c in items]
    ax.legend(hs, [t for t, _ in items], frameon=False, handletextpad=0.2, **kw)


def counts(wf, lab):
    h = rc[(rc.wf == wf) & (rc.lab == lab)]
    k = h["kind"].value_counts().to_dict()
    return {c: int(k.get(c, 0)) for c in ("DS", "BT", "IED", "outside")}


# ============================================================================ 1 cover and the table
fig, y = new_page("KCNT1 DENTATE SPIKES · 10 MICE · THE PRELUDE",
                  "What Root Canal, X-ray and the Extraction Room made for each of the ten KCNT1 mice, and which way of "
                  "telling DS1 from DS2 won in each recording")
ids = D.get("ids") or {}
y += put(fig, 0.5, y, "Every KCNT1 mouse whose Lock is done (2026-11-27) except m310 s2, which you asked to leave out: 3 WT, 4 Het and 3 Hom "
         "(Y796H). One baseline recording a mouse: its pooled (Incisor + Doppler) Event Bank entry at its newest version, which is "
         "Lock's in all ten. All ten recordings use one channel map, the Cambridge H3's (a single line of 64 contacts, 20 µm apart; "
         "checked on every CSC header). The steps and their settings are PTEN's (Beyond Lock Steps/PIPELINE_PTEN.md) with three "
         "changes you made on 2026-11-28: the IED border is KCNT1's own, drawn around the 87 Hom IEDs you kept in round 3 of the "
         "hand sort (Snap, 5% grace); each recording's depth band was set by hand (bands.html), ignoring the middle sink in six "
         "WT and Het mice; and contacts 42 and 43, which read low on the H3, are made again in every read from contacts 40, 41, "
         "44 and 45 (a cubic through them). Root Canal still measures every event with PTEN's Optimized parameters, and the DS "
         "border is still drawn around the WT events (Snap, 5% and 10% grace).", 7.5, size=7.2) + 0.12
rows = []
for l in LABS:
    ch, cs = counts("halo", l), counts("strict", l)
    hh = H.get(l, {})
    ty = hh.get("types") or {}
    rows.append([l, GENO[l], SEX[l], D["session"][l], D["date"][l], "%d" % sum(ch.values()), "%d" % ch["DS"], "%d" % ch["BT"], "%d" % ch["IED"],
                 "%d" % ch["outside"], "%d" % cs["DS"], "%d" % hh.get("n", 0),
                 clf_name(hh.get("winner_of")) if hh.get("winner") else "none (under 20 events)" if hh.get("n", 0) < 20 else "none",
                 ("%.2f" % hh["winner_si"] + (" *" if l in FLOOR else "")) if hh.get("winner_si") is not None else "",
                 "%d / %d / %d" % (ty.get("ds1", 0), ty.get("ds2", 0), ty.get("ds3", 0)) if ty else ""])
cols = ["Mouse", "Geno-\ntype", "Sex", "Ses-\nsion", "Recorded", "Lock\nevents", "Halo\nDS", "BT", "IED\nclass", "Out-\nside",
        "Strict\nDS", "Room\nevents", "Winning DS1/DS2 classifier", "Index\n(no DS3)", "DS1 / DS2 / DS3"]
xs = [0.5, 0.95, 1.33, 1.62, 1.92, 2.55, 2.95, 3.3, 3.58, 3.92, 4.27, 4.66, 5.1, 6.62, 7.12]
for x, c in zip(xs, cols):
    fig.text(x / 8.5, 1 - (y + 0.22) / 11, c, fontsize=6.0, weight="bold", color=SOFT, va="bottom", ha="left", linespacing=1.1)
y += 0.3
for r in rows:
    fig.add_artist(Rectangle((0.5 / 8.5, 1 - (y + 0.16) / 11), 7.5 / 8.5, 0.005 / 11, color=GRID, transform=fig.transFigure))
    for x, v in zip(xs, r):
        fig.text(x / 8.5, 1 - (y + 0.12) / 11, v, fontsize=6.0, color=GCOL[r[1]] if x == xs[1] else INK, va="bottom", ha="left",
                 weight="bold" if x == xs[0] else "normal")
    y += 0.2
y += 0.15
y += put(fig, 0.5, y, "Halo and Strict.  The Halo set (the main one) keeps every event inside the 5%% DS border plus those its halo gives to "
         "the DS side (reach 2, margin 1.5); the Strict set (the check) keeps only those inside the 10%% border. BT: inside both "
         "borders, or in a halo with no clear side ('Twilight Zone' in the app). IED class: inside the KCNT1 IED border only, or given "
         "to it by its halo ('P-spike' in the app). Room events: the Halo set's events in the Extraction Room (KCNT1 room version "
         "%s). Winning classifier: the one dsdata picks by PTEN's rule (the best eligible room classifier, the best one on the PCA "
         "plane and the index-optimized curve; the one whose DS1 and DS2 separate best once DS3 is taken out). The separation "
         "index is 1 minus the mean sink overlap between types over the mean overlap within types: 0, the two types are one cloud; "
         "1, they never overlap. In PTEN, 6 of 17 recordings had an index of 0.45 or more." % ids.get("room_v_halo", "?"), 7.5, size=6.4,
         color=SOFT) + 0.12
y += put(fig, 0.5, y, "What is in Jarvis.  Root Canal pools %s (WT) and %s (all ten); DS borders %s (5%%) and %s (10%%); the Halo set %s "
         "(run v%s) and the Strict set %s (run v%s), banked as Root Canal bundles %s and %s; X-ray Many folders %s (Halo) and %s "
         "(Strict); the Extraction Room 'Dentate Spike KCNT1' (%s), versions %s (Halo) and %s (Strict). Every heavy read ran on the "
         "VACC from read-only copies of the recordings; nothing was written to netfiles." % (
             ids.get("pool_wt"), ids.get("pool_all"), ids.get("ds5"), ids.get("ds10"), ids.get("halo"), ids.get("halo_run_v"), ids.get("strict"),
             ids.get("strict_run_v"), ids.get("halo_bank"), ids.get("strict_bank"), ids.get("xm_halo"), ids.get("xm_strict"), ids.get("room"),
             ids.get("room_v_halo"), ids.get("room_v_strict")), 7.5, size=6.4, color=SOFT) + 0.12
y += put(fig, 0.5, y, "m531 has 9 room events. It is in every count here and in the Root Canal, X-ray and room steps, but the battery, the "
         "classifiers and every test need 20 events (PTEN's m51 rule), so it has no classifier and sits the statistics out. %s: no "
         "classifier leaves 5 DS1 and 5 DS2 events once DS3 is taken out, so, as you asked, their pages show the split made with a "
         "floor of 2 events (* in the table; 'under the 5-event floor' on their pages); the battery and the ML treat them as not split." % " and ".join(FLOOR),
         7.5, size=6.4, color=SOFT) + 0.12
_dH = 8                                    # the first page of each set of recording pages (its how-to-read page)
_dS = _dH + QCN["halo"] + 1
put(fig, 0.5, y, "Contents.  Pages 2 and 3, Root Canal; 4, X-ray and contacts 42 and 43; 5 and 6, the Extraction Room's winners and "
    "types; 7, the winners beside round 1's (contact 43 alone made again); %d to %d, every recording's page, Halo set; %d to %d, the "
    "Strict set (each set opens with a page on how to read it)." % (_dH, _dS - 1, _dS, _dS + QCN["strict"]), 7.5, size=6.4, color=SOFT)
save(fig, "p01_cover")

# ============================================================================ 2 Root Canal: the cloud and the classes
_hk = rc[rc.wf == "halo"]
_nied = int((_hk.kind == "IED").sum())
_ied_wt = int(((_hk.kind == "IED") & _hk.lab.map(GENO).eq("WT")).sum())
_bt = _hk[_hk.kind == "BT"].lab.value_counts()
_top3 = _bt.head(3)
fig, y = new_page("ROOT CANAL", "The KCNT1 IED border catches %d of %s KCNT1 events (%s from a WT mouse); %d of the %d BTs come from three "
                  "mutant mice (%s)" % (_nied, "{:,}".format(len(_hk)), "none" if _ied_wt == 0 else str(_ied_wt), int(_top3.sum()), int(_bt.sum()),
                                        ", ".join("%s %d" % (k, v) for k, v in _top3.items())))
h_ = rc[rc.wf == "halo"]
for i, (fx, fy, xl, yl) in enumerate((("amp", "hf", "Amplitude (µV, 33 ms window, 10-150 Hz)", "Fast power (dB, 240-420 Hz)"),
                                     ("hw", "hf", "Half-width (ms)", "Fast power (dB, 240-420 Hz)"))):
    ax = ax_in(fig, 0.75 + i * 3.85, y + 0.35, 3.1, 2.6)
    for k in ("DS", "outside", "BT", "IED"):
        q = h_[h_.kind == k]
        ax.scatter(q[fx], q[fy], s=2.0 if k == "DS" else 7, color=KCOL[k], alpha=0.35 if k == "DS" else 0.9, lw=0, rasterized=True,
                   label="%s (%d)" % (KWORD[k], len(q)), zorder={"DS": 1, "outside": 2, "BT": 3, "IED": 4}[k])
    if fx == "amp":
        ax.set_xscale("log")
        amp_axis(ax, (300, 500, 1000, 2000, 3000))
    ax.set_xlabel(xl)
    ax.set_ylabel(yl)
    if i == 0:
        dot_legend(ax, [("%s (%d)" % (KWORD[k], int((h_.kind == k).sum())), KCOL[k]) for k in ("DS", "BT", "IED", "outside")],
                   fontsize=5.8, loc="lower right")
head(fig, 0.5, y + 0.2, "a", "Every Lock event of the ten mice, as Root Canal measures it, colored by its class in the Halo workflow")
y += 3.35
ax = ax_in(fig, 0.75, y + 0.4, 4.3, 2.4)
xs_ = np.arange(len(LABS))
for j, wf in enumerate(("halo", "strict")):
    bot = np.zeros(len(LABS))
    for k in ("DS", "BT", "IED", "outside"):
        v = np.array([counts(wf, l)[k] / max(1, sum(counts(wf, l).values())) for l in LABS])
        ax.bar(xs_ + (j - 0.5) * 0.38, v, 0.36, bottom=bot, color=KCOL[k], lw=0, alpha=1.0 if wf == "halo" else 0.55)
        bot += v
ax.set_xticks(xs_)
ax.set_xticklabels(["%s\n%s" % (l, GENO[l]) for l in LABS], fontsize=5.8)
for t, l in zip(ax.get_xticklabels(), LABS):
    t.set_color(GCOL[GENO[l]])
ax.set_ylabel("Share of the mouse's Lock events")
ax.set_ylim(0.7, 1.0)
ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
_below = [(l, counts("strict", l)["DS"] / max(1, sum(counts("strict", l).values()))) for l in LABS]
_below = [(l, v) for l, v in _below if v < 0.7]
ax.text(0.0, 1.02, "left bar Halo, right bar (faded) Strict; the axis starts at 70%%%s" % (
    "" if not _below else "; Strict DS share below it: " + ", ".join("%s %.0f%%" % (l, 100 * v) for l, v in _below)),
    transform=ax.transAxes, fontsize=5.6, color=SOFT)
head(fig, 0.5, y + 0.2, "b", "Classes per mouse: the Strict border leaves more events outside, most in mutants", w=4.8)
ax = ax_in(fig, 5.65, y + 0.4, 2.3, 2.4)
for k_, (k, lab_) in enumerate((("BT", "BTs"), ("IED", "IED class"))):
    for gi, g in enumerate(("WT", "Het", "Hom")):
        ls = [l for l in LABS if GENO[l] == g]
        v = [counts("halo", l)[k] / D["meta"][l]["dur_min"] for l in ls]
        xx = k_ * 3.6 + gi + np.linspace(-0.12, 0.12, len(v))
        ax.scatter(xx, v, s=16, color=GCOL[g], edgecolor="white", lw=0.4, zorder=3)
        ax.plot([k_ * 3.6 + gi - 0.25, k_ * 3.6 + gi + 0.25], [np.median(v)] * 2, color=INK, lw=1.0)
ax.set_xticks([0, 1, 2, 3.6, 4.6, 5.6])
ax.set_xticklabels(["WT", "Het", "Hom"] * 2, fontsize=5.8)
ax.text(1, -0.2, "BTs", transform=ax.get_xaxis_transform(), ha="center", fontsize=6.2)
ax.text(4.6, -0.2, "IED class", transform=ax.get_xaxis_transform(), ha="center", fontsize=6.2)
ax.set_ylabel("Events per minute (Halo workflow)")
head(fig, 5.45, y + 0.2, "c", "BT and IED-class rates by genotype", w=2.6)
y += 3.35
y += put(fig, 0.5, y, "How Root Canal measures an event: the largest amplitude in a 33 ms window after a 10-150 Hz filter (order 3, 60 Hz "
         "out), fast power at 240-420 Hz (75 ms window) and the half-width; PTEN's Optimized parameters, copied exactly, so the two "
         "studies are measured alike. The DS border is the convex hull of the WT mice's events (5% of them left outside, peeled from "
         "the most outlying in); the IED border is the hull of the 87 KCNT1 Hom IEDs you kept by hand (5% grace). An event's class "
         "depends on both borders and the halo (reach 2, margin 1.5)." + (" The new border also takes in 11 WT events: one saturation "
         "artifact (m526, listed twice in Lock) and 9 very large DS (the review site's WT check)." if _ied_wt == 11 else
         " The new border takes in %d WT events here." % _ied_wt), 7.5, size=6.3,
         color=SOFT)
save(fig, "p02_root_canal")

# ============================================================================ 3 Root Canal per mouse
fig, y = new_page("ROOT CANAL · EVERY MOUSE", "Each mouse's events on Root Canal's amplitude and fast power: the BT and IED-class events "
                  "sit on the high fast-power edge of each mouse's own DS cloud")
for i, l in enumerate(LABS):
    r_, c_ = divmod(i, 4)
    ax = ax_in(fig, 0.7 + c_ * 1.9, y + 0.35 + r_ * 2.45, 1.45, 1.75)
    q = h_[h_.lab == l]
    for k in ("DS", "outside", "BT", "IED"):
        z = q[q.kind == k]
        ax.scatter(z["amp"], z["hf"], s=2.5 if k == "DS" else 8, color=KCOL[k], alpha=0.4 if k == "DS" else 0.95, lw=0, rasterized=True)
    ax.set_xscale("log")
    ax.set_xlim(h_["amp"].quantile(0.001), h_["amp"].max() * 1.15)
    ax.set_ylim(h_["hf"].quantile(0.001), h_["hf"].max() + 1)
    amp_axis(ax, (300, 1000, 3000))
    c = counts("halo", l)
    ax.set_title("%s %s  ·  %d events" % (l, GENO[l], sum(c.values())), fontsize=6.4, color=GCOL[GENO[l]], loc="left", pad=2)
    ax.text(0.02, 0.98, "BT %d  IED %d" % (c["BT"], c["IED"]), transform=ax.transAxes, fontsize=5.4, va="top", color=SOFT)
    if c_ == 0:
        ax.set_ylabel("Fast power (dB)", fontsize=6)
    if r_ == 2 or (r_ == 1 and c_ >= 2):
        ax.set_xlabel("Amplitude (µV)", fontsize=6)
fig.text(0.7 / 8.5, 1 - (y + 0.15) / 11, "Blue DS, purple BT, red IED class, gray outside both (Halo workflow). One scale for all ten.",
         fontsize=6.2, color=SOFT)
save(fig, "p03_root_canal_mice")

# ============================================================================ 4 X-ray: the mean DS of every mouse, and the contacts' gains
# each contact's gain as recorded (the 11-28 reads, nothing made again), for contacts 42 and 43
_g43 = {l: float(np.asarray(HRAW[l]["gain"])[42]) for l in LABS if l in HRAW and "gain" in HRAW[l]}
_g42 = {l: float(np.asarray(HRAW[l]["gain"])[41]) for l in LABS if l in HRAW and "gain" in HRAW[l]}
_low = [l for l, g in _g43.items() if np.isfinite(g) and g < 0.97]
fig, y = new_page("X-RAY", "Every mouse's average dentate spike down the whole shank, with your bands and the depth landmarks the battery "
                  "uses; contacts 42 and 43 are made again from their neighbours (as recorded, 43 reads %.0f to %.0f%% low in %d of the 10)" % (
                      100 * (1 - max(_g43[l] for l in _low)), 100 * (1 - min(_g43[l] for l in _low)), len(_low)))
for i, l in enumerate(LABS):
    r_, c_ = divmod(i, 5)
    d = H.get(l)
    ax = ax_in(fig, 0.6 + c_ * 1.5, y + 0.3 + r_ * 3.0, 1.15, 2.35)
    if d is None or "mean_csd" not in d:
        ax.axis("off")
        continue
    C, Lf, t = np.asarray(d["mean_csd"], float), np.asarray(d["mean_lfp"], float), np.asarray(d["t_ms"], float)
    a, b = d["band"]
    lo, hi = max(0, a - 10), min(C.shape[0] - 1, b + 10)
    w = np.abs(t) <= 40
    v = np.nanpercentile(np.abs(C[lo:hi + 1][:, w]), 99.5)
    ax.imshow(C[lo:hi + 1][:, w], aspect="auto", cmap=CSD_CMAP, vmin=-v, vmax=v, interpolation="bilinear",
              extent=[t[w][0], t[w][-1], (hi - lo + 0.5) * 20, -0.5 * 20])
    sc = 1.6 * 20 / max(1e-9, np.nanmax(np.abs(Lf[lo:hi + 1][:, w])))
    for j in range(lo, hi + 1, 2):
        ax.plot(t[w], (j - lo) * 20 - Lf[j][w] * sc, color=INK, lw=0.25, alpha=0.7)
    k = d.get("landmarks")
    if k:
        for key, col, mk in (("U", "#0B3C7A", "<"), ("L", "#0B3C7A", "<"), ("GU", "#7A0F1C", "<"), ("GL", "#7A0F1C", "<")):
            ax.plot([40], [(k[key] - lo) * 20], marker=mk, color=col, ms=3.2, clip_on=False)
    for e in (a, b):
        ax.axhline((e - lo) * 20, color=INK, lw=0.5, ls=(0, (3, 2)))
    for rr_ in (41, 42):                     # contacts 42 and 43, made again from their neighbours
        if lo <= rr_ <= hi:
            ax.axhline((rr_ - lo) * 20, color="#e08a1e", lw=0.5, alpha=0.8)
    ax.set_xlim(-40, 40)
    ax.set_title("%s %s (%d)" % (l, GENO[l], d["n"]), fontsize=6.2, color=GCOL[GENO[l]], loc="left", pad=2)
    ax.set_yticks([0, 200, 400, 600] if (hi - lo) * 20 > 600 else [0, 200, 400])
    ax.tick_params(labelsize=5.2)
    if c_ == 0:
        ax.set_ylabel("µm below the top of the window", fontsize=5.8)
    ax.set_xlabel("ms", fontsize=5.6)
y += 6.25
ax = ax_in(fig, 0.75, y + 0.35, 7.0, 1.55)
for l in LABS:
    g = np.asarray((HRAW.get(l) or {}).get("gain", []), float)
    if g.size:
        ax.plot(np.arange(1, g.size + 1), g, "-", color=GCOL[GENO[l]], lw=0.7, alpha=0.85)
ax.axhline(1, color=FAINT, lw=0.5)
for c_ in (42, 43):
    ax.axvline(c_, color="#e08a1e", lw=0.6, ls=(0, (2, 2)))
ax.set_xlim(1, 64)
ax.set_ylim(0.7, 1.3)
ax.set_xlabel("Contact (CSC number, top of the shank = 1)")
ax.set_ylabel("Gain against its" + chr(10) + "neighbours (1 = in line)")
_42low = [l for l in LABS if l in _g42 and _g42[l] < 0.985]
head(fig, 0.5, y + 0.2, "b", "Each contact's gain against the line of its neighbours, as recorded (before anything was made again): contact 43 "
     "reads low in %d of the 10 and contact 42 in %d; their neighbours 41 and 44 read high partly because the test uses 42 and 43 to "
     "predict them" % (len(_low), len(_42low)))
put(fig, 0.5, y + 2.25, "Why both are made again.  A contact that reads low turns into a narrow sink and source pair in the CSD. Round 1 "
    "made contact 43 again from 41, 42, 44 and 45; your review of its pages found a faint false sink left at 42 and 43 in m530, m1606 "
    "and m1609 (and fainter in m1619 and m526). Contact 42 reads low too (its gain is pulled up by the faulty 43 it is tested against, so "
    "it is lower than shown), and round 1's rebuild of 43 leaned on it. Round 2 makes both again from 40, 41, 44 and 45 (weights at 42: "
    "-0.3, 1, 0.5, -0.2; at 43 the mirror). In every raw read, on a private copy of Jarvis on the VACC; the recordings and the shared "
    "records are not touched. Cost: 40 µm of the shank are estimated, not measured.", 7.5, size=6.3, color=SOFT)
save(fig, "p04_xray")

# ============================================================================ 5 Extraction Room: every classifier's index, the winner
_ws = [H[l] for l in LABS if H.get(l, {}).get("winner")]
_r3 = sum(1 for h in _ws if h.get("winner_row") == 3)
_sis = [h["winner_si"] for h in _ws if h.get("winner_si") is not None]
fig, y = new_page("EXTRACTION ROOM", "Which way of telling DS1 from DS2 won: the index-optimized curve in %d of %d recordings (PTEN: 11 of 17); "
                  "the winners' indices run from %.2f to %.2f" % (_r3, len(_ws), min(_sis), max(_sis)))
def clf_heat(fig, Hx, y, h=5.4):
    """Every classifier's separation index in every recording (rows: classifiers; bold: eligible; orange box: the winner)."""
    mice_ = [l for l in LABS if (Hx.get(l) or {}).get("classifiers")]
    ax = ax_in(fig, 2.2, y + 0.45, 5.6, h)
    M = np.full((len(CLF), len(mice_)), np.nan)
    E = np.zeros_like(M, bool)
    for j, l in enumerate(mice_):
        for i, k in enumerate(CLF):
            c = Hx[l]["classifiers"].get(k)
            if c:
                M[i, j] = c["si"]
                E[i, j] = c["eligible"]
    ax.imshow(M, aspect="auto", cmap="Greens", vmin=0, vmax=0.8)
    for j, l in enumerate(mice_):
        for i, k in enumerate(CLF):
            if np.isfinite(M[i, j]):
                dark = M[i, j] > 0.40                 # white on the dark greens, so every number reads
                ax.text(j, i, "%.2f" % M[i, j], ha="center", va="center", fontsize=5.0,
                        color=("white" if E[i, j] else "#cfe5d2") if dark else (INK if E[i, j] else "#6b736b"), weight="bold" if E[i, j] else "normal")
        wo = Hx[l].get("winner_of")
        if wo in CLF:
            ax.add_patch(Rectangle((j - 0.48, CLF.index(wo) - 0.48), 0.96, 0.96, fill=False, ec="#c2571a", lw=1.2))
    ax.set_xticks(range(len(mice_)))
    ax.set_xticklabels(["%s\n%s" % (l, GENO[l]) for l in mice_], fontsize=5.8)
    for t, l in zip(ax.get_xticklabels(), mice_):
        t.set_color(GCOL[GENO[l]])
    ax.set_yticks(range(len(CLF)))
    ax.set_yticklabels([clf_name(k) for k in CLF], fontsize=5.8)
    ax.tick_params(length=0)
    for s_ in ax.spines.values():
        s_.set_visible(False)
    return mice_


mice = clf_heat(fig, H, y, h=4.95)
head(fig, 0.5, y + 0.25, "a", "The separation index of every classifier in every recording (Halo set). Bold: eligible (each type 5% of events "
     "and 5 events or more); faint: not eligible; orange box: the winner")
y += 5.65
ax = ax_in(fig, 0.75, y + 0.45, 3.2, 1.9)
for gi, g in enumerate(("WT", "Het", "Hom")):
    ls = [l for l in mice if GENO[l] == g and H[l].get("winner_si") is not None]
    v = [H[l]["winner_si"] for l in ls]
    ax.scatter(gi + np.linspace(-0.1, 0.1, len(v)), v, s=18, color=GCOL[g], edgecolor="white", lw=0.4, zorder=3)
    for x_, v_, l in zip(gi + np.linspace(-0.1, 0.1, len(v)), v, ls):
        ax.text(x_ + 0.13, v_, l, fontsize=5.2, color=SOFT, va="center")
ax.axhspan(0.45, 1.0, color="#eef6ee", zorder=0)
ax.text(2.45, 0.47, "0.45 and above: 6 of 17 PTEN recordings", fontsize=5.4, color="#3c7a3c", ha="right", va="bottom")
ax.set_xticks([0, 1, 2])
ax.set_xticklabels(["WT", "Het", "Hom"])
ax.set_ylim(-0.03, 0.8)
ax.set_xlim(-0.5, 2.5)
ax.set_ylabel("Winner's separation index\n(DS3 taken out)")
head(fig, 0.5, y + 0.25, "b", "The winner's index by genotype", w=3.4)
ax = ax_in(fig, 5.85, y + 0.45, 2.0, 1.9)
cnt_ = {}
for l in mice:
    wo = H[l].get("winner_of")
    row = H[l].get("winner_row")
    if wo:
        key = "row %s: %s" % (row, clf_name(wo))
        cnt_[key] = cnt_.get(key, 0) + 1
ks = sorted(cnt_, key=lambda k: -cnt_[k])
ax.barh(range(len(ks)), [cnt_[k] for k in ks], color="#c2571a", height=0.6)
ax.set_yticks(range(len(ks)))
ax.set_yticklabels(ks, fontsize=5.6)
ax.invert_yaxis()
ax.set_xlabel("Recordings")
head(fig, 4.45, y + 0.25, "c", "Which classifier won, and from which row of the PTEN rule", w=3.4)
y += 2.95
y += put(fig, 0.5, y, "The rule (PTEN, 2026-11-18): one classifier per recording, fixed before any group test. Row 1 is the best eligible "
         "room classifier (Bite line, PCA, PCA + gap, Delta, Delta middle, each on both sinks, the upper sink alone and the lower sink "
         "alone); row 2 the best conventional classifier on the PCA plane (k-means cut, two-Gaussian mixture with a straight or a curved "
         "boundary); row 3 the curve on the PCA plane chosen to maximize the separation index. The winner is the row whose DS1 and DS2 "
         "separate best once DS3 is taken out (Tarcsay et al. 2025 relative sink within ±0.5), each type keeping 5 events (%s: no row "
         "passes, so their pages use a floor of 2 events, at your request). In PTEN row 3 won in 11 of 17 recordings and row 1 in 4. "
         "Page 7 sets the winners beside round 1's; every recording's own page follows, in the PTEN quality-check layout." % " and ".join(FLOOR), 7.5,
         size=6.3, color=SOFT)
save(fig, "p05_extraction_room")

# ============================================================================ 6 the types
_d1 = [l for l in LABS if (H.get(l) or {}).get("types") and H[l]["types"]["ds1"] > H[l]["types"]["ds2"]]
_nt = len([l for l in LABS if (H.get(l) or {}).get("types")])
fig, y = new_page("EXTRACTION ROOM · DS1, DS2 AND DS3", "Under each recording's winner the two types are unequal in every mouse, and DS1 is "
                  "the larger in %d of %d (%s): there the winner split off a small group nearer the cell layer" % (len(_d1), _nt, ", ".join(_d1)))
ax = ax_in(fig, 0.75, y + 0.4, 4.4, 2.6)
for j, l in enumerate(LABS):
    ty = (H.get(l) or {}).get("types")
    if not ty:
        continue
    n = max(1, ty["ds1"] + ty["ds2"] + ty["ds3"])
    bot = 0
    for k, col in (("ds1", "#0072B2"), ("ds3", "#009E73"), ("ds2", "#D55E00")):
        ax.bar(j, ty[k] / n, 0.7, bottom=bot, color=col, lw=0)
        bot += ty[k] / n
ax.set_xticks(range(len(LABS)))
ax.set_xticklabels(["%s\n%s" % (l, GENO[l]) for l in LABS], fontsize=5.8)
for t, l in zip(ax.get_xticklabels(), LABS):
    t.set_color(GCOL[GENO[l]])
ax.set_ylabel("Share of the recording's DS")
ax.text(0, 1.02, "blue DS1, green DS3, orange DS2 (the winner's calls)", transform=ax.transAxes, fontsize=5.6, color=SOFT)
head(fig, 0.5, y + 0.2, "a", "DS1, DS3 and DS2 shares per mouse", w=4.6)
ax = ax_in(fig, 5.75, y + 0.4, 2.1, 2.6)
for l in LABS:
    d = H.get(l) or {}
    if "mean_csd_peak_ds1" in d and "mean_csd_peak_ds2" in d and d.get("landmarks"):
        k = d["landmarks"]
        rows_ = np.arange(len(d["mean_csd_peak"]))
        u = (rows_ - k["U"]) / (k["L"] - k["U"])
        ref = max(1e-12, -min(d["mean_csd_peak"][k["rowU"]], d["mean_csd_peak"][k["rowL"]]))
        ax.plot(np.asarray(d["mean_csd_peak_ds2"]) / ref, u, color=GCOL[GENO[l]], lw=0.7, alpha=0.8)
ax.axvline(0, color=FAINT, lw=0.5)
ax.set_ylim(1.5, -0.5)
ax.set_xlim(-2.0, 1.2)
ax.set_yticks([0, 1])
ax.set_yticklabels(["upper\nsink", "lower\nsink"], fontsize=5.6)
ax.set_xlabel("DS2 mean CSD at the peak\n(1 = the mouse's average sink)", fontsize=5.8)
head(fig, 5.55, y + 0.2, "b", "Every mouse's DS2 depth profile", w=2.4)
y += 3.3
put(fig, 0.5, y, "DS1 is the type whose sink sits farther from the cell layer (checked in both blades); DS3 is an event whose relative sink "
    "(outer minus middle over their sum, at the contacts where DS1's and DS2's mean sinks peak) is within ±0.5. Where the two "
    "types' sinks sit one or two contacts apart (20 to 40 µm on the H3), DS3 mostly reflects how close the contacts are, as it did in "
    "PTEN; it is reported but never drives a claim.", 7.5, size=6.3, color=SOFT)
save(fig, "p06_types")

# ============================================================================ 7 the winners beside round 1's
_wl = [l for l in LABS if (H.get(l) or {}).get("winner_of") or (H43.get(l) or {}).get("winner_of")]
_keep = [l for l in _wl if (H43.get(l) or {}).get("winner_of") and (H43.get(l) or {}).get("winner_of") == (H.get(l) or {}).get("winner_of")]
_new = [l for l in _wl if not (H43.get(l) or {}).get("winner_of") and (H.get(l) or {}).get("winner_of")]
_chg = [l for l in _wl if l not in _keep and l not in _new]


def _dip(Hx, l):
    """A notch at contacts 42 and 43: the lower of the two at the DS peak minus the lower of their outer neighbours (41 and 44).
    Negative only when 42 or 43 sits below both neighbours (a false sink); on the mouse's own scale (its deepest sink = 1)."""
    m = np.asarray((Hx.get(l) or {}).get("mean_csd_peak", []), float)
    if m.size < 46:
        return np.nan
    return float((min(m[41], m[42]) - min(m[40], m[43])) / max(1e-12, -np.nanmin(m)))


_dips1 = {l: _dip(H43, l) for l in LABS}
_dips2 = {l: _dip(H, l) for l in LABS}
_had = [l for l in LABS if np.isfinite(_dips1[l]) and _dips1[l] < -0.05]
_left = [l for l in LABS if np.isfinite(_dips2[l]) and _dips2[l] < -0.05]
fig, y = new_page("EXTRACTION ROOM · ROUND 1 AND ROUND 2",
                  "Making contact 42 again as well removes the notch at 42 and 43 that round 1 left in %d of the 10 recordings%s; %d of %d "
                  "keep their winning classifier" % (len(_had), "" if not _left else " (%s still dips)" % ", ".join(_left), len(_keep), len([l for l in _wl if (H43.get(l) or {}).get("winner_of")])))
ax = ax_in(fig, 0.75, y + 0.45, 3.3, 2.2)
for l in LABS:
    for Hx, ls_, a_ in ((H43, (0, (2, 1.5)), 0.6), (H, "-", 1.0)):
        m = np.asarray((Hx.get(l) or {}).get("mean_csd_peak", []), float)
        if m.size:
            ax.plot(np.arange(1, m.size + 1), m / max(1e-12, -np.nanmin(m)), ls=ls_, color=GCOL[GENO[l]], lw=0.7, alpha=a_)
ax.axhline(0, color=FAINT, lw=0.5)
for c_ in (42, 43):
    ax.axvline(c_, color="#e08a1e", lw=0.5, ls=(0, (2, 2)))
ax.set_xlim(34, 52)
ax.set_xlabel("Contact")
ax.set_ylabel("Mean CSD at the DS peak\n(the mouse's deepest sink = -1)")
head(fig, 0.5, y + 0.25, "a", "Contacts 34 to 52 of every mouse: round 1 dashed, round 2 solid", w=3.6)
ax = ax_in(fig, 4.75, y + 0.45, 3.1, 2.2)
xs_ = np.arange(len(LABS))
ax.bar(xs_ - 0.19, [_dips1[l] for l in LABS], 0.36, color="#9aa1ad", lw=0, label="round 1")
ax.bar(xs_ + 0.19, [_dips2[l] for l in LABS], 0.36, color="#2f6db5", lw=0, label="round 2")
ax.axhline(0, color=INK, lw=0.5)
ax.set_xticks(xs_)
ax.set_xticklabels(LABS, fontsize=5.6, rotation=30, ha="right")
for t_, l in zip(ax.get_xticklabels(), LABS):
    t_.set_color(GCOL[GENO[l]])
ax.set_ylabel("Lower of 42 and 43 minus the lower of" + chr(10) + "41 and 44 (negative: a notch)")
ax.legend(frameon=False, fontsize=5.6, loc="lower right")
head(fig, 4.45, y + 0.25, "b", "The notch at contacts 42 and 43, round 1 against round 2", w=3.4)
y += 2.95


def _u(Hx, l):
    k = (Hx.get(l) or {}).get("landmarks")
    return None if not k else float(k["U"]) + 1.0          # rows count from 0, contacts from 1


def _win(Hx, l):
    h = Hx.get(l) or {}
    if not h.get("winner_of"):
        return ("none (%d events)" % h.get("n", 0)) if h.get("n", 0) < 20 else "none: no row met the rule", "", ""
    ty = h.get("types") or {}
    fl = " *" if ty and min(ty.get("ds1", 0), ty.get("ds2", 0)) < 5 else ""
    return ("%s (%d)%s" % (clf_name(h["winner_of"]), h["winner_row"], fl), "%.2f" % h["winner_si"],
            "%d / %d / %d" % (ty.get("ds1", 0), ty.get("ds2", 0), ty.get("ds3", 0)))


head(fig, 0.5, y + 0.2, "c", "Each recording's winner and upper sink, round 1 against round 2")
cols = ["Mouse", "Geno-\ntype", "Upper sink\n(contact)", "Round 1:\nwinner (row)", "Index\n(no DS3)", "DS1 / DS2 / DS3",
        "Round 2:\nwinner (row)", "Index\n(no DS3)", "DS1 / DS2 / DS3"]
xs = [0.5, 1.02, 1.45, 2.2, 3.66, 4.24, 5.05, 6.51, 7.09]
y += 0.32
for x, c in zip(xs, cols):
    fig.text(x / 8.5, 1 - (y + 0.22) / 11, c, fontsize=6.0, weight="bold", color=SOFT, va="bottom", ha="left", linespacing=1.1)
y += 0.3
for l in LABS:
    a, b = _u(H43, l), _u(H, l)
    r = [l, GENO[l], "" if a is None and b is None else ("%.0f" % (b if b is not None else a) if a is None or b is None or abs(a - b) < 0.5
                                                         else "%.0f → %.0f" % (a, b))]
    r += list(_win(H43, l)) + list(_win(H, l))
    fig.add_artist(Rectangle((0.5 / 8.5, 1 - (y + 0.16) / 11), 7.5 / 8.5, 0.005 / 11, color=GRID, transform=fig.transFigure))
    for j, (x, v) in enumerate(zip(xs, r)):
        fig.text(x / 8.5, 1 - (y + 0.12) / 11, v, fontsize=6.0, color=GCOL[r[1]] if j == 1 else (SOFT if v.startswith("none") else INK),
                 va="bottom", ha="left", weight="bold" if j == 0 else "normal")
    y += 0.2
y += 0.2


def andlist(xs):
    xs = list(xs)
    return "none" if not xs else xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


_up = [l for l in LABS if (H43.get(l) or {}).get("winner_si") is not None and (H.get(l) or {}).get("winner_si") is not None
       and H[l]["winner_si"] - H43[l]["winner_si"] > 0.02]
_dn = [l for l in LABS if (H43.get(l) or {}).get("winner_si") is not None and (H.get(l) or {}).get("winner_si") is not None
       and H43[l]["winner_si"] - H[l]["winner_si"] > 0.02]
_txt = ("What changed.  With contact 42 made again as well, the mean CSD runs smoothly through contacts 42 and 43 in every recording "
        "(panels a and b). The winner's index rose in %s and fell in %s; the rest moved by 0.02 or less. %s %s a winner only under the "
        "2-event floor (* in the table; DS1 and DS2 a few events each, nearly everything else DS3), shown for you and not used by the "
        "battery or the ML. A fall means part of round 1's split rested on the false sink at 42 and 43." % (
            andlist(["%s (%.2f to %.2f)" % (l, H43[l]["winner_si"], H[l]["winner_si"]) for l in _up]),
            andlist(["%s (%.2f to %.2f)" % (l, H43[l]["winner_si"], H[l]["winner_si"]) for l in _dn]),
            andlist(FLOOR), "has" if len(FLOOR) == 1 else "have"))
put(fig, 0.5, y, _txt, 7.5, size=6.3, color=SOFT)
save(fig, "p07_rounds")


# ============================================================================ dividers: one before each set of recording pages
def divider(name, kicker, title, body, number):
    _N[0] = number - 1
    fig, y = new_page(kicker, title)
    put(fig, 0.5, y + 0.1, body, 7.5, size=7.0)
    save(fig, name)


_HOW = ("How to read a page.  The header gives the mouse, its genotype, its events in the set and the recording's length. a: the mean DS "
        "down the shank (CSD in color, LFP in lines), centered between the two blades' sinks. b: every classifier's separation index. Rows 1 "
        "to 3 are the three rows of the winner rule (1, the best eligible room classifier; 2, the best conventional classifier on the PCA "
        "plane; 3, the curve on the PCA plane chosen to maximize the index); each shows the PCA plane, every event's CSD at the DS peak, "
        "the mean CSD of DS1, DS2 and DS3, and their mean sinks. The green label and bar, FINAL OPTIMIZED SEPARATION, mark the winner: the "
        "row whose DS1 and DS2 separate best once DS3 is taken out. Row 4 sets the recording's DS1 and DS2, depth normalized, against the "
        "other mice of its genotype. m531 (9 events) has panel a only. A green label reading UNDER THE 5-EVENT FLOOR marks a winner found "
        "with a floor of 2 events (no row passed the usual 5). The notes at the foot of each page say how every panel is drawn.")
divider("p08_halo_pages", "EVERY RECORDING · HALO SET", "One page for each recording, in the PTEN quality-check layout: the Halo set as "
        "read in round 2 (Extraction Room version %s)" % D["ids"].get("room_v_halo", "?"), _HOW, _dH)
divider("p09_strict_pages", "EVERY RECORDING · STRICT SET", "The same pages for the Strict set (Extraction Room version %s): only the "
        "events inside the 10%% DS border" % D["ids"].get("room_v_strict", "?"), _HOW, _dS)

# ============================================================================ the merged prelude
W_ = PdfWriter()
for nm in ("p01_cover", "p02_root_canal", "p03_root_canal_mice", "p04_xray", "p05_extraction_room", "p06_types", "p07_rounds"):
    W_.append(os.path.join(PAGES, nm + ".pdf"))
for nm, k in (("p08_halo_pages", "halo"), ("p09_strict_pages", "strict")):
    W_.append(os.path.join(PAGES, nm + ".pdf"))
    W_.append(QC[k])
MERGED = os.environ.get("KPRELUDE_PDF", os.path.join(HERE, "..", "..", "KCNT1_DS_Prelude_112826.pdf"))
with open(MERGED, "wb") as fh:
    W_.write(fh)
print("pages in", PAGES, "; merged", os.path.abspath(MERGED), len(PdfReader(MERGED).pages), "pages")
