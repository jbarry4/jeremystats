"""B, C, D (poster Finalizing v1): the three dentate spike stories of the Tight-border story menu (2026-11-29,
KCNT1_DS_10Mice_IED_112826/story/KCNT1_DS_Story_Menu_Tight_bars_fixed_112926.pdf), redrawn at print size in the poster's look.
The user (JeremyDraft comment on the old "Where discharges start" card): "Replace this part with the 3 new stories ... use the
figures that best fit here."

Every number comes from the menu's own code (kstory_tight.py: the same events, the same fits), so the poster and the menu
agree to the digit:
  events   every DS of the Tight KCNT1 IED border (contacts 42 and 43 rebuilt; no IED taken out of the pool), 9 mice
           (2 WT, 4 Het, 3 Hom); a tenth (WT, 10 DS) is below the 20-DS floor and in no test or figure
  spike level, the main test   every DS, the mouse as a random effect: a linear mixed model (REML, the best converged fit of
           four optimizers), or a binomial one for a yes/no per DS (adaptive Gauss-Hermite); genotype pairs and gene dose by
           t with mice minus fixed effects degrees of freedom
  bars     comparison intervals from that same fit (Goldstein-Healy, solved exactly for the three pairs): two bars do not
           overlap exactly when that pair's P < 0.05, so the bars and the brackets always agree
  mice     Spearman with gene dose over the nine mice, exact P over all 1,260 relabelings
  B  Story 1, place: the DS's current sink reaches the outer molecular layer more often with gene dose
  C  Story 2, power: the rise of fast activity after each DS is gone in Hom mice
  D  Story 3, shape: the DS gets briefer with gene dose; its size and fast power do not change
Writes B_story1.png, C_story2.png, D_story3.png and stories_numbers.json (the numbers the captions quote) to the assets.

  python fig_stories.py"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.environ.get("FV2_ASSETS", os.path.normpath(os.path.join(HERE, "..", "..", "Finalizing_v2_assets")))
KROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", "KCNT1_DS_10Mice_IED_112826"))
sys.path.insert(0, os.path.join(KROOT, "code", "story"))
os.environ["KSTORY_OUT"] = os.path.join(OUTDIR, "_menu_scratch")          # the menu module never writes here: only imported
import kstory_tight as KT  # noqa: E402
import b4data as BD  # noqa: E402

sys.path.insert(0, HERE)
import style as S  # noqa: E402
import matplotlib.ticker as mticker  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

GORD = ("WT", "Het", "Hom")
TESTED, GENO = KT.TESTED, KT.GENO
NMICE = {g: sum(GENO[l] == g for l in TESTED) for g in GORD}
GC = S.GENO
OML_C, MML_C, IML_C = "#F7D2BD", "#F6C9CE", "#FBE4E6"     # the dentate's thirds, as in the circuit figure (fig_dg.py)
NUM = {}
W = 15.0                    # every story figure spans the card (in)
# fv5 (the user, on v4: "figure A is needlessly compressed, give it more room, you can reduce the size of the P statements ...
# this applies everywhere"; "give the figure more room to breathe, those p values are crushing it"): the P statements at
# S.PSIZE, so the line of numbers is shorter and the axes start higher and run taller
AY, AH = 0.45, 1.70         # the axes' top and height (in): the letter and a line of numbers, then the panel
H = 2.78
S4_EXTRA = float(os.environ.get("FV2_S4_EXTRA", "0.3"))     # fv5: Figure 7 this much taller (its C and D's brackets)
DS_C, BT_C, IED_C = "#2F6DB5", "#C39BD3", "#D62728"   # fv4: the PTEN poster's classes; BT a light lilac, apart from Hom's dark purple


def pstr(p):
    return KT.pq(p)


def peq(p):
    """'P = 0.015' or 'P < 0.0001'."""
    s = pstr(p)
    return "P " + s if s.startswith("<") else "P = " + s


# ================================================================================================ the panels
def letter(fig, x, k, title=None, sub=None):
    """Finalizing v2 (the user: PTEN's "capital letters and a classic figure description"): a panel's capital letter, and
    beside it a line of its numbers (soft); what the panel shows is said in the figure's legend on the poster, not here."""
    S.letter(fig, x, 0.0, k.upper())
    if sub:
        S.text_at(fig, x + 0.36, 0.07, KT.um(sub), fontsize=S.PSIZE, color=S.SOFT, linespacing=1.1)


def brackets(ax, items, lo, hi, fs=S.PSIZE, pad_lo=0.08):
    """pair brackets above the data for every pair with P < 0.05, 'stars P = ...' over each, laid out in physical units (rows
    never touch whatever the data range), shortest span lowest; sets the y limits to make their room. Returns the top of the
    data (where tick labels may go)."""
    sig = sorted([(min(a, b), max(a, b), p) for a, b, p in items if p is not None and np.isfinite(p) and p < 0.05],
                 key=lambda s: s[1] - s[0])
    rows, assign = [], []
    for x0, x1, _p in sig:
        r = 0
        while r < len(rows) and not all(x1 + 0.1 < a0 or x0 - 0.1 > a1 for a0, a1 in rows[r]):
            r += 1
        if r == len(rows):
            rows.append([])
        rows[r].append((x0, x1))
        assign.append(r)
    Hin = ax.get_position().height * ax.figure.get_size_inches()[1]
    row = (fs * 1.15 + 5.0) / 72.0                    # fv5: tighter rows for the smaller P statements
    gap, head = 0.07, 0.02
    span = (hi - lo) or abs(hi) or 1.0
    ymin = lo - pad_lo * span
    need = (len(rows) * row + gap + head) if rows else 0.06
    D = (hi - ymin) / max(0.3, 1.0 - need / Hin)
    per_in = D / Hin
    tick = 3.5 / 72.0 * per_in
    y1 = hi + (gap + 3.5 / 72.0) * per_in
    for (x0, x1, p), r in zip(sig, assign):
        ins = 0.06 * (len(rows) - 1 - r)
        x0, x1 = x0 + ins, x1 - ins
        yb = y1 + r * row * per_in
        ax.plot([x0, x0, x1, x1], [yb - tick, yb, yb, yb - tick], color=S.INK, lw=1.0, clip_on=False, solid_capstyle="butt")
        ax.text((x0 + x1) / 2, yb + 1.5 / 72.0 * per_in, "%s %s" % (KT.stars(p), peq(p)), ha="center", va="bottom", fontsize=fs,
                color=S.INK)
    ax.set_ylim(ymin, ymin + D)
    return hi + 0.04 * span


DOT = 8.0         # a mouse's dot (pt)


def dots_and_bars(ax, xg, ys, est, color):
    """the mice as dots left of the genotype's tick (a small one-sided swarm, in points), its mean and comparison interval right."""
    W_in = ax.get_position().width * ax.figure.get_size_inches()[0]
    H_in = ax.get_position().height * ax.figure.get_size_inches()[1]
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    px, py = (x1 - x0) / (W_in * 72), (y1 - y0) / (H_in * 72)
    placed = []
    for v in sorted(ys):                                  # three places side by side, all inside the genotype's own column
        best, best_d = None, -1.0
        for xo in (-9.5, -9.5 + 0.7 * DOT, -9.5 - 0.7 * DOT):
            d_ = min([np.hypot(xo - a, (v - b) / py) for a, b in placed] or [1e9])
            if d_ >= 0.75 * DOT:
                best = xo
                break
            if d_ > best_d:
                best, best_d = xo, d_
        placed.append((best, v))
    ax.scatter([xg + a * px for a, _b in placed], [b for _a, b in placed], s=DOT ** 2, color=color, edgecolor="white", lw=0.7,
               zorder=4)
    e, lo, hi = est
    ax.errorbar([xg + 7.5 * px], [e], yerr=[[e - lo], [hi - e]], fmt="o", ms=9, mfc=color, mec=S.INK, mew=1.1, ecolor=S.INK,
                elinewidth=1.7, capsize=4.5, capthick=1.5, zorder=6)


def geno_x(ax, unit="mice", n=None):
    """the genotypes, coloured, each with its count under it; the unit is named under WT only (fv2: '2,107 DS' under every
    genotype ran into its neighbour)."""
    ax.set_xticks(range(3))
    n = n or NMICE
    ax.set_xticklabels(["%s\n%s" % (g, ("{:,} %s" % unit).format(n[g]) if g == "WT" else "{:,}".format(n[g])) for g in GORD])
    for tl, g in zip(ax.get_xticklabels(), GORD):
        tl.set_color(GC[g])
    ax.tick_params(axis="x", length=0, pad=5)


def geno_panel(fig, x, w, per_event, ylabel, how="median", log=False, scale=1.0, ref=None, yfmt=None):
    """one panel, one framework (the menu's geno_panel at print size): dots = each mouse (its median DS, or its % of DS);
    circle and bar = the genotype's mean and comparison interval from the spike-level model; brackets = that model's pair
    tests. Returns the numbers for the panel's line (gene dose, the mice's Spearman)."""
    ax = S.ax_at(fig, x, AY, w, AH)
    per = {l: np.asarray(per_event[l], float) for l in TESTED if l in per_event}
    per = {l: v[np.isfinite(v)] for l, v in per.items()}
    vals = {l: (float(np.median(v)) if how == "median" else 100.0 * float(np.mean(v))) for l, v in per.items() if v.size}
    if how == "share":
        est, mi = KT.glmm_binom(per)
    else:
        mi = KT.mixed(per, log=log)
        est = KT.cell_bars(mi, back=np.exp if log else None, scale=scale)
    ax.set_xlim(-0.55, 2.55)
    ys = list(vals.values()) + [v for g in GORD for v in est[g][1:]]
    lo, hi = min(ys), max(ys)
    top = brackets(ax, [(GORD.index(a), GORD.index(b), mi.get(a + "_" + b)) for a, b in (("WT", "Het"), ("WT", "Hom"), ("Het", "Hom"))],
                   lo, hi)
    for k, g in enumerate(GORD):
        dots_and_bars(ax, k, [vals[l] for l in TESTED if GENO[l] == g and l in vals], est[g], GC[g])
    if ref is not None:
        ax.axhline(ref, color=S.FAINT, lw=1.0, zorder=0)
    y0 = ax.get_ylim()[0]
    top_t = min(max(top, hi + 0.12 * (hi - lo)), 100.0) if how == "share" else top
    tk = mticker.MaxNLocator(nbins=4, steps=[1, 2, 2.5, 5, 10]).tick_values(y0, top_t)
    ax.set_yticks([t_ for t_ in tk if y0 <= t_ <= top_t + 1e-9])
    if yfmt:
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(yfmt))
    geno_x(ax)
    ax.set_ylabel(ylabel)
    r_, p_ = KT.exact_rho(vals)
    words = "gene dose %s · mice ρ %+.2f, %s" % (peq(mi.get("dose")), r_, peq(p_))
    return ax, mi, vals, (r_, p_), est, words


