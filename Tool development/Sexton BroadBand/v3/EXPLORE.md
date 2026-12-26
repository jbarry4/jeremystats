# Round 6: exploration (started 2026-12-15 evening)

The user (2026-12-15): "try out all these different ideas and some other novel creative methods and see what you can
find to boost the results. Different data sets. More signals from the literature. Different ways of filtering and
constructing everything. After you exhaust everything we now need a gui development."

Rules that do not change: the HARD RULE (no mutant or manipulated recording in any training or model selection),
the frozen test set stays unscored, PTEN baselines never tune anything, the final model and the test score wait for
the user. Every arm is judged on development mice only: five folds (34 fine-pitch hand-labelled probes) and the two
unseen labs (000638 Shuman, 000165 Aery Jones fine pitch). The proposed selection rule stays: primary = mean
unseen-lab cell-layer rows; guard = five-fold within one contact at least the best arm minus 2.

## The main test moves to recordings like ours (the user, 2026-12-15 18:15)

"The main test should be done on the high recording LFP data sets ... similar to ours ... not the limited weird
ones." Read as: dense, wide-band probes in awake head-fixed mice, like our 64-contact H3 at 30 kHz. Those are the
Neuropixels sets:
- **full band** (LFP plus the spike band and published Kilosort sorts): IBL, Allen Visual Coding raw;
- **LFP only**: Allen VBN, OpenScope, SHIELD.
Their labels are atlas registrations (each source carries its own offset from the physiology), so every number is
reported three ways: against the published labels, in the physiology frame (atlas_offsets.json), and with one best
shift per probe. The unseen-lab test becomes IBL held out (`--loso ibl,ibl_agg`) and the Allen pipeline held out
(`--loso allen_vc_raw,allen_vbn,openscope_dandi,shield_001051`); Shuman and Aery Jones are kept as secondary checks.

**Where the existing models stand (tools/main_test.py, five folds pooled, probes holding CA1 pyramidale and the
granule layer; v3/main_test.md):**

| Arm | Full band, 227 probes: within 1 / cell rows / best shift | LFP only, 635 probes: within 1 / cell rows |
|---|---|---|
| S (5M) | 71.7 / 56.2 / 78.6 | 86.8 / 76.3 |
| S + reduced anchors | 70.5 / 52.0 / 77.2 | 85.7 / 74.7 |
| L (154M) | 72.1 / 56.5 / 79.0 | 87.3 / 76.3 |
| L + reduced anchors | 70.3 / 52.7 / 76.8 | 86.2 / 76.4 |
| XL (273M) | 72.4 / 56.9 / 79.4 | 87.7 / 77.0 |

- On recordings like ours, size barely matters, and the anchors cost 1-2 points (4 on full-band cell rows). The
  anchors' gain was on the two hand-labelled labs only.
- Allen VC scores 72-74% against its published labels but 41% in the physiology frame: the model reproduces VC's
  150 um registration offset. IBL is the same either way (its offset was not applied; the CA1 and dentate sides
  disagree).
- One best shift per probe adds about 7 points: part of the gap is each probe's registration error, not the model.

**And the limited labs are never a score (the user, 18:30):** "limited recordings add complementary
info/training; high quality recordings will be modified to match the limited recordings as part of this. But limited
recordings should not be tested as a measure of performance." So Shuman (000638) and Aery Jones (000165) stay in
training only; their hold-out runs were cancelled (round 6 pack A, round 5 r5_*_loso_shuman/aery). New arms:
`--limited 0.3` (a high-quality probe shown as a limited one: 400 Hz low-pass, no spike band, no sort, rows thinned to
40-60 um half the time, common-average reference half the time) and `--no-extra` on the main test (what ICA and the
Kilosort sorts add on recordings like ours). Arms now run with and without the anchors, since the anchors lose 1-2
points on the main test.

**Proposed selection rule, revised for the user's approval:** primary = mean within one contact on the two unseen
main-test labs (IBL held out, Allen held out; probes like ours), reported against the published labels and in the
physiology frame; guard = five-fold main-test within one contact at least the best arm minus 2.

## What limits us

- **GPU priority.** Fair share 0.31 after last night; the queue estimate for a normal GPU job was 2026-12-18.
  Ways around it: `gpu-debug` (one A100 job at a time, 3 h, 32 CPUs), the pre-emptible H200s (`gpu-preempt`,
  nobody else queued), and packing several size-S runs on one GPU (`slurm/train_pack.sh`).
