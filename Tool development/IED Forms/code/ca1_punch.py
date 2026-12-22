"""CA1 PUNCH (12-18). Every event scanned; what punches CA1, and what goes with it.

  python ca1_punch.py   -> Menus, etc/CA1_Punch_121826/{CA1_punch.pdf,.png,CA1_punch_battery.csv}

THE SCAN. All 971 events of the eight read recordings -- every IED, every borderline transient, and 80 dentate
spikes per recording. An event "punches CA1" when its 130-250 Hz burst is both large against its OWN pre-event
baseline and specifically in CA1 rather than everywhere. Both halves are ratios, so neither depends on the
recording's gain, and the second is not optional: a 2,000 uV dentate transient pushed through a 130-250 Hz
filter makes a convincing fake ripple on every contact it reaches.

  CA1 enhancement   best CA1 contact's 130-250 Hz envelope peak / that contact's own baseline
  LAYER CONTRAST    that number divided by the same number computed in the dentate

THE HUNCH, AND WHY THE NAIVE MEASURE AGREES WITH IT. "A relatively larger sink in the DG compared to the mouse's
own sink." Against raw CA1 enhancement the hunch looks strongly right: rho +0.42, the same sign in all eight
recordings. Against the LAYER CONTRAST it reverses: rho -0.17, the same sign in seven of eight. Both cannot be
true of the same thing, and the reason is the control -- a big dentate event lifts the high-frequency signal on
every contact, CA1 included, so raw CA1 enhancement partly measures the size of the dentate event. Once that is
divided out, a bigger dentate event goes with LESS CA1-specific activity, not more.

Reads data/ca1_scan.csv (ca1_scan.py) and the m34 windows. No Jarvis import.
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats as st  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                            # noqa: BLE001
    pass
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F  # noqa: E402

DATA = os.path.join(os.path.dirname(HERE), "data")
READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ied_forms")
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\CA1_Punch_121826"
os.makedirs(OUT, exist_ok=True)
MCOL = {"m13": "#1f6f8b", "m28": "#b5651d", "m5": "#2a8c82", "m34": "#7a4fa3", "m3": "#a8326e",
        "m1": "#6b7280", "m26": "#9aa1ad", "m6": "#c3c8d0"}
KCOL = {"DS": F.C_DS, "BT": F.C_PDS, "IED": F.C_IED}
Z_BAR, LAY_BAR = 5.0, 2.0

E = pd.read_csv(os.path.join(DATA, "ca1_scan.csv"))
E["lay"] = (E.ripple_over_base / E.ripple_dg_over_base.clip(lower=1e-9))
E["loglay"] = np.log10(E.lay.clip(lower=1e-6))
E["t_frac"] = E.groupby("lab").t_s.rank(pct=True)
E["kind_n"] = E.kind.map({"DS": 0, "BT": 1, "IED": 2})
# each recording judged against its own events
E["z"] = E.groupby("lab").loglay.transform(
    lambda v: (v - v.median()) / max(1.4826 * np.median(np.abs(v - v.median())), 1e-9))
E["punch"] = (E.z >= Z_BAR) & (E.lay >= LAY_BAR)
HIT = E[E.punch].sort_values("t_s")
print("punches CA1: %d of %d events, recordings %s, classes %s"
      % (E.punch.sum(), len(E), dict(HIT.lab.value_counts()), dict(HIT.kind.value_counts())))

# ------------------------------------------------------------------ the battery
PRED = [("dg_sink_rel", "dentate sink / own DS median", True), ("amp", "largest amplitude", False),
        ("hf", "fast power 240\u2013420 Hz", False), ("hw", "half-width", False),
        ("rad_sink", "CA1 radiatum sink (slow)", False), ("pyr_source", "CA1 pyramidale source (slow)", False),
        ("slm_sink", "CA1 l-m sink (perforant path)", False), ("balance", "blade balance", False),
        ("up_sink", "upper blade sink", False), ("lo_sink", "lower blade sink", False),
        ("kind_n", "class  DS \u2192 BT \u2192 IED", False), ("t_frac", "when in the session", False)]


def battery(outcome):
    rows = []
    for col, what, _h in PRED:
        rs, ps = [], []
        for _lab, q in E.groupby("lab"):
            v = q[[col, outcome]].dropna()
            if len(v) < 15 or v[col].nunique() < 3:
                continue
            r, p = st.spearmanr(v[col], v[outcome])
            if np.isfinite(r):
                rs.append(float(r))
                ps.append(max(float(p), 1e-16))
        if not rs:
            continue
        zz = np.sum([np.sign(r) * st.norm.isf(p / 2) for r, p in zip(rs, ps)]) / np.sqrt(len(rs))
        rows.append({"predictor": col, "what": what, "median_rho": float(np.median(rs)),
                     "n_recordings": len(rs),
                     "same_sign": int(sum(np.sign(r) == np.sign(np.median(rs)) for r in rs)),
                     "stouffer_p": float(2 * st.norm.sf(abs(zz)))})
    return pd.DataFrame(rows)


B_lay = battery("loglay")
B_raw = battery("ripple_over_base")
BT = B_lay.merge(B_raw, on=["predictor", "what"], suffixes=("_layer", "_raw"))
BT.to_csv(os.path.join(OUT, "CA1_punch_battery.csv"), index=False)
print("\nbattery (outcome = layer contrast):")
print(B_lay.sort_values("median_rho", key=abs, ascending=False).round(3).to_string(index=False))

# ------------------------------------------------------------------ the three, for panel d
POS = {"ca1_so": 0, "ca1_sp": 1, "ca1_rad": 2, "ca1_sr": 2, "ca1_slm": 3, "dg_oml1": 4, "dg_mml1": 5,
       "dg_gcl1": 6, "hil": 7, "dg_gcl2": 8, "dg_mml2": 9, "dg_oml2": 10}
REG = [(0, "CA1 or"), (1, "CA1 pyr"), (2, "CA1 rad"), (3, "CA1 l-m"), (4, "OML"), (5, "MML"), (6, "GCL"),
       (7, "Hilus"), (8, "GCL"), (9, "MML"), (10, "OML")]
LAYERS = json.load(open(os.path.join(DATA, "layers.json")))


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


# ------------------------------------------------------------------ the page
W, H = 8.5, 10.0
fig = plt.figure(figsize=(W, H))
F.put(fig, 0.5, 0.42, "CA1 PUNCH \u00b7 ALL 971 EVENTS SCANNED, AND WHAT GOES WITH IT", 7.5, size=7,
      color=F.C_POS, weight="bold")
th = F.put(fig, 0.5, 0.62,
           "Only m34 has events that punch CA1 \u2014 and the hunch is what the uncontrolled measure says, not "
           "what the controlled one does.", 7.5, size=12.5, weight="bold")
y = 0.62 + th + 0.52

# ---- a: the scan
F.letter(fig, 0.4, y, "a", "Every event: how big the CA1 burst is, and whether it is CA1's rather than everywhere's")
y += 0.34
ax = F.axes_in(fig, 0.86, y, 3.05, 2.35)
for lab in MCOL:
    q = E[E.lab == lab]
    if not len(q):
        continue
    ax.scatter(q.lay, q.ripple_over_base, s=9, color=MCOL[lab], alpha=0.65, lw=0, label=lab,
               rasterized=True)
ax.axvline(LAY_BAR, color=F.C_POS, lw=0.9, ls="--")
ax.set_xscale("log")
ax.set_yscale("log")
for _, r in HIT.iterrows():
    ax.scatter([r.lay], [r.ripple_over_base], s=70, facecolor="none", edgecolor=F.C_POS, lw=1.1, zorder=6)
ax.annotate("the %d that punch\n(all m34, all BTs)" % len(HIT),
            xy=(float(HIT.lay.median()), float(HIT.ripple_over_base.median())),
            xytext=(0.30, 0.86), textcoords="axes fraction", fontsize=6.0, color=F.C_POS, weight="bold",
            arrowprops=dict(arrowstyle="-", color=F.C_POS, lw=0.7, shrinkB=9))
ax.text(LAY_BAR * 1.12, ax.get_ylim()[0] * 1.4, "fast activity is CA1's \u2192", fontsize=5.6,
        color=F.C_POS, ha="left")
ax.set_xlabel("layer contrast  (CA1 enhancement \u00f7 dentate enhancement)", fontsize=6.3)
ax.set_ylabel("CA1 130\u2013250 Hz, \u00d7 its own baseline", fontsize=6.3)
ax.tick_params(labelsize=5.6)
ax.legend(fontsize=5.6, frameon=False, ncol=2, loc="upper left", handletextpad=0.25, columnspacing=0.8)

# ---- b: within-recording outlier
ax2 = F.axes_in(fig, 4.46, y, 1.55, 2.35)
labs = sorted(E.lab.unique(), key=lambda l: -E[E.lab == l].z.max())
for i, lab in enumerate(labs):
    q = E[E.lab == lab]
    ax2.scatter(np.full(len(q), i) + np.random.RandomState(0).uniform(-0.16, 0.16, len(q)), q.z,
                s=5, color=MCOL[lab], alpha=0.45, lw=0, rasterized=True)
    ax2.scatter([i], [q.z.max()], s=22, color=MCOL[lab], edgecolor="white", lw=0.4, zorder=5)
ax2.axhline(Z_BAR, color=F.C_POS, lw=0.9, ls="--")
ax2.text(len(labs) - 0.4, Z_BAR + 0.3, "z = %g" % Z_BAR, fontsize=5.6, color=F.C_POS, ha="right")
ax2.set_xticks(range(len(labs)))
ax2.set_xticklabels(labs, fontsize=5.6, rotation=90)
ax2.set_ylabel("layer contrast, z within its own recording", fontsize=6.3)
ax2.tick_params(labelsize=5.6)
ax2.set_title("each recording judged against itself", fontsize=6.4, loc="left", color=F.SOFT)
F.letter(fig, 4.08, y - 0.34, "b", "")
y += 2.35 + 0.56

# ---- c: the battery
F.letter(fig, 0.4, y, "c", "What goes with CA1 involvement \u2014 and what the control does to the hunch")
y += 0.34
ax3 = F.axes_in(fig, 1.95, y, 2.35, 2.45)
order = B_lay.sort_values("median_rho").predictor.tolist()
yy = np.arange(len(order))
for i, p in enumerate(order):
    a_ = float(B_raw[B_raw.predictor == p].median_rho.iloc[0])
    b_ = float(B_lay[B_lay.predictor == p].median_rho.iloc[0])
    ax3.plot([a_, b_], [i, i], color="#c3c8d0", lw=0.8, zorder=2)
    ax3.scatter([a_], [i], s=20, color="#9aa1ad", zorder=4)
    hunch = (p == "dg_sink_rel")
    ax3.scatter([b_], [i], s=30 if hunch else 20, color=F.C_POS if hunch else F.INK, zorder=5)
ax3.axvline(0, color="#8d93a0", lw=0.7)
ax3.set_yticks(yy)
ax3.set_yticklabels([dict((p, w) for p, w, _h in PRED)[p] for p in order], fontsize=5.8)
for tk, p in zip(ax3.get_yticklabels(), order):
    if p == "dg_sink_rel":
        tk.set_color(F.C_POS)
        tk.set_weight("bold")
ax3.set_xlabel("median Spearman rho within recordings", fontsize=6.3)
ax3.tick_params(labelsize=5.6)
ax3.text(0.0, 1.03, "gray = against the RAW CA1 burst      black = against the LAYER CONTRAST",
         transform=ax3.transAxes, fontsize=5.6, color=F.SOFT, va="bottom")

# ---- d: the three
xs = [4.92, 6.22]
z = np.load(os.path.join(READS, "m34.npz"), allow_pickle=True)
nums = list(z["nums"])
xs_a = axis_of(LAYERS["m34"]["labels"])
xcon = np.array([xs_a.get(int(n), np.nan) for n in nums], float)
bad = [nums.index(int(b)) for b in z["bad"] if int(b) in nums]
Vb = fill_bad(z["band"], bad)
Cb = csd(Vb)
fs = float(z["fs"])
t = (np.arange(Vb.shape[2]) - Vb.shape[2] // 2) / fs * 1000.0
m = np.abs(t) <= 40
good = np.flatnonzero(np.isfinite(xcon))[np.argsort(xcon[np.isfinite(xcon)])]
vmax = float(np.nanmax([np.nanmax(np.abs(Cb[int(r.i)][:, m])) for _, r in HIT.iterrows()]))
for k, (_, r) in enumerate(HIT.iterrows()):
    if k >= 2:
        break
    a4 = F.axes_in(fig, xs[k], y, 1.22, 2.45)
    a4.imshow(Cb[int(r.i)][good][:, m], aspect="auto", cmap="RdBu_r", vmin=-vmax, vmax=vmax, origin="upper",
              extent=[-40, 40, xcon[good].max(), xcon[good].min()], interpolation="nearest", rasterized=True)
    a4.set_ylim(10.5, -0.5)
    for p, _ in REG:
        a4.axhline(p, color="#dfe2e8", lw=0.3, zorder=3)
    a4.axhline(3.5, color="#b9bfca", lw=0.8, zorder=3)
    a4.set_yticks([p for p, _ in REG])
    a4.set_yticklabels([n for _, n in REG] if k == 0 else [""] * len(REG), fontsize=5.0)
    a4.axvline(0, color="#44484f", lw=0.5, alpha=0.8)
    a4.set_xticks([-40, 0, 40])
    a4.tick_params(labelsize=5.0)
    a4.set_xlabel("ms", fontsize=6.0)
    a4.set_title("%s %.0f s" % (r.kind, r.t_s), fontsize=6.4, color=F.C_PDS, loc="left")
fig.text((xs[0]) / W, 1 - (y - 0.30) / H, "d   the two that punch", fontsize=7.4, weight="bold",
         color=F.INK, va="bottom")
y += 2.45 + 0.40

F.put(fig, 0.5, y,
      "THE SCAN. All 971 events of the eight read recordings \u2014 every IED, every borderline transient, 80 "
      "dentate spikes each. %d events punch CA1, both from m34, both borderline transients, at z %.1f and %.1f "
      "within m34's own distribution. No other recording has anything above z %.1f, and the top events "
      "elsewhere sit at a layer contrast of 1.1 to 1.7, meaning their fast activity is no more enhanced in CA1 "
      "than in the dentate \u2014 bleed-through, not a CA1 event. So there is nothing to pool: the positives "
      "are two events in one mouse, and any \u201cpredictor\u201d fitted to them would be a predictor of being "
      "m34.\n\n"
      "THE HUNCH, BOTH WAYS. Against the RAW CA1 burst the hunch is strongly right: a relatively larger dentate "
      "sink goes with a bigger CA1 burst, rho %+.2f, the same sign in all 8 recordings. Against the LAYER "
      "CONTRAST it reverses to rho %+.2f, same sign in 7 of 8. Both cannot describe the same thing. A big "
      "dentate event lifts the high-frequency signal on every contact it reaches, CA1 included, so the raw "
      "measure partly counts the size of the dentate event \u2014 and the hunch is what that contamination "
      "looks like. Divide it out and a bigger dentate event goes with LESS CA1-specific activity.\n\n"
      "WHAT DOES GO WITH IT. The slow CA1 dipole: the radiatum sink (rho %+.2f, same sign in 8 of 8) and the "
      "pyramidale source (%+.2f, 7 of 8) \u2014 that is the sharp wave the ripple rides on, measured at "
      "5\u2013100 Hz and so independent of the 130\u2013250 Hz outcome. The perforant-path sink in l-m follows "
      "weakly (%+.2f, 8 of 8). Against it: fast power in the dentate band (%+.2f) and amplitude (%+.2f), the "
      "same contamination seen from the other side. Exploratory, raw P, Spearman within each recording and "
      "Stouffer over the eight."
      % (len(HIT), HIT.z.max(), HIT.z.min(),
         float(E[E.lab != "m34"].groupby("lab").z.max().max()),
         float(B_raw[B_raw.predictor == "dg_sink_rel"].median_rho.iloc[0]),
         float(B_lay[B_lay.predictor == "dg_sink_rel"].median_rho.iloc[0]),
         float(B_lay[B_lay.predictor == "rad_sink"].median_rho.iloc[0]),
         float(B_lay[B_lay.predictor == "pyr_source"].median_rho.iloc[0]),
         float(B_lay[B_lay.predictor == "slm_sink"].median_rho.iloc[0]),
         float(B_lay[B_lay.predictor == "hf"].median_rho.iloc[0]),
         float(B_lay[B_lay.predictor == "amp"].median_rho.iloc[0])),
      7.5, size=6.5, color=F.SOFT, line=1.30)

F.FOOTER = ("CA1 punch scan \u00b7 971 events, 8 recordings \u00b7 exploratory, P values uncorrected "
            "\u00b7 2026-12-18")
fig.text(0.5 / W, 1 - (H - 0.28) / H, F.FOOTER, fontsize=6.5, color=F.FAINT, ha="left", va="bottom")
F.finish(fig)
fig.savefig(os.path.join(OUT, "CA1_punch.png"), dpi=300)
fig.savefig(os.path.join(OUT, "CA1_punch.pdf"), dpi=600)
plt.close(fig)
print("\nwrote", os.path.join(OUT, "CA1_punch.pdf"))
