"""Twenty candidate stories from the round 2 reports, each set against the KCNT1 poster ("A Failing Dentate Gate: Hilar
Inhibition Gives Way Before Seizures Spread in KCNT1 Gain-of-Function Mice"; v11), for the user to keep ten of on the review
site (stories.html). Light: reads kres2.pkl, the preludes and ../ml/kml.pkl; draws one small figure per story.

  python kstories.py <review site folder>

Writes <site>/stories.json and <site>/img/stories/sNN.png.
"""
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "vacc"))
os.environ.setdefault("KBAT", os.path.join(HERE, "..", "battery"))
os.environ.setdefault("KMICE", os.path.join(HERE, "..", "kmice.json"))
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import kfig as G  # noqa: E402
import kload  # noqa: E402

SITE = sys.argv[1]
IMG = os.path.join(SITE, "img", "stories")
os.makedirs(IMG, exist_ok=True)
plt.rcParams.update({"font.family": "Arial", "font.size": 7, "axes.spines.top": False, "axes.spines.right": False})
R = kload.load("kres2.pkl")
LABS, GENO = R["labs"], R["geno"]
TESTED = [l for l in LABS if l != "m531"]
PRE = pickle.load(open(os.path.join(HERE, "..", "prelude", "prelude.pkl"), "rb"))
PRE1 = pickle.load(open(os.path.join(HERE, "..", "prelude", "prelude_round1.pkl"), "rb"))
MLP = os.path.join(HERE, "..", "ml", "kml.pkl")
ML = pickle.load(open(MLP, "rb")) if os.path.isfile(MLP) else None
GCOL = {"WT": "#8c8c8c", "Het": "#e08a1e", "Hom": "#6a3d9a"}
POSTER = {"A": "A · Behavior (learning suffers with age)", "B": "B · IEDs start in the hilus", "C": "C · The two-step discharge is two DS",
          "D": "D · IED rates by genotype (urethane)", "E": "E · Seizure onset (m459)", "F": "F · SST optogenetics (SST follows light at 5 Hz)",
          "G": "Conclusion · Hilar inhibition gives way first", "M": "Methods (not on the poster)"}


def pw(x):
    if x is None or not np.isfinite(x):
        return "n/a"
    return "< 0.001" if x < 0.001 else ("%.3f" % x if x < 0.01 else "%.2f" % x)


def t(k, c):
    return (R["t"].get(k) or {}).get(c) or {}


def best(k):
    out = None
    for c, v in (R["t"].get(k) or {}).items():
        if isinstance(v, dict) and np.isfinite(v.get("p", np.nan)) and c != "three" and (out is None or v["p"] < out[1]):
            out = (c, v["p"], v.get("rho", v.get("g")))
    return out


CW = {"dose": "gene dose", "WT_Het": "WT vs Het", "WT_Hom": "WT vs Hom", "Het_Hom": "Het vs Hom", "WT_mutant": "WT vs mutant", "female": "dose, females"}


def stat(k, c=None):
    c, pv, e = (c, t(k, c)["p"], t(k, c).get("rho", t(k, c).get("g"))) if c else best(k)
    return "%s %s %+.2f, P %s" % (CW.get(c, c), "ρ" if c in ("dose", "female") else "g", e, pw(pv))


def dots(name, key, ylabel, title=""):
    fig, ax = plt.subplots(figsize=(2.6, 2.2), dpi=200)
    G.geno_dots(ax, (R["m"][key] or {})["values"], R["t"].get(key, {}), ylabel=ylabel, hollow=("m531",))
    ax.set_title(title, fontsize=7, loc="left")
    ax.text(0, -0.17, G.test_words(R["t"].get(key, {})), transform=ax.transAxes, fontsize=6, va="top")
    fig.tight_layout()
    fig.savefig(os.path.join(IMG, name + ".png"))
    plt.close(fig)
    return "img/stories/%s.png" % name


