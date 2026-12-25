"""CA1, CLEAN (12-18). Step 2: where CA1 activity is present, and what predicts it.

  python ca1c_pages.py  -> Menus, etc/CA1_Clean_121826/{CA1_clean.pdf (2 pages), CA1_clean_events.csv,
                                                         CA1_clean_predictors.csv}

THE DEFINITION (ca1c_measure.py, agreed before running). CA1 activity is present when an event's deepest
oriens/pyramidale/radiatum sink, at its peak, stands at least Z_THR noise units out from CA1's own background --
broadband, 1-2-1 smoothed, change from a local pre-event baseline, against the same change measured at quiet
moments. Nothing about the two DS2 sinks goes into it.

THE THRESHOLD WAS SET BY LOOKING. Averaging the events in bands of score: at z >= 8 and z 6-8 a compact
radiatum sink sits at t = 0; at z 5-6 there is barely a hint; at z 4-5 and below, nothing. Separately, the share
of flagged events whose CA1 sink is gone 25-35 ms later (a transient, not a step) is 74-83% above z = 6 and about
50% -- chance -- below it. Both say 6.

THE HYPOTHESIS. Larger DS2 sinks -- the two blade sinks, the perforant-path input, each relative to the same
mouse's median dentate spike -- mean CA1 gets punched.

STEPS ARE SET ASIDE. Looking at the events one by one, 29 of the 124 at z >= 6 are not a sink at all: CA1
changes at the event and stays changed (to +40 ms), in alternating stripes -- 17 of them in m28, 6 in m5. A brief
sink is one that has fallen below half its peak 25-35 ms later, at the contact that scored. 95 events are brief
(93 of them in radiatum); the 29 steps are left out of the main comparison and put back both ways as checks.

STATISTICS, ALL OF THEM, as asked: (1) pooled over every event (generous: events treated as independent),
(2) within each mouse (each its own comparison, combined by Stouffer and by an exact sign-flip over mice),
(3) mouse fixed-effects logistic regression (each mouse its own baseline rate, predictor as within-mouse normal
scores), and (4) the same with every predictor at once. Raw P throughout, no correction, nothing chosen as the
smallest of several.

Reads data/ca1c_events.csv and the maps ca1c_measure.py wrote. No Jarvis import.
"""
import itertools
import os
import sys
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import statsmodels.formula.api as smf  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from scipy import stats as st  # noqa: E402

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                            # noqa: BLE001
    pass
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F  # noqa: E402

DATA = os.path.join(os.path.dirname(HERE), "data")
READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ied_forms")
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\CA1_Clean_z45_121826"
# z = 4 (12-18, second pass): the lowest cut at which every mouse has at least 5 brief CA1 sinks, so all five
# mice enter every within-mouse test; quiet moments cross it 1-10% of the time per mouse (about half that once
# the sink must also be brief). A no-cutoff check (CA1 score as a number, all 725 events) sits beside it.
os.makedirs(OUT, exist_ok=True)
Z_THR = 4.5
QUIET = {"m13": 7.6, "m28": 5.6, "m5": 6.1, "m34": 4.4, "m3": 0.5}   # % quiet moments >= 4.5 (mean of the 4 and 5 rates)
LABS = ["m13", "m28", "m5", "m34", "m3"]
MCOL = {"m13": "#1f6f8b", "m28": "#b5651d", "m5": "#2a8c82", "m34": "#7a4fa3", "m3": "#a8326e"}
KCOL = {"DS": F.C_DS, "BT": F.C_PDS, "IED": F.C_IED}
AG = np.round(np.arange(-1.3, 1.401, 0.01), 3)   # V-axis grid
VMARKS = __import__("json").load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "iv1.json")))["marks"]
REG = [(0, "CA1 or"), (1, "CA1 pyr"), (2, "CA1 rad"), (3, "CA1 l-m"), (4, "OML"), (5, "MML"), (6, "GCL"),
       (7, "Hilus"), (8, "GCL"), (9, "MML"), (10, "OML")]

E = pd.read_csv(os.path.join(DATA, "ca1c_events.csv"))
M = np.load(os.path.join(READS, "ca1c_maps.npz"), allow_pickle=True)
T = M["m13_t"]
T0 = int(np.argmin(np.abs(T)))


# transient or step
post = (T >= 25) & (T <= 35)
per = []
for _, r in E.iterrows():
    Z = M["%s_Z" % r.lab][int(r.i)].astype(float)
    c = int(np.nanargmin(np.abs(M["%s_xcon" % r.lab] - r.ca1_anat)))
    pk = -Z[c, T0]
    per.append((-np.nanmean(Z[c, post]) / pk) if pk > 0 else np.nan)
E["persist"] = per
E["over"] = E.ca1_z >= Z_THR
E["step"] = E.over & ~(E.persist < 0.5)
E["present"] = E.over & (E.persist < 0.5)
E["rad"] = E.ca1_anat >= 1.5
E.to_csv(os.path.join(OUT, "CA1_clean_events.csv"), index=False)
S = E[~E.step].copy()
print("over z >= %g: %d; brief (present) %d; stepped (set aside) %d; analysis set %d"
      % (Z_THR, E.over.sum(), E.present.sum(), E.step.sum(), len(S)))
print("present in radiatum: %d of %d" % ((E.present & E.rad).sum(), E.present.sum()))
print(pd.crosstab(E.lab, [E.kind, E.present]).to_string())
print(pd.crosstab(E.lab, E.step).to_string())

# ------------------------------------------------------------------ the battery
PRED = [("up_sink_rel", "upper DS2 sink", True), ("lo_sink_rel", "lower DS2 sink", True),
        ("ds2_rel", "both DS2 sinks, mean", True), ("balance", "blade balance (upper share)", False),
        ("hil_src_rel", "source between the blades", False), ("lm_sink_rel", "l-m sink (perforant path)", False),
        ("amp_rel", "largest amplitude", False), ("hf", "fast power 240\u2013420 Hz", False),
        ("hw", "half-width", False), ("kind_n", "class  DS \u2192 BT \u2192 IED", False),
        ("t_frac", "time in the session", False)]
