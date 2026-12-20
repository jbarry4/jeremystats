"""PANEL J REDO, step 3 (12-18): the two MML-sink panels rebuilt PER EVENT with DS1 taken out.

  python jx3_panel.py  -> Menus, etc/Jeremy_Panel_J_Redo_121826/
                            J_redo_sinks_DS1_excluded.{pdf,png}
                            J_redo_sinks_DS1_excluded_stats.csv       every P value, DS1 in against DS1 out
                            J_redo_sinks_DS1_excluded_per_mouse.csv   every mouse's DS sink, DS1 in against out

The companion to jx_redo.py. That figure's two sink panels carried the note "per-mouse scaling; DS1 still in",
because jeremy_freq_tight.pkl holds one scalar per mouse, class and layer and the 2 kHz reads behind it were gone.
jx1_reads.py read the twelve recordings again with the menu's own settings and jx2_sinks.py recomputed the sink per
event (it reproduces all 110 per-mouse medians the published run kept, exactly), so the caveat can go.

WHAT CHANGES against jx_redo: the DS class now holds DS2 only -- DS1, DS3 and any dentate spike the pipeline's
step 3 did not type are dropped, the same rule jx_redo already applied to its fast-power panel. BTs and IEDs are
not dentate spikes and carry no type, so they are left whole.

EVERYTHING ELSE IS AS IN jx_redo: each mouse's MML sink divided by ITS OWN deepest DS sink (the median over all of
that recording's dentate spikes, as j2_freq had it, so the denominator is the published one and the DS pool is the
only thing that moves), then the control mean set to 1; one test chosen before looking -- exact Mann-Whitney for
control against each IED+ group, exact sign-flip permutation over the five mice for the paired DS->BT and DS->IED,
whose smallest reachable two-sided P is 2/32 = 0.0625.

The third panel shows what the cut does to each mouse's OWN sink (its DS-class MML median over its own deepest DS
sink, DS1 out against in), before the control mean is reset to 1 -- the plotted values also carry that reset,
which moves every point by the same factor and would show a mouse with no DS1 moving. Every sentence of the page's
text is computed from the numbers below.
"""
import os
import pickle
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from scipy import stats as st  # noqa: E402

sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F  # noqa: E402

OUT = (r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc"
       r"\Jeremy_Panel_J_Redo_121826")
SINKS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "jmenu_reads", "sinks.pkl")
os.makedirs(OUT, exist_ok=True)

CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
CATS = [("WT", "Control\nDS", F.C_CTL), ("DS", "IED+\nDS", F.C_DS),
        ("TZ", "IED+\nBT", F.C_PDS), ("IED", "IED+\nIED", F.C_IED)]
KIND = {"DS": "DS", "TZ": "BT", "IED": "IED"}          # the menu's names against the Halo run's names
BLADE = {"upper": "up_MML", "lower": "lo_MML"}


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

# ------------------------------------------------------------------ per-event sinks
S = pickle.load(open(SINKS, "rb"))
E = S["events"]
missing = [l for l in CTL + IEDP if l not in set(E.lab)]
if missing:
    print("MISSING RECORDINGS (no read):", missing)
E = E[E.lab.isin(CTL + IEDP)].copy()
ds = E[E.kind == "DS"]
N_DS, N_DS1, N_DS2, N_DS3, N_UNTYPED = (len(ds), int((ds.dstype == 1).sum()), int((ds.dstype == 2).sum()),
                                         int((ds.dstype == 3).sum()), int((ds.dstype == 0).sum()))
print("DS events read: %d; typed %d (DS1 %d, DS2 %d, DS3 %d), untyped %d"
      % (N_DS, N_DS - N_UNTYPED, N_DS1, N_DS2, N_DS3, N_UNTYPED))

# the DS pool with DS1 (and DS3, and the untyped) taken out; BT and IED untouched
E["keep"] = (E.kind != "DS") | (E.dstype == 2)

