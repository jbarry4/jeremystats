"""PANEL J, THE TWO SINKS (12-18). Panel J's two "MML current" panels redone with no anatomy at all.

  python jx4_twosinks.py -> Menus, etc/Jeremy_Panel_J_TwoSinks_121826/{J_two_sinks.pdf, J_two_sinks_p*.png,
                                                                      J_two_sinks_events.csv, _mice.csv, _stats.csv}

THE DEFINITION (12-18, from Jeremy): nobody knows where the MML is to the accuracy a layer label implies. The only
thing the data give is the two largest sinks of the dentate spike. Those two sinks ARE "MML" now:
  per recording, the mean DS2 profile (CSD at the spike's peak, +-3 ms, less 10-20 ms before) over every contact;
  its deepest sink; then the deepest sink on the far side of a source (a positive stretch between them). The
  shallower of the two is the upper sink, the deeper one the lower sink. Each is read on its own contact and the
  contact either side. One ruler per recording, never moved event by event.

THE MEASURE. Per event, each sink = -(CSD at the peak, +-3 ms) less its 10-20 ms pre-event baseline, averaged over
the sink's three contacts. Recordings differ ~3-fold in gain (impedance, placement), so each is put in units of
its own background: the same statistic measured at quiet moments (t = -80 to -50 ms, each with its own baseline)
over that recording's dentate spikes, as a robust SD (1.4826 x MAD). 1 = one unit of the recording's own noise.
A check with raw amplitudes (control mean = 1) is in the stats table.

TWO LEVELS, as asked.
  MOUSE LEVEL  one number per mouse and class (the median over its events). Control DS (7 mice) against IED+ DS,
               BT and IED (5 mice): exact Mann-Whitney. IED+ DS against BT and against IED, the same 5 mice:
               exact sign-flip (with 5 mice the smallest P that exists is 0.0625).
  SPIKE LEVEL  every event its own point. The same comparisons over events: Mann-Whitney, events treated as
               independent (generous). Beside it, a mixed model with a random intercept per mouse, which asks the
               same question with events nested in mice.
The DS class is DS2 only (DS1, DS3 and untyped dentate spikes out, types from the pipeline's step 3). BTs and IEDs
are not dentate spikes and stay whole. One test per comparison, chosen before looking; raw P, no correction.
Reads %LOCALAPPDATA%/Jarvis/jmenu_reads (jx1_reads.py) and its sinks.pkl (jx2_sinks.py, for the DS types).
"""
import itertools
import json
import os
import pickle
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
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F  # noqa: E402

READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "jmenu_reads")
MENU = (r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc"
        r"\Jeremy_Menu_TightLayers_112726\code")
FROZEN_DIR = (r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN_CNO_Menu_112926\data"
              r"\pten_frozen\menu")
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\Jeremy_Panel_J_TwoSinks_121826"
os.makedirs(OUT, exist_ok=True)
PITCH_MM = 0.020
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
PK_MS, BASE = 3.0, (-20.0, -10.0)
NULL_T = (-80, -75, -70, -65, -60, -55, -50)
GROUPS = [("ctl", "DS", "Control\nDS"), ("ied", "DS", "IED+\nDS"), ("ied", "BT", "IED+\nBT"), ("ied", "IED", "IED+\nIED")]
GCOL = [F.C_CTL, F.C_DS, F.C_PDS, F.C_IED]
PAIRS = [(0, 1, "mw"), (0, 2, "mw"), (0, 3, "mw"), (1, 2, "pair"), (1, 3, "pair")]


def fill_rows(x, bad_rows):
    x = np.array(x, float, copy=True)
    n = x.shape[-2]
    good = np.array([i for i in range(n) if i not in bad_rows])
    for b in sorted(bad_rows):
        below, above = good[good < b], good[good > b]
        if below.size and above.size:
            g0, g1 = below[-1], above[0]
            w = (b - g0) / float(g1 - g0)
            x[..., b, :] = (1 - w) * x[..., g0, :] + w * x[..., g1, :]
        else:
            x[..., b, :] = x[..., (below[-1] if below.size else above[0]), :]
    return x


def csd_of(x):
    s = x.copy()
    s[..., 1:-1, :] = 0.25 * x[..., :-2, :] + 0.5 * x[..., 1:-1, :] + 0.25 * x[..., 2:, :]
    c = np.full_like(s, np.nan)
    c[..., 1:-1, :] = -(s[..., :-2, :] - 2 * s[..., 1:-1, :] + s[..., 2:, :]) / (PITCH_MM ** 2)
    return c


