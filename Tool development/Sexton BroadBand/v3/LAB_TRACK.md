# Sexton on our own lab, and dentate spikes as evidence (2026-12-16)

## What was asked

The lab's curated DS1/DS2 work (Tool development/ICA/DS Signatures, `out/Final_Report_DS1_DS2.pdf`) shows dentate
spike sinks on **both blades** in most PTEN controls, so those probes went through the dentate and out the lower blade;
the localizer put the hilus too deep. The user asked to:

1. train Sexton for our lab, alone and added to the whole model, and compare;
2. build a generalized, automated version of the DS1/DS2 reading that informs the call;
3. make it work on finished recordings and live.

## Rules for this track (user, 2026-12-16)

- Our WT recordings may now train, **leave-mice-out only**: every mouse is scored by a model that never saw it.
- Mutants and manipulated mice stay out of everything (`EXCLUDED_MUTANTS.csv`, checked again at load).
- Truth = Sextant's per-contact layers (`_Jarvis/app/web/seahorse/sextant/<gid>.json`), the placements the curated DS
  work was drawn on; the curated DS events (control rows only) are the truth for the DS reading.

## Our labels and folds

`tools/lab_labels.py table` -> `lab_labels.json`: 24 WT recordings with a Sextant placement (11 PTEN controls, 13 KCNT1
WT), one per mouse, each attached to its store shard (`lab_shards.txt`), mapped to Sexton's 16 classes with the two
blades kept apart (molecular layer above the first granule run = upper, below it = lower). Folds: 4, by mouse, frozen
in `lab_folds.json` (6 mice each, PTEN and KCNT1 dealt alternately). `train.py --lab only|mix --lab-fold k` trains;
it refuses to resume on a changed split and refuses starting weights that ever read our recordings.

## Results on our lab (24 WT, leave-mice-out, every labelled contact)

`tools/lab_combine.py`. Viterbi path (the Localizer's call). "+ DS" = the same with the dentate-spike reading as a prior.
The prior's strength for fold k is chosen on the other folds with the public model, which saw none of our mice, and
reused for every arm, so nothing fitted on a fold's labels reaches that fold.

| Model | Exact | Within one contact | Dentate contacts exact | Lower blade found | Hilus where there is none (contacts) |
|---|---|---|---|---|---|
| Public model (L + reduced anchors), H3 read as the Localizer reads it | 41.2 | 48.1 | 41.3 | 14.8% | 214 |
| ... + DS | 48.2 | 55.3 | 58.7 | 63.5% | 22 |
| **Our lab only, from scratch (S, 5M)** | **59.2** | **66.8** | 59.0 | 39.7% | 12 |
| ... + DS | 58.2 | 65.6 | 64.6 | 56.2% | 18 |
| Public model fine-tuned on our lab only (L) | 52.3 | 60.0 | 55.2 | 25.7% | 18 |
| ... + DS | 54.1 | 61.7 | 60.3 | 63.5% | 22 |
| Our lab added to the public training (L, our recordings x4) | 50.7 | 58.4 | 55.9 | 25.4% | 7 |
| ... + DS | 51.7 | 59.2 | 59.1 | 63.5% | 22 |
| Average of "our lab only" and "fine-tuned" | 57.4 | 65.0 | 62.6 | 30.9% | 10 |
| Public model + a recalibration learned on the other folds (no retraining) | 53.1 | 61.4 | 53.5 | 17.6% | 2 |

What the public model does on our recordings (`lab_figs/confusion_base.png`): the lower blade's molecular layer is
called hilus 64% of the time, the granule layer 34%; what lies below the dentate is mostly called hilus or more
dentate (68% of those contacts: white matter 88%, "other" 74%; the thalamus is the exception, read as thalamus 36% of
the time and dentate 23%).
That is the "detector overestimates the hilus" the user saw.

## Does training on our lab cost anything elsewhere?

`tools/lab_public_check.py`: 114 public probes like ours (public fold 0 of the main-test sets), never seen by any model
here; within one contact (mean over the fold models scored).

| Model | Full band (IBL, Allen VC) | LFP only (VBN, OpenScope, SHIELD) |
|---|---|---|
| Public model | 76.6 | 82.7 |
| Our lab added to the public training (2 fold models) | 76.5 | 83.0 |
| Fine-tuned on our lab only (3 fold models) | 61.6 | 69.7 |
| Our lab only, from scratch (1 fold model) | 9.6 | 0.2 |

Mixed in, our recordings cost nothing on public data. Trained on our lab alone, a model moves to our lab's conventions
(fine-tuned: -15 / -13 points) or cannot read other probes at all (from scratch): it is a model for our H3 recordings.

## The automated dentate-spike reading (`sexton/dsblades.py`)

Window by window, so the same code runs on a finished recording and live:

1. **Events on the CSD, not the LFP.** 5-100 Hz, CSD down the probe (bad contacts interpolated), brief large sources
   (10 robust SDs, at most 40 ms wide at half height). On m2, m21, m26 and m61 the curated DSs are mostly *negative* in the LFP
   (the reference carries them) and only slightly positive at the granule layer, so a positive-LFP detector missed them;
   their CSD is the textbook source between sinks. One DS seen in two overlapping windows counts once (absolute time).
2. **The reading.** For each candidate row, the events there (one per DS) and their mean CSD: the strongest sink above
   and below, each with a source between, the strongest source at the detection row. Sharp waves (a sink below a source,
   nothing above) never win; the strongest DS-shaped reading does.
3. **Two blades** when both sinks are deep (each at least 35% of the other). Zones from the anatomy: granule layer(s)
   midway between the sinks (two with a hilus between when the sinks are 380 um or more apart), molecular layers out to
   80 um past each sink. Three anatomical constants set the zones (sink to granule layer 100 um, set from anatomy and
   m2 / m60; granule layer 70 um thick; molecular layer 80 um past the sink). The first is re-measured
   leave-one-mouse-out (100-120 um) wherever our mice are scored.
4. **DS1 / DS2** by how far out each event's sink sits (two clusters only when BIC prefers them by 10 or more and they
   sit apart, Ashman's D >= 2; DS1 the farther, rarer one; the cells, MUA at the source, pick the side when both groups
   have them). **Tentative:** it does not reproduce the curated split (below).

