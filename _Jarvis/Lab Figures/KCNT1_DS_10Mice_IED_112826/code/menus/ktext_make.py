"""Every sentence of the KCNT1 10-mouse menu (ktext.json), round 3 (2026-11-29): PTEN's borders (as PTEN; WT BTs about 1%), the
user's 87 hand-sorted Hom IEDs left out of the pool, the user's hand-drawn bands, contacts 42 and 43 made again from 40, 41, 44 and 45 in every read, and the PTEN tight
layer rule only. Numbers are read from the results: kres2.pkl (round 2), kres2_round1.pkl (contact 43 alone made again; for
the contacts page only), kres2_round2.pkl (round 2: the KCNT1 IED border; the battery page) and ../ml/kml.pkl (the ML battery,
round 2's bundles: not rerun for round 3). The round 1 text is in ktext_make_round1_backup.py.

  python ktext_make.py
"""
import json
import os
import pickle
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kload  # noqa: E402
R = kload.load("kres2.pkl")
R1 = kload.load("kres2_round1.pkl")
R2 = kload.load("kres2_round2.pkl")
FOUT = "spec|all_outer"                       # share of the DS sink beyond v 1.3: the outer molecular layer
HW = "rc_hw_ds"
MLP = os.path.join(HERE, "..", "ml", "kml.pkl")
ML = pickle.load(open(MLP, "rb")) if os.path.isfile(MLP) else None
LABS, GENO = R["labs"], R["geno"]
PRE = pickle.load(open(os.path.join(HERE, "..", "prelude", "prelude.pkl"), "rb"))
PRE1 = pickle.load(open(os.path.join(HERE, "..", "prelude", "prelude_round1.pkl"), "rb"))
_PRAW = os.path.join(HERE, "..", "..", "..", "KCNT1_DS_10Mice_112826", "code", "prelude", "prelude.pkl")
PRAW = pickle.load(open(_PRAW, "rb"))
G43 = {l: float(np.asarray(PRAW["halo"][l]["gain"], float)[42]) for l in PRAW["labs"]}
G42 = {l: float(np.asarray(PRAW["halo"][l]["gain"], float)[41]) for l in PRAW["labs"]}
LOW43 = [l for l in LABS if G43[l] < 0.97]
LOW42 = [l for l in LABS if G42[l] < 0.985]
LOWR = "%.0f to %.0f%%" % (100 * (1 - max(G43[l] for l in LOW43)), 100 * (1 - min(G43[l] for l in LOW43)))
WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}
TESTED = [l for l in LABS if l != "m531"]
FLOOR = [l for l in LABS if (PRE["halo"].get(l) or {}).get("types") and min(PRE["halo"][l]["types"]["ds1"], PRE["halo"][l]["types"]["ds2"]) < 5]
BAND_TOP = {"rec": {l: int(PRE["halo"][l]["band"][0]) + 1 for l in TESTED}}           # rows count from 0, contacts from 1
AMBER = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Jarvis", "er2", "amber")
TL = json.load(open(os.path.join(HERE, "tight_layers.json"), encoding="utf-8"))
OWN = [l for l, v in TL["mice"].items() if v.get("separable")]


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


def best(S, k):
    """The smallest P of a measure over its contrasts: (contrast, P, effect)."""
    out = None
    for c, v in (S["t"].get(k) or {}).items():
        if isinstance(v, dict) and np.isfinite(v.get("p", np.nan)) and (out is None or v["p"] < out[1]):
            out = (c, v["p"], v.get("rho", v.get("g")))
    return out or (None, np.nan, np.nan)


def vals(k, g=None):
    v = (R["m"].get(k) or {}).get("values", {})
    return [v[l] for l in TESTED if (g is None or GENO[l] == g) and np.isfinite(v.get(l, np.nan))]


def andlist(xs):
    xs = list(xs)
    return "none" if not xs else xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


cnt = {}
for l in LABS:
    c = R["counts"][("halo", l)]
    cnt.setdefault(GENO[l], {"DS": 0, "BT": 0, "IED": 0, "outside": 0})
    for k in c:
        cnt[GENO[l]][k] += c[k]
bt_pct = {g: 100.0 * cnt[g]["BT"] / max(1, sum(cnt[g].values())) for g in cnt}
ied_n = {g: cnt[g]["IED"] for g in cnt}
om, omf, oma = R["battery"]["main"]["omnibus"], R["battery"]["filters"]["omnibus"], R["battery"]["around"]["omnibus"]
OMP = [o[c]["p_more_hits_than_chance"] for o in (om, omf, oma) for c in ("dose_all", "Het_vs_Hom", "WT_vs_mutant", "trend_WT_Het_Hom")]
IED_MIN = {g: vals("ied_rate", g) for g in ("WT", "Het", "Hom")}
GAM, MUA = "ba|prepost_30-60_near_u+0.0_+0.5", "ba|prepost_MUA_near_u+0.0_+0.5"
_hil = (R["m"].get("hil|ds_hilus") or {}).get("values", {})
HIL_ALL_SRC = all(_hil[l] > 0 for l in TESTED if np.isfinite(_hil.get(l, np.nan)))
lam = R.get("laminar_classes") or {}