def counts_fig(name):
    fig, ax = plt.subplots(figsize=(2.9, 2.2), dpi=200)
    for j, l in enumerate(LABS):
        c = R["counts"][("halo", l)]
        n = max(1, sum(c.values()))
        ax.bar(j, 100.0 * c["IED"] / n, 0.65, color="#d62728")
        ax.text(j, 100.0 * c["IED"] / n + 0.2, "%d" % c["IED"], ha="center", fontsize=5.5)
    ax.set_xticks(range(len(LABS)))
    ax.set_xticklabels(LABS, rotation=40, ha="right", fontsize=5.5)
    for tl, l in zip(ax.get_xticklabels(), LABS):
        tl.set_color(GCOL[GENO[l]])
    ax.set_ylabel("IED class, % of Lock events")
    fig.tight_layout()
    fig.savefig(os.path.join(IMG, name + ".png"))
    plt.close(fig)
    return "img/stories/%s.png" % name


def rc_fig(name):
    """Every Halo-workflow event on Root Canal's amplitude and fast power: IED class red, the WT mice's IED-class events ringed."""
    import pandas as pd
    rc = pd.DataFrame(PRE["rc"])
    kind = {"ds": "DS", "halo_ds": "DS", "both": "BT", "halo_amb": "BT", "pspike": "IED", "halo_pspike": "IED"}
    rc["kind"] = rc["cls"].map(kind).fillna("outside")
    h = rc[rc.wf == "halo"]
    fig, ax = plt.subplots(figsize=(2.9, 2.3), dpi=200)
    for k, col, sz in (("DS", "#2f6db5", 1.5), ("BT", "#8e44ad", 2.5), ("IED", "#d62728", 5)):
        q = h[h.kind == k]
        ax.scatter(q["amp"], q["hf"], s=sz, color=col, alpha=0.5 if k != "IED" else 0.9, lw=0, rasterized=True, label=k)
    w = h[(h.kind == "IED") & h.lab.map(GENO).eq("WT")]
    ax.scatter(w["amp"], w["hf"], s=28, facecolor="none", edgecolor="k", lw=0.7, label="WT, IED class")
    ax.set_xscale("log")
    ax.set_xlabel("Amplitude (µV)")
    ax.set_ylabel("Fast power (dB)")
    ax.legend(frameon=False, fontsize=5, markerscale=2, loc="lower right")
    fig.tight_layout()
    fig.savefig(os.path.join(IMG, name + ".png"))
    plt.close(fig)
    return "img/stories/%s.png" % name


def profiles_fig(name, cls):
    lam = R.get("laminar_classes") or {}
    fig, ax = plt.subplots(figsize=(2.6, 2.4), dpi=200)
    for l in TESTED:
        d = lam.get(l)
        if not d or cls not in d["classes"] or d["classes"][cls]["n"] < (3 if cls == "IED" else 5):
            continue
        k = R["landmarks"][l]
        rows = np.arange(len(d["classes"]["DS"]["mean"]))
        u = (rows - k["U"]) / (k["L"] - k["U"])
        ref = max(1e-12, -min(d["classes"]["DS"]["mean"][k["rowU"]], d["classes"]["DS"]["mean"][k["rowL"]]))
        ax.plot(np.asarray(d["classes"]["DS"]["mean"]) / ref, u, color=GCOL[GENO[l]], lw=0.6, alpha=0.5)
        ax.plot(np.asarray(d["classes"][cls]["mean"]) / ref, u, color=GCOL[GENO[l]], lw=1.1, ls=(0, (3, 1.5)))
    ax.axvline(0, color="#bbb", lw=0.5)
    ax.set_ylim(1.6, -0.6)
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["upper sink", "lower sink"])
    ax.set_xlabel("CSD at the peak (1 = the mouse's DS sink)")
    ax.set_title("solid DS, dashed %s" % ("IED class" if cls == "IED" else "BT"), fontsize=7, loc="left")
    fig.tight_layout()
    fig.savefig(os.path.join(IMG, name + ".png"))
    plt.close(fig)
    return "img/stories/%s.png" % name