Against the curated events of the 7 PTEN controls (`tools/ds_vs_curated.py`, the Localizer's 160 windows per recording;
the thresholds were chosen on these 7, so the KCNT1 check below is the out-of-sample one):

- Sinks on both sides of the source on all 7, as in the curated report (`lab_figs/ds_auto_all.png`: every DS's CSD).
  All 7 do go through both blades, so this shows where the sinks are, not yet that it can tell one blade from two
  (below).
- Finds on average 74% per mouse of the curated DSs inside its windows (138 of 202 overall, 68%; m21 100%, m22 83%,
  m2 81%, m26 81%, m60 68%, m59 56%, m61 48%); on average 36% per mouse of its events are curated DSs, but 138 of its
  635 events overall (22%). The comparison is against the lab's step-3 events, before garbage removal, so the extra
  events (m2: 168 against 21 in the windows read; m26: 272 against 26) are ones the lab's detector did not flag;
  whether they are dentate spikes is open.
- DS1 / DS2 is not tested yet: the windows it reads hold only 2 of the curated DS1s (1 in m26, 1 in m61), and it names
  no DS1 in any of the 7 (in m59, m60 and m61 it sees two groups but calls neither DS1). Over the whole recordings the
  lab's final labels have 5-19 DS1s in m26, m59, m60 and m61 (5-22 before garbage removal).

Against Sextant on all 24 (`tools/ds_blades_eval.py`): the reading alone gets 47.7% of contacts exactly (54.4% within
one) where it reads. **It said "both blades" on every one of the 22 recordings it could read** (m815 and m23 gave no
reading): right on all 12 that Sextant takes through the lower blade, wrong on all 10 that Sextant stops above it
(8 of them KCNT1 WT: on the 13 KCNT1 WT it is right on 4 of the 12 it read). Six of the 10 are recordings Sextant reads
as a pass through the molecular layer only (m46, m51 and four KCNT1 WT): a source between two sinks with no granule
layer. The other four (KCNT1 m458, m529, m531, m818) reach the granule layer, two of them the hilus, then CA3, where
the reading puts a lower blade. So far it finds the sinks; it does not yet tell one blade from two.

**As a prior on the public model**, split by group because the thresholds were chosen on the PTEN controls:

| Group | Exact | Within one | Dentate exact | Hilus where there is none |
|---|---|---|---|---|
| PTEN controls and WT (11; includes the 7 the thresholds were set on) | 43.8 -> 54.5 | 51.7 -> 63.0 | 37.1 -> 63.5 | 104 -> 10 |
| KCNT1 WT (13; never used to design the reading) | 39.0 -> 42.9 | 45.1 -> 48.8 | 44.8 -> 54.6 | 110 -> 12 |

On the KCNT1 mice, the honest out-of-sample check, the gain for the public model is smaller but holds: the false hilus
goes, the dentate is read 10 points better. **For the three lab-trained models the prior does not help out of sample:**
on the 13 KCNT1 WT it lowers whole-probe exact by 1.5-3.6 points (our lab only 58.8 -> 55.2, fine-tuned 48.4 -> 46.9,
lab + public 48.8 -> 47.0) and adds false hilus (7 -> 11, 9 -> 12, 2 -> 12); pooled over all 24 it also adds false
hilus (12 -> 18, 18 -> 22, 7 -> 22). It is a correction for the public models.

## In the Localizer

- `Lab-S-4fold` bundle (our lab only, four fold models, H3). A recording of one of our 24 curated mice, **any session,
  opened any way** (raw folder, a copy, a re-read from its shard, a replay, live), is read only by the fold model that
  held that mouse out; the page says which (`jobs.lab_choice`, `guard.resolve`).
- Every localization has a "Dentate spikes" panel (DS-triggered CSD with its sinks, the one- or two-sided reading, the tentative split,
  the call again with the prior) and the figure's "With dentate spikes" button (`jobs.DS_BETA` = 4: chosen with all 24
  curated mice, so on those mice the DS-informed call is not a fair test of the strength).
