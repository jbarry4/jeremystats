"""Every sentence of the KCNT1 10-mouse menu (ktext.json), with the numbers read from the results: kres2.pkl (as
recorded), kres2_c43.pkl (contact 43 treated as bad) and ../ml/kml.pkl (the ML battery).

  python ktext_make.py
"""
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kload  # noqa: E402
R = kload.load("kres2.pkl")
Q = kload.load("kres2_c43.pkl")
MLP = os.path.join(HERE, "..", "ml", "kml.pkl")
ML = pickle.load(open(MLP, "rb")) if os.path.isfile(MLP) else None
LABS, GENO = R["labs"], R["geno"]
# contact 43's gain and where the room's default band starts, from the prelude's reads (as recorded and contact 43 treated as bad)
PRE = pickle.load(open(os.path.join(HERE, "..", "prelude", "prelude.pkl"), "rb"))
PRE43 = pickle.load(open(os.path.join(HERE, "..", "prelude", "prelude_c43.pkl"), "rb"))
G43 = {l: float(np.asarray(PRE["halo"][l]["gain"], float)[42]) for l in PRE["labs"]}
LOW43 = [l for l in PRE["labs"] if G43[l] < 0.97]
LOWR = "%.0f to %.0f%%" % (100 * (1 - max(G43[l] for l in LOW43)), 100 * (1 - min(G43[l] for l in LOW43)))
WORDS = {6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}
TESTED = [l for l in LABS if l != "m531"]
BAND_TOP = {"rec": {l: int(PRE["halo"][l]["band"][0]) + 1 for l in TESTED},           # rows count from 0, contacts from 1
            "c43": {l: int(PRE43["halo"][l]["band"][0]) + 1 for l in TESTED}}
AMBER = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Jarvis", "er2", "amber")


def labels_of(version):
    """The genotype labels a run's bundle carries (shuffled ones for a yardstick)."""
    p_ = os.path.join(AMBER, "v%d" % version, "manifest.json")
    return {m["lab"]: m["group"] for m in json.load(open(p_))["mice"]} if os.path.isfile(p_) else None


def follow(lab_geno, top):
    """How well a set of labels lines up with where the band starts: Het against Hom, the share of Het-Hom pairs the band's start
    puts in order (1 = every pair, 0.5 = none beyond chance; folded, so either direction counts); gene dose, |Spearman ρ|."""
    from scipy import stats as st
    he = [top[l] for l in top if lab_geno.get(l) == "Het"]
    ho = [top[l] for l in top if lab_geno.get(l) == "Hom"]
    a = np.mean([1.0 if x > y else 0.5 if x == y else 0.0 for x in he for y in ho]) if he and ho else np.nan
    d = {"WT": 0, "Het": 1, "Hom": 2}
    ls = [l for l in top if lab_geno.get(l) in d]
    rho = st.spearmanr([d[lab_geno[l]] for l in ls], [top[l] for l in ls])[0]
    return max(a, 1 - a), abs(rho)


def p(x):
    if x is None or not np.isfinite(x):
        return "n/a"
    if x < 0.0001:
        return "< 0.0001"
    if x < 0.001:
        return "%.4f" % x
    if x < 0.01:
        return "%.3f" % x
    return "%.2f" % x if x >= 0.1 else "%.3f" % x


def t(S, k, c):
    return (S["t"].get(k) or {}).get(c) or {}


def pct(S, k, g):
    v = [S["m"][k]["values"][l] for l in LABS if GENO[l] == g and l != "m531" and np.isfinite(S["m"][k]["values"][l])]
    return 100.0 * float(np.mean(v))


cnt = {}
for l in LABS:
    c = R["counts"][("halo", l)]
    g = GENO[l]
    cnt.setdefault(g, {"DS": 0, "BT": 0, "IED": 0, "outside": 0})
    for k in c:
        cnt[g][k] += c[k]
bt_pct = {g: 100.0 * cnt[g]["BT"] / max(1, sum(cnt[g].values())) for g in cnt}
om = R["battery"]["main"]["omnibus"]
omq = Q["battery"]["main"]["omnibus"]
omf, omqf = R["battery"]["filters"]["omnibus"], Q["battery"]["filters"]["omnibus"]
oma, omqa = R["battery"]["around"]["omnibus"], Q["battery"]["around"]["omnibus"]


def ml_line():
    if ML is None:
        return None
    runs = ML["runs"]

    def get(name):
        return (runs.get(name) or {}).get("summary") or {}
    h, s_, c = get("Halo · all events, with the raw event"), get("Strict · all events, with the raw event"), get("Contact 43 · all events, with the raw event")
    sh = [v["summary"] for k, v in runs.items() if k.startswith("Halo · all events, labels shuffled") and v["answered"] >= 0.9 * v["n"]]
    shc = [v["summary"] for k, v in runs.items() if k.startswith("Contact 43 · all events, labels shuffled") and v["answered"] >= 0.9 * v["n"]]
    return h, s_, c, sh, shc


ML_ = ml_line()


def npass(S, tg):
    return (S.get(tg) or {}).get("n_pass", 0), (S.get(tg) or {}).get("n_models", 0)