def si_fig(name):
    fig, ax = plt.subplots(figsize=(2.9, 2.2), dpi=200)
    H, H1 = PRE["halo"], PRE1["halo"]
    for j, l in enumerate(LABS):
        a = (H1.get(l) or {}).get("winner_si")
        b = (H.get(l) or {}).get("winner_si")
        ty = (H.get(l) or {}).get("types") or {}
        fl = ty and min(ty.get("ds1", 0), ty.get("ds2", 0)) < 5
        if a is not None:
            ax.scatter([j], [a], s=16, facecolor="white", edgecolor=GCOL[GENO[l]], zorder=3)
        if b is not None:
            ax.scatter([j], [b], s=20, color=GCOL[GENO[l]] if not fl else "white", edgecolor=GCOL[GENO[l]], zorder=4,
                       marker="o" if not fl else "D")
    ax.axhline(0.45, color="#2a6fb0", lw=0.7, ls=(0, (3, 2)))
    ax.set_xticks(range(len(LABS)))
    ax.set_xticklabels(LABS, rotation=40, ha="right", fontsize=5.5)
    for tl, l in zip(ax.get_xticklabels(), LABS):
        tl.set_color(GCOL[GENO[l]])
    ax.set_ylabel("DS1 / DS2 separation index")
    ax.set_title("open round 1, filled round 2; diamond: 2-event floor", fontsize=6, loc="left")
    fig.tight_layout()
    fig.savefig(os.path.join(IMG, name + ".png"))
    plt.close(fig)
    return "img/stories/%s.png" % name


def notch_fig(name):
    fig, ax = plt.subplots(figsize=(2.6, 2.3), dpi=200)
    for l in LABS:
        for Hx, ls_, a_ in ((PRE1["halo"], (0, (2, 1.5)), 0.6), (PRE["halo"], "-", 1.0)):
            m = np.asarray((Hx.get(l) or {}).get("mean_csd_peak", []), float)
            if m.size:
                ax.plot(np.arange(1, m.size + 1), m / max(1e-12, -np.nanmin(m)), ls=ls_, color=GCOL[GENO[l]], lw=0.6, alpha=a_)
    for c_ in (42, 43):
        ax.axvline(c_, color="#e08a1e", lw=0.5, ls=(0, (2, 2)))
    ax.set_xlim(34, 52)
    ax.set_xlabel("Contact")
    ax.set_ylabel("Mean CSD at the DS peak")
    ax.set_title("dashed round 1, solid round 2", fontsize=7, loc="left")
    fig.tight_layout()
    fig.savefig(os.path.join(IMG, name + ".png"))
    plt.close(fig)
    return "img/stories/%s.png" % name


def ml_bar_fig(name, rows, ylabel, bar=None):
    """rows: [(label, value, color)]."""
    fig, ax = plt.subplots(figsize=(2.9, 2.2), dpi=200)
    ax.bar(range(len(rows)), [r[1] for r in rows], color=[r[2] for r in rows], width=0.65)
    ax.set_xticks(range(len(rows)))
    ax.set_xticklabels([r[0] for r in rows], rotation=35, ha="right", fontsize=5.5)
    if bar is not None:
        ax.axhline(bar, color="#c2571a", lw=0.7, ls=(0, (3, 2)))
    ax.set_ylabel(ylabel)
    fig.tight_layout()
    fig.savefig(os.path.join(IMG, name + ".png"))
    plt.close(fig)
    return "img/stories/%s.png" % name


cnt = {}
for l in LABS:
    c = R["counts"][("halo", l)]
    cnt.setdefault(GENO[l], {"DS": 0, "BT": 0, "IED": 0, "outside": 0})
    for k in c:
        cnt[GENO[l]][k] += c[k]
ied = (R["m"]["ied_rate"])["values"]
lam = R.get("laminar_classes") or {}


def corr(l, c):
    d = lam.get(l) or {}
    if c not in d.get("classes", {}) or d["classes"][c]["n"] < (1 if c == "IED" else 5):
        return None
    a, b = np.asarray(d["classes"][c]["mean"], float), np.asarray(d["classes"]["DS"]["mean"], float)
    ok = np.isfinite(a) & np.isfinite(b)
    return float(np.corrcoef(a[ok], b[ok])[0, 1])