- **CPU training does not work:** one size-S step at batch 48 took over 40 s on a 32-core EPYC node (the
  filterbank convolution); inference is fine (S 0.03 s, L about 0.3 s per window). So CPU nodes do the signal
  screens, the enrichment and the offline studies; GPUs only train.

## Tracks

| Track | What | How it is judged | State |
|---|---|---|---|
| A. Offline, no training | Per-row probabilities of every finished five-fold and held-out-lab run (`tools/dump_probs.py`, last weights, views plain / CAR / 400 Hz low-pass). Then: ensembles across sizes and arms, test-time views, decoders (Viterbi variants, layer-thickness priors, atlas-track templates), calibration | Same metrics, same probes | dumps running (7225753-56) |
| B. Signals from the literature | `sexton/enrich2.py` (extra2.npz, 26 per row): theta CSD in 12 phase bins; slow and mid gamma phase locking; aperiodic slopes; theta harmonic and skew; 200-400 Hz power. Screened with trees (`tools/feat_screen.py`) then as a transformer arm (`--extra2`) | Trees: held-out labs and five folds; then the transformer | enrichment running (7225682) |
| C. Filtering and construction | `--lowpass-all` (400 Hz for everything: the 500 Hz band only exists in the two hand-labelled labs); `--pitch-aug` (rows re-sampled to a new spacing by cubic spline, so spacing stops naming the lab); `--dann` (a head guesses the training source through a gradient reversal); the three together | Unseen labs first, five folds for what helps | packs A-D queued (7225749-52) |
| D. Labels and data | Round 5 at size L: no Aery Jones layer borders; DS reversal anchor (7220542-54). Round 6 at size S: layer labels only from atlas sources within 60 um of their physiology (`--no-layer-sources allen_vc_raw,steinmetz,ibl,ibl_agg`); wider soft targets for hand labels (`--label-sd A:60`); anchors kept off the probe ends plus CA1-only crops (`--anchor-edge-rows 2 --crop-ca1 0.2`, the Ladybug failure) | Same | queued |
| E. More data | Check DANDI for sets published since the 12-14 sweep (001637 and 001568 were drafts). Rats stay out (decision 12-11) | Added to the pool only if mouse, awake, unmanipulated | to do |

## Arms queued (size S, reduced anchors, 20k steps, units of r1c_both_f0; base = trk_Ered0_loso_*)

| Arm | Options | Base on the two unseen labs (within one / cell rows) |
|---|---|---|
| r6_lp | --lowpass-all | Shuman 51.7 / 72.8; Aery Jones 34.2 / 49.6 |
| r6_pitch | --pitch-aug 0.5 | same |
| r6_dann | --dann 0.3 | same |
| r6_edge | --anchor-edge-rows 2 --crop-ca1 0.2 | same |
| r6_lit | --no-layer-sources allen_vc_raw,steinmetz,ibl,ibl_agg | same |
| r6_lsd | --label-sd A:60 | same |
| r6_inv | --lowpass-all --pitch-aug 0.5 --dann 0.3 | same |
| r6_e2 | --extra2 (after the enrichment) | same |

## Results

### Conclusion of the exploration (2026-12-16 03:20; all runs final)

**Round 7 at size L (tools/r7_summary.py, v3/r7_summary.md):**

| Size L | IBL held out: within 1 / cell rows | Allen held out | Mean | Five folds: full band within 1 / cell rows; LFP only |
|---|---|---|---|---|
| Plain | 41.0 / 22.4 | 66.4 / 62.5 | 53.7 | 72.1 / 56.5; 87.3 |
| + reduced anchors | 44.7 / 23.5 | 69.3 / 60.9 | **57.0** | 70.3 / 52.7; 86.2 |
| + reduced anchors + DANN | 46.2 / 27.6 | 67.6 / 60.2 | 56.9 | 70.7 / 52.0; 86.7 |

- **What helps on recordings like ours:** the reduced anchors, +3.3 points on unseen labs at size L (+1.7 at S), well
  above the run-to-run noise (0.0-0.6 for the base between seeds). They cost 1.8 points within a lab on full band.