def violins(ax, per_mouse, ylabel, clip=None, logmodel=False):
    """every DS of each genotype as a violin (its IQR bar and median), brackets from the spike-level model's pair tests."""
    mi = KT.mixed(per_mouse, log=logmodel)
    df = KT.ES.frame(per_mouse)
    data = [df.value[df.geno == g].values for g in GORD]
    if clip:
        data = [np.clip(d, clip[0], clip[1]) for d in data]
    vp = ax.violinplot(data, positions=range(3), widths=0.8, showextrema=False)
    for b, g in zip(vp["bodies"], GORD):
        b.set_facecolor(GC[g]); b.set_edgecolor("none"); b.set_alpha(0.45)
    for i, d in enumerate(data):
        q1, q2, q3 = np.percentile(d, [25, 50, 75])
        ax.plot([i, i], [q1, q3], color=S.INK, lw=3.2, solid_capstyle="butt", zorder=4)
        ax.scatter([i], [q2], s=46, color="white", edgecolor=S.INK, lw=1.1, zorder=5)
    lo, hi = min(np.min(d) for d in data), max(np.max(d) for d in data)
    ax.set_xlim(-0.6, 2.6)
    brackets(ax, [(GORD.index(a), GORD.index(b), mi.get(a + "_" + b)) for a, b in (("WT", "Het"), ("WT", "Hom"), ("Het", "Hom"))],
             lo, hi, pad_lo=0.03)
    geno_x(ax, "DS", {g: int((df.geno == g).sum()) for g in GORD})
    ax.set_ylabel(ylabel)
    return mi