rIED = [x for x in (corr(l, "IED") for l in TESTED) if x is not None]
rBT = [x for x in (corr(l, "TZ") for l in TESTED) if x is not None]
GAM, MUA, G60 = "ba|prepost_30-60_near_u+0.0_+0.5", "ba|prepost_MUA_near_u+0.0_+0.5", "ba|prepost_60-100_near_u+0.0_+0.5"
hil = R["m"]["hil|ds_hilus"]["values"]
S = []


def add(**kw):
    S.append(kw)


# ---------------------------------------------------------------------------------------------------------------- IEDs
add(key="ied_dose", poster="D", fit="supports", strength="lead",
    title="IED-class events climb with gene dose in awake mice",
    finding="With the KCNT1 IED border, IED-class events number %d in WT, %d in Het and %d in Hom (pooled); per mouse the rate rises "
            "with gene dose (%s). Hom mice make %.1f to %.1f a minute, WT %.1f." % (
                cnt["WT"]["IED"], cnt["Het"]["IED"], cnt["Hom"]["IED"], stat("ied_rate", "dose"),
                min(ied[l] for l in TESTED if GENO[l] == "Hom"), max(ied[l] for l in TESTED if GENO[l] == "Hom"),
                np.mean([ied[l] for l in TESTED if GENO[l] == "WT"])),
    why="The poster's panel D shows IED rates by genotype under urethane; this is the same ordering in awake recordings.",
    caveat="The border was drawn from Hom IEDs, so Hom's rate is partly how the border was made. 9 mice, no correction.",
    fig=dots("s01", "ied_rate", "IED class per minute", "IED-class events per minute"))
add(key="ied_het", poster="D", fit="supports", strength="lead",
    title="Het mice, who drew no part of the border, carry IED-class events too",
    finding="The border came from Hom IEDs alone, yet m1609 makes %.1f IED-class events a minute and m530 %.1f; the two WT mice "
            "%.2f and %.2f. The dose ladder is not only how the border was made." % (ied["m1609"], ied["m530"], ied["m1619"], ied["m526"]),
    why="Strengthens panel D: a gene-dose effect that does not depend on circular selection.",
    caveat="Two of four Het mice (m576 and m1606 have almost none); the Het count is driven by m1609.",
    fig=counts_fig("s02"))
add(key="ied_border", poster="B", fit="context", strength="descriptive",
    title="A KCNT1 IED border from 87 hand-sorted Hom IEDs, and what it catches in WT",
    finding="You kept 87 single Hom spikes with a thin CSD sink in round 3 of the hand sort. Under the Halo rule the border catches %d "
            "WT events: one whole-shank saturation artifact (listed twice in Lock) and very large DS at the top of each WT mouse's range." %
            cnt["WT"]["IED"],
    why="Sets up panels B and D: the IED class here is defined from KCNT1's own IEDs, not PTEN's.",
    caveat="Root Canal's three numbers cannot separate the largest DS from IEDs; the ±3 mV rail clips a third of the Hom IEDs.",
    fig=rc_fig("s03"))
add(key="ied_profile", poster="B", fit="contrasts", strength="descriptive",
    title="Awake IED-class events carry the DS's depth profile, not a hilar sink",
    finding="In every mouse with IED-class events, their mean CSD at the peak matches the mouse's DS down the shank (correlation %.2f "
            "to %.2f): the deepest sinks sit in the molecular layers and the hilus is a net source." % (min(rIED), max(rIED)),
    why="The poster's panel B shows urethane IEDs that start in the hilus. Awake, the events this border catches ride the DS circuit; "
        "a state difference worth naming beside panel B.",
    caveat="The awake border may catch the largest DS rather than true IEDs (the WT check found exactly that).",
    fig=profiles_fig("s04", "IED"))
