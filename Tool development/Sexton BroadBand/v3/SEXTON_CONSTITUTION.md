# Sexton Development Constitution

Version 1.0, written 2026-12-14. It governs Sexton v3 (the transformer program) and every Sexton build after it.

Read it at the start of every Sexton work session, together with `STATUS.md`. When a step conflicts with it, the constitution wins until the user amends it. The how-to lives in `SEXTON_V3_PLAN.md`, and the list of every data source lives in `sources_v3.csv`.

## Preamble

Sexton is the Aim 3 probe-localization model. Given a recording from a linear or high-density probe in a mouse hippocampus, it says which layer, subfield and region each contact sits in, and where the probe runs in 3D. It learns only from public recordings whose anatomy someone else measured.

Our PTEN wild-type baselines are localized by Sexton, never used to teach it.

- **v1** (2026-12-11) was the first public-only model.
- **v2** (2026-12-13) reached 66% exact layer and 80% within two contacts in development, and 71% / 85% on its held-out probes.
- **v3** must beat v2 on the same yardstick, or say plainly that it did not.

## Article 1. Purpose and yardstick

1.1 The goal is layer-level placement we can trust on PTEN-like stretches (CA1 pyramidale through the granule layer), measured against independent anatomy.

1.2 "Better" means better on the frozen test set and in development cross-validation. Better-looking PTEN pages do not count.

1.3 Histology has its own error, about 75 um for the best public sets. A perfect model would agree with 75 um histology only about 72% of the time at the exact layer.
- Never claim near-100% exact.
- Quote exact layer, within one contact, within two contacts, and median depth error.

## Article 2. What data Sexton uses

2.1 Use every public mouse recording that can teach or test localization. Nothing useful is left out because it is awkward: spike band only, one channel, region-only labels, 1 kHz, or sparse contacts. Each recording enters at the level its signals and labels support (Article 3).

2.2 Mouse only. Rat data stay out (user, 2026-12-11).

2.3 Awake only, for training, pretraining and detectors (user, 2026-12-12). Sleep and anesthesia segments are cut by state scoring. Only the user can change this (open decision D2).

2.4 Barry Lab Sextant placements are not labels (user, 2026-12-11: "those are estimates").

2.5 Our 12 PTEN WT baseline recordings never train, tune or pretrain anything: m2, m21, m22, m23, m24, m26, m46, m47, m51, m59, m60, m61.
- They are localized at the end and appear only on the vibe-check pages.
- m6 stays out.

2.6 HARD RULE (user, 2026-12-14; replaces the D1 approval): no recording of a mutant or manipulated mouse may reach any part of training or model selection: supervised heads, no-label pretraining (masked reconstruction, contrastive or any other objective), normalisation and scaling statistics, filterbank or tokenizer fitting, anchor offset and spread measurement, lab-convention fitting, candidate-track tuning, hyperparameter search, early stopping, checkpoint or ablation selection, and haze calibration. This covers PTEN KO (baseline or CNO), PTEN WT CNO days, KCNT1 Hom and Het, and public manipulated mice (2.7). v3/EXCLUDED_MUTANTS.csv is the single source of truth; the loader refuses any listed recording, and their shards sit in <store>/quarantine. Our WT recordings other than the PTEN baselines (KCNT1 WT) enter pretraining only after the user confirms each group. Mutants are scored only after a model is frozen, with the user's go-ahead (reduced-anchor placement and the Aim 3 distortion measure).

2.7 Recordings with a manipulation stay out for now (user, 2026-12-14): chemogenetic sessions, epilepsy models, aged mice, post-surgery. From 000638 only the 11 controls enter; from 000165 only vehicle and empty-vector sessions.

## Article 3. Labels and truth

3.1 Every label carries a tier and an expected error:

| Tier | What the label is | What it may train | Depth smoothing |
|---|---|---|---|
| A | Layer per contact, called by the authors from histology plus signals | every head | per source; 40 um until measured |
| B | Atlas region per channel from histology aligned with signals | every head | 75 to 125 um |
| C | Atlas region per channel from histology alone | every head, lower weight | 150 to 200 um |
| D | Region name, landmark channel or paper target only | only the heads the label speaks to | none |

3.2 Label frames differ between sources. v2 measured Visual Coding at +100 um, Steinmetz at +140 um and OpenScope at -20 um. Offsets are estimated per source on development data only and are never applied to our recordings.

3.3 A label never claims more than its source does. Two examples:
- "CA1" trains the subfield and region heads, not the layer head.
- A hilus channel trains a landmark, not every row.

3.4 Signals our own detectors find are inputs or auxiliary targets, never ground truth for scoring. That covers Incisor ripples and dentate spikes, and the theta reversal.

## Article 4. Splits, the test set and leakage

4.1 The mouse is the unit of independence, and every split is by mouse.
- A recording that appears in two repositories is merged first, keyed by lab, subject, date and probe serial.
- Repeated insertions in one mouse stay together.