def ecdf(ax, per_mouse, grid, xlabel, ylabel):
    """each mouse's cumulative distribution (thin) and each genotype's mean of its mice (thick, 95% band from redrawing the mice)."""
    rng = np.random.RandomState(2)
    for g in GORD:
        C = []
        for l in TESTED:
            if GENO[l] != g:
                continue
            x = np.asarray(per_mouse.get(l, []), float)
            x = x[np.isfinite(x)]
            if x.size < 10:
                continue
            C.append(np.searchsorted(np.sort(x), grid, side="right") / x.size)
            ax.plot(grid, C[-1], color=GC[g], lw=0.9, alpha=0.6, zorder=2)
        C = np.array(C)
        if len(C) > 1:
            boots = np.array([C[rng.randint(0, len(C), len(C))].mean(axis=0) for _ in range(1000)])
            ax.fill_between(grid, np.percentile(boots, 2.5, axis=0), np.percentile(boots, 97.5, axis=0), color=GC[g], alpha=0.16, lw=0,
                            zorder=1)
        ax.plot(grid, C.mean(axis=0), color=GC[g], lw=3.0, zorder=3)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_ylim(0, 1.01)
    ax.set_xlim(grid[0], grid[-1])
    ax.set_yticks([0, 0.5, 1.0])
    ax.set_yticklabels(["0", "0.5", "1"])


def geno_legend(ax, loc, lw=3.0):
    """WT / Het / Hom (with their mice) as a small line legend."""
    hs = [Line2D([0], [0], color=GC[g], lw=lw) for g in GORD]
    ax.legend(hs, ["%s (%d)" % (g, NMICE[g]) for g in GORD], loc=loc, fontsize=S.SMALL + 0.5, handlelength=1.3, handletextpad=0.5,
              labelspacing=0.25, borderaxespad=0.3, frameon=False)


def save(fig, name):
    S.save(fig, os.path.join(OUTDIR, name))
    print("wrote", name)