# ---------------------------------------------------------------------------------------------------------------- hilus and inhibition
add(key="hilus_source", poster="B", fit="context", strength="descriptive",
    title="The hilus is a net current source at every DS peak, in every mouse",
    finding="At the DS peak the CSD in the hilus is a source in all %d tested mice (%.2f to %.2f of the DS sink), with no genotype "
            "difference (%s)." % (len([l for l in TESTED if np.isfinite(hil.get(l, np.nan))]),
                                   min(hil[l] for l in TESTED if np.isfinite(hil.get(l, np.nan))),
                                   max(hil[l] for l in TESTED if np.isfinite(hil.get(l, np.nan))), stat("hil|ds_hilus")),
    why="Frames panel B: in awake DS the hilus is the return path; a hilar sink (an IED starting there) would stand out against it.",
    caveat="Descriptive; the hilus band comes from each recording's own landmarks.",
    fig=dots("s05", "hil|ds_hilus", "Hilus CSD at the peak (+ source)", "Hilus at the DS peak"))
add(key="gamma_after", poster="G", fit="supports", strength="lead",
    title="After each DS, gamma between the blades rises in WT and less in mutants",
    finding="30-60 Hz power 50 to 150 ms after the DS over before it, upper half between the blades: up in both WT mice, smaller or "
            "negative in most mutants (%s; %s)." % (stat(GAM, "WT_mutant"), stat(GAM, "dose")),
    why="Gamma there is paced by PV basket cells; a weaker interneuron response after each DS fits 'hilar inhibition gives way first'.",
    caveat="Two WT mice; m1603 (Hom) is the highest; does not pass the shuffled-label count.",
    fig=dots("s06", GAM, "30-60 Hz after / before (log2)", "Gamma after a DS"))
add(key="mua_after", poster="G", fit="supports", strength="lead",
    title="Local firing after each DS leans the same way",
    finding="Multi-unit power 50 to 150 ms after the DS over before, between the blades: up in both WT mice, down in three of four Het "
            "(%s)." % stat(MUA, "WT_Het"),
    why="Pairs with the gamma story: less local activity follows each DS in mutants.",
    caveat="Weak (P about 0.07); m1603 again the exception.",
    fig=dots("s07", MUA, "MUA after / before (log2)", "Multi-unit after a DS"))
add(key="outer_share", poster="F", fit="extends", strength="lead",
    title="More of the DS sink reaches the outer molecular layer in every Het mouse",
    finding="The share of the sink beyond v 1.3 (toward the outer molecular layer, where SST (HIPP) cells' axons end) is %.2f and "
            "%.2f in the two WT mice and %.2f to %.2f in the four Het (%s); Hom mixed." % (
                R["m"]["spec|all_outer"]["values"]["m1619"], R["m"]["spec|all_outer"]["values"]["m526"],
                min(R["m"]["spec|all_outer"]["values"][l] for l in TESTED if GENO[l] == "Het"),
                max(R["m"]["spec|all_outer"]["values"][l] for l in TESTED if GENO[l] == "Het"), stat("spec|all_outer", "WT_Het")),
    why="Ties to panel F (SST): the outer molecular layer is SST's territory; a DS that spreads there fits weaker SST control.",
    caveat="Layer edges come from each mouse's DS; two WT mice; Hom does not follow.",
    fig=dots("s09", "spec|all_outer", "Share of sink beyond v 1.3", "Sink in the outer layer"))
add(key="decay", poster="F", fit="extends", strength="lead",
    title="The DS sink decays faster in mutants (10-40 Hz)",
    finding="90-10%% decay of the sink under the 10-40 Hz filter: WT %.1f and %.1f ms, mutants %.1f to %.1f (%s)." % (
        R["m"]["q1|decay|b_10_40"]["values"]["m1619"], R["m"]["q1|decay|b_10_40"]["values"]["m526"],
        min(R["m"]["q1|decay|b_10_40"]["values"][l] for l in TESTED if GENO[l] != "WT"),
        max(R["m"]["q1|decay|b_10_40"]["values"][l] for l in TESTED if GENO[l] != "WT"), stat("q1|decay|b_10_40", "WT_mutant")),
    why="The sink's decay is shaped by dendritic inhibition (SST's target); a shorter decay fits a changed SST contribution.",
    caveat="Only under one filter; at the main filter the decay does not differ.",
    fig=dots("s10", "q1|decay|b_10_40", "Sink decay (ms)", "Sink decay, 10-40 Hz"))
