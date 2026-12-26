# Sexton v5 plan

Written 2026-12-24, before any v5 training. The v3 constitution (`../v3/SEXTON_CONSTITUTION.md`) governs v5. Nothing under v3 or v4 changes. The v4 code and token store on the VACC are read in place and never written.

## Goal

The user's request on 2026-12-24: develop v5 and push placement accuracy into the 80s, using everything on this PC, the VACC and public data.

"Accuracy" means within one contact of the published label (the v3/v4 yardstick). Every number is shown with exact layer, cell-layer agreement and cell-layer recall beside it. Constitution 1.3 still holds: the exact-layer ceiling against 75 µm histology is about 72%.

## Three protocols, always reported apart

| Protocol | What it answers | Splits | v4 (depth1) |
|---|---|---|---|
| Known lab | A new mouse from a lab whose recordings are in training | five mouse folds, f0 to f4 (817 probes, main sources) | 84.4% |
| New lab | A lab the model has never seen, no labels from it | IBL family held out (103 probes); Allen pipeline held out (714 probes) | 56.2% IBL, 72.4% Allen |
| New lab, calibrated | As above, after the new lab labels 4 mice and one depth offset is measured from them | same; the 4 mice are not scored; 400 random draws | 66.9% IBL, 74.4% Allen |

Our own lab is in the "new lab" situation. The calibrated protocol is what the DS review feedback could provide once the user has corrected placements.

## Discipline

- Same cohort, splits, calibration mice and labels as v4 (`cohort.split`). No lab sessions, feedback, mutants, pretraining-only records or pre-existing weights.
- Decisions are made on mice in folds 0 and 1 (the tune half) of every protocol. Numbers are quoted from mice in folds 2 to 4 (the report half), and from all mice for reference.
- A gain is kept only if it holds across 3 seeds.
- The frozen test set stays sealed. The one-time test score stays with the lab.
- One scorer (`code/bench5.py`) scores v4 and v5 runs alike, on the same probes.

## What the v4 errors are made of (code/diag.py, job 7453891)

- Known lab: a perfect per-probe depth shift would only lift 84.4% to 88.5%. The remaining error is shape, not offset.
- New lab: most of the gap is a constant label-frame offset per source. IBL labels sit 80 µm deeper than the model's frame (56.2% becomes 68.1% at the best single offset). Visual Coding labels sit 100 µm shallower (53.8% becomes 66.9%).
- IBL and Visual Coding probes have 20 µm contact pitch; the other sources 40 µm. "Within one contact" is twice as strict on them. A within-40 µm score is shown as a secondary column.
- Averaging all 13 v4 arms did not help (IBL 51.8%, Allen 73.6%).

## Outcome (2026-12-24)

MixStyle 1.0 was chosen on the tune half and confirmed on the report half: known lab 84.1% (v4 84.5%), IBL 63.6% (56.6%), Allen 75.1% (73.5%). With 4 to 8 labeled mice from the new lab: Allen 82 to 83%, IBL 71 to 72%. See README.md.

Later the same day (STATUS.md, sweep 8 and the decoder): a 20 µm token grid did not help. The v4 transition prior turned out to smooth twice; a decoder that keeps only the layer order was chosen on the tune half and lifts the report half to known lab 85.4%, IBL 63.7%, Allen 75.7%, with 8 labeled mice Allen 84.2%.

## Levers, in order of cost (as planned before training)

1. Model size and training length (v4 is 335 thousand parameters trained for 1,800 steps).
2. Augmentations aimed at a new lab: depth stretch and offset, swapped feature statistics (MixStyle), per-probe normalization, a source-adversarial head.
3. Larger seed ensembles and test-time averaging over signal blocks.
4. Few-shot calibration beyond one offset (brief fine-tuning on the new lab's labeled mice).
5. More public data and the IBL coordinate prior (v4 measured +11 points on IBL).
