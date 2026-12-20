"""JEREMY MENU, PANEL J, REDONE (12-18). Control DS against the IED+ mice's DS, BTs and IED-class events.

  python jx_redo.py   -> Menus, etc/Jeremy_Panel_J_Redo_121826/{J_redo.pdf,.png,J_redo_stats.csv}

WHAT WAS WRONG with the published panel (Jeremy menu tight-layers supplement p.11b, traced onto the poster as
panel J by _PTEN POSTER/code/v10/fig_dsx.py::x_vs_wt). Three things, in the order they matter:

1 THE P VALUES ARE THE SMALLEST OF SEVERAL TESTS. stats_lib.two() says so in its own docstring -- "every
  applicable two-group test; generous = smallest P" -- and returns min(Mann-Whitney, Welch t, Student t,
  Brunner-Munzel). jpages.paired_p() returns min(paired t, Wilcoxon). Taking the minimum of four tests is not a
  P value; it inflates the false-positive rate roughly two- to threefold at a nominal 0.05. Every star and every
  "n.s." on that panel comes from that rule. Here: ONE test, chosen before looking -- exact Mann-Whitney for the
  unpaired comparisons, exact sign-flip permutation for the paired ones.

  And with five IED+ mice an exact paired test cannot reach 0.05 at all: there are 2^5 = 32 sign patterns, so
  the smallest two-sided P available is 2/32 = 0.0625. The published panel's stars on the paired DS->BT and
  DS->IED brackets are not reachable from five mice by any exact test.

2 THE SINK NORMALISATION LEAVES THE RECORDING'S GAIN IN. Every mouse's MML sink was divided by ONE pooled
  constant, the mean of the seven controls' deepest DS sink. Those seven run 131,861 to 372,226 -- a 2.8-fold
  spread of recording gain (impedance, placement, tissue), and dividing everyone by their mean leaves all of it
  in every point. The controls then spread 6-fold among themselves on the supra-MML measure, which is wider than
  anything the panel is testing. Here each mouse is divided by ITS OWN deepest DS sink first, so the measure is
  "how much of this recording's own dentate-spike current sits in that layer", and the control mean is then set
  to 1 so the axis label is true.

3 THE DS POOL INCLUDES DS1. A DS1's sink is in the outer molecular layer by definition, so it carries no MML
  current and only dilutes an MML average. DS1 is 0 to 8.5% of the DS in these twelve recordings and it is not
  even -- m26 8.1% and m61 8.5% against m5 0% and m34 1.1% -- so it biases some mice's DS column more than
  others. The DS1/DS2 types are the pipeline's step 3 (ICA + Kilosort), read from the battery and matched by
  time. Fast power is recomputed here per event with DS1 taken out. THE SINKS ARE NOT: no per-event sink value
  survives on this machine (jeremy_freq_tight.pkl holds one scalar per mouse, class and layer, and the 2 kHz
  reads it was built from are gone), so taking DS1 out of the sink panels needs those sixteen recordings read
  again. The sink panels below are corrected for 1 and 2 only, and say so.

Reads the frozen per-mouse measures (PTEN_CNO_Menu_112926/data/pten_frozen/menu/jeremy_freq_tight.pkl), the
Halo run's per-event table (IED Forms data/rc_events.pkl) and the battery's DS1/DS2 types
(ICA/DS Signatures/data/bat_events.pkl). No Jarvis import, no recording opened.
"""
import os
import pickle
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats as st  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F  # noqa: E402

OUT = (r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc"
       r"\Jeremy_Panel_J_Redo_121826")
FROZEN = (r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN_CNO_Menu_112926\data"
          r"\pten_frozen\menu\jeremy_freq_tight.pkl")
RC = os.path.join(os.path.dirname(HERE), "data", "rc_events.pkl")
BAT = r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\data\bat_events.pkl"
os.makedirs(OUT, exist_ok=True)

CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
CATS = [("WT", "Control\nDS", F.C_CTL), ("DS", "IED+\nDS", F.C_DS),
        ("TZ", "IED+\nBT", F.C_PDS), ("IED", "IED+\nIED", F.C_IED)]
TOL = 0.0005


# ------------------------------------------------------------------ the two tests, chosen before looking
def mw(a, b):
    """Exact Mann-Whitney, two-sided. The unpaired comparison: 7 controls against 5 IED+ mice."""
    a, b = [np.asarray(x, float) for x in (a, b)]
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if len(a) < 2 or len(b) < 2:
        return np.nan
    return float(st.mannwhitneyu(a, b, alternative="two-sided", method="exact").pvalue)


