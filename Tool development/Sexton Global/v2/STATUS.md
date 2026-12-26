# Sexton Global v2: status

v2 = v1's whole-brain localizer plus physiological landmarks. The user, 12-25:

> "Basically... how the hippocampus has phsyiological landmarks... we need that for all the other regions. Do a
> deep dive into the literature... and inaddition to the general pattern recogniction from the data see if
> adding precalculated/predetected info can also help... like for example if you get a DS2 feature that really
> would be convincing that you are in the hippocampus... and if you get like something that is super common for
> the amydgala than that would help streer things... make v2 that incoorprates atleast 3 of these phsyiological
> landmarks for each regions if not more."

The /loop target of 12-25 still holds. It is in v1/STATUS.md under "Loop target, declared 12-25 02:10": at least 3
of the 5 well-recorded divisions at 80% recall, and at least 4 of the 7 sparse divisions at 70%. Both are measured
on folds 1-4 pooled, with a plan off by 500 um and 5 degrees.

## Layout

- **Code.** `code/sg` is a copy of v1's package plus four new modules:
  - `landmarks.py`: the detectors.
  - `lmunits.py`: published sorts, streamed.
  - `run_lm.py`: the array runner.
  - `featset.py`: v1's features plus the landmarks.
  - `lmlit.py`: the PubMed checks.

  Three v1 modules changed:
  - `dataset.py` appends the landmarks.
  - `train.py` adds `--lm` and `--udrop`, and its dropouts are group-aware.
  - `regions.py` skips readouts that a variant lacks.

  v1's folder is untouched.
- **On the VACC.** The code is at `$T/code_v2` (`bash slurm/deploy.sh`). It reads v1's store, writes landmarks to
  `$T/store/lm/<source>/<unit>.npz`, and writes runs under new tags in `$T/store/runs`.
- **Literature.** `literature/LANDMARKS.md` has 3 to 5 landmarks for each of the 12 divisions, plus fiber tracts and
  ventricles; every PMID was checked against PubMed. The raw searches are in `literature/landmarks_pubmed.json`.

## Detectors (`code/sg/landmarks.py`)

There are 30 features per 40 um bin:
- 17 from 3 minutes of the LF band: ripples, the sharp-wave profile, DS-like transients and their profile,
  spindles, theta and breathing phase-amplitude coupling, gamma and beta burstiness, skewness, and the 1.5-12 Hz
  peak.
- 13 from published spike sorts: unit count, rate, fast and slow shares, width, narrow share, amplitude, CV2, burst
  share, low-threshold bursts, theta rhythmicity, fast-regular share, and breathing rhythmicity.

Smoke tests (12-25, 9 probes from 7 sources):
- About 35-50 s per probe; IBL streams about 54 MB of spikes per probe.
- Ripple kurtosis is highest in HPF (5.6-23 against 1-2 elsewhere).
- Unit width is narrowest in TH and MB; theta rhythmicity and bursts are highest in HPF.

## Decisions taken without asking (defaults; say if any should change)

- **V2-1.** Landmarks are features beside v1's, not rules. No landmark is hard-wired to a region.
- **V2-2.** Unit landmarks come from each source's published sort:
  - IBL pykilosort; Allen Visual Coding, Visual Behavior and OpenScope tables.
  - Spike times cover 300-1,200 s of the session, read by byte range.
  - Steinmetz's copy on the VACC has no spikes, and SHIELD and the PFC map are not wired, so those probes have
    no unit landmarks.
  - Training hides the unit landmarks on 25% of views, so the model also works for a lab without a sort.
- **V2-3.** Variant choice is made before any score is seen, on fold 0 only. Rule: the highest fold-0 "progress"
  (mean of min(1, recall / target) over the 12 divisions) of the network calls with the logit adjustment
  tau = 1 (the value fold 0 chose for v1). Ties within 0.005 go to the simpler variant, in the order L0 < L2 < L3
  < L1 < L4. The fused readout of the chosen variant is then tuned on fold 0 and scored on folds 1-4.
- **V2-4.** All variants are trained with recipe F: `--frame physio --mix 0.5`, 4,000 steps, width 192, seed 0,
  folds 0-4.

  | Variant | Landmarks | Class weights |
  |---|---|---|
  | L0 | none (v2 code, v1 features) | 0.3 |
  | L1 | all | 0.3 |
  | L2 | LF only | 0.3 |
  | L3 | units only | 0.3 |
  | L4 | all | 0.5 |
  | L5 | all | 0 (no class weights) |

## Jobs

| Job | What | State |
|---|---|---|
| 7476589, 7476597, 7476603 | landmark smoke tests | done (bugs fixed: SciPy import, IBL revision URLs, Content-Length) |
| 7476593 | PubMed landmark and citation checks | done, 79 papers found |
| 7476604, 7477627 | landmark array, first tries | stopped: IBL's database answered 500 and rate-limited; metrics tables shorter than the cluster list (fixed, retries added, sources mixed across tasks) |
| 7477708 | landmark array (48 tasks, every shank) | done 03:25: 3,518 of 3,522 shanks, no errors |
| 7478422, 7478447 | `sg.lmtable` | the first counted ties in rank order (biased every mostly-zero landmark low); replaced by 7478447 with average ranks |
| 7478423-27 | train L1-L5, folds 0-4 | done |
| 7478460-68, 7478557-62 | network calls per variant: fold 0 (choice), folds 1-4 | done |
| 7478564-68, 7478569-72 + 13 | L3: track search on folds 0-4; L3 trained on each IBL lab and on Steinmetz held out, then their track searches | done |
| 7479849, 7479852-54 | L3 fused readout tuned on fold 0, then folds 1-4, labs, Steinmetz | done |
| 7479855-63 + 13, 7480497-500 | L0 (no landmarks) through the same fused pipeline, to isolate the landmarks | done |