def _normal_scores(v):
    r = v.rank(method="average")
    return pd.Series(st.norm.ppf((r - 0.5) / r.notna().sum()), index=v.index)


def within(D):
    """Each predictor as within-mouse normal scores (rank -> normal quantile): every mouse its own scale, and a
    ratio with a near-zero denominator (the l-m sink, -69 to +44) cannot steer the fit by itself."""
    D = D.copy()
    for col, _w, _h in PRED:
        D[col + "_w"] = D.groupby("lab")[col].transform(_normal_scores)
    return D


def signflip(ws):
    d = np.asarray(ws, float) - 0.5
    if len(d) < 2:
        return np.nan
    obs = abs(d.mean())
    hits = sum(1 for s in itertools.product((-1.0, 1.0), repeat=len(d)) if abs((np.abs(d) * s).mean()) >= obs - 1e-12)
    return hits / 2.0 ** len(d)


def auc(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if len(a) < 3 or len(b) < 3:
        return np.nan, np.nan
    u = st.mannwhitneyu(a, b, alternative="two-sided")
    return float(u.statistic / (len(a) * len(b))), float(u.pvalue)


def fe_fit(D, outcome, cols):
    D = D.assign(y=D[outcome].astype(int))
    keep = D.groupby("lab").y.transform("sum") > 0        # a mouse with none carries no within-mouse information
    fit = smf.logit("y ~ " + " + ".join(c + "_w" for c in cols) + " + C(lab)", data=D[keep]).fit(disp=0, maxiter=200)
    out = {}
    for c in cols:
        b, se = fit.params[c + "_w"], fit.bse[c + "_w"]
        out[c] = (float(np.exp(b)), float(np.exp(b - 1.96 * se)), float(np.exp(b + 1.96 * se)),
                  float(fit.pvalues[c + "_w"]))
    return out


def battery(D, outcome):
    D = within(D)
    rows = []
    for col, what, hyp in PRED:
        A, P = auc(D[D[outcome]][col], D[~D[outcome]][col])
        ws, zs, wl = [], [], []
        for lab, q in D.groupby("lab"):
            a_, b_ = q[q[outcome]][col], q[~q[outcome]][col]
            if min(a_.notna().sum(), b_.notna().sum()) >= 3:
                aa, pp = auc(a_, b_)
                ws.append(aa)
                wl.append(lab)
                zs.append(np.sign(aa - 0.5) * st.norm.isf(max(pp, 1e-300) / 2))
        stouffer = float(2 * st.norm.sf(abs(np.sum(zs) / np.sqrt(len(zs))))) if zs else np.nan
        try:
            orr, lo, hi, p = fe_fit(D, outcome, [col])[col]
        except Exception:                                    # noqa: BLE001
            orr = lo = hi = p = np.nan
        rows.append({"predictor": col, "what": what, "hypothesis": hyp,
                     "pooled_auc": A, "pooled_p": P,
                     "within_auc_median": float(np.median(ws)) if ws else np.nan,
                     "within_mice": " ".join(wl), "within_aucs": " ".join("%.3f" % w for w in ws),
                     "within_up": int(sum(1 for w in ws if w > 0.5)), "within_n_mice": len(ws),
                     "within_stouffer_p": stouffer, "within_signflip_p": signflip(ws),
                     "fe_or_per_sd": orr, "fe_or_lo": lo, "fe_or_hi": hi, "fe_p": p})
    return pd.DataFrame(rows)


B = battery(S, "present")                    # the call: brief CA1 sinks vs none; stepped events set aside
Ba = battery(E, "over")                      # sensitivity: every z >= 6, steps counted as present
Bb = battery(E, "present")                   # sensitivity: steps counted as absent
for nm, X in (("steps_as_present", Ba), ("steps_as_absent", Bb)):
    B = B.merge(X[["predictor", "fe_or_per_sd", "fe_or_lo", "fe_or_hi", "fe_p"]].rename(
        columns={c: c + "_" + nm for c in ("fe_or_per_sd", "fe_or_lo", "fe_or_hi", "fe_p")}), on="predictor")
B.to_csv(os.path.join(OUT, "CA1_clean_predictors.csv"), index=False)
# no cutoff: CA1 score as a number, every event, steps in; Spearman within each mouse, combined over all 5
CONT = {}
for col, _w, _h in PRED:
    rs, zs = [], []
    for lab in LABS:
        q = E[E.lab == lab][[col, "ca1_z"]].dropna()
        rho, pp = st.spearmanr(q[col], q.ca1_z)
        rs.append((lab, float(rho)))
        zs.append(np.sign(rho) * st.norm.isf(max(pp, 1e-300) / 2))
    CONT[col] = (rs, signflip([r + 0.5 for _l, r in rs]), float(2 * st.norm.sf(abs(sum(zs) / np.sqrt(len(zs))))))
pd.DataFrame([{"predictor": c, **{l: r for l, r in v[0]}, "signflip_p": v[1], "stouffer_p": v[2]}
              for c, v in CONT.items()]).to_csv(os.path.join(OUT, "CA1_clean_no_cutoff.csv"), index=False)
print("no cutoff, upper sink:", CONT["up_sink_rel"])


# all at once, mouse fixed effects
MULTI = ["up_sink_rel", "lo_sink_rel", "lm_sink_rel", "hil_src_rel", "amp_rel", "hf", "hw", "kind_n"]
Sw = within(S)
MV = pd.DataFrame([(c,) + fe_fit(Sw, "present", MULTI)[c] for c in MULTI], columns=["predictor", "or", "lo", "hi", "p"])
MVa = pd.DataFrame([(c,) + fe_fit(within(E), "over", MULTI)[c] for c in MULTI],
                   columns=["predictor", "or", "lo", "hi", "p"])
MV.to_csv(os.path.join(OUT, "CA1_clean_all_at_once.csv"), index=False)
pd.set_option("display.width", 240)
print("\n=== the battery (present = z >= %g and brief; stepped set aside; n = %d) ===" % (Z_THR, len(S)))
print(B[["what", "pooled_auc", "pooled_p", "within_auc_median", "within_up", "within_n_mice", "within_mice",
         "within_stouffer_p", "within_signflip_p", "fe_or_per_sd", "fe_p"]].round(4).to_string(index=False))
print("\n=== all at once, mouse fixed effects (brief | every z >= 6) ===")
print(MV.merge(MVa, on="predictor", suffixes=("", "_all")).round(4).to_string(index=False))
print("\nsensitivity, fixed-effects OR per SD: the call | steps as present | steps as absent")
for _, r in B.iterrows():
    print("  %-30s %5.2f (P %.2g) | %5.2f (P %.2g) | %5.2f (P %.2g)" % (
        r.what[:30], r.fe_or_per_sd, r.fe_p, r.fe_or_per_sd_steps_as_present, r.fe_p_steps_as_present,
        r.fe_or_per_sd_steps_as_absent, r.fe_p_steps_as_absent))
print("\nthe hypothesis per mouse (upper | lower DS2 sink, AUC present vs absent):")
for lab, q in S.groupby("lab"):
    a1 = auc(q[q.present].up_sink_rel, q[~q.present].up_sink_rel)
    a2 = auc(q[q.present].lo_sink_rel, q[~q.present].lo_sink_rel)
    print("  %-4s present %3d of %3d | upper AUC %.2f (P %.2g) | lower AUC %.2f (P %.2g)"
          % (lab, q.present.sum(), len(q), a1[0], a1[1], a2[0], a2[1]))


# ================================================================== the pages
F.FOOTER = ("CA1, clean · the five PTEN recordings with IEDs, 725 events · exploratory, P values "
            "uncorrected · 2026-12-18")
VZ = 8.0
VM = 5.0
CACHE = {}
for lab in LABS:
    Zl = M["%s_Z" % lab].astype(np.float32)
    # depth = the recording's own dentate V (iv1_vaxis.py): upper DS2 sink u = 0, source 0.5, lower DS2 sink 1,
    # so the two sinks line up across mice instead of wobbling with each probe's StrataScope labels
    xl = np.asarray(VMARKS[lab]["u_contacts"], float)
    ul = M["%s_usable" % lab].astype(bool)
    Zl[:, ~ul, :] = np.nan
    kk = np.isfinite(xl)
    gg = np.flatnonzero(kk)[np.argsort(xl[kk])]
    CACHE[lab] = (Zl[:, gg, :], xl[gg])
E["ca1_u"] = [float(np.interp(r.ca1_anat, np.sort(M["%s_xcon" % r.lab][np.isfinite(M["%s_xcon" % r.lab])]),
                              np.asarray(VMARKS[r.lab]["u_contacts"], float)[np.isfinite(M["%s_xcon" % r.lab])][
                                  np.argsort(M["%s_xcon" % r.lab][np.isfinite(M["%s_xcon" % r.lab])])]))
              for r in E.itertuples()]
CA1_U = float(E[E.present].ca1_u.median())
LM_U = {}
for lab in LABS:
    xc = M["%s_xcon" % lab]
    uc = np.asarray(VMARKS[lab]["u_contacts"], float)
    k_ = np.isfinite(xc)
    o_ = np.argsort(xc[k_])
    LM_U[lab] = float(np.interp(2.5, xc[k_][o_], uc[k_][o_]))
LM_LINE = float(np.median(list(LM_U.values())))
print("CA1 sink median u %.2f; top of l-m per mouse %s" % (CA1_U, {k: round(v, 2) for k, v in LM_U.items()}))


def zmap(lab, i):
    """One event's z map on the anatomy grid; unusable contacts bridged from their neighbors, none invented past
    the probe's ends."""
    Zl, xg = CACHE[lab]
    z = Zl[int(i)]
    out = np.full((len(AG), z.shape[1]), np.nan, np.float32)
    for j in range(z.shape[1]):
        ok = np.isfinite(z[:, j])
        if ok.sum() > 1:
            out[:, j] = np.interp(AG, xg[ok], z[ok, j], left=np.nan, right=np.nan)
    return out


ZA = np.stack([zmap(r.lab, r.i) for r in E.itertuples()])
PRES = E.present.to_numpy()
ABS_ = (~E.over).to_numpy()
STEP = E.step.to_numpy()
def cmed(stack):
    """Median over events, blank where fewer than half the events reach (the top rows are only m34's probe)."""
    med = np.nanmedian(stack, axis=0)
    med[np.isfinite(stack).sum(axis=0) < 0.5 * len(stack)] = np.nan
    return med


# medians over events: a few huge top-of-probe steps (m34's oriens contacts reach z 30+) would own a mean
mean_p = cmed(ZA[PRES])
mean_a = cmed(ZA[ABS_])
row_rad = int(np.argmin(np.abs(AG - CA1_U)))
tr = mean_p[row_rad]
pk = -tr[T0]
half = np.flatnonzero(-tr >= pk / 2)
lo_i = T0
while lo_i - 1 in half:
    lo_i -= 1
hi_i = T0
while hi_i + 1 in half:
    hi_i += 1
RAD_HW = (T[lo_i], T[hi_i])
print("radiatum sink on the average with CA1 activity: peak z %.1f at %.2f, above half from %.1f to %.1f ms"
      % (-pk, AG[row_rad], RAD_HW[0], RAD_HW[1]))


def anat(ax, labels=True, size=5.0):
    ax.set_ylim(AG[-1], AG[0])
    ticks = [(CA1_U, "CA1 sink"), (LM_LINE, "top of l-m"), (0.0, "upper DS2 sink"), (0.5, "source"),
             (1.0, "lower DS2 sink")]
    ax.set_yticks([u for u, _ in ticks])
    ax.set_yticklabels([w for _, w in ticks] if labels else [], fontsize=size)
    ax.tick_params(axis="y", length=1.5, pad=1.5)
    ax.axhline(LM_LINE, color=F.INK, lw=0.5, ls=(0, (3, 2)), zorder=5)


def heat(ax, A, ext, v=VZ):
    return ax.imshow(A, aspect="auto", cmap="RdBu_r", vmin=-v, vmax=v, origin="upper", extent=ext,
                     interpolation="nearest", rasterized=True)


def frame(ax, size=5.0):
    for s in ax.spines.values():
        s.set_linewidth(0.5)
        s.set_color(F.SOFT)
    ax.tick_params(labelsize=size, length=1.8, width=0.5, color=F.SOFT)


def cbar(fig, im, x, y, h, label):
    v = im.get_clim()[1]
    cax = F.axes_in(fig, x, y, 0.07, h)
    cb = fig.colorbar(im, cax=cax, ticks=[-v, -v / 2, 0, v / 2, v])
    cb.outline.set_linewidth(0.4)
    cax.tick_params(labelsize=4.8, length=1.5, width=0.4)
    cax.set_ylabel(label, fontsize=5.0, color=F.SOFT, labelpad=2)


def strip(fig, x, y, w, h, colors, name):
    b = F.axes_in(fig, x, y, w, h)
    rgb = np.array([matplotlib.colors.to_rgb(c) for c in colors])[None]
    b.imshow(rgb, aspect="auto", extent=[0, len(colors), 0, 1], interpolation="nearest", rasterized=True)
    b.set_xlim(0, len(colors))
    b.axis("off")
    b.text(-0.006, 0.5, name, transform=b.transAxes, ha="right", va="center", fontsize=5.0, color=F.SOFT)


def key(fig, x, y, extra=()):
    from matplotlib.lines import Line2D
    W, H = fig.get_size_inches()
    hs = [Line2D([], [], ls="", marker="s", ms=4.2, mfc=MCOL[l], mec="none", label=l) for l in LABS]
    hs += [Line2D([], [], ls="", marker="s", ms=4.2, mfc=KCOL[k], mec="none", label=w)
           for k, w in (("DS", "dentate spike (DS)"), ("BT", "borderline transient (BT)"), ("IED", "IED"))]
    hs += list(extra)
    fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(x / W, 1 - y / H), ncol=len(hs), frameon=False,
               fontsize=5.4, handletextpad=0.3, columnspacing=0.85, borderaxespad=0)