add(key="narrow", poster="G", fit="extends", strength="lead",
    title="DSs narrow with gene dose",
    finding="Root Canal's DS half-width falls with gene dose (%s), while the DS rate, sink and fast power do not change." % stat("rc_hw_ds", "dose"),
    why="Faster DS with intact size: what shapes the DS's time course, not its drive, changes.",
    caveat="P about 0.07; m306 is the narrowest by far.",
    fig=dots("s11", "rc_hw_ds", "DS half-width (ms)", "DS half-width"))
add(key="mml_fast", poster="G", fit="extends", strength="lead",
    title="Fast power in the upper middle molecular layer is higher in Hom than Het",
    finding="DS fast-power gain in the upper blade's MML (tight layers, notch only): Het %.1f to %.1f dB, Hom %.1f to %.1f (%s; three "
            "groups ANOVA P %s)." % (
                min(R["m"]["q4|gain|tight|notch|DS|uMML"]["values"][l] for l in TESTED if GENO[l] == "Het"),
                max(R["m"]["q4|gain|tight|notch|DS|uMML"]["values"][l] for l in TESTED if GENO[l] == "Het"),
                min(R["m"]["q4|gain|tight|notch|DS|uMML"]["values"][l] for l in TESTED if GENO[l] == "Hom"),
                max(R["m"]["q4|gain|tight|notch|DS|uMML"]["values"][l] for l in TESTED if GENO[l] == "Hom"),
                stat("q4|gain|tight|notch|DS|uMML", "Het_Hom"), pw(t("q4|gain|tight|notch|DS|uMML", "three").get("p", np.nan))),
    why="Fast power riding the DS in the MML; Hom above Het fits more synchronous firing with full gene dose.",
    caveat="WT sits between them; layer from the tight rule's fallback in most mice.",
    fig=dots("s12", "q4|gain|tight|notch|DS|uMML", "Fast-power gain (dB)", "Upper MML fast power"))
add(key="intact", poster="G", fit="supports", strength="null",
    title="The DS itself is intact: rate, sink size and fast power do not change",
    finding="DS rate (%s), the DS sink (%s) and Root Canal fast power (%s) show no genotype difference." % (
        stat("ds_rate"), stat("q1|sink|v6"), stat("rc_hf_ds")),
    why="The gate framing: the input (the DS) arrives unchanged; what differs is around and after it.",
    caveat="A null with nine mice is weak evidence of no change.",
    fig=dots("s13", "q1|sink|v6", "DS sink (WT = 1)", "The DS sink"))
# ---------------------------------------------------------------------------------------------------------------- DS types
add(key="two_ds", poster="C", fit="supports", strength="descriptive",
    title="Two DS types, cleanly apart in two mice; most events in between",
    finding="With your bands and contacts 42 and 43 made again, DS1 and DS2 separate (index 0.45 or more) in m576 (%.2f) and m526 "
            "(%.2f); m1609 fell to %.2f once the false sink at 42 / 43 was gone. In most mice the largest group is DS3, whose sink sits "
            "between the two layers." % (PRE["halo"]["m576"]["winner_si"], PRE["halo"]["m526"]["winner_si"], PRE["halo"]["m1609"]["winner_si"]),
    why="Panel C's two-step discharge is read as two DS; here two types exist but are clean only in some mice.",
    caveat="The H3's 20 µm contacts put the two sinks one or two contacts apart; DS3 partly reflects that.",
    fig=si_fig("s14"))
add(key="ds2_learning", poster="A", fit="extends", strength="lead",
    title="In the four mice with both tests, a narrower DS2 sink goes with more learning",
    finding="DS2 sink spread against the change in zone entrances from day 1 to day 2: ρ %+.1f, P %s (n 4, the strongest four can give)." % (
        *(lambda r: (r[0]["rho"], pw(r[0]["p"])) if r else (np.nan, "n/a"))(
            [r for r in (R.get("aa_link") or []) if r["ephys"] == "spec|ds2_width" and r["behavior"] == "entrances|d2_minus_d1"]),),
    why="Panel A shows learning failing in mutants; DS2 specificity is the proposed link.",
    caveat="Four mice; DS2 specificity does not differ by genotype here, so the link to genotype is not shown.",
    fig=dots("s15", "spec|ds2_width", "DS2 sink spread (µm)", "DS2 sink spread"))