def _r(l, c):
    d = lam.get(l) or {}
    if c not in d.get("classes", {}) or d["classes"][c]["n"] < (1 if c == "IED" else 5):
        return None
    a, b = np.asarray(d["classes"][c]["mean"], float), np.asarray(d["classes"]["DS"]["mean"], float)
    ok = np.isfinite(a) & np.isfinite(b)
    return float(np.corrcoef(a[ok], b[ok])[0, 1])


RBT = [x for x in (_r(l, "TZ") for l in TESTED) if x is not None]
RIED = [x for x in (_r(l, "IED") for l in TESTED) if x is not None]


def ml_line():
    if ML is None:
        return None
    runs = ML["runs"]

    def get(name):
        return (runs.get(name) or {}).get("summary") or {}
    h, s_ = get("Halo · all events, with the raw event"), get("Strict · all events, with the raw event")
    sh = [v["summary"] for k, v in runs.items() if k.startswith("Halo · all events, labels shuffled") and v["answered"] >= 0.9 * v["n"]]
    return h, s_, sh


ML_ = ml_line()


def npass(S, tg):
    return (S.get(tg) or {}).get("n_pass", 0), (S.get(tg) or {}).get("n_models", 0)


def shuf_max(S_list, k):
    v = [npass(S, k)[0] for S in S_list]
    return max(v) if v else None


TGW = {"dose": "gene dose", "wt_vs_het": "WT against Het", "wt_vs_hom": "WT against Hom", "het_vs_hom": "Het against Hom",
       "wt_vs_mut": "WT against mutant", "geno3": "the three genotypes"}
T = {}
# ------------------------------------------------------------------------------------------------ the ML in a sentence
if ML_:
    h, s_, sh = ML_
    _beat = []
    for tg in TGW:
        a, n = npass(h, tg)
        m = shuf_max(sh, tg)
        if n and m is not None and a > m:
            _beat.append("%s (%d of %d models at the bar; the shuffles at most %d)" % (TGW[tg], a, n, m))
    ML_SENT = ("The ML battery (round 2's bundles, not rerun) beats its three label shuffles only for %s." % andlist(_beat) if _beat else
               "The ML battery (round 2's bundles, not rerun) does no better than its own label shuffles for any target.")
else:
    ML_SENT = "The ML runs were not finished when this text was written."
# ------------------------------------------------------------------------------------------------ cover
T["res_A"] = (
    "Three things, each a family of measures that moves together. 1) The DS's sink spills into the outer molecular layer, the layer "
    "the hilar SST (HIPP) cells' axons cover: the share of the sink beyond v 1.3 is %.1f%% and %.1f%% in WT and %.1f%% to %.1f%% in "
    "the mutants (WT against mutant P %s; event by event, the story pages). 2) After each DS, 30-60 Hz gamma between the blades "
    "fails with gene dose (ρ %+.2f, P %s), and local firing with it (WT against mutant P %s). 3) DSs get narrower with gene dose "
    "(Root Canal half-width ρ %+.2f, P %s) and more of them fall outside the WT envelope (ρ %+.2f, P %s). The DS's rate, size and "
    "fast power do not change. Counted against shuffled labels, the battery as a whole stays at chance (P %s to %s): these are the "
    "families that move, not a sweep of the whole. %s" % (
        100 * R["m"][FOUT]["values"]["m1619"], 100 * R["m"][FOUT]["values"]["m526"],
        100 * min(R["m"][FOUT]["values"][l] for l in TESTED if GENO[l] != "WT"),
        100 * max(R["m"][FOUT]["values"][l] for l in TESTED if GENO[l] != "WT"), p(t(R, FOUT, "WT_mutant")["p"]),
        t(R, GAM, "dose")["rho"], p(t(R, GAM, "dose")["p"]), p(t(R, MUA, "WT_mutant")["p"]),
        t(R, HW, "dose")["rho"], p(t(R, HW, "dose")["p"]), t(R, "strict_outside_share", "dose")["rho"],
        p(t(R, "strict_outside_share", "dose")["p"]), p(min(OMP)), p(max(OMP)), ML_SENT))
_si_b = best(R, "q2|si")
_ds2w = [r for r in (R.get("aa_link") or []) if r["ephys"] == "spec|ds2_width" and r["behavior"] == "entrances|d2_minus_d1"]
T["res_B"] = (
    "DS2 specificity does not change with genotype: the DS1-DS2 separation index, DS2's share and the DS2 sink's spread in depth "
    "show no genotype difference (smallest P %s). Only %s mice separate DS1 from DS2 (index 0.45 or more: %s), and only four DS mice "
    "also ran the arena (WT m526, Het m576, Hom m1603 and m1604). In those four, the mice with the narrower DS2 sink cut their zone "
    "entrances more from day 1 to day 2 (ρ %+.1f, P %s, the strongest four mice can give), the direction you proposed; but with "
    "no genotype difference in the DS measure, these data cannot link genotype, DS2 and learning." % (
        p(min(best(R, k)[1] for k in ("q2|si", "q2|ds2_share", "spec|ds2_width", "spec|ds2_outer"))), WORDS.get(len(OWN), str(len(OWN))),
        andlist(OWN), _ds2w[0]["rho"] if _ds2w else np.nan, p(_ds2w[0]["p"]) if _ds2w else "n/a"))