# ================================================================================================ B: Story 1, place
def story1():
    T, V = BD.spill(KT.MAIN)
    fig = S.figure(W, H)
    # a: the genotypes' mean CSD profiles by depth
    letter(fig, 0.0, "a", "The average DS, by depth", "mean ± SE of the mice")
    a = S.ax_at(fig, 1.05, AY, 1.75, AH)
    # Finalizing v2: the molecular layer in two (outer, middle), as in Figures 1B and 2B (the user: "Remove IML from this. Just
    # split the difference between OML and MML")
    a.axhspan(1.3, 2.2, color=OML_C, zorder=0, lw=0)
    a.axhspan(0.0, 1.3, color=MML_C, zorder=0, lw=0)
    a.axvline(0, color=S.FAINT, lw=1.0, zorder=1)
    ends = {}
    for g in GORD:
        P_ = np.array([T[l]["mean_profile"] for l in TESTED if GENO[l] == g])
        m = np.nanmean(P_, axis=0)
        se = np.nanstd(P_, axis=0) / np.sqrt(len(P_))
        ends[g] = KT.zero_cross(m, V)
        a.fill_betweenx(V, m - se, m + se, color=GC[g], alpha=0.2, lw=0, zorder=2)
        a.plot(m, V, color=GC[g], lw=2.6, zorder=3 + GORD.index(g))
        # fv5 (the user: "we don't need that triangle, it's at the 0 line, try something more subtle and no need to have a
        # label for it"): a small dot where the genotype's curve crosses zero, i.e. where its sink ends
        a.plot([0.0], [ends[g]], marker="o", ms=5.5, color=GC[g], mec="white", mew=0.8, zorder=9, clip_on=False)
    a.set_ylim(-0.45, 2.2); a.set_xlim(-1.12, 0.9)
    a.set_yticks([0, 1, 2]); a.set_xticks([-1, 0, 0.5]); a.set_xticklabels(["−1", "0", "0.5"])
    a.set_xlabel("CSD at the DS peak")
    a.set_ylabel("Depth from the\ngranule layer", labelpad=7)
    a.text(0.02, 1.02, "← sink", transform=a.transAxes, fontsize=S.SMALL + 0.5, color="#2171B5", fontweight="bold", va="bottom")
    a.text(0.98, 1.02, "source →", transform=a.transAxes, fontsize=S.SMALL + 0.5, color="#CB181D", fontweight="bold", va="bottom",
           ha="right")
    for v_, t_, bold in ((1.75, "outer\nmolecular\nlayer", True), (0.65, "middle", False)):
        a.text(1.04, v_, t_, transform=a.get_yaxis_transform(), fontsize=S.SMALL + 0.5, color=S.INK if bold else S.SOFT, va="center",
               ha="left", fontweight="bold" if bold else "normal", linespacing=1.0)
    # b: the share of DS reaching the outer layer (every DS a yes / no: still a sink at depth 1.4)
    reach = {l: (T[l]["at14"][np.isfinite(T[l]["at14"])] < 0).astype(float) for l in TESTED}
    bx, mib, vb, rpb, estb, wb = geno_panel(fig, 4.95, 1.75, reach, "DS whose sink reaches\nthe outer layer (%)", how="share")
    letter(fig, 4.0, "b", "Reaching the outer layer", wb)
    # c: whole distributions, each mouse
    letter(fig, 7.75, "c", "Where each DS's sink ends", "thin: each mouse · thick: genotype mean")
    c = S.ax_at(fig, 8.65, AY, 2.45, AH)
    c.axvspan(1.3, 2.0, color=OML_C, zorder=0, lw=0)
    ecdf(c, {l: T[l]["reach_all"] for l in TESTED}, np.linspace(1.0, 2.0, 201), "Depth where the sink ends", "Share of the\nmouse's DS")
    c.set_xticks([1.0, 1.25, 1.5, 1.75, 2.0]); c.set_xticklabels(["1", "1.25", "1.5", "1.75", "2"])
    c.text(1.65, 1.02, "outer molecular layer", transform=c.get_xaxis_transform(), fontsize=S.SMALL + 0.5, color=S.INK,
           fontweight="bold", va="bottom", ha="center")
    geno_legend(c, "upper left")
    # d: spike level, every DS
    d = S.ax_at(fig, 12.4, AY, 2.55, AH)
    per_reach = {l: T[l]["reach_all"] for l in TESTED}
    mid = violins(d, per_reach, "Depth where\nthe sink ends", clip=(1.0, 2.0))
    d.axhspan(1.3, 2.0, color=OML_C, zorder=0, lw=0)
    d.set_yticks([1.0, 1.5, 2.0]); d.set_yticklabels(["1", "1.5", "2"])
    letter(fig, 11.45, "d", "Every DS", "gene dose %s (every DS)" % peq(mid.get("dose")))
    save(fig, "B_story1.png")
    upu = BD.um_per_unit()
    NUM["s1"] = {"share": {g: [estb[g][0], estb[g][1], estb[g][2]] for g in GORD}, "share_mice": vb,
                 "share_p": {k: mib.get(k) for k in ("dose", "WT_Het", "WT_Hom", "Het_Hom")}, "share_rho": rpb,
                 "ends": ends, "ends_p": {k: mid.get(k) for k in ("dose", "WT_Het", "WT_Hom", "Het_Hom")},
                 "um_per_unit": upu, "n_ds": {g: int(sum(T[l]["n"] for l in TESTED if GENO[l] == g)) for g in GORD}}