N = len(E)
n_over, n_pres, n_step = int(E.over.sum()), int(E.present.sum()), int(E.step.sum())
n_rad = int((E.present & E.rad).sum())
per_lab = E.groupby("lab").present.sum().reindex(LABS).astype(int)
tot_lab = E.groupby("lab").size().reindex(LABS).astype(int)
step_lab = E.groupby("lab").step.sum().reindex(LABS).astype(int)
pdf = PdfPages(os.path.join(OUT, "CA1_clean.pdf"))

# ------------------------------------------------------------------ page 1: where
fig, y = F.page("%d of %d events put a brief sink in CA1 — %d in radiatum, %d in m13"
                % (n_pres, N, n_rad, per_lab["m13"]),
                "CA1, CLEAN · 1 · WHERE CA1 ACTIVITY IS PRESENT", 1)
y += 0.46
F.letter(fig, 0.5, y, "a", "Every event at its own peak, sorted by its CA1 score. Left of the line a sink sits in "
         "CA1 radiatum; to the right CA1 is quiet. The two dentate sinks are in every column.", width=7.5)
y += 0.10
order = np.argsort(-E.ca1_z.to_numpy(), kind="stable")
X0, WW = 1.0, 6.62
strip(fig, X0, y, WW, 0.07, [MCOL[l] for l in E.lab.to_numpy()[order]], "mouse")
strip(fig, X0, y + 0.085, WW, 0.07, [KCOL[k] for k in E.kind.to_numpy()[order]], "class")
strip(fig, X0, y + 0.17, WW, 0.07, [F.INK if s else "#ffffff" for s in STEP[order]], "CA1 stepped, set aside")
y += 0.27
HA = 2.05
ax = F.axes_in(fig, X0, y, WW, HA)
im = heat(ax, ZA[order][:, :, T0].T, [0, N, AG[-1], AG[0]])
anat(ax)
frame(ax)
ax.axvline(n_over, color=F.INK, lw=0.9, zorder=6)
ax.text(n_over + 6, AG[0] + 0.03, "z ≥ %g: %d events\n%d brief (CA1 activity)\n%d stepped, set aside"
        % (Z_THR, n_over, n_pres, n_step), fontsize=5.4, color=F.INK, va="top", ha="left", zorder=7,
        bbox=dict(boxstyle="square,pad=0.25", fc="white", ec="none", alpha=0.85))