T["res_C"] = (
    "At the DS peak the hilus is a net current source in %s, unchanged by genotype (smallest P %s). What changes is around it. The "
    "DS's sink reaches into the outer molecular layer, where the hilar SST (HIPP) cells' axons inhibit the granule cells' dendrites, in "
    "every mutant more than in either WT. And in the 50 to 150 ms after each DS, the 30-60 Hz gamma that PV basket cells pace "
    "between the blades falls with gene dose (ρ %+.2f, P %s; a family: 13 of 14 depths and windows lean the same way). Both are what "
    "weaker hilar interneurons would give, the poster's failing gate; neither was tested at the cells." % (
        "every mouse" if HIL_ALL_SRC else "most mice", p(best(R, "hil|ds_hilus")[1]), t(R, GAM, "dose")["rho"], p(t(R, GAM, "dose")["p"])))
T["res_D"] = (
    "On PTEN's borders the ladder is graded by gene dose at its middle rung. BTs are %.1f%% of WT events, %.1f%% of Het and %.1f%% "
    "of Hom (pooled; WT against Hom P %s), and the share of events outside the WT DS envelope (Strict border) rises with gene dose "
    "(ρ %+.2f, P %s). IED-class events on PTEN's border are few (WT %d, Het %d, Hom %d); your 87 hand-sorted Hom IEDs are out of "
    "every count. With your own IEDs as the border (variant B, the story pages), Hom makes the most borderline events at every "
    "border size. BTs carry their mouse's DS depth profile (correlation %.2f to %.2f)." % (
        bt_pct["WT"], bt_pct["Het"], bt_pct["Hom"], p(t(R, "bt_share", "WT_Hom")["p"]), t(R, "strict_outside_share", "dose")["rho"],
        p(t(R, "strict_outside_share", "dose")["p"]), ied_n["WT"], ied_n["Het"], ied_n["Hom"], min(RBT), max(RBT)))
T["res_E"] = (
    "Nine mice carry every test (m531's 10 Lock events are counted, not tested), so WT is two mice, and every WT contrast rests on them. "
    "Sex, age, Cre line and probe placement all lean with genotype. The classes are PTEN's; your 87 hand-sorted Hom IEDs are left "
    "out of the pool. Depth bands were drawn by hand; contacts 42 and 43 are "
    "estimated from their neighbours (40 µm of shank). %s split DS1 from DS2 only under a 2-event floor and are left out of the "
    "type tests. Nothing is corrected for the number of tests; the shuffled-label counts are the guard." % andlist(FLOOR))
T["cover_note"] = (
    "In the tests: a mouse needs 20 Lock events (PTEN's m51 rule). Active avoidance: the five DS mice that also ran the rotating arena "
    "(the 56-mouse active-avoidance menu of 2026-11-23). The prelude (a separate PDF) shows what Root Canal, X-ray and the Extraction Room "
    "made for each mouse, which DS1 / DS2 classifier won, and round 2 against round 3. The story pages (the review site) carry the "
    "three stories as poster panels.")
# ------------------------------------------------------------------------------------------------ how to read
T["read_mice"] = (
    "WT m1619 (F, PV-Cre hom), m526 (F on the DS sheet, M in the active-avoidance records; PV-Cre het), m531 (F, SST-Cre het; 10 events); "
    "Het m1609 (M, PV-Cre hom), m576 (M, SST-Cre het), m1606 (M, SST-Cre hom), m530 (F, SST-Cre het); Hom m1603 (F, SST-Cre hom), "
    "m306 (F, no Cre listed), m1604 (M, SST-Cre hom). One baseline recording each, all on the same H3 channel map, 16 to 36 minutes.")
T["read_steps"] = (
    "PTEN's pipeline with your changes of 2026-11-28 and 29: Root Canal with PTEN's Optimized parameters; a DS border drawn around the "
    "WT events (Snap; 5% and 10% grace); PTEN's IED border, as PTEN (your 87 hand-sorted Hom IEDs left out of the pool); the Halo set (main) and the "
    "Strict set (check); X-ray reads on the VACC with contacts 42 and 43 made again from 40, 41, 44 and 45; the KCNT1 Extraction Room "
    "in the depth bands you drew; the frozen battery (every measure under seven filters and before / after each event), with MML and "
    "OML by PTEN's tight rule; the ML battery (Extraction Room 2.0, leave one mouse out). All of it in a private copy of Jarvis on "
    "the VACC that never syncs.")
T["read_floor"] = (
    "With 2 WT, 4 Het and 3 Hom in the tests, the smallest exact Mann-Whitney P is 0.20 for WT against Hom, 0.13 for WT against Het, "
    "0.056 for WT against mutant and 0.057 for Het against Hom; t tests can go lower, and the menu reports the smallest P of the "
    "applicable tests, as the PTEN menus did, so with two WT mice a P under 0.05 for a WT contrast comes from a t test. Gene dose over "
    "nine mice can reach P 0.002 (Spearman, every ordering) and lower (Pearson).")
