"""IED FORMS V 5 (12-18). The four forms on the V axis: the average discharge in time, and one column per event.

  python iv5_forms.py   -> Menus, etc/IED_Forms_V_121826/V_forms_with_time.{pdf,png}

Five columns -- form 1, form 2, form 3, form 4, and the dentate spikes to compare them against -- and two rows:

  TOP     the average current source density of that group, depth against TIME (-40 to +40 ms of the event's own
          peak). This is the picture the forms were never shown in: the k-means ran on the depth profile at the
          peak alone, so the time course is a free look at whether a form is a different event or the same one.
  BOTTOM  one column per event, the depth profile at the peak, sorted by mouse -- the panel the forms were cut
          from, now on the V axis.

Everything is on the SAME normalisation as the rest of this folder: depth is the recording's own dentate V (0 the
upper blade's sink, 0.5 the source between the blades, 1 the lower blade's sink), and each event is divided by its
own largest |CSD| before anything is averaged, so colour is where the current is and never how much. The top row
shares one colour scale across all five columns and the bottom row shares another, so a column can be read
against its neighbours and the dentate spikes.

Forms are ie2_forms.py's k-means over the PCs of the IED depth profiles (k = 4 by silhouette), ordered so form 1
is the most DS-placed. Reads data/ie2_events.pkl + data/ie2_forms.npz (the windows and the forms),
data/iv1.npz + data/iv1.json (the V rulers). No Jarvis import, no recording opened.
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
os.makedirs(OUT, exist_ok=True)

E2 = pd.read_pickle(os.path.join(DATA, "ie2_events.pkl"))
Z2 = np.load(os.path.join(DATA, "ie2_forms.npz"))
Z1 = np.load(os.path.join(DATA, "iv1.npz"))
V = pd.read_pickle(os.path.join(DATA, "iv1_events.pkl"))
J1 = json.load(open(os.path.join(DATA, "iv1.json")))
J2 = json.load(open(os.path.join(DATA, "ie2_forms.json")))
UG, PU = Z1["ugrid"], Z1["pu"]
RAS, TMS = Z2["raster"], Z2["t_ms"]
MARKS = J1["marks"]
LABS = [l for l in J1["labs"] if l in MARKS]
MCOL = {"m13": "#1f6f8b", "m28": "#b5651d", "m5": "#2a8c82", "m34": "#7a4fa3", "m3": "#a8326e",
        "m1": "#6b7280", "m26": "#9aa1ad", "m6": "#c3c8d0"}
FORM_COL = ["#1f6f8b", "#b5651d", "#2a8c82", "#7a4fa3"]
UTICK = [(-1.0, "\u22121.0"), (-0.5, "\u22120.5"), (0.0, "0"), (0.5, "0.5"), (1.0, "1.0")]
ULO, UHI = -1.05, 1.25
TWIN = 40.0                     # ms either side of the event's own peak


def v_axis(ax, labels=True, words=True):
    ax.set_ylim(UHI, ULO)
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
            ax.text(0.02, u - 0.03, nm, transform=ax.get_yaxis_transform(), fontsize=5.0, color=col,
                    ha="left", va="bottom", zorder=7)


# ------------------------------------------------------------------ the two tables, joined by (mouse, time)
E2 = E2.reset_index(drop=True)
E2["rasrow"] = np.arange(len(E2))              # its row in Z2["raster"], kept across any later filtering
vkey = {(str(l), round(float(t), 4)): i for i, (l, t) in enumerate(zip(V.lab, V.t))}
E2["vrow"] = [vkey.get((str(l), round(float(t), 4))) for l, t in zip(E2.lab, E2.t)]
assert E2.vrow.notna().all(), "an event of the forms table is not in the V table"
E2["vrow"] = E2.vrow.astype(int)
E2["form1"] = E2.form + 1                                      # the page's own numbering

# THE STRAYS ARE OUT OF THIS PAGE (12-18, the user's call). m1 carries exactly ONE IED-class event -- a single
# border crossing in a recording with no interictal activity to speak of. One event cannot describe a recording
# and it lands in whatever cluster is going whatever it looks like, so it was padding form 3 with a mouse that
# has no discharges. A discharge is drawn here only where its own recording has at least MIN_IED of them.
# Their dentate spikes stay in the DS column: those are the reference and there is nothing wrong with them.
# This is a decision about THIS FIGURE for now -- the rest of the folder still counts all 154.
MIN_IED = 3
_n = E2[E2.kind == "IED"].lab.value_counts()
STRAY = sorted(_n[_n < MIN_IED].index)
_drop = (E2.kind == "IED") & E2.lab.isin(STRAY)
if _drop.any():
    print("strays dropped (a recording needs %d discharges): %s"
          % (MIN_IED, ", ".join("%s %d" % (l, _n[l]) for l in STRAY)))
    E2 = E2[~_drop].reset_index(drop=True)
print("forms: %s   DS in the same windows: %d"
      % (dict(E2[E2.form1 > 0].form1.value_counts().sort_index()), int((E2.kind == "DS").sum())))


# ------------------------------------------------------------------ the time rasters, onto the V axis
def u_weights(ucon, grid):
    """(n_grid x n_contacts) linear interpolation weights, and which grid rows are inside the probe."""
    o = np.argsort(ucon)
    u = np.asarray(ucon, float)[o]
    W = np.zeros((grid.size, len(ucon)), np.float32)
    ok = np.zeros(grid.size, bool)
    idx = np.searchsorted(u, grid)
    for g in range(grid.size):
        i = int(idx[g])
        if i <= 0 or i >= u.size or not np.isfinite(u[i]) or not np.isfinite(u[i - 1]):
            continue
        span = u[i] - u[i - 1]
        if span <= 0:
            continue
        wa = (u[i] - grid[g]) / span
        W[g, o[i - 1]] = wa
        W[g, o[i]] = 1.0 - wa
        ok[g] = True
    return W, ok


keep_u = (UG >= ULO) & (UG <= UHI)
GU = UG[keep_u]
keep_t = np.abs(TMS) <= TWIN
TT = TMS[keep_t]
Wm = {}
for lab in LABS:
    Wm[lab] = u_weights(np.asarray(MARKS[lab]["u_contacts"], float), GU)

sum_, cnt_ = {}, {}


def add(group, rows):
    """Accumulate a group's mean time raster without stacking 800 of them in memory."""
    s = np.zeros((GU.size, TT.size), np.float64)
    c = np.zeros((GU.size, TT.size), np.float64)
    for i in rows:
        lab = E2.lab.iloc[i]
        W, ok = Wm[lab]
        r = RAS[int(E2.rasrow.iloc[i])][:, keep_t].astype(np.float32)   # already /its own largest
        m = W @ np.nan_to_num(r, nan=0.0)
        good = np.isfinite(r).all(axis=0)                      # a contact column that is all finite
        m[~ok, :] = np.nan
        s += np.nan_to_num(m, nan=0.0)
        c += (~np.isnan(m)).astype(float) * good[None, :]
    sum_[group], cnt_[group] = s, c
    return np.where(c > 0, s / np.maximum(c, 1), np.nan)