ax.set_xticks(range(0, N, 100))
ax.set_xlabel("%d events, one column each, highest CA1 score at the left" % N, fontsize=5.8, labelpad=2)
cbar(fig, im, X0 + WW + 0.08, y, HA, "z against CA1's quiet noise\nsink blue, source red")
key(fig, X0, y + HA + 0.30)
y += HA + 0.98

F.letter(fig, 0.5, y, "b", "The typical event, depth against time. With CA1 activity, a sink appears in radiatum at "
         "the event's own peak and is over within ~%.0f ms; without it, radiatum stays flat."
         % (RAD_HW[1] - RAD_HW[0]), width=7.5)
y += 0.26
wb, gb = 2.0, 0.22
HB = 1.75
for k, (A, ttl) in enumerate(((mean_p, "with CA1 activity  (n = %d)" % n_pres),
                              (mean_a, "without  (z < %g, n = %d)" % (Z_THR, int(ABS_.sum()))),
                              (mean_p - mean_a, "with minus without"))):
    ax = F.axes_in(fig, X0 + k * (wb + gb), y, wb, HB)
    im = heat(ax, A, [T[0], T[-1], AG[-1], AG[0]], v=VM)
    anat(ax, labels=(k == 0))
    frame(ax)
    ax.axvline(0, color="#44484f", lw=0.4, alpha=0.7, zorder=4)
    ax.set_xticks([-40, -20, 0, 20, 40])
    if k == 1:
        ax.set_xlabel("ms from the event's peak", fontsize=5.8, labelpad=2)
    ax.set_title(ttl, fontsize=6.2, color=F.INK, pad=3)
cbar(fig, im, X0 + 3 * wb + 2 * gb + 0.08, y, HB, "median z")
y += HB + 0.78

F.letter(fig, 0.5, y, "c", "Mouse by mouse: the radiatum sink is plain in m13 and m34 and sits at the edge of l-m "
         "in m3; m28 and m5 have fewer and weaker ones.", width=7.5)