T = {}
# ------------------------------------------------------------------------------------------------ cover
hvh = npass(ML_[0], "het_vs_hom") if ML_ else (0, 0)
T["res_A"] = (
    "Around the dentate spike, not in it. Mutant mice make more borderline transients (BTs) and more events outside the strict DS border, "
    "rising with gene dose (BT share ρ %+.2f, P %s; a Hom mouse averages %.1f%% of its Lock events against %.1f%% in WT, P %s; outside the strict border ρ %+.2f, "
    "P %s, and in the female mice alone ρ %+.2f, P %s). After each DS, multi-unit activity between the blades rises in WT and not in "
    "mutants (P %s), and 30-60 Hz gamma falls with gene dose (ρ %+.2f, P %s). The DS's sink, fast power and rate do not change; it gets "
    "narrower with gene dose (Root Canal half-width ρ %+.2f, P %s). Most layer differences the battery finds are the contact 43 fault "
    "(page 3), and the ML models learn where the room's depth band starts, not genotype (page 6)." % (
        t(R, "bt_share", "dose")["rho"], p(t(R, "bt_share", "dose")["p"]), pct(R, "bt_share", "Hom"), pct(R, "bt_share", "WT"),
        p(t(R, "bt_share", "WT_Hom")["p"]), t(R, "strict_outside_share", "dose")["rho"], p(t(R, "strict_outside_share", "dose")["p"]),
        t(R, "strict_outside_share", "female")["rho"], p(t(R, "strict_outside_share", "female")["p"]),
        p(t(Q, "ba|prepost_MUA_near_u+0.0_+0.5", "WT_mutant")["p"]), t(Q, "ba|prepost_30-60_near_u+0.0_+0.5", "dose")["rho"],
        p(t(Q, "ba|prepost_30-60_near_u+0.0_+0.5", "dose")["p"]), t(R, "rc_hw_ds", "dose")["rho"], p(t(R, "rc_hw_ds", "dose")["p"])))
SPEC4 = ("q2|si", "q2|ds2_share", "spec|ds2_width", "spec|ds2_outer")
SPEC_PMIN = min(v["p"] for S in (R, Q) for k in SPEC4 for c, v in (S["t"].get(k) or {}).items() if isinstance(v, dict) and "p" in v
                and np.isfinite(v["p"]))
T["res_B"] = (
    "No genotype changes DS2 specificity: the DS1-DS2 separation index, DS2's share, the DS2 sink's spread in depth and its spill "
    "outward show no genotype difference, as recorded or with contact 43 treated as bad (every P " + p(SPEC_PMIN) + " or more). Only four mice have both "
    "tests (WT m526, Het m576, Hom m1603 and m1604). Across them, the mice whose DS1 and DS2 separate better learned more from day 1 to "
    "day 2, as you proposed (index against the change in zone entrances ρ -1.0 as recorded, P 0.083, the strongest four mice can give; "
    "ρ -0.8 with contact 43 treated as bad, P 0.33). But DS2 specificity does not differ by genotype, so it cannot be what makes Het and "
    "Hom learn less across the 56 arena mice.")
T["res_C"] = (
    "At the DS peak the hilus is a net current source in every mouse and in every event class (DS, BT, IED class); no class puts a sink "
    "there, and the source does not change with genotype. The difference comes after the DS: in the 50 to 150 ms after it, multi-unit "
    "power between the blades rises in WT (about +4%%) and falls a little in mutants (WT against mutant g %.1f, P %s), and 30-60 Hz gamma "
    "falls with gene dose (ρ %+.2f, P %s). Gamma there is paced by PV basket cells, and the KCNT1 variant weakens interneuron firing "
    "elsewhere, so a weaker interneuron response after each DS fits; it was not tested." % (
        t(Q, "ba|prepost_MUA_near_u+0.0_+0.5", "WT_mutant")["g"], p(t(Q, "ba|prepost_MUA_near_u+0.0_+0.5", "WT_mutant")["p"]),
        t(Q, "ba|prepost_30-60_near_u+0.0_+0.5", "dose")["rho"], p(t(Q, "ba|prepost_30-60_near_u+0.0_+0.5", "dose")["p"])))
T["res_D"] = (
    "It holds, and it steepens with gene dose. Pooled over each genotype's events, BTs are %.1f%% of WT events, %.1f%% of Het and %.1f%% of Hom; IED-class events come only "
    "from mutants (%d: Hom %d, Het %d, WT 0). BTs keep their own mouse's DS depth profile (correlation 0.95 to 1.00) with far more fast "
    "power, and in Hom they outsize their DS by more (ρ %+.2f, P %s, five mice). The IED-class events are DS-shaped too: the PTEN IED "
    "border catches large dentate spikes here, not hilar IEDs." % (
        bt_pct["WT"], bt_pct["Het"], bt_pct["Hom"], cnt["Hom"]["IED"] + cnt["Het"]["IED"], cnt["Hom"]["IED"], cnt["Het"]["IED"],
        t(R, "bt_minus_ds_amp", "dose")["rho"], p(t(R, "bt_minus_ds_amp", "dose")["p"])))
T["res_E"] = (
    "Nine mice carry every test (m531's 10 events are counted, not tested), so WT is two mice. Sex, age, Cre line and probe placement all "
    "lean with genotype. Contact 43 reads " + LOWR + " low in every analyzed recording and moved the depth landmarks of six of the nine; "
    "every layer result waits on depth bands set by hand. Nothing is corrected for the number of tests.")
T["cover_note"] = (
    "In the tests: a mouse needs 20 Lock events (PTEN's m51 rule). Active avoidance: the five DS mice that also ran the rotating arena "
    "(the 56-mouse active-avoidance menu of 2026-11-23). The prelude (a separate PDF) shows what Root Canal, X-ray and the Extraction Room "
    "made for each mouse and which DS1 / DS2 classifier won.")