- Live: every window is read for dentate spikes as it arrives; the reading and the DS-informed borders show under the
  plot; a typed probe move starts the reading again. On a replay of m2 the two-sided reading came at 82 s and the
  granule layer was placed at 670-710 um from 2 minutes on (Sextant 640 um; the model alone 800-980 um).

## Code review (12-16, a three-agent workflow: two reviewers, one adversarial verifier)

22 findings, 21 confirmed, all fixed before the numbers above were recomputed:

- **High:** the Localizer's guard counted each KCNT1 row twice, so a copy of a listed mutant opened from another drive
  came back "unlisted" (now refused; all 2,152 path forms of excluded rows tested); the held-out member was chosen by
  unit, not mouse, and not at all for re-reads, dropped shards, replays or live (now by mouse, everywhere).
- **Medium:** folds recomputed on the fly (now frozen); `lab_labels.py table` could not rebuild its own file (fixed);
  overlapping windows counted a DS twice; the live DS reading could freeze after a seek or stay on the old position
  after a probe move.
- **Low:** families of lab-only runs, prior strength and combiners not nested for fold-trained arms, the init lineage
  unchecked, 1-based bad contacts, NaN MUA flipping the DS1/DS2 split, a race after 60,000 peaks, stale tool defaults,
  a store shard replay skipping the exclusion check, "upper blade" shown for a sink-below reading.
- Refuted: that the zones' 100 um constant leaked (it is anatomical; it is now re-measured leave-one-mouse-out anyway).

A fact-check of this write-up and the deck against the result files (a fourth agent, 245 claims) found 12 problems,
all corrected above. The main ones: the two-blade reading says "both" everywhere (so 7/7 on the controls is not a
test of it), the DS1/DS2 split was never really tested, and the prior helps only the public models out of sample.

## Files

`tools/lab_labels.py`, `tools/lab_combine.py`, `tools/lab_ensemble.py`, `tools/lab_public_check.py`,
`tools/ds_blades_eval.py`, `tools/ds_vs_curated.py`, `tools/ds_report_pages.py`, `tools/lab_figs.py`;
`sexton/dsblades.py`; `train.py --lab`; `lab_labels.json`, `lab_folds.json`, `lab_shards.txt`; `slurm/lab/`; results in
`lab_results/` (copied from `<store>/lab/`), figures in `lab_figs/`.