# each mouse's deepest DS sink: the median over ALL its dentate spikes, as j2_freq had it, so the denominator
# is the published one and the DS pool is the only thing that moves. The DS2-only denominator is carried
# alongside as a sensitivity check.
deep_all = {l: float(np.nanmedian(E[(E.lab == l) & (E.kind == "DS")].deep)) for l in CTL + IEDP}
deep_ds2 = {l: float(np.nanmedian(E[(E.lab == l) & (E.kind == "DS") & (E.dstype == 2)].deep))
            for l in CTL + IEDP}


def raw(lab, cls, blade, ds1_out):
    col = BLADE[blade]
    q = E[(E.lab == lab) & (E.kind == KIND[cls])]
    if ds1_out:
        q = q[q.keep]
    return float(np.nanmedian(q[col])) if len(q) else np.nan


def group(blade, ds1_out, deep=None):
    """Per mouse: the MML sink over its own deepest DS sink, then the control mean set to 1."""
    deep = deep or deep_all
    f = (lambda l, c: raw(l, c, blade, ds1_out) / deep[l])
    scale = float(np.mean([f(l, "DS") for l in CTL]))
    g = {"WT": {l: f(l, "DS") / scale for l in CTL}}
    for c in ("DS", "TZ", "IED"):
        g[c] = {l: f(l, c) / scale for l in IEDP}
    return g


def tests(vals):
    wt = [vals["WT"][l] for l in CTL]
    out = {}
    for c in ("DS", "TZ", "IED"):
        out[("WT", c)] = mw(wt, [vals[c][l] for l in IEDP])
    for c in ("TZ", "IED"):
        a = [vals[c][l] for l in IEDP]
        b = [vals["DS"][l] for l in IEDP]
        out[("DS", c)] = signflip([x - y for x, y in zip(a, b)])
    return out


KEYS = (("WT", "DS"), ("WT", "TZ"), ("WT", "IED"), ("DS", "TZ"), ("DS", "IED"))
TESTNAME = {("WT", "DS"): "exact Mann-Whitney", ("WT", "TZ"): "exact Mann-Whitney",
            ("WT", "IED"): "exact Mann-Whitney", ("DS", "TZ"): "exact sign-flip permutation",
            ("DS", "IED"): "exact sign-flip permutation"}
SHORT = {("WT", "DS"): "Ctl vs DS", ("WT", "TZ"): "Ctl vs BT", ("WT", "IED"): "Ctl vs IED",
         ("DS", "TZ"): "DS vs BT", ("DS", "IED"): "DS vs IED"}
LONG = {("WT", "DS"): "control DS against IED+ DS", ("WT", "TZ"): "control DS against IED+ BT",
        ("WT", "IED"): "control DS against IED+ IED", ("DS", "TZ"): "IED+ DS against BT",
        ("DS", "IED"): "IED+ DS against IED"}


def pword(p):
    if not np.isfinite(p):
        return "n/a"
    return "n.s." if p >= 0.05 else ("P %.3f" % p)


def pnum(p):
    if not np.isfinite(p):
        return "n/a"
    return "%.4f" % p if p < 0.1 else "%.3f" % p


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


# ------------------------------------------------------------------ the numbers
sup_in, sup_out = group("upper", False), group("upper", True)
inf_in, inf_out = group("lower", False), group("lower", True)

# the DS1-in columns must BE jx_redo's panels: same frozen scalars, reached from the re-read events
FROZEN = (r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN_CNO_Menu_112926\data"
          r"\pten_frozen\menu\jeremy_freq_tight.pkl")
FQ = pickle.load(open(FROZEN, "rb"))
worst = 0.0
for blade, mine in (("upper", sup_in), ("lower", inf_in)):
    f = (lambda l, c: float(FQ["mice"][l]["bands"]["notch"]["sink"][(c, blade, "MML")])
         / float(FQ["mice"][l]["bands"]["notch"]["deep"]["DS"]))
    sc = float(np.mean([f(l, "DS") for l in CTL]))
    for c, labs in (("WT", CTL), ("DS", IEDP), ("TZ", IEDP), ("IED", IEDP)):
        for l in labs:
            g = abs(mine[c][l] / (f(l, "DS" if c == "WT" else c) / sc) - 1)
            worst = max(worst, g if np.isfinite(g) else np.inf)
print("DS1-in columns against jx_redo's frozen panels: worst gap %.3g %%" % (100 * worst))
sup_out_d2 = group("upper", True, deep_ds2)
inf_out_d2 = group("lower", True, deep_ds2)

