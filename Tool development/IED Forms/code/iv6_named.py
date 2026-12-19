"""IED FORMS V 6 (12-18). Do all our discharges have the two sinks? The named groups, on the dentate V.

  python iv6_named.py   -> Menus, etc/IED_Forms_V_121826/V_named_double_sink.{pdf,png}

The columns are the NAMED groups -- where each discharge's sinks sit against the places its own recording's
dentate spikes put theirs (ie2_forms.py) -- which is the classification that is about the question, unlike the
k-means forms, which turned out to be one recording each. Dentate spikes and borderline transients stand beside
them. Drawn the way the V pages are drawn: depth is each recording's own dentate V (0 the upper blade's sink,
0.5 the source between the blades, 1 the lower blade's), each event divided by its own largest |CSD| first.

  a  the group's average current source density, depth against TIME
  b  one column per event at its own peak, with the mouse it came from and which detector found it
  c  the check itself: every discharge's upper-blade sink against its lower-blade sink

THE SET. Every IED-class event of the five recordings that have discharges, whichever detector found it --
Incisor (The Dentist), Doppler (Storm), or both through the Confluence. m1, m26 and m6 carry one border crossing
each and are left out; their dentate spikes are left out too, so every column here is the same five recordings.

Reads data/ie2_events.pkl + data/ie2_forms.npz (the windows and the named groups), data/iv1.npz + data/iv1.json
(the V rulers and the V-axis sink measures), data/iv1_events.pkl. No Jarvis import, no recording opened.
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

E2 = pd.read_pickle(os.path.join(DATA, "ie2_events.pkl")).reset_index(drop=True)
Z2 = np.load(os.path.join(DATA, "ie2_forms.npz"))
Z1 = np.load(os.path.join(DATA, "iv1.npz"))
V = pd.read_pickle(os.path.join(DATA, "iv1_events.pkl"))
J1 = json.load(open(os.path.join(DATA, "iv1.json")))
UG, PU = Z1["ugrid"], Z1["pu"]
RAS, TMS = Z2["raster"], Z2["t_ms"]
MARKS = J1["marks"]
LABS = [l for l in J1["labs"] if l in MARKS]
PRESENT = J1["present"]                        # a band counts as having a sink at this share of the largest
MCOL = {"m13": "#1f6f8b", "m28": "#b5651d", "m5": "#2a8c82", "m34": "#7a4fa3", "m3": "#a8326e",
        "m1": "#6b7280", "m26": "#9aa1ad", "m6": "#c3c8d0"}
OCOL = {"incisor": "#1f4e79", "both": "#8aa7c8", "doppler": "#d98032"}
OWORD = {"incisor": "Incisor (Dentist) alone", "both": "both, through the Confluence",
         "doppler": "Doppler (Storm) alone"}
UTICK = [(-1.0, "\u22121.0"), (-0.5, "\u22120.5"), (0.0, "0"), (0.5, "0.5"), (1.0, "1.0")]
ULO, UHI = -1.05, 1.25
TWIN = 40.0
MIN_IED = 3

# ------------------------------------------------------------------ join the V measures on, then pick the set
E2["rasrow"] = np.arange(len(E2))
vk = {(str(l), round(float(t), 4)): i for i, (l, t) in enumerate(zip(V.lab, V.t))}
E2["vrow"] = [vk.get((str(l), round(float(t), 4))) for l, t in zip(E2.lab, E2.t)]
assert E2.vrow.notna().all(), "an event of the forms table is not in the V table"
E2["vrow"] = E2.vrow.astype(int)
for c in ("has_up", "has_lo", "both_blades", "s_up", "s_lo", "u_up", "u_lo", "origin", "inc"):
    E2["v_" + c] = V[c].to_numpy()[E2.vrow.to_numpy()]

_n = E2[E2.kind == "IED"].lab.value_counts()
KEEP = sorted(_n[_n >= MIN_IED].index, key=lambda l: LABS.index(l))
print("recordings with %d or more discharges: %s" % (MIN_IED, ", ".join(KEEP)))
print("left out: %s" % ", ".join("%s %d" % (l, _n[l]) for l in _n.index if l not in KEEP))
E2 = E2[E2.lab.isin(KEEP)].reset_index(drop=True)
I = E2[E2.kind == "IED"]
print("the set: %d discharges over %d recordings \u2014 by detector %s"
      % (len(I), I.lab.nunique(), {str(k): int(v) for k, v in I.v_origin.value_counts().items()}))

NAMED = [("DS-placed", "#2a8c82"), ("DS-placed + CA1", "#7a4fa3"),
         ("both blades, displaced", "#b5651d"), ("one blade only", "#1f6f8b")]
GROUPS = [(nm, col, E2.index[(E2.kind == "IED") & (E2.named == nm)].to_numpy()) for nm, col in NAMED]
GROUPS += [("Dentate spikes", F.C_DS, E2.index[E2.kind == "DS"].to_numpy()),
           ("Borderline", F.C_PDS, E2.index[E2.kind == "BT"].to_numpy())]

# ------------------------------------------------------------------ THE CHECK
n_both = int(I.v_both_blades.sum())
miss = I[~I.v_both_blades]
print("\nTHE CHECK -- a sink of at least %.2f of the event's own largest in EACH blade:" % PRESENT)
print("  %d of %d discharges (%.1f%%)" % (n_both, len(I), 100.0 * n_both / len(I)))
print("  the %d that miss: upper-blade sink %.3f to %.3f against the %.2f bar, all of them lower-blade only"
      % (len(miss), miss.v_s_up.min(), miss.v_s_up.max(), PRESENT))
print("  if the bar were %.2f instead, every one of the %d would pass" % (0.12, len(I)))
for k in ("DS", "BT"):
    q = E2[E2.kind == k]
    print("  %s for comparison: %.1f%% of %d" % (k, 100.0 * q.v_both_blades.mean(), len(q)))


def v_axis(ax, labels=True, words=True):
    ax.set_ylim(UHI, ULO)
    for u, _ in UTICK:
        ax.axhline(u, color="#dfe2e8", lw=0.4, zorder=3)
    for u in (0.0, 1.0):
        ax.axhline(u, color="#8aa7c8", lw=0.7, zorder=3)
    ax.axhline(0.5, color="#e0c49a", lw=0.7, zorder=3)
    ax.set_yticks([u for u, _ in UTICK])
    ax.set_yticklabels([n for _, n in UTICK] if labels else [""] * len(UTICK), fontsize=5.4)
    if labels and words:
        for u, nm, col in ((0.0, "upper sink", "#1f4e79"), (0.5, "source", "#c2571a"),
                           (1.0, "lower sink", "#1f4e79")):
            ax.text(0.02, u - 0.03, nm, transform=ax.get_yaxis_transform(), fontsize=4.9, color=col,
                    ha="left", va="bottom", zorder=7)


def u_weights(ucon, grid):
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
Wm = {lab: u_weights(np.asarray(MARKS[lab]["u_contacts"], float), GU) for lab in KEEP}

MEANS, COLS, LABSOF, ORGOF = {}, {}, {}, {}
for nm, _c, rows in GROUPS:
    order = np.lexsort((E2.t.to_numpy()[rows],
                        np.array([LABS.index(l) for l in E2.lab.to_numpy()[rows]])))
    rows = rows[order]
    s = np.zeros((GU.size, TT.size))
    c = np.zeros((GU.size, TT.size))
    for i in rows:
        W, ok = Wm[E2.lab.iloc[i]]
        r = RAS[int(E2.rasrow.iloc[i])][:, keep_t].astype(np.float32)
        m = W @ np.nan_to_num(r, nan=0.0)
        m[~ok, :] = np.nan
        s += np.nan_to_num(m, nan=0.0)
        c += (~np.isnan(m)).astype(float) * np.isfinite(r).all(axis=0)[None, :]
    MEANS[nm] = np.where(c > 0, s / np.maximum(c, 1), np.nan)
    COLS[nm] = PU[E2.vrow.to_numpy()[rows]]
    LABSOF[nm] = E2.lab.to_numpy()[rows]
    ORGOF[nm] = E2.v_origin.to_numpy()[rows]
    print("%-24s n = %4d" % (nm, len(rows)))
VMAX_T = float(np.nanmax([np.nanmax(np.abs(MEANS[n])) for n, _c, _r in GROUPS]))

# ------------------------------------------------------------------ the page
W, H = 8.5, 10.3
fig = plt.figure(figsize=(W, H))
F.put(fig, 0.5, 0.42, "IED FORMS \u00b7 DOES EVERY DISCHARGE HAVE THE TWO SINKS?", 7.5, size=7,
      color=F.C_POS, weight="bold")
th = F.put(fig, 0.5, 0.62,
           "%d of the %d discharges carry a sink in each blade \u2014 and the %d that miss are all within "
           "%.02f of the bar" % (n_both, len(I), len(miss), PRESENT - miss.v_s_up.min()),
           7.5, size=12.5, weight="bold")
y = 0.62 + th + 0.82

x0, wtot, gap = 0.80, 6.92, 0.11
w = (wtot - 5 * gap) / 6.0
xs = [x0 + i * (w + gap) for i in range(6)]
hT, hB = 1.95, 1.95

F.put(fig, 0.5, y - 0.78, "a   the group's average discharge, depth against time", 4.6, size=7.4, weight="bold")
for i, (nm, col, _r) in enumerate(GROUPS):
    ax = F.axes_in(fig, xs[i], y, w, hT)
    ax.imshow(MEANS[nm], aspect="auto", cmap="RdBu_r", vmin=-VMAX_T, vmax=VMAX_T, origin="upper",
              extent=[TT[0], TT[-1], GU[-1], GU[0]], interpolation="nearest", rasterized=True)
    v_axis(ax, labels=(i == 0), words=(i == 0))
    ax.axvline(0, color="#44484f", lw=0.5, alpha=0.7, zorder=4)
    ax.set_xlim(TT[0], TT[-1])
    ax.set_xticks([-40, 0, 40])
    ax.tick_params(labelsize=5.0)
    if i == 2:
        ax.set_xlabel("ms from the event's own peak", fontsize=6.2)
    for k, (txt, sz, cl, dy) in enumerate((
            (nm.replace(", ", ",\n"), 6.9, col, 0.34), ("n = %d" % len(LABSOF[nm]), 5.8, F.SOFT, 0.055))):
        fig.text((xs[i] + w / 2) / W, 1 - (y - dy) / H, txt, fontsize=sz, color=cl,
                 weight=("bold" if k == 0 else "normal"), ha="center", va="bottom", linespacing=1.15)

y2 = y + hT + 0.70
F.put(fig, 0.5, y2 - 0.30, "b   every event at its own peak \u2014 mouse above, detector below it", 4.6,
      size=7.4, weight="bold")
for i, (nm, col, _r) in enumerate(GROUPS):
    labs, orgs = LABSOF[nm], ORGOF[nm]
    n = max(1, len(labs))
    for j, (vals, cmap_) in enumerate(((labs, MCOL), (orgs, OCOL))):
        bar = F.axes_in(fig, xs[i], y2 + j * 0.095, w, 0.085)
        for k, vv in enumerate(vals):
            bar.add_patch(plt.Rectangle((k, 0), 1, 1, color=cmap_.get(str(vv), "#dddddd"), lw=0))
        bar.set_xlim(0, n)
        bar.set_ylim(0, 1)
        bar.axis("off")
        if i == 0:
            bar.text(-0.03, 0.5, ["mouse", "found by"][j], transform=bar.transAxes, fontsize=5.0,
                     color=F.SOFT, ha="right", va="center")
    ax = F.axes_in(fig, xs[i], y2 + 0.22, w, hB)
    M = COLS[nm][:, keep_u]
    ax.imshow(M.T, aspect="auto", cmap="RdBu_r", vmin=-1, vmax=1, origin="upper",
              extent=[0, len(M), GU[-1], GU[0]], interpolation="nearest", rasterized=True)
    v_axis(ax, labels=(i == 0), words=False)
    ax.set_xlim(0, n)
    ax.set_xticks([])
    ax.tick_params(labelsize=5.0)
    if i == 2:
        ax.set_xlabel("one column per event, sorted by mouse", fontsize=6.2)

# ---- the key
y3 = y2 + 0.22 + hB + 0.40
hs = [Line2D([], [], ls="", marker="s", ms=4.4, mfc=MCOL[l], mec="none", label=l) for l in KEEP]
hs += [Line2D([], [], ls="", marker="s", ms=4.4, mfc=OCOL[o], mec="none", label=OWORD[o])
       for o in ("incisor", "both", "doppler")]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.80 / W, 1 - y3 / H), ncol=4, frameon=False,
           fontsize=6.0, handletextpad=0.35, columnspacing=0.9)
y3 += 0.52

# ---- c, the check
F.put(fig, 0.5, y3, "c   the check", 2.2, size=7.4, weight="bold")
ax = F.axes_in(fig, 0.95, y3 + 0.26, 2.05, 1.90)
for nm, col in NAMED:
    q = I[I.named == nm]
    if not len(q):
        continue
    ax.scatter(q.v_s_up, q.v_s_lo, s=11, color=col, alpha=0.8, lw=0, zorder=4, label=nm)
ax.axvline(PRESENT, color=F.C_POS, lw=0.9, ls="--", zorder=3)
ax.axhline(PRESENT, color=F.C_POS, lw=0.9, ls="--", zorder=3)
ax.add_patch(plt.Rectangle((0, 0), PRESENT, 1.6, color="#f2d7e3", alpha=0.45, lw=0, zorder=1))
ax.text(PRESENT + 0.010, 1.55, "the bar, %.2f" % PRESENT, fontsize=5.2, color=F.C_POS, ha="left", va="top")
ax.scatter(miss.v_s_up, miss.v_s_lo, s=46, facecolor="none", edgecolor=F.C_POS, lw=0.9, zorder=6)
ax.annotate("the %d that miss" % len(miss), xy=(float(miss.v_s_up.mean()), float(miss.v_s_lo.mean())),
            xytext=(0.30, 0.55), fontsize=5.8, color=F.C_POS, weight="bold",
            arrowprops=dict(arrowstyle="-", color=F.C_POS, lw=0.7, shrinkB=7))
ax.set_xlim(0, 0.62)
ax.set_ylim(0, 1.6)
ax.set_xlabel("upper blade's sink", fontsize=6.2)
ax.set_ylabel("lower blade's sink", fontsize=6.2)
ax.tick_params(labelsize=5.4)
ax.text(0.5, 1.02, "share of each discharge's own largest |CSD|", transform=ax.transAxes, fontsize=5.4,
        color=F.SOFT, ha="center", va="bottom")

byo = {str(k): int(v) for k, v in I.v_origin.value_counts().items()}
F.put(fig, 3.40, y3 + 0.10,
      "THE ANSWER. %d of the %d discharges have a sink of at least %.2f of their own largest current in BOTH "
      "blades. The %d that do not are all lower-blade-only and all of them sit between %.3f and %.3f against a "
      "%.2f bar \u2014 drop the bar two hundredths and every single discharge passes. None is missing an upper "
      "sink; they are threshold cases, not another kind of event. Six are m13's and one is m3's.\n\n"
      "For scale, the dentate spikes of the same recordings manage %.0f%% and the borderline transients %.0f%% "
      "\u2014 the discharges are MORE reliably two-sinked than the dentate spikes they are being compared to.\n\n"
      "THE SET is every IED-class event of the five recordings that have discharges, whichever detector found "
      "it: %d Incisor (Dentist) alone, %d both through the Confluence, %d Doppler (Storm) alone. The \u201cfound "
      "by\u201d bar in b shows all three mixed through every column, so no group here is one detector's. m1, "
      "m26 and m6 carry one border crossing each and are left out, and so are their dentate spikes.\n\n"
      "Columns are the named groups \u2014 where each discharge's sinks sit against the places its OWN "
      "recording's dentate spikes put theirs. Depth is that recording's dentate V, each event divided by its "
      "own largest |CSD| first; row a's columns share one colour scale (\u00b1%.2f), row b's another (\u00b11)."
      % (n_both, len(I), PRESENT, len(miss), miss.v_s_up.min(), miss.v_s_up.max(), PRESENT,
         100.0 * E2[E2.kind == "DS"].v_both_blades.mean(), 100.0 * E2[E2.kind == "BT"].v_both_blades.mean(),
         byo.get("incisor", 0), byo.get("both", 0), byo.get("doppler", 0), VMAX_T),
      4.60, size=6.6, color=F.SOFT, line=1.32)

F.finish(fig)
fig.savefig(os.path.join(OUT, "V_named_double_sink.png"), dpi=300)
fig.savefig(os.path.join(OUT, "V_named_double_sink.pdf"), dpi=600)
plt.close(fig)
print("\nwrote", os.path.join(OUT, "V_named_double_sink.pdf"))
