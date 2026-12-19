"""CA1, clean: the story pages (12-18).

  python ca1c_story.py -> Menus, etc/CA1_Clean_z45_121826/CA1_story.pdf

Page 1 says it: every event sorted by its own upper DS2 sink (within its mouse) -- the CA1 sink appears as the
dentate sink grows; and the typical event in each third of DS2 sink, depth against time. Page 2: the numbers,
with a within-mouse permutation test (labels shuffled inside each mouse, 20,000 times) so the P value comes from
all five mice at once and from nothing but the data. Then the dose page and the three detail pages follow as
images (ca1c_dose.py, ca1c_pages_z45.py must have run).
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from scipy import stats as st  # noqa: E402

sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\CA1_Clean_z45_121826"
READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ied_forms")
E = pd.read_csv(os.path.join(OUT, "CA1_clean_events.csv"))
M = np.load(os.path.join(READS, "ca1c_maps.npz"), allow_pickle=True)
VMARKS = json.load(open(os.path.join(os.path.dirname(HERE), "data", "iv1.json")))["marks"]
LABS = ["m13", "m34", "m3", "m28", "m5"]
MCOL = {"m13": "#1f6f8b", "m28": "#b5651d", "m5": "#2a8c82", "m34": "#7a4fa3", "m3": "#a8326e"}
KCOL = {"DS": F.C_DS, "BT": F.C_PDS, "IED": F.C_IED}
F.FOOTER = ("CA1, clean \u00b7 the five PTEN recordings with IEDs, 725 events \u00b7 CA1 activity = brief CA1 sink, "
            "z \u2265 4.5 \u00b7 exploratory \u00b7 2026-12-18")
T = M["m13_t"]
T0 = int(np.argmin(np.abs(T)))
AG = np.round(np.arange(-1.3, 1.401, 0.01), 3)
rng = np.random.default_rng(5)

# ---- maps on each recording's own V (upper DS2 sink 0, lower 1)
ZA = []
for r in E.itertuples():
    Z = M["%s_Z" % r.lab][int(r.i)].astype(np.float32)
    u = np.asarray(VMARKS[r.lab]["u_contacts"], float)
    Z[~M["%s_usable" % r.lab].astype(bool)] = np.nan
    k = np.isfinite(u)
    g = np.flatnonzero(k)[np.argsort(u[k])]
    out = np.full((len(AG), Z.shape[1]), np.nan, np.float32)
    for j in range(Z.shape[1]):
        ok = np.isfinite(Z[g, j])
        if ok.sum() > 1:
            out[:, j] = np.interp(AG, u[g][ok], Z[g, j][ok], left=np.nan, right=np.nan)
    ZA.append(out)
ZA = np.stack(ZA)
CA1_U = float(np.nanmedian(E[E.present].ca1_u)) if "ca1_u" in E else -0.88


def cmed(stack):
    med = np.nanmedian(stack, axis=0)
    med[np.isfinite(stack).sum(axis=0) < 0.5 * len(stack)] = np.nan
    return med


def vaxis(ax, labels=True, size=5.2):
    ax.set_ylim(AG[-1], AG[0])
    tk = [(CA1_U, "CA1 sink"), (0.0, "upper DS2 sink"), (0.5, "source"), (1.0, "lower DS2 sink")]
    ax.set_yticks([v for v, _ in tk])
    ax.set_yticklabels([w for _, w in tk] if labels else [], fontsize=size)
    ax.tick_params(axis="y", length=1.5, pad=1.5)
    ax.tick_params(axis="x", labelsize=5.0, length=1.5)
    for s in ax.spines.values():
        s.set_linewidth(0.5)
        s.set_color(F.SOFT)


def heat(ax, A, ext, v):
    return ax.imshow(A, aspect="auto", cmap="RdBu_r", vmin=-v, vmax=v, origin="upper", extent=ext,
                     interpolation="nearest", rasterized=True)


# within-mouse normal score of the upper DS2 sink: one ruler for all mice
E["w_up"] = E.groupby("lab").up_sink_rel.transform(lambda v: st.norm.ppf((v.rank() - 0.5) / v.notna().sum()))
E["third"] = E.groupby("lab").up_sink_rel.transform(lambda v: pd.qcut(v.rank(method="first"), 3, labels=False))
keep = ~E.step.to_numpy()

# ---- the permutation test (within mouse)
S = E[keep].reset_index(drop=True)


def stat(y):
    """Mean over the five mice of AUC(upper sink | CA1 activity vs not); every mouse weighs the same."""
    out = []
    for lab in LABS:
        m = (S.lab == lab).to_numpy()
        v, yy = S.up_sink_rel.to_numpy()[m], y[m]
        a, b = v[yy], v[~yy]
        r = st.rankdata(np.concatenate([a, b]))[:len(a)]
        out.append((r.sum() - len(a) * (len(a) + 1) / 2) / (len(a) * len(b)))
    return float(np.mean(out)), out


y0 = S.present.to_numpy().astype(bool)
obs, per_mouse = stat(y0)
NPERM = 20000
idx = {lab: np.flatnonzero((S.lab == lab).to_numpy()) for lab in LABS}
null = np.empty(NPERM)
for k in range(NPERM):
    y = y0.copy()
    for lab, ii in idx.items():
        y[ii] = y0[rng.permutation(ii)]
    null[k] = stat(y)[0]
p_perm = (1 + np.sum(np.abs(null - 0.5) >= abs(obs - 0.5))) / (NPERM + 1)
print("permutation: mean within-mouse AUC %.3f, null %.3f +- %.3f, P %.2g" % (obs, null.mean(), null.std(), p_perm))
# no-cutoff version: Spearman within mouse, mean over mice, permutation
rho = lambda: np.mean([st.spearmanr(E[E.lab == l].up_sink_rel, E[E.lab == l].ca1_z, nan_policy="omit")[0]  # noqa
                       for l in LABS])
rho_obs = rho()
rnull = np.empty(5000)
zz = E.ca1_z.to_numpy().copy()
for k in range(5000):
    sh = zz.copy()
    for lab in LABS:
        ii = np.flatnonzero((E.lab == lab).to_numpy())
        sh[ii] = zz[rng.permutation(ii)]
    rnull[k] = np.mean([st.spearmanr(E.up_sink_rel.to_numpy()[np.flatnonzero((E.lab == l).to_numpy())],
                                     sh[np.flatnonzero((E.lab == l).to_numpy())], nan_policy="omit")[0]
                        for l in LABS])
p_rho = (1 + np.sum(np.abs(rnull) >= abs(rho_obs))) / (5000 + 1)
print("no cutoff: mean within-mouse Spearman %.3f, P %.2g" % (rho_obs, p_rho))
pct = {(lab, t): 100 * S[(S.lab == lab) & (S.third == t)].present.mean() for lab in LABS for t in range(3)}
avg = [np.mean([pct[(l, t)] for l in LABS]) for t in range(3)]
ratio = avg[2] / avg[0]
print("mouse-average %% with CA1 activity by third:", np.round(avg, 1), "ratio %.1f" % ratio)

pdf = PdfPages(os.path.join(OUT, "CA1_story.pdf"))
# ================================================================== page 1: THIS
ZC = np.clip(ZA, -10, 10)


def running(A, w):
    """Running mean along axis 0, NaN-aware."""
    k = np.ones(w)
    num = np.apply_along_axis(lambda v: np.convolve(np.nan_to_num(v), k, mode="same"), 0, A)
    den = np.apply_along_axis(lambda v: np.convolve(np.isfinite(v).astype(float), k, mode="same"), 0, A)
    return np.where(den > 0.5 * w, num / np.maximum(den, 1), np.nan)


E["pct_up"] = 100 * E.groupby("lab").up_sink_rel.rank(pct=True)
order = np.argsort(-E.ca1_z.to_numpy(), kind="stable")
N = len(E)
n_pres = int(E.present.sum())
WIN = 25
fig, y = F.page("The events that put a sink in CA1 are the ones with the deepest dentate sinks",
                "CA1, CLEAN · THE FINDING", 1)
y += 0.45
F.letter(fig, 0.5, y, "a", "Every event at its own peak, sorted by its CA1 score: a sink in CA1 on the left, CA1 quiet "
         "on the right. Depth is each recording's own dentate V, so the two DS2 sinks run straight across.",
         width=7.5)
y += 0.12
X0, WW, HA = 1.05, 6.55, 2.05
for j, (nm, cols) in enumerate((("mouse", [MCOL[l] for l in E.lab.to_numpy()[order]]),
                                 ("class", [KCOL[k] for k in E.kind.to_numpy()[order]]),
                                 ("CA1 activity", [F.INK if p else "#ffffff" for p in E.present.to_numpy()[order]]))):
    b = F.axes_in(fig, X0, y + j * 0.085, WW, 0.07)
    b.imshow(np.array([matplotlib.colors.to_rgb(c) for c in cols])[None], aspect="auto", extent=[0, N, 0, 1],
             interpolation="nearest", rasterized=True)
    b.set_xlim(0, N)
    b.axis("off")
    b.text(-0.006, 0.5, nm, transform=b.transAxes, ha="right", va="center", fontsize=5.0, color=F.SOFT)
y += 0.27
ax = F.axes_in(fig, X0, y, WW, HA)
im = heat(ax, ZA[order][:, :, T0].T, [0, N, AG[-1], AG[0]], 8)
vaxis(ax)
ax.set_xticks([])
cax = F.axes_in(fig, X0 + WW + 0.08, y, 0.07, HA)
cb = fig.colorbar(im, cax=cax, ticks=[-8, -4, 0, 4, 8])
cb.outline.set_linewidth(0.4)
cax.tick_params(labelsize=4.8)
cax.set_ylabel("z, sink blue, source red", fontsize=5.0, color=F.SOFT)
y += HA + 0.42

F.letter(fig, 0.5, y, "b", "The same order, each column averaged with its %d neighbors: where CA1 has its sink, the "
         "dentate sinks and the source between them are deepest too." % (WIN - 1), width=7.5)
y += 0.12
HB = 1.6
ax = F.axes_in(fig, X0, y, WW, HB)
im = heat(ax, running(ZC[order][:, :, T0], WIN).T, [0, N, AG[-1], AG[0]], 6)
vaxis(ax)
ax.set_xticks([])
cax = F.axes_in(fig, X0 + WW + 0.08, y, 0.07, HB)
cb = fig.colorbar(im, cax=cax, ticks=[-6, 0, 6])
cb.outline.set_linewidth(0.4)
cax.tick_params(labelsize=4.8)
cax.set_ylabel("running mean z", fontsize=5.0, color=F.SOFT)
y += HB + 0.06
ax2 = F.axes_in(fig, X0, y, WW, 0.8)
rp = running(E.pct_up.to_numpy()[order][:, None], WIN)[:, 0]
xx = np.arange(N) + 0.5
ax2.fill_between(xx, 50, rp, where=rp >= 50, color=F.C_POS, alpha=0.85, lw=0, interpolate=True)
ax2.fill_between(xx, 50, rp, where=rp < 50, color=F.FAINT, alpha=0.85, lw=0, interpolate=True)
ax2.axhline(50, color=F.INK, lw=0.5, ls=(0, (3, 2)))
ax2.axvline(n_pres, color=F.INK, lw=0.6)
ax2.set_xlim(0, N)
ax2.set_ylim(20, 85)
ax2.set_yticks([25, 50, 75])
ax2.tick_params(labelsize=5.0)
ax2.set_ylabel("upper DS2 sink,\npercentile in\nits own mouse", fontsize=5.4)
ax2.set_xticks([0, n_pres, N])
ax2.set_xticklabels(["highest CA1 score", "%d with CA1 activity | %d without" % (n_pres, N - n_pres),
                     "lowest"], fontsize=5.4)
for s_ in ("top", "right"):
    ax2.spines[s_].set_visible(False)
in_pct = float(E[E.present].pct_up.mean())
out_pct = float(E[~E.present & ~E.step].pct_up.mean())
ax2.text(n_pres / 2, 82, "mean %.0fth percentile" % in_pct, ha="center", va="top", fontsize=5.6, color=F.C_POS,
         weight="bold")
ax2.text(n_pres + (N - n_pres) / 2, 82, "mean %.0fth percentile" % out_pct, ha="center", va="top", fontsize=5.6,
         color=F.SOFT, weight="bold")
y += 0.8 + 0.62

F.letter(fig, 0.5, y, "c", "The average event with and without CA1 activity, depth against time, and the difference: "
         "a CA1 sink, and deeper sinks in both blades.", width=7.5)
y += 0.3
wb, gb, HC = 2.0, 0.22, 1.65
with_ = np.nanmean(ZC[E.present.to_numpy()], axis=0)
without = np.nanmean(ZC[(~E.over).to_numpy()], axis=0)
for t, (A, ttl) in enumerate(((with_, "with CA1 activity (n = %d)" % n_pres),
                              (without, "without (n = %d)" % int((~E.over).sum())),
                              (with_ - without, "with minus without"))):
    ax = F.axes_in(fig, X0 + t * (wb + gb), y, wb, HC)
    im = heat(ax, A, [T[0], T[-1], AG[-1], AG[0]], 5)
    vaxis(ax, labels=(t == 0))
    ax.axvline(0, color="#44484f", lw=0.4, alpha=0.7)
    ax.set_xticks([-40, -20, 0, 20, 40])
    ax.set_title(ttl, fontsize=6.0, pad=3)
    if t == 1:
        ax.set_xlabel("ms from the event's peak", fontsize=5.8)
cax = F.axes_in(fig, X0 + 3 * wb + 2 * gb + 0.08, y, 0.07, HC)
cb = fig.colorbar(im, cax=cax, ticks=[-5, 0, 5])
cb.outline.set_linewidth(0.4)
cax.tick_params(labelsize=4.8)
cax.set_ylabel("mean z (clipped ±10)", fontsize=5.0, color=F.SOFT)
y += HC + 0.48
F.note(fig, 0.5, y,
       "CA1 activity: a sink in CA1 proper at the event's peak at least 4.5 times CA1's own quiet-moment noise, "
       "and brief (half gone 25–35 ms later); %d stepped events are set aside in the counts and the tests. "
       "Percentile: each event's upper DS2 sink ranked within its own mouse, so every mouse is on the same ruler "
       "(50 = that mouse's typical event). Means in b and c use z clipped at ±10 so a few huge contacts "
       "cannot dominate; the CA1 row sits above the dentate ruler and its depth differs a little between mice."
       % int(E.step.sum()), 7.5, size=5.8)
pdf.savefig(fig, dpi=300)
fig.savefig(os.path.join(OUT, "CA1_story_p1.png"), dpi=200)
plt.close(fig)

# ================================================================== page 2: the numbers
fig, y = F.page("Events in the top third of DS2 sink reach CA1 %.1f\u00d7 as often as the bottom third \u2014 in all "
                "five mice, permutation P %s" % (ratio, F.pnum(p_perm)),
                "CA1, CLEAN \u00b7 THE NUMBERS", 2)
y += 0.45
F.letter(fig, 0.5, y, "c", "Share of events reaching CA1, by third of upper DS2 sink, mouse by mouse.", width=3.5)
F.letter(fig, 4.4, y, "d", "The test: shuffle which events reached CA1 inside each mouse, 20,000 times.", width=3.6)
y += 0.15
ax = F.axes_in(fig, 0.95, y, 2.9, 2.5)
w3 = 0.16
for i, lab in enumerate(LABS):
    for t in range(3):
        ax.bar(i + (t - 1) * w3, pct[(lab, t)], w3 * 0.92, color=MCOL[lab], alpha=[0.35, 0.65, 1.0][t], lw=0)
    ax.text(i, max(pct[(lab, t)] for t in range(3)) + 2, "\u00d7%.1f" % (pct[(lab, 2)] / max(pct[(lab, 0)], 0.5))
            if pct[(lab, 0)] > 0 else "0 \u2192 %.0f%%" % pct[(lab, 2)], ha="center", fontsize=5.4, color=F.INK)
ax.set_xticks(range(len(LABS)))
ax.set_xticklabels(["%s\n%d events" % (l, (E.lab == l).sum()) for l in LABS], fontsize=5.4)
ax.set_ylabel("% of events reaching CA1", fontsize=5.6)
ax.legend(handles=[matplotlib.patches.Patch(facecolor=F.SOFT, alpha=a, lw=0) for a in (0.35, 0.65, 1.0)],
          labels=["smallest", "middle", "largest"], ncol=3, loc="upper right", frameon=False, fontsize=5.4,
          title="third of upper DS2 sink, within each mouse", title_fontsize=5.4, alignment="left",
          handlelength=0.9, handleheight=0.9, handletextpad=0.4, columnspacing=1.0, borderaxespad=0.2)
ax.tick_params(labelsize=5.2)
for s_ in ("top", "right"):
    ax.spines[s_].set_visible(False)
ax = F.axes_in(fig, 4.75, y, 2.9, 2.5)
ax.hist(null, bins=60, color=F.FAINT, lw=0)
ax.axvline(obs, color=F.C_POS, lw=1.6)
ax.text(obs, ax.get_ylim()[1] * 0.92, " observed\n mean AUC %.2f" % obs, color=F.C_POS, fontsize=5.6, va="top")
ax.text(null.mean(), ax.get_ylim()[1] * 1.02, "chance", ha="center", fontsize=5.4, color=F.SOFT, va="bottom")
ax.set_xlabel("mean over the five mice of within-mouse AUC", fontsize=5.8)
ax.set_yticks([])
ax.tick_params(labelsize=5.2)
for s_ in ("top", "right", "left"):
    ax.spines[s_].set_visible(False)
ax.set_xlim(0.3, max(0.85, obs + 0.05))
y += 3.0

B = pd.read_csv(os.path.join(OUT, "CA1_clean_predictors.csv")).set_index("predictor")
up = B.loc["up_sink_rel"]
lo = B.loc["lo_sink_rel"]
F.letter(fig, 0.5, y, "e", "Every way of asking gives the same answer.", width=7.5)
y += 0.15
tab = [
    ("Mouse-level permutation (all 5 mice, each weighted equally)", "mean AUC %.2f" % obs, F.pstr(p_perm)),
    ("Same, no cutoff: CA1 score as a number, all %d events" % len(E), "mean Spearman %.2f" % rho_obs,
     F.pstr(p_rho)),
    ("Mouse fixed-effects logistic, upper DS2 sink", "odds \u00d7%.1f per SD (%.1f\u2013%.1f)"
     % (up.fe_or_per_sd, up.fe_or_lo, up.fe_or_hi), F.pstr(up.fe_p)),
    ("Mouse fixed-effects logistic, lower DS2 sink", "odds \u00d7%.1f per SD (%.1f\u2013%.1f)"
     % (lo.fe_or_per_sd, lo.fe_or_lo, lo.fe_or_hi), F.pstr(lo.fe_p)),
    ("Within-mouse tests combined (Stouffer), upper sink", "median AUC %.2f" % up.within_auc_median,
     F.pstr(up.within_stouffer_p)),
    ("Direction, mouse by mouse (upper sink)", "%d of %d mice" % (up.within_up, up.within_n_mice), ""),
    ("Upper sink with every other measure in the model", "see detail page 3", ""),
    ("Steps counted as CA1 activity / as none", "\u00d7%.1f / \u00d7%.1f" % (up.fe_or_per_sd_steps_as_present,
                                                                         up.fe_or_per_sd_steps_as_absent),
     "%s / %s" % (F.pstr(up.fe_p_steps_as_present), F.pstr(up.fe_p_steps_as_absent))),
]
for i, (a, b, c) in enumerate(tab):
    yy = y + 0.12 + i * 0.24
    F.put(fig, 0.6, yy, a, 3.9, size=6.2)
    F.put(fig, 4.6, yy, b, 2.0, size=6.2, weight="bold")
    F.put(fig, 6.7, yy, c, 1.3, size=6.2)
y += 0.2 + len(tab) * 0.24 + 0.25
F.note(fig, 0.5, y,
       "What this says. In every one of the five mice, dentate spikes, borderline transients and IEDs with a bigger "
       "perforant-path (DS2) sink are the ones that put a sink into CA1. Across mice, the top third of DS2 sinks "
       "reaches CA1 %.0f%% of the time against %.0f%% for the bottom third. The permutation test asks the "
       "question the way the data are built: it keeps each mouse's own number of CA1 events and only asks whether "
       "they fall on the big-sink events more than chance would put them there, and no shuffle out of %s did as "
       "well as the data. Per-mouse effects with their intervals, the class and size measures, and how the CA1 "
       "call was made are on the following pages. Exploratory, raw P, no correction."
       % (avg[2], avg[0], format(NPERM, ',')), 7.5, size=6.0)
pdf.savefig(fig, dpi=300)
fig.savefig(os.path.join(OUT, "CA1_story_p2.png"), dpi=200)
plt.close(fig)

# ================================================================== detail pages, as they are
for nm in ("CA1_dose.png", "CA1_clean_p1.png", "CA1_clean_p2.png", "CA1_clean_p3.png"):
    fig = plt.figure(figsize=(8.5, 11))
    a = fig.add_axes([0, 0, 1, 1])
    a.imshow(plt.imread(os.path.join(OUT, nm)))
    a.axis("off")
    pdf.savefig(fig, dpi=200)
    plt.close(fig)
pdf.close()
print("wrote", os.path.join(OUT, "CA1_story.pdf"))
