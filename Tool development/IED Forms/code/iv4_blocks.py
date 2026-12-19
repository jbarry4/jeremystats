"""IED FORMS V 4 (12-18). Two block figures on the V axis, each group on its own graph.

  python iv4_blocks.py   -> Menus, etc/IED_Forms_V_121826/V_blocks_types.{pdf,png}
                            Menus, etc/IED_Forms_V_121826/V_blocks_detector.{pdf,png}

ONE  the discharges with the two kinds of dentate spike either side: DS1 | IED | DS2, every event on its own
     recording's V (0 upper blade sink, 0.5 the source, 1 lower blade sink). DS1/DS2 are the pipeline's step 3
     (ICA + Kilosort), joined from the battery by time. Every DS1 these recordings hold is drawn, not a sample:
     there are only 64 of them against 1,903 DS2.

TWO  the same space split by detector, with NO OVERLAP: the events only Incisor found beside the events only
     Doppler (method Storm) found, dentate spikes and discharges apart. The events both detectors found are left
     out on purpose -- this one asks what each detector sees alone.

Each figure is a row of rasters (one column per group) over a row of line graphs, one per group rather than all
on top of each other, on the same scale so they can be read against each other: thin lines are each mouse's own
average, the heavy line is the average OVER MICE -- one mouse, one vote, so a recording with 56 discharges does
not stand for the lot.

Reads data/iv1.npz and data/iv1_events.pkl (iv1_vaxis.py), the DS1 windows iv3_ds1_reads.py pulled, and the
battery's types. No Jarvis import, no recording opened.
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F  # noqa: E402

DATA = os.path.join(os.path.dirname(HERE), "data")
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\IED_Forms_V_121826"
READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ied_forms")
BAT = r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\data\bat_events.pkl"
os.makedirs(OUT, exist_ok=True)

Z = np.load(os.path.join(DATA, "iv1.npz"))
E = pd.read_pickle(os.path.join(DATA, "iv1_events.pkl"))
J = json.load(open(os.path.join(DATA, "iv1.json")))
UG = Z["ugrid"]
PU = Z["pu"]
MARKS = J["marks"]
LABS = [l for l in J["labs"] if l in MARKS]
MCOL = {"m13": "#1f6f8b", "m28": "#b5651d", "m5": "#2a8c82", "m34": "#7a4fa3", "m3": "#a8326e",
        "m1": "#6b7280", "m26": "#9aa1ad", "m6": "#c3c8d0"}
UTICK = [(-1.0, "\u22121.0"), (-0.5, "\u22120.5"), (0.0, "0"), (0.5, "0.5"), (1.0, "1.0"), (1.5, "1.5")]
PEAK_MS = 3.0
MIN_N = 3                       # a mouse needs this many events in a group before it gets its own line
XLIM = (-1.05, 1.05)


# ---- the three pieces of iv1_vaxis.py that are needed again (kept identical on purpose)
def csd(V):
    C = np.full_like(V, np.nan)
    C[:, 1:-1] = -(V[:, :-2] - 2.0 * V[:, 1:-1] + V[:, 2:])
    C[:, 0], C[:, -1] = C[:, 1], C[:, -2]
    return C


def fill_bad(V, bad_idx):
    V = np.array(V, float)
    if not len(bad_idx):
        return V
    good = np.array([i for i in range(V.shape[1]) if i not in set(bad_idx)])
    for b in bad_idx:
        lo, hi = good[good < b], good[good > b]
        if lo.size and hi.size:
            a, c = lo[-1], hi[0]
            w = (b - a) / (c - a)
            V[:, b] = (1 - w) * V[:, a] + w * V[:, c]
        elif lo.size:
            V[:, b] = V[:, lo[-1]]
        elif hi.size:
            V[:, b] = V[:, hi[0]]
    return V


def onto(grid, x, prof):
    m = np.isfinite(x) & np.isfinite(prof)
    if m.sum() < 5:
        return np.full(grid.size, np.nan)
    o = np.argsort(x[m])
    return np.interp(grid, x[m][o], prof[m][o], left=np.nan, right=np.nan)


# ------------------------------------------------------------------ DS1 / DS2 from the battery, by time
B = pd.read_pickle(BAT)
TOL = 0.0005
_BT = {l: (lambda q: (np.sort(q.t.to_numpy(float)),
                      q.type.to_numpy()[np.argsort(q.t.to_numpy(float))]))(B[B.lab == l])
       for l in B.lab.unique()}


def type_of(lab, t):
    if lab not in _BT:
        return None
    bt, ty = _BT[lab]
    i = np.searchsorted(bt, t)
    best, bi = 1e9, None
    for j in (i - 1, i):
        if 0 <= j < len(bt) and abs(t - bt[j]) < best:
            best, bi = abs(t - bt[j]), j
    return int(ty[bi]) if bi is not None and best <= TOL else None


E["dstype"] = [type_of(l, float(t)) if k == "DS" else None for l, t, k in zip(E.lab, E.t, E.kind)]
print("sampled DSs typed:", {str(k): int(v) for k, v in E[E.kind == "DS"].dstype.value_counts(dropna=False).items()})

# ------------------------------------------------------------------ every DS1, read on purpose (iv3_ds1_reads.py)
ds1_rows, ds1_prof = [], []
for lab in LABS:
    f = os.path.join(READS, "%s_ds1.npz" % lab)
    if not os.path.isfile(f):
        continue
    z = np.load(f, allow_pickle=True)
    m = MARKS[lab]
    nums = list(z["nums"])
    ucon = np.asarray(m["u_contacts"], float)
    if len(nums) != ucon.size:
        print("%-4s contact count differs from the ruler's (%d vs %d) -- skipped" % (lab, len(nums), ucon.size))
        continue
    bad = [nums.index(int(b)) for b in z["bad"] if int(b) in nums]
    V = fill_bad(z["band"], bad)
    C = csd(V)
    fs = float(z["fs"])
    t_ms = (np.arange(V.shape[2]) - V.shape[2] // 2) / fs * 1000.0
    at0 = C[:, :, np.abs(t_ms) <= PEAK_MS].mean(axis=2)
    for e in range(V.shape[0]):
        big = np.nanmax(np.abs(at0[e]))
        if not np.isfinite(big) or big <= 0:
            continue
        ds1_rows.append({"lab": lab, "t": float(z["stamp_s"][e])})
        ds1_prof.append(onto(UG, ucon, at0[e] / big))
D1 = pd.DataFrame(ds1_rows, columns=["lab", "t"])
P1 = np.array(ds1_prof, float) if len(ds1_prof) else np.zeros((0, UG.size))
print("DS1 read on purpose: %d events over %d recordings" % (len(D1), D1.lab.nunique() if len(D1) else 0))

have = set(D1.lab.unique()) if len(D1) else set()
extra = E[(E.kind == "DS") & (E.dstype == 1) & (~E.lab.isin(have))]
if len(extra):
    print("  plus %d DS1 from the even sample, for %s" % (len(extra), ", ".join(sorted(extra.lab.unique()))))
    D1 = pd.concat([D1, extra[["lab", "t"]]], ignore_index=True)
    P1 = np.vstack([P1, PU[extra.index.to_numpy()]])
key = {(str(l), round(float(t), 4)): bool(i) for l, t, i in zip(E.lab, E.t, E.inc) if i is not None}
D1["inc"] = [key.get((l, round(float(t), 4))) for l, t in zip(D1.lab, D1.t)] if len(D1) else []
DS1_N = len(D1)


def sorted_block(prof, labs, times, inc):
    o = np.lexsort((np.asarray(times, float),
                    np.array([LABS.index(l) if l in LABS else 99 for l in labs])))
    return prof[o], np.asarray(labs)[o], np.asarray(inc, object)[o]


def sub(mask):
    d = E[mask]
    return sorted_block(PU[d.index.to_numpy()], d.lab.to_numpy(), d.t.to_numpy(), d.inc.to_numpy())


# ------------------------------------------------------------------ drawing
def v_axis(ax, labels=True, words=True):
    ax.set_ylim(1.25, -1.05)
    for u, _ in UTICK:
        ax.axhline(u, color="#dfe2e8", lw=0.4, zorder=3)
    for u in (0.0, 1.0):
        ax.axhline(u, color="#8aa7c8", lw=0.7, zorder=3)
    ax.axhline(0.5, color="#e0c49a", lw=0.7, zorder=3)
    ax.set_yticks([u for u, _ in UTICK])
    ax.set_yticklabels([n for _, n in UTICK] if labels else [""] * len(UTICK), fontsize=5.6)
    if labels and words:
        for u, nm, col in ((0.0, "upper sink", "#1f4e79"), (0.5, "source", "#c2571a"),
                           (1.0, "lower sink", "#1f4e79")):
            ax.text(0.015, u - 0.03, nm, transform=ax.get_yaxis_transform(), fontsize=5.4, color=col,
                    ha="left", va="bottom", zorder=7)


def raster(fig, x, y, w, h, M, labs, inc, title, sub_t, first=False, ticks=True):
    bar = F.axes_in(fig, x, y, w, 0.10)
    n = max(1, len(labs))
    for i, l in enumerate(labs):
        bar.add_patch(plt.Rectangle((i, 0), 1, 1, color=MCOL.get(l, "#cccccc"), lw=0))
    # Only where it says something. In the detector figure every event in a block is single-detector by
    # construction, so a tick on each one blacked out whole bars and meant nothing.
    for i, v in enumerate(inc if ticks else []):
        if v is False or v is np.False_:
            bar.plot([i + 0.5], [0.5], marker="|", ms=3.2, color="#111111", mew=0.65)
    bar.set_xlim(0, n)
    bar.set_ylim(0, 1)
    bar.axis("off")
    if first:
        bar.text(-0.015, 0.5, "mouse", transform=bar.transAxes, fontsize=5.4, color=F.SOFT, ha="right",
                 va="center")
    ax = F.axes_in(fig, x, y + 0.14, w, h)
    if len(M):
        ax.imshow(M.T, aspect="auto", cmap="RdBu_r", vmin=-1, vmax=1, origin="upper",
                  extent=[0, len(M), UG[-1], UG[0]], interpolation="nearest", rasterized=True)
    v_axis(ax, labels=first)
    ax.set_xlim(0, n)
    ax.set_xticks([])
    ax.tick_params(labelsize=5.6)
    W, H = fig.get_size_inches()
    fig.text((x + w / 2) / W, 1 - (y - 0.18) / H, title, fontsize=7.6, weight="bold", color=F.INK,
             ha="center", va="bottom")
    fig.text((x + w / 2) / W, 1 - (y - 0.055) / H, sub_t, fontsize=5.8, color=F.SOFT, ha="center", va="bottom")
    return ax


def lines(fig, x, y, w, h, M, labs, first=False, xlabel=""):
    """Each mouse's own average thin, and one heavy average OVER MICE."""
    ax = F.axes_in(fig, x, y, w, h)
    ax.axvline(0, color="#c3c8d0", lw=0.5, zorder=2)
    per, used = [], []
    for l in LABS:
        m = (np.asarray(labs) == l)
        if m.sum() < MIN_N:
            continue
        p = np.nanmean(M[m], axis=0)
        if not np.isfinite(p).any():
            continue
        per.append(p)
        used.append(l)
        k = np.isfinite(p)
        ax.plot(p[k], UG[k], color=MCOL[l], lw=0.7, alpha=0.75, zorder=4)
    if per:
        g = np.nanmean(np.vstack(per), axis=0)
        k = np.isfinite(g)
        ax.plot(g[k], UG[k], color="white", lw=3.6, alpha=0.95, zorder=5, solid_capstyle="round")
        ax.plot(g[k], UG[k], color=F.INK, lw=2.0, zorder=6, solid_capstyle="round")
    v_axis(ax, labels=first, words=False)
    ax.set_xlim(*XLIM)
    ax.set_xticks([-1, -0.5, 0, 0.5, 1])
    ax.tick_params(labelsize=5.6)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=6.2)
    W, H = fig.get_size_inches()
    fig.text((x + w / 2) / W, 1 - (y - 0.045) / H,
             "%d mice" % len(per) if per else "too few events", fontsize=5.8, color=F.SOFT, ha="center",
             va="bottom")
    return ax