# ================================================================================================ C: Story 2, power
def story2():
    z = BD.tf()
    FR, TB = z["freqs"], z["tb"]
    E = BD.evar(KT.MAIN)
    BANDS7 = KT.BANDS7
    per = {b: {l: E["%s|%s_near" % (l, b)] for l in TESTED} for b, _w in BANDS7}
    mix_all = {b: KT.mixed(per[b]) for b, _w in BANDS7}
    est_all = {b: KT.cell_bars(mix_all[b]) for b, _w in BANDS7}
    fig = S.figure(W, H)
    MAY = AY + 0.25                                         # the maps sit lower: their windows and names above them
    MAH = AH - 0.25
    # a: time-frequency maps, each genotype (each mouse against its own 150-50 ms before the DS, then the genotypes' median)
    keep = FR >= 20
    B_ = (TB >= -150) & (TB <= -50)
    A_ = (TB >= 50) & (TB <= 150)
    gm = (FR >= 30) & (FR <= 60)
    maps, after = {}, {}
    for g in GORD:
        Ms = []
        for l in TESTED:
            if GENO[l] == g and l + "|map" in z.files:
                m = z[l + "|map"]
                Ms.append(m - m[:, B_].mean(axis=1, keepdims=True))
        Ms = np.array(Ms)
        maps[g] = np.median(Ms, axis=0) if len(Ms) > 2 else Ms.mean(axis=0)
        after[g] = float(maps[g][np.ix_(gm, A_)].mean())
    letter(fig, 0.0, "a", "Power around the DS", "black bars: the windows compared, before and after · striped: the DS itself")
    f0 = FR[keep][0]
    MW, MG = 1.55, 0.14
    for k, g in enumerate(GORD):
        ax = S.ax_at(fig, 0.95 + k * (MW + MG), MAY, MW, MAH)
        im = ax.pcolormesh(TB, FR[keep], maps[g][keep], cmap="RdBu_r", vmin=-0.6, vmax=0.6, shading="nearest", rasterized=True)
        ax.add_patch(Rectangle((-60, f0 * 0.9), 120, 400, facecolor="#dcdfe5", alpha=0.75, lw=0, zorder=3))
        ax.add_patch(Rectangle((-60, f0 * 0.9), 120, 400, facecolor="none", edgecolor="#8f96a3", hatch="////", lw=0, alpha=0.6, zorder=3))
        ax.axvline(0, color=S.INK, lw=1.0, ls=(0, (3, 2)), zorder=4)
        ax.set_yscale("log"); ax.set_ylim(f0 * 0.97, 255)
        ax.set_yticks([25, 50, 100, 200]); ax.set_yticklabels(["25", "50", "100", "200"] if k == 0 else [])
        ax.minorticks_off()
        ax.set_xticks([-200, 0, 200])
        if k == 1:
            ax.set_xlabel("Time from the DS (ms)")
        if k == 0:
            ax.set_ylabel("Frequency (Hz)")
        tr = ax.get_xaxis_transform()
        for x0, x1, lab, col in ((-150, -50, "before", S.INK), (-50, 50, "DS", S.SOFT), (50, 150, "after", S.INK)):
            ax.plot([x0 + 8, x1 - 8], [1.05, 1.05], transform=tr, color=col, lw=3.0 if lab != "DS" else 1.4, solid_capstyle="butt",
                    clip_on=False)
        for s_ in ax.spines.values():
            s_.set_visible(True); s_.set_linewidth(0.8); s_.set_color("#8E99A6")
        S.text_at(fig, 0.95 + k * (MW + MG), MAY - 0.36, "%s (%d)" % (g, NMICE[g]), fontsize=S.NOTE + 0.5, color=GC[g],
                  fontweight="bold")
    cax = S.ax_at(fig, 0.95 + 3 * MW + 2 * MG + 0.1, MAY + 0.08, 0.1, MAH - 0.16)
    cb = fig.colorbar(im, cax=cax, ticks=[-0.5, 0, 0.5])
    cb.ax.set_yticklabels(["−0.5", "0", "+0.5"], fontsize=S.SMALL)
    cb.outline.set_linewidth(0.6)
    S.text_at(fig, 0.95 + 3 * MW + 2 * MG + 0.02, MAY - 0.36, "log2", fontsize=S.SMALL, color=S.SOFT)
    # b: band by band, the genotypes' means and comparison intervals from the spike-level model; stars: gene dose
    # Finalizing v2 (the user, on v1: "Numbers are sized weirdly under b. They drop like that ... Also take out MUA from the
    # figure"): the six frequency bands only, each named on one line, all at one size; the panel a little wider for them
    XB = 7.6
    B6 = [(b, w) for b, w in BANDS7 if b != "mua"]
    letter(fig, XB - 0.95, "b", "Band by band", "stars: falls with gene dose (every DS)")
    bx = S.ax_at(fig, XB, AY, 4.2, AH)
    bx.axhline(0, color=S.FAINT, lw=1.0)
    offs = {"WT": -0.22, "Het": 0.0, "Hom": 0.22}
    for g in GORD:
        xs = np.arange(len(B6)) + offs[g]
        es = np.array([est_all[b][g] for b, _w in B6])
        bx.plot(xs, es[:, 0], color=GC[g], lw=1.6, zorder=2, alpha=0.85)
        bx.errorbar(xs, es[:, 0], yerr=[es[:, 0] - es[:, 1], es[:, 2] - es[:, 0]], fmt="o", ms=6.5, color=GC[g], mec="white", mew=0.6,
                    ecolor=GC[g], elinewidth=1.5, capsize=3, capthick=1.3, zorder=4)
    for i, (b, _w) in enumerate(B6):
        p_ = mix_all[b].get("dose")
        if p_ is not None and p_ < 0.05:
            bx.text(i, 1.0, KT.stars(p_), transform=bx.get_xaxis_transform(), ha="center", va="bottom", fontsize=S.NOTE, color=S.INK,
                    clip_on=False)
        if i:
            bx.axvline(i - 0.5, color=S.GRID, lw=0.8, zorder=0)
    bx.set_xticks(range(len(B6)))
    bx.set_xticklabels([w for _b, w in B6], fontsize=S.TICK - 1.5)
    bx.tick_params(axis="x", length=0, pad=4)
    bx.set_xlabel("Frequency band (Hz)")
    bx.set_ylabel("Power after ÷ before\nthe DS (log2)")
    bx.set_xlim(-0.5, len(B6) - 0.5)
    geno_legend(bx, "upper right", lw=2.0)
    # c: 30-60 Hz, each mouse
    cpan = geno_panel(fig, 13.28, 1.68, per["g30"], "30–60 Hz, after ÷\nbefore (log2)", ref=0.0)
    letter(fig, 12.33, "c", "30–60 Hz, each mouse", cpan[5].replace(" · mice", "\nmice"))
    save(fig, "C_story2.png")
    med = {b: {l: float(np.nanmedian(per[b][l])) for l in TESTED} for b, _w in BANDS7}
    NUM["s2"] = {"after": after, "g30_est": {g: list(est_all["g30"][g]) for g in GORD},
                 "g30_p": {k: mix_all["g30"].get(k) for k in ("dose", "WT_Het", "WT_Hom", "Het_Hom")}, "g30_rho": cpan[3],
                 "dose_p": {w: mix_all[b].get("dose") for b, w in BANDS7}, "g30_mice": med["g30"]}