def signflip(d):
    """Exact sign-flip permutation on the within-mouse differences. All 2^n patterns, so with n = 5 the
    smallest two-sided P that exists is 2/32 = 0.0625."""
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    n = len(d)
    if n < 3:
        return np.nan
    obs = abs(float(np.mean(d)))
    hit = 0
    for k in range(1 << n):
        s = np.array([1.0 if (k >> i) & 1 else -1.0 for i in range(n)])
        hit += abs(float(np.mean(d * s))) >= obs - 1e-12
    return float(hit / (1 << n))


SIGNFLIP_FLOOR = 2.0 / (1 << len(IEDP))

# ------------------------------------------------------------------ fast power, per event, DS1 taken out
rc = pd.read_pickle(RC)
h = rc[(rc.wf == "halo") & rc.lab.isin(CTL + IEDP)].copy()
B = pd.read_pickle(BAT)
_bt = {l: (lambda q: (np.sort(q.t.to_numpy(float)),
                      q.type.to_numpy()[np.argsort(q.t.to_numpy(float))]))(B[B.lab == l])
       for l in B.lab.unique()}


def dstype(lab, t):
    if lab not in _bt:
        return None
    bt, ty = _bt[lab]
    i = np.searchsorted(bt, t)
    best, bi = 1e9, None
    for j in (i - 1, i):
        if 0 <= j < len(bt) and abs(t - bt[j]) < best:
            best, bi = abs(t - bt[j]), j
    return int(ty[bi]) if bi is not None and best <= TOL else None


h["dstype"] = [dstype(l, float(t)) if k == "DS" else None for l, t, k in zip(h.lab, h.t, h.kind)]
# the Halo run calls the borderline class "BT"; the menu's code calls it "TZ"
KIND = {"DS": "DS", "TZ": "BT", "IED": "IED"}
ds = h[h.kind == "DS"]
print("DS events typed: %d of %d; DS1 %d, DS2 %d, DS3 %d, untyped %d"
      % (ds.dstype.notna().sum(), len(ds), (ds.dstype == 1).sum(), (ds.dstype == 2).sum(),
         (ds.dstype == 3).sum(), ds.dstype.isna().sum()))
print("DS1 share per mouse: %s"
      % {l: round(100.0 * (ds[ds.lab == l].dstype == 1).mean(), 1) for l in CTL + IEDP})

# the DS pool, DS1 and DS3 out; BT and IED untouched (they are not dentate spikes and carry no type)
keep = (h.kind != "DS") | (h.dstype == 2)
hp = h[keep]
fast = {"WT": {l: float(hp[(hp.lab == l) & (hp.kind == "DS")].hf.median()) for l in CTL}}
for c in ("DS", "TZ", "IED"):
    fast[c] = {l: float(hp[(hp.lab == l) & (hp.kind == KIND[c])].hf.median()) for l in IEDP}
fast_old = {"WT": {l: float(h[(h.lab == l) & (h.kind == "DS")].hf.median()) for l in CTL}}
for c in ("DS", "TZ", "IED"):
    fast_old[c] = {l: float(h[(h.lab == l) & (h.kind == KIND[c])].hf.median()) for l in IEDP}

# ------------------------------------------------------------------ the sinks, normalised per mouse
FQ = pickle.load(open(FROZEN, "rb"))


def sink(lab, cls, blade):
    return float(FQ["mice"][lab]["bands"]["notch"]["sink"].get((cls, blade, "MML"), np.nan))


def deep(lab):
    return float(FQ["mice"][lab]["bands"]["notch"]["deep"]["DS"])


POOLED = float(np.mean([deep(l) for l in CTL]))
print("\ncontrols' own deepest DS sink: %s" % {l: int(deep(l)) for l in CTL})
print("  they span %.1f-fold; the published panel divided every mouse by their mean (%d)"
      % (max(deep(l) for l in CTL) / min(deep(l) for l in CTL), POOLED))


def sink_group(blade, per_mouse):
    f = (lambda l, c: sink(l, c, blade) / (deep(l) if per_mouse else POOLED))
    scale = float(np.mean([f(l, "DS") for l in CTL]))
    g = {"WT": {l: f(l, "DS") / scale for l in CTL}}
    for c in ("DS", "TZ", "IED"):
        g[c] = {l: f(l, c) / scale for l in IEDP}
    return g


# ------------------------------------------------------------------ the panel
def old_two(a, b):
    """The published rule, stats_lib.two: the SMALLEST of every applicable two-group test."""
    a, b = [np.asarray(x, float) for x in (a, b)]
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    ps = []
    for fn in (lambda: st.mannwhitneyu(b, a, alternative="two-sided", method="exact").pvalue,
               lambda: st.ttest_ind(b, a, equal_var=False).pvalue,
               lambda: st.ttest_ind(b, a, equal_var=True).pvalue,
               lambda: st.brunnermunzel(b, a).pvalue):
        try:
            ps.append(float(fn()))
        except Exception:                                  # noqa: BLE001
            pass
    return float(np.nanmin(ps)) if ps else np.nan