y += 0.26
wc, gc = 1.2, 0.135
HC = 1.4
for k, lab in enumerate(LABS):
    rows = PRES & (E.lab.to_numpy() == lab)
    ax = F.axes_in(fig, X0 + k * (wc + gc), y, wc, HC)
    im = heat(ax, cmed(ZA[rows]), [T[0], T[-1], AG[-1], AG[0]], v=VM)
    anat(ax, labels=(k == 0), size=4.6)
    frame(ax, 4.6)
    ax.axvline(0, color="#44484f", lw=0.4, alpha=0.7, zorder=4)
    ax.set_xticks([-40, 0, 40])
    if k == 2:
        ax.set_xlabel("ms from the event's peak", fontsize=5.8, labelpad=2)
    ax.set_title("%s · %d of %d" % (lab, per_lab[lab], tot_lab[lab]), fontsize=6.2, color=MCOL[lab],
                 weight="bold", pad=3)
y += HC + 0.42
F.note(fig, 0.5, y,
       "How an event is scored. At each CA1 contact (oriens, pyramidale, radiatum — above the dashed line; "
       "lacunosum-moleculare is left out because the perforant path puts a sink there in every event), the current "
       "source density's change at the event's peak from 10–20 ms before it, in units of how much that same "
       "change wanders at quiet moments (50–80 ms before events). The event's score is its deepest sink among "
       "those contacts. Broadband, 1-2-1 smoothed across contacts, ±3 ms in time; the two end contacts and "
       "bad contacts are not scored. Nothing about the dentate sinks goes into the score. Depth is each recording's "
       "own dentate V: upper DS2 sink 0, source 0.5, lower DS2 sink 1, so the two sinks line up across mice. Panels b and c are medians over events, so that a few huge steps at the top of a probe "
       "cannot paint the whole picture, blank where fewer than half the events have a contact; color ±%g "
       "there." % VM, 7.5, size=5.8)
pdf.savefig(fig, dpi=300)
fig.savefig(os.path.join(OUT, "CA1_clean_p1.png"), dpi=200)
plt.close(fig)

# ------------------------------------------------------------------ page 2: the call
BANDS = [(10, 99, "z ≥ 10"), (8, 10, "8–10"), (6, 8, "6–8"), (5, 6, "5–6"), (4, 5, "4–5"),
         (-99, 4, "< 4")]
BCOL = ["#0b2545", "#1f4e79", "#3d7ab8", "#8fb3d9", "#c2cbd6", "#dfe3e8"]
fig, y = F.page("z = 4.5 is the strictest cut that still gives every mouse at least %d brief CA1 sinks; the %d events whose "
                "CA1 trace stepped instead are set aside" % (int(per_lab.min()), n_step),
                "CA1, CLEAN · 2 · HOW THE CALL WAS MADE", 2)
y += 0.46
F.letter(fig, 0.5, y, "d", "By score band: the radiatum sink grows with the score; at 4–6 it is smaller and "
         "less often brief, so the cut trades purity for all five mice.", width=4.9)
F.letter(fig, 5.75, y, "e", "Who has it", width=2.3)
y += 0.12
HD = 2.4
ax = F.axes_in(fig, X0, y, 2.15, HD)
for (lo, hi, nm), c in zip(BANDS, BCOL):
    sel = ((E.ca1_z >= lo) & (E.ca1_z < hi)).to_numpy()
    prof = cmed(ZA[sel][:, :, T0])
    ax.plot(prof, AG, color=c, lw=1.2, label="%s  (n = %d)" % (nm, sel.sum()))
ax.axvline(0, color=F.FAINT, lw=0.5)
anat(ax)
ax.set_ylim(0.15, AG[0])
frame(ax)
ax.set_xlim(-9, 6)
ax.set_xlabel("median z at the event's peak", fontsize=5.8, labelpad=2)
ax.legend(fontsize=5.0, frameon=False, loc="upper left", handlelength=1.4, borderaxespad=0.3)
ax = F.axes_in(fig, X0 + 3.05, y, 1.45, HD)
shares = []
for k, ((lo, hi, nm), c) in enumerate(zip(BANDS, BCOL)):
    q = E[(E.ca1_z >= lo) & (E.ca1_z < hi)]
    s = 100.0 * (q.persist < 0.5).mean()
    shares.append(s)
    ax.barh(k, s, color=c, height=0.66)
    ax.text(s + 2, k, "%.0f%%" % s, va="center", fontsize=5.2, color=F.INK)
ax.axvline(50, color=F.SOFT, lw=0.6, ls=(0, (3, 2)))
ax.text(50, -0.65, "a coin flip", fontsize=5.0, color=F.SOFT, ha="center", va="bottom", clip_on=False)
ax.set_yticks(range(len(BANDS)))
ax.set_yticklabels([b[2] for b in BANDS], fontsize=5.2)
ax.set_ylim(len(BANDS) - 0.3, -0.6)
ax.set_xlim(0, 110)
ax.set_xticks([0, 50, 100])
frame(ax)
ax.set_xlabel("% whose CA1 sink is gone\n25–35 ms later (brief)", fontsize=5.8, labelpad=2)
# e: the table
ax = F.axes_in(fig, 5.75, y, 2.3, HD)
ax.axis("off")
COLS_E = [("DS", "DS"), ("BT", "BT"), ("IED", "IED"), ("all", "all"), ("step", "stepped")]
xs_e = [0.0, 0.2, 0.37, 0.54, 0.73, 0.92]
ax.text(xs_e[0], 1.0, "mouse", fontsize=5.4, color=F.SOFT, va="top", transform=ax.transAxes)
for j, (_c, w) in enumerate(COLS_E):
    ax.text(xs_e[j + 1], 1.0, w, fontsize=5.4, color=F.SOFT, va="top", ha="center", transform=ax.transAxes)