# ================================================================================================ D: Story 3, shape
def story3():
    d = BD.rc(KT.MAIN)
    per = {f: {l: d[f][(d["lab"] == l) & (d["kind"] == "DS")] for l in TESTED} for f in ("hw", "hf", "amp")}
    fig = S.figure(W, H)
    # fv5 (the user: "figure A is needlessly compressed, give it more room"): A wider, B, C and D a little narrower
    pa = geno_panel(fig, 0.95, 2.35, per["hw"], "DS half-width (ms)", log=True)
    letter(fig, 0.0, "a", "Half-width", pa[5].replace(" · mice", "\nmice"))
    letter(fig, 3.95, "b", "Every DS, each mouse", "thin: each mouse · thick: genotype mean")
    b = S.ax_at(fig, 4.9, AY, 2.3, AH)
    ecdf(b, per["hw"], np.linspace(3, 18, 241), "DS half-width (ms)", "Share of the mouse's\nDS briefer than this")
    geno_legend(b, "lower right")
    pc = geno_panel(fig, 8.9, 1.85, per["amp"], "DS amplitude (µV)", yfmt=lambda v, _p: "{:,.0f}".format(v))
    letter(fig, 7.95, "c", "Amplitude", pc[5].replace(" · mice", "\nmice"))
    pdd = geno_panel(fig, 12.45, 1.85, per["hf"], "Power at the DS,\n240–420 Hz (dB)")
    letter(fig, 11.5, "d", "Fast power", pdd[5].replace(" · mice", "\nmice"))
    save(fig, "D_story3.png")
    med = {f: {l: float(np.nanmedian(v)) for l, v in per[f].items()} for f in per}
    NUM["s3"] = {"hw_est": {g: list(pa[4][g]) for g in GORD}, "hw_p": {k: pa[1].get(k) for k in ("dose", "WT_Het", "WT_Hom", "Het_Hom")},
                 "hw_rho": pa[3], "amp_p": pc[1].get("dose"), "hf_p": pdd[1].get("dose"), "hw_mice": med["hw"],
                 "amp_est": {g: list(pc[4][g]) for g in GORD}, "hf_est": {g: list(pdd[4][g]) for g in GORD},
                 "amp_rho": pc[3], "hf_rho": pdd[3]}