## Results

### The landmarks in the public data

20 of the 46 predictions written before the table was seen hold (AUC 0.60 or more in the predicted direction), 9
are weak and 17 fail. Details, and the four strongest landmarks of each division: `literature/LANDMARKS.md`, under
"Measured in the public data".

### Variant choice (rule V2-3) and the ablation

Network calls corrected for rarity (tau 1), all development shanks of the fold(s). Progress = mean over the 12
divisions of min(1, recall / bar).

| Variant | Fold 0 progress (choice) | Folds 1-4 accuracy | Folds 1-4 well / sparse | Folds 1-4 progress | Folds 1-4 progress, no correction |
|---|---|---|---|---|---|
| L0 none | 0.931 | 72.6% | 0 / 2 | 0.931 | 0.852 |
| L1 all | 0.920 | 73.3% | 0 / 3 | 0.937 | 0.858 |
| L2 LF only | 0.922 | 72.8% | 0 / 2 | 0.920 | 0.845 |
| **L3 units only (chosen)** | **0.941** | 73.3% | 0 / 3 | 0.942 | 0.870 |
| L4 all, class weight 0.5 | 0.926 | 71.7% | 0 / 4 | 0.931 | 0.883 |
| L5 all, no class weight | 0.911 | 75.1% | 2 / 2 | 0.931 | 0.820 |

For scale: v1's r4 and L0 are the same recipe trained twice; they differ by 0.004 (0.012 without the correction).
The LF landmarks add nothing over v1's LF features. The unit landmarks add a little, mostly in sparse divisions
(L3 minus L0, tau 1: HY +5.7, CB +6.2, CTXsp +2.9, P -3.2 points).

### L3 fused, the v2 localizer

Tuned on fold 0 (job 7479849): planned beta 0.5, tau 1, eps 0.001; blind beta 0.25, tau 1, eps 0.1.

| Folds 1-4 pooled, with a plan | Isocortex | HPF | TH | MB | STR | OLF | HY | PAL | CTXsp | P | MY | CB | Acc | Well / sparse |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v1 gF fused | 85 | 86 | 80 | 83 | 73 | 72 | 63 | 57 | 60 | 71 | 83 | 79 | 79.8 | 4 / 4 MET |
| v2 L0 fused (class weights, no landmarks) | 85 | 87 | 82 | 84 | 76 | 73 | 66 | 58 | 60 | 75 | 86 | 81 | 80.4 | 4 / 4 MET |
| v2 L3 fused (class weights, unit landmarks) | 85 | 86 | 82 | 86 | 77 | 74 | 67 | 63 | 64 | 71 | 86 | 84 | 80.7 | 4 / 4 MET |

- Without a plan: 76.3% (v1 75.5%), well 2/5, sparse 2/7.
- Each IBL lab held out, with a plan: 71.0% (v1 67.0%), well 1/5, sparse 4/7; without a plan 60.1% (v1 59.0%).
- Steinmetz held out, with a plan: 83.4% (v1 81.6%), well 4/5, sparse 1/7 (no pons, medulla or cerebellum recorded).
- Confidence, folds 1-4 with a plan: bins at 0.8 or higher are 86% of all and 86.1% right (v1: 78% and 88.3%).
- L0 through the same pipeline (fold 0 chose planned beta 0.5, eps 0.001; blind beta 0.25, eps 0.01): without a plan
  76.9%; IBL labs with a plan 70.4% (well 0/5, sparse 4/7), without 61.0%; Steinmetz with a plan 82.9%.

**Verdict.** Most of v2's gain over v1 comes from class weights (L0). The unit landmarks add 0.3 points with a plan
(pallidum +5, cortical subplate +4, cerebellum +3, pons -4) and nothing without one (76.3% against 76.9%); new labs
+0.6 points. Retraining the same recipe moves accuracy by about 0.3 points and single sparse regions by up to 4, so
the landmark effect is a hint, not a result. L3 is kept as the v2 localizer by the rule written before the
results. Its 5 final models (`--splits final --seeds 0,1,2,3,4`, job 7480528) are in `runs/L3/final_s*`;
`python -m sg.localize --tag L3` uses them.

## Deck

`Sexton_Global_findings_122526.pptx` (16 slides), built by `deck/deck_data.py` (reads `results/`) and
`deck/build_deck.js` (pptxgenjs from the session scratchpad; run with NODE_PATH set to its node_modules).

## Lab recordings (12-25, the user's go-ahead: "run our KCNT1 and PTEN mice on the most recent Global")

L3 read the 77 recordings of the v5 lab check (job 7485606, reading only; `code/sg/labread.py`, `lab/compare.py`,
`lab/LAB_READ.md`). DS hits with DG at both sinks: Global 45 of 61, v5 pspl 47 of 61 (both blades). The two
models fail on the same recordings (both right 43, both wrong 11), mostly KCNT1 2023-25.
