"""CA1 BATTERY (12-18). IED+ recordings only: what differs between events that reached CA1 and events that did not.

  python ca1_battery.py  -> Menus, etc/CA1_Sinks_121826/{CA1_battery.pdf,.png,CA1_battery.csv}

THE SET. The five IED+ recordings: m13, m28, m5, m34, m3. Controls are out (m26 with them), and m1 and m6 were
already out.

THE HYPOTHESIS: a larger dentate sink means CA1 gets punched.

AND THE TRAP IN TESTING IT. "Reached CA1" has been CA1 sink divided by THE EVENT'S OWN LARGEST CURRENT, and for
a dentate event that largest current IS the dentate sink. So the outcome has the predictor in its denominator:
a bigger dentate sink shrinks the ratio whatever CA1 does, and the hypothesis would be tested against a measure
built to oppose it. The same trap already turned up once in this work, where raw CA1 ripple power correlated
+0.42 with dentate size and reversed to -0.17 once the contamination was divided out.

So CA1 current is scaled two ways and both are reported:

  RELATIVE   CA1 sink / this event's own largest current          (predictor sits in the denominator)
  SCALED     CA1 sink / this RECORDING's median dentate-spike     (a per-recording constant, so the event's own
             dentate sink                                          dentate sink is nowhere in the outcome)

SCALED is the fair test of the hypothesis. RELATIVE is kept because it is what the earlier pages used.

GENEROUS STATS, SAID OUT LOUD. Raw P, no correction for multiple comparisons, and every predictor is tested on
all events pooled -- hundreds of them, which is the most powerful version of the question. That pooled test
treats events as independent when they come from five mice, so it is generous on purpose. Beside it sits the
within-recording test (each mouse's own effect, combined over the five), which is the honest one. Where the two
disagree the difference is between-mouse structure, and both numbers are printed so the disagreement is visible
rather than chosen. What is NOT done is taking the smallest of several tests -- that is what made the poster's
panel J unreliable.

Reads data/ca1_sinks.csv (ca1_sinks.py). No Jarvis import.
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
BAR_REL, BAR_SCALED = 0.20, 0.20

E = pd.read_csv(os.path.join(DATA, "ca1_sinks.csv"))
E = E[E.lab.isin(IEDP)].reset_index(drop=True)
print("IED+ only: %d events over %d recordings %s" % (len(E), E.lab.nunique(), sorted(E.lab.unique())))

# ---- the two scalings
E["ca1_rel"] = E[["band_so_pyr", "band_rad"]].max(axis=1)              # of the event's own largest
E["ca1_abs"] = E.ca1_rel * E.band_big                                   # back to CSD units
dsmed = E[E.kind == "DS"].groupby("lab").band_dg_sink.median()
E["ds_scale"] = E.lab.map(dsmed)
E["ca1_scaled"] = E.ca1_abs / E.ds_scale                                # of this RECORDING's median DS sink
E["dg_rel"] = E.band_dg_sink / E.ds_scale                               # the hypothesis, same scale
E["reached_rel"] = E.ca1_rel >= BAR_REL
E["reached"] = E.ca1_scaled >= BAR_SCALED
print("reached CA1 -- relative scaling %d of %d (%.0f%%) | per-recording scaling %d of %d (%.0f%%)"
      % (E.reached_rel.sum(), len(E), 100 * E.reached_rel.mean(),
         E.reached.sum(), len(E), 100 * E.reached.mean()))
print(pd.crosstab([E.lab, E.kind], E.reached).to_string())

# ---- the battery
PRED = [("dg_rel", "dentate sink / this recording's median DS  \u2190 THE HYPOTHESIS"),
        ("band_dg_sink", "dentate sink, raw"),
        ("amp", "largest amplitude (Root Canal)"),
        ("hf", "fast power 240\u2013420 Hz"),
        ("hw", "half-width"),
        ("band_slm", "l-m sink (perforant path drive)"),
        ("band_so_pyr_t", "when the CA1 sink happens (ms)"),
        ("t_s", "time in the session"),
        ("kind_n", "class  DS \u2192 BT \u2192 IED")]
E["kind_n"] = E.kind.map({"DS": 0, "BT": 1, "IED": 2})


def auc(a, b):
    """P(a random 'reached' event scores higher than a random 'did not'). 0.5 = nothing."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if len(a) < 3 or len(b) < 3:
        return np.nan, np.nan
    u = st.mannwhitneyu(a, b, alternative="two-sided")
    return float(u.statistic / (len(a) * len(b))), float(u.pvalue)


rows = []
for col, what in PRED:
    for outcome in ("reached", "reached_rel"):
        a = E[E[outcome]][col]
        b = E[~E[outcome]][col]
        A, P = auc(a, b)
        # within recording: each mouse's own AUC, then a sign test over the five
        per = []
        for lab, q in E.groupby("lab"):
            x, y = q[q[outcome]][col], q[~q[outcome]][col]
            if min(len(x.dropna()), len(y.dropna())) >= 3:
                per.append(auc(x, y)[0])
        pos = sum(1 for v in per if v > 0.5)
        sign_p = (float(st.binomtest(max(pos, len(per) - pos), len(per), 0.5).pvalue * 1.0)
                  if len(per) >= 3 else np.nan)
        rows.append({"outcome": outcome, "predictor": col, "what": what,
                     "pooled_auc": A, "pooled_p": P, "n_reached": int(E[outcome].sum()),
                     "n_recordings_testable": len(per),
                     "within_auc_median": float(np.median(per)) if per else np.nan,
                     "within_agree": "%d/%d" % (max(pos, len(per) - pos), len(per)) if per else "",
                     "within_sign_p": sign_p})
B = pd.DataFrame(rows)
B.to_csv(os.path.join(OUT, "CA1_battery.csv"), index=False)

for outcome, nm in (("reached", "PER-RECORDING SCALING (the fair test of the hypothesis)"),
                    ("reached_rel", "RELATIVE SCALING (predictor is in the outcome's denominator)")):
    print("\n=== %s ===" % nm)
    q = B[B.outcome == outcome].sort_values("pooled_auc", key=lambda v: -abs(v - 0.5))
    print("%-34s %8s %10s   %8s %8s %8s" % ("predictor", "AUC", "P (pooled)", "within", "agree", "sign P"))
    for _, r in q.iterrows():
        print("%-34s %8.3f %10.2g   %8.3f %8s %8.3g"
              % (r.what[:34], r.pooled_auc, r.pooled_p, r.within_auc_median, r.within_agree,
                 r.within_sign_p))

print("\nTHE HYPOTHESIS, both ways, in plain numbers:")
for outcome, nm in (("reached", "per-recording scaling"), ("reached_rel", "relative scaling")):
    a = E[E[outcome]].dg_rel
    b = E[~E[outcome]].dg_rel
    print("  %-22s reached median %.2f (n %d) | did not %.2f (n %d) | AUC %.3f"
          % (nm, a.median(), len(a), b.median(), len(b), auc(a, b)[0]))
print("\nand within each recording (per-recording scaling):")
for lab, q in E.groupby("lab"):
    a, b = q[q.reached].dg_rel, q[~q.reached].dg_rel
    if min(len(a), len(b)) >= 3:
        print("  %-4s reached %.2f (n %3d) | did not %.2f (n %3d) | AUC %.3f  %s"
              % (lab, a.median(), len(a), b.median(), len(b), auc(a, b)[0], F.pstr(auc(a, b)[1])))
    else:
        print("  %-4s too few in one group (%d reached, %d not)" % (lab, len(a), len(b)))
