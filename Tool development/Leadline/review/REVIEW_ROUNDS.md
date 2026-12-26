# Leadline: five rounds of review and response

2026-12-25. One reviewer, played meticulous but measured, read the pipeline (Sexton Global v2 as Leadline Brain,
Sexton v5 pspl as Leadline Hippocampus, the `leadline` package) as if it were submitted for publication. Each round
lists the reviewer's points, marked **fatal** (the paper cannot go out with it), **major** or **minor**, then what
was done, the evidence and what is still open. Numbers come from the result files named; none were typed by hand.

Result files: `E:\Sexton Data\Leadline\paper\` (stats, leak, gbm, emulate, coverage, plans), the VACC folder
`Jarvis_temp/sexton_global/paper/`, `Leadline/review/results/regression.json`,
`Sexton Global/v2/lab/results/lab_compare_*.json`.

---

## Round 1: is the evaluation honest?

**Reviewer.**

1. **Fatal.** Folds 1 to 4 were scored many times while the model was developed. They are development
   cross-validation, not a test. The headline cannot be a development number presented as generalization.
2. **Fatal.** Nothing shows that the same mouse, session or recording never sits on both sides of a split. Public
   sets reuse sessions across releases.
3. **Major.** Some shanks were dropped from both training and test. Which, and why?
4. **Major.** No baselines. How much of the accuracy is the atlas plus a plan, and how much a simpler model would
   get on the same features?
5. **Major.** Intervals must resample mice, not bins: bins of one shank are not independent.
6. **Major.** The laboratory check uses DS sinks, not histology. Say so plainly.

**Response.**

1. The honest numbers are the whole-laboratory hold-outs, reported beside folds 1 to 4 everywhere (Table 2,
   Fig. 3a): each IBL laboratory held out 71.0% (69.3-72.6), the UCL laboratory 83.4% (79.4-87.8), against 80.7%
   (79.4-81.9) in folds 1 to 4. The sealed test set (12 mice, 97 shanks, hash 2d5b29b417638fcd) has never been
   scored; the paper fixes its analysis in advance and asks for the go-ahead to read it once.
2. Leakage audit (`sg.paper leak`, `leak.json`): 3,522 shanks; 0 shanks without a mouse id, 0 sessions with
   several mouse ids, 0 sessions split across folds or the test line, 0 identical recordings under different
   mice or across the test line. Extended Data Fig. 1a.
3. The test list was frozen over the IBL and the two Allen Visual sets. 87 shanks from 7 mice in sets added later
   (OpenScope 41, SHIELD 42, PFC map 4) fall on the test side of the same hash rule; they were left out of
   development and never scored. Listed in `review/limbo_shanks.json` (no readings), disclosed in Methods, and to
   be read with the test set.
4. Baselines (`gbm.json`, folds 1 to 4): plan only 61.5%; gradient-boosted trees on the same 76 features 72.0%
   (one bin) and 74.3% (two bins of context each side); the network 78.8%; fused 80.7%. Mean recall over the 12
   divisions: trees 44-45%, network 67.3%, fused 77.0%. Extended Data Fig. 1b.
5. Every interval is a 2,000-draw bootstrap over mice (`stats.json`), with per-mouse medians and IQRs.
6. Said plainly in Results and Discussion: the laboratory check is physiological concordance, not histology.

**Open:** reading the sealed test set needs the user's go-ahead.

---

## Round 2: does the package compute what the paper reports?

**Reviewer.**

1. **Fatal.** The package's division column was the network's own call (74% logit-adjusted, 79% raw). The paper's
   headline is the fused, calibrated call (80.7%). A user would get a different method from the one evaluated.
2. **Major.** Are the probabilities calibrated? A researcher will threshold on them.
3. **Major.** The plan in the evaluation is simulated. How does the answer depend on its quality?
4. **Major.** Beryl-level regions are reported as if they were as good as divisions.
5. **Minor.** Where are the errors? Near boundaries, or random?
6. **Major (found in the second pass).** The package can never compute the unit-landmark features (they need a
   spike sort). The evaluation had them wherever the public data carried a sort.

**Response.**

1. Fixed. The package now ports the fused readout (`leadline/brain/readout.py`: `locate`, `_atlas_posterior`,
   `fuse_settings`), keeps the network's call beside it (`division_network`), and the model bundle 1.0.1 carries
   the training prior over divisions and the fold-0 settings and temperatures (`sg/export_bundle.py`; it now also
   records the sealed-test hash, which 1.0.0 left empty). The package was re-read on the 77 lab recordings with
   bundle 1.0.1 (`review/compare_regression.py`, Extended Data Fig. 1c). Against the research reading, the
   networks' own calls are identical on every bin of the 67 recordings without runs of bad contacts (largest
   probability difference 0.0002); on the 10 with runs of bad contacts they agree on a mean 90.0% of bins, because
   the package now keeps those gaps as missing rows (round 3). The fused call differs from the network's own call
   on a mean 16.6% of bins. On the DS check, the fused call puts the dentate gyrus at both sinks in 49 of 61
   recordings, against 45 for the network alone (`lab_compare_leadline.json`); on the 16 recordings without DSs
   it calls dentate somewhere on 8 (network alone 6).
   After L3s was adopted (round 3), bundle 1.1.0 was exported and everything above re-run against a research
   reading with the same networks (`labread/L3s`): network calls identical on every bin of the 67 recordings without
   gaps (largest probability difference 0.0003), a mean 96.7% on the 10 with gaps (minimum 86.7%; L3s was trained
   with such gaps, so the two treatments now differ less), hippocampal layers identical on all 77; the fused call
   differs from the network's on a mean 13.3% of bins. DS check (`lab_compare_leadline_L3s.json`): the fused call
   puts the dentate gyrus at both sinks in 48 of 61, the network alone (`lab_compare_L3s_pspl.json`) in 47, the
   atlas along the planned track in 54; dentate somewhere on 6 of the 16 recordings without DSs.
2. Calibration (`stats.json`): expected calibration error 0.121 raw, 0.017 after one temperature (T = 2) fitted
   on fold 0 (planned); 0.074 to 0.022 without a plan (T = 1.25). Fig. 3d. Released L3s (`stats_L3s.json`, same
   fold-0 temperatures): 0.120 to 0.025 with a plan, 0.067 to 0.017 without.
3. Plan variants (tip moved 0, 250, 500 and 1,000 um with tilts of 0, 2.5, 5 and 5 degrees, and 500 um at 10
   degrees) were run for folds 1 to 4 (`plans.json`, Fig. 4c,d). Fused accuracy: 80.9, 80.9, 80.7, 79.6 and
   80.4%; the plan alone: 79.3, 71.6, 61.5, 44.9 and 60.3%. The search's tip error: median 232, 260, 330, 542 and
   359 um. So the fused labels barely depend on the plan, but the search only improves the track once the plan is
   more than about 250 um off; from a perfect plan it drifts 232 um. The package now says so in its report for
   planned reads (keep a verified track, use the labels along it), and Results state it. Methods state that public
   plans are simulated. Re-run with the released L3s (`plans_L3s.json`): fused 81.0, 81.0, 80.7, 79.6 and 80.5%;
   search tip error 229, 259, 329, 543 and 359 um; the plan alone is unchanged.
4. Regions are now a ranked suggestion inside the called division; the division is the answer. The Beryl level
   is 57.8% fused for L3s (57.7% along the track; median recall 45% over 119 regions), stated in Results.
5. Errors (`stats.json`): of 43,190 wrong bins, 16% lie within 40 um of a bin of the called division on the true
   track, 29% within 80, 38% within 120, 48% within 200; 26% name a division the shank never enters. Fig. 3e.
6. Measured (`emulate_L3_v3.json`): without unit landmarks the network goes from 78.8% to 77.8%; without the spike
   band as well, 75.6%. The network was trained with 25% of views missing unit landmarks, so it expects this.
   Fig. 4b.

---

## Round 3: does it work on the probes people actually use?

**Reviewer.**

1. **Fatal.** The paper claims "major probe types". The training data are Neuropixels shanks of about 3.8 mm at
   20 um. Sparse probes were read with the empty rows dropped, so the network saw contacts 100 um apart as if they
   were 40 um apart.
2. **Fatal.** Short probes. A 64-contact H3 covers 1.26 mm; a NeuroNexus A1x16 0.75 mm.
3. **Major.** The hippocampus model collapsed on short spans in its earlier version. Is that fixed, and was the
   fix chosen on the laboratory recordings that revealed it?
4. **Major.** Hippocampus windows were cut around the labeled hippocampus: the held-out numbers leak label
   position.
5. **Major.** Without a plan the track search confuses dorsal with ventral and the two hemispheres.
6. **Minor.** Awake mice only; say so.

**Response.**

1. Fixed in two steps (`emulate_L3_v2.json`, `emulate_L3s.json`, Fig. 4a). (a) The package keeps the gaps between
   contacts as missing rows, so the network keeps the true spacing (`readout.featurize`): 100 um spacing went from
   53.2% to 70.8%. (b) A retrained network, L3s (`sg.train --thin 0.3 --edgemask 1`; shared masking rules in
   `sg/spanmask.py`, checked against a brute-force version), trained with views thinned to 50, 75 or 100 um and
   with features a cut view cannot compute marked missing: 100 um spacing 78.4%, full shanks 79.0% (78.8% before).
2. Spans: 0.64 mm went from 62.5% to 70.7% with L3s, 1.28 mm from 72.7% to 75.9%, 2.56 mm from 77.9% to 78.6%.
   The worst realistic case, LF band only on a 0.64 mm span, went from 49.5% to 64.5%, and LF only at 100 um
   spacing from 60.6% to 74.6% (`emulate_L3*_v[23].json`). These are network calls without the track search.
3. Leadline Hippocampus is v5 pspl, trained on features computed from short spans. On public probes cut to 0.64
   mm, layers within one contact went from 65.8 / 35.9 / 60.9% to 76.7 / 61.2 / 74.7% (known laboratories / IBL
   held out / Allen held out), at less than a point on whole windows. The failure was first suspected on the lab
   recordings, reproduced on public data (`h3true5`), and the variant chosen by a rule written before results on
   public data only. The paper says this in those words.
4. Quantified and stated: moving the windows 400 um changes about 5 points, so held-out hippocampus numbers are 2
   to 5 points optimistic for other placements.
5. Without a plan: fused 76.3% (folds 1 to 4) and 60.1% (IBL laboratories); median tip error 698 um, 32% beyond 1
   mm; errors are taken against the closer of the track and its mirror image. The paper recommends a plan and
   the package warns when none is given.
6. Stated in the abstract, Methods and Discussion.

**Decision rule for L3s, fixed before its fused results:** L3s replaces L3 as the released network if it is not
worse on full shanks (fused accuracy, folds 1 to 4, the IBL laboratories and UCL, within the bootstrap noise) and
better on short or sparse views.

**Outcome (`stats_L3s.json`): L3s adopted.** Fused with a plan, L3 against L3s: held-out mice 80.7% (79.4-81.9)
against 80.7% (79.4-81.9); IBL laboratories 71.0% (69.3-72.6) against 71.3% (69.7-72.9); UCL 83.4% (79.4-87.8)
against 82.8% (78.4-87.0). Without a plan: 76.3% against 76.3% (folds 1 to 4) and 60.1% against 60.5% (IBL
laboratories). Every difference is well inside the intervals, and short and sparse views gain 4 to 15 points
(above). Five final L3s networks were trained on every development mouse (`store/runs/L3s/final_s0-4`) and
exported as bundle 1.1.0, which the package regression and the lab check were re-run on.

---

## Round 4: is it software a laboratory can use?

**Reviewer.**

1. **Fatal.** "Handles different file types" needs tests on each reader, not a list.
2. **Major.** Probe layouts and plans come in many forms; each needs a test of its conversion.
3. **Major.** Is the package the same computation as the research code?
4. **Major.** The neo and SpikeInterface paths are advertised but cannot have been tested without those packages.
5. **Major.** Clusters: no internet on compute nodes, no GUI, job arrays.
6. **Minor.** Model distribution: pickles are a security risk; checksums; license.
7. **Minor.** Bad contacts are common; who finds them?

**Response.**

1. `tests/test_leadline.py`, 24 tests, pass on Windows (Python 3.14) and on the VACC (Linux): SpikeGLX (scale, imro
   layout, folder, .meta probe), Open Ephys binary (nested Record Node folder, LF and AP, settings.xml) and legacy,
   Neuralynx folder, NWB, .npy with a sidecar, raw .dat (and the refusal when no scale is given). The tests found
   four real bugs, all fixed: nested Open Ephys folders not detected; the report failing without a spike band;
   unclosed files in five readers; a notch test that was too strict for a 1 s signal.
2. Catalog wiring and custom channel order, probeinterface JSON, Kilosort chanMap.mat, CSV; plans as tip DV, tilts
   with hemisphere, depth from the brain surface, no depth, CCF entry and tip, and a CSV of plans.
3. Regression on the 77 lab recordings, package against research code (`review/regress_lab.py`,
   `compare_regression.py`, `regression.json`): Brain identical where no gaps (67 of 67), differences only where
   gaps are now kept (10); Hippocampus identical on every contact, placement and window of all 77. A reading took
   a median 36 s (20 to 159 s) on 8 VACC cores, both models included.
4. Stated as untested in Table 1 and Methods ("neo and SpikeInterface paths: not yet").
5. `leadline batch <csv> --index $SLURM_ARRAY_TASK_ID` with `hpc/leadline_array.sh`; Apptainer and Docker
   recipes; `LEADLINE_MODELS` for an unpacked bundle; the GUI is optional.
6. The bundle is plain arrays (`.npz`, `allow_pickle=False`) and JSON with a SHA-256 manifest. The license is the
   user's choice (open question below). Release 1.1.0 was checked the way a user would meet it
   (`make_release.sh`, `check_release.sh` on the VACC): the wheel installed into a fresh environment reports 1.1.0;
   `leadline models --fetch` with the archive's SHA-256 installed and verified all 59 files; a wrong checksum was
   refused and nothing was unpacked. Files and checksums: `E:\Sexton Data\Leadline\release_1.1.0`.
7. `dsp.find_bad` flags flat and noisy contacts (tested); a user list overrides it.

---

## Round 5: is the manuscript ready?

**Reviewer.**

1. **Major.** Venue. The contribution is a method and a tool; the evidence is strong but not a new biological
   finding.
2. **Major.** Claims must carry their split, level and tolerance every time.
3. **Minor.** Physiological landmarks are a negative result; report it as one.
4. **Major.** Related work is thin: histology alignment tools, IBL's ephys atlas, region decoding from activity,
   probeinterface, SpikeInterface, Pinpoint.
5. **Major.** Reporting: data and code availability, ethics for the lab recordings, a model card, the test-set
   pre-registration.
6. **Major.** The lab recordings include mutant mice; any genotype comparison would be a different paper.

**Response.**

1. Target Nature Methods (Article). The draft follows its structure: abstract, main text with figure-led
   Results, Discussion, Methods, data and code availability, Extended Data.
2. Every number in the draft is filled from the result files by `paper/code/paper_numbers.py`, with its split,
   level and interval; a missing result prints as PENDING.
3. Reported as such: landmarks move accuracy by about 0.3 points (v1 79.8, L0 80.4, L3 80.7), within noise.
4. Added, with every citation written from memory marked [verify] for checking before submission.
5. Placeholders for authors, IACUC protocol, repository and license; the test-set analysis is fixed in Methods.
   A model card goes into the repository with the bundle.
6. No genotype analysis, no genotype in any figure or table; wild-type and mutant littermates are pooled and the
   draft says so.

**Second pass on the manuscript (after L3s was adopted).**

1. Numbers that had been typed into the text (the per-division recall range, the network-alone baseline) now come
   from the released network's result files; the GBM baseline is network-independent.
2. Two scripts scored "plan only" differently (61.5% when plan bins outside the atlas volume are skipped, 60.9% when
   they count as wrong). Methods now say which is reported and give the other.
3. The plan-quality variants and the lab check were re-run with L3s so that every Results number is for the
   released network; L3 numbers appear only where the text compares the two.

---

## Still open (needs a decision)

- Reading the sealed test set (12 mice, 97 shanks) and the 87 excluded shanks, once, with the released models.
- The license for the code and the model bundle.
- Authors, affiliations, IACUC protocol number and the repository address.