T["read_confounds"] = (
    "Sex: both analyzed WT are female, three of four Het male, two of three Hom female. Age at recording: the 16xx mice were 10 to 18 weeks "
    "old, m526 about 29 weeks and m576 and m531 about 43. Cre line: both analyzed WT carry PV-Cre, the Hom carry SST-Cre (hom) or none. "
    "Probe placement: the dentate sits lower on the shank in the three Hom recordings (their upper sink at contacts 36 to 41) than in "
    "most WT and Het (30 to 36), so contacts 42 and 43 fall at a different depth in the dentate in Hom. The five active-avoidance mice "
    "had a retro-orbital virus injection 2 to 32 days before the arena.")
# ------------------------------------------------------------------------------------------------ contacts 42 and 43
_f1 = {(f["family"], f["contrast"]): f for f in R1["battery"]["main"]["families"]}
_f2 = {(f["family"], f["contrast"]): f for f in R["battery"]["main"]["families"]}


def _lam(fx, c):
    f = fx.get(("laminar", c))
    return 100.0 * f["p05"] / f["n"] if f and f["n"] else np.nan


T["F_title"] = ("Contacts 42 and 43 read low on the H3. Made again from 40, 41, 44 and 45, the false sink round 1 left at them is gone")
T["F_results"] = (
    "As recorded, contact 43 reads %s low in %s of the ten recordings and contact 42 low in %s (it is tested against the faulty 43, so "
    "more than shown). Round 1 made 43 again from 41, 42, 44 and 45 and left a faint sink at 42 and 43 that you found in m530, m1606 "
    "and m1609; rounds 2 and 3 make both again from 40, 41, 44 and 45. The laminar family's share of Het-against-Hom tests under P "
    "0.05 stays at chance (round 1 %.0f%%, now %.0f%%; chance 5%%)." % (
        LOWR, WORDS.get(len(LOW43), str(len(LOW43))), WORDS.get(len(LOW42), str(len(LOW42))), _lam(_f1, "Het_vs_Hom"),
        _lam(_f2, "Het_vs_Hom")))
T["F_a"] = "Each contact's gain against the line of its neighbours, as recorded (before anything was made again)"
T["F_mouse"] = "m1609"
T["F_b"] = "m1609: your band (bar) and the battery's two main sinks (triangles), round 1 against now"
T["F_c"] = "Every recording: your band, the main sinks and the winner's index, round 1 > now"
T["F_d"] = "The battery's laminar family: tests with P under 0.05, round 1 against now"
T["F_note"] = (
    "Why it matters. A contact that reads low turns its own voltage into a narrow sink and source pair in the CSD, and that pair can "
    "pull the classifiers and the battery's depth axes toward it. WT against mutant stays high in both (%.0f%% and %.0f%%): with "
    "two WT mice the t tests reach small P easily, and the shuffled-label count (page 4) shows it is no more than chance. Cost of the "
    "fix: 40 µm of the shank are estimated from their neighbours, not measured. What to do in Jarvis: mark contacts 42 and 43 bad on "
    "the KCNT1 sessions (a shared record: your call), so every tool reads the shank the way this run did." % (
        _lam(_f1, "WT_vs_mutant"), _lam(_f2, "WT_vs_mutant")))
# ------------------------------------------------------------------------------------------------ the battery
T["A1_title"] = "Counted against shuffled labels, no contrast moves more measures than chance, in any part of the battery"
T["A1_results"] = (
    "Main battery: gene dose P %s, Het against Hom P %s, WT against mutant P %s; under the filters P %s to %s; before and after the DS "
    "P %s to %s. WT against Het and WT against Hom move nothing: with two WT mice they cannot. Round 2 (panel b, the KCNT1 IED "
    "border) said the same. The stories rest on families picked by what they measure, not on this count." % (
        p(om["dose_all"]["p_more_hits_than_chance"]), p(om["Het_vs_Hom"]["p_more_hits_than_chance"]),
        p(om["WT_vs_mutant"]["p_more_hits_than_chance"]),
        p(min(omf[c]["p_more_hits_than_chance"] for c in ("dose_all", "Het_vs_Hom", "WT_vs_mutant"))),
        p(max(omf[c]["p_more_hits_than_chance"] for c in ("dose_all", "Het_vs_Hom", "WT_vs_mutant"))),
        p(min(oma[c]["p_more_hits_than_chance"] for c in ("dose_all", "Het_vs_Hom", "WT_vs_mutant"))),
        p(max(oma[c]["p_more_hits_than_chance"] for c in ("dose_all", "Het_vs_Hom", "WT_vs_mutant")))))
T["A1_a"] = "Round 3 (PTEN's borders, the 87 hand-sorted IEDs out): the results"
T["A1_a2"] = "Round 2 (the KCNT1 IED border), for comparison"
T["A1_c"] = "The strongest measures of each contrast (round 3; one row per measure, its strongest variant)"
T["A1_note"] = (
    "Read these as leads only: the counts above say that, as a whole, they are what shuffled labels also give. The whole battery, every "
    "measure and test, is in tables/.")
T["A2_title"] = ("The three stories, mouse by mouse: the sink spills outward, gamma fails after each DS, and DSs narrow and leave the WT "
                  "envelope")
T["A2_results"] = (
    "Every mutant puts more of its DS sink beyond v 1.3 than either WT; 30-60 Hz gamma and local firing after a DS fall with gene "
    "dose; DSs get narrower and more fall outside the WT envelope. The DS's rate and its sink do not change, and the hilus is a source "
    "at every DS peak.")