# ------------------------------------------------------------------------------------------------ how to read
T["read_mice"] = (
    "WT m1619 (F, PV-Cre hom), m526 (F on the DS sheet, M in the active-avoidance records; PV-Cre het), m531 (F, SST-Cre het; 10 events); "
    "Het m1609 (M, PV-Cre hom), m576 (M, SST-Cre het), m1606 (M, SST-Cre hom), m530 (F, SST-Cre het); Hom m1603 (F, SST-Cre hom), "
    "m306 (F, no Cre listed), m1604 (M, SST-Cre hom). One baseline recording each, all on the same H3 channel map, 16 to 36 minutes.")
T["read_steps"] = (
    "PTEN's pipeline, unchanged: Root Canal with PTEN's Optimized parameters; a DS border drawn around the WT events (Snap; 5% and 10% "
    "grace); PTEN's IED border reused; the Halo set (main) and the Strict set (check); X-ray reads on the VACC; the KCNT1 Extraction Room "
    "with its default depth bands; the frozen battery (every measure under seven filters and before / after each event); the ML battery "
    "(Extraction Room 2.0, leave one mouse out). The contact 43 check ran the X-ray step again with contact 43 treated as bad, in a copy of "
    "Jarvis on the VACC that never syncs, and everything after it.")
T["read_floor"] = (
    "With 2 WT, 4 Het and 3 Hom in the tests, the smallest exact Mann-Whitney P is 0.20 for WT against Hom, 0.13 for WT against Het and "
    "0.057 for Het against Hom; t tests can go lower, and the menu reports the smallest P of the applicable tests, as the PTEN menus did. "
    "Gene dose over nine mice can reach P 0.002 (Spearman, every ordering) and lower (Pearson).")
T["read_confounds"] = (
    "Sex: both analyzed WT are female, three of four Het male, two of three Hom female. Age at recording: the 16xx mice were 10 to 18 weeks "
    "old, m526 about 29 weeks and m576 and m531 about 43. Cre line: both analyzed WT carry PV-Cre, the Hom carry SST-Cre (hom) or none. "
    "Probe placement: the dentate sits lower on the shank in the three Hom recordings (their upper sink at contacts 36 to 41) than in "
    "most WT and Het (30 to 36), so contact 43 falls at a different depth in the dentate in Hom. The five active-avoidance mice had a "
    "retro-orbital virus injection 2 to 32 days before the arena.")
# ------------------------------------------------------------------------------------------------ contact 43
T["F_title"] = ("Contact 43 reads low in %s of the ten recordings, and the room's default depth band latched onto it in six of nine mice, "
                "every one of them WT or Het" % WORDS.get(len(LOW43), str(len(LOW43))))
T["F_results"] = (
    "As recorded, the upper blade's main sink sits on contact 43 in all six analyzed WT and Het mice and in none of the three Hom. "
    "Treating contact 43 as bad moves it to the real upper sink in three (m526, m1609, m576); in m1619, m1606 and m530 it lands on "
    "contact 42 (in m1606, where the lab's own layer labels put the hilus), while their deepest upper sink lies at contacts 30 to 32.")
T["F_a"] = ("Every contact's gain against its neighbours: contact 43 (AD channel 116 on every session) reads " + LOWR + " low in %s of "
            "the ten recordings" % WORDS.get(len(LOW43), str(len(LOW43))))
T["F_b"] = "m526: the band the room drew (bars) and the two main sinks (triangles), as recorded and with contact 43 treated as bad"
T["F_c"] = "Every recording: band, main sinks and the winner's index, as recorded > with contact 43 treated as bad"
T["F_d"] = "What the fault does to the battery: laminar tests with P under 0.05"
T["F_note"] = (
    "Why it matters. A contact that reads low turns its own voltage into a narrow sink and source pair in the CSD. Wherever it sits on "
    "the DS, that pair can be deeper than the real sinks, and the room's default band (the edges of the two bottom sinks) and the battery's "
    "depth axes are built from those sinks. Because the Hom probes sit lower, the fault moves the landmarks of WT and Het only, and the "
    "laminar family then separates Het from Hom: as recorded, %d of the main battery's measures cross |z| 1.96 for Het against Hom "
    "(shuffled labels: 95th percentile %d); with contact 43 treated as bad, %d (95th percentile %d). What to do: mark contact 43 bad on "
    "the KCNT1 sessions (a shared record: your call), set the depth bands of m1619, m1606 and m530 by hand, and rerun from the room. Until "
    "then, read every layer result as unsettled; the counts, rates, Root Canal numbers and before / after power ratios do not depend on it." % (
        om["Het_vs_Hom"]["observed_over_1.96"], om["Het_vs_Hom"]["null_95th"], omq["Het_vs_Hom"]["observed_over_1.96"], omq["Het_vs_Hom"]["null_95th"]))
# ------------------------------------------------------------------------------------------------ the battery
T["A1_title"] = "Counted against shuffled labels, no contrast moves more measures than chance once contact 43 is treated as bad"
T["A1_results"] = (
    "As recorded, gene dose and Het against Hom move more measures than shuffled labels do (main battery Het against Hom P %s; under the "
    "filters, dose P %s and Het against Hom P %s); with contact 43 treated as bad, none does (P %s to %s). WT against Het and WT against "
    "Hom move almost nothing either way: with two WT mice they cannot." % (
        p(om["Het_vs_Hom"]["p_more_hits_than_chance"]), p(omf["dose_all"]["p_more_hits_than_chance"]), p(omf["Het_vs_Hom"]["p_more_hits_than_chance"]),
        p(min(omq[c]["p_more_hits_than_chance"] for c in ("dose_all", "Het_vs_Hom"))), p(max(omq[c]["p_more_hits_than_chance"] for c in ("dose_all", "Het_vs_Hom")))))
