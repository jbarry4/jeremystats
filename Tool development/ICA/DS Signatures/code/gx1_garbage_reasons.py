"""GX 1 (12-15). Why step 4 marked DSs as garbage, reason by reason, and what a control (WT) DS looks like that the same
flag lets through. Figures + facts for the garbage-reasons deck (gx2_deck.js).

  python gx1_garbage_reasons.py   -> %LOCALAPPDATA%/Jarvis/deckbuild/gx/*.png, gx_facts.json

Runs step 4's own code (pipe1b_remove.py, up to where it writes), so the flags are exactly the step-4 flags.
Reasons, each DS counted once, in this order:
  DS3          step 3 could not decide (posterior between 0.2 and 0.8)
  sinks: where a DS1/DS2 whose sink on either blade sits at a distance from its own granule layer that fewer than 5% of
               the control DSs of its type have (the absolute-um problem: probe placement or a real shift)
  sinks: shape a DS1/DS2 whose sinks sit at control distances, but whose shape still matches its type's template worse
               than 95% of the template controls' own DSs
  cells        a DS1 busier than 99% of the template controls' DS1s, or a DS2 quieter than 99% of their DS2s
m6 is left out (12-14 decision).
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
src = open(os.path.join(HERE, "pipe1b_remove.py"), encoding="utf-8").read().split("save, js = {}, dict(")[0]
G = {"__file__": os.path.join(HERE, "pipe1b_remove.py"), "__name__": "p1b"}
exec(compile(src, "pipe1b_remove.py", "exec"), G)
PR, TY, TPL, cos, REF, OUTW = (G[k] for k in ("PR", "TY", "TPL", "cos", "REF", "OUTW"))
FLOOR, ZHI1, ZLO2, own, zs = G["FLOOR"], G["ZHI1"], G["ZLO2"], G["own"], G["zs"]
E4 = G["E4"]

CTL = ["m26", "m61", "m60", "m59", "m22", "m21", "m2"]
PTEN = ["m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"]
LABS = CTL + PTEN
OUT = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "deckbuild", "gx")
os.makedirs(OUT, exist_ok=True)
BLUE, ORANGE, INK, SOFT, GREY = "#1F6FEB", "#E07B00", "#12241B", "#4C5C55", "#9AA3A0"
RC = {"DS3": "#1A9E77", "where": "#7B3294", "shape": "#B07CC6", "cells": "#555555"}
RW = {"DS3": "undecided (DS3)", "where": "sinks: sit at another distance", "shape": "sinks: another shape",
      "cells": "cells: fire like the other type"}
C_CTL, C_PTEN = "#6B7A72", "#C0392B"
plt.rcParams.update({"font.size": 10, "font.family": "Arial", "axes.spines.top": False, "axes.spines.right": False})
n = OUTW.size


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=220, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)


def sinkpos(P):
    """outward distance (um) of the sink (most negative CSD) on each blade; nan where the blade is missing"""
    up, lo = P[:, :n][:, ::-1], P[:, n:]
    out = []
    for B in (up, lo):
        ok = np.isfinite(B).any(1)
        k = np.nanargmin(np.where(np.isfinite(B), B, np.inf), axis=1)
        out.append(np.where(ok, OUTW[k], np.nan))
    return out[0], out[1]


# ---------------------------------------------------------------- per-DS reasons
D = {}
for l in LABS:
    P, z = PR[l]
    t = TY[l]
    c1, c2 = cos(P, TPL[l][1]), cos(P, TPL[l][2])
    match = np.where(t == 1, c1, c2)
    far_s = ((t == 1) & (c1 < FLOOR[1])) | ((t == 2) & (c2 < FLOOR[2]))
    far_c = ((t == 1) & (z > ZHI1)) | ((t == 2) & (z < ZLO2))
    su, sl = sinkpos(P)
    D[l] = dict(P=P, z=z, t=t, match=match, far_s=far_s, far_c=far_c, su=su, sl=sl, pB=E4["pB|" + l])

# control range of sink distance per type and blade: the span of the controls' own medians, widened by one contact
# (20 um) each side. Mouse medians, not single DSs, because the question is whether the whole mouse sits elsewhere.
RANGE = {}
for k in (1, 2):
    for b in ("su", "sl"):
        meds = []
        for l in CTL:
            v = D[l][b][D[l]["t"] == k]
            v = v[np.isfinite(v)]
            if v.size >= 3:
                meds.append(np.median(v))
        RANGE[(k, b)] = (float(min(meds)) - 20.0, float(max(meds)) + 20.0)

for l in LABS:
    d = D[l]
    t = d["t"]
    out_where = np.zeros(t.size, bool)
    for k in (1, 2):
        m = t == k
        for b in ("su", "sl"):
            lo, hi = RANGE[(k, b)]
            x = d[b]
            out_where |= m & np.isfinite(x) & ((x < lo) | (x > hi))
    reason = np.full(t.size, "", object)
    reason[t == 3] = "DS3"
    s = (t != 3) & d["far_s"]
    reason[s & out_where] = "where"
    reason[s & ~out_where] = "shape"
    reason[(t != 3) & ~d["far_s"] & d["far_c"]] = "cells"
    d["reason"] = reason
    d["out_where"] = out_where

R = ["DS3", "where", "shape", "cells"]
counts = {l: {r: int((D[l]["reason"] == r).sum()) for r in R} for l in LABS}
for l in LABS:
    counts[l]["n"] = int(D[l]["t"].size)
    counts[l]["also_cells"] = int(((D[l]["reason"] == "where") | (D[l]["reason"] == "shape")).astype(bool)
                                  .__and__(D[l]["far_c"]).sum())
tot = {g: {r: sum(counts[l][r] for l in grp) for r in R + ["n"]} for g, grp in (("CTL", CTL), ("PTEN", PTEN))}
print(json.dumps(tot))
for l in LABS:
    print(l, counts[l])

# ---------------------------------------------------------------- fig 1: overview
fig, ax = plt.subplots(figsize=(11, 4.6))
x = np.arange(len(LABS)) + np.array([0] * len(CTL) + [0.8] * len(PTEN))
bot = np.zeros(len(LABS))
for r in R:
    v = np.array([100 * counts[l][r] / counts[l]["n"] for l in LABS])
    ax.bar(x, v, bottom=bot, color=RC[r], width=0.72, label=RW[r], lw=0)
    bot += v
for xi, l, b in zip(x, LABS, bot):
    k = sum(counts[l][r] for r in R)
    ax.text(xi, b + 1.2, "%d" % k, ha="center", fontsize=8.5, color=SOFT)
ax.set_xticks(x)
ax.set_xticklabels(LABS)
for tl, l in zip(ax.get_xticklabels(), LABS):
    tl.set_color(C_CTL if l in CTL else C_PTEN)
ax.set_ylabel("% of the mouse's DSs marked garbage")
ax.set_ylim(0, 105)
ax.text(np.mean(x[:len(CTL)]), 101, "controls (WT)", ha="center", color=C_CTL, fontweight="bold")
ax.text(np.mean(x[len(CTL):]), 101, "PTEN knockouts", ha="center", color=C_PTEN, fontweight="bold")
ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(0.0, 0.93), fontsize=9)
save(fig, "gx_overview.png")


# ---------------------------------------------------------------- blade profile helper
def blade(ax, v, **kw):
    v = v / np.linalg.norm(np.nan_to_num(v))
    ax.plot(v[:n][::-1], -OUTW, **kw)
    kw.pop("label", None)
    ax.plot(v[n:], OUTW, **kw)


def frame(ax, title):
    ax.axhline(0, color="#BBB", lw=0.8, ls=(0, (2, 2)))
    ax.axvline(0, color="#DDD", lw=0.6)
    ax.set_ylim(OUTW[-1], -OUTW[-1])
    ax.set_xticks([])
    ax.set_title(title, loc="left", fontsize=10.5, fontweight="bold")
    ax.set_yticks([-400, -200, 0, 200, 400])
    ax.set_yticklabels(["400", "200", "granule\nlayers", "200", "400"])
    ax.text(ax.get_xlim()[0] if False else -0.02, -380, "upper blade, µm outward", fontsize=8, color=SOFT,
            transform=ax.get_yaxis_transform(), ha="right") if False else None


def typical(l, mask):
    idx = np.where(mask)[0]
    if idx.size == 0:
        return None
    m = D[l]["match"][idx]
    return int(idx[np.argsort(m)[idx.size // 2]])


EX = {}

# ---------------------------------------------------------------- fig 2: sinks at another distance
fig = plt.figure(figsize=(13, 5.2))
gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 1.5], wspace=0.35)
a0, a1, a2 = (fig.add_subplot(gs[i]) for i in range(3))
lp = "m28"
ep = typical(lp, (D[lp]["reason"] == "where") & D[lp]["far_s"])
lw_ = "m60"
ew = typical(lw_, (D[lw_]["t"] == 2) & (D[lw_]["reason"] == ""))
for ax, (l, e, col, ttl) in zip((a0, a1), ((lw_, ew, C_CTL, "WT DS2 that passes (%s)" % lw_),
                                            (lp, ep, C_PTEN, "PTEN DS2 flagged (%s)" % lp))):
    blade(ax, TPL[l][2], color=ORANGE, lw=3, alpha=0.45, label="DS2 template (m26, m61, m60)")
    blade(ax, D[l]["P"][e], color=col, lw=1.8, label="this DS (match %.2f)" % D[l]["match"][e])
    frame(ax, ttl)
    ax.legend(frameon=False, fontsize=8, loc="lower left", bbox_to_anchor=(0, -0.2))
a0.set_ylabel("µm outward from each blade's granule layer\n(upper blade up, lower blade down)")
EX["where"] = dict(wt=[lw_, ew, float(D[lw_]["match"][ew])], pten=[lp, ep, float(D[lp]["match"][ep])],
                   pten_sink=[float(D[lp]["su"][ep]), float(D[lp]["sl"][ep])], wt_sink=[float(D[lw_]["su"][ew]), float(D[lw_]["sl"][ew])])
# right: every mouse's DS2 upper-blade sink distance vs the control range
for i, l in enumerate(LABS):
    v = D[l]["su"][D[l]["t"] == 2]
    v = v[np.isfinite(v)]
    jit = (np.random.default_rng(i).random(v.size) - 0.5) * 0.5
    a2.scatter(np.full(v.size, i) + jit, v, s=3, color=C_CTL if l in CTL else C_PTEN, alpha=0.35, lw=0)
    a2.plot([i - 0.3, i + 0.3], [np.median(v)] * 2, color=INK, lw=1.4)
lo, hi = RANGE[(2, "su")]
a2.axhspan(lo, hi, color=C_CTL, alpha=0.1, zorder=0)
a2.text(len(LABS) - 0.5, hi + 6, "control mice's medians, ±1 contact", ha="right", fontsize=8, color=C_CTL)
a2.set_xticks(range(len(LABS)))
a2.set_xticklabels(LABS, rotation=60, fontsize=8.5)
for tl, l in zip(a2.get_xticklabels(), LABS):
    tl.set_color(C_CTL if l in CTL else C_PTEN)
a2.set_ylabel("upper-blade DS2 sink, µm out from its granule layer")
a2.set_title("Each DS2's upper-blade sink, every mouse", loc="left", fontsize=10.5, fontweight="bold")
save(fig, "gx_where.png")

# ---------------------------------------------------------------- fig 3: sinks with another shape
fig = plt.figure(figsize=(13, 5.2))
gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 1.5], wspace=0.35)
a0, a1, a2 = (fig.add_subplot(gs[i]) for i in range(3))
lp = "m33"
ep = typical(lp, D[lp]["reason"] == "shape")
kp = int(D[lp]["t"][ep])
lw_ = "m26"
ew = typical(lw_, (D[lw_]["t"] == kp) & (D[lw_]["reason"] == ""))
col_t = BLUE if kp == 1 else ORANGE
for ax, (l, e, col, ttl) in zip((a0, a1), ((lw_, ew, C_CTL, "WT DS%d that passes (%s)" % (kp, lw_)),
                                            (lp, ep, C_PTEN, "PTEN DS%d flagged (%s)" % (kp, lp)))):
    blade(ax, TPL[l][kp], color=col_t, lw=3, alpha=0.45, label="DS%d template" % kp)
    blade(ax, D[l]["P"][e], color=col, lw=1.8, label="this DS (match %.2f)" % D[l]["match"][e])
    frame(ax, ttl)
    ax.legend(frameon=False, fontsize=8, loc="lower left", bbox_to_anchor=(0, -0.2))
a0.set_ylabel("µm outward from each blade's granule layer\n(upper blade up, lower blade down)")
EX["shape"] = dict(wt=[lw_, ew, float(D[lw_]["match"][ew])], pten=[lp, ep, float(D[lp]["match"][ep])], type=kp)
bins = np.linspace(-0.4, 1.0, 36)
for k, col in ((1, BLUE), (2, ORANGE)):
    pass
wt = np.concatenate([D[l]["match"][D[l]["t"] == 2] for l in CTL])
pt = np.concatenate([D[l]["match"][D[l]["t"] == 2] for l in PTEN])
a2.hist(wt, bins=bins, density=True, color=C_CTL, alpha=0.45, label="control DS2s (%d)" % wt.size)
a2.hist(pt, bins=bins, density=True, histtype="step", color=C_PTEN, lw=1.6, label="PTEN DS2s (%d)" % pt.size)
a2.axvline(FLOOR[2], color=ORANGE, ls="--", lw=1.6)
a2.text(FLOOR[2] - 0.02, a2.get_ylim()[1] * 0.85, "floor %.2f\n(worse than 95%% of\nm26/m61/m60's own)" % FLOOR[2],
        ha="right", fontsize=8, color=ORANGE)
a2.set_xlabel("match to the DS2 template (cosine; 1 = same shape)")
a2.set_ylabel("share of DSs (density)")
a2.legend(frameon=False, fontsize=8.5, loc="upper left")
a2.set_title("Every DS2's match, WT vs PTEN", loc="left", fontsize=10.5, fontweight="bold")
save(fig, "gx_shape.png")

# ---------------------------------------------------------------- fig 4: cells
fig, (a0, a1) = plt.subplots(1, 2, figsize=(13, 4.8), gridspec_kw=dict(wspace=0.25))
for ax, k, thr, ttl, col in ((a0, 1, ZHI1, "DS1s: flagged when the cells fire like a DS2", BLUE),
                             (a1, 2, ZLO2, "DS2s: flagged when the cells stay quiet like a DS1", ORANGE)):
    for i, l in enumerate(LABS):
        v = D[l]["z"][D[l]["t"] == k]
        if v.size == 0:
            continue
        jit = (np.random.default_rng(i + 9).random(v.size) - 0.5) * 0.5
        bad = (v > thr) if k == 1 else (v < thr)
        ax.scatter(np.full(v.size, i) + jit, v, s=7 if k == 1 else 3, lw=0, alpha=0.6,
                   color=np.where(bad, "#111", C_CTL if l in CTL else C_PTEN))
    ax.axhline(thr, color=col, ls="--", lw=1.5)
    ax.text(len(LABS) - 0.4, thr + (0.3 if k == 1 else -0.3), "line: %s than 99%% of m26/m61's %s" %
            ("busier" if k == 1 else "quieter", "DS1s" if k == 1 else "DS2s"), ha="right",
            va="bottom" if k == 1 else "top", fontsize=8, color=col)
    ax.set_xticks(range(len(LABS)))
    ax.set_xticklabels(LABS, rotation=60, fontsize=8.5)
    for tl, l in zip(ax.get_xticklabels(), LABS):
        tl.set_color(C_CTL if l in CTL else C_PTEN)
    ax.set_title(ttl, loc="left", fontsize=10.5, fontweight="bold")
a0.set_ylabel("cells' firing beyond what the DS's size predicts\n(z within the recording; black = flagged)")
save(fig, "gx_cells.png")

# ---------------------------------------------------------------- fig 5: DS3
fig, ax = plt.subplots(figsize=(11, 4.2))
for i, l in enumerate(LABS):
    p = D[l]["pB"]
    p = p if p.ndim == 1 else p[:, 0]
    jit = (np.random.default_rng(i + 3).random(p.size) - 0.5) * 0.5
    mid = (p > 0.2) & (p < 0.8)
    ax.scatter(np.full(p.size, i) + jit, p, s=4, lw=0, alpha=0.5,
               color=np.where(mid, RC["DS3"], C_CTL if l in CTL else C_PTEN))
ax.axhspan(0.2, 0.8, color=RC["DS3"], alpha=0.08)
ax.text(len(LABS) - 0.4, 0.5, "DS3 band: neither type at 80%", ha="right", va="center", fontsize=8.5, color=RC["DS3"])
ax.set_xticks(range(len(LABS)))
ax.set_xticklabels(LABS)
for tl, l in zip(ax.get_xticklabels(), LABS):
    tl.set_color(C_CTL if l in CTL else C_PTEN)
ax.set_ylabel("step 3's certainty that\nthe DS is a DS1")
save(fig, "gx_ds3.png")
pB_note = {l: [float(np.min(D[l]["pB"] if D[l]["pB"].ndim == 1 else D[l]["pB"][:, 0])),
               int(((D[l]["pB"] > 0.2) & (D[l]["pB"] < 0.8)).sum()) if D[l]["pB"].ndim == 1 else None] for l in LABS}

# ---------------------------------------------------------------- facts
def rng(vals):
    return [float(np.min(vals)), float(np.max(vals))]


cells_ds1 = {l: dict(n=int((D[l]["t"] == 1).sum()), flagged=int(((D[l]["t"] == 1) & (D[l]["z"] > ZHI1)).sum()),
                     zmax=float(D[l]["z"][D[l]["t"] == 1].max()) if (D[l]["t"] == 1).any() else None) for l in LABS}
cells_ds2 = {l: dict(n=int((D[l]["t"] == 2).sum()), flagged=int(((D[l]["t"] == 2) & (D[l]["z"] < ZLO2)).sum())) for l in LABS}
su_med = {l: float(np.nanmedian(D[l]["su"][D[l]["t"] == 2])) for l in LABS}
sl_med = {l: float(np.nanmedian(D[l]["sl"][D[l]["t"] == 2])) for l in LABS}
match_med = {l: float(np.median(D[l]["match"][D[l]["t"] == 2])) for l in LABS}
facts = dict(counts=counts, tot=tot, floor=FLOOR, zhi1=ZHI1, zlo2=ZLO2,
             range={"%d%s" % k: v for k, v in RANGE.items()}, examples=EX, cells_ds1=cells_ds1, cells_ds2=cells_ds2,
             su_med=su_med, sl_med=sl_med, match_med=match_med, pB=pB_note)
json.dump(facts, open(os.path.join(OUT, "gx_facts.json"), "w"), indent=1, default=float)
print(json.dumps({k: facts[k] for k in ("floor", "zhi1", "zlo2", "range", "examples")}, indent=0, default=float))
print("su_med", {l: round(v) for l, v in su_med.items()})
print("sl_med", {l: round(v) for l, v in sl_med.items()})
print("match_med", {l: round(v, 2) for l, v in match_med.items()})
print("cells_ds1", cells_ds1)
print("cells_ds2", {l: v["flagged"] for l, v in cells_ds2.items()})
print("pB", pB_note)