T["A2_picks"] = [
    {"key": FOUT, "title": "The sink spills into the outer layer", "ylabel": "Share of the sink beyond v 1.3"},
    {"key": GAM, "title": "Gamma after a DS fails with dose", "ylabel": "30-60 Hz after over before (log2)"},
    {"key": MUA, "title": "Local firing after a DS: the same", "ylabel": "MUA after over before (log2)"},
    {"key": HW, "title": "DSs narrow with gene dose", "ylabel": "DS half-width (ms)"},
    {"key": "strict_outside_share", "title": "More events leave the WT envelope", "ylabel": "Share outside, Strict"},
    {"key": "bt_share", "title": "BTs: Hom above WT", "ylabel": "BT share of Lock events"},
    {"key": "ds_rate", "title": "The DS rate does not change", "ylabel": "DS per minute"},
    {"key": "q1|sink|v6", "title": "The DS sink itself does not change", "ylabel": "DS sink (WT = 1)"}]
T["A2_note"] = (
    "a: the share of the mean DS's sink beyond v 1.3 (v: 0 the cell-layer source, 1 the main sink), from each recording's own "
    "landmarks. b, c: the before / after battery (power 50 to 150 ms after each DS over 150 to 50 ms before, between the upper sink "
    "and the middle of the dentate); a ratio, so a contact's gain cancels. d-g: Root Canal's numbers and classes (PTEN's borders). "
    "h: the DS sink on the WT average's scale. Brackets: pair tests with P under 0.05.")