4.2 The test set is about 5% of the mice from each of the richest sources: tier A or B labels, full LFP, and spike band where it exists.
- A source contributes at least one mouse if it has 8 or more mice.
- v2's 42 held-out probes stay held out.
- The list is written to `test_set.json` before any training, and its hash goes into `STATUS.md`.
- It is scored once, at the end.

4.3 No test mouse appears in pretraining, tuning, normalization statistics or frame-offset estimates. Every filtered view of a test recording is test data.

4.4 Development uses 5-fold cross-validation by mouse over everything else. It adds leave-one-source-out runs, which estimate how the model does on an unseen lab, our own situation.

4.5 No whole source is ever left out of the final model.

## Article 5. Streaming and storage

5.1 Stream first. Download a whole file only when the host cannot serve byte ranges (Figshare, Zenodo, GIN, Globus, the Oxford data portal), and delete it after extraction.

5.2 Raw public data are never kept beyond the job that reads them. What we keep:
- the unified shards (selected awake windows)
- events and labels
- features
- model runs

5.3 Where things live:
- **Work and the training store:** VACC temp (`/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3`).
- **Verified mirror:** E: (`E:\Sexton Data\v3`).
- **Summaries, reports and final models:** netfiles, `Jarvis Data (Non VACC)\Sexton Data\model_v3`, written from the lab PC only. The VACC never writes netfiles.

5.4 VACC temp is 1,000 GB for the whole group, and DEWEY uses about 233 GB of it. Leave DEWEY alone. Read `mmlsquota` before each batch, and stop writing above 900 GB.

5.5 Temp deletes files untouched for 60 days. Anything we cannot cheaply re-stream is mirrored to E: within a day.

5.6 Never delete scripts or wheel test data. Our own intermediates are deleted only after a verified mirror.

## Article 6. Progress is never lost

6.1 Work is cut into small units, such as one probe for one step. Every unit is idempotent: rerunning it either rebuilds the same files or skips.

6.2 Every output is written to a temporary name and renamed when it is complete. Never truncate a file and then write it.

6.3 A ledger records every unit's state, attempts, last error, bytes and checksum. Jobs decide what to do from the ledger. Nothing is tracked only in memory or in a log.

6.4 A long job stops taking new units before its time limit. It traps the termination signal, finishes or rolls back the current unit, and requeues.

6.5 Training saves a checkpoint at least every 15 minutes.
- Each checkpoint is atomic and holds the optimizer, scheduler, random states and data position.
- The last three and the best are kept.
- The best is copied to E: every day.

6.6 Every result records the code that made it (file hashes) and its configuration.

6.7 `STATUS.md` is updated at every milestone, so a new session can resume from it alone.

## Article 7. Model principles

7.1 The inputs are prepared raw signals:
- LFP
- CSD
- fast-band envelopes
- unit density

Whole-session summary tokens and event-average tokens are added on top. Whether hand-made features still help is decided by measurement (round 2), not by belief.

7.2 Hippocampal knowledge is built in, not hoped for:
- filters that start at the known bands
- CSD as an input
- ripple and dentate-spike averages as tokens
- landmark auxiliary targets
- decoding that respects layer order

7.3 The model never sees which dataset or lab a window came from. It sees only what a new recording would carry: probe geometry, sample rates, and which bands exist.

7.4 Missing information is marked as missing, never filled with zeros that look like data.

7.5 Model size follows measurement. Start small and grow only while development scores keep improving. The working ceiling is about 300 million parameters (about 1.2 GB) unless the scaling curve is still rising there. A 100 GB model is not a goal; with about 3,000 probes from about 600 mice it would memorize mice.

## Article 8. Optimization discipline

8.1 v3 runs six build-look-optimize rounds. Each is recorded in `rounds_manifest.json`: what changed, why, the numbers, and the decision.

8.2 Every choice is made on development data, with a tune half and a report half wherever a grid is searched. Nobody looks at the test set.

8.3 A gain is kept only if it holds across 3 seeds.

8.4 Measure, don't guess. Throughput, quotas, label offsets and band contents are measured before anything relies on them.

## Article 9. Reporting

9.1 Accuracy numbers come from development and the test set, never from PTEN.

9.2 PTEN pages show the readings, agreement between views, agreement between v2 and v3, confidence and warnings.

9.3 Language:
- Plain words and American spelling.
- No truncated text and no ellipses.
- Nothing that implies more certainty than the label tier allows.
- Exploratory comparisons show raw P values and effect sizes, with no "survives correction" language.

## Article 10. Compute and etiquette

10.1 VACC partitions (measured 2026-12-14):

| Work | Partition | Hardware and time limit |
|---|---|---|
| CPU streaming and feature work | `short` | 3 h |
| CPU streaming and feature work | `general` | 2 days |
| GPU work | `nvgpu` | H200 and H100 nodes, 2 days |
| GPU work | `gpu-preempt` | H200, 2 days, can be cut off |
| GPU tests | `gpu-debug` | A100, 3 h |

