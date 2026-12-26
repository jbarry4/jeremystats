"""FOLLOW-UP MENU (12-15): tables, code copy, README; then the pages merged into one PDF.

  python fu4_package.py                       (tables, code, README)
  miniconda python fu4_package.py merge       (the one-file PDF; needs fitz)
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(os.path.dirname(HERE), "data")
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\DS_PTEN_vs_CTL_Followup_121526"
NAME = "DS_PTEN_vs_CTL_Followup_121526.pdf"
PAGES = ["01_menu", "02_sink_compass", "03_spread", "04_io_compass", "05_whole", "06_ds3_what", "07_ds3_hold",
         "08_rule_methods"]

if len(sys.argv) > 1 and sys.argv[1] == "merge":
    import fitz
    doc = fitz.open()
    for p in PAGES:
        doc.insert_pdf(fitz.open(os.path.join(OUT, "pages", p + ".pdf")))
    doc.save(os.path.join(OUT, NAME))
    print("merged", len(PAGES), "pages ->", NAME)
    sys.exit(0)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, HERE)
import bat_fig as F  # noqa: E402

CTL = ["m26", "m61", "m60", "m59", "m22", "m21", "m2"]
PTEN = ["m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"]
LABS = CTL + PTEN
CJ = json.load(open(os.path.join(D, "fu_compass.json")))
DJ = json.load(open(os.path.join(D, "fu_ds3.json")))
E4 = np.load(os.path.join(D, "pipe_ev4_ks_m26+m61_s30.npz"))
EV = pd.read_pickle(os.path.join(D, "bat_events.pkl"))
TAB, CODE = os.path.join(OUT, "tables"), os.path.join(OUT, "code")
os.makedirs(TAB, exist_ok=True)
os.makedirs(CODE, exist_ok=True)

rows = []
for l in LABS:
    s, io, w = CJ["sink"], CJ["io"], CJ["whole"]
    rows.append(dict(
        mouse=l, group="control" if l in CTL else "PTEN", IED_status=F.subgroup(l), knockout_pct=F.ko(l),
        ds2_only_at_step3=l in CJ["ds2_only"],
        sink_balance_x=s["dev"][l]["center"][0], sink_size_y=s["dev"][l]["center"][1], sink_direction=s["dev"][l]["word"],
        sink_deviation=s["dev"][l]["dist"], sink_single_case_P=s["dev"][l]["p"],
        pct_DSs_outside_control_zone=100 * s["zone"][l]["outside"],
        io_sink_size_log2=io["dev"][l]["center"][0], io_fast_power_dB=io["dev"][l]["center"][1],
        io_fast_power_beyond_sink_dB=io["gain"][l], io_deviation=io["dev"][l]["dist"], io_single_case_P=io["dev"][l]["p"],
        all3_deviation=w["dist"][l], all3_single_case_P=w["single_p"][l], z_balance=w["z"][l]["balance"],
        z_size=w["z"][l]["size"], z_fast_power=w["z"][l]["fast"]))
pd.DataFrame(rows).to_csv(os.path.join(TAB, "deviation_per_mouse.csv"), index=False)

rows = []
for l in LABS:
    o = DJ[l]
    r = dict(mouse=l, group="control" if l in CTL else "PTEN", n_DSs=o["n"], step3_DS1=o["n1"],
             ds2_only=l in CJ["ds2_only"])
    for f, a, b in zip(DJ["fences"], o["fences_both"], o["fences_sinks"]):
        r["DS3_certainty_%g" % (100 * (1 - f))] = a
        r["DS3_sinks_alone_certainty_%g" % (100 * (1 - f))] = b
    for k, v in o["variants"].items():
        r["DS3_variant: " + k] = v["ds3"]
    r["boot_DS3_per_refit_mean"] = float(np.mean(o["boot_ds3"]))
    r["boot_share_of_refits_with_a_DS3"] = float(np.mean(np.array(o["boot_ds3"]) > 0))
    r["pct_sinks_cells_disagree_confident"] = 100 * o["conflict_confident"]
    r["pct_sinks_cells_disagree_any"] = 100 * o["conflict_any"]
    rows.append(r)
pd.DataFrame(rows).to_csv(os.path.join(TAB, "ds3_per_mouse.csv"), index=False)

rows = []
for l in LABS:
    t = EV[EV.lab == l].t.to_numpy()
    for e in DJ[l]["ds3_events"]:
        pC, pU = float(E4["pC|" + l][e]), float(E4["pU|" + l][e])
        rows.append(dict(mouse=l, event=e, time_s=float(t[e]), P_DS1_both=float(E4["pB|" + l][e]), P_DS1_sinks=pC,
                         P_DS1_cells=pU, refits_keeping_type=float(E4["sB|" + l][e]),
                         kind="conflict" if (pC >= 0.5) != (pU >= 0.5) else "blend",
                         set_aside_by_DS1_rule=l in CJ["ds2_only"]))
pd.DataFrame(rows).to_csv(os.path.join(TAB, "ds3_events.csv"), index=False)
print("tables written")

for f in ["fu1_ds3.py", "fu2_compass.py", "fu3_pages.py", "fu4_package.py", "bat_fig.py", "bat_stats.py",
          "ev4_cells_pick.py", "pipe2_figures.py", "pipe7_final_report.py"]:
    shutil.copy2(os.path.join(HERE, f), CODE)

readme = """PTEN vs control dentate spikes: follow-up to the 12-14 battery menu (2026-12-15)
Your answers on the 12-14 menu (DS_PTEN_vs_CTL_Menu_121426) and what each became. Same data and rules: the pipeline's
step-3 types, depth only on each recording's own axis, no cell-layer guess, exploratory (generous P, no correction).
New rule throughout: a mouse with 4 or fewer DS1s is DS2 only. Pages 2-5 (the compasses) use DS2s only (12-16).

