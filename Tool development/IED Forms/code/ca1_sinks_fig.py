"""CA1 SINKS, the page (12-18). Draws what ca1_sinks.py measured.

  python ca1_sinks_fig.py   -> Menus, etc/CA1_Sinks_121826/{CA1_sinks.pdf,.png}

Reads data/ca1_sinks.csv (ca1_sinks.py) and the windows it was built from. No Jarvis import.
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                            # noqa: BLE001
    pass
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F  # noqa: E402

DATA = os.path.join(os.path.dirname(HERE), "data")
READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ied_forms")
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\CA1_Sinks_121826"
os.makedirs(OUT, exist_ok=True)
POS = {"ca1_so": 0, "ca1_sp": 1, "ca1_rad": 2, "ca1_sr": 2, "ca1_slm": 3, "dg_oml1": 4, "dg_mml1": 5,
       "dg_gcl1": 6, "hil": 7, "dg_gcl2": 8, "dg_mml2": 9, "dg_oml2": 10}
REG = [(0, "CA1 or"), (1, "CA1 pyr"), (2, "CA1 rad"), (3, "CA1 l-m"), (4, "OML"), (5, "MML"), (6, "GCL"),
       (7, "Hilus"), (8, "GCL"), (9, "MML"), (10, "OML")]
MCOL = {"m13": "#1f6f8b", "m28": "#b5651d", "m5": "#2a8c82", "m34": "#7a4fa3", "m3": "#a8326e",
        "m1": "#6b7280", "m26": "#9aa1ad", "m6": "#c3c8d0"}
KCOL = {"DS": F.C_DS, "BT": F.C_PDS, "IED": F.C_IED}
BAR = 0.20
AG = np.round(np.arange(0.0, 10.501, 0.05), 3)


def axis_of(labels):
    items = sorted((int(k), v) for k, v in labels.items())
    nums = [n for n, _ in items]
    labs = [v for _, v in items]
    runs, i = [], 0
    while i < len(items):
        j = i
        while j + 1 < len(items) and labs[j + 1] == labs[i]:
            j += 1
        runs.append((i, j, labs[i]))
        i = j + 1
    x = {}
    for a, b, name in runs:
        if name not in POS:
            continue
        p, n = POS[name], b - a + 1
        for k in range(a, b + 1):
            x[nums[k]] = p + (k - a + 0.5) / n - 0.5
    return x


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
        else:
            V[:, b] = V[:, hi[0]]
    return V


#: Out (12-18, the user's call). m1 and m6 carry one IED-class event each and m6 is the recording the lab
#: dropped from the DS work; neither is a recording this question is about. The scan table keeps them.
DROP = ("m1", "m6")
E = pd.read_csv(os.path.join(DATA, "ca1_sinks.csv"))
E = E[~E.lab.isin(DROP)].reset_index(drop=True)
E["ca1_any"] = E[["band_so_pyr", "band_rad"]].max(axis=1)
E["reached"] = E.ca1_any >= BAR
print("dropped %s; %d events over %d recordings: %s"
      % (", ".join(DROP), len(E), E.lab.nunique(), sorted(E.lab.unique())))
LAYERS = json.load(open(os.path.join(DATA, "layers.json")))

# the two pooled pictures
SUMS = {True: [np.zeros((AG.size, 161)), np.zeros((AG.size, 161))],
        False: [np.zeros((AG.size, 161)), np.zeros((AG.size, 161))]}
for lab in E.lab.unique():
    z = np.load(os.path.join(READS, "%s.npz" % lab), allow_pickle=True)
    nums = list(z["nums"])
    xs = axis_of(LAYERS[lab]["labels"])
    xcon = np.array([xs.get(int(n), np.nan) for n in nums], float)
    bidx = [nums.index(int(b)) for b in z["bad"] if int(b) in nums]
    Cb = csd(fill_bad(z["band"], bidx))
    fs = float(z["fs"])
    t = (np.arange(Cb.shape[2]) - Cb.shape[2] // 2) / fs * 1000.0
    kt, pk = np.abs(t) <= 40, np.abs(t) <= 3
    k = np.isfinite(xcon)
    o = np.argsort(xcon[k])
    gi = np.flatnonzero(k)[o]
    xg = xcon[gi]
    q = E[E.lab == lab]
    for e, got in zip(q.i.to_numpy(), q.reached.to_numpy()):
        A = Cb[int(e)]
        big = np.nanmax(np.abs(A[k][:, pk]))
        if not np.isfinite(big) or big <= 0:
            continue
        M = np.vstack([np.interp(AG, xg, A[gi, j] / big, left=np.nan, right=np.nan)
                       for j in np.flatnonzero(kt)]).T
        SUMS[bool(got)][0] += np.nan_to_num(M)
        SUMS[bool(got)][1] += ~np.isnan(M)
    print("pooled %s" % lab, flush=True)
IMG = {g: np.where(c > 0, s / np.maximum(c, 1), np.nan) for g, (s, c) in SUMS.items()}

W, H = 8.5, 9.6
fig = plt.figure(figsize=(W, H))
F.put(fig, 0.5, 0.42, "DID CURRENT REACH CA1? \u00b7 EVERY EVENT, FILTERS OPEN", 7.5, size=7,
      color=F.C_POS, weight="bold")
th = F.put(fig, 0.5, 0.62,
           "It reaches CA1 in two of these six recordings \u2014 m28 and m3 \u2014 and in m3's discharges "
           "every time.", 7.5, size=12.5, weight="bold")
y = 0.62 + th + 0.52

F.letter(fig, 0.4, y, "a", "Share of events whose current reached CA1 proper (oriens/pyramidale or radiatum)")
y += 0.34
ax = F.axes_in(fig, 0.90, y, 3.15, 1.95)
labs = sorted(E.lab.unique(), key=lambda l: -E[E.lab == l].reached.mean())
wd = 0.26
for j, kk in enumerate(("DS", "BT", "IED")):
    v, nn = [], []
    for lab in labs:
        q = E[(E.lab == lab) & (E.kind == kk)]
        v.append(100 * q.reached.mean() if len(q) else np.nan)
        nn.append(len(q))
    ax.bar(np.arange(len(labs)) + (j - 1) * wd, v, wd * 0.9, color=KCOL[kk], lw=0, label=kk)
    for i, (a_, b_) in enumerate(zip(v, nn)):
        if b_ and np.isfinite(a_):
            ax.text(i + (j - 1) * wd, a_ + 1.5, "%d" % b_, fontsize=4.6, ha="center", color=F.FAINT)
ax.set_xticks(range(len(labs)))
ax.set_xticklabels(labs, fontsize=6.0)
ax.set_ylabel("% of events reaching CA1", fontsize=6.3)
ax.set_ylim(0, 115)
ax.tick_params(labelsize=5.6)
ax.legend(fontsize=5.8, frameon=False, ncol=3, loc="upper right", handletextpad=0.3)
ax.text(0.0, 1.03, "n above each bar \u00b7 bar = %.2f of the event's own largest current" % BAR,
        transform=ax.transAxes, fontsize=5.4, color=F.SOFT, va="bottom")

ax2 = F.axes_in(fig, 4.70, y, 1.50, 1.95)
bars = [0.10, 0.15, 0.20, 0.30, 0.40]
for lab in labs:
    q = E[E.lab == lab]
    ax2.plot(bars, [100 * (q.ca1_any >= b).mean() for b in bars], marker="o", ms=2.4, lw=0.9,
             color=MCOL[lab], label=lab)
ax2.axvline(BAR, color=F.C_POS, lw=0.8, ls="--")
ax2.set_xlabel("bar (share of own largest)", fontsize=6.3)
ax2.set_ylabel("% of events", fontsize=6.3)
ax2.tick_params(labelsize=5.6)
ax2.legend(fontsize=5.2, frameon=False, ncol=2, loc="upper right", handletextpad=0.3, columnspacing=0.7)
ax2.set_title("the answer does not hang on the bar", fontsize=6.2, loc="left", color=F.SOFT)
y += 1.95 + 0.56

F.letter(fig, 0.4, y, "b", "Which part of CA1, what the filter does, and what the two groups look like")
y += 0.34
ax3 = F.axes_in(fig, 0.90, y, 2.05, 1.80)
sub_w = [("so_pyr", "oriens /\npyramidale"), ("rad", "radiatum"), ("slm", "l-m")]
for j, (fl, col, nm) in enumerate((("band", "#8aa7c8", "5\u2013100 Hz"), ("broad", "#1f4e79", "broadband"))):
    v = [100 * (E["%s_%s" % (fl, k)] >= BAR).mean() for k, _ in sub_w]
    ax3.bar(np.arange(3) + (j - 0.5) * 0.34, v, 0.3, color=col, lw=0, label=nm)
    for i, a_ in enumerate(v):
        ax3.text(i + (j - 0.5) * 0.34, a_ + 0.8, "%.0f" % a_, fontsize=5.2, ha="center", color=F.INK)
ax3.set_xticks(range(3))
ax3.set_xticklabels([w for _, w in sub_w], fontsize=5.8)
ax3.set_ylabel("% of all events", fontsize=6.3)
ax3.tick_params(labelsize=5.6)
ax3.legend(fontsize=5.8, frameon=False, loc="upper left", handletextpad=0.3)
ax3.text(0.0, 1.035, "l-m is the perforant path \u2014 the dentate's own input", transform=ax3.transAxes,
         fontsize=5.2, color=F.SOFT, va="bottom")

for kk, (got, ttl) in enumerate(((True, "reached CA1"), (False, "did not"))):
    a4 = F.axes_in(fig, 3.42 + kk * 1.48, y, 1.34, 1.80)
    # scaled to the CA1 current, not the dentate's, or CA1 is a pale smear next to a saturated dentate
    a4.imshow(IMG[got], aspect="auto", cmap="RdBu_r", vmin=-0.28, vmax=0.28, origin="upper",
              extent=[-40, 40, AG[-1], AG[0]], interpolation="nearest", rasterized=True)
    a4.set_ylim(10.5, -0.5)
    for p, _ in REG:
        a4.axhline(p, color="#dfe2e8", lw=0.3, zorder=3)
    a4.axhline(3.5, color="#b9bfca", lw=0.8, zorder=3)
    a4.set_yticks([p for p, _ in REG])
    a4.set_yticklabels([n for _, n in REG] if kk == 0 else [""] * len(REG), fontsize=5.0)
    a4.axvline(0, color="#44484f", lw=0.5, alpha=0.8)
    a4.set_xticks([-40, 0, 40])
    a4.tick_params(labelsize=5.0)
    a4.set_xlabel("ms", fontsize=6.0)
    a4.set_title("%s  (n = %d)" % (ttl, int((E.reached == got).sum())), fontsize=6.3, loc="left",
                 color=F.INK)
y += 1.80 + 0.46

F.put(fig, 0.5, y,
      "THE CORRECTION. The earlier pass asked only whether an event carried a 130\u2013250 Hz RIPPLE in CA1, "
      "found two (both m34's) and reported that as \u201conly m34\u201d. That was the wrong question. Asked "
      "properly \u2014 did current reach CA1, at any frequency \u2014 it reaches CA1 in two of these six "
      "recordings and often: %.0f%% of m28's events and %.0f%% of m3's, against effectively none in m5, m13, "
      "m26 or m34. m3's discharges reach CA1 %d times out of %d; m28's, %d of %d. The ripple and the sink are "
      "different things, and m34 is the only recording with the first while being near the bottom for the "
      "second. m1 and m6 are left out: they carry one IED-class event each, and m6 is the recording the lab "
      "dropped from the DS work.\n\n"
      "OPENING THE FILTER CHANGES IT. On the 5\u2013100 Hz band %.0f%% of events clear the bar in "
      "oriens/pyramidale; on the notched broadband, %.0f%%. Radiatum goes %.0f%% to %.0f%%. The band-pass was "
      "hiding most of it. Both are in the table; the pictures above are band-passed only because they are "
      "easier to read.\n\n"
      "WHERE IT LANDS. Oriens/pyramidale is perisomatic \u2014 CA1's own cells. Radiatum is the Schaffer "
      "collaterals, so CA3 drove it. Lacunosum-moleculare is the perforant path, the same input that drives "
      "the dentate, so an l-m sink is expected on a dentate event and is not evidence that CA1 was engaged on "
      "its own; it is counted separately and left out of \u201cCA1 proper\u201d. Coverage does not explain the "
      "differences: every recording has 4 to 17 oriens/pyramidale contacts and 6 to 15 radiatum contacts, and "
      "m5 \u2014 which reaches CA1 on no event at any bar \u2014 has 4 and 9.\n\n"
      "AND WHAT THE TWO PICTURES DO NOT SHOW. The CA1 current is weak in the mean of either group, because it "
      "is event by event rather than a fixed feature: its depth and its sign vary from one event to the next "
      "and it largely cancels when hundreds are averaged. The pictures are scaled to the CA1 current, not the "
      "dentate's, which is why the dentate is saturated. The per-event counts in a, not the averages, are "
      "where the result is.\n\n"
      "Each sublayer's deepest sink is taken at the event's peak (\u00b13 ms) and anywhere in \u00b125 ms, "
      "normalised by the event's own largest current so the recording's gain cancels. Exploratory; the "
      "per-event table is data/ca1_sinks.csv."
      % (100 * E[E.lab == "m28"].reached.mean(), 100 * E[E.lab == "m3"].reached.mean(),
         int(E[(E.lab == "m3") & (E.kind == "IED")].reached.sum()),
         int(((E.lab == "m3") & (E.kind == "IED")).sum()),
         int(E[(E.lab == "m28") & (E.kind == "IED")].reached.sum()),
         int(((E.lab == "m28") & (E.kind == "IED")).sum()),
         100 * (E.band_so_pyr >= BAR).mean(), 100 * (E.broad_so_pyr >= BAR).mean(),
         100 * (E.band_rad >= BAR).mean(), 100 * (E.broad_rad >= BAR).mean()),
      7.5, size=6.5, color=F.SOFT, line=1.30)
F.FOOTER = ("CA1 sink scan \u00b7 %d events, %d recordings, filters open \u00b7 m1 and m6 left out "
            "\u00b7 exploratory \u00b7 2026-12-18" % (len(E), E.lab.nunique()))
fig.text(0.5 / W, 1 - (H - 0.28) / H, F.FOOTER, fontsize=6.5, color=F.FAINT, ha="left", va="bottom")
F.finish(fig)
fig.savefig(os.path.join(OUT, "CA1_sinks.png"), dpi=300)
fig.savefig(os.path.join(OUT, "CA1_sinks.pdf"), dpi=600)
plt.close(fig)
print("\nwrote", os.path.join(OUT, "CA1_sinks.pdf"))