add(key="bt_flat", poster="D", fit="contrasts", strength="null",
    title="BTs do not climb with gene dose",
    finding="Borderline transients are %.0f%% of WT events, %.0f%% of Het and %.0f%% of Hom (%s); they carry the DS's depth profile "
            "(correlation %.2f to %.2f)." % (
                100.0 * cnt["WT"]["BT"] / sum(cnt["WT"].values()), 100.0 * cnt["Het"]["BT"] / sum(cnt["Het"].values()),
                100.0 * cnt["Hom"]["BT"] / sum(cnt["Hom"].values()), stat("bt_share", "dose"), min(rBT), max(rBT)),
    why="The ladder's middle rung does not move; only the IED-class top rung tracks gene dose.",
    caveat="Under the old (PTEN) border BTs did rise with dose; the KCNT1 border moved events between the classes.",
    fig=dots("s16", "bt_share", "BT share of Lock events", "BT share"))
add(key="contacts", poster="M", fit="context", strength="method",
    title="Contacts 42 and 43 read low on the H3; rebuilt, the false sink is gone",
    finding="As recorded contact 43 reads 4 to 15% low in nine of ten recordings and 42 low too; made again from 40, 41, 44 and 45 in "
            "every read, the notch at 42 and 43 disappears in all ten, and the winning classifier holds in every mouse that had one.",
    why="Every layer result rests on it; worth one line in the poster's methods.",
    caveat="40 µm of shank are estimated, not measured.",
    fig=notch_fig("s17"))
