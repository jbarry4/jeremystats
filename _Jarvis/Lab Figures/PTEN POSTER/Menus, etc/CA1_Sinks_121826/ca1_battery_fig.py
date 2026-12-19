"""CA1 BATTERY, the page (12-18). IED+ only: reached CA1 against did not.

  python ca1_battery_fig.py  -> Menus, etc/CA1_Sinks_121826/{CA1_battery.pdf,.png}

Self-contained: recomputes from data/ca1_sinks.csv exactly as ca1_battery.py does. No Jarvis import.
"""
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
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\CA1_Sinks_121826"
IEDP = ["m13", "m28", "m5", "m34", "m3"]
MCOL = {"m13": "#1f6f8b", "m28": "#b5651d", "m5": "#2a8c82", "m34": "#7a4fa3", "m3": "#a8326e"}
KCOL = {"DS": F.C_DS, "BT": F.C_PDS, "IED": F.C_IED}
BAR = 0.20

E = pd.read_csv(os.path.join(DATA, "ca1_sinks.csv"))
E = E[E.lab.isin(IEDP)].reset_index(drop=True)
E["ca1_rel"] = E[["band_so_pyr", "band_rad"]].max(axis=1)
E["ca1_abs"] = E.ca1_rel * E.band_big
dsmed = E[E.kind == "DS"].groupby("lab").band_dg_sink.median()
E["ds_scale"] = E.lab.map(dsmed)
E["ca1_scaled"] = E.ca1_abs / E.ds_scale
E["dg_rel"] = E.band_dg_sink / E.ds_scale
E["reached_rel"] = E.ca1_rel >= BAR
E["reached"] = E.ca1_scaled >= BAR
E["kind_n"] = E.kind.map({"DS": 0, "BT": 1, "IED": 2})
PRED = [("dg_rel", "dentate sink / recording's median DS"), ("band_dg_sink", "dentate sink, raw"),
        ("amp", "largest amplitude"), ("hf", "fast power 240\u2013420 Hz"), ("hw", "half-width"),
        ("band_slm", "l-m sink (perforant path)"), ("band_so_pyr_t", "when the CA1 sink happens"),
        ("t_s", "time in the session"), ("kind_n", "class  DS \u2192 BT \u2192 IED")]