# ------------------------------------------------------------------------------------------------ ML
if ML_:
    h, s_, sh = ML_
    hh, sh_hh = npass(h, "het_vs_hom"), shuf_max(sh, "het_vs_hom")
    nb = (h.get("het_vs_hom") or {}).get("nuisance_best")
    FOLLOW = []
    for name in ML["order"]:
        run_ = ML["runs"][name]
        if "all events" not in name or not name.startswith("Halo"):
            continue
        lg = labels_of(run_["amber"])
        if not lg or run_["answered"] < 0.9 * run_["n"]:
            continue
        a_, r_ = follow(lg, BAND_TOP["rec"])
        S_ = run_["summary"]
        FOLLOW.append({"name": name, "version": "rec", "shuffled": "shuffled" in name, "hvh_follow": a_, "dose_follow": r_,
                       "hvh_pass": npass(S_, "het_vs_hom")[0], "hvh_n": npass(S_, "het_vs_hom")[1], "dose_pass": npass(S_, "dose")[0],
                       "dose_n": npass(S_, "dose")[1], "labels": lg})
    T["A3_follow"] = FOLLOW
    rows_ = []
    for tg in TGW:
        a, n = npass(h, tg)
        b_, _ = npass(s_, tg)
        m = shuf_max(sh, tg)
        rows_.append("%s %d (Strict %d; shuffles at most %s)" % (TGW[tg], a, b_, "-" if m is None else m))
    n_all = npass(h, "dose")[1]
    T["A3_title"] = ("Round 2's ML battery (not rerun): the real labels do no better than the same models on shuffled labels" if not _beat else
                     "Round 2's ML battery (not rerun) beats its shuffles only for %s" % andlist([b.split(" (")[0] for b in _beat]))
    T["A3_results"] = (
        "Models at the bar, of %d per target, Halo set: %s. A model given only placement, year and event counts reaches AUC %s for Het "
        "against Hom. %s" % (n_all, "; ".join(rows_), "%.2f" % nb if nb is not None else "n/a", ML_SENT))
    T["A3_d"] = "Each label set: following the band's start against Het-vs-Hom models at the bar"
    T["A3_note"] = (
        "The bar: AUC 0.80 (two groups, three groups), rank correlation 0.70 (gene dose). Testing: leave one mouse out, or one mouse of each "
        "group; 9 mice (m531 out), so a two-group model trains on 4 to 7 mice. Panel d: the share of Het-Hom mouse pairs that the band's "
        "start puts in order (1: every pair; 0.5: no better than chance), the band's start being the top contact of the band you drew. "
        "Three shuffles are too few to set a 95th percentile: read them as examples of what labels unrelated to genotype can reach.%s" % (
            "".join(" When this page was drawn, %d of the %d tasks of '%s' were still running on the VACC." % (
                v["n"] - v["answered"], v["n"], k_) for k_, v in ML["runs"].items() if v["answered"] < 0.9 * v["n"] and "all events" in k_)))

    def run_s(name):
        return ((ML["runs"].get(name) or {}).get("summary") or {})
    T12 = run_s("Halo · DS1 vs DS2").get("ds1_vs_ds2") or {}
    T3 = run_s("Halo · DS3 vs DS1 and DS2").get("ds3_vs_ds12") or {}
    T12s = run_s("Strict · DS1 vs DS2").get("ds1_vs_ds2") or {}
    T3s = run_s("Strict · DS3 vs DS1 and DS2").get("ds3_vs_ds12") or {}
    TY_ = run_s("Halo · one DS type at a time")
    TW_ = run_s("Halo · random twins (yardstick)")
    CO_ = run_s("Halo · DS1 minus DS2 per mouse")
    if T12 and TY_ and TW_:
        pm = (T12.get("best") or {}).get("per_mouse") or []
        pm = list(pm.values()) if isinstance(pm, dict) else pm
        pm = sorted([x for x in pm if x.get("auc") is not None], key=lambda x: x["auc"])
        gains = []
        for t_ in ("dose", "het_vs_hom", "geno3"):
            for s3 in ("ds1", "ds2", "ds3"):
                a_ = TY_.get(t_ + "@" + s3) or {}
                b_ = TW_.get(t_ + "@twin" + s3[-1]) or {}
                gains.append((a_.get("n_pass", 0) - b_.get("n_pass", 0), t_ + "@" + s3, a_.get("n_pass", 0), b_.get("n_pass", 0),
                              (a_.get("best") or {}).get("n_mice"), a_.get("n_models", 0)))
        gains.sort(reverse=True)
        g0 = gains[0]
        TWD = {"dose": "gene dose", "het_vs_hom": "Het against Hom", "geno3": "the three genotypes"}

        def tname(k):
            t_, s3 = k.split("@")
            return "%s on %s" % (TWD[t_], s3.upper())
        cvh = CO_.get("het_vs_hom contrast") or {}
        nos = [v for v in (T12.get("by_view") or {}).items() if v[0] in ("context", "before_after", "spectrogram", "no_shape")]
        T["A4_title"] = ("DS types: told apart event by event in some mice, and no type carries genotype better than a random twin"
                         if g0[0] <= 0 else "DS types: %s is the one type that beats its random twin" % tname(g0[1]))
        T["A4_results"] = (
            "Event by event, a model trained on the other mice tells DS1 from DS2 with a mean AUC of %.2f within each held-out mouse "
            "(Strict %.2f; bar 0.80; %d of %d models reach it), from %.2f in %s to %.2f in %s. DS3 against DS1 and DS2 together: %.2f "
            "(Strict %.2f; %d of %d at the bar). Taken one type at a time, the most any type gains over a random twin of the same size "
            "is %s: %d of %d models at the bar against %d for its twin. DS1 minus DS2 per mouse, Het against Hom: %d of %d. WT targets "
            "cannot be read on DS types: m526 is the only WT mouse with types." % (
                (T12.get("best") or {}).get("score", {}).get("main", np.nan), (T12s.get("best") or {}).get("score", {}).get("main", np.nan),
                T12.get("n_pass", 0), T12.get("n_models", 0), pm[0]["auc"] if pm else np.nan, pm[0]["lab"] if pm else "-",
                pm[-1]["auc"] if pm else np.nan, pm[-1]["lab"] if pm else "-",
                (T3.get("best") or {}).get("score", {}).get("main", np.nan), (T3s.get("best") or {}).get("score", {}).get("main", np.nan),
                T3.get("n_pass", 0), T3.get("n_models", 0), tname(g0[1]), g0[2], g0[5], g0[3], cvh.get("n_pass", 0), cvh.get("n_models", 0)))
        T["A4_a"] = "One DS type at a time (DS1 blue, DS2 orange, DS3 green) against random twins of the same size (black)"
        T["A4_b"] = "Telling the types apart event by event, in mice the model never saw: the best model of each view"
        T["A4_note"] = (
            "One type at a time: the models see only that type's events in each mouse (DS3 taken out of DS1 and DS2, as in the battery); a "
            "mouse with fewer than 5 events of the type sits it out. Random twins: the same number of events drawn at random from all of "
            "the mouse's events; a type carries a difference only if it beats its twin. Event by event: one call per event, tested on a "
            "held-out mouse, scored within that mouse. The types were named from the depth profile, so views that include it are expected "
            "to score high; without it (context, before / after power, the spectrogram) the best DS1-against-DS2 view reaches %s." % (
                "%.2f" % max(v for _, v in nos) if nos else "n/a"))
T.setdefault("A4_title", "DS types in the ML battery")
# ------------------------------------------------------------------------------------------------ DS2 specificity
T["B1_title"] = "DS2 specificity does not change with genotype"
T["B1_results"] = (
    "The separation index of DS1 and DS2, DS2's share, the spread of the DS2 sink in depth and its spill toward the outer layer show no "
    "genotype difference. %s and %s have no DS1 / DS2 split under the usual floor and m531 too few events, so with m526 the only WT "
    "mouse left, only gene dose and Het against Hom are tested." % (FLOOR[0] if FLOOR else "-", FLOOR[1] if len(FLOOR) > 1 else "-"))
T["B1_note"] = (
    "DS2 specificity here is four things, any of which could be meant: how well DS1 and DS2 separate (separation index of the winner, DS3 "
    "taken out), DS2's share of typed DS, how narrow the DS2 sink is within a blade (the weighted spread of the sink in depth), and how "
    "little of it lies beyond v 1.3 (toward the outer molecular layer). The score in panel d is the mean z of the first, minus the third, "
    "minus the fourth. Layers come from each recording's own DS in the band you drew.")