def two_sinks(prof):
    """The deepest sink, then the deepest sink on the far side of a source. Returns (upper, lower) rows."""
    p = prof.copy()
    ok = np.isfinite(p)
    idx = np.flatnonzero(ok)
    p = np.interp(np.arange(len(p)), idx, p[idx])
    mins = [i for i in range(1, len(p) - 1) if ok[i] and p[i] <= p[i - 1] and p[i] <= p[i + 1] and p[i] < 0]
    mins.sort(key=lambda i: p[i])
    first = mins[0]
    for j in mins[1:]:
        a, b = sorted((first, j))
        if np.max(p[a:b + 1]) > 0:
            return tuple(sorted((first, j)))
    raise RuntimeError("no second sink across a source")


TL = json.load(open(os.path.join(MENU, "tight_layers.json"), encoding="utf-8"))["mice"]
PROF = pickle.load(open(os.path.join(FROZEN_DIR, "profiles_ds.pkl"), "rb"))
S0 = pickle.load(open(os.path.join(READS, "sinks.pkl"), "rb"))["events"]
rows, maps, picks = [], {}, {}
for lab in CTL + IEDP:
    z = np.load(os.path.join(READS, "%s.npz" % lab), allow_pickle=True)
    fs = float(z["fs"])
    kind = z["kind"].astype(str)
    keep = np.isin(kind, ["DS", "BT", "IED"])
    kind = kind[keep]
    ev_t = z["ev_t"][keep].astype(float)
    bad_rows = [int(b) - 1 for b in z["bad"]]
    notch = fill_rows(z["notch"][keep].astype(float), bad_rows)
    band = fill_rows(z["band"][keep].astype(float), bad_rows)
    T = notch.shape[-1]
    t = (np.arange(T) - T // 2) / fs * 1000.0
    n = notch.shape[1]
    good = np.array([i not in bad_rows for i in range(n)])
    good[[0, n - 1]] = False
    s0 = S0[S0.lab == lab]
    assert len(s0) == len(kind) and np.allclose(s0.t.to_numpy(float), ev_t), lab
    dst = s0.dstype.to_numpy(int)
    ds2 = (kind == "DS") & (dst == 2)
    pk = np.abs(t) <= PK_MS
    bw = (t >= BASE[0]) & (t <= BASE[1])
    # polarity exactly as jx2 / j2_freq
    cb = csd_of(band)
    mine = np.nanmean(cb[kind == "DS"][:, :, pk].mean(axis=-1), axis=0)
    ref = PROF[("v6", lab)]["peak"]
    okp = np.isfinite(ref) & np.isfinite(mine) & good
    sign = 1.0 if np.corrcoef(ref[okp], mine[okp])[0, 1] >= 0 else -1.0
    del cb, band
    c = csd_of(notch) * sign
    del notch
    val = c[:, :, pk].mean(axis=-1) - c[:, :, bw].mean(axis=-1)              # events x contacts, sink negative
    prof = np.nanmean(val[ds2], axis=0)
    prof[~good] = np.nan
    up, lo = two_sinks(prof)
    picks[lab] = {"upper": int(up), "lower": int(lo), "U_old": TL[lab]["landmarks"]["U"],
                  "L_old": TL[lab]["landmarks"]["L"], "prof": prof}
    maps[lab] = np.nanmean(c[ds2] - c[ds2][:, :, bw].mean(axis=-1, keepdims=True), axis=0)
    out = {}
    for nm, r0 in (("upper", up), ("lower", lo)):
        rr = np.array([r for r in (r0 - 1, r0, r0 + 1) if 0 <= r < n and good[r]], int)
        tr = c[:, rr, :].mean(axis=1)                                          # events x time
        sink = -(tr[:, pk].mean(axis=-1) - tr[:, bw].mean(axis=-1))
        nul = []
        for tref in NULL_T:
            k = int(np.argmin(np.abs(t - tref)))
            b = (t >= tref - 20) & (t <= tref - 10)
            nul.append(-(tr[kind == "DS", k] - tr[kind == "DS"][:, b].mean(axis=-1)))
        nul = np.concatenate(nul)
        noise = 1.4826 * np.median(np.abs(nul - np.median(nul)))
        out[nm] = (sink, noise)
    del c
    for i in range(len(kind)):
        if kind[i] == "DS" and dst[i] != 2:
            continue
        rows.append({"lab": lab, "grp": "ctl" if lab in CTL else "ied", "kind": kind[i], "t": ev_t[i],
                     "up_raw": out["upper"][0][i], "lo_raw": out["lower"][0][i],
                     "up_z": out["upper"][0][i] / out["upper"][1], "lo_z": out["lower"][0][i] / out["lower"][1],
                     "up_noise": out["upper"][1], "lo_noise": out["lower"][1]})
    print("%-4s sinks at rows %d and %d (old landmarks %.1f, %.1f) | DS2 %d, BT %d, IED %d | noise %.0f, %.0f"
          % (lab, up, lo, picks[lab]["U_old"], picks[lab]["L_old"], ds2.sum(), (kind == "BT").sum(),
             (kind == "IED").sum(), out["upper"][1], out["lower"][1]), flush=True)
    picks[lab]["t"] = t

E = pd.DataFrame(rows)
E.to_csv(os.path.join(OUT, "J_two_sinks_events.csv"), index=False)
# raw check: each sink scaled so the control DS mouse-mean is 1
for s in ("up", "lo"):
    cm = E[(E.grp == "ctl") & (E.kind == "DS")].groupby("lab")["%s_raw" % s].median().mean()
    E["%s_rawc" % s] = E["%s_raw" % s] / cm

# ------------------------------------------------------------------ statistics
MEAS = [("up_z", "Upper sink"), ("lo_z", "Lower sink")]


def sel(D, g):
    grp, k, _w = GROUPS[g]
    return D[(D.grp == grp) & (D.kind == k)]


def mouse_vals(col):
    m = E.groupby(["lab", "grp", "kind"])[col].median().reset_index()
    return m


def signflip(d):
    d = np.asarray(d, float)
    obs = abs(d.mean())
    hits = sum(1 for s in itertools.product((-1, 1), repeat=len(d)) if abs((np.abs(d) * s).mean()) >= obs - 1e-12)
    return hits / 2.0 ** len(d)


def mouse_test(col, a, b, how):
    m = mouse_vals(col)
    A, Bv = sel(m, a), sel(m, b)
    if how == "mw":
        return float(st.mannwhitneyu(A[col], Bv[col], alternative="two-sided", method="exact").pvalue)
    j = A.set_index("lab")[col].to_frame("a").join(Bv.set_index("lab")[col].to_frame("b"), how="inner")
    return signflip(j.b - j.a)


def spike_test(col, a, b):
    A, Bv = sel(E, a)[col].dropna(), sel(E, b)[col].dropna()
    p_mw = float(st.mannwhitneyu(A, Bv, alternative="two-sided").pvalue)
    D = pd.concat([sel(E, a).assign(g=0), sel(E, b).assign(g=1)])[["lab", "g", col]].dropna()
    try:
        f = smf.mixedlm("%s ~ g" % col, D, groups=D["lab"]).fit(reml=True)
        p_mm = float(f.pvalues["g"])
    except Exception:                                        # noqa: BLE001
        p_mm = np.nan
    return p_mw, p_mm, len(A), len(Bv)


NPERM = 20000
RNG_P = np.random.default_rng(17)


def within_perm(col, a, b):
    """The paired comparisons, with the power the events carry and each mouse its own control: inside every IED+
    mouse, shuffle which of its events are DS and which are BT (or IED); statistic = the mean over the five mice of
    (that mouse's median BT minus its median DS), every mouse weighted the same. 20 000 shuffles."""
    ka, kb = GROUPS[a][1], GROUPS[b][1]
    per = []
    for lab in IEDP:
        q = E[(E.grp == "ied") & (E.lab == lab) & E.kind.isin([ka, kb])][["kind", col]].dropna()
        per.append((q[col].to_numpy(float), (q.kind == kb).to_numpy()))

    def stat(lbls):
        return float(np.mean([np.median(v[l]) - np.median(v[~l]) for (v, _l0), l in zip(per, lbls)]))

    obs = stat([l0 for _v, l0 in per])
    null = np.array([stat([RNG_P.permutation(l0) for _v, l0 in per]) for _k in range(NPERM)])
    p = (1 + np.sum(np.abs(null) >= abs(obs))) / (NPERM + 1)
    n_up = int(sum(np.median(v[l0]) > np.median(v[~l0]) for v, l0 in per))
    return obs, float(p), n_up


STATS = []
for col, nm in MEAS + [("up_rawc", "Upper sink, raw"), ("lo_rawc", "Lower sink, raw")]:
    for a, b, how in PAIRS:
        pm = mouse_test(col, a, b, how)
        p_mw, p_mm, na, nb = spike_test(col, a, b)
        eff, p_wp, n_up = within_perm(col, a, b) if how == "pair" else (np.nan, np.nan, np.nan)
        STATS.append({"measure": nm, "comparison": "%s vs %s" % (GROUPS[a][2].replace("\n", " "),
                                                                 GROUPS[b][2].replace("\n", " ")),
                      "a": a, "b": b, "mouse_test": "exact Mann-Whitney" if how == "mw" else "exact sign-flip",
                      "P_mouse": pm, "P_within_mouse_perm": p_wp, "within_effect": eff, "mice_up": n_up,
                      "P_mouse_main": pm if how == "mw" else p_wp,
                      "spike_n": "%d vs %d" % (na, nb), "P_spike_events": p_mw,
                      "P_spike_mixed": p_mm,
                      "median_a": float(sel(E, a)[col].median()), "median_b": float(sel(E, b)[col].median())})
        print("%-16s %-24s mouse %.4g | within-mouse perm %s (effect %.2f, %s of 5 up)"
              % (nm, STATS[-1]["comparison"], pm, "%.2g" % p_wp if np.isfinite(p_wp) else "-",
                 eff if np.isfinite(eff) else np.nan, n_up), flush=True)
SD = pd.DataFrame(STATS)
SD.to_csv(os.path.join(OUT, "J_two_sinks_stats.csv"), index=False)
MV = pd.concat([mouse_vals(c).rename(columns={c: "value"}).assign(measure=c) for c in
                ("up_z", "lo_z", "up_rawc", "lo_rawc")])
MV.to_csv(os.path.join(OUT, "J_two_sinks_mice.csv"), index=False)
pd.set_option("display.width", 220)
print(SD[["measure", "comparison", "P_mouse", "spike_n", "P_spike_events", "P_spike_mixed", "median_a",
          "median_b"]].round(4).to_string(index=False))

# ================================================================== pages
F.FOOTER = ("Jeremy menu panel J \u00b7 the two largest dentate-spike sinks, no layer labels \u00b7 7 control and 5 "
            "IED+ recordings \u00b7 exploratory, P values uncorrected \u00b7 2026-12-18")
pdf = PdfPages(os.path.join(OUT, "J_two_sinks.pdf"))


def ptxt(p):
    return F.pstr(p) if np.isfinite(p) else "P n/a"


def brackets(ax, ps, top, step):
    for lev, ((a, b, _h), p) in enumerate(zip(PAIRS, ps)):
        y = top + step * (lev + 0.6)
        ax.plot([a, a, b, b], [y - step * 0.18, y, y, y - step * 0.18], color=F.SOFT, lw=0.7)
        ax.text((a + b) / 2, y + step * 0.05, ptxt(p), ha="center", va="bottom", fontsize=5.4,
                color=F.C_POS if p < 0.05 else F.SOFT)
    return top + step * (len(PAIRS) + 0.9)


def style(ax, ylabel):
    ax.set_xticks(range(4))
    ax.set_xticklabels([g[2] for g in GROUPS], fontsize=5.8)
    ax.set_xlim(-0.6, 3.6)
    ax.set_ylabel(ylabel, fontsize=6.2)
    ax.tick_params(labelsize=5.4)
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)