def key_row(fig, x, y, labs, tick_note="only Doppler found this one"):
    hs = [Line2D([], [], color=MCOL[l], lw=1.4, label=l) for l in labs]
    hs += [Line2D([], [], color=F.INK, lw=2.2, label="average over mice")]
    if tick_note:
        hs += [Line2D([], [], ls="", marker="|", ms=6, mec="#111111", mew=1.0, label=tick_note)]
    W, H = fig.get_size_inches()
    fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(x / W, 1 - y / H), ncol=len(hs), frameon=False,
               fontsize=6.0, handletextpad=0.4, columnspacing=0.9)


def save(fig, name):
    F.finish(fig)
    fig.savefig(os.path.join(OUT, name + ".png"), dpi=300)
    fig.savefig(os.path.join(OUT, name + ".pdf"), dpi=600)
    plt.close(fig)
    print("wrote", os.path.join(OUT, name + ".pdf"))


def layout(fig, y, blocks, gaps, xlabel, ticks=True):
    """A row of rasters over a row of line graphs, one column per block."""
    x0, wtot = 0.80, 6.88
    w = (wtot - sum(gaps)) / float(len(blocks))
    xs, cur = [], x0
    for i in range(len(blocks)):
        xs.append(cur)
        cur += w + (gaps[i] if i < len(gaps) else 0)
    hr, hl = 2.55, 2.25
    for i, (M, labs, inc, ttl, sub_t) in enumerate(blocks):
        raster(fig, xs[i], y, w, hr, M, labs, inc, ttl, sub_t, first=(i == 0), ticks=ticks)
    y2 = y + 0.14 + hr + 0.46
    for i, (M, labs, inc, ttl, sub_t) in enumerate(blocks):
        lines(fig, xs[i], y2, w, hl, M, labs, first=(i == 0), xlabel=(xlabel if i == len(blocks) // 2 else ""))
    return xs, w, y2 + hl


# ================================================================== figure one
def fig_types():
    W, H = 8.5, 9.1
    fig = plt.figure(figsize=(W, H))
    F.put(fig, 0.5, 0.42, "IED FORMS \u00b7 THE DISCHARGES BETWEEN THE TWO KINDS OF DENTATE SPIKE", 7.5,
          size=7, color=F.C_POS, weight="bold")
    th = F.put(fig, 0.5, 0.62,
               "The discharges are DS2-shaped: the same two sinks, in the same places. DS1 has no sink on "
               "either line.", 7.5, size=12.5, weight="bold")
    y = 0.62 + th + 0.50

    d1 = D1.reset_index(drop=True)
    M1, L1, I1 = sorted_block(P1, d1.lab.to_numpy(), d1.t.to_numpy(), d1.inc.to_numpy())
    n_ds2 = int(((E.kind == "DS") & (E.dstype == 2)).sum())
    blocks = [
        (M1, L1, I1, "DS1", "every one there is \u00b7 n = %d" % len(d1)),
        (*sub((E.kind == "IED").to_numpy()), "IED", "every one \u00b7 n = %d" % int((E.kind == "IED").sum())),
        (*sub(((E.kind == "DS") & (E.dstype == 2)).to_numpy()), "DS2",
         "80 per recording, evenly \u00b7 n = %d" % n_ds2),
    ]
    xs, w, yend = layout(fig, y, blocks, [0.26, 0.26],
                         "mean CSD (share of each event's largest)")
    y = yend + 0.42
    key_row(fig, 0.80, y, [l for l in LABS if l in set(E.lab)])
    y += 0.36
    g = {}
    for nm, (M, L) in (("DS1", (M1, L1)), ("IED", blocks[1][0:2]), ("DS2", blocks[2][0:2])):
        per = [np.nanmean(M[np.asarray(L) == l], axis=0) for l in LABS
               if (np.asarray(L) == l).sum() >= MIN_N]
        v = np.nanmean(np.vstack(per), axis=0)
        k = np.isfinite(v)
        at = lambda lo, hi: float(v[k][(UG[k] >= lo) & (UG[k] <= hi)].min())    # noqa: E731
        g[nm] = (at(-0.12, 0.12), at(0.85, 1.15), at(-1.0, -0.12))
    F.put(fig, 0.5, y,
          "Top row, one column per event, sorted by mouse then time: sink blue, source red, each event divided "
          "by its own largest current, so this is where the current is and not how much. Bottom row, the same "
          "events as lines \u2014 thin is each mouse's own average, heavy is the average OVER MICE, one mouse "
          "one vote, so a recording with 56 discharges does not stand for the lot. All three graphs share a "
          "scale. Read off the heavy lines: at the upper sink line the average discharge reaches %.2f against "
          "DS2's %.2f, and at the lower line %.2f against %.2f \u2014 the same shape at the same depths. DS1 "
          "has nothing at the upper line at all (%.2f) and its current sits ABOVE it (%.2f), which is what "
          "makes it DS1. DS1 and DS2 are the pipeline's step 3 (ICA + Kilosort), matched to these recordings "
          "by time to under 0.5 ms. DS1 is rare here \u2014 %d against %d DS2 in the same recordings, m5 has "
          "none and only %d recordings have three or more \u2014 so every DS1 was read on purpose rather than "
          "sampled, and its average is the thinnest thing on this page."
          % (g["IED"][0], g["DS2"][0], g["IED"][1], g["DS2"][1], g["DS1"][0], g["DS1"][2],
             len(d1), n_ds2, sum(1 for l in LABS if (L1 == l).sum() >= MIN_N)),
          7.5, size=6.6, color=F.SOFT, line=1.32)
    save(fig, "V_blocks_types")


# ================================================================== figure two
def fig_detector():
    W, H = 8.5, 9.1
    fig = plt.figure(figsize=(W, H))
    F.put(fig, 0.5, 0.42, "IED FORMS \u00b7 WHAT EACH DETECTOR SEES ON ITS OWN", 7.5, size=7,
          color=F.C_POS, weight="bold")
    th = F.put(fig, 0.5, 0.62, "The events only one detector found \u2014 no overlap", 7.5, size=12.5,
               weight="bold")
    y = 0.62 + th + 0.86                       # room for the two detector banners above the column titles

    def pick(kind, origin):
        return sub(((E.kind == kind) & (E.origin == origin)).to_numpy())

    blocks = [
        (*pick("DS", "incisor"), "DS", "Incisor only"),
        (*pick("IED", "incisor"), "IED", "Incisor only"),
        (*pick("DS", "doppler"), "DS", "Doppler only"),
        (*pick("IED", "doppler"), "IED", "Doppler only"),
    ]
    blocks = [(M, L, I, t, "%s \u00b7 n = %d" % (s, len(M))) for M, L, I, t, s in blocks]
    xs, w, yend = layout(fig, y, blocks, [0.18, 0.56, 0.18],
                         "mean CSD (share of each event's largest)", ticks=False)
    Wf, Hf = fig.get_size_inches()
    for a, b, nm, col in ((0, 1, "FOUND ONLY BY INCISOR", "#1f4e79"),
                          (2, 3, "FOUND ONLY BY DOPPLER (STORM)", "#d98032")):
        xc = (xs[a] + xs[b] + w) / 2.0
        fig.text(xc / Wf, 1 - (y - 0.50) / Hf, nm, fontsize=7.4, weight="bold", color=col, ha="center",
                 va="bottom")
        fig.add_artist(plt.Line2D([xs[a] / Wf, (xs[b] + w) / Wf], [1 - (y - 0.43) / Hf] * 2, color=col,
                                  lw=0.9, alpha=0.6))
    y = yend + 0.42
    key_row(fig, 0.80, y, [l for l in LABS if l in set(E.lab)], tick_note=None)
    y += 0.36
    n_both = int((E.origin == "both").sum())
    F.put(fig, 0.5, y,
          "The %d events both detectors found are left out: this asks what each one sees ALONE. Thin lines are "
          "each mouse's own average, the heavy line is the average over mice, and all four graphs share a "
          "scale. Incisor's own dentate spikes and Doppler's own are the same picture \u2014 the two sinks and "
          "the source between them, in the same places \u2014 so neither detector is finding a different kind "
          "of event, only a different slice of the same one. The two discharge columns are small (%d and %d) "
          "and 22 of the %d Doppler-only discharges are m28's, so read any difference between them as a fact "
          "about which mouse Incisor missed rather than about what Incisor misses (page 4 of the report)."
          % (n_both, int(((E.kind == "IED") & (E.origin == "incisor")).sum()),
             int(((E.kind == "IED") & (E.origin == "doppler")).sum()),
             int(((E.kind == "IED") & (E.origin == "doppler")).sum())),
          7.5, size=6.6, color=F.SOFT, line=1.32)
    save(fig, "V_blocks_detector")


fig_types()
fig_detector()