for i, lab in enumerate(LABS + ["all"]):
    q = E if lab == "all" else E[E.lab == lab]
    yy = 0.90 - i * 0.115
    ax.text(xs_e[0], yy, lab, fontsize=5.8, color=MCOL.get(lab, F.INK), weight="bold", va="top",
            transform=ax.transAxes)
    for j, (c, _w) in enumerate(COLS_E):
        if c == "step":
            txt = "%d" % q.step.sum()
        else:
            qq = q if c == "all" else q[q.kind == c]
            qq = qq[~qq.step]
            txt = "%d/%d" % (qq.present.sum(), len(qq))
        ax.text(xs_e[j + 1], yy, txt, fontsize=5.6, color=F.INK, va="top", ha="center", transform=ax.transAxes,
                weight=("bold" if c == "all" else "normal"))
ax.text(0.0, 0.90 - 6 * 0.115 - 0.02, "brief CA1 sinks / events, stepped events left out of each count", fontsize=5.0,
        color=F.SOFT, va="top", transform=ax.transAxes, wrap=True)
y += HD + 0.72

F.letter(fig, 0.5, y, "f", "One event at a time. Top: the strongest brief sinks from each mouse. Bottom: the "
         "strongest steps — CA1 changes at the event and stays changed, in stripes; there is no sink at the "
         "peak to see.", width=7.5)
y += 0.30
good = E[E.present].sort_values("ca1_z", ascending=False)
picks_g = []
for lab, nmax in (("m13", 2), ("m34", 2), ("m3", 2), ("m28", 1), ("m5", 1)):
    picks_g += list(good[good.lab == lab].head(nmax).index)
bad = E[E.step].sort_values("ca1_z", ascending=False)
picks_b = list(bad[bad.lab == "m28"].head(4).index) + list(bad[bad.lab == "m5"].head(2).index) + \
    list(bad[bad.lab == "m13"].head(1).index) + list(bad[bad.lab == "m34"].head(1).index)
wf, gf, HF = 0.79, 0.095, 1.6
for rr, picks in enumerate((picks_g, picks_b)):
    W_, H_ = fig.get_size_inches()
    fig.text(0.40 / W_, 1 - (y + rr * (HF + 0.42) + HF / 2) / H_, ["brief", "stepped"][rr], rotation=90,
             fontsize=6.4, weight="bold", color=F.INK, ha="center", va="center")
    for k, ix in enumerate(picks[:8]):
        r = E.loc[ix]
        ax = F.axes_in(fig, X0 + k * (wf + gf), y + rr * (HF + 0.42), wf, HF)
        im = heat(ax, ZA[ix], [T[0], T[-1], AG[-1], AG[0]], v=10)
        anat(ax, labels=(k == 0), size=4.4)
        frame(ax, 4.4)
        ax.axhline(r.ca1_u, color="#2ca02c", lw=0.6, zorder=6)
        ax.axvline(0, color="#44484f", lw=0.4, alpha=0.7, zorder=4)
        ax.set_xticks([-40, 0, 40])
        ax.set_title("%s %s %.0f s\nz %.1f" % (r.lab, r.kind, r.t_s, r.ca1_z), fontsize=5.0,
                     color=MCOL[r.lab], pad=2, linespacing=1.1)
y += 2 * HF + 0.42 + 0.34
F.note(fig, 0.5, y,
       "Green line: the contact that scored. Color ±10 z. Brief means the sink at that contact has fallen below "
       "half its peak 25–35 ms later. Above z = 6, %.0f–%.0f%% of high scores are brief; at 4–6 about "
       "half. Why 4.5: a sweep from 3 to 8 (ca1c_sweep.py) puts the effect on a plateau (within-mouse AUC 0.76-0.80 throughout); 4.5 is the strictest cut at which every mouse keeps at least %d brief sinks, so all five enter every "
       "within-mouse test. The price: at quiet moments, when nothing is happening, CA1 scores 4.5 or more about %s of the "
       "time, so in m28 (%d of %d events called) a good share of its calls could be noise. Of the %d steps, %d are "
       "m28's and %d m5's; they are put back both ways on page 3 as checks."
       % (min(shares[:3]), max(shares[:3]), int(per_lab.min()),
          ", ".join("%s %.0f%%" % (l, QUIET[l]) for l in LABS), per_lab["m28"], tot_lab["m28"],
          n_step, step_lab["m28"], step_lab["m5"]), 7.5, size=5.8)
y += 0.62
F.note(fig, 0.5, y,
       "Table e counts every event except the steps; the stepped column is those steps. Page 1 counts against all "
       "events, steps included.", 7.5, size=5.8)
pdf.savefig(fig, dpi=300)
fig.savefig(os.path.join(OUT, "CA1_clean_p2.png"), dpi=200)
plt.close(fig)

# ------------------------------------------------------------------ page 3: what predicts it
up = B.set_index("predictor").loc["up_sink_rel"]
lo_ = B.set_index("predictor").loc["lo_sink_rel"]
mvi = MV.set_index("predictor")
fig, y = F.page("Bigger DS2 sinks, more CA1 activity — the upper blade's sink most of all, and it holds with everything "
                "else in the model",
                "CA1, CLEAN · 3 · WHAT PREDICTS IT", 3)
y += 0.46
F.letter(fig, 0.5, y, "a", "The hypothesis, mouse by mouse: each event's DS2 sinks against the same mouse's median "
         "dentate spike. Filled: with CA1 activity; open: without.", width=7.5)