DS_PTEN_vs_CTL_Followup_121526.pdf   the eight pages in one file

pages/  each page as PDF (vector) and PNG (300 dpi)
  01_menu            what was asked, what was done, how each came out
  02_sink_compass    Stories 1 + 2 as one deviation: each mouse's typical DS against the control pattern of both sinks
  03_spread          the spread behind each needle: every DS, the control DS zone, the directions DSs leave it by
  04_io_compass      Story 3 the same way: fast power against the sink it rides on
  05_whole           balance, size and fast power together: one distance per mouse (the petals)
  06_ds3_what        DS3 from above: every mouse's DS cloud on its own ruler, and the nine DS3s drawn one by one
  07_ds3_hold        does the DS3 story hold: certainty fences, 200 refits, 8 variants of step 3, sinks vs cells
  08_rule_methods    the DS1 rule in the final reports, Story 4 kept, methods, files

tables/
  deviation_per_mouse.csv   both compasses and the three-axis distance, per mouse, with single-case P
  ds3_per_mouse.csv         DS3s at each certainty fence, sinks alone, under each step-3 variant, per refit;
                            sinks-vs-cells disagreement
  ds3_events.csv            the nine DS3s: time, step 3's three posteriors, refit stability, blend or conflict

code/   fu1_ds3.py (step 3 rebuilt and refitted; reproduces every posterior exactly), fu2_compass.py (the deviations),
        fu3_pages.py (pages), fu4_package.py (this), bat_fig.py and bat_stats.py (house style, tests),
        ev4_cells_pick.py (step 3, which fu1 runs), pipe2_figures.py and pipe7_final_report.py (the final reports, now
        with the DS1 rule). Working copies in Tool development/ICA/DS Signatures/code; data in ../data (fu_ds3.json/.npz,
        fu_compass.json/.pkl).

Final reports updated for the DS1 rule (Tool development/ICA/DS Signatures/out): Final_Report_DS1_DS2.pdf,
Final_Report_DS1_DS2_PTEN.pdf, Final_DS1_DS2.pdf/.png, Final_DS1_DS2_PTEN.pdf/.png, Pipeline_Stages.pdf. DS2 only in
them: m22, m21, m2, m8, m13, m3, m5, m34.
"""
open(os.path.join(OUT, "README.txt"), "w", encoding="utf-8").write(readme)
print("README and code copied")