def auc(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if len(a) < 3 or len(b) < 3:
        return np.nan, np.nan
    u = st.mannwhitneyu(a, b, alternative="two-sided")
    return float(u.statistic / (len(a) * len(b))), float(u.pvalue)


rows = []
for col, what in PRED:
    r = {"predictor": col, "what": what}
    for oc, tag in (("reached", "fair"), ("reached_rel", "rel")):
        A, P = auc(E[E[oc]][col], E[~E[oc]][col])
        per = []
        for _lab, q in E.groupby("lab"):
            a_, b_ = q[q[oc]][col], q[~q[oc]][col]
            if min(a_.notna().sum(), b_.notna().sum()) >= 3:
                per.append(auc(a_, b_)[0])
        r["%s_pooled" % tag] = A
        r["%s_p" % tag] = P
        r["%s_within" % tag] = float(np.median(per)) if per else np.nan
        r["%s_n" % tag] = len(per)
    rows.append(r)
B = pd.DataFrame(rows)

W, H = 8.5, 10.3
fig = plt.figure(figsize=(W, H))
F.put(fig, 0.5, 0.42, "WHAT DIFFERS WHEN CURRENT REACHES CA1 \u00b7 THE FIVE IED+ RECORDINGS", 7.5, size=7,
      color=F.C_POS, weight="bold")
th = F.put(fig, 0.5, 0.62,
           "The hypothesis holds inside m28 and m34, is absent in m3 and m13, and the pooled number runs the "
           "other way.", 7.5, size=12.5, weight="bold")
y = 0.62 + th + 0.52

# ---- a: the hypothesis, recording by recording
F.letter(fig, 0.4, y, "a", "The hypothesis: dentate sink of the events that reached CA1 against those that did not")
y += 0.34
ax = F.axes_in(fig, 0.90, y, 3.30, 2.05)
rng = np.random.RandomState(1)
for i, lab in enumerate([l for l in IEDP if l in set(E.lab)]):
    q = E[E.lab == lab]
    for j, got in enumerate((False, True)):
        v = q[q.reached == got].dg_rel.dropna()
        if not len(v):
            continue
        x = i + (j - 0.5) * 0.42
        ax.scatter(x + rng.uniform(-0.09, 0.09, len(v)), v, s=5,
                   color=MCOL[lab], alpha=0.30 if not got else 0.85, lw=0, rasterized=True)
        ax.plot([x - 0.16, x + 0.16], [v.median()] * 2, color=F.INK, lw=1.3, zorder=5)
        ax.text(x, 4.5, "%d" % len(v), fontsize=4.8, ha="center", color=F.FAINT)
    a_, b_ = q[q.reached].dg_rel, q[~q.reached].dg_rel
    if min(len(a_), len(b_)) >= 3:
        A, P = auc(a_, b_)
        ax.text(i, 4.95, "AUC %.2f\n%s" % (A, F.pstr(P)), fontsize=5.2, ha="center",
                color=F.C_POS if P < 0.05 else F.SOFT, va="bottom")
    else:
        ax.text(i, 4.95, "none\nreached", fontsize=5.2, ha="center", color=F.SOFT, va="bottom")
ax.set_xticks(range(len([l for l in IEDP if l in set(E.lab)])))
ax.set_xticklabels([l for l in IEDP if l in set(E.lab)], fontsize=6.2)
ax.set_ylim(0, 5.8)
ax.set_ylabel("dentate sink \u00f7 this recording's median DS", fontsize=6.3)
ax.tick_params(labelsize=5.6)
ax.text(0.0, 1.10, "pale = did not reach CA1   solid = reached   \u00b7   n above each", transform=ax.transAxes,
        fontsize=5.4, color=F.SOFT, va="bottom")

ax2 = F.axes_in(fig, 4.80, y, 1.45, 2.05)
tab = E.pivot_table(index="lab", columns="kind", values="reached", aggfunc="mean").mul(100)
tab = tab.reindex([l for l in IEDP if l in tab.index])
for j, kk in enumerate(("DS", "BT", "IED")):
    ax2.barh(np.arange(len(tab)) + (j - 1) * 0.26, tab[kk].to_numpy(), 0.24, color=KCOL[kk], lw=0, label=kk)
ax2.set_yticks(range(len(tab)))
ax2.set_yticklabels(tab.index, fontsize=6.0)
ax2.invert_yaxis()
ax2.set_xlabel("% reaching CA1", fontsize=6.3)
ax2.tick_params(labelsize=5.6)
ax2.legend(fontsize=5.8, frameon=False, loc="lower right", handletextpad=0.3)
y += 2.05 + 0.56

# ---- b: the battery
F.letter(fig, 0.4, y, "b", "The battery: pooled over all events against within each recording")
y += 0.34
ax3 = F.axes_in(fig, 2.35, y, 2.45, 2.30)
order = B.sort_values("fair_within").predictor.tolist()
for i, p in enumerate(order):
    r = B[B.predictor == p].iloc[0]
    ax3.plot([r.fair_pooled, r.fair_within], [i, i], color="#c3c8d0", lw=0.9, zorder=2)
    ax3.scatter([r.fair_pooled], [i], s=20, color="#9aa1ad", zorder=4)
    hy = (p == "dg_rel")
    ax3.scatter([r.fair_within], [i], s=32 if hy else 20, color=F.C_POS if hy else F.INK, zorder=5)
ax3.axvline(0.5, color="#8d93a0", lw=0.8)
ax3.set_yticks(range(len(order)))
ax3.set_yticklabels([B[B.predictor == p].what.iloc[0] for p in order], fontsize=5.8)
for tk, p in zip(ax3.get_yticklabels(), order):
    if p == "dg_rel":
        tk.set_color(F.C_POS)
        tk.set_weight("bold")
ax3.set_xlabel("AUC  (0.5 = no difference)", fontsize=6.3)
ax3.set_xlim(0.15, 0.85)
ax3.tick_params(labelsize=5.6)
ax3.text(0.0, 1.03, "gray = all events pooled    black = median within recording", transform=ax3.transAxes,
         fontsize=5.5, color=F.SOFT, va="bottom")

ax4 = F.axes_in(fig, 5.40, y, 1.75, 2.30)
for i, p in enumerate(order):
    r = B[B.predictor == p].iloc[0]
    ax4.plot([r.rel_pooled, r.fair_pooled], [i, i], color="#e2b7cb", lw=0.9, zorder=2)
    ax4.scatter([r.rel_pooled], [i], s=20, color="#b03a6e", zorder=4)
    ax4.scatter([r.fair_pooled], [i], s=20, color="#9aa1ad", zorder=5)
ax4.axvline(0.5, color="#8d93a0", lw=0.8)
ax4.set_yticks(range(len(order)))
ax4.set_yticklabels([""] * len(order))
ax4.set_xlabel("AUC, pooled", fontsize=6.3)
ax4.set_xlim(0.15, 0.85)
ax4.tick_params(labelsize=5.6)
ax4.text(0.0, 1.03, "pink = CA1 scaled by the EVENT\n(the predictor is in the denominator)",
         transform=ax4.transAxes, fontsize=5.5, color="#b03a6e", va="bottom")
y += 2.30 + 0.42

hyp_f = B[B.predictor == "dg_rel"].iloc[0]
raw_f = B[B.predictor == "band_dg_sink"].iloc[0]
F.put(fig, 0.5, y,
      "THE SET. The five IED+ recordings, %d events. Controls are out, m26 with them, and m1 and m6 were "
      "already out.\n\n"
      "THE TRAP, FIRST. \u201cReached CA1\u201d was CA1 sink divided by the EVENT'S own largest current \u2014 "
      "which for a dentate event is the dentate sink. On that scaling the hypothesis comes out backwards and "
      "hugely significant (AUC %.2f, %s): a bigger dentate sink shrinks the ratio whatever CA1 does. Scaling "
      "CA1 by a per-recording constant instead \u2014 that recording's median dentate-spike sink \u2014 takes "
      "the predictor out of the outcome, and the same comparison becomes AUC %.2f (%s). Panel b's pink points "
      "are the contaminated version of every predictor; several of them flip.\n\n"
      "THE HYPOTHESIS, HONESTLY. Within a recording it holds where it can be tested: m28 AUC %.2f (%s) and m34 "
      "AUC %.2f (%s), both in the predicted direction. It is absent in m3 (%.2f, %s) \u2014 the recording "
      "where nearly half of all events reach CA1 \u2014 and in m13 (%.2f, n = 3 reached). m5 cannot be tested: "
      "none of its %d events reaches CA1 at any bar, and m5 has the largest dentate sinks of the five. So "
      "bigger dentate sink goes with reaching CA1 INSIDE a recording, and does not explain which recordings "
      "reach CA1 at all \u2014 pooled across the five, raw dentate sink runs the other way (AUC %.2f, %s), "
      "which is that between-recording structure, not biology.\n\n"
      "WHAT ELSE DIFFERS, within recordings (median AUC over the recordings that can be tested): largest "
      "amplitude %.2f, fast power %.2f, when the CA1 sink happens %.2f, dentate sink %.2f, class %.2f, "
      "half-width %.2f, perforant-path drive %.2f. They are all weak, all correlated with each other, and "
      "none survives a sign test over four recordings (the best is 3 of 4, P 0.63). The honest reading is that "
      "within a recording the bigger, faster events are the ones that reach CA1, with no single measure "
      "standing out.\n\n"
      "GENEROUS STATS, SAID OUT LOUD. Raw P, no correction, and the pooled test treats %d events as "
      "independent when they come from five mice \u2014 that is the most generous version of the question and "
      "it is why its P values are tiny. The within-recording numbers beside them are the honest ones. What is "
      "not done is taking the smallest of several tests."
      % (len(E), hyp_f.rel_pooled, F.pstr(hyp_f.rel_p), hyp_f.fair_pooled, F.pstr(hyp_f.fair_p),
         auc(E[(E.lab == "m28") & E.reached].dg_rel, E[(E.lab == "m28") & ~E.reached].dg_rel)[0],
         F.pstr(auc(E[(E.lab == "m28") & E.reached].dg_rel, E[(E.lab == "m28") & ~E.reached].dg_rel)[1]),
         auc(E[(E.lab == "m34") & E.reached].dg_rel, E[(E.lab == "m34") & ~E.reached].dg_rel)[0],
         F.pstr(auc(E[(E.lab == "m34") & E.reached].dg_rel, E[(E.lab == "m34") & ~E.reached].dg_rel)[1]),
         auc(E[(E.lab == "m3") & E.reached].dg_rel, E[(E.lab == "m3") & ~E.reached].dg_rel)[0],
         F.pstr(auc(E[(E.lab == "m3") & E.reached].dg_rel, E[(E.lab == "m3") & ~E.reached].dg_rel)[1]),
         auc(E[(E.lab == "m13") & E.reached].dg_rel, E[(E.lab == "m13") & ~E.reached].dg_rel)[0],
         int((E.lab == "m5").sum()), raw_f.fair_pooled, F.pstr(raw_f.fair_p),
         float(B[B.predictor == "amp"].fair_within.iloc[0]),
         float(B[B.predictor == "hf"].fair_within.iloc[0]),
         float(B[B.predictor == "band_so_pyr_t"].fair_within.iloc[0]),
         float(B[B.predictor == "band_dg_sink"].fair_within.iloc[0]),
         float(B[B.predictor == "kind_n"].fair_within.iloc[0]),
         float(B[B.predictor == "hw"].fair_within.iloc[0]),
         float(B[B.predictor == "band_slm"].fair_within.iloc[0]), len(E)),
      7.5, size=6.4, color=F.SOFT, line=1.29)
F.FOOTER = ("CA1 battery \u00b7 %d events, 5 IED+ recordings \u00b7 exploratory, raw P, no correction "
            "\u00b7 2026-12-18" % len(E))
fig.text(0.5 / W, 1 - (H - 0.26) / H, F.FOOTER, fontsize=6.5, color=F.FAINT, ha="left", va="bottom")
F.finish(fig)
fig.savefig(os.path.join(OUT, "CA1_battery.png"), dpi=300)
fig.savefig(os.path.join(OUT, "CA1_battery.pdf"), dpi=600)
plt.close(fig)
print("wrote", os.path.join(OUT, "CA1_battery.pdf"))