T["B2_title"] = "Four mice have both tests: the narrower their DS2 sink, the more they learned, but genotype does not move it"
T["B2_results"] = (
    "Five DS mice also ran the rotating arena, and m531 has too few events for a DS2 measure, so four remain (WT m526, Het m576, Hom m1603 "
    "and m1604). DS2 sink spread against the change in zone entrances from day 1 to day 2: ρ %+.1f, P %s, the strongest four mice can "
    "give; the separation index: ρ %+.1f, P %s. Across all 56 arena mice Het and Hom improve less than WT (entrances P 0.031 and 0.034), "
    "but no DS2 measure differs by genotype in the DS mice, so these data cannot tie the two together yet." % (
        _ds2w[0]["rho"] if _ds2w else np.nan, p(_ds2w[0]["p"]) if _ds2w else "n/a",
        *(lambda r: (r[0]["rho"], p(r[0]["p"])) if r else (np.nan, "n/a"))(
            [r for r in (R.get("aa_link") or []) if r["ephys"] == "q2|si" and r["behavior"] == "entrances|d2_minus_d1"])))
T["B2_a"] = "Active avoidance by genotype, every mouse that ran it (dots); ringed: the five that also have a DS recording"
T["B2_b"] = "The four mice with both: DS2 measures against learning from day 1 to day 2"
T["B2_note"] = (
    "Active-avoidance values are at one floor speed (4.4 deg/s), from the 2026-11-23 menu. Lower = more learning on the first two rows. "
    "All five DS-and-arena mice had a retro-orbital virus injection 2 to 32 days before the arena, and m526's sex differs between the two "
    "records. With four mice, a rank correlation can only reach P 0.083.")
# ------------------------------------------------------------------------------------------------ hilus
T["C_title"] = "The hilus is a net source at every DS; what changes is the outer layer's sink and the gamma after each DS"
T["C_results"] = (
    "The hilus is a net current source at the peak of every DS, unchanged by genotype. The sink spills into the outer molecular layer "
    "(where the hilar SST cells' axons end) in every mutant more than in either WT, and the gamma and local firing between the blades "
    "after each DS fall with gene dose. The sink's decay and its fast power do not change.")
T["C_keys"] = ["hil|ds_hilus", "bat|net_between_median|all", FOUT, GAM, MUA, "q1|decay|v6", "q1|out", "rc_hf_ds"]
T["C_hil|ds_hilus"] = "Hilus at the DS peak: a net source in every mouse"
T["C_bat|net_between_median|all"] = "Net CSD between the blades: no genotype difference"
T["C_" + FOUT] = "The sink in the outer layer (SST axons): more in every mutant"
T["C_" + MUA] = "Local firing after a DS: down in mutants"
T["C_" + GAM] = "Gamma after a DS falls with gene dose"
T["C_q1|decay|v6"] = "Sink decay: no change"
T["C_q1|out"] = "Fast power for a standard sink: no change"
T["C_rc_hf_ds"] = "DS fast power (Root Canal): no change"
T["C_note"] = (
    "What each measure can say about the cells (none of it tested here): the hilus at the DS peak is the current returning through the "
    "granule cell layers and hilus; SST (HIPP) cells' axons end in the outer molecular layer, where DS1's sink lies; PV basket cells sit at "
    "the granule layer's hilar border and pace gamma and fast activity; the sink's decay is shaped by inhibition. Round 3 throughout "
    "(PTEN's borders, the 87 hand-sorted IEDs out, contacts 42 and 43 made again).")
# ------------------------------------------------------------------------------------------------ the ladder
T["D1_title"] = "On PTEN's borders the ladder's middle rung follows gene dose: BTs are about 1% of WT events and 3 to 4% of Hom"
T["D1_results"] = (
    "Pooled, BTs are %.1f%% of WT events, %.1f%% of Het and %.1f%% of Hom; IED-class events on PTEN's border are few (WT %d, Het %d, "
    "Hom %d), and your 87 hand-sorted Hom IEDs are out of every count." % (bt_pct["WT"], bt_pct["Het"], bt_pct["Hom"], ied_n["WT"],
                                                                         ied_n["Het"], ied_n["Hom"]))
T["D1_a"] = "What is not a DS, mouse by mouse (Halo workflow)"
T["D1_b"] = "BTs per minute"
T["D1_c"] = "Each mouse's median DS, BT and IED-class event on Root Canal's three numbers"
T["D1_note"] = (
    "Root Canal's classes are drawn in these three numbers (the borders are hulls in amplitude, fast power and half-width), so where a "
    "class sits in them is partly how the classes are made. What is not by construction: how often each class occurs, and (next page) "
    "its depth profile. The border is PTEN's own, drawn from 39 hand-sorted PTEN IEDs, so it was not tuned on these mice.")
T["D2_title"] = "BTs and IED-class events carry their mouse's DS depth profile: same sinks, same hilar source"
T["D2_results"] = (
    "In every mouse with five BTs or more, the BT's mean CSD at its peak matches the mouse's DS down the shank (correlation %.2f to %.2f), "
    "and the few IED-class events match too (%.2f to %.2f), with the deepest sink in the same molecular layer and the hilus a net source. "
    "Nothing in these awake recordings starts in the hilus; the poster's hilar IEDs come from urethane recordings." % (
        min(RBT), max(RBT), min(RIED), max(RIED)))