y += 0.36
HA3 = 1.75
YCLIP = (-0.5, 4.5)
for k, (col, nm) in enumerate((("up_sink_rel", "upper DS2 sink"), ("lo_sink_rel", "lower DS2 sink"))):
    ax = F.axes_in(fig, X0 + k * 3.55, y, 3.05, HA3)
    rng = np.random.default_rng(7)
    for i, lab in enumerate(LABS):
        q = S[S.lab == lab]
        for pres_, dx in ((False, -0.2), (True, 0.2)):
            v = q[q.present == pres_][col].to_numpy(float)
            v = v[np.isfinite(v)]
            xx = i + dx + rng.uniform(-0.1, 0.1, len(v))
            vc = np.clip(v, *YCLIP)
            if pres_:
                ax.scatter(xx, vc, s=8, color=MCOL[lab], edgecolor="white", linewidth=0.3, zorder=3)
            else:
                ax.scatter(xx, vc, s=4, facecolor="none", edgecolor=F.FAINT, linewidth=0.4, zorder=2)
            if len(v):
                ax.plot([i + dx - 0.15, i + dx + 0.15], [np.median(v)] * 2, color=F.INK, lw=1.3, zorder=4)
        a_, p_ = auc(q[q.present][col], q[~q.present][col])
        lbl = ("AUC %.2f\n%s" % (a_, F.pstr(p_))) if np.isfinite(a_) else ("%d with\ntoo few" % q.present.sum())
        ax.text(i, 1.01, lbl, transform=matplotlib.transforms.blended_transform_factory(ax.transData, ax.transAxes),
                ha="center", va="bottom", fontsize=5.0, color=F.INK if np.isfinite(a_) else F.SOFT, linespacing=1.1)
    ax.axhline(1, color=F.FAINT, lw=0.5, ls=(0, (2, 2)), zorder=1)
    ax.set_ylim(*YCLIP)
    ax.set_xlim(-0.6, len(LABS) - 0.4)
    ax.set_xticks(range(len(LABS)))
    ax.set_xticklabels(["%s\n%d of %d" % (l, (S.lab == l).mul(S.present).sum(), (S.lab == l).sum()) for l in LABS],
                       fontsize=5.0)
    frame(ax)
    ax.set_ylabel("%s\n× the mouse's median DS" % nm, fontsize=5.8, labelpad=2)
y += HA3 + 0.62
F.note(fig, X0, y - 0.18, "Black bars: medians. Dotted: the mouse's median dentate spike (1). Values past the "
       "axis are drawn at its edge. AUC: chance of a random event with CA1 activity having the bigger sink than "
       "one without, 0.5 = no difference.", 7.0, size=5.2)
y += 0.42

F.letter(fig, 0.5, y, "b", "Every candidate, every way of counting. Most size measures move with CA1 activity; "
         "timing and width do not.", width=7.5)
y += 0.40
NR = len(PRED)
RH = 0.19
HB3 = NR * RH
cx = [(2.2, 0.95), (3.95, 1.1), (5.9, 1.25)]


def rowband(ax):
    for j, (_c, _w, hyp) in enumerate(PRED):
        if hyp:
            ax.axhspan(j - 0.5, j + 0.5, color="#fdf0e4", zorder=0, lw=0)
    ax.set_ylim(NR - 0.5, -0.5)
    ax.set_yticks([])


tf = matplotlib.transforms
heads = ["pooled over events\nAUC", "within each mouse\nAUC (a dot per mouse)", "mouse fixed effects\nodds ratio per SD"]
for c_i, (xx, ww) in enumerate(cx):
    ax = F.axes_in(fig, xx, y, ww, HB3)
    rowband(ax)
    frame(ax, 4.8)
    for s in ("left", "right", "top"):
        ax.spines[s].set_visible(False)
    bt = tf.blended_transform_factory(ax.transAxes, ax.transData)
    ax.text(0.5, -0.75, heads[c_i], transform=bt, ha="center", va="bottom", fontsize=5.6, color=F.INK,
            weight="bold", linespacing=1.1)
    for j, r in enumerate(B.itertuples()):
        if c_i == 0:
            ax.plot(r.pooled_auc, j, "o", ms=3.4, color=F.INK, zorder=3)
            txt = F.pstr(r.pooled_p)
        elif c_i == 1:
            for lab_, a__ in zip(r.within_mice.split(), r.within_aucs.split()):
                ax.plot(float(a__), j, "o", ms=3.0, color=MCOL[lab_], zorder=3, mec="white", mew=0.3)
            ax.plot(r.within_auc_median, j, "|", ms=7, color=F.INK, mew=1.1, zorder=4)
            txt = "Stouffer %s" % F.pstr(r.within_stouffer_p)
        else:
            ax.plot([r.fe_or_lo, r.fe_or_hi], [j, j], color=F.INK, lw=0.8, zorder=2)
            ax.plot(r.fe_or_per_sd, j, "o", ms=3.4, color=F.INK, zorder=3)
            ax.plot(r.fe_or_per_sd_steps_as_present, j - 0.22, "^", ms=2.8, mfc="white", mec=F.SOFT, mew=0.5,
                    zorder=3)
            ax.plot(r.fe_or_per_sd_steps_as_absent, j + 0.22, "v", ms=2.8, mfc="white", mec=F.SOFT, mew=0.5,
                    zorder=3)
            txt = "%.2f, %s" % (r.fe_or_per_sd, F.pstr(r.fe_p))
        ax.text(1.03, j, txt, transform=bt, va="center", ha="left", fontsize=4.9, color=F.INK)
    if c_i < 2:
        ax.axvline(0.5, color=F.FAINT, lw=0.5, ls=(0, (2, 2)))
        ax.set_xlim(*((0.25, 0.85) if c_i == 0 else (0.25, 1.04)))
        ax.set_xticks([0.3, 0.5, 0.7] if c_i == 0 else [0.3, 0.5, 0.7, 0.9])
    else:
        ax.axvline(1, color=F.FAINT, lw=0.5, ls=(0, (2, 2)))
        ax.set_xscale("log")
        ax.set_xlim(0.45, 6.5)
        ax.set_xticks([0.5, 1, 2, 4])
        ax.set_xticklabels(["0.5", "1", "2", "4"])
        ax.minorticks_off()
    if c_i == 0:
        for j, (_c, w, hyp) in enumerate(PRED):
            ax.text(-0.06, j, w, transform=bt, ha="right", va="center", fontsize=5.6, color=F.INK,
                    weight=("bold" if hyp else "normal"))
y += HB3 + 0.30
from matplotlib.lines import Line2D  # noqa: E402
W_, H_ = fig.get_size_inches()
fig.legend(handles=[Line2D([], [], ls="", marker="o", ms=3.4, color=F.INK, label="the call (steps set aside)"),
                    Line2D([], [], ls="", marker="^", ms=3.0, mfc="white", mec=F.SOFT, label="steps counted as CA1 activity"),
                    Line2D([], [], ls="", marker="v", ms=3.0, mfc="white", mec=F.SOFT, label="steps counted as none")]
           + [Line2D([], [], ls="", marker="o", ms=3.0, color=MCOL[l], label=l) for l in ("m13", "m3", "m34")],
           loc="upper left", bbox_to_anchor=(X0 / W_, 1 - y / H_), ncol=6, frameon=False, fontsize=5.2,
           handletextpad=0.3, columnspacing=0.9, borderaxespad=0)
