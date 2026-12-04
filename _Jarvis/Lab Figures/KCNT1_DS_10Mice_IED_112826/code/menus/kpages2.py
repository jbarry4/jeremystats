"""KCNT1 dentate spikes, 10 mice: the menu. What separates WT, Het and Hom (the frozen battery and the ML battery), DS2
specificity against the active-avoidance results, the hilus (SST and PV), the DS-BT-IED ladder, Jeremy's eight questions,
contacts 42 and 43, and every mouse.

  python kpages2.py        (reads kres2.pkl beside it and ../ml/kml.pkl; writes OUT/pages and the merged PDF)
"""
import json
import os
import pickle
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "vacc"))
os.environ.setdefault("KBAT", os.path.join(HERE, "..", "battery"))
os.environ.setdefault("KMICE", os.path.join(HERE, "..", "kmice.json"))
import figlib as F  # noqa: E402
import kfig as G  # noqa: E402
import kmice  # noqa: E402
import kstats as K  # noqa: E402

OUT = os.environ.get("KOUT", os.path.join(HERE, "out"))
PAGES = os.path.join(OUT, "pages")
import kload  # noqa: E402
R = kload.load("kres2.pkl")
# Round 2 (2026-11-28 night): one version only (contacts 42 and 43 made again in every read, the user's bands, the KCNT1 IED
# border); the contact 43 check pages are gone. Round 1 (contact 43 alone made again) is kept for the contact 42 / 43 page.
R43 = None
R1 = kload.load("kres2_round1.pkl")
R2 = kload.load("kres2_round2.pkl")          # round 2 (the KCNT1 IED border), beside round 3 on the battery page
MLP = os.path.join(HERE, "..", "ml", "kml.pkl")
ML = pickle.load(open(MLP, "rb")) if os.path.isfile(MLP) else None
TEXT = json.load(open(os.path.join(HERE, "ktext.json"), encoding="utf-8")) if os.path.isfile(os.path.join(HERE, "ktext.json")) else {}
LABS, GENO, DOSE, SEX = R["labs"], R["geno"], R["dose"], R["sex"]
HOLLOW = ("m531",)
CW = {"dose_all": "gene dose", "WT_vs_Het": "WT vs Het", "WT_vs_Hom": "WT vs Hom", "Het_vs_Hom": "Het vs Hom", "WT_vs_mutant": "WT vs mutant",
      "trend_WT_Het_Hom": "ordered trend", "dose_female": "dose, females"}


def V(key):
    return (R["m"].get(key) or {}).get("values", {})


def T(key):
    return R["t"].get(key, {})


def W(key):
    """A measure's words for a page: the battery's own words, with the app's name for BTs (TZ, the Twilight Zone) put as BT."""
    import re
    return re.sub(r"\bTZ\b", "BT", (R["m"].get(key) or {}).get("words", key))


def num(v):
    """A table number in plain digits: 1,410 not 1.41e+03; three significant figures below 1,000."""
    if not np.isfinite(v):
        return ""
    if abs(v) >= 1000:
        return "{:,.0f}".format(v)
    if v == 0:
        return "0"
    s = "%.3g" % v
    return s if "e" not in s else ("%.6f" % v).rstrip("0")


def txt(key, default=""):
    return TEXT.get(key, default)


LAM = R43 or R            # laminar pages read the contact 43 check when it exists (see the CHECK page)


def panel(fig, x, y, w, h, letter_, title, key=None, ylabel="", log=False, names=True, ref=None, values=None, t=None, tw=None, src=None,
          other=None, other_word="as recorded"):
    """One measure, a dot per mouse by genotype. src: which results (R, or R43 for the contact 43 check); other: the other
    results, whose strongest contrast is written under the panel."""
    src = src or R
    ax = F.axes_in(fig, x, y, w, h)
    vals = values if values is not None else (src["m"].get(key) or {}).get("values", {})
    tt = t if t is not None else src["t"].get(key, {})
    G.geno_dots(ax, vals, tt, ylabel=ylabel, hollow=HOLLOW, names=names, log=log, ref=ref)
    G.dose_line(ax, tt)
    F.letter(fig, x - 0.42, y - 0.12, letter_, title, width=tw or (w + 0.4))
    if other is not None and key in other["t"]:
        ax.text(0.0, -0.205, "%s: %s" % (other_word, G.test_words(other["t"][key])), transform=ax.transAxes, fontsize=5.0,
                color=F.SOFT, va="top", ha="left")
    return ax


def save(fig, name):
    """Saved as <page number>_<name>, the number from the page's place in the menu."""
    import re
    F.save(fig, PAGES, "%02d_%s" % (G._PAGE[0], re.sub(r"^[0-9]+_", "", name)))


# ============================================================================ 1 cover
def p_cover():
    fig, y = G.page("KCNT1 DENTATE SPIKES · 10 MICE · THE MENU",
                    title="What separates KCNT1 WT, Het and Hom mice in their dentate spikes, and does it reach behavior, the hilus "
                          "and the DS, BT and IED ladder?")
    asks = [("You asked", "What differentiates KCNT1 WT from Het and from Hom? Could it link with the behavioral results (less DS2 "
                          "specificity, hence worse active avoidance or spatial memory)? Are there electrophysiological insights that "
                          "tie back to the hilus, and so to SST and PV cells? Does the DS, BT, IED paradigm hold? Run a comprehensive "
                          "battery and ML battery and show every result.")]
    y = G.blocks(fig, y, asks, size=7.0)
    for k, head in (("res_A", "What separates the genotypes (battery and ML)"), ("res_B", "DS2 specificity and behavior"),
                    ("res_C", "The hilus, SST and PV"), ("res_D", "The DS, BT, IED ladder"), ("res_E", "How much to trust it")):
        y += F.put(fig, 0.5, y, head, 7.5, size=7.4, weight="bold", color=G.GCOL["Hom"]) + 0.02
        y += F.put(fig, 0.5, y, txt(k, "(see the pages)"), 7.5, size=7.0) + 0.1
    y += 0.05
    cols = ["Mouse", "Genotype", "Sex", "Recorded", "Lock events", "Halo DS", "BT", "IED class", "Minutes", "In the tests", "Active avoidance"]
    xs = [0.5, 1.05, 1.68, 2.05, 2.75, 3.4, 3.95, 4.35, 4.95, 5.55, 6.4]
    for x, c in zip(xs, cols):
        F.put(fig, x, y, c, 1.0, size=6.0, weight="bold", color=F.SOFT)
    y += 0.2
    aa_labs = {r["lab"] for r in (R.get("aa") or [])}
    for l in LABS:
        c = R["counts"][("halo", l)]
        n = sum(c.values())
        row = [l, GENO[l], SEX[l], kmice.DATE[l], "%d" % n, "%d" % c["DS"], "%d" % c["BT"], "%d" % c["IED"], "%.0f" % R["dur"][l],
               "yes" if R["meta"][l]["n_v6"] >= 20 else "no (%d events)" % R["meta"][l]["n_v6"], "yes" if l in aa_labs else ""]
        for x, v in zip(xs, row):
            F.put(fig, x, y, v, 1.4, size=6.1, color=G.GCOL[GENO[l]] if x == xs[1] else F.INK, weight="bold" if x == xs[0] else "normal")
        y += 0.17
    y += 0.1
    F.put(fig, 0.5, y, txt("cover_note", ""), 7.5, size=6.2, color=F.SOFT)
    save(fig, "01_cover")