# ---- page 1: where the two sinks were picked
LABS = CTL + IEDP
fig, y = F.page("\u201cMML\u201d is now the two largest sinks of each recording's own dentate spike \u2014 found "
                "from the data, no layer labels", "JEREMY MENU \u00b7 PANEL J \u00b7 THE TWO SINKS, PICKED", 1)
y += 0.4
F.note(fig, 0.5, y, "Each recording's mean DS2, depth against time (sink blue, source red; each map on its own "
       "scale). The deepest sink, then the deepest sink on the far side of a source: the two lines. Each sink is "
       "read on that contact and the contact either side. Contact rows counted from the top of the probe.",
       7.5, size=6.0)
y += 0.42
wm, hm, gx, gy = 1.62, 2.05, 0.3, 0.55
for k, lab in enumerate(LABS):
    r_, c_ = divmod(k, 4)
    ax = F.axes_in(fig, 0.75 + c_ * (wm + gx), y + r_ * (hm + gy), wm, hm)
    A = maps[lab]
    t_ = picks[lab]["t"]
    v = np.nanpercentile(np.abs(A[:, np.abs(t_) <= 30]), 99)
    ax.imshow(A, aspect="auto", cmap="RdBu_r", vmin=-v, vmax=v, origin="upper",
              extent=[t_[0], t_[-1], A.shape[0] - 0.5, -0.5], interpolation="nearest", rasterized=True)
    for nm, colr in (("upper", "#111111"), ("lower", "#111111")):
        ax.axhline(picks[lab][nm], color=colr, lw=0.8)
        ax.axhspan(picks[lab][nm] - 1.5, picks[lab][nm] + 1.5, color="#ffd400", alpha=0.18, lw=0)
    ax.set_xlim(-50, 50)
    ax.set_xticks([-40, 0, 40])
    ax.tick_params(labelsize=4.8, length=1.5)
    ax.set_title("%s \u00b7 %s \u00b7 rows %d, %d" % (lab, "control" if lab in CTL else "IED+",
                                                  picks[lab]["upper"], picks[lab]["lower"]),
                 fontsize=5.8, color=F.C_CTL if lab in CTL else F.C_POS, pad=2)
    if c_ == 0:
        ax.set_ylabel("contact", fontsize=5.4)