# jx2's reproduction check, carried through
CHK = S.get("mice", {})
n_checked = int(sum(CHK.get(l, {}).get("n_checked", 0) for l in CTL + IEDP))
repro_ok = all(CHK.get(l, {}).get("check_passed", False) for l in CTL + IEDP) and worst < 1e-9

# ------------------------------------------------------------------ the tables
rows = []
for nm, vin, vout, vd2 in (("Supra MML", sup_in, sup_out, sup_out_d2),
                           ("Infra MML", inf_in, inf_out, inf_out_d2)):
    pin, pout, pd2 = tests(vin), tests(vout), tests(vd2)
    for key in KEYS:
        rows.append({"panel": nm, "comparison": SHORT[key], "key": key, "test": TESTNAME[key],
                     "P_DS1_in": pin[key], "P_DS1_excluded": pout[key],
                     "P_DS1_excluded_DS2_denominator": pd2[key],
                     "changed": (pin[key] < 0.05) != (pout[key] < 0.05),
                     "changed_DS2_denominator": (pin[key] < 0.05) != (pd2[key] < 0.05)})
T = pd.DataFrame(rows)
T.drop(columns=["key"]).to_csv(os.path.join(OUT, "J_redo_sinks_DS1_excluded_stats.csv"), index=False)

prow = []
for l in CTL + IEDP:
    q = E[(E.lab == l) & (E.kind == "DS")]
    c = "WT" if l in CTL else "DS"
    r = {"lab": l, "group": "control" if l in CTL else "IED+",
         "n_DS": len(q), "n_DS1": int((q.dstype == 1).sum()), "n_DS2": int((q.dstype == 2).sum()),
         "n_DS3": int((q.dstype == 3).sum()), "n_untyped": int((q.dstype == 0).sum()),
         "DS1_pct": 100.0 * (q.dstype == 1).mean(),
         "deep_DS_all": deep_all[l], "deep_DS_DS2only": deep_ds2[l]}
    for m, b, gi, go in (("supra", "upper", sup_in, sup_out), ("infra", "lower", inf_in, inf_out)):
        ri, ro = raw(l, "DS", b, False), raw(l, "DS", b, True)
        r.update({"%s_raw_DS1_in" % m: ri, "%s_raw_DS1_out" % m: ro,
                  "%s_own_pct_change" % m: 100.0 * (ro / ri - 1),
                  "%s_norm_DS1_in" % m: gi[c][l], "%s_norm_DS1_out" % m: go[c][l],
                  "%s_norm_pct_change" % m: 100.0 * (go[c][l] / gi[c][l] - 1)})
    # the DS1s' own MML sink against the DS2s', in the same mouse
    d1, d2 = q[q.dstype == 1], q[q.dstype == 2]
    for m, col in (("supra", "up_MML"), ("infra", "lo_MML")):
        r["%s_DS1_over_DS2" % m] = (float(d1[col].median() / d2[col].median()) if len(d1) >= 5
                                    else np.nan)
    prow.append(r)
P = pd.DataFrame(prow)
P.to_csv(os.path.join(OUT, "J_redo_sinks_DS1_excluded_per_mouse.csv"), index=False)

# ------------------------------------------------------------------ what the numbers say (every claim computed)
nflip = int(T.changed.sum())
nflip_d2 = int(T.changed_DS2_denominator.sum())


def ds_order(g):
    v = {l: g["WT" if l in CTL else "DS"][l] for l in CTL + IEDP}
    return sorted(v, key=lambda l: -v[l])


order_same = ds_order(sup_in) == ds_order(sup_out) and ds_order(inf_in) == ds_order(inf_out)
plotted_big = float(max(P.supra_norm_pct_change.abs().max(), P.infra_norm_pct_change.abs().max()))
own_s, own_i = P.supra_own_pct_change, P.infra_own_pct_change
ratios = np.concatenate([P.supra_DS1_over_DS2.dropna().to_numpy(), P.infra_DS1_over_DS2.dropna().to_numpy()])
n_ratio_mice = int(P.supra_DS1_over_DS2.notna().sum())
byshare = P.sort_values("DS1_pct", ascending=False).reset_index(drop=True)
t1, t2, lowm = byshare.iloc[0], byshare.iloc[1], byshare.iloc[-1]
moved = T[(T.P_DS1_excluded - T.P_DS1_in).abs() >= 0.0005]
WORD = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five"}

