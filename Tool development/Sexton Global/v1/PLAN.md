# Sexton Global v1: plan and rules

Started 2026-12-24 at the user's request: "a branch of this project called Sexton Global v1... which is basically the same idea but for the entire mouse brain. Pull all recordings with localized data available on the internet. Pull all literature for all brain regions/probe orientations available on the internet. Create a model that can localize/orient the probe where ever it is."

Same evening, the user added: "remember no downloading only streaming. No local heavy processing only on the VACC".

## What Sexton Global does

Given one recording from a probe shank anywhere in a mouse brain, Sexton Global says:

- which brain region each 40 µm stretch of the shank sits in, at four levels:
  - division (15 classes: outside the brain, the 12 Allen divisions, fiber tracts, ventricles);
  - IBL's Cosmos (12);
  - IBL's Beryl (308 summary structures);
  - isocortex layer (6);
- where the shank runs in the Allen Common Coordinate Framework:
  - the tip position;
  - the direction (angle from vertical and azimuth);
  - the stretch.

It is Sexton's idea (contact-level placement learned from public recordings whose anatomy someone else measured) carried from the hippocampus to the whole brain.

## Rules

The Sexton constitution (`Tool development/Sexton BroadBand/v3/SEXTON_CONSTITUTION.md`) governs this branch in full. The points that matter most here:

- **Mouse only, awake only.** (2.2, 2.3)
- **HARD RULE 2.6.** No mutant or manipulated recording reaches any part of training or selection. v3's exclusion lists apply as they stand (`public_exclusions.csv`, `EXCLUDED_MUTANTS.csv`). New sources are checked by the same reading of 2.7:
  - OpenScope 000253 (optogenetic silencing) and 001417/001416 (psilocybin) are out;
  - Allen windows are taken from 10 to 80% of each session, so the optotagging block at the end is never read.
- **Our lab recordings never train anything.** Reading one needs the user's go-ahead.
- **Labels carry tiers** (3.1): IBL aligned and resolved = B; IBL unresolved, Steinmetz and PFC map = C. Targets are smoothed along the shank by each source's label error.
- **The mouse is the unit of every split** (Article 4):
  - The frozen test set is about 5% of the mice of IBL, Allen Visual Behavior and Allen Visual Coding. It is chosen by a hash of the mouse id and written to `store/catalog/test_set.json` (with its hash) before any training.
  - Development uses 5-fold CV by mouse plus leave-one-family-out runs (IBL, Allen, UCL, PFC map).
- **Stream first** (5.1, and the user's 12-24 rule):
  - Public recordings are read by byte range inside VACC jobs.
  - Only per-bin features, labels and summaries are kept.
  - Literature is kept as metadata and abstracts; full texts are not stored.
- **Heavy work runs on the VACC.** The PC writes code, plans, reports and small metadata queries.
- **Quota.** VACC temp is 1,000 GB for the group. Read `mmlsquota` before each batch and stop writing above 900 GB. DEWEY is left alone.
- **v3/v4/v5 code is imported, never changed.**
- **Main session only.** No subagents or workflows unless the user explicitly asks (12.1; see the no-subagents memory).
- **Never claim near-100%.** Every number is quoted with its split, level and tolerance.

## Phases

| Phase | What | Where |
|---|---|---|
| P1 Census | every public mouse recording with localized channels; whole-probe plans per source | `census/`, `store/catalog/plan_*.jsonl` |
| P2 Features | stream LF and AP windows per shank, 63 features per 40 µm bin (sg/feats.py) | VACC array `slurm/feats_array.sh` |
| P3 Literature | Europe PMC harvest (68 region groups, 9 topic families), region signature sentences, orientation and dataset papers | `store/literature/`, `literature/` |
| P4 Region model | along-shank dilated CNN (sg/model.py, sg/train.py), 5-fold + leave-family-out | VACC GPU |
| P5 Trajectory | line search over the CCF (sg/traj.py), scored against each shank's histology line (sg/evaltraj.py) | VACC GPU |
| P6 Report | README results, STATUS, memory | PC |

## Features (sg/feats.py)

Every shank is put on one 40 µm grid. A feature of a bin depends on that bin and its neighbors only, never on how much of the shank was recorded. That is v5's lesson: features normalized over the window collapsed on short probes.

**LF band (59 features).** Three signals:

- raw, as recorded;
- local: the bin minus the mean of the bins 80 to 200 µm away;
- CSD: the second difference across ±80 µm.

For each signal: log power in 11 bands from 1 to 495 Hz (mains bins excluded), plus total power. Then:

- the aperiodic slope (30 to 95 Hz);
- the theta peak ratio;
- correlations with the bins 40, 80 and 160 µm above and below, in three bands;
- the theta correlation 400 µm away (phase reversal).

**AP band (4 features).** All are taken after a local median reference across ±160 µm:

- robust noise;
- threshold-crossing rate at -5 SD;
- 90th-percentile event amplitude;
- the 300-1,000 to 1,000-5,000 Hz power ratio.

**Missing bands** are NaN, then zero with a presence mask. They are never zeros that look like data.

## Yardsticks

**Region (per bin, held-out mice).**

- Accuracy is reported exact, within one bin (±40 µm) and within two bins (±80 µm).
- Balanced accuracy is reported over classes with at least 20 bins.
- Every number is given per family.

**Trajectory (per shank with a histology track).** The search covers both hemispheres; errors are taken against the closer of the line and its mirror.

- tip distance;
- angle error;
- mean distance of the bins from their true positions;
- the share of shanks within 500 µm and within 1 mm;
- the atlas labels along the predicted line, scored against the shank's labels.

**Label ceiling.** Atlas labels have their own registration error (about 75 µm for IBL's best, 125 µm for Allen). The trajectory summary also reports how often the shank's own least-squares line reproduces its labels (`div_acc_truthline`).

## Decisions taken by default (the user can change any)

- **G1.** The branch lives in `Tool development/Sexton Global/v1`, with VACC store `Jarvis_temp/sexton_global`.
- **G2.** Bins are 40 µm, the pitch of the Allen NWB LFP (every fourth Neuropixels channel). Finer sources are averaged into it.
- **G3.** Hemispheres are not distinguished: ephys cannot tell left from right.
- **G4.** The search is blind by default (uniform over lines up to 45° from vertical). A "hinted" mode with a target or craniotomy prior is a later option.
- **G5.** The literature is harvested from Europe PMC (PubMed + PMC + bioRxiv/medRxiv) on titles and abstracts. It is summarized automatically and curated where it is used.