- `gpu-preempt` jobs must checkpoint.
- Exclude the rtx6000 nodes when using the cu126 PyTorch wheel.

10.2 Keep loads polite:
- At most about 20 streaming tasks at once across the cluster.
- Per-host request limits as set in the plan.
- At most 2 GPUs at a time unless free capacity is obvious.

10.3 Run pip installs and long login-node tasks with nohup. Submit everything else with sbatch.

## Article 11. Safety, privacy and the repository

11.1 The repository is public. No secrets, tokens or passwords go into git; accounts live in Supabase or %LOCALAPPDATA%. IBL's documented public read-only login is fine.

11.2 Requests to outside services carry a generic client name, never the user's name or email.

11.3 Commits happen only when the user asks. Another agent may commit, so never stash and never run git restore.

11.4 Writing to authors, creating accounts and anything else outward-facing is the user's decision.

## Article 12. Working rules for Claude

12.1 Work in the main session. Use no subagents or workflows unless the user explicitly asks, and then one at a time.

12.2 Before a phase, re-read this constitution and `STATUS.md`. After it, update `STATUS.md` and memory.

12.3 Ask only for decisions that belong to the user. Otherwise follow this document and proceed.

12.4 No JavaScript or backslash escapes go through shell heredocs; files are written with the editor tools.

## Amendments

Only the user amends this document. Every amendment adds a dated line to the decision log.

## Decision log

- **2026-12-11.** Mouse only. Barry Lab Sextant placements excluded. v1 trained on awake, Absolute-precision public probes. Precision tiers named Absolute, Accurate and About.
- **2026-12-12.** v2 program:
  - every technique on all data, with leave-one-recording-out development and a 1-3% held-out set;
  - awake only everywhere, and no expert labels of our own;
  - IBL on E: and the rest on VACC temp;
  - DS1/DS2 through the ICA pipeline;
  - one PTEN baseline PDF.
- **2026-12-13.** v2 finished: 66% / 80% development, 71% / 85% held-out; 3D alpha 0.
- **2026-12-14.** v3 program opened:
  - a transformer that uses every source;
  - stream rather than download;
  - the test set is 5% of the richest sources;
  - this constitution adopted as the reference.
- **2026-12-14 (answers).** D2: awake only, pretraining included. D3: manipulated mice stay out for now. D5: estimate the 000638 contact spacing; no emails. D6: about 300M parameters. D1 and D4 still open.
- **2026-12-14 (later).**
  - D1 yes: our KCNT1 recordings and non-baseline PTEN days may join no-label pretraining. They never carry labels or scores, and the 12 PTEN baselines stay out.
- **2026-12-14 (evening): HARD RULE (2.6) replaces D1.** No mutant or manipulated recording in any part of training or selection. The audit found every v3 run so far had read 798 excluded public recordings (Buzsaki databank IED and interneuron studies, DANDI 000568 optogenetics/CNO, OpenScope 000253 optogenetic silencing and 001417 psilocybin, two 000552 sessions recorded as rat): all void, rerun clean. KCNT1 WT held until confirmed.
- **2026-12-14 (late).** KCNT1 WT confirmed for no-label pretraining (all 17 mice); 000165 vehicle sessions, 002096 saline sessions and optogenetic-tagging lines stay in (2.7 reading: a manipulated session, not a carrier mouse); DS1 and DS2 anchors stay out of the loss until their literature matures.
  - D4: Globus account set up; the MRC BNDU data were already downloaded; an IBL account will be made only if the public login retires.
  - New goal from the user: pool every source, add ICA and spike-sorted units, and push toward 90% accuracy at the layer level without overfitting.
  - How it is reported (Article 1.3 still holds):
    - 90% is judged within one contact and on cell-layer detection;
    - exact-layer accuracy is shown beside the ceiling the labels allow;
    - all of it on held-out mice and leave-one-source-out runs.

## Open decisions (the user's)

| ID | Question | Recommendation |
|---|---|---|
| D1 | May our unlabeled lab recordings join self-supervised pretraining? | Replaced by the HARD RULE (2.6): no mutant or manipulated recording; KCNT1 WT only after the user confirms; never the 12 baselines. |
| D2 | Sleep segments for pretraining only? | Keep awake only for now. Revisit if pretraining data run thin. |
| D3 | Epileptic (pilocarpine) mice and chemogenetic sessions in training, as flagged groups? | Yes. They are excluded from WT scores. |
| D4 | Create a Globus account for the Buzsaki databank, and finish the MRC BNDU account? | Yes, when convenient. Neither blocks phases 1 to 4. |
| D5 | Write to authors for unreleased data? (Shuman probe geometry, the Electroanatomy paper's laminar data, the SiNAPS sets) | Yes for the 000638 geometry, which costs one email. |
| D6 | Model size ceiling | About 300 million parameters, unless the scaling curve says otherwise. |