if moved.empty:
    moved_txt = "no P value moves"
else:
    k = len(moved)
    moved_txt = "%s P value%s move%s (%s)" % (
        WORD.get(k, str(k)).lower(), "s" if k > 1 else "", "" if k > 1 else "s",
        "; ".join("%s %s, %s to %s" % (r.panel.split()[0].lower(), LONG[r.key], pnum(r.P_DS1_in),
                                       pnum(r.P_DS1_excluded)) for r in moved.itertuples()))
    if all(r.key in (("WT", "TZ"), ("WT", "IED")) for r in moved.itertuples()):
        moved_txt += ", because the control DS points shift against BT and IED values the cut leaves alone"
    moved_txt += ("; none crosses 0.05" if nflip == 0
                  else "; %d cross%s 0.05" % (nflip, "es" if nflip == 1 else ""))

HEAD = ("The twelve recordings read again, the sink recomputed event by event, the DS pool cut to DS2: "
        + ("no bracket changes its verdict." if nflip == 0
           else "%d bracket%s change%s verdict." % (nflip, "s" if nflip > 1 else "", "" if nflip > 1 else "s")))

p_done = (
    "WHAT WAS DONE. jx_redo's two sink panels came from jeremy_freq_tight.pkl, which holds ONE number per mouse, "
    "class and layer; the 2 kHz reads behind it were gone, so DS1 could not be taken out of them and they carried "
    "the note \u201cDS1 still in\u201d. The twelve recordings were read again through Jarvis's X-ray reader with "
    "the menu's own settings (2 kHz, \u00b1100 ms, every contact, 5\u2013100 Hz band and notched broadband, each "
    "window centered on the DS-band |CSD| peak within \u00b120 ms of the stamp, bad contacts from the recording's "
    "marks plus the same screen), and the sink \u2014 minus the CSD at the event's peak, \u00b13 ms, over the MML "
    "contacts of tight_layers.json \u2014 recomputed event by event. "
    + ("The re-read reproduces all %d per-mouse medians the published run kept (deepest sink and every layer "
       "sink, every class) exactly, with the same layer rows and the same event counts, so the DS pool is the only "
       "thing that moves below." % n_checked if repro_ok
       else "The re-read does NOT reproduce the published per-mouse medians exactly (worst gap %.3g %%); read the "
            "numbers below with that in mind." % (100 * worst)))
p_cut = (
    "THE CUT. The DS class now holds DS2 only: %d DS1, %d DS3 and %d untyped of the %d dentate spikes are dropped, "
    "the same rule jx_redo already applied to its fast-power panel. BTs and IEDs are not dentate spikes, carry no "
    "type, and are left whole. Each mouse is still divided by ITS OWN deepest DS sink \u2014 the median over all of "
    "that recording's dentate spikes, as j2_freq had it \u2014 and the control mean is set to 1 again over the "
    "DS2-only controls. Dividing by the DS2-only deepest sink instead %s (the table's last column)."
    % (N_DS1, N_DS3, N_UNTYPED, N_DS,
       "changes no verdict either" if nflip_d2 == 0 else "changes %d verdict(s)" % nflip_d2))