y += 3 * (hm + gy) + 0.05
moved = [abs(picks[l]["upper"] - picks[l]["U_old"]) for l in LABS] + \
    [abs(picks[l]["lower"] - picks[l]["L_old"]) for l in LABS]
F.note(fig, 0.5, y,
       "Against the old 'tight layers' landmarks the published panel was built around, the picked sinks sit a median "
       "%.1f contacts away (largest %.1f). The noise each recording is divided by: its own sink statistic at quiet "
       "moments, 50\u201380 ms before its dentate spikes." % (np.median(moved), np.max(moved)), 7.5, size=5.8)
pdf.savefig(fig, dpi=300)
fig.savefig(os.path.join(OUT, "J_two_sinks_p1.png"), dpi=200)
plt.close(fig)

# ---- page 2: mouse level and spike level
fig, y = F.page("Within the IED+ mice, BTs and IEDs carry bigger sinks than the same mice's dentate "
                "spikes; control and IED+ dentate spikes are the same size",
                "JEREMY MENU \u00b7 PANEL J \u00b7 THE TWO SINKS", 2)
y += 0.45
rng = np.random.default_rng(3)
for row, level in enumerate(("mouse", "spike")):
    F.letter(fig, 0.5, y, "ab"[row], ("Mouse level: one point per mouse (its median), lines join each IED+ "
                                      "mouse's classes. Within IED+: events shuffled inside each mouse."
                                      if level == "mouse" else
                                      "Spike level: every event its own point; bars are medians. P over events "
                                      "(treated as independent); the mixed model's P is in the table."), width=7.5)
    for k, (col, nm) in enumerate(MEAS):
        ax = F.axes_in(fig, 0.95 + k * 3.75, y + 0.18, 3.1, 3.0)
        if level == "mouse":
            m = mouse_vals(col)
            for g in range(4):
                q = sel(m, g)
                ax.scatter(np.full(len(q), g) + rng.uniform(-0.06, 0.06, len(q)), q[col], s=16, color=GCOL[g],
                           edgecolor="white", lw=0.4, zorder=3)
                ax.plot([g - 0.22, g + 0.22], [q[col].median()] * 2, color=F.INK, lw=1.6, zorder=4)
            for lab in IEDP:
                v = [sel(m, g).set_index("lab")[col].get(lab, np.nan) for g in (1, 2, 3)]
                ax.plot([1, 2, 3], v, color="#c98fb0", lw=0.6, zorder=2)
            vals = m[col]
            ps = [SD[(SD.measure == nm) & (SD.a == a) & (SD.b == b)].P_mouse_main.iloc[0] for a, b, _h in PAIRS]
        else:
            for g in range(4):
                q = sel(E, g)[col].dropna()
                ax.scatter(g + rng.uniform(-0.28, 0.28, len(q)), q, s=1.6, color=GCOL[g], alpha=0.35, lw=0,
                           zorder=2, rasterized=True)
                ax.plot([g - 0.3, g + 0.3], [q.median()] * 2, color=F.INK, lw=1.6, zorder=4)
            vals = E[col].dropna()
            ps = [SD[(SD.measure == nm) & (SD.a == a) & (SD.b == b)].P_spike_events.iloc[0] for a, b, _h in PAIRS]
        lo_v = float(np.nanpercentile(vals, 0.5 if level == "spike" else 0))
        hi_v = float(np.nanpercentile(vals, 99.5 if level == "spike" else 100))
        step = (hi_v - lo_v) * 0.085
        topy = brackets(ax, ps, hi_v, step)
        ax.set_ylim(min(0, lo_v) - step * 0.5, topy)
        style(ax, "%s, \u00d7 the recording's own noise" % nm.lower())
        if level == "spike":
            ax.set_xticklabels(["%s\nn %d" % (GROUPS[g][2], sel(E, g)[col].notna().sum()) for g in range(4)],
                               fontsize=5.6)
        ax.set_title(nm, fontsize=7, loc="left", pad=3, color=F.INK)
    y += 3.95