# ================================================================================================ E: Story 4, borderline events
def story4():
    """Borderline events (BT): outside the WT dentate-spike border, not inside the IED border (the Tight border: a hull around
    the 30 hand-sorted Hom IEDs farthest from the WT DS). The menu's Story 3 d and e (kstory_tight.page_shape), with the event
    map added: A every event of the nine mice by amplitude and fast power; B each mouse's BT against its own DS (fast power,
    mouse medians; IED where a mouse has 3 or more), a paired test over the mice; C, D the share of each mouse's events the
    border calls BT and IED. fv4 (the user: "Oh don't do that"): the 30 IEDs the border is drawn from are kept in B-D."""
    d = BD.rc(KT.MAIN)
    tested = np.isin(d["lab"], TESTED)
    # fv5 (the user: "give the figure more room to breathe, those p values are crushing it"): A and B a little narrower,
    # C and D wider, the P statements smaller (S.PSIZE), and the whole figure taller by S4_EXTRA (the room column 2 freed)
    ah = AH + S4_EXTRA
    fig = S.figure(W, H + S4_EXTRA)
    # A: the event map
    a = S.ax_at(fig, 0.95, AY, 2.5, ah)
    order = (("DS", DS_C, 9, 0.28, 1), ("BT", BT_C, 26, 0.95, 3), ("IED", IED_C, 26, 0.95, 4))
    for k_, col, s_, al, z in order:
        m = tested & (d["kind"] == k_)
        a.scatter(d["amp"][m], d["hf"][m], s=s_, color=col, alpha=al, lw=0.4 if k_ != "DS" else 0, edgecolor="white", zorder=z,
                  rasterized=True)
    a.set_xscale("log")
    a.set_xlim(250, 6000)
    a.set_xticks([300, 1000, 3000]); a.set_xticklabels(["300", "1,000", "3,000"])
    a.minorticks_off()
    a.set_ylim(0, 40)
    a.set_yticks([0, 10, 20, 30, 40])
    a.set_xlabel("Amplitude (µV)")
    a.set_ylabel("Fast power at the\nevent, 240–420 Hz (dB)")
    n_ = {k_: int((tested & (d["kind"] == k_)).sum()) for k_, *_r in order}
    for j, (k_, col, *_r) in enumerate(order):
        a.text(0.03, 0.97 - j * 0.13, "%s  %s" % ({"DS": "DS", "BT": "BT", "IED": "IED"}[k_], "{:,}".format(n_[k_])),
               transform=a.transAxes, fontsize=S.SMALL + 0.5, color=col, fontweight="bold", va="top")
    letter(fig, 0.0, "a", sub="every event of the nine mice")
    # B: each mouse's BT against its own DS (and IED), fast power
    rows, none_bt = [], []
    for l in TESTED:
        v = {k: d["hf"][(d["lab"] == l) & (d["kind"] == k)] for k in ("DS", "BT", "IED")}
        if not v["BT"].size:
            none_bt.append(l)
            continue
        ys = [np.median(v["DS"]), np.median(v["BT"]), np.median(v["IED"]) if v["IED"].size >= 3 else np.nan]
        rows.append((l, ys, v["BT"].size))
    gaps = [ys[1] - ys[0] for _l, ys, _n in rows]
    w_p = float(KT.st.wilcoxon(gaps).pvalue)
    npos = sum(g_ > 0 for g_ in gaps)
    bx = S.ax_at(fig, 4.85, AY, 2.15, ah)
    for l, ys, n_bt in rows:
        ok = [k_ for k_ in range(3) if np.isfinite(ys[k_])]
        bx.plot(ok, [ys[k_] for k_ in ok], color=GC[GENO[l]], lw=1.6, zorder=2, alpha=0.95)
        bx.scatter(ok, [ys[k_] for k_ in ok], s=40, color=GC[GENO[l]], edgecolor="white", lw=0.7, zorder=3)
    bx.set_xticks([0, 1, 2])
    bx.set_xticklabels(["DS", "BT", "IED"])
    for tl, col in zip(bx.get_xticklabels(), (DS_C, BT_C, IED_C)):
        tl.set_color(col); tl.set_fontweight("bold")
    bx.set_xlim(-0.3, 2.3)
    bx.tick_params(axis="x", length=0, pad=5)
    bx.set_ylabel("Fast power,\nmouse median (dB)")
    letter(fig, 3.9, "b", sub="BT above DS in %d of %d mice, median %+.1f dB\npaired %s" % (npos, len(gaps), float(np.median(gaps)),
                                                                                             peq(w_p)))
    # C, D: the share of each mouse's events called BT and IED
    bt_e = {l: (d["kind"][d["lab"] == l] == "BT").astype(float) for l in TESTED}
    ied_e = {l: (d["kind"][d["lab"] == l] == "IED").astype(float) for l in TESTED}
    # Finalizing v3 (the user, on v2: "Redo the analysis for C and D, but at spike level ... normalized/controlled for number of
    # spikes so we get more power"): every event pooled by genotype, each a yes/no, so each mouse counts by its number of events.
    # Bars: the genotype's share of all its events with a 95% Wilson interval; brackets: Fisher's exact test of each pair; the
    # gene-dose trend by logistic regression on every event. Dots: each mouse's own share, for reference. (These pooled tests
    # treat every event as independent; the mixed model with the mouse as a random effect gives gene dose P 0.044 for BT and
    # 0.004 for IED with the 30 drawn IEDs kept, fv4.)
    # fv5 (the user: "Classified lol"): events "classified as", not "called"
    pc = pooled_panel(fig, 8.7, 2.05, bt_e, "Events classified\nas BT (%)", ah=ah)
    letter(fig, 7.7, "c", sub="every event: gene dose %s" % peq(pc["dose"]))
    pdd = pooled_panel(fig, 12.3, 2.05, ied_e, "Events classified\nas IED (%)", ah=ah)
    letter(fig, 11.3, "d", sub="every event: gene dose %s" % peq(pdd["dose"]))
    save(fig, "E_story4.png")
    NUM["s4"] = {"bt_gap_p": w_p, "bt_gap_n": [npos, len(gaps)], "bt_gap_med": float(np.median(gaps)), "none_bt": none_bt,
                 "n_events": n_, "bt_pooled": pc, "ied_pooled": pdd}