p_ans = (
    "THE ANSWER. Taking DS1 out changes each mouse's own DS-class MML sink by %+.1f to %+.1f %% on supra MML and "
    "%+.1f to %+.1f %% on infra MML, and the change follows how much DS1 the mouse has: %s and %s, with %.1f and "
    "%.1f %% DS1, move %+.1f and %+.1f %% on supra MML; %s, with %.1f %%, moves %+.1f %%. In the %d mice with five "
    "or more DS1, the DS1s' own median MML sink is at most %.2f of the DS2 median and below zero on %d of %d blade "
    "measures, so DS1s only dilute the DS median. Once the control mean is set back to 1, the largest move on the "
    "plotted scale is %.1f %%, %s, and %s. %s"
    % (own_s.min(), own_s.max(), own_i.min(), own_i.max(), t1.lab, t2.lab, t1.DS1_pct, t2.DS1_pct,
       t1.supra_own_pct_change, t2.supra_own_pct_change, lowm.lab, lowm.DS1_pct, lowm.supra_own_pct_change,
       n_ratio_mice, float(np.max(ratios)), int((ratios < 0).sum()), len(ratios), plotted_big,
       ("the twelve mice keep their order on both measures" if order_same
        else "the order of the twelve mice changes"),
       moved_txt,
       ("The caveat \u201cDS1 still in\u201d on jx_redo's two sink panels can be dropped: every verdict there "
        "holds with DS1 out." if nflip == 0
        else "jx_redo's two sink panels should be replaced by these.")))
p_tests = (
    "THE TESTS, chosen before looking. Exact Mann-Whitney for control against each IED+ group (7 against 5); exact "
    "sign-flip permutation over the five mice for the paired DS\u2192BT and DS\u2192IED. With five mice there are "
    "2\u2075 = 32 sign patterns, so the smallest two-sided P that exists is %.4f and no paired bracket can reach 0.05 "
    "whatever the data. One test per comparison, raw P, no correction." % SIGNFLIP_FLOOR)
TEXT = "\n\n".join([p_done, p_cut, p_ans, p_tests])

# ------------------------------------------------------------------ layout, measured before the figure exists
W = 8.5
TEXT_W, TEXT_SZ, TEXT_LN = 7.5, 6.4, 1.30
NOTE_SZ = 5.4
ROW = 0.142


def text_h(s, width, size, line):
    return (F.wrap(s, width, size).count("\n") + 1) * size * line / 72.0


head_h = text_h(HEAD, 7.5, 12.5, 1.25)
Y_PANELS = 0.62 + head_h + 0.52
Y_TABLES = Y_PANELS + 2.45 + 0.62
Y_HEAD1 = Y_TABLES + 0.24              # spanning header line
Y_HEAD2 = Y_HEAD1 + 0.13               # column names
Y_ROWS = Y_HEAD2 + 0.17
GAP_GROUP = 0.05                       # the rule between controls and IED+ (and between the two panels' rows)
NOTE_L = ("in, out: the DS-class MML sink with DS1 in and out, control mean = 1, as plotted. Own change: the "
          "mouse's own sink over its own deepest DS sink, DS1 out against in, before the control mean is reset.")
NOTE_R = ("Ctl vs: exact Mann-Whitney, 7 against 5. DS vs: exact sign-flip permutation over the five IED+ mice "
          "(smallest P possible %.4f). DS2 scale: DS1 out, each mouse divided by its DS2-only deepest DS sink."
          % SIGNFLIP_FLOOR)
L_X0, L_W = 0.55, 3.95
R_X0, R_W = 4.88, 3.12
left_bottom = Y_ROWS + len(P) * ROW + GAP_GROUP + 0.06
left_bottom += text_h(NOTE_L, L_W, NOTE_SZ, 1.25)
right_bottom = Y_ROWS + len(T) * ROW + GAP_GROUP + 0.06
right_bottom += text_h(NOTE_R, R_W, NOTE_SZ, 1.25)
Y_TEXT = max(left_bottom, right_bottom) + 0.30
H = Y_TEXT + text_h(TEXT, TEXT_W, TEXT_SZ, TEXT_LN) + 0.60

fig = plt.figure(figsize=(W, H))


def cell(x, y, s, size=6.0, **kw):
    kw.setdefault("color", F.SOFT)
    fig.text(x / W, 1 - y / H, s, fontsize=size, va="top", **kw)


def rule(x0, x1, y, color=F.GRID, lw=0.6):
    fig.add_artist(Line2D([x0 / W, x1 / W], [1 - y / H, 1 - y / H], color=color, lw=lw,
                          transform=fig.transFigure))


F.put(fig, 0.5, 0.42, "JEREMY MENU \u00b7 PANEL J, REDONE \u00b7 THE MML SINKS PER EVENT, DS1 EXCLUDED", 7.5,
      size=7, color=F.C_POS, weight="bold")
