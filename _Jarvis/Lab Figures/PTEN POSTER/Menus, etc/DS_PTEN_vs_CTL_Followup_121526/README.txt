PTEN vs control dentate spikes: follow-up to the 12-14 battery menu (2026-12-15)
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
