"""Put the KCNT1 DS story menu (kstory_menu.py) on the review site: the pages as the story cards' figures, the numbers, the
checks, captions ready to paste, and the leads that did not hold. Keeps the first round 3 cards as stories_round3_first.json.

  python kstory_site.py <review site folder>
"""
import json
import os
import pickle
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
MENU = os.path.join(ROOT, "story", "menu")
SITE = sys.argv[1]
IMG = os.path.join(SITE, "img", "stories")
R = pickle.load(open(os.path.join(MENU, "results.pkl"), "rb"))
o, p, s, su = R["oml"], R["power"], R["shape"], R["sure"]
GENO = {"m1619": "WT", "m526": "WT", "m1609": "Het", "m576": "Het", "m1606": "Het", "m530": "Het", "m1603": "Hom", "m306": "Hom",
        "m1604": "Hom"}


def pq(x):
    if x is None or not np.isfinite(x):
        return "n/a"
    return "< 0.0001" if x < 0.0001 else ("%.4f" % x if x < 0.001 else ("%.3f" % x if x < 0.01 else "%.2g" % x))


def by(vals, g, fmt):
    return ", ".join(fmt % vals[l] for l in GENO if GENO[l] == g and l in vals)


# keep the first round 3 cards and their pictures
old = os.path.join(SITE, "stories.json")
keep = os.path.join(SITE, "stories_round3_first.json")
if os.path.isfile(old) and not os.path.isfile(keep):
    shutil.copy2(old, keep)
os.makedirs(os.path.join(IMG, "old_round3_first"), exist_ok=True)
for f in os.listdir(IMG):
    if f.startswith("r3_fig"):
        shutil.move(os.path.join(IMG, f), os.path.join(IMG, "old_round3_first", f))
for f in os.listdir(MENU):
    if f.endswith(".png"):
        shutil.copy2(os.path.join(MENU, f), os.path.join(IMG, "menu_" + f))
shutil.copy2(os.path.join(ROOT, "story", "KCNT1_DS_Story_Menu_112926.pdf"), os.path.join(IMG, "KCNT1_DS_Story_Menu_112926.pdf"))