F.put(fig, 0.5, 0.62, HEAD, 7.5, size=12.5, weight="bold")

ps = panel(fig, 0.88, Y_PANELS, 1.95, 2.45, sup_out, "Supra MML sink (control = 1)", "Supra MML current",
           note="per event, DS1 taken out")
pi = panel(fig, 3.30, Y_PANELS, 1.95, 2.45, inf_out, "Infra MML sink (control = 1)", "Infra MML current",
           note="per event, DS1 taken out")

# third panel: what taking DS1 out does to each mouse's OWN sink, before the control mean is reset
a = F.axes_in(fig, 5.72, Y_PANELS, 1.95, 2.45)
rng = np.random.RandomState(3)
for i, m in enumerate(("supra", "infra")):
    vals = P["%s_own_pct_change" % m].to_numpy()
    for l, d in zip(P.lab, vals):
        a.scatter([i + rng.uniform(-0.13, 0.13)], [d], s=17, color=(F.C_CTL if l in CTL else F.C_DS),
                  edgecolor="white", lw=0.4, zorder=4)
    a.plot([i - 0.3, i + 0.3], [np.median(vals)] * 2, color=F.INK, lw=1.3, zorder=5)
a.axhline(0, color=F.FAINT, lw=0.6, zorder=1)
a.set_xticks([0, 1])
a.set_xticklabels(["Supra\nMML", "Infra\nMML"], fontsize=5.8)
a.tick_params(axis="x", length=0)
a.tick_params(labelsize=5.6)
a.set_xlim(-0.5, 1.5)
lo_, hi_ = float(min(own_s.min(), own_i.min())), float(max(own_s.max(), own_i.max()))
pad = 0.12 * (hi_ - lo_)
a.set_ylim(min(lo_, 0.0) - pad, hi_ + pad)
a.set_ylabel("Change in the mouse's own MML sink (%)", fontsize=6.2)
a.set_title("What taking DS1 out moves", fontsize=6.8, loc="left", color=F.INK, pad=11)
a.text(0.0, 1.005, "before the control mean is reset \u00b7 gray control, blue IED+", transform=a.transAxes,
       fontsize=5.2, color=F.SOFT, va="bottom")

# ---- left table: every mouse
F.put(fig, 0.5, Y_TABLES, "Every mouse's DS-class MML sink, DS1 in against out", L_W, size=8.0, weight="bold")
LC = {"mouse": (0.55, "left"), "group": (0.92, "left"), "DS1 %": (1.74, "right"),
      "s_in": (2.18, "right"), "s_out": (2.60, "right"), "i_in": (3.08, "right"), "i_out": (3.50, "right"),
      "o_s": (4.00, "right"), "o_i": (4.42, "right")}
for lab_, x0, x1 in (("supra MML", 1.92, 2.62), ("infra MML", 2.82, 3.52), ("own change, %", 3.70, 4.44)):
    cell((x0 + x1) / 2.0, Y_HEAD1, lab_, weight="bold", color=F.INK, ha="center")
    rule(x0, x1, Y_HEAD1 + 0.115, color=F.FAINT, lw=0.5)
for key, nm in (("mouse", "mouse"), ("group", "group"), ("DS1 %", "DS1 %"), ("s_in", "in"), ("s_out", "out"),
                ("i_in", "in"), ("i_out", "out"), ("o_s", "supra"), ("o_i", "infra")):
    x, ha = LC[key]
    cell(x, Y_HEAD2, nm, weight="bold", color=F.INK, ha=ha)
rule(L_X0, 4.46, Y_ROWS - 0.035)
yy = Y_ROWS
for n_, r in enumerate(P.itertuples()):
    if n_ == len(CTL):
        rule(L_X0, 4.46, yy - 0.02 + GAP_GROUP / 2.0)
        yy += GAP_GROUP
    gcol = F.C_CTL if r.group == "control" else F.C_DS
    cells = {"mouse": r.lab, "group": r.group, "DS1 %": "%.1f" % r.DS1_pct,
             "s_in": "%.3f" % r.supra_norm_DS1_in, "s_out": "%.3f" % r.supra_norm_DS1_out,
             "i_in": "%.3f" % r.infra_norm_DS1_in, "i_out": "%.3f" % r.infra_norm_DS1_out,
             "o_s": "%+.1f" % r.supra_own_pct_change, "o_i": "%+.1f" % r.infra_own_pct_change}
    for key, s in cells.items():
        x, ha = LC[key]
        cell(x, yy, s, ha=ha, color=(gcol if key in ("mouse", "group") else F.SOFT),
             weight=("bold" if key == "mouse" else "normal"))
    yy += ROW