GROUPS = [("form 1", FORM_COL[0], E2.index[(E2.form1 == 1)].to_numpy()),
          ("form 2", FORM_COL[1], E2.index[(E2.form1 == 2)].to_numpy()),
          ("form 3", FORM_COL[2], E2.index[(E2.form1 == 3)].to_numpy()),
          ("form 4", FORM_COL[3], E2.index[(E2.form1 == 4)].to_numpy()),
          ("DS", "#2f6db5", E2.index[(E2.kind == "DS")].to_numpy())]
MEANS, COLS, LABSOF = {}, {}, {}
for nm, _c, rows in GROUPS:
    order = np.lexsort((E2.t.to_numpy()[rows],
                        np.array([LABS.index(l) if l in LABS else 99 for l in E2.lab.to_numpy()[rows]])))
    rows = rows[order]
    MEANS[nm] = add(nm, rows)
    COLS[nm] = PU[E2.vrow.to_numpy()[rows]]
    LABSOF[nm] = E2.lab.to_numpy()[rows]
    print("%-7s n = %4d   mice %s" % (nm, len(rows), ", ".join(sorted(set(LABSOF[nm])))))

VMAX_T = float(np.nanmax([np.nanmax(np.abs(MEANS[n])) for n, _c, _r in GROUPS]))
print("top row shares a colour scale of +-%.2f; bottom row +-1.00" % VMAX_T)