# ============================================================================ 2 how to read
def p_read():
    fig, y = G.page("HOW TO READ THIS MENU", title="Ten mice, one number each: what the tests can and cannot say")
    items = [
        ("The mice", txt("read_mice")),
        ("The steps", txt("read_steps")),
        ("The statistics", "Exploratory, as in the PTEN menus: one number per mouse; for each measure the smallest P of the applicable "
                           "tests; effect sizes beside every P; no correction. Gene dose (WT 0, Het 1, Hom 2): Spearman (exact over "
                           "every ordering), Kendall and Pearson. Two genotypes: Mann-Whitney (exact), Welch t and Student t (the frozen "
                           "battery uses Mann-Whitney, Welch t and Brunner-Munzel). Three genotypes: ANOVA and Kruskal-Wallis. Stars: * P "
                           "< 0.05, ** P < 0.01, *** P < 0.001."),
        ("What the numbers can reach", txt("read_floor")),
        ("The yardsticks", "With this many measures, some P values fall under 0.05 by chance. Each battery contrast is set beside the "
                           "same count with the genotype labels shuffled across mice (every relabeling that keeps the group sizes). The "
                           "ML runs are set beside the same models trained on shuffled labels, and the one-type-at-a-time runs beside "
                           "random twins (the same number of events drawn at random). A count that a shuffle reaches as often as the "
                           "real labels is not evidence."),
        ("Confounds, as facts", txt("read_confounds")),
        ("Words", "DS: dentate spike. DS1 and DS2: the two DS types (DS1's sink farther from the cell layer, the outer molecular layer; "
                  "DS2's in the middle molecular layer). BT: borderline transient (Twilight Zone in Jarvis), an event in both "
                  "borders or in a halo with no clear side. IED class: an event inside the reused PTEN IED border (P-spike in "
                  "Jarvis). Separation index: 1 minus the mean sink overlap between types over the mean overlap within types (0 one "
                  "cloud, 1 never overlapping)."),
    ]
    G.blocks(fig, y, items, size=6.7)
    save(fig, "02_how_to_read")


# ============================================================================ 3 the battery: counts against shuffled labels
def top_unique(Bx, c, k=5):
    """The strongest measures of a contrast, one row per measure name (its strongest variant, the Halo set first)."""
    seen, out = set(), []
    for r in sorted(Bx["top"].get(c, []), key=lambda r: (r["p_min"], r["event_set"] != "v6")):
        key = r["name"]
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
        if len(out) >= k:
            break
    return out


VWORD = {"ds1": "DS1", "ds2": "DS2", "ds1x": "DS1 (DS3 out)", "ds2x": "DS2 (DS3 out)", "ds3": "DS3", "minor": "the smaller type",
         "major": "the larger type", "ds1_over_ds2": "DS1 over DS2", "ds1x_over_ds2x": "DS1 over DS2 (DS3 out)",
         "ds1n_over_ds2n": "DS1 over DS2 (no size floor)", "ds1n": "DS1 (no size floor)", "ds2n": "DS2 (no size floor)",
         "ds1x_minus_ds2x": "DS1 minus DS2 (DS3 out)", "lower": "lower blade", "upper": "upper blade"}


def mdesc(r):
    """A battery measure in words: its description without the classifier suffix, then which events."""
    import re
    d = re.sub(r";? *(median|mean)? *over the [a-z0-9_]+ events of classifier [a-z_0-9]+", "", r["desc"])
    d = re.sub(r";? *the [a-z0-9_]+ events of classifier [a-z_0-9]+", "", d)
    d = re.sub(r",? *classifier winner", "", d)
    d = d.strip(" ;,")
    v = r.get("variant") or "all"
    return d + ("" if v == "all" else " [%s]" % VWORD.get(v, v))


def effect_words(r, c):
    if c.startswith("dose") or c.startswith("trend"):
        return "ρ %+.2f" % r["effect"]
    a, b = {"WT_vs_Het": ("WT", "Het"), "WT_vs_Hom": ("WT", "Hom"), "Het_vs_Hom": ("Het", "Hom"), "WT_vs_mutant": ("WT", "mutant")}[c]
    e = r["effect"]
    if abs(e) >= 0.999:
        return "%s %s in every pair of mice" % (b, "higher" if e > 0 else "lower")
    return "rank-biserial %+.2f (+ = %s higher)" % (e, b)