T["A1_a"] = "As recorded (what Jarvis holds)"
T["A1_a2"] = "Contact 43 treated as bad (the check)"
T["A1_c"] = "The strongest measures of each contrast, contact 43 treated as bad (one row per measure, its strongest variant)"
T["A1_note"] = (
    "Read these as leads only where they survive both versions and do not sit on the upper blade's landmarks. The whole battery, every "
    "measure and test, is in tables/ (as recorded and with contact 43 treated as bad).")
T["A2_title"] = "What does separate the genotypes: more events that are not clean dentate spikes, and a weaker response after each one"
MUA_K = "ba|prepost_MUA_near_u+0.0_+0.5"
_mua = Q["m"][MUA_K]["values"]
MUA_WT_UP = all(_mua[l] > 0 for l in TESTED if GENO[l] == "WT")
MUA_MUT = [l for l in TESTED if GENO[l] != "WT" and np.isfinite(_mua[l])]
MUA_MUT_DOWN = sum(1 for l in MUA_MUT if _mua[l] < 0)
MUA_PHRASE = "rises in %s WT mice and falls in %d of the %d mutants" % ("both" if MUA_WT_UP else "the", MUA_MUT_DOWN, len(MUA_MUT))
T["A2_results"] = (
    "BTs and events outside the strict border rise with gene dose; IED-class events come only from mutants; and after a DS, multi-unit "
    "power between the blades " + MUA_PHRASE + ", while 30-60 Hz gamma there falls with gene dose. None of these depends on the contact "
    "43 fault.")
T["A2_picks"] = [
    {"key": "bt_share", "title": "BTs rise with gene dose", "ylabel": "BT share of Lock events"},
    {"key": "strict_outside_share", "title": "So do events outside the strict DS border", "ylabel": "Share outside, Strict"},
    {"key": "ied_rate", "title": "IED-class events: mutants only", "ylabel": "IED class per minute"},
    {"key": "bt_minus_ds_amp", "title": "Hom BTs outsize their DS by more", "ylabel": "BT minus DS amplitude (µV)"},
    {"key": "ba|prepost_MUA_near_u+0.0_+0.5", "src": "c43", "title": "After a DS, local firing rises in WT and falls in most mutants", "ylabel": "MUA after over before (log2)"},
    {"key": "ba|prepost_30-60_near_u+0.0_+0.5", "src": "c43", "title": "Gamma after a DS falls with dose", "ylabel": "30-60 Hz after over before (log2)"},
    {"key": "rc_hw_ds", "title": "DSs narrow with gene dose", "ylabel": "DS half-width (ms)"},
    {"key": "q1|sink|v6", "src": "c43", "title": "The DS sink itself does not change", "ylabel": "DS sink (WT = 1)"}]
T["A2_note"] = (
    "a-d and g: Root Canal's classes and numbers, the same in both versions. e, f: the before / after battery (power 50 to 150 ms after "
    "each DS over 150 to 50 ms before, between the upper sink and the middle of the dentate); a ratio, so a contact's gain cancels; "
    "contact 43 treated as bad, as recorded written under each. h: contact 43 treated as bad. Brackets: pair tests with P under 0.05.")