F.note(fig, 0.5, y - 0.2,
       "Mouse level. Control against IED+: exact Mann-Whitney over mouse medians (7 against 5; it can reach P 0.0025, "
       "so it is not floored — these P values are large because the groups overlap). IED+ DS against BT and IED: "
       "a within-mouse permutation. Inside each of the five IED+ mice, which events are DS and which are BT (or IED) "
       "is shuffled 20,000 times; the statistic is the mean over the five mice of (that mouse's median BT minus its "
       "median DS), every mouse weighted the same. Each mouse is its own control and every event counts, so it is "
       "not stuck at 0.0625 the way a sign-flip over five mouse medians is (that P is in the table). It speaks for "
       "these five mice. Spike level: Mann-Whitney over events; generous, because events from one mouse are not "
       "independent. DS = DS2 only.", 7.5, size=5.8)
pdf.savefig(fig, dpi=300)
fig.savefig(os.path.join(OUT, "J_two_sinks_p2.png"), dpi=200)
plt.close(fig)

# ---- page 3: every P value
fig, y = F.page("Every P value, both levels, and the raw-amplitude check", "JEREMY MENU \u00b7 PANEL J \u00b7 "
                "THE TWO SINKS, NUMBERS", 3)
y += 0.4
cols_x = [0.5, 1.55, 2.95, 3.85, 4.65, 5.45, 6.4, 7.2]
heads = ["measure", "comparison", "medians", "P mouse", "P within\nmouse", "events", "P spike", "P mixed"]
for x_, h in zip(cols_x, heads):
    F.put(fig, x_, y, h, 1.4, size=6.0, weight="bold", color=F.SOFT)
