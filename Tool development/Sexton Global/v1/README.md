# Sexton Global v1: where is the probe, anywhere in the mouse brain

2026-12-25, first complete round. Sexton v3 to v5 placed probes in the hippocampus; Global does the same for the
whole mouse brain, from public recordings only. Every recording was streamed and featurized on the VACC; nothing
was downloaded to the lab PC, and no lab recording was read.

## In one paragraph

Given one probe shank, Global calls the region of every 40 um bin (15 divisions, 12 Cosmos regions, 308 Beryl
regions, and the isocortex layer) and then finds the straight line through the Allen atlas that best explains those
calls: tip, angle and stretch. Without a plan, the track is found within 0.64 mm (median distance of the bins from
the histology track) on development mice held out of training; with a plan that is off by about 0.5 mm and 5
degrees, it is found within 0.31 mm, better than the plan alone for 84% of shanks. Region calls are good at the
division level (about 78% of bins on held-out mice, 63% on an IBL lab the model never saw) and about half right at
the Beryl level. The two hemispheres cannot be told apart from the signals: every answer comes with its mirror
track.

## What it learned from

| Source | Shanks featurized | Mice | Bands | Labels |
|---|---|---|---|---|
| IBL Brain Wide Map + repeated site | 1,038 | 162 | LF + AP | CCF per channel; 719 of the 1,049 planned have resolved alignments |
| Allen Visual Coding | 277 | 51 | LF + AP | CCF per channel |
| Allen Visual Behavior | 869 | 81 | LF | CCF per channel |
| OpenScope (6 dandisets) | 716 | 87 | LF | CCF per channel |
| SHIELD (001051) | 458 | 23 | LF | CCF per channel |
| Steinmetz et al. 2019 | 91 | 10 | LF | CCF per channel from histology |
| PFC map (001260) | 74 | 43 | LF | region per channel, no 3-D track |
| All | 3,523 | 457 | | |

290 of the 308 Beryl regions appear (228 in at least 5 mice); 150 of them appear only in IBL recordings. The census
of every public source, including those whose readers are still to be written (MAP 000363, the Allen Institute for
Neural Dynamics bucket and others), is in [census/SOURCES.md](census/SOURCES.md); counts per region and the angle of
every public track are in [census/out](census/out).

Mutant, manipulated and anesthetized recordings are not used (constitution 2.6/2.7). 12 mice (6 IBL, 5 Visual
Behavior, 1 Visual Coding) form a sealed test set, frozen before any training (hash `2d5b29b417638fcd`); it has not
been scored and will not be without your go-ahead.

## Literature

- 14,313 PubMed records on electrode localization, region signatures and probe tracks (titles and abstracts, with
  iCite citation counts): [literature/README.md](literature/README.md).
- A region-by-region table of what the literature says each division looks like in the LFP and spike band, with
  PMIDs: [literature/REGION_SIGNATURES.md](literature/REGION_SIGNATURES.md).
- 474 open-access full-text articles that state an insertion angle, compared with the angles of the 3,397 public
  tracks: [literature/PROBE_ORIENTATIONS.md](literature/PROBE_ORIENTATIONS.md). Public tracks run at a median 19
  degrees from vertical (95% within 41); where papers say "from vertical" they use 10 to 35 degrees.

## The model

- **Features**, 63 per 40 um bin, chosen so a bin's value depends on the bin and its neighbors only (v5's lesson):
  LF band powers of the raw, locally referenced and CSD signals (1 to 495 Hz), aperiodic slope, theta peak,
  correlations with the bins 40 to 400 um away; and 4 spike-band numbers (noise, threshold crossings, event
  amplitude, high-to-low power) where the source has a spike band.
- **Network**: a dilated 1-D convolutional network along the shank, normalized per bin, with four heads (division,
  Cosmos, Beryl, isocortex layer). Training uses random crops of the shank, whole-band dropout, gain shifts and
  MixStyle; labels are blurred along the shank by each source's histology error.