# ------------------------------------------------------------------------------------------------ ML
if ML_:
    h, s_, c, sh, shc = ML_
    tg = ["dose", "wt_vs_het", "wt_vs_hom", "het_vs_hom", "wt_vs_mut", "geno3"]

    def shuf_max(S_list, k):
        v = [npass(S, k)[0] for S in S_list]
        return max(v) if v else None
    hh, sh_hh = npass(h, "het_vs_hom"), shuf_max(sh, "het_vs_hom")
    ch, csh = npass(c, "het_vs_hom"), shuf_max(shc, "het_vs_hom")
    nb = (h.get("het_vs_hom") or {}).get("nuisance_best")
    nbc = (c.get("het_vs_hom") or {}).get("nuisance_best")
    # every label set the battery ran (the real labels and each shuffle, both versions): how well it follows the band's start,
    # against the models it got to the bar
    FOLLOW = []
    for name in ML["order"]:
        run_ = ML["runs"][name]
        if "all events" not in name:
            continue
        ver = "c43" if name.startswith("Contact 43") else "rec" if name.startswith("Halo") else None
        lg = labels_of(run_["amber"]) if ver else None
        if not lg or run_["answered"] < 0.9 * run_["n"]:
            continue
        a_, r_ = follow(lg, BAND_TOP[ver])
        S_ = run_["summary"]
        FOLLOW.append({"name": name, "version": ver, "shuffled": "shuffled" in name, "hvh_follow": a_, "dose_follow": r_,
                       "hvh_pass": npass(S_, "het_vs_hom")[0], "hvh_n": npass(S_, "het_vs_hom")[1], "dose_pass": npass(S_, "dose")[0],
                       "dose_n": npass(S_, "dose")[1], "labels": lg})
    T["A3_follow"] = FOLLOW
    top_sh = max([f for f in FOLLOW if f["shuffled"]], key=lambda f: f["hvh_pass"], default=None)
    T["A3_title"] = "The ML models learn where the room's depth band starts, not genotype"
    perfect = [f for f in FOLLOW if f["hvh_follow"] >= 0.999]
    rest = [f for f in FOLLOW if f["hvh_follow"] < 0.999]
    wh_top = sorted({BAND_TOP["rec"][l] for l in TESTED if GENO[l] != "Hom"})
    hom_top = sorted(BAND_TOP["rec"][l] for l in TESTED if GENO[l] == "Hom")
    T["A3_results"] = (
        "Het against Hom reaches the bar in %d of %d Halo models as recorded (Strict %d of %d). But as recorded every WT and Het band "
        "starts at contact %s and every Hom band lower (%d to %d), and a model given only placement, year and event counts reaches AUC %s. "
        "With contact 43 treated as bad, the real labels reach the bar in %d of %d, yet one label shuffle reached %d of %d: it happened to "
        "sort the mice by where the band starts (its WT %s; Het %s; Hom %s). For Het against Hom, across all %d label sets, the %s whose "
        "labels the band's start puts in perfect order reach the bar in %s models; the other %d in %d at most (panel d)." % (
            hh[0], hh[1], npass(s_, "het_vs_hom")[0], npass(s_, "het_vs_hom")[1], " or ".join("%d" % v for v in wh_top), hom_top[0], hom_top[-1],
            "%.2f" % nb if nb is not None else "n/a", ch[0], ch[1], top_sh["hvh_pass"] if top_sh else 0, top_sh["hvh_n"] if top_sh else 0,
            *[", ".join("%d" % v for v in sorted(BAND_TOP["c43"][l] for l in TESTED if (top_sh or {"labels": {}})["labels"].get(l) == g))
              for g in ("WT", "Het", "Hom")],
            len(FOLLOW), WORDS.get(len(perfect), str(len(perfect))) if len(perfect) > 2 else ("two" if len(perfect) == 2 else "one"),
            " and ".join("%d" % f["hvh_pass"] for f in perfect), len(rest), max([f["hvh_pass"] for f in rest] or [0])))
    T["A3_d"] = "Each label set: following the band's start against models at the bar"
    T["A3_note"] = (
        "The bar: AUC 0.80 (two groups, three groups), rank correlation 0.70 (gene dose). Testing: leave one mouse out, or one mouse of each "
        "group; 9 mice (m531 out), so a two-group model trains on 4 to 7 mice. Panel d: the share of Het-Hom mouse pairs that the band's "
        "start puts in order (1: every pair; 0.5: no better than chance), the band's start being the contact where the room's default band "
        "begins, which follows the upper sink. Gene dose does not follow this pattern: as recorded its labels follow the band's start "
        "closely (|ρ| %.2f), yet only %d dose models reach the bar. Placement-only model with contact 43 treated as bad: AUC %s. Three shuffles "
        "per version are too few to set a 95th percentile: read them as examples of what labels unrelated to genotype can reach.%s" % (
            next((f["dose_follow"] for f in FOLLOW if f["version"] == "rec" and not f["shuffled"]), np.nan),
            next((f["dose_pass"] for f in FOLLOW if f["version"] == "rec" and not f["shuffled"]), 0),
            "%.2f" % nbc if nbc is not None else "n/a",
            "".join(" When this page was drawn, %d of the %d tasks of the run '%s' (the slowest models) were still running on the VACC." % (
                v["n"] - v["answered"], v["n"], k_) for k_, v in ML["runs"].items() if v["answered"] < v["n"] and "all events" in k_)))
    # ------------------------------------------------------------------ the DS types (contact 43 treated as bad)
    def run_s(name):
        return ((ML["runs"].get(name) or {}).get("summary") or {})
    T12 = run_s("Contact 43 · DS1 vs DS2").get("ds1_vs_ds2") or {}
    TY_ = run_s("Contact 43 · one DS type at a time")
    TW_ = run_s("Contact 43 · random twins (yardstick)")
    CO_ = run_s("Contact 43 · DS1 minus DS2 per mouse")
    if T12 and TY_ and TW_:
        pm = (T12.get("best") or {}).get("per_mouse") or []
        pm = list(pm.values()) if isinstance(pm, dict) else pm
        pm = sorted([x for x in pm if x.get("auc") is not None], key=lambda x: x["auc"])
        gt = [k for k in TY_ if k.split("@")[0] in ("dose", "het_vs_hom", "geno3")]
        best_type = max(gt, key=lambda k: TY_[k]["n_pass"])
        best_twin = max([k for k in TW_ if k.split("@")[0] in ("dose", "het_vs_hom", "geno3")], key=lambda k: TW_[k]["n_pass"])
        cvh = CO_.get("het_vs_hom contrast") or {}
        TWD = {"dose": "gene dose", "het_vs_hom": "Het against Hom", "geno3": "the three genotypes"}

        def tname(k):
            t_, s_ = k.split("@")
            return "%s on %s" % (TWD[t_], s_.upper() if s_.startswith("ds") else "DS%s's twin" % s_[-1])
        T["A4_title"] = "DS types do not separate the genotypes either, and DS1 and DS2 are told apart well only in some mice"
        gains = []
        for t_ in ("dose", "het_vs_hom", "geno3"):
            for s_ in ("ds1", "ds2", "ds3"):
                a_ = TY_.get(t_ + "@" + s_) or {}
                b_ = TW_.get(t_ + "@twin" + s_[-1]) or {}
                gains.append((a_.get("n_pass", 0) - b_.get("n_pass", 0), t_ + "@" + s_, a_.get("n_pass", 0), b_.get("n_pass", 0),
                              (a_.get("best") or {}).get("n_mice"), a_.get("n_models", 0)))
        gains.sort(reverse=True)
        g0 = gains[0]
        others = max(x[2] for x in gains[1:])
        T["A4_results"] = (
            "Event by event, a model trained on the other mice tells DS1 from DS2 with a mean AUC of %.2f within each held-out mouse (bar "
            "0.80; %d of %d models reach it), from %.2f in %s to %.2f in %s. Taken one type at a time, the most any type gains over a random "
            "twin of the same size is %s: %d of %d models at the bar against %d for its twin, on %d mice%s; every other type and target "
            "reaches it in %s at most. DS1 minus DS2 per mouse: Het against Hom %d of %d (no yardstick ran for this one). The WT targets "
            "cannot be read on DS types here: m1619 has no winner in this version and m531 too few events, so m526 is the only WT mouse with "
            "types." % (
                T12["best"]["score"]["main"], T12["n_pass"], T12["n_models"], pm[0]["auc"], pm[0]["lab"], pm[-1]["auc"], pm[-1]["lab"],
                tname(g0[1]), g0[2], g0[5], g0[3], g0[4] or 0,
                " (DS3 is reported, never leaned on: on the H3 it mostly reflects how close the contacts are)" if g0[1].endswith("ds3") else "",
                "%d model%s" % (others, "" if others == 1 else "s"), cvh.get("n_pass", 0), cvh.get("n_models", 0)))
        T["A4_a"] = "One DS type at a time (DS1 blue, DS2 orange, DS3 green) against random twins of the same size (black)"
        T["A4_b"] = "Telling DS1 from DS2 event by event, in mice the model never saw: the best model of each view"
        T["A4_note"] = (
            "One type at a time: the models see only that type's events in each mouse (DS3 taken out of DS1 and DS2, as in the battery); a "
            "mouse with fewer than 5 events of the type sits it out. Random twins: the same number of events drawn at random from all of "
            "the mouse's events; a type carries a difference only if it beats its twin. DS1 against DS2: one call per event, tested on a "
            "held-out mouse, scored within that mouse. Without the depth profile the types were named from (context, before / after power, "
            "the spectrogram), the best views reach %.2f to %.2f." % (
                min(T12["by_view"].get(v, np.nan) for v in ("context", "before_after", "spectrogram", "no_shape")),
                max(T12["by_view"].get(v, np.nan) for v in ("context", "before_after", "spectrogram", "no_shape"))))