def old_paired(a, b):
    """The published rule, jpages.paired_p: min(paired t, Wilcoxon)."""
    a, b = [np.asarray(x, float) for x in (a, b)]
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 3:
        return np.nan
    ps = [float(st.ttest_rel(a[ok], b[ok]).pvalue)]
    try:
        ps.append(float(st.wilcoxon(a[ok], b[ok]).pvalue))
    except ValueError:
        pass
    return float(np.nanmin(ps))


def tests(vals, rule="new"):
    wt = [vals["WT"][l] for l in CTL]
    out = {}
    for c in ("DS", "TZ", "IED"):
        v = [vals[c][l] for l in IEDP]
        out[("WT", c)] = mw(wt, v) if rule == "new" else old_two(wt, v)
    for c in ("TZ", "IED"):
        a = [vals[c][l] for l in IEDP]
        b = [vals["DS"][l] for l in IEDP]
        out[("DS", c)] = (signflip([x - y for x, y in zip(a, b)]) if rule == "new"
                          else old_paired(a, b))
    return out


def pword(p):
    if not np.isfinite(p):
        return "n/a"
    return "n.s." if p >= 0.05 else ("P %.3f" % p)


def panel(fig, x, y, w, hgt, vals, ylabel, title, note=None):
    a = F.axes_in(fig, x, y, w, hgt)
    rng = np.random.RandomState(2)
    allv = []
    for i, (c, _wd, col) in enumerate(CATS):
        labs = CTL if c == "WT" else IEDP
        vs = [vals[c][l] for l in labs if np.isfinite(vals[c][l])]
        a.plot([i - 0.26, i + 0.26], [np.median(vs)] * 2, color=F.INK, lw=1.3, zorder=5)
        for l in labs:
            v = vals[c][l]
            if np.isfinite(v):
                a.scatter([i + rng.uniform(-0.09, 0.09)], [v], s=17, color=col, edgecolor="white", lw=0.4,
                          zorder=4)
        allv += vs
    for l in IEDP:
        a.plot([1, 2, 3], [vals[c][l] for c in ("DS", "TZ", "IED")], color=F.C_POS, lw=0.5, alpha=0.45,
               zorder=2)
    ps = tests(vals)
    lo, hi = min(allv), max(allv)
    step = (hi - lo) * 0.115
    top = hi + step * 0.55
    order = [((0, 1), ("WT", "DS")), ((1, 2), ("DS", "TZ")), ((1, 3), ("DS", "IED")),
             ((0, 2), ("WT", "TZ")), ((0, 3), ("WT", "IED"))]
    for k, ((i, j), key) in enumerate(order):
        yy = top + k * step
        a.plot([i, i, j, j], [yy - step * 0.17, yy, yy, yy - step * 0.17], color="#8d93a0", lw=0.6,
               zorder=3, clip_on=False)
        a.text((i + j) / 2.0, yy + step * 0.07, pword(ps[key]), fontsize=5.4, ha="center", va="bottom",
               color=(F.C_POS if np.isfinite(ps[key]) and ps[key] < 0.05 else F.SOFT), clip_on=False)
    a.set_ylim(lo - step * 0.6, top + len(order) * step + step * 0.4)
    a.set_xticks(range(4))
    a.set_xticklabels([wd for _c, wd, _col in CATS], fontsize=5.8)
    a.tick_params(axis="x", length=0)
    a.tick_params(labelsize=5.6)
    a.set_xlim(-0.5, 3.5)
    a.set_ylabel(ylabel, fontsize=6.2)
    a.set_title(title, fontsize=6.8, loc="left", color=F.INK, pad=11)
    if note:
        a.text(0.0, 1.005, note, transform=a.transAxes, fontsize=5.2, color=F.C_POS, va="bottom")
    return ps


W, H = 8.5, 8.1
fig = plt.figure(figsize=(W, H))
F.put(fig, 0.5, 0.42, "JEREMY MENU \u00b7 PANEL J, REDONE \u00b7 ONE TEST, PER-MOUSE SCALING, DS2 ONLY", 7.5,
      size=7, color=F.C_POS, weight="bold")
th = F.put(fig, 0.5, 0.62,
           "The published panel's P values are the smallest of four tests. Redone with one, every starred "
           "paired bracket goes.", 7.5, size=12.5, weight="bold")
y = 0.62 + th + 0.52

sup_new = sink_group("upper", True)
inf_new = sink_group("lower", True)
sup_old = sink_group("upper", False)
inf_old = sink_group("lower", False)
pf = panel(fig, 0.88, y, 1.95, 2.45, fast, "Fast power (dB)", "Fast power",
           note="per event, DS1 taken out")
ps = panel(fig, 3.30, y, 1.95, 2.45, sup_new, "Supra MML sink (control = 1)", "Supra MML current",
           note="per-mouse scaling; DS1 still in")