- **Recipe F**, kept by a rule written down before the sweep (highest mean Beryl accuracy over 7 splits; ties to the
  simpler recipe): v3's pre-registered physiological label frame plus MixStyle with probability 0.5.

  | Recipe | Mean Beryl accuracy, 7 splits |
  |---|---|
  | A: published labels, no MixStyle | 46.5 |
  | B: physiological frame | 45.3 |
  | C: B + MixStyle 1.0 (v5's setting) | 46.7 |
  | D: C without Steinmetz and the PFC map in training (v5's best) | 47.2 |
  | E: C, twice the steps, wider network | 47.1 |
  | **F: B + MixStyle 0.5 (kept)** | **47.3** |

  As in v5, longer training and a bigger network did not help. Leaving Steinmetz out, v5's best change, helped the
  held-out Allen family (33.6 to 39.6) but hurt held-out IBL (22.9 to 20.3), so it was not kept.
- **Track search**: every straight line through the 25 um Allen annotation volume, 100 um apart, scored by how well
  the atlas labels along it match the bins' calls, then refined (tip, angle, stretch 0.94 to 1.06). Without a plan
  it tries every direction up to 55 degrees from vertical. With a plan it searches a cone around the planned
  direction (any angle, so a horizontal approach works) and weighs the plan as a soft prior.
- **Final models**: 5 networks trained on every development mouse; their probabilities are averaged.

## How well it does

Every number is agreement with other labs' histology (75 to 150 um error by their own estimates), on recordings the
network did not train on.

### Region of each 40 um bin

| Held out | Division | Within one bin | Cosmos | Beryl | Beryl within one bin | Layer |
|---|---|---|---|---|---|---|
| Mice (5 folds, 3 seeds each) | 77.6 | 80.5 | 77.4 | 54.5 | 59.3 | 61.1 |
| of which IBL bins | 63.9 | | | | | |
| of which Allen bins | 84.5 | | | | | |
| Each IBL lab in turn (12 labs) | 62.9 (51.7 to 71.1) | | 65.1 | 38.4 | | |
| Steinmetz (a new lab) | 83.4 | 84.4 | 70.2 | 43.9 | 46.1 | |
| PFC map (a new lab) | 69.4 | 71.2 | 69.1 | 26.5 | 29.1 | 47.8 |
| Allen Visual Coding (a new dataset) | 77.7 | 81.0 | 75.3 | 49.5 | 54.2 | 49.4 |
| Allen Visual Behavior | 69.9 | 73.6 | 69.0 | 45.2 | 50.7 | 67.3 |
| OpenScope | 72.4 | 74.6 | 68.7 | 45.8 | 49.8 | 59.6 |
| SHIELD | 78.2 | 80.1 | 78.7 | 46.4 | 50.1 | 82.4 |
| All Allen sets at once | 66.4 | 69.1 | 64.2 | 33.5 | 37.3 | 39.8 |
| All IBL at once | 40.3 | 42.0 | 40.6 | 24.6 | 28.1 | 42.5 |

Percent of bins. The last row is low by construction: 150 regions (cerebellum, pons, medulla and more) are recorded
only by IBL, so holding all of IBL out removes them from training. Holding out one IBL lab at a time is the fair
new-lab test for IBL. Within IBL (fold 0), division recall is highest in the isocortex (81%), midbrain (76%), hippocampal
formation (76%) and thalamus (72%), and lowest in fiber tracts (34%), ventricles (33%), cortical subplate (30%),
pallidum (41%) and hypothalamus (45%); bins within 40 um of a boundary are right 38% of the time, bins more than
320 um from one 79%.

### The track

Development folds 1 to 4 (seed 0; 2,518 shanks with a histology track). "Error" is the median distance between
each bin on the found track and the same bin on the histology track; the plan is simulated as the true track moved
500 um in a random direction and tilted 5 degrees. The plan prior's weight (likelihood divided by 64) was chosen
on fold 0 and then left alone.

| | Shanks | Blind: error | Blind: within 1 mm | Blind: angle off | With a plan: error | Plan alone | Better than the plan |
|---|---|---|---|---|---|---|---|
| All | 2,518 | 641 um | 69% | 17.2 deg | 309 um | 559 um | 84% |
| Allen | 1,638 | 538 um | 76% | 16.2 deg | 266 um | 564 um | 92% |
| IBL | 803 | 883 um | 56% | 18.9 deg | 409 um | 552 um | 68% |
| Steinmetz | 77 | 945 um | 52% | 22.8 deg | 408 um | 513 um | 62% |

New lab or dataset (blind error; error with a plan; plan alone): Steinmetz 873, 408, 525 um; IBL Angelaki lab 1,056,
427, 551 um; IBL Cortex lab 727, 373, 534 um; SHIELD 984, 347, 579 um; Allen Visual Behavior 1,067, 297, 582 um.

Regions along the found track agree with the histology labels for 78.9% of bins at the division level and 48.6% at
the Beryl level (blind), 81.7% and 59.1% with a plan (IBL: 72.1% and 49.4%). The atlas along the true track agrees
with the histology labels for 94.8% of the bins of 150 IBL shanks (fold 0), so the atlas itself is not the limit.

If a lab's plans are worse than assumed (off by 1 mm), the search still halves the error (538 um against 1,033 for
the plan, 150 IBL shanks of fold 0); if they are better (250 um), it matches the plan (326 against 337 um).

## Limits

- Beryl-level calls are right about half the time; trust divisions, and treat a Beryl call as a short list.
- Without a plan, the track is found to within 1 mm for two shanks in three. Give it the planned target and angle
  whenever there is one.
- The hemisphere is never known from the signals.
- Angles over 45 degrees are 2% of the public tracks: least tested.
- Recordings with only an LF band lose the spike-band features: leaving the 4 spike-band features out costs 3.3
  points of division accuracy on IBL labs the model never saw (62.9 to 59.6%). Leaving out the raw LF powers or the
  correlation features changed nothing (63.0 and 62.7%).
- Nothing here has been run on our lab's recordings: that needs a reader for our probe layouts and your go-ahead.

## Run it (on the VACC)

```
python -m sg.localize --tag gF --npz <store>/feats/<source>/<unit>.npz --out reading.json
python -m sg.localize --tag gF --source ibl --unit <pid> --out reading.json        # streams the recording
python -m sg.localize --tag gF --npz ... --out ... --plan-tip AP,DV,LR --plan-dir THETA,PHI
```

Coordinates are Allen CCF microns (AP from the front, DV from the top, LR from the left; the midline is LR 5,700).
THETA is the shank's angle from vertical; PHI is the direction the top of the shank leans from its tip (0 =
posterior, 90 = toward larger LR, 180 = anterior, 270 = toward smaller LR). Either part of the plan can be given
alone; the plan's weight (--plan-sigma-um 500, --plan-sigma-deg 5, --temp 64) is the one tested above. The reading
lists every bin's division, Cosmos, Beryl (and layer) calls with probabilities, then the best
track with its mirror twin and the atlas regions along it. Example outputs: [results/smoke](results/smoke).