T.setdefault("A4_title", "DS types in the ML battery (contact 43 treated as bad)")
# ------------------------------------------------------------------------------------------------ DS2 specificity
T["B1_title"] = "DS2 specificity does not change with genotype"
T["B1_results"] = (
    "With contact 43 treated as bad (drawn here; as recorded written under each panel), the separation index of DS1 and DS2, DS2's share, "
    "the spread of the DS2 sink in depth and its spill toward the outer layer show no genotype difference. m1619 and m1606 have no winning "
    "classifier in this version (no row met the rule: 5 DS1 and 5 DS2 events once DS3 is taken out), so they have no DS1 or DS2 measures "
    "here, and with m526 the only WT mouse left, only gene dose and Het against Hom are tested.")
T["B1_note"] = (
    "DS2 specificity here is four things, any of which could be meant: how well DS1 and DS2 separate (separation index of the winner, DS3 "
    "taken out), DS2's share of typed DS, how narrow the DS2 sink is within a blade (the weighted spread of the sink in depth), and how "
    "little of it lies beyond v 1.3 (toward the outer molecular layer). The score in panel d is the mean z of the first, minus the third, "
    "minus the fourth. Layers come from each recording's own DS; for m1619, m1606 and m530 those landmarks are still unsettled (page 3).")
T["B2_title"] = "Four mice have both tests: in them, better DS1-DS2 separation goes with more learning, but genotype does not move it"
T["B2_results"] = (
    "Five DS mice also ran the rotating arena, and m531 has too few events for a DS2 measure, so four remain (WT m526, Het m576, Hom m1603 "
    "and m1604). The mice whose DS1 and DS2 separate better cut their zone entrances more from day 1 to day 2, in the direction you "
    "proposed: ρ -1.0 as recorded (P 0.083, the strongest four mice can give) and ρ -0.8 with contact 43 treated as bad (P 0.33). Across "
    "all 56 arena mice Het and Hom improve less than WT (entrances P 0.031 and 0.034), but the separation index does not differ by "
    "genotype in the DS mice, so these data cannot tie the two together yet.")
T["B2_a"] = "Active avoidance by genotype, every mouse that ran it (dots); ringed: the five that also have a DS recording"
T["B2_b"] = "The four mice with both: DS2 measures (contact 43 treated as bad) against learning from day 1 to day 2"
T["B2_note"] = (
    "Active-avoidance values are at one floor speed (4.4 deg/s), from the 2026-11-23 menu. Lower = more learning on the first two rows. "
    "All five DS-and-arena mice had a retro-orbital virus injection 2 to 32 days before the arena, and m526's sex differs between the two "
    "records. With four mice, a rank correlation can only reach P 0.083.")
# ------------------------------------------------------------------------------------------------ hilus
T["C_title"] = "The hilus is a net source at every DS; what differs is the activity after each DS"
T["C_results"] = (
    "The hilus is a net current source at the peak of every DS, unchanged by genotype; after the DS, local firing between the blades "
    + MUA_PHRASE + ", and gamma there falls with gene dose.")
T["C_keys"] = ["hil|ds_hilus", "bat|net_between_median|all", "ba|prepost_MUA_near_u+0.0_+0.5", "ba|prepost_30-60_near_u+0.0_+0.5",
               "bat|outer_share_median|ds1x", "q1|decay|v6", "q1|out", "rc_hf_ds"]