def wilson(k, n, z=1.96):
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return c - h, c + h


def pooled_panel(fig, x, w, per_event, ylabel, ah=None):
    """every event of each genotype pooled: the share (%) with its 95% Wilson interval as a bar, Fisher's exact test for each
    pair as brackets, logistic regression of every event on gene dose; each mouse's own share as a small dot beside it."""
    import statsmodels.formula.api as smf
    import pandas as pd
    from scipy import stats as st_
    ax = S.ax_at(fig, x, AY, w, ah or AH)
    rows = [(l, GENO[l], float(v)) for l in TESTED for v in np.asarray(per_event[l], float)]
    df = pd.DataFrame(rows, columns=["lab", "geno", "y"])
    df["dose"] = df.geno.map({"WT": 0, "Het": 1, "Hom": 2})
    k = {g: int(df.y[df.geno == g].sum()) for g in GORD}
    n = {g: int((df.geno == g).sum()) for g in GORD}
    est = {g: (100 * k[g] / n[g],) + tuple(100 * v for v in wilson(k[g], n[g])) for g in GORD}
    dose = float(smf.logit("y ~ dose", df).fit(disp=0).pvalues["dose"])
    pairs = {}
    for a, b in (("WT", "Het"), ("WT", "Hom"), ("Het", "Hom")):
        pairs[a + "_" + b] = float(st_.fisher_exact([[k[a], n[a] - k[a]], [k[b], n[b] - k[b]]])[1])
    mice = {l: 100 * float(np.mean(per_event[l])) for l in TESTED}
    ax.set_xlim(-0.55, 2.55)
    lo = 0.0
    hi = max([est[g][2] for g in GORD] + list(mice.values()))
    top = brackets(ax, [(GORD.index(a), GORD.index(b), pairs[a + "_" + b]) for a, b in (("WT", "Het"), ("WT", "Hom"), ("Het", "Hom"))],
                   lo, hi, pad_lo=0.04)
    for i, g in enumerate(GORD):
        ax.bar(i + 0.1, est[g][0], width=0.46, color=GC[g], alpha=0.85, zorder=2)
        ax.errorbar([i + 0.1], [est[g][0]], yerr=[[est[g][0] - est[g][1]], [est[g][2] - est[g][0]]], fmt="none", ecolor=S.INK,
                    elinewidth=1.6, capsize=4.5, capthick=1.5, zorder=4)
        ys = [mice[l] for l in TESTED if GENO[l] == g]
        ax.scatter(np.full(len(ys), i - 0.27) + np.linspace(-0.04, 0.04, len(ys)), ys, s=30, facecolor="white", edgecolor=GC[g],
                   lw=1.1, zorder=5)
    import matplotlib.ticker as mticker
    y0 = ax.get_ylim()[0]
    tk = mticker.MaxNLocator(nbins=4, steps=[1, 2, 2.5, 5, 10]).tick_values(0, top)
    ax.set_yticks([t_ for t_ in tk if 0 <= t_ <= top + 1e-9])
    ax.set_ylim(min(y0, 0), ax.get_ylim()[1])
    ax.set_xticks(range(3))
    ax.set_xticklabels(["%s\n%s" % (g, "{:,}".format(n[g])) for g in GORD])          # (events; the legend says so)
    for tl, g in zip(ax.get_xticklabels(), GORD):
        tl.set_color(GC[g])
    ax.tick_params(axis="x", length=0, pad=5)
    ax.set_ylabel(ylabel)
    return {"share": est, "k": k, "n": n, "dose": dose, "pairs": pairs, "mice": mice}


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.integer):
        return int(o)
    return o


if __name__ == "__main__":
    which = sys.argv[1:] or ["1", "2", "3", "4"]
    old = os.path.join(OUTDIR, "stories_numbers.json")
    if os.path.exists(old):
        NUM.update(json.load(open(old, encoding="utf-8")))
    if "1" in which:
        story1()
    if "2" in which:
        story2()
    if "3" in which:
        story3()
    if "4" in which:
        story4()
    json.dump(clean(NUM), open(old, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("numbers ->", old)
