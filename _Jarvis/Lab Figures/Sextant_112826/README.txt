Sextant on every PTEN mouse and every KCNT1 (non-urethane) H3 mouse -- 2026-11-28

Sextant_PTEN_112826.pdf    36 pages: cover table, then Controls / PTEN / PTEN DKO, then Miss
Sextant_KCNT1_112826.pdf   41 pages: cover table, 1 DS through Lock, 2 Miss, 3 the rest
  Both in the format of Sextant_probe_vs_DS1_DS2.pdf: left, the DS1/DS2 report's final optimized separation (PTEN pilot:
  round 11 quality check; KCNT1 10 mice: the Halo-set page), or, where the dentate spikes were never classified, what the
  recording shows down the shank; right, Seahorse's section at "The layers on each contact", shot from the real app in
  headless Chromium on the VACC (code/sx_shots.py, dock and theta raster hidden, UVM Dark); the numbers below.
  Made by code/sx_sbs.py.
sextant_summary.json       every recording: verdict, entry, depth, tilts, landmarks, DS source
Sextant_probe_vs_DS1_DS2.pdf   (earlier, 17 pilot mice; unchanged)

All computation ran on the VACC (/gpfs2/scratch/sakhava1/sextant_112826): one array task a recording
(code/sx.sbatch -> code/sx_task.py: copy the CSC files off netfiles, StrataScope scan, evidence, both methods,
the report; the copy is then deleted), then code/finish.sbatch (controls' normal stretch range, index, PDFs by
code/sx_pages.py). Placements are in app/web/seahorse/sextant/<gid>.json (Seahorse's Sextant menu now lists
KCNT1 too). The 17 pilot placements came out identical to the earlier ones (checked on m2, m8, m1, m3, m21).

Which recordings (code/cohort_local.json; how they were picked: code/sx_cohort.py, notes in code/cohort_notes.txt)
  PTEN   the feeder sheet's baseline recording of each mouse with a Jarvis mouse record: 12 CTL, 13 PTEN, 6 DKO.
         m6 out (standing rule). m27, m32, m54 have recordings but no mouse record / genotype: not run.
  KCNT1  project KCNT1 (not KCNT1 Urethane). H3 vs H10 from the lab's KCNT1 sheet ("KCNT1 Active 2.0",
         H3/H10 columns with their session lists and dates; code/sx_kjoin.py), Jarvis's own probe field where set.
         One recording a mouse: the Lock recording when there is one (11: the 10-mouse DS run + m310 s2), else the
         longest H3 recording of at least 400 s. m1616: both H3 columns share the date, side unknown.
         The recording's own Cheetah config (status/*.json cfg_lines) names an H3 config in most; m521 and m523 ran
         under "wheel_test.cfg" (the sheet says H3).
Dentate events: the PTEN pilot's Root Canal Halo run (6fa7fef7b7a3 v5), the KCNT1 10-mouse Halo run (dc508a37b24a v3),
  else the recording's committed Lock set (m310 s2, m41, m44, m53, m56; read as DS, no classes), else none.
Groups: PTEN and DKO placed with the dentate free to stretch; CTL with one size (and the normal range from the 12 CTL);
  KCNT1 WT/Het/Hom with one size.

Miss: no hippocampal layer found in the recording (no CA1 cell layer, sharp wave, fissure or DS sink), or fewer than
  two layers at all (nothing to fit), or the best probe has fewer than 6 contacts in the hippocampus.
  PTEN: m47.  KCNT1: m414, m448, m521, m523, m577 (fissure only), m461 (2 contacts in the hippocampus).
"PLACED, ONE LAYER": only one hippocampal layer found (the fissure) -- a placement, but a weak one: PTEN m10, m11, m48.
