"""PTEN vs control DS battery menu (12-14): tables, code copy and README into the Lab Figures folder.

  python bm_package.py
"""
import os
import shutil

import numpy as np
import pandas as pd

import bm_common as B
from bm_common import F, CTL, PTEN, LABS

TAB = os.path.join(B.OUT, "tables")
CODE = os.path.join(B.OUT, "code")
os.makedirs(TAB, exist_ok=True)
os.makedirs(CODE, exist_ok=True)

per = B.PER.copy()
per.insert(0, "group", ["control" if l in CTL else "PTEN" for l in per.index])
per.insert(1, "IED_status", [F.subgroup(l) for l in per.index])
per.insert(2, "knockout_pct", [F.ko(l) for l in per.index])
per = per[[c for c in per.columns if not c.endswith("_pct") or c == "knockout_pct"]]
per.to_csv(os.path.join(TAB, "battery_per_mouse.csv"))
res = B.RES.reset_index()
res = res[~res.measure.str.endswith("_pct")]
res.to_csv(os.path.join(TAB, "battery_results.csv"), index=False)
pc = [c for c in res.columns if c.endswith("_p") and not c.startswith("best")]
hit = res[(res[pc].min(axis=1) < 0.05) | (res.single_n > 0)].copy()
hit["smallest_P"] = hit[pc].min(axis=1)
hit.sort_values("smallest_P").to_csv(os.path.join(TAB, "battery_P_below_0.05.csv"), index=False)
res[["measure", "family", "words", "unit", "scale"]].to_csv(os.path.join(TAB, "battery_measures_glossary.csv"),
                                                              index=False)
ev = B.EV.copy()
ev.to_csv(os.path.join(TAB, "every_DS_step3_measures.csv.gz"), index=False, compression="gzip")
print("tables:", len(per.columns), "measures per mouse;", len(res), "results;", len(hit), "with a P < 0.05 lens;",
      len(ev), "DSs")

here = os.path.dirname(os.path.abspath(__file__))
for f in ["bat0_events.py", "bat1_battery.py", "bat_stats.py", "bat_fig.py", "bm_common.py", "bm_pages_a.py",
          "bm_pages_b.py", "bm_pages_c.py", "bm_package.py", "ks11_vacc_fetch.py", "kscommon.py"]:
    shutil.copy2(os.path.join(here, f), CODE)
vk = r"C:\Users\Z390\AppData\Local\Temp\claude\4f94f33fe0a28c30\330367c7-c7cd-407c-856b-b43eaf6d7611\scratchpad\vacc_ks"
for f in ("convert_ncs.py", "run_ks.py", "ks_ctl.sbatch"):
    if os.path.exists(os.path.join(vk, f)):
        shutil.copy2(os.path.join(vk, f), os.path.join(CODE, "vacc_" + f))

readme = """PTEN vs control dentate spikes: the step-4 deep dive (2026-12-14)
A battery of every DS measure we could take without guessing a cell layer or assuming a fixed geometry, run on the final
pipeline's step-3 types (DS1 / DS2 / DS3; no garbage step), with three lenses on every measure, and the ten stories it
supports, in the story menus' format. Exploratory: one number per mouse, generous tests, no correction.

DS_PTEN_vs_CTL_Menu_121426.pdf   the fourteen pages in one file

pages/  each page as PDF (vector) and PNG (300 dpi)
  01_menu                       the rule, the lenses, the narrative, the menu of ten stories
  02_primer                     the recording's own depth axis, the 16 mice, the three lenses
  03_story1_lower_blade         PLACE: the DS's current tips to the lower blade in every high-knockout mouse
  04_story2_sink_size           SIZE (Figure 6A, every lens): bigger sinks in some mice, smaller in others, each on one blade
  05_story3_fast_power          FAST POWER (Figure 6B, every lens): 8 of 9 PTEN mice outside the controls, in two directions
  06_story4_cells_recruited     CELLS: DS2s recruit a larger share of the dentate's units
  07_story5_ds1_cells           CELLS: DS1s stop being quiet in m7, m3, m1; DS1 bursts rise with knockout
  08_story6_blade_timing        TIMING: for DS1 the two blades fall out of step
  09_story7_uniformity          UNIFORMITY: IED+ mice's lower-blade DSs become stereotyped
  10_story8_fingerprints        THE WHOLE PICTURE: every mouse its own way; what the either-direction lens adds
  11_story9_failing_dss         STEP 4: the DSs a control template rejects are the knockout's signature, not junk
  12_story10_ds1_ds2_order      DS1 AND DS2: the order breaks in m13 (flipped) and m3 (coincide on the lower blade)
  13_the_adjustment             what dividing depths by each recording's own sink-to-sink span did
  14_methods_files_next         methods, files, what each story needs next

tables/
  battery_per_mouse.csv               every measure (one number per mouse), with group, IED status, knockout %
  battery_results.csv                 every lens on every measure: group contrasts (P and effect), either direction,
                                      single-case P and t per PTEN mouse (ch_<mouse>, t_<mouse>)
  battery_P_below_0.05.csv            the measures with any lens below 0.05, smallest first
  battery_measures_glossary.csv       what each measure is, in words, with its unit and scale
  every_DS_step3_measures.csv.gz      every DS (4,525) with its step-3 type and every per-DS number

code/   bat0_events.py (per DS), bat1_battery.py (per mouse, every lens), bm_*.py (pages), bm_package.py (this),
        ks11_vacc_fetch.py and vacc_* (the three new Kilosort sorts). The working copies are in
        Tool development/ICA/DS Signatures/code; data in ../data (bat_events.pkl, bat_psth.npz, bat_permouse.csv,
        bat_results.csv, bat_ucos.npz).

How things were done
  Mice      7 controls (m26 m61 m60 m59 m22 m21 m2) and 9 PTEN (IED-: m8 m33 m1 m7; IED+: m13 m28 m3 m5 m34). m6 is out
            (an injected wild type whose injection missed). One baseline session each; the poster's Halo DS events.
  Types     the final pipeline's step 3 (data/pipe.npz both|): time order, drift correction, ICA + Kilosort. The step-3
            labels are identical with and without m6 in the run.
  Depth     only ever on the recording's own axis: u = 0 at its upper-blade DS sink, 1 at its lower (from the mean of
            its DSs); upper blade u < 0.5, lower u >= 0.5, inside u -0.6..1.6. No layer labels, no cell-layer guess, no
            micrometers across mice (page 13 shows what that adjustment did).
  Sizes     CSD x 2.5 (true uA/mm2 for the 20 um H3), and on one common scale where mice are compared (control
            average deepest sink = 1).
  Cells     raw threshold crossings for all 16; Kilosort 4.0.37 units for all 16 (m61, m60, m59 sorted on the VACC
            with the lab's Config B settings; m26 resorted the same way matched 95% of the lab's spikes within 0.5 ms).
  Lenses    group (generous: smallest P of the applicable tests); either direction (|robust z| against the controls,
            PTEN more spread only); single case (Crawford & Howell 1998, each PTEN mouse against the 7 controls).
"""
open(os.path.join(B.OUT, "README.txt"), "w", encoding="utf-8").write(readme)
print("README and code copied")