- **Matching the atlas when decoding:** +6 points of cell-layer rows on the LFP-only sets, +1 on full band, for 1-2
  points of within one contact.
- **Ensembles:** about +1 point on the worst probes.
- **What does not help measurably:** DANN (its lead was noise), low-pass for all, spacing re-sampling, the limited view,
  wider targets, anchors off the ends with CA1 crops, the 26 literature markers, test-time views, the DS-reversal
  anchor, dropping Aery Jones's layers, model size beyond S on this test.
- **What hurts:** taking ICA, theta-gamma, waveforms and the sorts away (-2.7); atlas labels only from sources near
  their physiology (-1.9 mean, though IBL's cell rows +14).
- **Recommendation for the final model (the proposed rule):** L + reduced anchors. It does best where our recordings
  sit (an unseen lab); with the guard read on the pooled main test (82.0 against the best 83.7) it passes; on full band
  alone it is 0.1 point short of the guard (70.3 against 70.4), so the user decides. DANN is not needed.
- **Live:** with markers recomputed on the data so far, 85% within one contact at 30 s on LFP-only probes and 62% on
  full band, rising to 88% and 67% within 2-4 minutes.
- **Deck:** v3/Sexton_v3_localizer_and_exploration_121626.pptx (15 slides).

### Live localization: how fast does the call settle? (2026-12-15 19:10; tools/live_bench.py, size S fold models)

200 development probes like ours from the main-test sets (40 per fold; mostly Allen VBN, so not comparable with the
main-test table), windows arriving in time order, probabilities averaged, anatomical-order decoding:

| Data received | With the recording's summary markers: within 1 / cell rows / physiology frame | No summary markers |
|---|---|---|
| 31 s (15 windows) | 89.6 / 77.0 / 84.8 | 54.5 / 59.1 |
| 61 s | 89.6 / 77.0 / 84.8 | 54.5 / 59.1 |
| 2 min | 89.6 / 77.0 / 84.8 | 54.5 / 58.9 |
| 5.5 min (all 160) | 89.7 / 76.9 / 84.8 | 54.4 / 58.8 |

- More windows add nothing once the markers are there: the call is settled by 30 s. The markers carry most of it:
  without them the raw windows alone give 54.5%.
- These two rows bracket the live case, where the markers come from the data received so far.
  `tools/live_bench2.py` measures that directly: the first k windows become a small shard with v2 features and the
  enrichment recomputed on them, as the live localizer does. **Result (same 200 probes, all Allen VBN by the index
  order):**

  | Data received | Within one contact | Cell rows | Physiology frame |
  |---|---|---|---|
  | 31 s | 84.6 | 67.6 | 80.3 |
  | 61 s | 86.5 | 71.2 | 82.3 |
  | 2 min | 86.7 | 72.9 | 82.4 |
  | 4 min | 87.9 | 75.9 | 83.7 |
  | (markers from the whole recording) | 89.6 | 77.0 | 84.8 |

  At 30 s the live call is 5 points below the whole-recording call and closes most of the gap by 4 minutes: the
  "localize from 30 s, then refine" behaviour the user asked for.
- **Full band (IBL 58 + Allen VC 124 probes, closest to our 30 kHz H3; markers from the data so far):**

  | Data received | Within one contact | Cell rows |
  |---|---|---|
  | 31 s | 61.7 | 46.8 |
  | 61 s | 65.2 | 49.9 |
  | 2 min | 67.0 | 50.8 |
  | 4 min | 66.6 | 51.8 |

  On full band the 30 s call starts about 10 points below the whole-recording call (71.5) and gains 5 points in the
  first 2 minutes. The recordings most like ours need a minute or two of data, not 30 s, to settle.

### Round 5 at size L on the main test (23:40; five folds, tools/main_test.py)

| Arm | Full band: within 1 / cell rows / best shift | LFP only: within 1 / cell rows |
|---|---|---|
| L + reduced anchors (r4) | 70.3 / 52.7 / 76.8 | 86.2 / 76.4 |
| + the dentate-spike reversal anchor | 70.2 / 51.2 / 77.1 | 86.2 / 75.8 |
| without Aery Jones's layer borders | 70.2 / 51.3 / 77.3 | 86.2 / 75.8 |

Neither the DS-reversal anchor nor dropping Aery Jones's layer labels changes recordings like ours (all within 0.5
points). Both questions came from the limited labs; on the main test they are settled as "no difference". Aery Jones
stays in training (the user's rule: limited labs give complementary training).

### Round 6 at size S on the unseen main-test labs (22:10, runs at 18-20k of 20k steps; tools/r6_summary.py)

Probes like ours; within one contact (anatomical-order path), mean of the last three evaluations. IBL held out: 136
probes; Allen pipeline held out: 300.

| Arm | IBL held out: within 1 / cell rows | Allen held out: within 1 / cell rows | Mean within 1 |
|---|---|---|---|
| S + reduced anchors (base) | 44.3 / 25.9 | 68.3 / 62.7 | 56.3 |
| S, no anchors | 41.1 / 20.1 | 67.7 / 62.2 | 54.4 |
| + DANN (lab-blind trunk) | **46.7 / 29.2** | 67.7 / 60.7 | **57.2** |
| + 400 Hz low-pass for all | 43.0 / 22.5 | 66.9 / 59.9 | 55.0 |
| + contact-spacing re-sampling | 42.2 / 23.9 | 67.9 / 58.4 | 55.0 |
| + low-pass, spacing, DANN | 43.9 / 27.0 | 66.1 / 59.8 | 55.0 |
| + anchors off the ends, CA1-only crops | 42.3 / 21.6 | 68.7 / 61.4 | 55.5 |
| + layer labels only from atlas sets near their physiology | 46.6 / **41.0** | 62.4 / 58.2 | 54.5 |
| + wider hand-label targets | 43.2 / 22.2 | 67.5 / 63.1 | 55.3 |
| + limited-recording view | 41.8 / 20.7 | 68.9 / 60.1 | 55.4 |
| + 26 literature markers | 43.4 / 25.6 | 67.2 / 58.4 | 55.3 |
| - ICA, theta-gamma, waveforms, sorts | 41.4 / 23.8 | 66.9 / 62.4 | 54.1 |
| no anchors + limited view | 42.1 / 24.5 | 69.2 / 62.6 | 55.7 |
| no anchors + literature markers | 40.5 / 20.7 | 69.5 / 60.9 | 55.0 |
| no anchors + low-pass, spacing, DANN, limited | 43.6 / 25.0 | 66.1 / 60.9 | 54.9 |
| no anchors - ICA, sorts and the rest | 39.4 / 21.2 | 67.7 / 61.4 | 53.5 |

- **No arm is a big step.** Everything sits within about 2 points of the base, which is about the run-to-run noise
  of one seed (round 7 measures it).
- **On unseen labs like ours the anchors help** (+1.9; IBL +3.2), the opposite of their small within-lab cost.
- **DANN is the one arm above the base** (+0.9; IBL +2.4 within one contact, +3.3 cell rows).
- **ICA and the published sorts earn their place:** without them (and theta-gamma, waveforms) the base loses 2.2
  points, the plain model 0.9. The user's question answered: they help, a little, on recordings like ours.
- **Literature-consistent atlas labels** find IBL's cell layers far more often (41 vs 26% of cell rows) but cost the
  Allen hold-out 6 points: without Allen's layer labels the Allen test has too little layer training left.
- The new literature markers, the limited view, low-pass, spacing re-sampling and wider targets change nothing
  measurable on unseen labs.
- **Round 7 (7228250-56):** the base and DANN at size L on both hold-outs and five folds, plain L on both hold-outs, and
  a second seed of the S base and DANN.
- **Run-to-run noise (round 7, second seed, final at 20k steps; mean of the last three evaluations):**

  | Arm | Seed 0: IBL / Allen held out | Seed 1: IBL / Allen held out |
  |---|---|---|
  | S + reduced anchors (base) | 44.0 / 68.3 | 44.6 / 67.7 |
  | + DANN | 46.3 / 67.2 | 43.8 / 67.8 |

  The base repeats to within 0.6 points; DANN's IBL score moves 2.5 points between seeds, and its two seeds average
  exactly the base (56.3 against 56.2). **DANN's lead was noise.** With one seed, a difference under about 2 points
  on these hold-outs says nothing, so no round 6 arm beats the base.

### Track A: ensembles and test-time views (tools/offline_study.py, 22:38; XL left out: its dumps were too slow)

Five folds, probes like ours; within one contact / cell rows / worst tenth of probes:

| Combination | Full band (227 probes) | LFP only (635) |
|---|---|---|
| L, anatomical order (as now) | 72.2 / 56.4 / 28.4 | 86.7 / 71.8 / 59.9 |
| L, each contact alone | 72.1 / 56.5 / 28.3 | 87.2 / 76.2 / 59.5 |
| L, three views averaged (CAR, 400 Hz low-pass) | 72.2 / 56.3 / 28.4 | 86.7 / 71.8 / 59.9 |
| S + L averaged | **72.6** / 55.8 / **29.3** | 86.9 / 72.1 / 60.8 |
| S, S + anchors, L, L + anchors averaged | 72.2 / 54.6 / 27.3 | **87.2** / 72.4 / **61.3** |

- Test-time views add nothing. Ensembles add a little, mostly to the worst probes (+1 to +1.4 points in the worst
  tenth). The worst tenth is where the error lives: 28% within one contact on full band, 60% on LFP-only sets.
- On the LFP-only sets the anatomical-order decoder costs cell rows (71.8 against 76.2 for each contact alone);
  matching the atlas (below) recovers them (78.0).

### Track A: decoding by matching the atlas ("HD-map matching"; tools/template_decode.py, 21:25)

Each development probe's per-contact probabilities matched against 600 straight atlas tracks through the dorsal
hippocampus (depth offset, stretch 0.9-1.1); the call is the best track's layer sequence. Five folds, probes like ours;
within one contact / cell rows / physiology frame / best shift:

| Model | Decoder | Full band (227 probes) | LFP only (635) |
|---|---|---|---|
| L | anatomical order (Viterbi), as now | 72.2 / 56.4 / 55.4 / 78.7 | 86.7 / 71.8 / 83.6 / 88.7 |
| L | best atlas track | 71.4 / **57.3** / 53.9 / 79.2 | 85.1 / **78.0** / 82.0 / 87.4 |
| S | anatomical order | 71.5 / 55.5 / 55.2 / 78.1 | 86.2 / 71.7 / 82.9 / 88.3 |
| S | best atlas track | 70.9 / **57.1** / 54.0 / 78.6 | 84.6 / **78.4** / 81.4 / 87.2 |

- Matching the atlas finds the cell layers more often (+6 points of cell rows on the LFP-only sets, +1 to +2 on full
  band) for 1-2 points of within-one-contact: real anatomy keeps the pyramidale and granule layers their true
  thickness, where the per-contact call can smear them. The soft (probability-weighted) version is worse; the best
  track is the one to use.
- A trade-off, not a free gain: offered as a second reading in the localizer (its atlas panel already shows the best
  track's layers beside the call).

### Track B, the literature markers, screened with trees (2026-12-15 19:00; tools/feat_screen.py; <store>/screens/feat_main_*.json)

Gradient-boosted trees on each contact's markers plus the same 40 um above and below; scored on the main test only
(600 probes like ours, five folds by mouse; IBL held out: 71 probes; Allen held out: 300). Within one contact / cell
rows:

| Markers | Five folds | Full band only | IBL held out | Allen held out |
|---|---|---|---|---|
| existing (v2 + theta-gamma + ICA + waveforms + sorts) | 78.0 / 65.4 | 66.2 / 50.0 | 53.6 / 34.7 | 69.9 / 68.3 |
| + all 26 new markers | 78.1 / 64.8 | 66.1 / 49.3 | 54.5 / 35.9 | 70.9 / 70.9 |
| + theta CSD only | 78.0 / 65.5 | 66.4 / 49.0 | 52.9 / 30.3 | 70.1 / 70.3 |
| + gamma coherence, slopes, theta shape, 200-400 Hz | 78.2 / 64.8 | 66.2 / 48.9 | 55.4 / 38.3 | 70.9 / 68.9 |

- Within a lab the new markers change nothing (+-0.2). On an unseen lab they add about one point (IBL +1 to +2 within
  one contact, from 71 probes: inside the noise). The markers the model already had carry the literature's
  information; the transformer arm `--extra2` (running) is the real test.
- Run on the limited labs first (before the user's rule): 90.9 / 89.2 (existing) against 90.6 / 88.1 (all new). Not a
  measure of performance any more; kept for the record.