y += 0.48

F.letter(fig, 0.5, y, "c", "All at once: the upper DS2 sink keeps the most.", width=3.4)
F.letter(fig, 4.35, y, "d", "Reading", width=3.6)
y += 0.12
NM = len(MULTI)
ax = F.axes_in(fig, 1.85, y, 1.35, NM * 0.2)
bt = tf.blended_transform_factory(ax.transAxes, ax.transData)
WORD = {c: w for c, w, _h in PRED}
HYP = {c: h for c, _w, h in PRED}
for j, r in enumerate(MV.itertuples()):
    if HYP[r.predictor]:
        ax.axhspan(j - 0.5, j + 0.5, color="#fdf0e4", zorder=0, lw=0)
    ax.plot([r.lo, r.hi], [j, j], color=F.INK, lw=0.8)
    ax.plot(r.or_ if hasattr(r, "or_") else getattr(r, "_2"), j, "o", ms=3.4, color=F.INK, zorder=3)
    ax.text(-0.05, j, WORD[r.predictor], transform=bt, ha="right", va="center", fontsize=5.5, color=F.INK,
            weight=("bold" if HYP[r.predictor] else "normal"))
    ax.text(1.03, j, "%.2f, %s" % (getattr(r, "_2"), F.pstr(r.p)), transform=bt, ha="left", va="center",
            fontsize=4.9, color=F.INK)
ax.axvline(1, color=F.FAINT, lw=0.5, ls=(0, (2, 2)))
ax.set_xscale("log")
ax.set_xlim(0.2, 7)
ax.set_xticks([0.25, 0.5, 1, 2, 4])
ax.set_xticklabels(["0.25", "0.5", "1", "2", "4"])
ax.minorticks_off()
ax.set_ylim(NM - 0.5, -0.5)
ax.set_yticks([])
frame(ax, 4.8)
for s in ("left", "right", "top"):
    ax.spines[s].set_visible(False)
ax.set_xlabel("odds ratio per SD, mouse fixed effects", fontsize=5.6, labelpad=2)
n3 = ", ".join("%s %.2f" % (l, float(a)) for l, a in zip(up.within_mice.split(), up.within_aucs.split()))
n3l = ", ".join("%s %.2f" % (l, float(a)) for l, a in zip(lo_.within_mice.split(), lo_.within_aucs.split()))
amp = B.set_index("predictor").loc["amp_rel"]
hw_ = B.set_index("predictor").loc["hw"]
tt_ = B.set_index("predictor").loc["t_frac"]
yr = y - 0.02
yr += 0.10 + F.put(fig, 4.35, yr,
      "Mouse by mouse, upper DS2 sink, events with CA1 activity vs without: AUC %s (sign-flip over the %d mice %s, "
      "Stouffer %s). Lower sink: %s. With each mouse its own baseline, one within-mouse SD more upper DS2 sink "
      "multiplies the odds of CA1 activity by %.1f (95%% CI %.1f–%.1f, %s). No cutoff at all (CA1 score as "
      "a number, all %d events, steps in): within-mouse Spearman of the upper sink with the CA1 score %s; "
      "sign-flip %s."
      % (n3, up.within_n_mice, F.pstr(up.within_signflip_p), F.pstr(up.within_stouffer_p), n3l,
         up.fe_or_per_sd, up.fe_or_lo, up.fe_or_hi, F.pstr(up.fe_p), len(E),
         ", ".join("%s %.2f" % (l, r) for l, r in CONT["up_sink_rel"][0]), F.pstr(CONT["up_sink_rel"][1])),
      3.65, size=5.7)
yr += 0.10 + F.put(fig, 4.35, yr,
      "It is not only the DS2 sinks. Everything that measures how big the event is moves with CA1 activity: "
      "largest amplitude (within-mouse AUC %.2f), the source between the blades, fast power, and class (IEDs "
      "more than BTs, BTs more than DSs). Fit together (c), the upper sink keeps the most (%.1f, %s); amplitude "
      "and the l-m sink keep a little; the lower sink falls away; the source turns below 1, which is what "
      "overlapping measures of one current do and is not a finding by itself."
      % (amp.within_auc_median, mvi.loc["up_sink_rel", "or"], F.pstr(mvi.loc["up_sink_rel", "p"])), 3.65, size=5.7)
F.put(fig, 4.35, yr,
      "Not spill-over: the CA1 sink sits in radiatum (%d of %d), about two layers above the upper blade's sink, "
      "with lacunosum-moleculare between, and the CSD is local to a contact or two. Not timing or width: half-width "
      "(%.2f, %s) and time in the session (%.2f, %s) predict nothing. With the steps put back as CA1 activity the "
      "DS2-sink effects shrink but hold (upper sink %.1f, %s)."
      % (n_rad, n_pres, hw_.fe_or_per_sd, F.pstr(hw_.fe_p), tt_.fe_or_per_sd, F.pstr(tt_.fe_p),
         up.fe_or_per_sd_steps_as_present, F.pstr(up.fe_p_steps_as_present)), 3.65, size=5.7)
F.note(fig, 0.5, y + NM * 0.2 + 0.42,
       "Shaded rows: the hypothesis. Each predictor relative to the same mouse's median DS where it is a size; "
       "for the regressions, as within-mouse normal scores (rank, then normal quantile), so a mouse's scale and "
       "a few extreme ratios cannot drive a fit. Fixed effects drop a mouse with no CA1 activity. Raw P, no "
       "correction.", 3.4, size=5.0)
pdf.savefig(fig, dpi=300)
fig.savefig(os.path.join(OUT, "CA1_clean_p3.png"), dpi=200)
plt.close(fig)
pdf.close()
print("wrote", os.path.join(OUT, "CA1_clean.pdf"))
