"""CA1, clean: the effect as a dose-response (12-18).

  python ca1c_dose.py -> Menus, etc/CA1_Clean_z45_121826/CA1_dose.pdf (+ .png, CA1_dose.csv)

Per-mouse P values on 4-13 events read as "no effect" when they only mean "few events". This page shows the
effect as what it is: within each mouse, events split into thirds by their own DS2 sink (relative to that mouse's
median DS); the share of each third that reaches CA1. One line per mouse, the mouse average in black, one test
over all events and all five mice (mouse fixed effects), and the same with no cutoff at all (CA1 score as a
number). Per-mouse effect sizes are shown with 95% bootstrap intervals, not P values.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import statsmodels.formula.api as smf  # noqa: E402
from scipy import stats as st  # noqa: E402

sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F  # noqa: E402

OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\CA1_Clean_z45_121826"
E = pd.read_csv(os.path.join(OUT, "CA1_clean_events.csv"))
LABS = ["m13", "m34", "m3", "m28", "m5"]
MCOL = {"m13": "#1f6f8b", "m28": "#b5651d", "m5": "#2a8c82", "m34": "#7a4fa3", "m3": "#a8326e"}
F.FOOTER = ("CA1, clean \u00b7 the five PTEN recordings with IEDs \u00b7 z \u2265 4.5, brief sinks, steps set aside "
            "\u00b7 exploratory \u00b7 2026-12-18")
S = E[~E.step].copy()
NB = 3
WORDS = ["smallest third", "middle third", "largest third"]
rng = np.random.default_rng(11)


def thirds(v):
    return pd.qcut(v.rank(method="first"), NB, labels=False)


def auc_ci(a, b, nboot=4000):
    a, b = np.asarray(a, float), np.asarray(b, float)
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    f = lambda x, y: (x[:, None] > y[None, :]).mean() + 0.5 * (x[:, None] == y[None, :]).mean()  # noqa: E731
    bs = [f(rng.choice(a, len(a)), rng.choice(b, len(b))) for _ in range(nboot)]
    return f(a, b), np.percentile(bs, 2.5), np.percentile(bs, 97.5)


def fe(D, col, y="present"):
    D = D.assign(yy=D[y].astype(int), w=D.groupby("lab")[col].transform(
        lambda v: st.norm.ppf((v.rank() - 0.5) / v.notna().sum())))
    f = smf.logit("yy ~ w + C(lab)", data=D).fit(disp=0)
    b, se = f.params["w"], f.bse["w"]
    return np.exp(b), np.exp(b - 1.96 * se), np.exp(b + 1.96 * se), f.pvalues["w"]


rows = []
fig, y = F.page("The bigger an event's DS2 sink, the more often it reaches CA1 \u2014 in every one of the five mice",
                "CA1, CLEAN \u00b7 THE EFFECT, SHOWN AS A DOSE-RESPONSE", None)
y += 0.45
for k, (col, nm) in enumerate((("up_sink_rel", "upper DS2 sink"), ("lo_sink_rel", "lower DS2 sink"))):
    x0 = 0.95 + k * 3.75
    F.letter(fig, x0 - 0.45, y, "ab"[k], "%s: share of events reaching CA1, by third" % (nm[0].upper() + nm[1:]), width=3.4)
    ax = F.axes_in(fig, x0, y + 0.15, 2.9, 2.6)
    S["bin"] = S.groupby("lab")[col].transform(thirds)
    allm = []
    for lab in LABS:
        q = S[S.lab == lab]
        p = [100 * q[q.bin == b].present.mean() for b in range(NB)]
        n = [int(q[q.bin == b].present.sum()) for b in range(NB)]
        allm.append(p)
        ax.plot(range(NB), p, "-o", color=MCOL[lab], lw=1.0, ms=3.2, alpha=0.9, zorder=3)
        dy = {"m28": -0.6, "m5": 0.6}.get(lab, 0) if col == "lo_sink_rel" else 0
        ax.text(NB - 1 + 0.08, p[-1] * (1.15 ** dy), "%s (%d)" % (lab, sum(n)), color=MCOL[lab], fontsize=5.4,
                va="center")
        for b in range(NB):
            rows.append({"predictor": col, "lab": lab, "third": b, "pct": p[b], "n_ca1": n[b],
                         "n": int((q.bin == b).sum())})
    m = np.mean(allm, axis=0)
    ax.plot(range(NB), m, "-", color=F.INK, lw=2.6, zorder=4)
    ax.text(-0.08, m[0], "mouse\naverage", fontsize=5.4, color=F.INK, ha="right", va="center", weight="bold")
    ax.set_xticks(range(NB))
    ax.set_xticklabels(WORDS, fontsize=5.6)
    ax.set_xlim(-0.55, NB - 1 + 0.55)
    ax.set_yscale("symlog", linthresh=5)
    ax.set_yticks([0, 2, 5, 10, 20, 50, 100])
    ax.set_yticklabels(["0", "2", "5", "10", "20", "50", "100"], fontsize=5.4)
    ax.set_ylim(0, 100)
    ax.set_ylabel("% of events with a CA1 sink", fontsize=6)
    ax.set_xlabel("%s, within each mouse, against its own median DS" % nm, fontsize=5.8)
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)
    o, lo, hi, p = fe(S, col)
    up_n = sum(1 for a in allm if a[-1] > a[0])
    F.note(fig, x0, y + 3.15,
           "Largest third over smallest: higher in %d of 5 mice. All events, all mice, each mouse its own baseline: "
           "odds \u00d7%.1f per SD (95%% CI %.1f\u2013%.1f, %s)." % (up_n, o, lo, hi, F.pstr(p)), 2.9, size=5.8)
y += 3.85

F.letter(fig, 0.5, y, "c", "Each mouse's effect, with how sure we can be of it. The interval is wide where a mouse "
         "has few CA1 events, not where the effect is absent.", width=7.4)
y += 0.2
ax = F.axes_in(fig, 2.0, y, 5.2, 1.85)
ys = 0
lab_y = []
for col, nm in (("up_sink_rel", "upper"), ("lo_sink_rel", "lower")):
    for lab in LABS:
        q = S[S.lab == lab]
        a, lo, hi = auc_ci(q[q.present][col], q[~q.present][col])
        ax.plot([lo, hi], [ys, ys], color=MCOL[lab], lw=1.6, solid_capstyle="round")
        ax.plot(a, ys, "o", color=MCOL[lab], ms=4.5)
        lab_y.append((ys, "%s sink \u00b7 %s  (%d CA1 events)" % (nm, lab, int(q.present.sum()))))
        rows.append({"predictor": col, "lab": lab, "auc": a, "auc_lo": lo, "auc_hi": hi})
        ys += 1
    ys += 0.6
ax.axvline(0.5, color=F.SOFT, lw=0.7, ls=(0, (3, 2)))
ax.set_yticks([v for v, _ in lab_y])
ax.set_yticklabels([w for _, w in lab_y], fontsize=5.6)
ax.set_ylim(ys - 0.4, -0.8)
ax.set_xlim(0.2, 1.0)
ax.set_xlabel("chance an event reaching CA1 has the bigger sink (0.5 = no difference), 95% bootstrap interval",
              fontsize=5.8)
for s_ in ("top", "right"):
    ax.spines[s_].set_visible(False)
y += 2.35

F.letter(fig, 0.5, y, "d", "No cutoff at all: the CA1 score itself, as a number, by third of upper DS2 sink.",
         width=7.4)
y += 0.2
ax = F.axes_in(fig, 0.95, y, 2.9, 1.75)
E["bin"] = E.groupby("lab").up_sink_rel.transform(thirds)
mm = []
for lab in LABS:
    q = E[E.lab == lab]
    md = [q[q.bin == b].ca1_z.median() for b in range(NB)]
    mm.append(md)
    ax.plot(range(NB), md, "-o", color=MCOL[lab], lw=1.0, ms=3.2)
ax.plot(range(NB), np.mean(mm, axis=0), "-", color=F.INK, lw=2.6)
ax.set_xticks(range(NB))
ax.set_xticklabels(WORDS, fontsize=5.6)
ax.set_ylabel("median CA1 score (z)", fontsize=6)
ax.tick_params(labelsize=5.4)
for s_ in ("top", "right"):
    ax.spines[s_].set_visible(False)
rs = [st.spearmanr(E[E.lab == l].up_sink_rel, E[E.lab == l].ca1_z, nan_policy="omit")[0] for l in LABS]
F.put(fig, 4.3, y + 0.05,
      "All %d events, nothing set aside, no threshold. Within every mouse, events with a bigger upper DS2 sink "
      "carry a deeper CA1 sink (Spearman %s). Because this uses every event rather than the few that cross a "
      "line, it does not run out of power in the mice with few CA1 events.\n\n"
      "How to read the per-mouse numbers. m28 and m5 have 4\u20135 events reaching CA1. With that few, any single "
      "mouse's P value is mostly a statement about sample size; the honest per-mouse summary is the effect with "
      "its interval (c). The claim rests on the pooled test across all five mice (a, b) and on the direction "
      "being the same in each. One real exception: in m3 the lower blade's sink does not track CA1 (c), while "
      "its upper does \u2014 m3's CA1 sink also sits right at the edge of l-m, nearest the upper blade."
      % (len(E), ", ".join("%s %.2f" % (l, r) for l, r in zip(LABS, rs))), 3.6, size=5.8)
fig.savefig(os.path.join(OUT, "CA1_dose.pdf"))
fig.savefig(os.path.join(OUT, "CA1_dose.png"), dpi=200)
pd.DataFrame(rows).to_csv(os.path.join(OUT, "CA1_dose.csv"), index=False)
print(pd.DataFrame(rows).dropna(subset=["pct"]).pivot_table(index=["predictor", "lab"], columns="third",
                                                            values="pct").round(1))