T["C_hil|ds_hilus"] = "Hilus at the DS peak: a net source in every mouse"
T["C_bat|net_between_median|all"] = "Net CSD between the blades: no genotype difference"
T["C_ba|prepost_MUA_near_u+0.0_+0.5"] = "Local firing after a DS: up in WT, down in most mutants"
T["C_ba|prepost_30-60_near_u+0.0_+0.5"] = "Gamma after a DS falls with gene dose"
T["C_bat|outer_share_median|ds1x"] = "DS1 sink in the outer layer (SST axons): no change"
T["C_q1|decay|v6"] = "Sink decay: the Hom difference was the fault"
T["C_q1|out"] = "Fast power for a standard sink: no change"
T["C_rc_hf_ds"] = "DS fast power (Root Canal): no change"
T["C_note"] = (
    "What each measure can say about the cells (none of it tested here): the hilus at the DS peak is the current returning through the "
    "granule cell layers and hilus; SST (HIPP) cells' axons end in the outer molecular layer, where DS1's sink lies; PV basket cells sit at "
    "the granule layer's hilar border and pace gamma and fast activity; the sink's decay is shaped by inhibition. Every panel with contact "
    "43 treated as bad (as recorded under each); h does not depend on it. Panel f: as recorded, Hom decayed far more slowly than Het "
    "(P %s); once contact 43 is treated as bad that difference shrinks to P %s. As recorded, the WT and Het decay was read on contact 43, "
    "the faulted contact." % (p(t(R, "q1|decay|v6", "Het_Hom").get("p", np.nan)), p(t(Q, "q1|decay|v6", "Het_Hom").get("p", np.nan))))
# ------------------------------------------------------------------------------------------------ the ladder
T["D1_title"] = "The ladder holds and steepens with gene dose: BTs and IED-class events are rarest in WT and commonest in Hom"
T["D1_results"] = (
    "Pooled, BTs are %.1f%% of WT events, %.1f%% of Het and %.1f%% of Hom, IED-class events come only from mutants, and BTs outsize their own "
    "DS more as the gene dose rises." % (bt_pct["WT"], bt_pct["Het"], bt_pct["Hom"]))
T["D1_a"] = "What is not a DS, mouse by mouse (Halo workflow)"
T["D1_b"] = "BTs per minute rise with gene dose"
T["D1_c"] = "Each mouse's median DS, BT and IED-class event on Root Canal's three numbers"
T["D1_note"] = (
    "Root Canal's classes are drawn in these three numbers (the borders are hulls in amplitude, fast power and half-width), so a BT lying "
    "between DS and IED class in fast power is partly how the classes are made. What is not by construction: how often each class occurs, "
    "and (next page) its depth profile. In every mouse with BTs they are narrower than its DS, and in the three mice with IED-class events "
    "the BTs are larger than them.")
T["D2_title"] = "BTs and IED-class events carry their mouse's DS depth profile: same sinks, same hilar source"
T["D2_results"] = (
    "In every mouse with five BTs or more, the BT's mean CSD at its peak matches the mouse's DS down the shank (correlation 0.95 to 1.00), "
    "with the deepest sink in the same molecular layer and the hilus a net source. The IED-class events of m1604, m1609 and m306 match too "
    "(0.87 to 0.99). Nothing in these awake recordings starts in the hilus.")
T["D2_a"] = "Mean CSD at the peak down the shank, each class on the mouse's own DS sink scale (contact 43 treated as bad)"
_one_src = [l for l in TESTED if (PRE43["halo"][l].get("landmarks") or {}).get("source_gap_um", 1.0) < 1.0]
T["D2_note"] = (
    "2 kHz X-ray reads of every Halo-workflow event, CSD by Jarvis's operator at 20 µm with contact 43 filled from its neighbours; the "
    "shaded band: the cell layers and hilus between the two blades' sources (from each recording's own DS)%s. The KCNT1 poster's hilar "
    "IEDs come from urethane recordings, a different state." % (
        "" if not _one_src else "; in %s the two blades' sources fall on one contact (%s), so the band is a line" % (
            " and ".join(_one_src), ", ".join("%d" % (round(PRE43["halo"][l]["landmarks"]["GU"]) + 1) for l in _one_src))))
# ------------------------------------------------------------------------------------------------ Jeremy
T["E1_title"] = "Jeremy's questions 1 to 4, ten mice: no change in efficacy, DS1 / DS2 or the lower blade; upper-blade layers wait on the depth bands"
T["E1_results"] = (
    "Sink size, its rise, fast power for a standard sink, the separation index, DS2's share and the lower blade's MML sink and dominant "
    "frequency show no genotype difference (contact 43 treated as bad; as recorded under each). Upper-blade layer numbers change between "
    "the two versions and are not read.")
T["E1_keys"] = ["q1|sink|v6", "q1|out", "q2|si", "q2|ds2_share", "q3|tight|v6|lMML", "q3|tight|v6|uMML", "q4|dom|tight|5-100|DS|lMML",
                "q4|dom|tight|5-100|DS|lOML"]
T["E2_title"] = "Questions 5 to 8: the filters change nothing, and BTs are the mutant's extra events, larger than its DS"
T["E2_results"] = (
    "Opening the filter leaves the layer results where they were. BTs rise with gene dose, carry more current and fast power than their "
    "own mouse's DS, and their lower-blade sink grows with dose (ρ %+.2f, P %s)." % (
        t(R, "q4|sink|tight|notch|TZ|lMML", "dose").get("rho", np.nan), p(t(R, "q4|sink|tight|notch|TZ|lMML", "dose").get("p", np.nan))))
T["E2_keys"] = ["q3|tight|b_none|lMML", "q4|gain|tight|notch|DS|lMML", "bt_rate", "bt_share", "bt_minus_ds_hf", "bt_minus_ds_amp",
                "q4|gain|tight|notch|TZ|lMML", "q4|sink|tight|notch|TZ|lMML"]