y += 0.22
last = None
for r in SD.itertuples():
    if r.measure != last and last is not None:
        y += 0.1
    last = r.measure
    cells = [r.measure, r.comparison, "%.2f \u2192 %.2f" % (r.median_a, r.median_b), ptxt(r.P_mouse),
             (("%s, %d/5" % (ptxt(r.P_within_mouse_perm), r.mice_up)) if np.isfinite(r.P_within_mouse_perm)
              else "\u2013"), r.spike_n, ptxt(r.P_spike_events), ptxt(r.P_spike_mixed)]
    for j, (x_, cval) in enumerate(zip(cols_x, cells)):
        p_ = [None, None, None, r.P_mouse, r.P_within_mouse_perm, None, r.P_spike_events, r.P_spike_mixed][j]
        hit = p_ is not None and np.isfinite(p_) and p_ < 0.05
        F.put(fig, x_, y, cval, 1.4, size=5.6, color=(F.C_POS if hit else F.INK))
    y += 0.19
y += 0.2
F.note(fig, 0.5, y,
       "Medians: the group medians, events pooled (the measure's own units). 'Upper sink' and 'Lower sink' rows: each sink in units of its "
       "recording's own quiet-moment noise. 'raw' rows: the plain CSD amplitude, scaled so the control DS mouse-mean "
       "is 1 \u2014 this keeps each recording's gain in. P mouse: one number per mouse (Mann-Whitney 7 vs 5, or the "
       "sign-flip over 5, floor 0.0625). P within mouse: events shuffled inside each IED+ mouse, 20,000 times, with "
       "how many of the five mice go the same way (the smallest P it can report is 5.0e-05). P spike: Mann-Whitney "
       "over events. P mixed: the same events, a random intercept per mouse (REML). Magenta: below 0.05. Raw P, no "
       "correction.", 7.5, size=5.8)
pdf.savefig(fig, dpi=300)
fig.savefig(os.path.join(OUT, "J_two_sinks_p3.png"), dpi=200)
plt.close(fig)
pdf.close()
print("wrote", os.path.join(OUT, "J_two_sinks.pdf"))