# ------------------------------------------------------------------ the page
W, H = 8.5, 8.2
fig = plt.figure(figsize=(W, H))
F.put(fig, 0.5, 0.42, "IED FORMS \u00b7 THE FOUR FORMS IN TIME, AGAINST THE DENTATE SPIKES", 7.5, size=7,
      color=F.C_POS, weight="bold")
th = F.put(fig, 0.5, 0.62,
           "The four forms are four recordings \u2014 and in time all four are the same event",
           7.5, size=12.5, weight="bold")
y = 0.62 + th + 0.56

x0, wtot, gap = 0.80, 6.92, 0.14
w = (wtot - 4 * gap) / 5.0
xs = [x0 + i * (w + gap) for i in range(5)]
hT, hB = 2.05, 2.05

# ---- row one: depth against time
for i, (nm, col, _r) in enumerate(GROUPS):
    ax = F.axes_in(fig, xs[i], y, w, hT)
    M = MEANS[nm]
    ax.imshow(M, aspect="auto", cmap="RdBu_r", vmin=-VMAX_T, vmax=VMAX_T, origin="upper",
              extent=[TT[0], TT[-1], GU[-1], GU[0]], interpolation="nearest", rasterized=True)
    v_axis(ax, labels=(i == 0), words=(i == 0))
    ax.axvline(0, color="#44484f", lw=0.5, alpha=0.7, zorder=4)
    ax.set_xlim(TT[0], TT[-1])
    ax.set_xticks([-40, -20, 0, 20, 40])
    ax.tick_params(labelsize=5.2)
    if i == 2:
        ax.set_xlabel("ms from the event's own peak", fontsize=6.2)
    fig.text((xs[i] + w / 2) / W, 1 - (y - 0.30) / H, nm, fontsize=8.0, weight="bold", color=col,
             ha="center", va="bottom")
    fig.text((xs[i] + w / 2) / W, 1 - (y - 0.17) / H, "n = %d" % len(LABSOF[nm]), fontsize=5.8,
             color=F.SOFT, ha="center", va="bottom")
    who = sorted(set(LABSOF[nm]), key=lambda l: -(LABSOF[nm] == l).sum())
    said = (", ".join(who) if len(who) <= 3 else "%d recordings" % len(who))
    fig.text((xs[i] + w / 2) / W, 1 - (y - 0.055) / H, said, fontsize=5.6,
             color=(MCOL[who[0]] if len(who) == 1 else F.FAINT), weight=("bold" if len(who) == 1 else "normal"),
             ha="center", va="bottom")
F.put(fig, 0.5, y - 0.52, "a   the average discharge, depth against time", 4.0, size=7.4, weight="bold")