# ---------------------------------------------------------------------------------------------------------------- ML
if ML is not None:
    runs = ML["runs"]

    def summ(name):
        return (runs.get(name) or {}).get("summary") or {}
    h = summ("Halo · all events, with the raw event")
    s_ = summ("Strict · all events, with the raw event")
    sh = [v["summary"] for k, v in runs.items() if k.startswith("Halo · all events, labels shuffled") and v["answered"] >= 0.9 * v["n"]]
    TG = [("dose", "dose"), ("wt_vs_het", "WT/Het"), ("wt_vs_hom", "WT/Hom"), ("het_vs_hom", "Het/Hom"), ("wt_vs_mut", "WT/mut"), ("geno3", "3 groups")]
    rows = []
    for k, w in TG:
        rows.append((w + " real", (h.get(k) or {}).get("n_pass", 0), "#2f6db5"))
        rows.append((w + " shuffle", max([(x.get(k) or {}).get("n_pass", 0) for x in sh] or [0]), "#9aa1ad"))
    beat = [(w, (h.get(k) or {}).get("n_pass", 0), max([(x.get(k) or {}).get("n_pass", 0) for x in sh] or [0]),
             (h.get(k) or {}).get("n_models", 0)) for k, w in TG]
    win = [b for b in beat if b[1] > b[2]]
    add(key="ml_geno", poster="D", fit="context", strength="lead" if win else "null",
        title=("The ML battery tells genotype apart beyond its shuffles for %s" % ", ".join(b[0] for b in win)) if win else
              "The ML battery cannot tell genotype apart better than shuffled labels",
        finding="Models at the bar (of %d per target, Halo set, leave one mouse out): %s." % (
            beat[0][3], "; ".join("%s %d (shuffles at most %d)" % (b[0], b[1], b[2]) for b in beat)),
        why="The whole-event view: if genotype were written plainly in the DS, these models would find it.",
        caveat="Nine mice; three label shuffles are examples, not a null distribution.",
        fig=ml_bar_fig("s18", rows, "Models at the bar"))
    t12 = (summ("Halo · DS1 vs DS2").get("ds1_vs_ds2") or {})
    t3 = (summ("Halo · DS3 vs DS1 and DS2").get("ds3_vs_ds12") or {})
    bv12, bv3 = t12.get("by_view") or {}, t3.get("by_view") or {}
    if bv12:
        views = sorted(bv12, key=lambda v: -bv12[v])
        rows = [(v.replace("_", " "), bv12[v], "#0072B2") for v in views]
        nos = max([bv12.get(v, np.nan) for v in ("context", "before_after", "spectrogram", "no_shape")] or [np.nan])
        add(key="ml_ds12", poster="C", fit="supports", strength="lead",
            title="A model trained on other mice tells DS1 from DS2 in a mouse it never saw",
            finding="Best mean within-mouse AUC %.2f (%d of %d models at the bar 0.80); without the depth profile the types were named "
                    "from (context, before / after power, spectrogram) the best view reaches %.2f." % (
                        (t12.get("best") or {}).get("score", {}).get("main", np.nan), t12.get("n_pass", 0), t12.get("n_models", 0), nos),
            why="Panel C: the two DS types are real enough to transfer across mice; how much is carried outside the depth profile says "
                "whether they differ in more than where their sink sits.",
            caveat="The types were named from the depth profile, so views that include it are expected to score high.",
            fig=ml_bar_fig("s19", rows, "Best within-mouse AUC", bar=0.8))
    if bv3:
        views = sorted(bv3, key=lambda v: -bv3[v])
        rows = [(v.replace("_", " "), bv3[v], "#009E73") for v in views]
        add(key="ml_ds3", poster="C", fit="extends", strength="lead",
            title="DS3, the events between the two layers, is told apart from DS1 and DS2 in held-out mice",
            finding="Best mean within-mouse AUC %.2f (%d of %d models at the bar)." % (
                (t3.get("best") or {}).get("score", {}).get("main", np.nan), t3.get("n_pass", 0), t3.get("n_models", 0)),
            why="Whether DS3 is its own event or a blend of DS1 and DS2 matters for reading panel C's two steps.",
            caveat="DS3 is defined from the sink position, so depth views separate it by construction.",
            fig=ml_bar_fig("s20", rows, "Best within-mouse AUC", bar=0.8))
    ty = summ("Halo · one DS type at a time")
    tw = summ("Halo · random twins (yardstick)")
    if ty and tw:
        rows = []
        for tg_, w in (("dose", "dose"), ("het_vs_hom", "Het/Hom"), ("geno3", "3 groups")):
            for s3, col in (("ds1", "#0072B2"), ("ds2", "#D55E00"), ("ds3", "#009E73")):
                rows.append(("%s %s" % (w, s3.upper()), (ty.get("%s@%s" % (tg_, s3)) or {}).get("n_pass", 0), col))
                rows.append(("twin", (tw.get("%s@twin%s" % (tg_, s3[-1])) or {}).get("n_pass", 0), "#bbbbbb"))
        gain = max(((ty.get("%s@%s" % (a, b)) or {}).get("n_pass", 0) - (tw.get("%s@twin%s" % (a, b[-1])) or {}).get("n_pass", 0), a, b)
                   for a in ("dose", "het_vs_hom", "geno3") for b in ("ds1", "ds2", "ds3"))
        add(key="ml_types", poster="C", fit="context" if gain[0] <= 0 else "extends", strength="null" if gain[0] <= 0 else "lead",
            title=("No single DS type carries genotype better than a random set of the same size" if gain[0] <= 0 else
                   "%s carries %s better than a random set of the same size" % (gain[2].upper(), gain[1].replace("_", " "))),
            finding="Most models gained over the matched random twin: %+d (%s on %s)." % (gain[0], gain[1].replace("_", " "), gain[2].upper()),
            why="If the mutation acted on one DS type (say DS1, SST's layer), that type alone should carry genotype.",
            caveat="WT targets cannot be run (one WT mouse with types).",
            fig=ml_bar_fig("s21", rows, "Models at the bar"))
for i, s in enumerate(S):
    s["n"] = i + 1
    s["poster_words"] = POSTER[s["poster"]]
json.dump({"made": "2026-11-29", "source": "KCNT1_DS_10Mice_IED_112826 round 2 (menu, prelude, ML)", "stories": S},
          open(os.path.join(SITE, "stories.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(S), "stories ->", os.path.join(SITE, "stories.json"))