## Bugs found and fixed in this round

- Unlabeled bins (-1) were folded like other-hemisphere ids into id 1, a hypothalamic nucleus: 3,440 SHIELD rows,
  291 OpenScope rows and the tip bins left unlabeled by the physiological frame were trained as hypothalamus. Found
  by the census; every run before 12-25 01:07 was set aside and redone.
- SHIELD files have no session id, so 458 insertions had 136 names; renamed by file and featurized again.
- 323 IBL insertions had no mouse in the catalogue (one fold held 44% of the shanks); resolved from Alyx.
- A per-batch normalization that pooled over padding; a dense ontology table of 12 GB; degenerate track fits.

## Files

| What | Where |
|---|---|
| Jobs, decisions and the recipe rule | [STATUS.md](STATUS.md) |
| Original plan | [PLAN.md](PLAN.md) |
| Code (imports v3's streaming readers; v3 to v5 are never changed) | [code/sg](code/sg) |
| Sweep, per-split metrics, pooled track results | [results](results) |
| VACC store (features, runs, models) | `/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_global/store` (5.4 GB) |

## Next

1. Spike-band unit features (firing rate, waveform width and amplitude per bin, from the public spike sorting):
   the ablation above says the spike band carries region information the LF band does not.
2. Readers for MAP (000363, brain-wide with CCF per electrode) and the Allen Institute for Neural Dynamics data.
3. Two stages for our lab: Global says where the shank is and how it runs; v5 then reads the hippocampal layers.
4. IBL's shared public data account "will be retired soon" (warning seen 12-25): streaming IBL later may need a
   registered account, which is your call.