T["D2_a"] = "Mean CSD at the peak down the shank, each class on the mouse's own DS sink scale"
_one_src = [l for l in TESTED if (PRE["halo"][l].get("landmarks") or {}).get("source_gap_um", 1.0) < 1.0]
T["D2_note"] = (
    "2 kHz X-ray reads of every Halo-workflow event, CSD by Jarvis's operator at 20 µm with contacts 42 and 43 made again from their "
    "neighbours; the shaded band: the cell layers and hilus between the two blades' sources (from each recording's own DS)%s." % (
        "" if not _one_src else "; in %s the two blades' sources fall on one contact (%s), so the band is a line" % (
            andlist(_one_src), ", ".join("%d" % (round(PRE["halo"][l]["landmarks"]["GU"]) + 1) for l in _one_src))))
# ------------------------------------------------------------------------------------------------ Jeremy
T["E1_title"] = "Jeremy's questions 1 to 4, ten mice: no change in efficacy, in DS1 / DS2 or in the layer sinks and frequencies"
T["E1_results"] = (
    "Sink size, fast power for a standard sink, the separation index, DS2's share and both blades' MML sinks and dominant frequencies "
    "show no genotype difference (every P %s or more)." % p(min(best(R, k)[1] for k in (
        "q1|sink|v6", "q1|out", "q2|si", "q2|ds2_share", "q3|tight|v6|lMML", "q3|tight|v6|uMML", "q4|dom|tight|5-100|DS|lMML",
        "q4|dom|tight|5-100|DS|lOML") if k in R["t"])))
T["E1_keys"] = ["q1|sink|v6", "q1|out", "q2|si", "q2|ds2_share", "q3|tight|v6|lMML", "q3|tight|v6|uMML", "q4|dom|tight|5-100|DS|lMML",
                "q4|dom|tight|5-100|DS|lOML"]
T["E2_title"] = "Questions 5 to 8: the filters change nothing, and BTs, larger than their DS, are commonest in Hom"
T["E2_results"] = (
    "Opening the filter leaves the layer results where they were. BTs carry more current and fast power than their own mouse's DS in "
    "most mice; their rate leans with gene dose (BT rate ρ %+.2f, P %s) and how much larger than the DS they are rises with it "
    "(ρ %+.2f, P %s, the mice with five BTs or more)." % (
        t(R, "bt_rate", "dose").get("rho", np.nan), p(t(R, "bt_rate", "dose").get("p", np.nan)),
        t(R, "bt_minus_ds_amp", "dose").get("rho", np.nan), p(t(R, "bt_minus_ds_amp", "dose").get("p", np.nan))))
T["E2_keys"] = ["q3|tight|b_none|lMML", "q4|gain|tight|notch|DS|lMML", "bt_rate", "bt_share", "bt_minus_ds_hf", "bt_minus_ds_amp",
                "q4|gain|tight|notch|TZ|lMML", "q4|sink|tight|notch|TZ|lMML"]
T["E1_note"] = (
    "Questions in PTEN's wording with %% KO read as gene dose: 1 efficacy, 2 DS1 against DS2, 3 the layer sinks by blade, 4 the dominant "
    "frequency by blade. Layers by the tight rule (MML on the DS2 sink, OML on the DS1 sink, ±40 µm); only %s separate (index 0.45 or "
    "more), so the other mice place MML on the all-DS sink and OML the median DS1-DS2 distance farther out (%.0f contacts upper, %.0f "
    "lower, from those %s mice)." % (andlist(OWN), TL["median_gap_contacts"]["upper"], TL["median_gap_contacts"]["lower"],
                                    WORDS.get(len(OWN), str(len(OWN)))))
T["E2_note"] = (
    "5 and 8: the same measures with the filter opened (notch only). 6: whether gene dose predicts the abnormal events (BT rate and share). "
    "7: BTs against the same mouse's DS (fast power and amplitude gained over the DS; the BT lower-MML sink and fast-power gain).")
# ------------------------------------------------------------------------------------------------ every mouse
T["every_keys"] = ["ds_rate", "bt_rate", "ied_rate", "bt_share", "strict_outside_share", "rc_amp_ds", "rc_hf_ds", "rc_hw_ds", "q1|sink|v6",
                   "q1|out", "q2|si", "q2|ds2_share", "spec|composite", "hil|ds_hilus", MUA, GAM]
T["every_strict"] = (
    "every test of the main pages was also run on the Strict set; tables/per_mouse_values_and_tests.csv has every measure and test.")
T["questions"] = []
NB = chr(160)


def glue(x):
    """Keep a statistic with its number on one line (a non-breaking space)."""
    if isinstance(x, str):
        return re.sub(r"(ρ|P|g|n) (?=[-+0-9])", lambda m: m.group(1) + NB, x)
    if isinstance(x, list):
        return [glue(v) for v in x]
    if isinstance(x, dict):
        return {k: glue(v) for k, v in x.items()}
    return x


T = {k: (glue(v) if k not in ("A2_picks", "C_keys", "E1_keys", "E2_keys", "every_keys", "A3_follow", "F_mouse") else v) for k, v in T.items()}
json.dump(T, open(os.path.join(HERE, "ktext.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ktext.json", len(T), "keys")
for k in ("res_A", "res_B", "res_C", "res_D", "res_E", "F_results", "A1_results"):
    print("--", k, T[k])