# ---- row two: one column per event
y2 = y + hT + 0.68
for i, (nm, col, _r) in enumerate(GROUPS):
    labs = LABSOF[nm]
    bar = F.axes_in(fig, xs[i], y2, w, 0.09)
    for k, l in enumerate(labs):
        bar.add_patch(plt.Rectangle((k, 0), 1, 1, color=MCOL.get(l, "#cccccc"), lw=0))
    bar.set_xlim(0, max(1, len(labs)))
    bar.set_ylim(0, 1)
    bar.axis("off")
    if i == 0:
        bar.text(-0.02, 0.5, "mouse", transform=bar.transAxes, fontsize=5.4, color=F.SOFT, ha="right",
                 va="center")
    ax = F.axes_in(fig, xs[i], y2 + 0.13, w, hB)
    M = COLS[nm][:, keep_u]
    ax.imshow(M.T, aspect="auto", cmap="RdBu_r", vmin=-1, vmax=1, origin="upper",
              extent=[0, len(M), GU[-1], GU[0]], interpolation="nearest", rasterized=True)
    v_axis(ax, labels=(i == 0), words=False)
    ax.set_xlim(0, max(1, len(M)))
    ax.set_xticks([])
    ax.tick_params(labelsize=5.2)
    if i == 2:
        ax.set_xlabel("one column per event, sorted by mouse", fontsize=6.2)
F.put(fig, 0.5, y2 - 0.26, "b   every event behind it, at its own peak", 4.0, size=7.4, weight="bold")

y3 = y2 + 0.13 + hB + 0.40
hs = [Line2D([], [], ls="", marker="s", ms=4.6, mfc=MCOL[l], mec="none", label=l)
      for l in LABS if l in set(E2.lab)]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.80 / W, 1 - y3 / H), ncol=len(hs), frameon=False,
           fontsize=6.0, handletextpad=0.35, columnspacing=0.9)
y3 += 0.32
tab = pd.crosstab(E2[E2.form1 > 0].form1, E2[E2.form1 > 0].lab)
said = "; ".join(
    "form %d is %s" % (f, " + ".join("%d %s" % (int(tab.loc[f, l]), l)
                                     for l in sorted(tab.columns, key=lambda c: -tab.loc[f, c])
                                     if tab.loc[f, l] > 0))
    for f in sorted(tab.index))
F.put(fig, 0.5, y3,
      "THE MOUSE BAR UNDER ROW b IS THE RESULT. %s. Every form is one recording's discharges and every "
      "recording's discharges are one form, so the k-means that cut these forms was a mouse classifier \u2014 "
      "it sorted the recordings, not the events. Row a is the check that could have rescued them and does not: "
      "the forms were cut on the depth profile at the PEAK alone, so the time course was never fitted, and in "
      "time all four are the same event as each other and as the dentate spikes beside them \u2014 a sink at "
      "the upper blade and a deeper one at the lower, both within about 10 ms of the peak, with the source "
      "between. What differs between the columns is how much weight is on each blade, which is what differs "
      "between these mice. Sink blue, source red; depth is each recording's own dentate V (0 its upper blade's "
      "sink, 0.5 the source, 1 its lower blade's) and each event is divided by its own largest |CSD| before "
      "averaging, so colour is WHERE the current is and never how much. Row a's five columns share one colour "
      "scale (\u00b1%.2f, set by the strongest) and row b's share another (\u00b11). The DS column is the %d "
      "sampled dentate spikes of the same %d recordings, read the same way. Strays are out: a recording needs "
      "at least %d discharges to be drawn here, which takes m1's single border crossing out of form 3 (m26 and "
      "m6 have one each too and were never in the forms table). Their dentate spikes stay \u2014 those are the "
      "reference and there is nothing wrong with them."
      % (said, VMAX_T, len(LABSOF["DS"]), len(set(LABSOF["DS"])), MIN_IED),
      7.5, size=6.6, color=F.SOFT, line=1.32)

F.finish(fig)
fig.savefig(os.path.join(OUT, "V_forms_with_time.png"), dpi=300)
fig.savefig(os.path.join(OUT, "V_forms_with_time.pdf"), dpi=600)
plt.close(fig)
print("wrote", os.path.join(OUT, "V_forms_with_time.pdf"))