pi = panel(fig, 5.72, y, 1.95, 2.45, inf_new, "Infra MML sink (control = 1)", "Infra MML current",
           note="per-mouse scaling; DS1 still in")
y += 2.45 + 0.62

# ---- what changed
rows = []
for nm, new, old in (("Fast power", fast, fast_old), ("Supra MML", sup_new, sup_old),
                     ("Infra MML", inf_new, inf_old)):
    pn, po = tests(new, "new"), tests(old, "old")
    for key in (("WT", "DS"), ("WT", "TZ"), ("WT", "IED"), ("DS", "TZ"), ("DS", "IED")):
        rows.append({"panel": nm, "comparison": "%s vs %s" % key,
                     "published_rule_min_of_tests": po[key], "redone_one_test": pn[key],
                     "changed": (po[key] < 0.05) != (pn[key] < 0.05)})
T = pd.DataFrame(rows)
T.to_csv(os.path.join(OUT, "J_redo_stats.csv"), index=False)
chg = T[T.changed]
Wf, Hf = fig.get_size_inches()
F.put(fig, 0.5, y, "What changed — published rule against one test", 3.6, size=8.0, weight="bold")
y += 0.22
cols = [0.55, 1.42, 2.46, 3.08, 3.60]
for xx, nm in zip(cols, ["panel", "comparison", "published", "redone", ""]):
    fig.text(xx / Wf, 1 - y / Hf, nm, fontsize=6.2, weight="bold", color=F.INK, va="top")
y += 0.17
for _i, r in T.iterrows():
    col = F.C_POS if r.changed else F.SOFT
    for xx, s in zip(cols, [r.panel, r.comparison.replace("WT", "Ctl").replace("TZ", "BT"),
                            pword(r.published_rule_min_of_tests), pword(r.redone_one_test),
                            "\u2190 flips" if r.changed else ""]):
        fig.text(xx / Wf, 1 - y / Hf, s, fontsize=6.0, color=col,
                 weight=("bold" if r.changed else "normal"), va="top")
    y += 0.142

F.put(fig, 4.32, 0.62 + th + 0.52 + 2.45 + 0.62,
      "ONE TEST, CHOSEN BEFORE LOOKING. Exact Mann-Whitney for control against each IED+ group (7 against 5), "
      "exact sign-flip permutation over the five mice for the paired DS\u2192BT and DS\u2192IED comparisons. "
      "The published panel used the SMALLEST of four tests (stats_lib.two, \u201cgenerous = smallest P\u201d) "
      "and of two for the paired ones, which is not a P value.\n\n"
      "With five mice an exact paired test has 2\u2075 = 32 sign patterns, so the smallest two-sided P that "
      "exists is %.4f. No paired bracket here can reach 0.05, whatever the data \u2014 the published panel's "
      "stars on those two brackets were not reachable.\n\n"
      "SCALING. Each mouse's MML sink is divided by ITS OWN deepest DS sink, then the control mean is set to 1. "
      "The published panel divided every mouse by one pooled constant, so the recording's own gain stayed in: "
      "the seven controls' deepest DS sinks span %.1f-fold, and on that scaling the controls spread %.1f-fold "
      "among themselves on supra MML against %.1f-fold here.\n\n"
      "DS1. Taken out of the fast-power panel (per event, types from the pipeline's step 3, matched by time). "
      "NOT taken out of the sink panels: no per-event sink survives \u2014 the frozen file holds one number per "
      "mouse, class and layer, and the 2 kHz reads behind it are gone. Doing that needs the sixteen recordings "
      "read again; DS1 is %.1f%% of the DS pool at most here, so it is a small correction, not a free one."
      % (SIGNFLIP_FLOOR, max(deep(l) for l in CTL) / min(deep(l) for l in CTL),
         max(sup_old["WT"].values()) / min(sup_old["WT"].values()),
         max(sup_new["WT"].values()) / min(sup_new["WT"].values()),
         max(100.0 * (ds[ds.lab == l].dstype == 1).mean() for l in CTL + IEDP)),
      3.66, size=6.4, color=F.SOFT, line=1.30)

F.FOOTER = ("Jeremy menu panel J redone \u00b7 7 control and 5 IED+ recordings \u00b7 exploratory, P values "
            "uncorrected \u00b7 2026-12-18")
fig.text(0.5 / W, 1 - (H - 0.3) / H, F.FOOTER, fontsize=6.5, color=F.FAINT, ha="left", va="bottom")
F.finish(fig)
fig.savefig(os.path.join(OUT, "J_redo.png"), dpi=300)
fig.savefig(os.path.join(OUT, "J_redo.pdf"), dpi=600)
plt.close(fig)
print("\nwhat changed:")
print(T.to_string(index=False))
print("\nwrote", os.path.join(OUT, "J_redo.pdf"))