def omni_panel(fig, x, y, w, h, Bset, title, letter_):
    ax = F.axes_in(fig, x, y, w, h)
    cons = ["dose_all", "WT_vs_Het", "WT_vs_Hom", "Het_vs_Hom", "WT_vs_mutant", "dose_female"]
    for j, tag in enumerate(("main", "filters", "around")):
        om = (Bset.get(tag) or {}).get("omnibus") or {}
        for i, c in enumerate(cons):
            o = om.get(c)
            if not o:
                continue
            xx = i + (j - 1) * 0.26
            ax.bar(xx, o["observed_over_1.96"], 0.24, color=["#2f6db5", "#8e44ad", "#e08a1e"][j], lw=0)
            ax.plot([xx - 0.12, xx + 0.12], [o["null_95th"]] * 2, color=F.INK, lw=0.9)
            ax.plot([xx], [o["null_median"]], marker="_", color=F.INK, ms=5, mew=0.9)
            if o["p_more_hits_than_chance"] < 0.05:
                ax.text(xx, o["observed_over_1.96"], "*", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(range(len(cons)))
    ax.set_xticklabels([CW[c] for c in cons], rotation=30, ha="right", fontsize=6.0)
    ax.set_ylabel("Measures with |z| over 1.96")
    F.letter(fig, x - 0.45, y - 0.22, letter_, title, width=w + 0.4)
    return ax


def p_battery():
    fig, y = G.page("A · THE FROZEN BATTERY", title=txt("A1_title", "The frozen battery"), results=txt("A1_results"))
    B = R["battery"]
    B43 = R2["battery"] if R2 else None          # round 2 beside it (the KCNT1 IED border)
    F.put(fig, 0.5, y, "Bars: blue, every measure (Halo + Strict); purple, the same under the six filters; orange, before and after the DS. "
          "Black: the same count with the genotype labels shuffled across mice (median and 95th percentile); a star, more measures "
          "than 95% of the shuffles.", 7.5, size=6.0, color=F.SOFT)
    omni_panel(fig, 0.95, y + 0.75, 3.0, 2.2, B, txt("A1_a", "Round 2 (contacts 42 and 43 made again; the results)"), "a")
    if B43:
        omni_panel(fig, 4.85, y + 0.75, 3.0, 2.2, B43, txt("A1_a2", "Round 1 (contact 43 alone made again)"), "b")
    y2 = y + 3.7
    Bt = B
    F.letter(fig, 0.5, y2, "c", txt("A1_c", "The strongest measures of each contrast (round 2)"), width=7.3)
    yy = y2 + 0.18
    col = 0
    for k_, c in enumerate(("WT_vs_Het", "WT_vs_Hom", "Het_vs_Hom", "dose_all")):
        x0 = 0.55 if k_ % 2 == 0 else 4.3
        if k_ == 2:
            yy = ymax + 0.1
        if k_ % 2 == 0:
            ystart = yy
        yc = ystart
        yc += F.put(fig, x0, yc, CW[c], 3.5, size=6.5, weight="bold", color=G.GCOL["Hom"]) + 0.02
        for r in top_unique(Bt["main"], c, 5):
            sv = "%s: P %s, %s" % (mdesc(r), F.pnum(r["p_min"]), effect_words(r, c))
            yc += F.put(fig, x0 + 0.08, yc, sv, 3.45, size=5.5) + 0.02
        if k_ % 2 == 0:
            ymax = yc
        else:
            ymax = max(ymax, yc)
    F.put(fig, 0.5, ymax + 0.15, txt("A1_note"), 7.5, size=6.2, color=F.SOFT)
    save(fig, "03_battery")


# ============================================================================ 4 the strongest battery measures, drawn
def p_battery_dots():
    fig, y = G.page("A · WHAT SEPARATES THE GENOTYPES, MOUSE BY MOUSE", title=txt("A2_title", "The strongest measures, mouse by mouse"),
                    results=txt("A2_results"))
    picks = TEXT.get("A2_picks") or []
    for i, pk in enumerate(picks[:8]):
        r_, c_ = divmod(i, 4)
        x, yy = 0.95 + c_ * 1.9, y + 0.6 + r_ * 3.05
        src = R43 if (pk.get("src") == "c43" and R43) else R
        other = R if src is R43 else None
        panel(fig, x, yy, 1.35, 2.0, "abcdefgh"[i], pk["title"], key=pk["key"], ylabel=pk.get("ylabel", ""), tw=1.75, src=src,
              other=other, log=pk.get("log", False))
    F.put(fig, 0.5, y + 6.55, txt("A2_note"), 7.5, size=6.2, color=F.SOFT)
    save(fig, "04_battery_dots")


# ============================================================================ 5 ML
ML_SETS = (("Halo · all events, with the raw event", "Halo", "#2f6db5"),
           ("Strict · all events, with the raw event", "Strict", "#9ab7dc"))
ML_TG = ["dose", "wt_vs_het", "wt_vs_hom", "het_vs_hom", "wt_vs_mut", "geno3"]
ML_TW = {"dose": "gene dose", "wt_vs_het": "WT vs Het", "wt_vs_hom": "WT vs Hom", "het_vs_hom": "Het vs Hom", "wt_vs_mut": "WT vs mutant",
         "geno3": "WT / Het / Hom"}


def ml_run(name):
    r = (ML or {}).get("runs", {}).get(name) or {}
    return r.get("summary") or {}, r


def ml_shuffles(prefix):
    out = []
    for k, v in ((ML or {}).get("runs") or {}).items():
        if k.startswith(prefix) and "labels shuffled" in k and v.get("answered", 0) >= 0.9 * v.get("n", 1):
            out.append(v["summary"])
    return out


def p_ml():
    fig, y = G.page("A · THE MACHINE-LEARNING BATTERY (EXTRACTION ROOM 2.0)", title=txt("A3_title", "The ML battery"),
                    results=txt("A3_results"))
    if ML is None:
        F.put(fig, 0.5, y, "The ML runs were not finished when this page was drawn.", 7.5, size=8)
        save(fig, "ml")
        return
    sets = [(ml_run(n)[0], lab, col) for n, lab, col in ML_SETS if ml_run(n)[0]]
    sh_h = ml_shuffles("Halo")
    ax = F.axes_in(fig, 0.95, y + 0.55, 3.4, 2.3)
    w = 0.8 / max(1, len(sets))
    for i, t in enumerate(ML_TG):
        for j, (S, lab, col) in enumerate(sets):
            ax.bar(i - 0.4 + w * (j + 0.5), (S.get(t) or {}).get("n_pass", np.nan), w * 0.92, color=col, lw=0, label=lab if i == 0 else None)
        for sh, col in ((sh_h, F.INK),):
            sv = [(s.get(t) or {}).get("n_pass", np.nan) for s in sh]
            if sv:
                ax.scatter([i] * len(sv), sv, s=26, color=col, marker="_", zorder=4, lw=1.2)
    nm = max([(S.get("dose") or {}).get("n_models", 0) for S, _, _ in sets] or [0])
    ax.set_xticks(range(len(ML_TG)))
    ax.set_xticklabels([ML_TW[t] for t in ML_TG], rotation=30, ha="right", fontsize=6)
    ax.set_ylabel("Models at the bar (of %d)" % nm)
    ax.legend(frameon=False, fontsize=5.4, loc="upper left")
    F.letter(fig, 0.5, y + 0.28, "a", txt("A3_a", "Models at the bar for each target; ticks: the same grid on the Halo set with shuffled labels"), width=3.9)
    ax = F.axes_in(fig, 5.0, y + 0.55, 2.9, 2.3)
    for i, t in enumerate(ML_TG):
        for j, (S, lab, col) in enumerate(sets):
            b = ((S.get(t) or {}).get("best") or {}).get("score", {}).get("main", np.nan)
            ax.scatter([i - 0.25 + 0.25 * j], [b], s=22, color=col, zorder=4)
        for sh, col in ((sh_h, F.INK),):
            sb = [((s.get(t) or {}).get("best") or {}).get("score", {}).get("main", np.nan) for s in sh]
            ax.scatter([i] * len(sb), sb, s=26, color=col, marker="_", zorder=3, lw=1.2)
        nb = (sets[0][0].get(t) or {}).get("nuisance_best") if sets else None
        if nb is not None:
            ax.scatter([i + 0.38], [nb], s=18, marker="x", color="#c2571a", zorder=4, lw=0.9)
    ax.axhline(0.8, color="#c2571a", lw=0.7, ls=(0, (3, 2)))
    ax.set_xticks(range(len(ML_TG)))
    ax.set_xticklabels([ML_TW[t] for t in ML_TG], rotation=30, ha="right", fontsize=6)
    ax.set_ylabel("Best held-out score")
    ax.set_ylim(0, 1.05)
    F.letter(fig, 4.55, y + 0.28, "b", txt("A3_b", "The best model of each target against the shuffles and the placement-only model"), width=3.4)
    y2 = y + 3.95
    src_name = ML_SETS[0][0]
    S = ml_run(src_name)[0]
    # d  every label set: how well its labels follow where the band starts, against the Het-vs-Hom models it got to the bar
    FOL = txt("A3_follow", [])
    if FOL:
        axd = F.axes_in(fig, 6.25, y2 + 0.5, 1.6, 1.75)
        seen_ = {}
        for f in FOL:
            col = "#1b9e77" if f["version"] == "c43" else "#2f6db5"
            k_ = (round(f["hvh_follow"], 2), f["hvh_pass"])          # label sets that land on one spot sit side by side
            seen_[k_] = seen_.get(k_, -1) + 1
            xj = f["hvh_follow"] + 0.022 * seen_[k_] * (1 if f["hvh_follow"] < 0.99 else -1)
            axd.scatter([xj], [f["hvh_pass"]], s=24, zorder=3, lw=1.0, edgecolor=col, facecolor="white" if f["shuffled"] else col)
            if f["hvh_follow"] >= 0.999:
                axd.annotate("shuffle" if f["shuffled"] else "real labels", (f["hvh_follow"], f["hvh_pass"]), xytext=(-4, 0),
                             textcoords="offset points", ha="right", va="center", fontsize=5.2, color=col)
        axd.set_xlim(0.45, 1.05)
        axd.set_ylim(-3, max(f["hvh_n"] for f in FOL) + 3)
        axd.set_xticks([0.5, 0.75, 1.0])
        axd.set_xlabel("Het-Hom pairs the band's\nstart puts in order", fontsize=5.8)
        axd.set_ylabel("Het vs Hom models at the bar", fontsize=5.8)
        axd.text(0.04, 0.97, "filled: real labels\nopen: shuffled\n(Halo set)", transform=axd.transAxes,
                 fontsize=5.0, color=F.SOFT, va="top", linespacing=1.3)
        F.letter(fig, 5.75, y2 + 0.28, "d", txt("A3_d", "Models at the bar against how well the labels follow the band's start"), width=2.2)
    ax = F.axes_in(fig, 1.4, y2 + 0.5, 4.0 if FOL else 6.4, 2.1)
    for i, t in enumerate(ML_TG):
        best = (S.get(t) or {}).get("best") or {}
        per = {}
        for c in best.get("calls") or []:
            per.setdefault(c["lab"], []).append(c["call"] if not isinstance(c["call"], list) else int(np.argmax(c["call"])))
        for j, l in enumerate(LABS):
            if l not in per:
                continue
            v = float(np.mean(per[l]))
            ax.scatter([j], [i], s=60, color=G.GCOL[GENO[l]], alpha=0.25, lw=0)
            ax.text(j, i, "%.2f" % v if t != "geno3" else ["WT", "Het", "Hom"][int(round(v))], ha="center", va="center", fontsize=5.4)
    ax.set_yticks(range(len(ML_TG)))
    ax.set_yticklabels([ML_TW[t] for t in ML_TG], fontsize=6)
    ax.set_xticks(range(len(LABS)))
    ax.set_xticklabels(LABS, fontsize=5.8)
    for tl, l in zip(ax.get_xticklabels(), LABS):
        tl.set_color(G.GCOL[GENO[l]])
    ax.set_ylim(len(ML_TG) - 0.5, -0.5)
    ax.set_xlim(-0.5, len(LABS) - 0.5)
    for s_ in ax.spines.values():
        s_.set_visible(False)
    ax.tick_params(length=0)
    F.letter(fig, 0.5, y2 + 0.28, "c", txt("A3_c", "Each mouse as the best model of each target calls it (%s), from models that never saw it: the mean over the "
                                                   "folds that held it out; two-group targets give the probability of the second group" % (
                                                       "Halo set")), width=4.9 if FOL else 7.3)
    F.put(fig, 0.5, y2 + 2.85, "Panel b: dots, the best model of each set; ticks, the best a shuffle reaches; orange x, the best model given only "
          "placement, year and event counts (Halo set); dashed, the bar. " + txt("A3_note"), 7.5, size=6.2, color=F.SOFT)
    save(fig, "ml")


MEASURE_WORDS = {"lat_sink_minus_lfp": "sink peak time minus LFP peak time", "lat_lower_minus_upper": "lower-blade minus upper-blade sink time",
                 "lat_source_minus_sink": "source time minus sink time", "cen_v": "sink centroid depth", "sink_fwhm": "sink width in depth",
                 "lfp_fwhm": "LFP width in time", "source_over_sink": "source over sink", "sink_asym": "sink asymmetry in depth",
                 "sink": "sink size", "rise": "sink rise", "hf": "fast power"}


def measure_words(k):
    """An Extraction Room 2.0 feature name in plain words (unknown ones as they are)."""
    import re
    base = k.split("|")[0]

    def at(u_, t_):
        u = float(u_)
        where = "the upper sink" if u == 0 else "the lower sink" if u == 1 else "u %s" % u_.lstrip("+").replace("-", "−")
        return "at %s, %s ms from the peak" % (where, t_.lstrip("+").replace("-", "−")) if int(t_) != 0 else "at %s, at the peak" % where
    m = re.match(r"^raw_(csd|lfp)__u([+-][0-9.]+)_t([+-][0-9]+)$", base)
    if m:
        return "raw %s %s" % (m.group(1).upper(), at(m.group(2), m.group(3)))
    m = re.match(r"^raw_spec__([0-9]+-[0-9]+)_u([+-][0-9.]+)_t([+-][0-9]+)$", base)
    if m:
        return "raw %s Hz power %s" % (m.group(1), at(m.group(2), m.group(3)))
    m = re.match(r"^f_([a-z0-9_]+?)__(.+)$", base)
    if m:
        band = m.group(1).replace("_", "-") if m.group(1) != "none" else "no"
        return "%s (%s Hz filter)" % (MEASURE_WORDS.get(m.group(2), m.group(2).replace("_", " ")), band) if band != "no" else \
            "%s (no filter)" % MEASURE_WORDS.get(m.group(2), m.group(2).replace("_", " "))
    return MEASURE_WORDS.get(base, base.replace("_", " "))


def p_ml2():
    fig, y = G.page("A · THE ML BATTERY · DS TYPES AND WHAT THE MODELS USE", title=txt("A4_title", "DS types in the ML battery"),
                    results=txt("A4_results"))
    if ML is None:
        save(fig, "ml_types")
        return
    types = ml_run("Halo · one DS type at a time")[0]
    twins = ml_run("Halo · random twins (yardstick)")[0]
    TG3 = ["dose", "het_vs_hom", "geno3"]          # the WT targets need two WT mice with types, and m526 is the only one here
    ax = F.axes_in(fig, 0.95, y + 0.55, 3.2, 2.2)
    if types:
        for i, t in enumerate(TG3):
            for j, (sub, tw_) in enumerate((("ds1", "twin1"), ("ds2", "twin2"), ("ds3", "twin3"))):
                a = (types.get("%s@%s" % (t, sub)) or {}).get("n_pass", np.nan)
                b = (twins.get("%s@%s" % (t, tw_)) or {}).get("n_pass", np.nan)
                x = i + (j - 1) * 0.27
                ax.bar(x, a, 0.25, color=["#0072B2", "#D55E00", "#009E73"][j], lw=0)
                if np.isfinite(b):
                    ax.plot([x - 0.12, x + 0.12], [b, b], color=F.INK, lw=1.0)
    else:
        ax.text(0.5, 0.5, "still running on the VACC when this page was drawn", transform=ax.transAxes, ha="center", va="center",
                fontsize=6.5, color=F.SOFT)
    ax.set_xticks(range(len(TG3)))
    ax.set_xticklabels([ML_TW[t] for t in TG3], fontsize=6)
    ax.set_ylabel("Models at the bar (of %d)" % max([(types.get("%s@ds1" % t) or {}).get("n_models", 0) for t in TG3] or [0]))
    ax.text(0.0, -0.16, "WT targets left out: m526 is the only WT mouse with DS types (m1619 splits only under the 2-event floor)", transform=ax.transAxes,
            fontsize=5.2, color=F.SOFT, va="top")
    F.letter(fig, 0.5, y + 0.28, "a", txt("A4_a", "One DS type at a time (DS1 blue, DS2 orange, DS3 green) against random twins of the same size (black)"), width=4.0)
    ax = F.axes_in(fig, 5.45, y + 0.55, 2.4, 2.2)
    # the two event-level questions, Halo and Strict: DS1 against DS2, and DS3 against DS1 and DS2 together
    pairs = []
    for nm_, tg_, lab_ in (("DS1 vs DS2", "ds1_vs_ds2", "DS1 vs DS2"), ("DS3 vs DS1 and DS2", "ds3_vs_ds12", "DS3 vs DS1+2")):
        for set_ in ("Halo", "Strict"):
            bv = (ml_run("%s · %s" % (set_, nm_))[0].get(tg_) or {}).get("by_view") or {}
            if bv:
                pairs.append(("%s, %s" % (lab_, set_), bv))
    views = list(pairs[0][1].keys()) if pairs else []
    if pairs:
        views = sorted(views, key=lambda v: -pairs[0][1].get(v, 0))
        hh = 0.8 / len(pairs)
        cols_ = ["#0072B2", "#9ab7dc", "#009E73", "#a8d8c4"]
        for j, (lab_, bv) in enumerate(pairs):
            ax.barh(np.arange(len(views)) - 0.4 + hh * (j + 0.5), [bv.get(v, np.nan) for v in views], hh * 0.9, color=cols_[j % 4],
                    label=lab_)
        ax.set_yticks(range(len(views)))
        ax.set_yticklabels([k.replace("_", " ") for k in views], fontsize=5.8)
        ax.invert_yaxis()
        ax.axvline(0.8, color="#c2571a", lw=0.7, ls=(0, (3, 2)))
        ax.set_xlim(0.4, 1.0)
        ax.set_xlabel("Best mean within-mouse AUC")
        ax.legend(frameon=False, fontsize=4.8, loc="lower right")
    else:
        ax.text(0.5, 0.5, "still running", transform=ax.transAxes, ha="center", va="center", fontsize=6.5, color=F.SOFT)
        ax.set_xticks([])
        ax.set_yticks([])
    F.letter(fig, 4.75, y + 0.28, "b", txt("A4_b", "Telling the types apart event by event, in mice the model never saw"), width=3.2)
    y2 = y + 3.3
    # what the passing models lean on: the Halo set's all-event run
    src_word = "Halo set"
    mi = ml_run(ML_SETS[0][0])[1].get("most_important") or {}
    F.letter(fig, 0.5, y2 + 0.2, "c", txt("A4_c", "What the models that reach the bar lean on (MOST IMPORTANT; %s; all events)" % src_word), width=7.3)
    yy = y2 + 0.45
    import re as _re
    shown = 0
    for t in ML_TG:
        m = mi.get(t)
        if not m or not m.get("models") or not str(m.get("basis", "")).startswith("models that reached the bar"):
            continue
        shown += 1
        ms = "; ".join(measure_words(it["item"]) for it in (m.get("measures") or [])[:6])
        def fam(s_):
            s_ = _re.sub(r"^filter ([0-9]+)_([0-9]+)$", r"filtered \1-\2 Hz", s_)
            s_ = _re.sub(r"^before/after ([0-9]+-[0-9]+)$", r"\1 Hz power before / after", s_)
            s_ = _re.sub(r"^before/after (.+)$", r"\1 before / after", s_)
            return s_.replace("ds type", "DS type")
        fs = "; ".join(fam(it["item"]) for it in (m.get("families") or [])[:4])
        yy += F.put(fig, 0.6, yy, "%s (%d model%s at the bar).  Measures: %s.  Families: %s." % (
            ML_TW[t], len(m["models"]), "" if len(m["models"]) == 1 else "s", ms, fs), 7.3, size=6.0) + 0.07
    left = [ML_TW[t] for t in ML_TG if not (str((mi.get(t) or {}).get("basis", "")).startswith("models that reached the bar"))]
    if left:
        yy += F.put(fig, 0.6, yy, "%s: no model reached the bar, so nothing is listed." % ", ".join(left), 7.3, size=6.0, color=F.SOFT) + 0.07
    yy += F.put(fig, 0.6, yy, "u: depth on each mouse's own scale, 0 at the upper blade's sink and 1 at the lower blade's.", 7.3, size=6.0,
                color=F.SOFT)
    F.put(fig, 0.5, yy + 0.15, txt("A4_note"), 7.5, size=6.2, color=F.SOFT)
    save(fig, "ml_types")


# ============================================================================ 7 DS2 specificity
def p_ds2():
    fig, y = G.page("B · DS2 SPECIFICITY", title=txt("B1_title", "DS2 specificity by genotype"), results=txt("B1_results"))
    keys = [("q2|si", "Separation index of DS1 and DS2", ""), ("spec|ds2_width", "DS2 sink spread in depth", "µm"),
            ("spec|ds2_outer", "Share of the DS2 sink spilling outward", "share"), ("spec|composite", "DS2 specificity score", "z"),
            ("q2|ds2_share", "DS2 share of typed DS", "share"), ("spec|ds1_width", "DS1 sink spread in depth", "µm"),
            ("spec|all_width", "Sink spread, every DS", "µm"), ("spec|ds2_cen", "DS2 sink centroid", "µm")]
    for i, (k, ttl, unit) in enumerate([k for k in keys if k[0] in R["m"]][:8]):
        r_, c_ = divmod(i, 4)
        panel(fig, 0.95 + c_ * 1.9, y + 0.6 + r_ * 3.0, 1.35, 2.0, "abcdefgh"[i], txt("B1_" + k, ttl), key=k, ylabel=unit, tw=1.75,
              src=LAM, other=R if R43 else None)
    F.put(fig, 0.5, y + 6.4, txt("B1_note"), 7.5, size=6.2, color=F.SOFT)
    save(fig, "07_ds2_specificity")


def p_behavior():
    fig, y = G.page("B · DS2 SPECIFICITY AND ACTIVE AVOIDANCE", title=txt("B2_title", "Behavior"), results=txt("B2_results"))
    aa = R.get("aa") or []
    if not aa:
        save(fig, "08_behavior")
        return
    import pandas as pd
    A = pd.DataFrame(aa)
    beh = [("shocks|d2_minus_d1", "Shocks, day 2 minus day 1\n(lower = learned more)"), ("entrances|d2_minus_d1", "Entrances, day 2 minus day 1\n(lower = learned more)"),
           ("shocks|overnight", "Shocks, first of day 2 minus\nlast of day 1 (overnight)")]
    # a-c: genotype in all active-avoidance mice
    for i, (col, lab_) in enumerate(beh):
        ax = F.axes_in(fig, 0.95 + i * 2.5, y + 0.55, 1.8, 1.9)
        for k, g in enumerate(G.GORD):
            v = A[A.yh == g][col].dropna().to_numpy(float)
            xs = k + (np.random.RandomState(k).rand(v.size) - 0.5) * 0.45
            ax.scatter(xs, v, s=7, color=G.GCOL[g], alpha=0.55, lw=0)
            ax.plot([k - 0.28, k + 0.28], [np.median(v)] * 2, color=F.INK, lw=1.2)
            ds_l = [l for l in LABS if l in set(A.lab)]
        for l in [l for l in LABS if l in set(A.lab)]:
            v = float(A[A.lab == l][col].iloc[0])
            k = G.GORD.index(GENO[l])
            ax.scatter([k + 0.33], [v], s=26, facecolor="white", edgecolor=G.GCOL[GENO[l]], lw=1.0, zorder=5)
            ax.text(k + 0.42, v, l[1:], fontsize=4.8, color=F.SOFT, va="center")
        ax.set_xticks(range(3))
        ax.set_xticklabels(G.GORD)
        ax.set_ylabel(lab_, fontsize=6)
        ax.set_xlim(-0.6, 2.9)
    F.letter(fig, 0.5, y + 0.3, "a", txt("B2_a", "Active avoidance by genotype, every mouse that ran it (dots); ringed: the five that also have a DS recording"), width=7.3)
    y2 = y + 2.85
    link = LAM.get("aa_link") or []
    ek = ("spec|composite", "q2|si", "spec|ds2_width")
    for i, (e, lab_e) in enumerate(zip(ek, ("DS2 specificity score (z)", "Separation index, DS1 vs DS2", "DS2 sink spread (µm)"))):
        for j, (col, lab_b) in enumerate(beh[:2]):
            ax = F.axes_in(fig, 0.95 + i * 2.5, y2 + 0.55 + j * 2.3, 1.8, 1.55)
            ev = (LAM["m"].get(e) or {}).get("values", {})
            bv = (R.get("aa_vals") or {}).get(col, {})
            G.scatter_xy(ax, ev, bv, LABS, xlabel=lab_e if j == 1 else "", ylabel=lab_b if i == 0 else "")
            hit = [r for r in link if r["ephys"] == e and r["behavior"] == col]
            if hit:
                ax.set_title("ρ %+.2f, P %s (n %d)" % (hit[0]["rho"], F.pnum(hit[0]["p"]), hit[0]["n"]), fontsize=5.4, loc="left", pad=2,
                             color=F.SOFT)
    F.letter(fig, 0.5, y2 + 0.3, "b", txt("B2_b", "The five mice with both: DS2 specificity against learning and against overnight loss"), width=7.3)
    F.put(fig, 0.5, y2 + 5.15, txt("B2_note"), 7.5, size=6.2, color=F.SOFT)
    save(fig, "08_behavior")


# ============================================================================ 9 the hilus, SST and PV
def p_hilus():
    fig, y = G.page("C · THE HILUS, SST AND PV", title=txt("C_title", "The hilus"), results=txt("C_results"))
    keys = TEXT.get("C_keys") or [k for k in R["m"] if R["m"][k]["sec"] in ("hilus", "sst", "pv")][:8]
    for i, k in enumerate(keys[:8]):
        if k not in R["m"]:
            continue
        r_, c_ = divmod(i, 4)
        panel(fig, 0.95 + c_ * 1.9, y + 0.6 + r_ * 3.0, 1.35, 2.0, "abcdefgh"[i], txt("C_" + k, W(k)), key=k, src=LAM, other=R if R43 else None,
              ylabel=R["m"][k]["unit"], tw=1.75)
    F.put(fig, 0.5, y + 6.4, txt("C_note"), 7.5, size=6.2, color=F.SOFT)
    save(fig, "09_hilus")


# ============================================================================ 10 the ladder
def p_ladder():
    fig, y = G.page("D · THE DS, BT AND IED LADDER", title=txt("D1_title", "The ladder"), results=txt("D1_results"))
    ax = F.axes_in(fig, 0.95, y + 0.5, 4.3, 2.2)
    for j, l in enumerate(LABS):
        c = R["counts"][("halo", l)]
        n = max(1, sum(c.values()))
        bot = 0
        for k in ("BT", "IED", "outside"):
            ax.bar(j, 100.0 * c[k] / n, 0.65, bottom=bot, color=G.KCOL[k], lw=0)
            bot += 100.0 * c[k] / n
        ax.text(j, bot + 0.3, "%d" % (c["BT"] + c["IED"]), ha="center", va="bottom", fontsize=5.2, color=F.SOFT)
    ax.set_xticks(range(len(LABS)))
    ax.set_xticklabels(LABS, fontsize=5.8, rotation=30, ha="right")
    for tl, l in zip(ax.get_xticklabels(), LABS):
        tl.set_color(G.GCOL[GENO[l]])
    ax.set_ylabel("% of the mouse's Lock events")
    ax.text(0, 1.03, "purple BT, red IED class, gray outside both; the number: BT + IED-class events", transform=ax.transAxes, fontsize=5.4,
            color=F.SOFT, va="bottom")
    F.letter(fig, 0.5, y + 0.28, "a", txt("D1_a", "What is not a DS, mouse by mouse (Halo workflow)"), width=4.6)
    panel(fig, 5.95, y + 0.5, 1.6, 2.2, "b", txt("D1_b", "BTs per minute"), key="bt_rate", ylabel="BTs per minute", tw=2.0)
    y2 = y + 3.15
    feats = (("amp", "Amplitude (µV)", True), ("hf", "Fast power (dB)", False), ("hw", "Half-width (ms)", False))
    for i, (f, lab_, lg) in enumerate(feats):
        ax = F.axes_in(fig, 0.95 + i * 2.5, y2 + 0.5, 1.9, 2.0)
        for l in LABS:
            fe = R["rc_feat"][l]
            xs, ys = [], []
            for k, cls in enumerate(("DS", "BT", "IED")):
                if fe["n"][cls] >= (5 if cls == "BT" else 1) and np.isfinite(fe[cls][f]):
                    xs.append(k)
                    ys.append(fe[cls][f])
            if len(xs) >= 2:
                ax.plot(xs, ys, "-", color=G.GCOL[GENO[l]], lw=0.8, alpha=0.8)
                ax.scatter(xs, ys, s=12, color=G.GCOL[GENO[l]], zorder=3)
                ax.text(xs[-1] + 0.06, ys[-1], l[1:], fontsize=4.8, color=F.SOFT, va="center")
        if lg:
            from matplotlib.ticker import FixedLocator, FixedFormatter, NullFormatter
            ax.set_yscale("log")
            tk = [500, 1000, 2000, 3000]                 # plain microvolts, not powers of ten
            ax.yaxis.set_major_locator(FixedLocator(tk))
            ax.yaxis.set_major_formatter(FixedFormatter(["{:,}".format(v) for v in tk]))
            ax.yaxis.set_minor_formatter(NullFormatter())
        ax.set_xticks([0, 1, 2])
        ax.set_xticklabels(["DS", "BT", "IED"])
        ax.set_xlim(-0.3, 2.6)
        ax.set_ylabel(lab_)
    F.letter(fig, 0.5, y2 + 0.28, "c", txt("D1_c", "Each mouse's median DS, BT and IED-class event on Root Canal's three numbers (mice with 5 BTs or more; IED class where the mouse has one)"), width=7.3)
    F.put(fig, 0.5, y2 + 2.95, txt("D1_note"), 7.5, size=6.2, color=F.SOFT)
    save(fig, "10_ladder")


def p_ladder2():
    fig, y = G.page("D · THE LADDER IN DEPTH: WHERE EACH CLASS'S SINK SITS", title=txt("D2_title", "Depth profiles by class"),
                    results=txt("D2_results"))
    lam = LAM.get("laminar_classes") or {}
    show = [l for l in LABS if l in lam and "TZ" in lam[l]["classes"] and lam[l]["classes"]["TZ"]["n"] >= 5]
    for i, l in enumerate(show[:6]):
        r_, c_ = divmod(i, 3)
        ax = F.axes_in(fig, 0.95 + c_ * 2.45, y + 0.55 + r_ * 3.0, 1.75, 2.3)
        d = lam[l]
        rows = np.arange(len(d["classes"]["DS"]["mean"]))
        k = LAM["landmarks"][l]
        u = (rows - k["U"]) / (k["L"] - k["U"])
        ref = max(1e-12, -min(d["classes"]["DS"]["mean"][k["rowU"]], d["classes"]["DS"]["mean"][k["rowL"]]))
        for c in ("DS", "TZ", "IED", "far"):
            if c in d["classes"] and d["classes"][c]["n"] >= (1 if c == "IED" else 3):
                ax.plot(np.asarray(d["classes"][c]["mean"]) / ref, u, color=G.KCOL[c], lw=1.0 if c != "DS" else 1.4,
                        label="%s (%d)" % ({"DS": "DS", "TZ": "BT", "IED": "IED class", "far": "outside"}[c], d["classes"][c]["n"]))
        gu = (k["GU"] - k["U"]) / (k["L"] - k["U"])
        gl = (k["GL"] - k["U"]) / (k["L"] - k["U"])
        ax.axhspan(gu, gl, color="#f6edd9", zorder=0)
        ax.axvline(0, color=F.FAINT, lw=0.5)
        ax.set_ylim(1.6, -0.6)
        ax.set_yticks([0, gu, gl, 1])
        ax.set_yticklabels(["upper sink", "", "", "lower sink"], fontsize=5.4)
        ax.text(1.02, 0.5 * (gu + gl), "cell layers\nand hilus", transform=ax.get_yaxis_transform(), fontsize=5.0, color="#a07a2a", va="center")
        ax.set_xlabel("CSD at the peak (1 = DS sink)", fontsize=5.8)
        ax.set_title("%s %s" % (l, GENO[l]), fontsize=6.4, color=G.GCOL[GENO[l]], loc="left", pad=2)
        ax.legend(frameon=False, fontsize=5.0, loc="lower left", handlelength=1.2)
    F.letter(fig, 0.5, y + 0.3, "a", txt("D2_a", "Mean CSD at the event's peak down the shank, each class on the mouse's own DS sink scale (mice with 5 BTs or more)"), width=7.3)
    F.put(fig, 0.5, y + 6.45, txt("D2_note"), 7.5, size=6.2, color=F.SOFT)
    save(fig, "11_ladder_depth")


# ============================================================================ 12-13 Jeremy's questions, condensed
def p_jeremy(part):
    if part == 1:
        fig, y = G.page("E · JEREMY'S EIGHT QUESTIONS, ASKED OF THE TEN MICE (1 TO 4)", title=txt("E1_title", "Questions 1 to 4"),
                        results=txt("E1_results"))
        keys = TEXT.get("E1_keys") or ["q1|sink|v6", "q1|out", "q2|si", "q2|ds2_share", "q3|tight|v6|uMML", "q3|tight|v6|lMML",
                                       "q4|dom|tight|5-100|DS|uMML", "q4|dom|tight|5-100|DS|lMML"]
        name = "12_jeremy_1_4"
    else:
        fig, y = G.page("E · JEREMY'S EIGHT QUESTIONS, ASKED OF THE TEN MICE (5 TO 8)", title=txt("E2_title", "Questions 5 to 8"),
                        results=txt("E2_results"))
        keys = TEXT.get("E2_keys") or ["q3|tight|b_none|uMML", "q4|gain|tight|notch|DS|uMML", "bt_rate", "bt_share", "bt_minus_ds_hf",
                                       "bt_minus_ds_amp", "q4|gain|tight|notch|TZ|uMML", "q4|gain|tight|1-300|TZ|lMML"]
        name = "13_jeremy_5_8"
    for i, k in enumerate([k for k in keys if k in R["m"]][:8]):
        r_, c_ = divmod(i, 4)
        panel(fig, 0.95 + c_ * 1.9, y + 0.6 + r_ * 3.0, 1.35, 2.0, "abcdefgh"[i], txt("E_" + k, W(k)), key=k, src=LAM, other=R if R43 else None,
              ylabel=R["m"][k]["unit"], tw=1.75)
    F.put(fig, 0.5, y + 6.4, txt("E%d_note" % part), 7.5, size=6.2, color=F.SOFT)
    save(fig, name)


# ============================================================================ 3 contacts 42 and 43
PRE = os.path.join(HERE, "..", "prelude")
P0 = pickle.load(open(os.path.join(PRE, "prelude.pkl"), "rb")) if os.path.isfile(os.path.join(PRE, "prelude.pkl")) else None
P43 = pickle.load(open(os.path.join(PRE, "prelude_round1.pkl"), "rb")) if os.path.isfile(os.path.join(PRE, "prelude_round1.pkl")) else None
_PRAW = os.path.join(HERE, "..", "..", "..", "KCNT1_DS_10Mice_112826", "code", "prelude", "prelude.pkl")
PRAW = pickle.load(open(_PRAW, "rb")) if os.path.isfile(_PRAW) else None
LABLAYERS = {   # the lab's own StrataScope labels (contacts), on the two recordings that have them; a check only
    "m1606": {"upper MML": (25, 28), "upper GCL": (29, 34), "hilus": (35, 44), "lower GCL": (45, 51), "lower MML": (52, 57)},
    "m306": {"upper MML": (30, 34), "upper GCL": (35, 38), "hilus": (39, 46), "lower GCL": (47, 52), "lower MML": (53, 59)}}


def p_csc43():
    fig, y = G.page("CHECK · CONTACTS 42 AND 43", title=txt("F_title", "Contacts 42 and 43"), results=txt("F_results"))
    if P0 is None:
        save(fig, "03_contacts42_43")
        return
    H0, H1 = P0["halo"], (P43 or {"halo": {}})["halo"]
    # a  every contact's gain, as recorded (the 11-28 reads, nothing made again)
    ax = F.axes_in(fig, 0.95, y + 0.45, 3.1, 1.75)
    for l in LABS:
        g = np.asarray(((PRAW or {"halo": {}})["halo"].get(l) or {}).get("gain", []), float)
        if g.size:
            ax.plot(np.arange(1, g.size + 1), g, "-", color=G.GCOL[GENO[l]], lw=0.7, alpha=0.85)
    ax.axhline(1, color=F.FAINT, lw=0.5)
    for c_ in (42, 43):
        ax.axvline(c_, color="#c2571a", lw=0.5, ls=(0, (2, 2)))
    ax.set_xlim(20, 64)
    ax.set_ylim(0.8, 1.2)
    ax.set_xlabel("Contact (top of the shank = 1)")
    ax.set_ylabel("Gain against its neighbours" + chr(10) + "(1 = in line), as recorded")
    F.letter(fig, 0.5, y + 0.25, "a", txt("F_a", "Each contact's gain as recorded"), width=3.6)
    # b  one mouse, round 1 against round 2
    l = txt("F_mouse", "m1609")
    ax = F.axes_in(fig, 4.75, y + 0.45, 3.1, 1.75)
    for D_, col, lab_ in ((P43, "#9aa1ad", "round 1 (43 made again)"), (P0, "#2f6db5", "now (42 and 43)")):
        if D_ is None or l not in D_["halo"]:
            continue
        d = D_["halo"][l]
        m = np.asarray(d["mean_csd_peak"], float)
        k = d.get("landmarks") or {}
        ref = max(1e-12, np.nanmax(np.abs(m)))
        ax.plot(np.arange(1, m.size + 1), m / ref, color=col, lw=1.0, label=lab_)
        for key in ("rowU", "rowL"):
            if k.get(key) is not None:
                ax.plot([k[key] + 1], [m[k[key]] / ref], marker="v", color=col, ms=4)
    a_, b_ = H0[l]["band"]
    ax.plot([a_ + 1, b_ + 1], [1.12, 1.12], color=F.INK, lw=2.0, solid_capstyle="butt")
    ax.axhline(0, color=F.FAINT, lw=0.5)
    for c_ in (42, 43):
        ax.axvline(c_, color="#c2571a", lw=0.5, ls=(0, (2, 2)))
    ax.set_xlim(20, 64)
    ax.set_xlabel("Contact")
    ax.set_ylabel("CSD at the DS peak" + chr(10) + "(sink down, own scale)")
    ax.legend(frameon=False, fontsize=5.4, loc="lower left")
    F.letter(fig, 4.3, y + 0.25, "b", txt("F_b", "%s: your band (bar) and the battery's two main sinks (triangles), round 1 and round 2" % l), width=3.6)
    # c  the table: band, sinks, winner index, round 1 and round 2
    y2 = y + 2.75
    F.letter(fig, 0.5, y2, "c", txt("F_c", "Every recording: your band, the main sinks and the winner's index, round 1 > round 2"), width=7.3)
    cols = ["Mouse", "Band (contacts)", "Upper main sink", "Lower main sink", "Winner's index", "The lab's layer labels"]
    xs = [0.6, 1.4, 2.75, 3.95, 5.05, 6.15]
    yy = y2 + 0.15
    for x_, c_ in zip(xs, cols):
        F.put(fig, x_, yy, c_, 1.4, size=6.0, weight="bold", color=F.SOFT)
    yy += 0.2
    for l in LABS:
        d0 = H1.get(l) or {}
        d1 = H0.get(l) or {}
        k0, k1 = d0.get("landmarks") or {}, d1.get("landmarks") or {}

        def bb(d):
            return "%d-%d" % (d["band"][0] + 1, d["band"][1] + 1) if d.get("band") else "-"

        def rr(k, key):
            return "%d" % (k[key] + 1) if k.get(key) is not None else "-"

        def si(d):
            if d.get("winner_si") is None:
                return "none"
            ty = d.get("types") or {}
            return "%.2f%s" % (d["winner_si"], "*" if ty and min(ty.get("ds1", 0), ty.get("ds2", 0)) < 5 else "")
        lab_ = LABLAYERS.get(l)
        lt = ("upper MML %d-%d, hilus %d-%d" % (lab_["upper MML"] + lab_["hilus"])) if lab_ else ""
        row = [l, bb(d1), "%s  >  %s" % (rr(k0, "rowU"), rr(k1, "rowU")), "%s  >  %s" % (rr(k0, "rowL"), rr(k1, "rowL")),
               "%s  >  %s" % (si(d0), si(d1)), lt]
        for x_, v in zip(xs, row):
            F.put(fig, x_, yy, v, 1.9, size=6.0, color=G.GCOL[GENO[l]] if x_ == xs[0] else F.INK, weight="bold" if x_ == xs[0] else "normal")
        yy += 0.175
    F.put(fig, 0.6, yy + 0.02, "* the split exists only under the 2-event floor (no row leaves 5 DS1 and 5 DS2 events once DS3 is out); "
          "shown on the pages, not used by the battery or the ML.", 7.2, size=5.6, color=F.SOFT)
    yy += 0.3
    # d  the battery's laminar family, round 1 against round 2
    F.letter(fig, 0.5, yy + 0.12, "d", txt("F_d", "Laminar tests with P under 0.05, round 1 against round 2"), width=7.3)
    ax = F.axes_in(fig, 0.95, yy + 0.4, 3.2, 1.5)
    cons = ["dose_all", "WT_vs_Het", "WT_vs_Hom", "Het_vs_Hom", "WT_vs_mutant"]
    for j_, (Rx, col, lab_) in enumerate(((R1, "#9aa1ad", "round 1"), (R, "#2f6db5", "now"))):
        if Rx is None:
            continue
        fam = {(f["family"], f["contrast"]): f for f in Rx["battery"]["main"]["families"]}
        v = [100.0 * fam[("laminar", c)]["p05"] / fam[("laminar", c)]["n"] if ("laminar", c) in fam and fam[("laminar", c)]["n"] else np.nan for c in cons]
        ax.bar(np.arange(len(cons)) + (j_ - 0.5) * 0.36, v, 0.34, color=col, lw=0, label=lab_)
    ax.axhline(5, color=F.INK, lw=0.6, ls=(0, (3, 2)))
    ax.text(-0.45, 5.4, "5% = chance", fontsize=5.4, ha="left", va="bottom", color=F.SOFT)
    ax.set_xticks(range(len(cons)))
    ax.set_xticklabels([CW[c] for c in cons], fontsize=6)
    ax.set_ylabel("% of laminar tests, P < 0.05")
    ax.legend(frameon=False, fontsize=5.4, loc="upper left")
    F.put(fig, 4.55, yy + 0.4, txt("F_note"), 3.4, size=6.1, color=F.INK)
    save(fig, "03_contacts42_43")


# ============================================================================ 15 every mouse
def p_every():
    fig, y = G.page("EVERY MOUSE", title="Every mouse's numbers (Halo set)")
    keys = TEXT.get("every_keys") or ["ds_rate", "bt_rate", "ied_rate", "strict_outside_share", "rc_amp_ds", "rc_hf_ds", "rc_hw_ds", "q1|sink|v6",
                                      "q1|out", "q2|si", "q2|ds2_share", "spec|ds2_width", "spec|ds2_outer", "spec|composite", "hil|ds_hilus"]
    keys = [k for k in keys if k in R["m"]]
    xs0 = 2.75
    cw = (8.0 - xs0) / len(LABS)
    for j, l in enumerate(LABS):
        F.put(fig, xs0 + j * cw, y, "%s\n%s" % (l, GENO[l]), cw, size=5.8, weight="bold", color=G.GCOL[GENO[l]])
    y += 0.32
    for k in keys:
        F.put(fig, 0.5, y, W(k), 2.2, size=5.6)
        for j, l in enumerate(LABS):
            v = V(k).get(l, np.nan)
            F.put(fig, xs0 + j * cw, y, num(v), cw, size=5.6)
        y += max(0.2, 0.09 * (len(W(k)) // 48 + 1) + 0.08)
    y += 0.15
    F.put(fig, 0.5, y, "Strict set (the check): " + txt("every_strict", ""), 7.5, size=6.2, color=F.SOFT)
    save(fig, "15_every_mouse")


# ============================================================================ 16 twenty questions
def p_questions():
    fig, y = G.page("QUESTIONS FOR YOU", title="Twenty questions, each of which changes what is built next")
    qs = TEXT.get("questions") or []
    for i, q in enumerate(qs):
        y += F.put(fig, 0.5, y, "%d. %s" % (i + 1, q), 7.5, size=6.6) + 0.07
    save(fig, "16_questions")


if __name__ == "__main__":
    os.makedirs(PAGES, exist_ok=True)
    only = sys.argv[1:]
    steps = [("cover", p_cover), ("read", p_read), ("csc43", p_csc43), ("battery", p_battery), ("battery_dots", p_battery_dots), ("ml", p_ml),
             ("ml2", p_ml2), ("ds2", p_ds2), ("behavior", p_behavior), ("hilus", p_hilus), ("ladder", p_ladder), ("ladder2", p_ladder2),
             ("jeremy1", lambda: p_jeremy(1)), ("jeremy2", lambda: p_jeremy(2)), ("every", p_every)]   # the questions page was dropped (2026-11-28): the user asked for the questions to shape the work, not to be answered after it
    for name, fn in steps:
        G._PAGE[0] = [s[0] for s in steps].index(name)
        if only and name not in only:
            continue
        fn()
        print("page", name, flush=True)
    if not only:
        # the merged menu: every page in its order, beside the prelude in the run folder
        from pypdf import PdfReader, PdfWriter
        import re as _re
        pdfs = sorted((f for f in os.listdir(PAGES) if f.endswith(".pdf") and _re.match(r"^[0-9]{2}_", f)), key=lambda f: int(f[:2]))
        wr = PdfWriter()
        for f in pdfs:
            wr.append(os.path.join(PAGES, f))
        merged = os.environ.get("KMENU_PDF", os.path.join(HERE, "..", "..", "KCNT1_DS_Menu_112826.pdf"))
        with open(merged, "wb") as fh:
            wr.write(fh)
        print("merged", os.path.abspath(merged), len(PdfReader(merged).pages), "pages:", ", ".join(pdfs))