F.put(fig, L_X0, yy + 0.06, NOTE_L, L_W, size=NOTE_SZ, color=F.FAINT)

# ---- right table: every P value
F.put(fig, R_X0 - 0.05, Y_TABLES, "Every P value, DS1 in against out", R_W, size=8.0, weight="bold")
RC_ = {"panel": (4.88, "left"), "comparison": (5.50, "left"), "in": (6.58, "right"), "out": (7.12, "right"),
       "d2": (7.66, "right"), "flip": (7.74, "left")}
cell(7.66, Y_HEAD1, "DS1 out,", weight="bold", color=F.INK, ha="right")
for key, nm in (("panel", "panel"), ("comparison", "comparison"), ("in", "DS1 in"), ("out", "DS1 out"),
                ("d2", "DS2 scale")):
    x, ha = RC_[key]
    cell(x, Y_HEAD2, nm, weight="bold", color=F.INK, ha=ha)
rule(R_X0, 7.96, Y_ROWS - 0.035)
yy = Y_ROWS
prev = None
for r in T.itertuples():
    if prev is not None and r.panel != prev:
        rule(R_X0, 7.96, yy - 0.02 + GAP_GROUP / 2.0)
        yy += GAP_GROUP
    col = F.C_POS if r.changed else F.SOFT
    wt = "bold" if r.changed else "normal"
    cells = {"panel": r.panel if r.panel != prev else "", "comparison": r.comparison,
             "in": pnum(r.P_DS1_in), "out": pnum(r.P_DS1_excluded), "d2": pnum(r.P_DS1_excluded_DS2_denominator),
             "flip": "\u2190 flips" if r.changed else ""}
    for key, s in cells.items():
        x, ha = RC_[key]
        cell(x, yy, s, ha=ha, color=(F.INK if key == "panel" else col), weight=wt)
    prev = r.panel
    yy += ROW
F.put(fig, R_X0, yy + 0.06, NOTE_R, R_W, size=NOTE_SZ, color=F.FAINT)

F.put(fig, 0.5, Y_TEXT, TEXT, TEXT_W, size=TEXT_SZ, color=F.SOFT, line=TEXT_LN)

F.FOOTER = ("Jeremy menu panel J redone, sinks per event with DS1 excluded \u00b7 7 control and 5 IED+ "
            "recordings \u00b7 exploratory, P values uncorrected \u00b7 2026-12-18")
fig.text(0.5 / W, 1 - (H - 0.3) / H, F.FOOTER, fontsize=6.5, color=F.FAINT, ha="left", va="bottom")
F.finish(fig)
fig.savefig(os.path.join(OUT, "J_redo_sinks_DS1_excluded.png"), dpi=300)
fig.savefig(os.path.join(OUT, "J_redo_sinks_DS1_excluded.pdf"), dpi=600)
plt.close(fig)

print("\nper mouse (normalized, control mean = 1; own = before that reset):")
print(P[["lab", "group", "n_DS", "n_DS1", "DS1_pct", "supra_norm_DS1_in", "supra_norm_DS1_out",
         "supra_own_pct_change", "infra_norm_DS1_in", "infra_norm_DS1_out", "infra_own_pct_change"]]
      .to_string(index=False, float_format=lambda v: "%.4f" % v))
print("\nP values:")
print(T.drop(columns=["key"]).to_string(index=False))
print("\ncomparisons that change verdict: %d (DS2-only denominator: %d)" % (nflip, nflip_d2))
print("\nTEXT:\n" + TEXT.encode("ascii", "replace").decode("ascii"))   # the console is cp1252
print("wrote", os.path.join(OUT, "J_redo_sinks_DS1_excluded.pdf"))