rows = {r[1]: r for r in su["rows"]}
g30 = p["med"]["g30"]
b15 = p["med"]["b15"]
hw = s["med"]["hw"]
fam = p["fast_family"]
bat = p["battery"]
stories = [
    {"key": "oml_spill", "rank": 1, "recommended": True,
     "title": "With KCNT1 gene dose, the dentate spike's sink spills into the outer molecular layer",
     "short": "In WT mice a dentate spike's current sink stops just past its peak, in the middle molecular layer. In every Het and "
              "Hom mouse it runs on into the outer molecular layer, the layer hilar SST (HIPP) cells guard.",
     "fig": "img/stories/menu_02_story1_outer_layer.png",
     "numbers": [
         "DS whose sink reaches v 1.4: WT %s%%; Het %s%%; Hom %s%% (4,456 DS)." % (by(o["share"], "WT", "%.0f"),
                                                                                  by(o["share"], "Het", "%.0f"),
                                                                                  by(o["share"], "Hom", "%.0f")),
         "Mouse level: gene dose rho %+.2f, exact P %s over all 1,260 relabelings (the menu's test P %s); WT against Hom P %s, "
         "Hedges g %+.1f." % (o["rho"], pq(o["p"]), pq(o["t"]["dose"]["p"]), pq(o["t"]["WT_Hom"]["p"]), o["t"]["WT_Hom"]["g"]),
         "Spike level (where each DS's sink ends): all spikes pooled, every pair P < 0.0001; mixed model with the mouse as a "
         "random effect: WT-Het P %s, WT-Hom P %s, Het-Hom P %s, gene dose P %s." % (
             pq(o["mixed"]["WT_Het"]), pq(o["mixed"]["WT_Hom"]), pq(o["mixed"]["Het_Hom"]), pq(o["mixed"]["dose"])),
         "Not a change in the DS1/DS2 mix: inside DS2 (medial-path) spikes alone, 5 of 6 typed mutants spill (74 to 95%; m1609 "
         "15%) against 28% in the one typed WT (m526).",
     ],
     "robust": "Strict set rho %+.2f (P %s), variant B %+.2f (P %s), round 2 %+.2f (P %s). Lower blade farther in all seven "
               "mutants, upper in six of seven." % (o["strict"][0], pq(o["strict"][1]), o["B"][0], pq(o["B"][1]),
                                                     o["round2"][0], pq(o["round2"][1])),
     "caveat": "Nine mice, two WT (m531, 10 DS, left out). The shift is a few tens of microns, under two contacts of the H3, on "
               "each recording's own axis. Statistical power: at half this round's effect, 4 mice a genotype (WT against Hom).",
     "poster": "Fits the conclusion 'hilar inhibition gives way first' and the SST panel (F): the outer molecular layer is where "
               "hilar SST (HIPP) cells inhibit the granule cells' dendrites, and KCNT1 gain of function quiets SST interneurons.",
     "caption": "In KCNT1 mice the dentate spike's sink spills into the outer molecular layer. a, Mean CSD at the DS peak on each "
                "recording's folded blade axis (0, granule-layer source; 1, main sink); WT (2 mice), Het (4), Hom (3); shading, "
                "SEM. b, Share of each mouse's DS whose sink still runs at v 1.4, on three event sets. c, Where each DS's sink "
                "ends: thin lines, single mice; thick, genotype means with 95%% bands. d, Every DS; stars, all spikes pooled; in "
                "brackets, mixed model with the mouse as a random effect. Gene dose rho %+.2f, exact P %s; spike level P %s."
                % (o["rho"], pq(o["p"]), pq(o["mixed"]["dose"]))},
    {"key": "power_answer", "rank": 2, "recommended": True,
     "title": "The power analysis: the fast answer that follows each dentate spike in WT and Het mice is gone in Hom",
     "short": "50 to 150 ms after each DS, beta, gamma and ripple-band power in the dentate rise over the moments just before it in "
              "WT and Het mice. In every Hom mouse the rise is gone and fast power falls instead. Slow rhythms (1-12 Hz) do not "
              "change.",
     "fig": "img/stories/menu_03_story2_power.png",
     "numbers": [
         "30-60 Hz after over before (log2, each mouse's median DS): WT %s; Het %s; Hom %s. Gene dose rho %+.2f, exact P %s."
         % (by(g30, "WT", "%+.2f"), by(g30, "Het", "%+.2f"), by(g30, "Hom", "%+.2f"), p["bands"][3][1], pq(p["bands"][3][2])),
         "15-30 Hz: WT %s; Het %s; Hom %s; rho %+.2f, exact P %s. In both bands every Hom mouse is below every WT and Het mouse."
         % (by(b15, "WT", "%+.2f"), by(b15, "Het", "%+.2f"), by(b15, "Hom", "%+.2f"), p["bands"][2][1], pq(p["bands"][2][2])),
         "Spike level, mixed model with the mouse as a random effect (30-60 Hz): WT-Hom P %s, Het-Hom P %s, gene dose P %s; "
         "15-30, 60-100 and 100-250 Hz also P < 0.01 for dose; 1-4 Hz, 4-12 Hz and MUA not." % (
             pq(p["mixed_g30"]["WT_Hom"]), pq(p["mixed_g30"]["Het_Hom"]), pq(p["mixed_g30"]["dose"])),
         "Every depth (the battery's measure): fast bands %d of %d negative, family P %s; slow bands family P %s."
         % (fam[2], fam[3], pq(fam[1]), pq(p["slow_family"][1])),
     ],
     "robust": "The battery's own whole-shank 30-60 Hz measure: Halo rho %+.2f (P %s), Strict %+.2f (P %s), variant B %+.2f "
               "(P %s); the fast-band family P 0.036 on Strict and 0.031 on variant B. Round 2 did not show it (rho %+.2f, "
               "P %s): m1603 then rose like a WT." % (bat["30-60"][0][0], pq(bat["30-60"][0][1]), bat["30-60"][1][0],
                                                     pq(bat["30-60"][1][1]), bat["30-60"][2][0], pq(bat["30-60"][2][1]),
                                                     bat["30-60"][3][0], pq(bat["30-60"][3][1])),
     "caveat": "Two WT mice; Het sits with WT, so the step is at Hom. The battery's measure is weaker for 15-30 Hz (rho %+.2f). "
               "Statistical power: at half this round's effect, 11 mice a genotype (WT against Hom)." % bat["15-30"][0][0],
     "poster": "A second face of the conclusion: fast rhythms in the dentate are paced by interneurons (PV basket cells first); "
               "the burst after a DS is their answer, and KCNT1 gain of function quiets interneurons.",
     "caption": "After each dentate spike, the fast answer of the dentate fails with KCNT1 gene dose. a, Time-frequency power of "
                "the CSD around the DS (Morlet, 20-250 Hz), each mouse against its own 150-50 ms before; median of each "
                "genotype's mice; gray, the DS itself. b, After (50-150 ms) over before (150-50 ms) in each band, each mouse's "
                "median DS; stars, gene dose (exact). c, Every DS, 30-60 Hz; stars, all spikes pooled; in brackets, mixed model "
                "with the mouse as a random effect. d, Gene-dose rho at every depth and band. 30-60 Hz rho %+.2f, exact P %s; "
                "spike level P %s." % (p["bands"][3][1], pq(p["bands"][3][2]), pq(p["mixed_g30"]["dose"]))},
    {"key": "shape_briefer", "rank": 3, "recommended": False,
     "title": "A lead: on the main event set the KCNT1 dentate spike gets briefer, while PTEN's fast power does not move",
     "short": "PTEN's three Root Canal numbers on KCNT1: half-width falls with gene dose; amplitude and fast power do not. As in "
              "PTEN, borderline events (BTs) carry IED-like fast power.",
     "fig": "img/stories/menu_04_story3_shape.png",
     "numbers": [
         "DS half-width, each mouse's median: WT %s ms; Het %s; Hom %s. Gene dose rho %+.2f, P %s; Het against Hom P %s."
         % (by(hw, "WT", "%.1f"), by(hw, "Het", "%.1f"), by(hw, "Hom", "%.1f"), s["hw"]["dose"]["rho"], pq(s["hw"]["dose"]["p"]),
            pq(s["hw"]["Het_Hom"]["p"])),
         "Spike level, mixed model on the log: WT-Hom P %s, Het-Hom P %s, gene dose P %s." % (
             pq(s["mixed_hw"]["WT_Hom"]), pq(s["mixed_hw"]["Het_Hom"]), pq(s["mixed_hw"]["dose"])),
         "Fast power at the DS (240-420 Hz; PTEN's signal): WT 14.1 and 16.3 dB, Het 12.7 to 16.6, Hom 13.3 to 15.8; no trend.",
         "BTs carry %+.1f to %+.1f dB more fast power than the same mouse's DS in %d of %d mice (paired Wilcoxon P %s), as in PTEN."
         % (min(s["bt_gaps"]), max(s["bt_gaps"]), sum(g_ > 0 for g_ in s["bt_gaps"]), len(s["bt_gaps"]), pq(s["bt_p"])),
         "Events outside the WT DS border (Strict): rho %+.2f, exact P %s." % (s["out"][0], pq(s["out"][1])),
     ],
     "robust": "Holds on the Halo set and spike by spike only: Strict rho %+.2f, variant B %+.2f, round 2 %+.2f, all short of "
               "P 0.05." % (s["hw_checks"][0][0], s["hw_checks"][1][0], s["hw_checks"][2][0]),
     "caveat": "m531 (WT, left out for its 10 DS) has the briefest median DS of all (6.4 ms). Statistical power: at half this "
               "round's effect, 16 mice a genotype (Het against Hom).",
     "poster": "Methods or a side note: the PTEN contrast (PTEN's IED+ DS gained fast power; KCNT1's change place and shape "
               "instead) is the interesting part.",
     "caption": "PTEN's Root Canal numbers on KCNT1 dentate spikes. a, Half-width, amplitude and fast power, each mouse's median "
                "DS. b, Half-width of every DS: thin lines, single mice; thick, genotype means. c, Every DS; stars, all spikes "
                "pooled; in brackets, mixed model on the log. d, Fast power of DS, BTs and IED-class events in each mouse with 4 "
                "BTs or more. e, Events outside the WT DS border, and variant B's border sweep. f, The same numbers in PTEN's "
                "mice (its DS story menu)."},
]
not_held = [
    "Fast power at the DS, PTEN's signal: no genotype trend (smallest P %s)." % pq(min(s["hf"][k]["p"] for k in ("dose", "WT_Hom",
                                                                                                             "Het_Hom", "WT_Het"))),
    "DS amplitude, DS rate and fast power for a standard sink (PTEN's 'output per input'): no trend.",
    "Slow rhythms around the DS (1-4 and 4-12 Hz after over before): no trend (family P %s)." % pq(p["slow_family"][1]),
    "Multi-unit firing after the DS leans down with dose (rho %+.2f, P %s) but not spike by spike (mixed model P %s)."
    % (p["bands"][6][1], pq(p["bands"][6][2]), pq(p["mix_all"]["mua"].get("dose"))),
    "The ML battery did not tell genotypes apart beyond shuffled labels (round 2; not rerun for round 3).",
]
D = {"made": "2026-11-29", "stories": stories, "not_held": not_held,
     "run": "Round 3 (PTEN's borders, the 87 hand-sorted Hom IEDs out of the pool), drawn as the PTEN DS story menu was: a claim "
            "for a title, panels that say what they show, mouse-level brackets and spike-level tests (pooled, and a mixed model "
            "with the mouse as a random effect), a power analysis of the activity around each DS, and a statistical power "
            "analysis for the next batch. The full five-page menu: img/stories/KCNT1_DS_Story_Menu_112926.pdf (link above)."}
json.dump(D, open(old, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("wrote", old, len(stories), "stories")
