# Track "Anchored": report back (2026-12-15, 01:15; five-fold results added 03:25)

In the order the user asked for (spec of 2026-12-14). Every number comes from runs that obey the HARD RULE. Live
details: STATUS.md (log), TRACK_ANCHORED.md (step table), track_summary.md (every arm, scored the same way).

## 1. Contamination audit, and what is left of our recordings

- **Every v3 run before 2026-12-14 20:40 is void.** All read 798 excluded public recordings in training and
  scoring: the Buzsaki databank (512), DANDI 000568 (96) and two 000552 rat sessions (8), OpenScope 000253 (84)
  and 001417 (98). None read our KCNT1 or PTEN recordings. Sexton v2, the v2 PTEN maps and their haze calibration
  are clean. Clean reruns replaced every void run.
- **Single source of truth:** `EXCLUDED_MUTANTS.csv` (1,020 rows), enforced in the loader (`data.check_allowed`;
  no list, nothing loads). Excluded shards are quarantined, not deleted.
- **Our recordings after exclusion:**
  - KCNT1 WT: 44 sessions, 17 mice. Confirmed by the user for no-label pretraining only (round 3 "all" arm).
  - PTEN: the 12 WT baselines only, score-only. Every non-baseline PTEN CTL day on record is a CNO day, so all
    are excluded.
  - Excluded: KCNT1 Hom and Het (112 sessions, 29 mice), PTEN KO and DKO (40), PTEN WT CNO days (10).

## 2. Anchor table (anchors_v3.csv) and the measurement on hand-labelled WT mice

- 17 anchors and 4 spacing rows, each with detector, layer, literature offset and spread, species, state, mutant
  robustness and DOIs (22 references, all checked against Crossref).
- **In the loss:**
  - Full set: ripple, sharp-wave sink, theta peak, slow and mid gamma, DS reversal, hilus.
  - Reduced set (mutant-robust): ripple, sharp-wave sink, theta peak, plus the pyramidale-to-fissure spacing.
- **Validation only:**
  - DS1 and DS2 (user: the literature is new).
  - The sharp-wave reversal: measured at Shuman -22 um, robust SD 96 um, too noisy for its 40 um prior.
  - The two unit-density peaks: the hand-labelled labs published no spike band, so they could not be checked there.
- **Dropped:** the inner-molecular sharp-wave sink (robust SD 128 um).
- **Measured against the labs' labels** (training folds, fine-pitch probes; `anchors_measured.csv`):

| Anchor | Shuman (7 mice) | Aery Jones (6 mice) | Literature |
|---|---|---|---|
| Ripple peak vs pyramidale centre | +11 um | -65 (disagrees) | 0 +- 40 |
| Sharp-wave sink vs radiatum centre | +67 | +12 | 0 +- 145 |
| Theta peak vs fissure | -14 | -65 (disagrees) | 0 +- 60 |
| DS reversal vs granule top | +41 | -80 (disagrees) | 0 +- 55 |
| Hilus landmark vs hilus centre | -7 | +40 | 0 +- 50 |
| DS1 / DS2 sinks vs fissure | +159 / +198 (disagree) | -30 / +75 | +36 / +108 |

Shuman agrees with the literature on everything but DS1/DS2. Aery Jones's labels sit 50-120 um off the same
physiology, so the two labs' conventions differ by 2-6 contacts at 21.5 um.

## 3. Fake-error recovery (step 5a): BOTH FAILED

| Test | Result |
|---|---|
| Atlas style: 41 held-out windows x 3 known errors (AP/ML/DV +-100 um, tilts +-3 deg), corrected by the candidate-track search | Median DV error 63-71 um after correction vs 44 um before; DV within 40 um 29-38% vs 46%; sequence match 50-53% vs 64%. IBL improves (53 -> 37 um), Allen VC flat, MAP (no LFP) and Steinmetz worse. |
| Hand-label style: Shuman's pyramidale moved 40 um deeper and widened 1.3x, plus per-probe shifts (SD 20 um), training labels only | Learned Shuman offsets on the pyramidale borders 0.0 um vs injected 21.5 and 64.5 um. The model's pyramidale sits on the faked band in training probes (+32 um from the true one). Shuman's development probes: within one contact unharmed (89.5 vs 90.9%), pyramidale centre found in 1 of 3 vs 2 of 3. |

Why the hand-label part fails: the trunk can identify the lab from its inputs (only the two hand-labelled labs have
a 500 Hz LFP band; their pitches differ), so it learns each lab's convention itself and a per-lab table has nothing
to absorb. A bug made it worse at first: the convention table was held in um and Adam's step froze it; fixed
(units of 100 um; a known 40 um offset is now learned exactly) before the rerun above.

**Per the rule, the correction machinery is stopped:** candidate tracks, per-lab conventions, per-probe slips. The C
and E arms that used candidates stopped at steps 760-875 with checkpoints.

## 4. Hold-out-anchor distances (median um from the predicted layer feature to the landmark + literature offset)

Baseline B (round 1, both inputs, fold 0, no anchor in its loss): ripple 40, sharp-wave reversal 80, sharp-wave
sink 60, theta peak 80, slow gamma 180, mid gamma 100, DS reversal 235, hilus 55, pyramidal unit peak 100, granule
unit peak 80. With F (per-source offsets), the held-out anchors that did not set the offsets move closer:
sharp-wave reversal 40, DS reversal 180. Anchors in a run's own loss sit where the literature puts them by
construction and never count as its validation. Per arm: track_summary.md.

## 5. Per-lab conventions

- **Learned:** none. See 3.
- **Measured from physiology:** see the table in 2. In the dentate, from fissure to granule top:

| Labels | Fissure to granule top |
|---|---|
| Shuman | 183 um |
| Aery Jones | 125 um |
| Every atlas source | 210-250 um |
| Physiology on Shuman's probes (theta peak to DS reversal) | about 238 um |

## 6. Atlas offsets and sequence changes

- **Per-source offsets from physiology** (`tools/source_offsets.py`, training folds only; ripple + unit peak on the
  CA1 side, theta + hilus on the dentate side; bootstrap over mice):

| Source | Offset | Applied by F |
|---|---|---|
| Allen VC | labels about 150 um too deep (CA1 -150, dentate -190; 40 mice) | yes |
| Allen VBN | about 50 um too deep | yes |
| OpenScope | about 40 um too deep | yes |
| SHIELD | about 0 | no |
| IBL | CA1 +108 vs dentate +12: not a plain shift | no |
| Steinmetz | CA1 -75 vs dentate -275: not a plain shift | no |

- **The baseline learns each source's frame:** against Allen VC's labels moved by -150 um it falls from 74% to 46%
  within one contact.
- **Candidate preferences of the baseline model** (`tools/track_report.py`, development atlas probes):
  - The published track is the model's best candidate for 1% of probes.
  - The preferred candidates sit a median 40 um (DV) and 50 um (AP/ML) from it.
  - 28% change the layer sequence beyond a depth shift (MAP 68%, VC 40%, OpenScope 18%).
  - Lenient score against the preferred candidate: 71 -> 82% within one contact. This is circular (the model
    picks it), so it is reported, not used.

## 7. A-E comparison and recommendation

**Within one lab (fold 0, 9 fine-pitch hand-labelled probes; about 11 points per probe, so differences under 5
points are noise).** Within one contact:

| Arm | Within one contact |
|---|---|
| B | 86.7% |
| A (atlas trains subfield and region only) | 88.6% |
| F (offsets) | 87.8% |
| D (candidates; conventions frozen by the bug) | 88.0% at step 16k |
| Anchors full / held-out rotations | 82.7-84.0% |
| Anchors reduced | 82.8% |
| No CSD | 82.9% |

C and E with candidates were stopped by the 5a rule.

**Five folds (34 fine-pitch probes), added 03:25:**

| Arm | Within one contact | Cell rows |
|---|---|---|
| Baseline S | 86.6% | 84.6% |
| Size M (29M parameters) | 86.8% | 88.4% |
| S + reduced anchors | 85.0% | 88.5% |
| Size L (154M; all five folds, 04:00) | 88.8% | 91.9% |

**Unseen lab (whole lab held out), within one contact / cell rows:**

| Arm | 000638 held out | 000165 fine-pitch held out |
|---|---|---|
| B baseline | 54.7 / 59.6 | 24.5 / 28.1 |
| F offsets | 42.6 / 39.7 | 31.5 / 34.5 |
| Anchors full | 40.0 / 60.8 | 33.9 / 51.1 |
| Anchors reduced | 51.7 / 72.8 | 34.2 / 49.6 |
| Offsets + anchors full | 48.7 / 66.9 | |

**All selection runs final (08:50):**

| Arm | Five folds: within 1 / cell rows | Unseen 000638: within 1 / cell rows | Unseen 000165: within 1 / cell rows |
|---|---|---|---|
| L (154M) | 88.8 / 91.9 | 46.3 / 49.1 | 28.9 / 32.7 |
| L + reduced anchors | 87.1 / 81.9 | 62.4 / 72.4 | 38.3 / 53.0 |

The proposed rule picks L + reduced anchors: it passes the guard (87.1 against 86.8) and has the best unseen-lab
cell rows (mean 62.7 vs 40.9). The guard does not see one cost: within a lab, L + anchors finds cell rows less
often (81.9 vs 91.9%).

XL (273M, five folds, 09:30) is worse than L (87.4% within one contact, cell rows 85.8%), so size stops at L
(Constitution 7.5).

**Waiting on the user:**
1. Approve the selection.
2. Train the final model on every non-test mouse.
3. Score the frozen test set once.
4. Draw the v3 PTEN maps.

The haze calibration's held-out window readings are being made for both candidates.

**Recommendation:**

1. Drop the candidate-track search and the per-lab convention table. Both failed their fake-error tests, and the
   second cannot work while the lab is identifiable from the inputs.
2. Adopt the reduced anchors for our use (an unseen lab, judged by anatomy): now measured on five folds and both
   held-out labs. Cell-layer detection on an unseen lab rises 13 points (000638: 60 -> 73%) and 21 points
   (000165: 28 -> 50%). Within a lab they cost 1.6 points of within-one-contact (inside the noise) and add 3.9
   points of cell rows. Size M with reduced anchors is running on the same settings (7209152-58).
   Proposed selection rule for the model that draws the PTEN maps, fixed before those results:
   - primary: cell-layer rows on an unseen lab, the mean of the two held-out labs;
   - guard: five-fold fine-pitch within one contact no more than 2 points below the best arm.
3. Per-source offsets: optional. They fix the atlas frame (physiology agrees better) but their unseen-lab effect
   is mixed.
4. Size helps once pooled over five folds (04:00): S 86.6 -> M 86.8 -> L 88.8% within one contact, and cell rows
   84.6 -> 88.4 -> 91.9%. L is the first arm at or above 90% on cell-layer rows. XL (273M, the constitution's
   ceiling) is queued. Under the selection rule, L with and without reduced anchors is now being run on both
   held-out labs.
5. If per-lab conventions are still wanted, first hide the lab from the model (the LFP-band value, the probe-type
   embedding, pitch variation), then rerun the hand-label fake test.