T["E1_note"] = (
    "Questions in PTEN's wording with % KO read as gene dose: 1 efficacy, 2 DS1 against DS2, 3 the layer sinks by blade, 4 the dominant "
    "frequency by blade. Layers by the tight rule (MML on the DS2 sink, OML on the DS1 sink, ±40 µm), from each recording's own DS.")
T["E2_note"] = (
    "5 and 8: the same measures with the filter opened (notch only). 6: whether gene dose predicts the abnormal events (BT rate and share). "
    "7: BTs against the same mouse's DS (fast power and amplitude gained over the DS; the BT lower-MML sink and fast-power gain).")
# ------------------------------------------------------------------------------------------------ every mouse
T["every_keys"] = ["ds_rate", "bt_rate", "ied_rate", "bt_share", "strict_outside_share", "rc_amp_ds", "rc_hf_ds", "rc_hw_ds", "q1|sink|v6",
                   "q1|out", "q2|si", "q2|ds2_share", "spec|composite", "hil|ds_hilus", "ba|prepost_MUA_near_u+0.0_+0.5",
                   "ba|prepost_30-60_near_u+0.0_+0.5"]
T["every_strict"] = (
    "every test of the main pages was also run on the Strict set; tables/per_mouse_values_and_tests.csv has both versions (as recorded and "
    "contact 43 treated as bad) for every measure.")
# ------------------------------------------------------------------------------------------------ twenty questions
T["questions"] = [
    "Contact 43 reads " + LOWR + " low on %s of the ten KCNT1 recordings (AD channel 116 on all of them; m531, with 10 events, is the "
    "exception). Shall I mark it bad on the KCNT1 sessions (a shared record) and rerun from the X-ray step, so Jarvis itself holds the "
    "corrected reads?" % WORDS.get(len(LOW43), str(len(LOW43))),
    "Is AD channel 116 a known weak channel on the rig's headstage or adapter, and should recordings from now on route around it? "
    "Contacts 41 and 44 also read off in several mice.",
    "In m1619, m1606 and m530 the default band still rests on contact 42, which the lab's labels put in the hilus. Will you set those three "
    "depth bands by hand in the Extraction Room, as you did for PTEN, or shall I set them from the lab's layer labels?",
    "m531 s1 kept 10 of its 847 candidates at Lock. Is that right (a poor recording), or should its Lock be redone?",
    "m526's sex: the DS sheet says F, the active-avoidance records say M. Which is right?",
    "m310 s2 was left out at your request. What should the record say about why, and should it come back in?",
    "Both analyzed WT mice carry PV-Cre and the Hom carry SST-Cre or none. Should the Cre line be a covariate, or should the next "
    "recordings balance it?",
    "SST-IRES-Cre homozygous knock-ins can lower SST expression on their own. Do you want KCNT1-WT, SST-Cre hom mice as a control?",
    "The PTEN IED border catches 9 KCNT1 events, all DS-shaped. Should we build a KCNT1 IED border from hand-sorted KCNT1 IEDs, and from "
    "which sessions (awake mutants, the 2022 urethane set, m459)?",
    "BTs come mostly from m1604, m1609 and m306. Should those BTs be hand-checked in Eye before the BT result is leaned on?",
    "Shall I put the 2022 urethane recordings (IED-rich, the poster's hilar IEDs) through Root Canal with these borders, to test the DS, "
    "BT, IED ladder where IEDs are common?",
    "By 'DS2 specificity' do you mean how well DS1 and DS2 separate, how tightly the DS2 sink sits in the middle molecular layer, or DS2's "
    "share of events?",
    "For 'spatial memory' in the arena, which outcome: the improvement from day 1 to day 2 (the poster's), what is kept overnight, or day 2 "
    "itself?",
    "Only five DS mice ran the arena, all with a retro-orbital virus beforehand. Run the arena in m1619, m1609, m1606, m530 and m306, or "
    "record DS in more arena mice?",
    "Age at recording runs from about 10 weeks (Hom m1603, m1604) to 43 (m531, m576). Should the next recordings be age-matched?",
    "WT is two analyzable mice. Should WT 529 s1 and 591 s2 (waiting on RY Review) go to Lock first?",
    "Shall I run the duplicate-stamp dry run (PTEN's rule) on these ten sets and show you the pairs before anything is changed?",
    "The after-DS gamma and multi-unit result is the clearest lead tying the genotype to the hilus and its interneurons. Shall I follow it "
    "with spike sorting of the hilar and granule-layer contacts around each DS?",
    "Should the KCNT1 ML leaderboards be filed in Jarvis (they sync to the lab) or kept on this laptop? And since the models follow where "
    "the room's depth band starts, shall I run the ML battery again once the bands are settled (question 3), and not before?",
    "Shall I commit the Jarvis changes (the KCNT1 ML targets and the KCNT1 leaderboard study) and this folder's code, and copy the outputs "
    "and battery data to netfiles 'Jarvis Data (Non VACC)/Beyond Lock Steps'?"]
import re  # noqa: E402

NB = chr(160)


def glue(x):
    """Keep a statistic with its number on one line (a non-breaking space)."""
    if isinstance(x, str):
        x = re.sub(r"(ρ|P|g|n) (?=[-+0-9])", lambda m: m.group(1) + NB, x)
        return x
    if isinstance(x, list):
        return [glue(v) for v in x]
    if isinstance(x, dict):
        return {k: glue(v) for k, v in x.items()}
    return x


T = {k: (glue(v) if k not in ("A2_picks", "C_keys", "E1_keys", "E2_keys", "every_keys", "A3_follow") else v) for k, v in T.items()}
json.dump(T, open(os.path.join(HERE, "ktext.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ktext.json", len(T), "keys;", len(T["questions"]), "questions")
