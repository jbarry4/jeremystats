# Track "Anchored": physiological anchors, bounded label wiggle, proof on known answers

Requested by the user on 2026-12-14 (evening). Runs in round 2 next to the existing ablations, never instead
of them. Everything here obeys the HARD RULE (SEXTON_CONSTITUTION.md 2.6): WT, unmanipulated data only, the
exclusion list enforced in the loader, PTEN baselines never in training, tuning or calibration, the frozen test
set untouched. Update the status column as each step lands; details go in STATUS.md's log.

## Premise (user)

No label source is ground truth.
- Atlas-labelled sources (IBL, Allen VC/VBN, OpenScope, SHIELD, Steinmetz, PFC map) carry ~75-150 um 3D
  placement error. DV error slides the label sequence; AP/ML error and tilt change which layers a track crosses
  and how thick they look.
- Hand-labelled sources (000165 Aery Jones, 000638 Shuman; the Buzsaki databank is now excluded) carry per-lab
  border conventions and small per-probe slips of about 1-2 contacts.
- Physiological landmarks are the most consistent signal across labs, but each landmark-to-layer rule has a
  literature offset and spread.

## Current setup, checked against the code (2026-12-14)

- Atlas labels enter the fine layer loss contact by contact as soft targets (a Gaussian along depth, SD half the
  source's stated error) at tier weight 0.7 (1.0 for IBL "Absolute"), Steinmetz 0.4. No per-dataset offset in
  training; one shift per source only in scoring (fc_*). An optional per-probe latent shift
  (model.shift_layer_loss) exists since 12-14.
- Hand labels: soft targets with a small smear, weight 1.0 (Buzsaki 0.6): effectively exact.
- Landmarks: v2's landmark distances and the extra marker families are inputs, and a side-task head predicts
  each landmark's row (w_lm 0.1). Nothing ties a predicted layer border to a landmark.
- Subfield and region heads: labels as published, full weight.

## Steps

| # | Step | Output | Status |
|---|---|---|---|
| 0a | Literature anchor table | anchors_v3.csv (signal, detector, layer or border, offset and spread, species, probe, reference, state, mutant robustness, DOI) | first version 12-14 (17 anchors + 4 spacing rows; DOIs checked) |
| 0b | Measure each anchor on hand-labelled WT training mice per lab; compare with literature; flag disagreements | anchors_measured.csv + a note | first pass 12-14 (fine-pitch probes only: Shuman 7 mice, Aery Jones 6); DS1/DS2 disagree in both labs; Aery Jones conventions differ |
| 1a | Atlas candidate tracks per probe (AP/ML +-150 um in 50 um steps, DV +-160 um in 20 um steps, tilt +-5 deg, stretch 0.9-1.1; +-250 um for Steinmetz) | <store>/tracks/<source>/<unit>.npz | done 12-14: 2,437 probes, 21,168 candidates each, the 256 most plausible distinct sequences kept, published sequence always candidate 0 |
| 1b | Hand-label wiggle: per-probe DV shift +-2 contacts (tight prior); per-lab convention offset and width scale per border | model parameters | done 12-14: per-lab label warp per border type (upper x lower class, um; `--conv-labs`), offsets interpolated between borders so a layer can also widen; per-probe shift for tier A (`--shift-um A:20`, SD one contact at the 000638 pitch); in arms D and E; 23:20 fix: the table was held in um and Adam could move it only about 10 um per run, so it never moved; now in units of 100 um (unit test: a 40 um offset is learned exactly) |
| 1c | Loss: soft minimum over candidates or shifts plus a prior penalty toward the published labels | model.losses | candidate-track loss done 12-14 (`--cand-tracks`, unit test: a correct model pays 0.035 instead of 1.2 when the published labels are 3 rows off); per-probe shift loss exists (`--shift-um`) |
| 1d | Subfield and region heads keep labels as published | (already so) | done |
| 2a | Anchor loss: predicted border at the anchor's offset from the detected landmark, Gaussian with its spread, weighted by detection confidence; spacing terms | model.losses | done 12-14 (`sexton/anchors.py`, `--anchors`): soft class centroids and expected borders, Huber on error/spread, confidence weights, pyramidale-to-fissure spacing. Detectors added late 12-14 (`anchors.detect_extra`): A02 sharp-wave reversal (Shuman -22 um, robust SD 96: held out), A14/A15 unit-density peaks (no spike band in the hand-labelled sources; measured against atlas labels, held out); A13 tried and dropped (robust SD 128 um) |
| 2b | Lab consensus: per-lab offsets and log width scales average to zero; per-probe shifts zero-mean within a lab | model.losses | done 12-14: `model.convention_prior` (labs average to zero per border, SD 10 um; each offset SD 100 um); shifts zero-mean by their prior |
| 2c | Hold-out anchors per run (rotating); reduced-anchor mode with the mutant-robust anchors only | train.py flags | done 12-14: runs/<run>/anchors.json records in-loss vs held-out; DS1/DS2 always held out. Queued: trk_anc_hoRip_f0 (ripple anchors held out), trk_anc_hoTheta_f0 (theta/gamma held out), trk_anc_reduced_f0 (A01, A03, A04) |
| 3 | Pretraining on public WT only (logged list); anchor-based DV start for atlas probes; curriculum: hand labels + anchors, then atlas tracks, then per-probe shifts | train.py stages | done 12-14: `--stage2-at` (atlas probes join the layer loss through their candidates), `--stage3-at` (per-probe shifts), `--dv-guess` (candidate priors reweighted by the ripple and theta landmarks); public-only pretraining is r3c_pre_pub (running) |
| 4 | Optional per-source label heads (loss only; trunk lab-blind; heads average to identity) | model | |
| 5a | Fake-error tests (atlas-style perturbations; hand-label convention changes) with recovery numbers; stop if poor | tools/fake_error.py, tools/conv_check.py | **BOTH FAILED.** Atlas style (12-14 21:55): median DV error 63-71 um after correction against 44 um before; IBL improves, Allen VC flat, MAP and Steinmetz worse. Hand-label style (12-15 01:10, convention table fixed): learned pyramidale-border offsets 0.0 um against injected 21.5 / 64.5 um; the model's pyramidale sits on the faked band in training probes; the trunk can tell the labs apart, so it learns each lab's convention itself. Correction machinery stopped; user told |
| 5b | Hold-out-anchor distances (median, 90th percentile) per anchor and source | tools/anchor_check.py | done 12-14; arm B baseline (r1c, step 8-10k): ripple 40 um median, sharp-wave sink 60, theta 80, slow gamma 190-200, mid gamma 100-120, DS reversal 220-265, hilus 45-60 (90th percentiles 150-640 um) |
| 5c | Learned conventions (inter-lab disagreement), per-probe shifts, atlas offsets, sequence changes beyond a depth shift | report | tools ready 12-14: conventions.json per run (every 1,000 steps), conv_check.py, track_report.py (queued for r1c_both, C, D, E1: 7204443-46) |
| 6 | Ablations A, B, C, D, E, E-reduced on the development split and leave-one-source-out | runs | fold 0 done (v3/track_summary.md): within one lab every arm is 83-89% on fine-pitch probes (noise level about 5 points). Unseen lab: baseline 54.7% (000638) / 24.5% (000165); offsets 42.6 / 31.5; anchors full 40.0 / 33.9; anchors reduced 51.7 / -; offsets + anchors 48.7 / -. Anchors raise unseen-lab cell-layer detection (59.6 -> 72.8%; 28.1 -> 51.1%). C, E1, E2, E-reduced with candidate tracks stopped at steps 760-875 |
| 7 | Scoring: atlas sources against the best candidate track within stated error; hold-out-anchor distances; human-level bar | compare_runs.py, track_report.py, anchor_check.py | best-candidate scores in track_report.py (development probes only); anchor_check.py done |
| 8 | Guards (HARD RULE, bounded wiggles, anchors never judge their own run, test set untouched) | throughout | |
