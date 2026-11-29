KCNT1 dentate spikes, 10 mice (2026-11-28)
The PTEN pipeline (Beyond Lock Steps/PIPELINE_PTEN.md) run end to end on every KCNT1 (Y796H) mouse whose Lock was done on
2026-11-27, except m310 s2 (left out at the user's request): 3 WT, 4 Het, 3 Hom. Two documents:

KCNT1_DS_Prelude_112826.pdf   THE PRELUDE (40 pages): what Root Canal, X-ray and the Extraction Room made for each mouse, and which
                              DS1 / DS2 classifier won in each recording, as recorded and with contact 43 treated as bad (page 7);
                              then every recording's own page in the PTEN quality-check layout: the Halo set, the Strict set, and
                              the Halo set with contact 43 treated as bad (each set opens with a page on how to read it)
KCNT1_DS_Menu_112826.pdf      THE MENU (15 pages): the contact 43 check; what separates WT, Het and Hom (the frozen battery and the
                              ML battery); DS2 specificity against the active-avoidance results; the hilus (SST and PV); the DS, BT
                              and IED ladder; Jeremy's eight questions; every mouse
pages/, prelude_pages/        each page as PDF and PNG; prelude_pages/recording_pages/ holds the recording pages as PNG
tables/                       every number behind the pages (below)
code/                         everything that made them (below)

Mice (one baseline recording each; the pooled Lock entry at its newest version, which is Lock's in all ten)
  WT   m1619 s1 (ac407abaa569, F, PV-Cre hom)   m526 s1 (22749a284641, F on the DS sheet, M in the AA records, PV-Cre het)
       m531 s1 (41ef63b03da9, F, SST-Cre het; 10 Lock events: in every count, out of every test)
  Het  m1609 s1 (aa1d581d5f7e, M, PV-Cre hom)   m576 s1 (ef5031882809, M, SST-Cre het)   m1606 s1 (eda040008abc, M, SST-Cre hom)
       m530 s1 (9a278b61c252, F, SST-Cre het)
  Hom  m1603 s2 (9a12a5c1afaa, F, SST-Cre hom)  m306 s1 (a1eb8aa0f5d1, F, no Cre)   m1604 s2 (8cc894d8c161, M, SST-Cre hom)
  All ten recordings use the same CSC-to-AD channel map as Cheetah2026-06-01_wheel_H3.cfg (a single line of 64 contacts,
  20 um apart), checked on every CSC header on netfiles. Cre crosses from the DS sheet (local copy of 2026-11-17) and SoftMouse.

What the documents find (details and every number on the pages)
  - Mutant mice make more BTs and more events outside the strict DS border, rising with gene dose; IED-class events come only
    from mutants; the DS gets narrower with gene dose. After each DS, multi-unit power between the blades rises in both WT mice
    and falls in 6 of the 7 mutants, and 30-60 Hz gamma there falls with gene dose. None of these depends on contact 43.
  - The hilus is a net current source at the peak of every DS, in every mouse and every event class. BTs and IED-class events
    carry their mouse's DS depth profile: the DS, BT, IED ladder holds and steepens with gene dose.
  - DS2 specificity (separation index, DS2's share, the DS2 sink's spread and spill) does not differ by genotype. Four mice have
    both a DS recording and active avoidance; in them better DS1-DS2 separation goes with more learning (rho -1.0 as recorded,
    P 0.083; -0.8 with contact 43 treated as bad, P 0.33), which four mice cannot tie to genotype.
  - Contact 43 (AD channel 116) reads 4 to 15% low in 9 of the 10 recordings. As recorded it sets the upper sink and the room's
    default band in every analyzed WT and Het recording and in no Hom; most laminar differences, and the ML battery's Het against
    Hom result (45 of 54 models), follow it. With contact 43 treated as bad the real labels reach the bar in 4 models, while a
    label shuffle that happened to sort the mice by where the band starts reached 50 of 54: the models learn the band's start.

What is in Jarvis now (all named "KCNT1 10 mice"; ids in code/k1_ids.json)
  Root Canal pools       34e475a1f176 (WT), de9c0c173b91 (all ten); PTEN's Optimized parameters
  DS borders (Snap)      e3dd4e2f2259 (5% grace), 1d38d19d9e00 (10%), drawn around the WT events
  Halo set               dc508a37b24a v3 (5% DS border + PTEN P-spike border 4e5ce690d4b1 v2 + halo 2 / 1.5)
  Strict set             5296fb36b6d1 v2 (10% DS border + the same P-spike border, no halo)
  Root Canal bundles     66a7dba2a23b (Halo), 5d176536eed7 (Strict)
  X-ray Many folders     xm-44fcfa16ac (Halo), xm-2db8feb0bc (Strict); reads made on the VACC, filed here
  Extraction Room        "Dentate Spike KCNT1" (953d3a5a81a7): v3 Halo, v4 Strict (v1 / v2 are the preliminary run's)
  Contact 43 is NOT marked bad in Jarvis. The contact 43 check ran in a private copy of Jarvis on the VACC (app3, never syncs;
  KBAD_CONTACTS=43 marks the contact bad in that process only): X-ray read again, a private room version 5, the battery
  (battery43), the menus (menus43). Nothing of it is in the shared records.

The ML battery (Extraction Room 2.0, run from code/ml/k_ml.py; state in code/ml/k_ml_state.json)
  Bundles (this laptop, %LOCALAPPDATA%/Jarvis/er2/amber): v1 Halo, v2 Strict (as recorded); v3-v5 v1 with the genotype labels
  shuffled; v6 the Halo set with contact 43 treated as bad (built in the private copy); v7-v9 v6 shuffled. Study "ds_kcnt1".
  Runs r001-r013 (this laptop's numbers): r001 Halo, r002 Strict, r003-r005 Halo shuffled, r006 contact 43, r007-r009 contact 43
  shuffled, r010 DS1 vs DS2, r011 DS1 minus DS2 per mouse, r012 one DS type at a time, r013 random twins. Targets: gene dose, WT
  vs Het, WT vs Hom, Het vs Hom, WT vs mutant, WT / Het / Hom; leave one mouse out (one mouse of each group for two groups).
  The WT targets of r011-r013 could not run (m526 is the only WT mouse with DS types once contact 43 is treated as bad).
  Every run finished (13:17); the documents were drawn again from the complete results. The leaderboards are written beside
  each run on this laptop and are NOT filed in Jarvis.
  Cluster folders: r001-r007 sit in /gpfs2/scratch/sakhava1/jarvis/er2/r001-r007, the folders the work PC's PTEN runs r001-r007
  had used (run ids are numbered per machine), so those PTEN scratch copies were overwritten; the PTEN results themselves are
  safe on netfiles (er2_store/runs) and on the work PC. Since 2026-11-28 every machine's runs go to er2/<machine>/rNNN
  (r008-r013 are in er2/home-5d6d/), and the driver keeps only answers that match its own run's tasks and mice.

Jarvis code changed for this (not committed; Jarvis needs a restart to use them)
  backend/er2/engine.py   KCNT1 targets (gene dose and the five genotype contrasts) for bundles with WT / Het / Hom groups
  backend/er2run.py       KCNT1 leaderboards filed under their own study (ds_kcnt1), never as PTEN versions; each machine's
                          runs in their own cluster folder (remote_dir)

Tables (tables/)
  per_mouse_values_and_tests.csv   every measure, every mouse, every test, as recorded and with contact 43 treated as bad (column
                                   "version"); m531 is listed but out of every test; DS2's share is blank for a mouse with no DS
                                   types. The "measure" column keeps Jarvis's own keys, where TZ (Twilight Zone) means BT.
  battery_top60_per_contrast_<main | filters | around>_<as_recorded | contact43_bad>.csv   the frozen battery's strongest measures
  root_canal_classes_per_mouse.csv   Root Canal's classes per mouse, Halo and Strict workflows
  ml_runs.csv                        every ML run and target: models at the bar, the best held-out score, the placement-only model
  ml_label_sets.csv                  every label set the ML battery ran, real and shuffled, against where the band starts

Code (code/)
  k1_rootcanal.py, kmice.json, k1_ids.json   the Root Canal, border, set, bank, folder and room steps inside Jarvis
  vacc/          the VACC side: staging, X-ray reads, room classifiers, battery, menus, prelude data and the contact 43 check
                 (c43_*.sbatch, vaccpatch.py), each as a Slurm script run in a copy of Jarvis
  battery/       the frozen battery (build_dataset.py, dsdata.py, harness.py, make_meta.py)
  prelude/       the prelude: kprelude_data.py (VACC), kqc.py (the recording pages, VACC), kprelude_pages.py (pages and merge)
  menus/         the menu: kcompute2.py (VACC), kload.py (tests again without m531), ktext_make.py (every sentence, from the
                 numbers), kpages2.py (pages and merge), ktables.py (tables/)
  ml/            k_ml.py (submits and follows the ML runs), kml_summary.py (kml.pkl for the menu)
  To draw again on this laptop: python code/ml/kml_summary.py; python code/menus/ktext_make.py; python code/menus/kpages2.py;
  python code/menus/ktables.py tables; python code/prelude/kprelude_pages.py
