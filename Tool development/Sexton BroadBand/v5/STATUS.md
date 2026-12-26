# Sexton v5 development log

Read `../v3/SEXTON_CONSTITUTION.md`, then `PLAN.md`, then this file.

## Where things are

- Local code: `v5/code` (diag.py, train5.py, net5.py, bench5.py, job5.sh, plan_*.json). `v5/base_v4_vacc` is an untouched copy of the VACC v4 code, for reference.
- VACC: `/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v5/{code,store,logs}`. The v4 code (`sexton_v4/v4`) and store (`sexton_v4/store`) are read in place through `SEXTON4_CODE` and `SEXTON4_ROOT`; nothing is written there.
- Runs: `sexton_v5/store/runs/<name>/<split>_<seed>/` (net.pt, model.npz, predictions.npz, done.json). Benchmarks: `sexton_v5/store/bench/<label>.json`.
- Submit training on `gpu-debug` (A100, about 15 s per v4-sized run): `sbatch -p gpu-debug --gpus=1 -c 4 --mem=24G -t 03:00:00 --constraint=GPU_ANY job5.sh train5.py --plan plan_x.json`. Score on `short`: `sbatch job5.sh bench5.py --arms <name> --label <label> [--calibrate]`.

## 2026-12-24

- Preflight: VACC temp 744.8 GB of 1,000 GB. Queue empty.
- Job 7453891 (diag.py): error anatomy of v4 depth1. See PLAN.md. Copies in `v5/results/diag_v4.json` and `probes_v4.json`.
- Job 7454029: bench5 on v4 depth1 reproduces the v4 numbers (known lab 84.4%, IBL 56.2%, Allen 72.4%; calibrated with 4 mice 66.9% and 74.4%).
- Job 7454041: sweep 1 (base, long, big, stretch, mix, pcat, dann) on the tune splits f0, f1, ibl, allen with 3 seeds. The v5 base replica scores exactly as v4 depth1 (jobs 7454107, 7454108), so the v5 trainer is a faithful copy.
- Tune-half within-one scores (known lab 276 probes / new lab IBL 34 / new lab Allen 242), base = 84.1 / 55.3 / 70.2:

  | Variant | Known lab | IBL | Allen | Reading |
  |---|---|---|---|---|
  | long (6,000 steps) | 83.9 | 48.8 | 69.4 | overfits the training labs |
  | big (1.57 M parameters) | 84.4 | 50.5 | 68.5 | same; cell recall up 7.7 in known lab |
  | stretch (±15% depth) | 83.3 | 53.2 | 70.5 | no gain |
  | mix (MixStyle 0.5) | 83.7 | 60.8 | 72.1 | first lever that helps a new lab |
  | pcat (per-probe z-score added) | 84.3 | 49.3 | 70.6 | hurts IBL |
  | dann (source-adversarial 0.3) | 84.0 | 54.7 | 69.9 | nothing |
  | tta (average over blocks) | 84.0 | 55.4 | 70.4 | nothing |
  | 10 seeds | 84.1 | 53.5 | 71.2 | seeds 3 to 5 alone: 83.8 / 53.0 / 70.1, so IBL tune moves about 2 points by seed |

- Job 7454240 (gpu-preempt, H200): few-shot, the new lab labels 4 mice per source (drawn by hash, 3 draws, 3 seeds each). All mice, same probes, zero-shot then few-shot: Allen 72.6 / 72.5 / 72.3 became 81.2 / 80.5 / 81.5; IBL 56.4 / 55.9 / 56.5 became 67.9 / 65.4 / 64.0. One offset from the same number of mice gives Allen 74.5 and IBL 67.0, so for IBL the gain is mostly the frame offset and for Allen it is more than an offset.
- Job 7454420: transductive self-training (the base model's own calls on the held-out inputs as labels, one round). Threshold 0.7: 83.8 / 56.6 / 72.0 but Allen cell recall fell from 42.2 to 32.7. Threshold 0.9: no change. Dropped.
- Few-shot curve, all remaining mice, mean of 3 draws (zero-shot on the same probes is IBL 56.3, Allen 72.5): 2 mice per source IBL 64.2, Allen 79.4; 4 mice 65.8, 81.1; 8 mice 68.5, 82.6. An offset measured on 4 more mice adds about 1 to 2 points to IBL and nothing to Allen.
- Job 7454589: MixStyle variants (tune half, known / IBL / Allen):

  | Variant | Known lab | IBL | Allen |
  |---|---|---|---|
  | mix 0.5, 10 seeds | 83.6 | 60.8 | 72.2 |
  | mix 0.5, seeds 3 to 5 only (base seeds 3 to 5: 83.8 / 53.0 / 70.1) | 83.4 | 60.5 | 71.6 |
  | mix 0.8 | 83.8 | 62.0 | 72.2 |
  | **mix 1.0** | **84.0** | **64.1** | **72.2** |
  | mix 0.5, Beta 0.3 | 83.7 | 60.3 | 71.7 |
  | mix 0.5, partner from another source | 83.6 | 62.1 | 71.7 |
  | DSU 0.5 (perturbed statistics) | 83.7 | 60.1 | 70.5 |
  | mix 0.5 plus hidden-layer mix 0.5 | 83.5 | 62.2 | 70.3 |

- Job 7455008 (tune half, known / IBL / Allen): mix 1.0 with 10 seeds 83.8 / 63.8 / 72.5; cross-source partners 83.5 / 65.0 / 71.7; 4,000 steps 84.7 / 53.7 / 71.9; big model 84.6 / 50.2 / 70.5; hidden mix 83.2 / 63.1 / 71.1. Ensembles with cross-source partners (83.7 / 64.6 / 72.2) or 4,000 steps (84.1 / 59.7 / 72.9) did not beat plain mix 1.0. **Chosen recipe: MixStyle 1.0, v4 network, 1,800 steps ("mix10").**
- Job 7455009: MixStyle with labeled mice, all remaining mice, mean of 3 draws: 4 mice IBL 71.3, Allen 82.2; 8 mice IBL 71.9, Allen 83.2 (zero-shot on the same probes 63.8 and 73.8). Summary in `results/fewshot_summary.json`.
- Job 7455390: mix10 on f2 to f4, seeds 0 to 9. Job 7455628: final benchmark on every split (`results/v5mix10.json`, `v5mix10x3.json`). Report half (folds 2 to 4), v4 then v5: known lab 84.5 / 84.1; IBL 56.6 / 63.6; Allen 73.5 / 75.1. Paired by probe with mice resampled (`results/paired_v5_vs_v4.json`): known lab -0.5 (-0.9 to -0.04), IBL +7.0 (+4.9 to +9.1), Allen +1.6 (+0.7 to +2.6). One offset from 4 labeled mice: IBL 71.4, Allen 77.1.
- Job 7455646: 70 mix10 models exported in the v4 portable format (largest torch difference 6.7e-6), mirrored to `E:\Sexton Data\v5\mix10` and verified against the manifest.
- `desktop/sexton5.py` and `desktop/Start Sexton v5.bat`: the v4 app and CLI with v5 models for the standard placement; other modes keep v4 models. No v4 file changed. On the public IBL demo shard (IBL held out) v5 scored 56.4% within one contact, v4 48.2%. A synthetic new control ran with 50 members; the spectral mode fell back to the 15 v4 shape models.
- VACC temp after the work: 746.2 GB; sexton_v5 holds 1.4 GB. No jobs left in the queue.

### Sweep 8: token grid (2026-12-24, later)

- Why: on the 20 um probes (IBL, Visual Coding raw) within-one is judged at 20 um, and the 40 um token grid reads only every second contact. Within 40 um runs about 6 points above within-one on those sources, so a finer grid might recover part of it.
- Code: `pitch5.py` (grid, labels, pooled inputs and probabilities at any pitch), `--pitch 20` and `--pool` in `train5.py`, pitch read from `model.npz` in `bench5.py`, `export5.py` refuses other grids. At 40 um without pooling every path is the v4 code itself; re-scoring mix10 with the new scorer gave the same numbers. Local checks on synthetic rows: `code/check_pitch5.py` and `code/check_decode.py`.
  - `p20`: 20 um tokens (208), stem shifts 0, ±1, ±2, ±6 tokens, attention kernels at the same physical widths, H3-length crops at 64 tokens. A token between two 40 um contacts is labeled only when both carry the same label.
  - `pool`: 40 um tokens, each the triangle average of contacts within 40 um (0.25, 0.5, 0.25 on 20 um probes; unchanged on 40 um probes).
- Job 7456827 (gpu-debug, 24 runs, 15 s each) and 7456921 (bench). Tune half, mix 1.0 in all arms, 3 seeds, known lab / IBL / Allen within-one:

  | Arm | Known lab | IBL | Allen | Reading |
  |---|---|---|---|---|
  | mix10 (re-scored) | 84.0 | 64.1 | 72.2 | reference |
  | p20 | 83.2 | 61.8 | 73.0 | known lab -0.75 (-1.18 to -0.30), worse on 20 um sources too (-1.25) |
  | pool | 84.0 | 62.8 | 72.8 | no change in known lab |
  | p20 + mix10 | 83.8 | 62.8 | 73.1 | no gain |

  Paired by probe (`code/paired5.py`): both grids lift Visual Coding raw when the Allen pipeline is held out (p20 +4.8, pool +4.1 points) and lower IBL held out (-2.3, -1.4). Known-lab 20 um probes do not gain, so the 40 um grid was not what held them back. Neither arm is kept.

### The decoder smoothed twice (2026-12-24, later)

- Seen while scoring sweep 8: decoded calls had 9.6 layer segments per probe where the labels have 13.2. The network already reads the whole shank, so the v4 per-20 um transition prior (engine.path) smooths a second time and merges thin cell layers away.
- `code/decode5.py` (NumPy, used by bench5 and the desktop wrapper): `tgain` scales the log transition prior; in "order" mode only transitions inside the training layer order (at least 1e-3 per step) are scaled and rarer ones keep their full cost. `bench5.py --tgain --tmode` (or `label:arms:tgain:tmode` in `--many`, or `--batch file.json`) also reports segments per probe and out-of-order steps.
- Jobs 7456972, 7456998, 7457011, tune half, mix10 3 seeds (known lab / IBL / Allen within-one; known-lab cell recall; segments; out-of-order steps per probe, known lab):

  | Decoder | Known lab | IBL | Allen | Cell recall | Segments (labels 13.2) | Out of order |
  |---|---|---|---|---|---|---|
  | gain 3 | 82.0 | 63.3 | 68.9 | 55.6 | | |
  | gain 2 | 83.1 | 63.8 | 70.7 | 57.9 | | |
  | gain 1.5 | 83.5 | 64.1 | 71.9 | 59.1 | | |
  | **v4 (gain 1)** | **84.0** | **64.1** | **72.2** | **60.7** | **9.6** | **0.10** |
  | gain 0.5 | 84.6 | 64.5 | 72.5 | 65.5 | | |
  | gain 0.25 | 85.0 | 64.6 | 73.0 | 68.4 | 10.5 | 0.03 |
  | gain 0.1 | 85.0 | 65.2 | 73.2 | 69.5 | 10.8 | 0.04 |
  | gain 0 (most probable layer per contact) | 84.9 | 65.0 | 73.0 | 70.5 | 11.1 | 0.06 |
  | order, gain 0.1 | 85.1 | 65.2 | 73.1 | 69.5 | 10.8 | 0 |
  | **order, gain 0** | **84.9** | **65.0** | **73.0** | **70.5** | **11.1** | **0** |

- Chosen: order mode, gain 0 (the "v5 decoder"). Nothing to tune, keeps the layer order (constitution 7.2), within noise of the best within-one, best cell recall. Job 7457017: seeds 0, 1 and 2 each improve in all three protocols (known lab +1.0, +1.1, +1.1; IBL +0.5, +1.0, +1.2; Allen +0.2, +0.7, +0.2).
- Job 7457018, report half, 10 seeds, the same v5 models with the v5 decoder instead of the v4 decoder, paired by probe: known lab 84.1 to 85.4 (+1.30, 0.93 to 1.64), IBL 63.6 to 63.7 (+0.05, -0.68 to 0.68), Allen 75.1 to 75.7 (+0.65, 0.24 to 1.05). Cell recall 66.8 to 75.1, 49.0 to 54.1, 47.6 to 61.0. One offset from 4 labeled mice: IBL 71.4, Allen 77.8.
- Job 7457019, the v5 decoder on v4 depth1: known lab 84.5 to 85.4, new labs unchanged (IBL 56.6, Allen 73.4). v5 (MixStyle and decoder) against v4 as shipped, report half: known lab +0.82 (0.38 to 1.27), IBL +7.06 (4.71 to 9.26), Allen +2.29 (1.18 to 3.38). Files `results/paired_v5ord_vs_v4depth1.json`, `paired_v5ord_vs_v5mix10.json`, `paired_v4ord_vs_v4depth1.json`.
- Job 7457032, few-shot re-scored with the v5 decoder (`results/fewshot_order_summary.json`, `code/fewshot5.py`): 4 labeled mice IBL 71.6, Allen 82.9; 8 mice IBL 72.3, Allen 84.2 (84.5 with one offset).
- Desktop: `desktop/sexton5.py` decodes v5 placements with decode5. The decoder is chosen per summary from the members' arm (a context variable, so a v4 reading in another thread keeps the v4 decoder), and `v5/decode5.py` with its checksum is recorded among the models. Public IBL demo shard, IBL held out: v5 56.4% within one contact (11 segments; labels 14), v4 48.2%. The studio starts. The models did not change, so nothing was re-exported.
- The desktop's default "Recording span" is "Unknown or partial span", which uses the v4 shape models and the v4 decoder; v5 applies when "Hippocampal window" is chosen.
- VACC temp 746.2 GB before the sweep and 746.3 GB after; sexton_v5 holds 1.5 GB. Queue empty at the end.

### Off target: shanks that miss the hippocampus (2026-12-24, later)

- Why: the v5 decoder trusts the network's call at each contact, so on a shank that misses the hippocampus it may keep short hippocampal runs that the v4 prior smoothed away.
- `code/offsite5.py`, inference only, on the v4 off-target study: public IBL whole shanks (3.84 mm, 192 contacts at 20 um), of which 268 of 271 carry no hippocampal label (89 mice). v4 depth1, v5 mix10 (10 members per split) and v4 shape, held out by source (the IBL split) and by mouse fold (the fold v4 gave each probe). The VACC copy of `engine.py` predates the 24 spectral columns and refuses the 109-column shape bundles, so offsite5 loads bundles through its own copy of the check; the arithmetic is engine's.
- Job 7457154 reproduced v4's own counts with the v4 decoder (depth1 194 / 129 / 49 and 170 / 89 / 36; shape 109 / 53 / 24 and 12 / 6 / 4). Job 7457161 added the order decoder at gains 0.5, 0.25 and 0.1. Probes, of 268, with any hippocampal call / a confident one (probability at least 0.5 on a good contact) / a cell-layer call:

  | Models | Held out | v4 decoder | order 0.5 | order 0.25 | order 0.1 | v5 decoder |
  |---|---|---|---|---|---|---|
  | v4 depth1 | IBL source | 194 / 129 / 49 | 204 / 131 / 60 | 213 / 131 / 72 | 221 / 131 / 88 | 229 / 131 / 109 |
  | v4 depth1 | mouse fold | 170 / 89 / 36 | 179 / 90 / 51 | 188 / 90 / 61 | 199 / 90 / 77 | 205 / 90 / 91 |
  | v5 mix10 | IBL source | 129 / 62 / 18 | 149 / 62 / 34 | 159 / 62 / 50 | 176 / 63 / 55 | 190 / 63 / 62 |
  | v5 mix10 | mouse fold | 89 / 22 / 9 | 98 / 22 / 15 | 108 / 22 / 21 | 120 / 22 / 26 | 130 / 22 / 33 |
  | v4 shape | IBL source | 109 / 53 / 24 | 118 / 55 / 35 | 127 / 56 / 43 | 132 / 56 / 48 | 143 / 56 / 66 |
  | v4 shape | mouse fold | 12 / 6 / 4 | 14 / 6 / 5 | 16 / 6 / 6 | 17 / 6 / 6 | 19 / 6 / 6 |

- Reading: the weaker the prior, the more off-target shanks get a stray hippocampal or cell-layer call. Confident calls barely move (at most 3 more), so the new calls are low-probability runs. The trade-off is smooth: on the tune half (sweep above) order 0.5 gives 84.7 known lab and 65.5 cell recall against 84.9 and 70.5 at gain 0, with about a quarter of the off-target cost.
- v5 as a package in "Hippocampal window" (mix10 with the v5 decoder) against v4 as shipped there (depth1 with the v4 decoder): mouse fold 130 against 170 any, 22 against 89 confident, 33 against 36 cell; IBL source 190 against 194, 63 against 129, 62 against 49. v5 calls hippocampus off target less often than v4 did, except cell layers with IBL held out (13 more probes).
- The shape models with the v5 decoder (job 7457109, bench5 reproduced v4's `cross_shape.json`; `results/shape1.json`, `shapeo.json`): known lab report half 82.7 to 83.6 within-one, cell recall 63.4 to 71.5; Allen held out 71.1 to 71.4, cell recall 44.8 to 52.8. Off target they lose: any hippocampal call 109 to 143 (IBL held out) and 12 to 19 (mouse fold), cell-layer calls 24 to 66 (IBL held out). "Unknown or partial span" is the mode for shanks that may miss the hippocampus, so it keeps the v4 decoder, as `desktop/sexton5.py` already does.
- Results `results/offsite5.json`. VACC temp 746.3 GB.

### Label frames and the label ceiling (2026-12-24, /loop toward 80% across labs)

- Why: the user asked for 80% or more across labs and said a large gap means a flaw somewhere. Re-read the constitution and STATUS first.
- `code/frames5.py` (job 7457472): on every admitted probe, the recording's own landmarks (ripple and unit peaks for the pyramidale centre, theta and hilus landmarks for the fissure side, v3 `sexton.anchors`) against the labelled layers. Landmark minus label, median over mice (+ = the label should move deeper): Allen Visual Coding raw -150 µm (CA1 side) / -190 (dentate side); Visual Behavior -60 / -40; OpenScope -20 / -70; SHIELD 0 / -60; IBL +100 (CA1 detector unreliable there) / +10; Aery Jones 0 / -26; Shuman +10 / -7; Steinmetz -120 / -330. Per-probe spread 40 to 80 µm (MAD).
- `code/relabel5.py`: v3's pre-registered offset table (`v3/atlas_offsets.json`, pinned by sha256 0b9a735f…, written 2026-12-14 before any v4 or v5 run) as a label frame: Visual Behavior 50 µm shallower, Visual Coding raw 150, OpenScope 40; IBL, SHIELD, Steinmetz and the hand-labelled sets stay as published (their two sides disagree or the offset is small). `train5.py --frame physio` trains in it, `bench5.py --frame physio` scores in it.
- Jobs 7458051 (phys10 on f2 to f4, phys10r seeds 3 to 9 on every split, few-shot pf) and 7458052 (benchmarks). 10 seeds, v5 decoder, within one contact (within 40 µm):

  | Models, frame scored | Known lab, report | IBL, report | Allen, report | Known lab, all | IBL, all | Allen, all |
  |---|---|---|---|---|---|---|
  | v5 mix10, published | 85.4 | 63.7 | 75.7 | | 64.0 | 74.9 |
  | phys10, physiological | 84.4 (86.1) | 68.3 (74.1) | 77.6 (78.8) | 84.3 (86.0) | 69.1 (75.0) | 76.9 (78.1) |
  | phys10, published | 77.9 | 68.3 | 75.7 | 78.1 | 69.1 | 74.9 |

  Known lab by source, all mice, physiological frame: Visual Behavior 91.1, OpenScope 80.8, SHIELD 83.7, Visual Coding raw 75.0 (81.4), IBL 75.7 (81.5). Training in the physiological frame lifts IBL held out by 5 points on IBL's own published labels (Allen labels moved to the physiology no longer teach the Allen frame).
- Few-shot in the physiological frame (labeled mice per held-out source, three draws, all remaining mice): 4 mice IBL 72.5 / 73.5 / 70.4, Allen 82.7 / 81.2 / 82.2; 8 mice IBL 73.7 / 72.6 / 70.8, Allen 82.8 / 83.5 / 83.4. Zero-shot on the same probes: IBL 69.0 to 69.7, Allen 76.2 to 76.7.
- Error anatomy, phys10, tune half (`code/confuse5.py` c_phys10, `code/show5.py`, `code/diag5.py` d_phys10):
  - 88% of IBL misses and 82% of Allen misses lie within 100 µm of a labelled boundary; gross misses are few.
  - IBL held out: decoded boundaries sit 60 to 80 µm deeper than IBL's labels at the cortex and CA1 (median, MAD 40), 0 to 40 µm at the dentate. On the worst probes cortex and CA1 calls sit 150 to 220 µm deeper while the thalamus boundary agrees within 60 µm. The ripple landmark sides with the calls: pyramidale centre minus ripple peak, median absolute 30 µm for the calls and 90 µm for the labels (64 probes).
  - Allen held out: boundary offsets centred on zero (MAD 40 µm). Five Visual Behavior probes are called "other" across the whole hippocampus (low confidence).
  - No probe is stored upside down (`code/flip5.py`: every probe read reversed as well; only two oblique IBL probes score better reversed, both badly).
  - `code/calib5.py`: one offset, or one above and one below the fissure, measured on 4 or 8 labelled mice, adds at most 2 points (IBL 69.2 to 71.2 with 8 mice and two offsets; Allen nothing). What remains is per probe.
- `code/ceiling5.py` (labels only): a perfect placement, scored against labels each moved along the probe by N(0, sigma²), gets within one contact (within 40 µm): IBL sigma 50 µm 86.6 (92.8), 80 µm 77.1 (84.3), 100 µm 71.3 (78.4); Visual Coding raw 86.5, 75.3, 68.3; Visual Behavior 93.5, 84.0, 77.5. With per-probe registration error of 80 to 100 µm on 20 µm probes the ceiling is 71 to 77%.
- Selecting probes by the model's mean top probability (one seed; correlation with within one 0.5 to 0.6): keeping the most confident 80% lifts IBL 68.1 to 73.8 and Allen 74.7 to 77.9.
- Reading: training sources whose labels follow the physiology move new-lab scores a little; the rest of the gap on IBL and Visual Coding raw is the per-probe disagreement between atlas registration and the recording's own physiology, which no reader of the signal (model or person) can recover. Even with 200 IBL probes in training, new IBL mice score 75.7%.
- Note: runs of job 7458051 started after 06:41 record the train5.py digest of the version with `--omit` (uploaded while the job ran); the code that executed differed only by that unused option.

### Sweep 11 and label trust (2026-12-24, /loop tick 2)

- Jobs 7458353 (gpu-debug, 48 runs) and 7458354 (bench). Tune splits, physiological frame, MixStyle 1.0, seeds 0 to 2, v5 decoder. Reference is phys10 seeds 0 to 2 (`phys10o`). Within one contact (within 40 µm):

  | Arm | Known lab, tune | IBL, tune | IBL, all mice | Allen, tune | Allen, all mice |
  |---|---|---|---|---|---|
  | phys10o (reference) | 83.8 (85.6) | 71.7 (78.0) | 69.2 (75.3) | 74.9 (76.2) | 76.1 (77.4) |
  | **pns: Steinmetz left out of training** | **84.2 (86.0)** | **75.7 (81.7)** | **72.5 (78.6)** | **75.7 (77.0)** | **77.5 (78.8)** |
  | pls1: latent per-probe label shift ±1 token | 83.0 | 71.0 | 68.7 | 74.6 | 76.1 |
  | pls2: ±2 tokens | 81.7 | 70.1 | 67.3 | 74.1 | 75.5 |
  | pls2h: ±2 tokens, higher cost | 82.5 | 70.5 | 67.8 | 74.2 | 75.8 |

- Reading: the latent shift lets training ignore the labels' ±40 to 80 µm wobble and costs everywhere; dropped. Leaving Steinmetz (43 probes) out of training lifts IBL held out by 3 to 4 points and Allen by about 1. Steinmetz's labels sit 120 µm (CA1) and 330 µm (dentate) from its own landmarks (frames5), so it was teaching wrong boundaries.
- Job 7458584, each seed alone (tune half, pns against phys10, same seed): known lab 84.1 / 83.4, 84.0 / 83.4, 83.0 / 83.5; IBL 75.5 / 71.7, 75.0 / 70.6, 75.9 / 70.4; Allen 74.3 / 73.2, 75.0 / 73.2, 74.8 / 73.6. The new-lab gains hold on all three seeds (constitution 8.3); known lab moves within noise (+0.3 on average). **Kept: Steinmetz stays out of training.** Seeds 3 to 9 on every split and seeds 0 to 2 on f2 to f4: job 7458587, bench 7458588. Few-shot on this base (4 and 8 mice, 3 draws) and a leave-one-source-out sweep (each other training source left out in turn, IBL or Allen held out, 3 seeds): one job, 7458646, benches 7458647 and 7458648.
- `train5.py --clean <um>` (new): leaves out of training any atlas-labeled record whose labels sit more than that far from its own landmarks (frames5, in the training frame); author (tier A) layers are always kept. Job 7458585, bench 7458586, Steinmetz out in both, tune half (known / IBL / Allen; IBL and Allen all mice): clean 150 µm (16% of records out) 83.6 / 76.6 / 74.9; 72.1 and 76.0. Clean 100 µm (22% out) 82.5 / 74.8 / 74.0; 71.3 and 75.2. Against pns 84.2 / 75.7 / 75.7; 72.5 and 77.5. Dropped: the off-landmark records still teach the rest of the shank.
- Decoders aimed at the metric (job 7458636, run from a copy of the code in `sexton_v5/code_c` so that no training job saw a changed folder): `decode5.py` modes "mbr" (the path that maximizes the expected number of contacts within one contact of the label, each layer's chance taken as its largest probability within one contact) and "mbrlog". On pns, tune half: known lab 83.5 against 84.2, IBL and Allen unchanged, cell recall 71 to 57. Dropped; the v5 decoder stays. The default modes behave exactly as before.
- `code/trust5.py` (diagnostic, inference results only): each scored probe grouped by its labels' agreement with its own landmarks (agree: both sides within 100 µm; gross: a side more than 150 µm away). phys10, 10 seeds, report half, physiological frame:

  | Protocol | Every probe | Labels agree with physiology | Gross disagreement |
  |---|---|---|---|
  | Known lab | 84.4 (86.1), 541 | 89.8 (91.0), 302 | 75.8 (78.0), 167 |
  | New lab IBL | 68.3 (74.1), 69 | 80.5 (86.5), 21 | 61.8 (67.1), 39 |
  | New lab Allen | 77.6 (78.8), 472 | 82.3 (83.4), 281 | 69.3 (70.5), 128 |

  With Steinmetz out (pns, 3 seeds, all mice): IBL 72.5 every probe, 83.5 (89.4) where labels agree; Allen 77.5 and 82.5 (83.7).
- Caveats: the landmarks are our own detectors (constitution 3.4: never ground truth), so the split is a diagnostic for the user's choice of yardstick, not a protocol. On long oblique IBL shanks the CA1 detector sometimes locks onto the wrong structure (values of 1,000 µm or more), so "gross" mixes bad labels and detector failures. Where all three landmarks agree with each other they side with the calls (for example IBL DY_018, probe a6fe3779: the ripple, theta and hilus landmarks sit 550 to 800 µm below the labeled pyramidale, fissure and hilus; the calls sit 20 to 140 µm from them).
- Allen Visual Coding raw is the weakest held-out source (61 to 62 every probe, 66 to 68 even where labels agree), against 85 for Visual Behavior. Its boundaries are centered (median 0, MAD 60 to 80 µm on the tune half), so the gap is spread per probe, not a frame offset.

### "pns": Steinmetz out, 10 seeds (2026-12-24, /loop tick 2)

- Job 7458587 (58 runs) and bench 7458588 (`results/pnsall.json`, `pnsallpub.json`). Physiological frame, v5 decoder, 10 seeds per split. Within one contact (within 40 µm):

  | Protocol | Report half | All mice | phys10 report (same frame) | Paired, report |
  |---|---|---|---|---|
  | Known lab | 84.7 (86.4) | 84.6 (86.3) | 84.4 (86.1) | +0.31 (0.12 to 0.52) |
  | New lab IBL | 71.8 (77.7) | 73.0 (78.8) | 68.3 (74.1) | +3.55 (1.43 to 5.82) |
  | New lab Allen | 78.9 (80.1) | 78.0 (79.3) | 77.6 (78.8) | +1.28 (0.59 to 1.96) |

  New lab Allen by source, report half: Visual Behavior 85.8, SHIELD 84.5, OpenScope 74.4, Visual Coding raw 60.4 (68.0). One offset from 4 labeled mice: IBL 71.8 (no gain), Allen 79.0.
- Against the first v5 release (mix10, published frame), IBL held out is scored on identical labels in both frames: 63.7 to 71.8 report half (+8.12, 5.18 to 10.70), 64.0 to 73.0 all mice. In the published frame the new models score Allen held out 76.9 (mix10 75.7, +1.17) and known lab 78.3 (mix10 85.4): models trained in the physiological frame no longer reproduce the Allen pipeline's published offsets, by design. Files `results/paired_pns_vs_phys10.txt`, `paired_pnspub_vs_v5ord.txt`.
- Label trust (trust5, report half): IBL 82.8 (89.0) on the 21 probes whose labels agree with their landmarks, 66.1 on the 39 with gross disagreement; Allen 83.0 (84.2) on 281 and 70.6 on 128. `results/trust_pnsall.json`.

### Few-shot on pns, source ablation, IBL's own experts, window edges (2026-12-24, /loop tick 3)

- Few-shot on the pns recipe (job 7458646, bench 7458647): 4 or 8 labeled mice per held-out source, 3 draws, 3 seeds; scored on the remaining mice against zero-shot pns on the same mice (`results/nf*o.json`, `nzs*o.json`). Mean of draws, within one contact (within 40 µm):

  | Labeled mice | IBL report | IBL all | Allen report | Allen all |
  |---|---|---|---|---|
  | 0 (same mice) | 70.8 to 71.0 (76.8 to 77.0) | 72.4 to 72.5 | 78.7 (79.9) | 77.7 to 77.8 |
  | 4 | 71.5 (77.3) | 73.6 (79.3) | **82.9 (84.0)** | **82.4 (83.5)** |
  | 8 | 71.7 (77.5) | 73.7 (79.5) | **83.9 (85.0)** | **83.5 (84.6)** |

  Allen gains on every draw (+3.2 to +6.0); IBL moves +0.8 on average and goes down on one draw. A few labeled mice teach the Allen pipeline's frame; IBL's labels share no frame a few mice can teach.
- Leave one source out (bench 7458648, tune half, Steinmetz out in all; against pns IBL tune 75.7 / all 72.5, Allen tune 75.7 / all 77.5): Visual Coding raw out IBL 75.5 / 73.6; OpenScope out 76.9 / 72.2; SHIELD out 76.2 / 71.9; Visual Behavior out 73.4 / 71.1; Aery Jones out IBL 76.6 / 74.1, Allen 74.7 / 76.2; IBL aggregate out Allen 76.6 / 77.9; Shuman out IBL 75.6 / 72.6, Allen 75.1 / 77.0. No other source behaves like Steinmetz (none gains on both halves); nothing else is dropped.
- Decoder "orderboth" (`decode5.py`, the training layer order allowed in either direction, for shanks that meet the layers from below; bench 7459597): identical to the v5 decoder on every protocol (`results/pnsboth.json`). Dropped.
- IBL's own experts against each other (`code/ibl_alignments5.py`, `code/humans5.py`, `results/ibl_experts_vs_experts.json`). IBL keeps every alignment of every insertion: two or more people align the traced histology track to the physiology in IBL's alignment GUI, and one alignment is stored. All alignments of the 290 IBL probes were read from IBL's public database (read-only login). Each other alignment moves the channels along the same track; the stored labels placed at that expert's channel positions are scored with Sexton's rule. No model and no detector of ours.
  - 284 probes, 365 pairs (28 identical copies). Expert against expert: 85.5% within one contact, 89.1% within 40 µm; median shift between two experts 39 µm (quartiles 24 and 82 µm). This matches `ceiling5.py` for 50 µm of label noise (86.6%).
  - The 102 held-out IBL probes: experts 85.2, Sexton 73.5 (report half 84.7 and 72.6).
  - Sexton's score per probe does not follow the experts' agreement (correlation -0.06). Where experts agree at 96.5% (47 probes) Sexton scores 72.5; where they agree below 70% (16 probes), 73.8.
  - Reading: the experts share the traced track and the atlas and can only slide or stretch the layers along it, so their agreement measures how reproducible IBL's labels are, not how close they are to the physiology. On IBL's own convention people agree about 85% of the time. Sexton reads the physiology only, without the track.
- Window edges (`code/edge5.py`, job 7459595; `results/edge_pns.json`). Every probe window was cut 500 µm above and below its labeled hippocampus, so the window edges carry label information. The saved pns networks (5 seeds) were run again with the top or bottom of each window removed (features of the remaining contacts unchanged):

  | Arm | Cut | IBL calls unchanged | IBL within one, full then cut | Allen calls unchanged | Allen within one, full then cut | Pyramidale call moves (IBL / Allen) |
  |---|---|---|---|---|---|---|
  | pns | top 200 µm | 90.0% | 71.3 then 70.4 | 91.0% | 75.7 then 74.3 | +20 / -20 µm |
  | pns | top 400 µm | 79.3% | 71.2 then 66.5 | 86.0% | 74.3 then 71.3 | +40 / -40 µm |
  | pns | bottom 400 µm | 87.6% | 70.8 then 68.7 | 85.1% | 77.1 then 75.7 | 0 / -20 µm |
  | pcr5 (crop 0.5, 600 µm) | top 400 µm | 91.0% | 69.0 then 66.6 | 93.1% | 73.4 then 72.7 | +20 / -20 µm |
  | pcr9 (crop 0.9, 1,000 µm) | top 400 µm | 96.1% | 66.8 then 66.0 | 95.0% | 71.9 then 70.9 | 0 / -20 µm |

  - `train5.py --crop p --cropmax um` (new): random cuts off each window edge during training. Job 7459598, bench 7459599, tune half (known / IBL tune / IBL all / Allen tune / Allen all): pcr5 82.7 / 74.0 / 71.3 / 76.1 / 77.2; pcr9 80.1 / 71.4 / 69.7 / 74.4 / 75.6; pns 84.2 / 75.7 / 72.5 / 75.7 / 77.5. Not kept.
  - Reading: the networks partly place layers from where the window edges sit. Once the top 400 µm is cut, all three arms score the same on IBL (66.0 to 66.6), so about 2 to 5 points of pns's held-out score on IBL come from windows cut around the labels. Two of the ten worst IBL probes begin inside the hippocampus (the shank's top contact in CA1: 30ac1320, 82765a73) and the network calls cortex there. The edge cue is fair only when a user's window is placed the same way (hippocampus with about 500 µm above and below), which is how "Hippocampal window" is meant to be used; for windows placed otherwise the numbers above are the better guide.
- Job 7459650, bench 7459651 (`results/ptio.json`, `xibo.json`, `pnspcr5o.json`), tune half unless marked, within one contact (within 40 µm):
  - `train5.py --tshift ibl:90:26.25` (new; IBL's training labels moved to its own landmarks' frame, CA1 side +90 µm and dentate side +26 µm, the tune-half medians of frames5; evaluation labels untouched): known lab 83.1 (pns 84.2); Allen held out 67.9 tune, 70.1 all mice (pns 75.7 and 77.5). Dropped. With IBL's published labels in training, Allen held out is centred on Allen's physiological-frame labels; moving IBL's labels 90 µm deeper moves the Allen calls with them. IBL's published frame and the Allen physiological frame agree with each other; what our landmarks see on IBL is per probe.
  - IBL left out of training (Allen held out): 66.3 tune, 67.2 all mice. IBL is the main atlas-labelled Neuropixels source when Allen is held out; without it the Allen score falls 10 points.
  - pns seeds 0 to 2 averaged with pcr5: known lab 83.5; IBL 75.1 tune, 72.5 all; Allen 76.5 tune, 77.9 all. Against pns alone (84.2; 75.7, 72.5; 75.7, 77.5) no gain. Not kept.
### Our IBL reading, coordinates, label quality, dead rows (2026-12-24, /loop tick 4)

- Is our IBL reading right? `code/dumpx5.py` (job 7460093) wrote the network's own per-contact band powers for every probe of IBL and the Allen sources; `code/ibldepth5.py` compares them along each IBL probe with IBL's published per-channel features (ephys atlas release 2026_W50, `raw_ephys_features.pqt`), ours slid by -10 to +10 rows (`results/ibl_depth_check.json`, 290 probes). Median correlation at lag 0: theta 0.83 (psd_theta), delta 0.81, 60-95 Hz 0.88 (psd_gamma), 240-300 Hz 0.63 (IBL's AP-band RMS). The best lag is 0 for the most local measures (AP RMS: 180 of 290 probes at 0, 78% within one row; gamma: median 0). Our rows sit at the depths of IBL's channels; there is no channel or depth error in our IBL data.
- Coordinates as a prior (`code/blend5.py`, job 7460027, `results/blend_pns.json`): the v4 coordinate study ported to pns and the v5 decoder. Per IBL probe the atlas along the insertion's micro-manipulator record (IBL's Needles transform as v4 verified; Planned if no record; all 290 probes had one) is slid on v4's grid (±300 µm across, ±600 µm along) and, in the "s" arms, also stretched 0.84 to 1.16, weighted by agreement with the pns contact probabilities, blended and decoded. No histology track, alignment or label enters a prediction. The recorded path sits 484 µm (median) from the traced positions; sliding it brings that to 361 µm. Within one contact (within 40 µm), new lab IBL:

  | Arm | Tune | Report | All mice |
  |---|---|---|---|
  | pns (signals only) | 75.3 (81.2) | 71.8 (77.7) | 73.0 (78.9) |
  | Atlas on the recorded path alone | 38.7 | 34.6 | 35.9 |
  | Atlas slid to the signals (stretched) | 70.4 | 68.3 | 69.0 |
  | Blend 0.7 signals + 0.3 atlas (best on the tune half) | 76.6 (82.5) | 72.8 (78.6) | 74.1 (79.9) |
  | Blend 0.85 | 76.3 | 72.5 | 73.8 |

  Known lab IBL (folds), report: pns 75.0 (80.7), blend 0.7 75.6 (80.9), blend 0.85 75.9 (81.5). Coordinates add about one point; inside a window cut around the hippocampus the recorded path is too far from the track to carry the layers. Kept as an option only (needs the insertion's coordinates), not in the headline.
- Do IBL's labels agree with IBL's own physiology? `code/ibltheta5.py` (`results/ibl_theta_check.json`), nothing of ours: theta power is largest near the hippocampal fissure, so the depth of the largest psd_theta in IBL's own features is compared with the fissure in IBL's labels. On 130 IBL probes with a labelled fissure the median distance is 90 µm; 70% within 150 µm, 11.5% beyond 300 µm. Our theta landmark sits 40 µm (median) from IBL's theta peak. Sexton's new-lab score falls with the disagreement (Spearman -0.41; against IBL's expert-to-expert agreement it was -0.06). New lab IBL, report half: every probe 73.4 (79.4) on the 67 with a fissure; IBL's theta peak within 150 µm of IBL's fissure (52 probes) **80.0 (86.2)**; 150 to 300 µm 60.4; beyond 300 µm 35.4. Where IBL's and our theta peaks agree with each other (the peak is unambiguous), probes that fail score 43.6 (8 probes) and probes that pass 80.3 (45): there the labels, not the recordings, are off.
- The same rule for every source (`code/qc5.py`, `results/label_qc.json`): the 5-11 Hz power peak of the network's own input against the fissure of the labels in the scored frame, pass within 150 µm (100 and 200 µm shown for robustness). pns, report half, within one contact (within 40 µm):

  | Protocol | Every probe | Pass 100 µm | Pass 150 µm | Pass 200 µm | Fail 150 µm |
  |---|---|---|---|---|---|
  | Known lab | 84.7 (86.4), 541 | 89.0 (90.5), 388 | 87.7 (89.3), 454 | 86.8 (88.5), 482 | 68.9, 80 |
  | New lab IBL | 71.8 (77.7), 69 | 81.7 (87.9), 47 | 79.6 (85.7), 56 | 78.2 (84.4), 60 | 42.1, 11 |
  | New lab Allen | 78.9 (80.1), 472 | 83.2 (84.2), 341 | 81.9 (83.0), 398 | 80.8 (82.1), 422 | 61.6, 69 |

  New lab Allen by source at 150 µm: Visual Behavior 87.0, SHIELD 86.8, OpenScope 79.7, Visual Coding raw 63.1 (70.7). Visual Coding raw stays weak on labels that pass, so it is not only label noise there.
- Dead rows: on the 20 µm raw-LF sources a reference channel (no neural signal) is averaged into some rows, which then dip in every band: Visual Coding raw (phase 3a) rows at channels 30, 84, 104, 158, 178, 232 dip in 49 to 82% of probes; IBL phase 3A rows at the 3A reference channels (188, 226, 264, 340 ...) in 24 to 42%; IBL NP1 rows holding channel 191 in about 40%. Allen's NWB LFP leaves reference channels out (0.05 to 0.1% of rows dip). `code/repair5.py` finds dead rows from the band powers alone (one row below both neighbours by more than 0.5 in at least 4 of 7 bands, dense probes only) and replaces their tokens with the neighbours' mean. Inference only on the pns networks (job 7460109, `repair_pns.json`): Visual Coding raw new lab 60.4 to 61.4 (72 probes with 5.75 dead rows each), IBL and known lab unchanged (calls 94 to 99% unchanged). Retraining with repaired rows (`train5.py --repair`, arm prp, job 7460112, bench 7460113, `results/prpo.json`), tune half, 3 seeds, against pns: known lab 84.2 (84.2); IBL 75.8 tune, 72.9 all (75.7, 72.5); Allen 76.2 tune, 77.8 all (75.7, 77.5); Visual Coding raw new lab 65.8 tune (64.8). Small and within seed noise. Seeds one by one (bench 7460132, prp against pns, same seed, tune half): known lab -0.1, -0.1, +0.2; IBL -0.5, -0.5, +1.6; Allen +0.3, 0.0, +1.1. The gain does not hold on all three seeds (constitution 8.3), so `--repair` is not kept; it stays available.
- Labels that pass the theta check and coordinates together (IBL's own theta, 150 µm; blend 0.7 as chosen above): new lab IBL report 80.0 (86.2) signals only, 81.4 (87.4) with coordinates; tune 79.4 and 80.9.
- Reading for the user's yardstick: on every probe, IBL held out cannot reach 80% within one contact from signals: about a fifth of IBL's held-out probes carry labels that IBL's own theta profile contradicts by more than 150 µm, and Sexton follows the physiology there. On the probes whose labels pass, Sexton scores 80 (IBL) to 82 (Allen) within one contact and 83 to 86 within 40 µm in labs it never saw, and 88 to 89 in known labs.

### Visual Coding raw was read in the wrong channel order (2026-12-24, /loop tick 5)

- Why: the dead rows of tick 4 sat at channels 30, 84, 104, 158, 178 and 232 on Visual Coding raw, which are not the phase 3a reference channels (36, 75, 112, 151, 188, 227, ...), while IBL's phase 3A probes dip at the right ones. Visual Coding raw was also the one held-out source that stayed weak on labels that pass the theta check (63%).
- `code/vcraw_chan5.py` reads a few seconds of each public `lfp_band.dat` (nothing of ours). In 9 sessions spread over the dataset, the ten silent columns are always 30, 85, 104, 159, 178, 233, 264, 307, 338 and 381. These are exactly the ten 3a reference channels if each block of 24 channels is stored as its 12 even channels and then its 12 odd channels (column 24b + k holds channel 24b + 2k, column 24b + 12 + k holds 24b + 2k + 1). In the 150-600 Hz band, 92% of brain channels have their most correlated partner within 3 channels under that order, against 46% in file order (median offset 2 against 11).
- v3 read column c as channel c (`v3/sexton/sources/allen.py`, RawDatReader). v3's own check (`v3/tools/check_vc_raw.py`) compared whole-probe power profiles, which a scramble inside 240 µm blocks hardly changes. So in v3, v4 and v5, every Visual Coding raw row averaged contacts up to 120 µm apart, and each 240 µm of shank was read as two squeezed copies of itself: the 40 µm token grid saw rows 0, 4, 8, 0, 4, 8 of every block. The labels are per physical channel and were right; the signals under them were not. Visual Coding raw has 246 admitted records (all read from the raw file).
- `code/vcfix5.py` reads the same 48 windows each v4 token used (same source start times) again from the public file, averages the right columns per row, applies v3's own resample and notch (`sexton_v3/code/v3/sexton/prep.py`, loaded by path) and v4's features. Check (job 7461832): in the old order it reproduces v3's stored windows (correlation 0.999995, relative RMS 0.15%) and v4's tokens (correlation 0.99999997, largest difference 0.003). Job 7461841 wrote the right-order tokens for all 246 records to `sexton_v5/store/vcfix` (5.9 GB with the windows; ledger complete; new tokens correlate 0.80 with the old ones, median). `train5.py --vcfix` swaps them in before any label frame, checking digests and that depth, labels and bad flags match each record.
- Against Allen's own processing (`code/vcraw_nwb5.py`, `results/vcraw_nwb_check.json`): Allen's ecephys-cache LFP NWB names each channel by its probe channel number. Fine structure of per-channel band power along the probe (running median of 9 channels removed), NWB against the raw file, two probes: file order -0.19 to 0.04 in five bands; 24-block order 0.35 to 0.95 (delta 0.94 and 0.95, theta 0.85 and 0.78). On the 40 µm token grid the depth profiles of Visual Coding raw went from rough to as smooth as IBL's (lag-1 autocorrelation of detrended 22-300 Hz power on even rows: -0.03 before, 0.40 after; IBL 0.35).
- Arm pvf (pns recipe with `--vcfix`; job 7461859, bench 7461860, `results/pvfo.json`), tune half, 3 seeds, against pns: known lab 84.0 (84.2), IBL 75.8 (75.7), Allen 75.8 (75.7). By seed: known lab -0.4, -0.5, +0.1; IBL -0.8, 0.0, -1.1; Allen +0.1, +0.2, 0.0. By source, held-out Visual Coding raw 62.1 before and after (calls changed on many probes, in both directions); known-lab Visual Coding raw 77.9 to 76.7 (f0) and 76.5 to 76.2 (f1).
- Reading: the inputs were wrong and are now right, but the score does not move because Visual Coding raw is limited by its labels. Theta peak minus labeled fissure, published frame (`code/vcqc5.py`, `results/vcraw_qc.json`): Visual Coding raw median -170 µm after the fix (-190 before), MAD 100, IQR 200 µm; Visual Behavior -20, MAD 40, IQR 80; OpenScope -60, MAD 80; SHIELD -20, MAD 80; IBL +10, MAD 60. The pre-registered -150 µm frame offset for Visual Coding raw still fits; its per-probe scatter is two and a half times Visual Behavior's.
- Parity reading (`code/parity5.py`, inference only, job 7461891, `results/parity_pnst.json`): on 20 µm probes the 40 µm grid reads every second contact; the same networks run again with the first contact removed read the other half, and the two probability maps are averaged before decoding. pns, 3 seeds, tune half: known lab 84.25 to 84.42, IBL 75.71 to 75.93 (report 70.96 to 71.30), Allen 75.74 to 76.18 (report 78.43 to 78.86). Small, the same sign everywhere.
- Allen held out by dataset (pns, all mice): Visual Behavior 84.0, OpenScope Predictive Processing 81.8, SHIELD 81.7, OpenScope Vision2Hippocampus 79.7, Loop 70.4, Illusion 69.6, Barcoding 69.6, Cross-Species 67.8, Visual Coding raw 62.1. Every OpenScope set has smooth depth profiles (0.56 to 0.62), so no other source shows a reading scramble.
- Arm pvfp (pvf plus `train5.py --parity`: each 20 µm training record also read on its other half of contacts, masses kept; job 7462300, bench 7462301, `results/pvfpo.json`), tune half, 3 seeds: known lab 83.7, IBL 76.1 (report 70.6), Allen 76.0 (report 78.5); by seed known lab 83.3 / 83.7 / 83.2, IBL 76.8 / 75.4 / 75.1, Allen 74.7 / 75.2 / 74.8. Against pvf (84.0, 75.8, 75.8) inconclusive; not kept.
- Parity reading on pvf and pvfp (jobs 7462302, 7462303): pvf known lab +0.25, IBL -0.39 tune and -0.19 report, Allen +0.17 and +0.21; pvfp known lab +0.27, IBL +0.64 and -0.54, Allen +0.12 and +0.01. Noise level; not kept.
- `bench5.py` now also reports within two contacts (`within2`, `w2=`; constitution 1.3 lists it). pns re-scored (job 7462314, `results/pnsall2.json`), 10 seeds, physiological frame, report half, within one / within two / within 40 µm: known lab 84.7 / 90.0 / 86.4; IBL held out 71.8 / 77.7 / 77.7 (on 20 µm rows two contacts are 40 µm); Allen held out 78.9 / 85.5 / 80.1. By source, Allen held out within two: Visual Behavior 91.5, SHIELD 90.1, OpenScope 82.9, Visual Coding raw 68.0. Known lab IBL (IBL mice in training): 75.0 / 80.7 / 80.7.
- s19 (job 7462312, bench 7462313, `results/pvfall.json`): pvf on every split with 10 seeds. Within one (within two, within 40 µm), pvf against pns: known lab report 83.8 (89.3, 85.6) against 84.7 (90.0, 86.4); IBL report 70.3 (76.4) against 71.8 (77.7), tune 75.8 against 75.3; Allen report 78.9 (85.5, 80.2) against 78.9 (85.5, 80.1). Known lab by source, report: Visual Coding raw 71.6 against 73.7, IBL 73.8 against 75.0, Visual Behavior 91.7 against 92.3. With the right channel order Visual Coding raw scores lower even among its own mice: its labels sit 170 µm (MAD 100) from its theta peak, and the scrambled rows had blurred the physiology that disagrees with them. Reading: the right inputs make Visual Coding raw's label noise a stronger teacher. pvf stays the base for new arms (correct inputs); pns stays the quoted reference until an arm beats it.

### Which inputs carry across labs (2026-12-24, /loop tick 5, continued)

- Why: on IBL held out the decoded boundaries sit 60 to 80 µm deeper than IBL's labels from the cortex through the fissure (c_phys10) and IBL's own ripple and unit peaks sit about 100 µm below its labeled pyramidale (frames5), while Allen's sit on theirs; yet IBL's labels in training teach Allen held out correctly (tshift). So some inputs relate to the layers differently in IBL's recordings. In v4, adding event and gamma features lowered IBL held out by 4 to 9 points while raising Allen by about 1 (`v4/results/cross_events.json`, `cross_gamma.json`).
- `train5.py --dropband`, `--dropfeat` (token columns set to 0 for training and evaluation) and `--banddrop p` (training only: each band of each sampled probe removed with probability p, after MixStyle). Sweep s21 from a copy of the code (`sexton_v5/code_d`, so the running s19 job keeps its code digest): pvf with one band removed (db0 delta, db1 theta, db2 beta, db3 slow gamma, db4 fast gamma, db5 ripple, db6 240-300 Hz, db56 both fast bands), the signed phase features removed (df58), the spatial-derivative and CSD features removed (df12), band dropout 0.2 (bd20). Splits f0, f1, IBL, Allen, seeds 0 to 2. Jobs 7462356 (train), 7462357 (bench). Reference pvfo: known 84.0, IBL 75.8, Allen 75.8 (tune).
- s21 result (`results/db*o.json`, `df*o.json`, `bd20o.json`), tune half, 3 seeds, known / IBL / Allen against pvf 84.0 / 75.8 / 75.8: delta removed 84.0 / 76.7 / 76.2; theta removed 84.2 / 75.7 / 76.7; beta 84.2 / 76.1 / 75.7; slow gamma 84.1 / 75.8 / 75.8; fast gamma 83.7 / 75.8 / 76.1; ripple 84.2 / 75.8 / 76.0; 240-300 Hz 83.8 / 75.5 / 75.9; both fast bands 83.6 / 74.8 / 75.6; signed phase removed 83.4 / 74.8 / 75.4; spatial derivatives removed 83.8 / 75.3 / 75.9; band dropout 0.2 83.3 / 76.7 / 76.2. Every change is within about a point. No band carries the lab difference (not the ripple band either), and the evidence is redundant across bands: the network reads the shape of the depth profile in all of them. The signed phase features are the only group whose removal costs everywhere. Nothing kept.
- `code/statemix5.py` (job 7462361, from `sexton_v5/code_x`, `results/statemix5.json`): theta/delta (v3 windows.npz) of the 48 windows each token used, by source. Median over records of the record median (share of windows above 1):

  | Source | Token windows | All 160 stored windows |
  |---|---|---|
  | IBL | **0.27 (36%)** | 1.14 (43%) |
  | Visual Coding raw | 1.04 (51%) | 8.38 (58%) |
  | OpenScope | 2.56 (54%) | 2.89 (54%) |
  | Visual Behavior | 5.94 (81%) | 19.28 (80%) |
  | SHIELD | 13.3 (77%) | 16.6 (76%) |
  | Aery Jones | 7.3 (72%) | 5.7 (68%) |

  IBL's tokens are mostly quiet, delta-dominated windows (head-fixed task, no running); Visual Behavior's and SHIELD's mostly theta (running). Every token averages its 98 s regardless of state, so the same layer gives different profiles in the two labs (theta peaks at the fissure, sharp waves and ripples in radiatum and pyramidale). MixStyle equalizes each feature's mean and spread per probe, not the shape of its depth profile.
- `code/retoken5.py`: tokens from other windows of the same records. `--mode state`: the 24 highest and 24 lowest theta/delta windows of each record's non-overlapping windows (blocks theta, theta, quiet, quiet), so every token mixes the two states half and half. `--mode next`: the 96 windows after the token's own (sets 2 and 3, for 294 s per record). Visual Coding raw is read again from the public file in the right channel order. Check (job 7462365): rebuilding each token's own 48 windows reproduces the v4 tokens (and the vcfix tokens) for every source, correlation 0.99999998, largest difference 0.002 (float16). Builds: jobs 7462389 (state, 2,853 of 2,853) and 7462390 (next: 3 sets for 2,830 records, 2 for 23). `train5.py --retoken state` and `--more` read them (digests checked). Arms on the pvf recipe, trained on `nvgpu` (H200; `--exclude=r6node[01-06]`, whose GPUs the cu126 torch cannot use): pst (state tokens; job 7462412, bench 7462413, `results/psto.json`) and pmr (all three sets, 294 s per record; job 7462415, bench 7462416, `results/pmro.json`).
- Tune half, within one contact (within 40 µm), 3 seeds together:

  | Arm | Known lab | IBL tune | IBL report | Allen tune | Allen report |
  |---|---|---|---|---|---|
  | pvf (reference) | 84.0 | 75.8 | 70.0 | 75.8 | 78.4 |
  | pns (reference) | 84.2 | 75.7 | 71.0 | 75.7 | 78.4 |
  | **pst: state-balanced tokens** | **84.5 (86.3)** | **76.0 (81.9)** | 71.4 (77.4) | **77.6 (78.9)** | 79.0 (80.3) |
  | **pmr: three times the windows** | **84.7 (86.5)** | **76.4 (82.5)** | 70.9 (76.9) | **77.6 (78.8)** | 79.1 (80.3) |

  Seed by seed against pvf, same seed (known / IBL / Allen, tune): pst +0.7 / +1.3 / +2.1, +0.8 / +0.2 / +1.6, +0.8 / +1.2 / +1.7; pmr +1.0 / +1.3 / +1.6, +0.7 / +1.0 / +1.5, +0.7 / +0.7 / +1.5. Both gains hold on every seed and every protocol (constitution 8.3). Against pns, same seed, pst +0.3 / +0.5 / +2.2, +0.3 / +0.2 / +1.8, +0.9 / +0.1 / +1.7. The report half moves less on IBL (69 probes).
- Reading: what the windows hold matters. Balancing the brain state of each token (same data amount) and tripling the data (state mix as recorded) each lift Allen held out by about 1.8 points and the other protocols by about 1. Next: both together (72 theta and 72 quiet windows per record, `--per 72`, build job 7462554, arms pst72 and pstc72, job 7462557, bench 7462558) and the two states as separate columns (`--retoken statecat`: each token row holds [theta values | quiet values | bad flag], 169 columns, with `views_cat` applying v4's training views to both halves alike and MixStyle over both; arm pstc, job 7462555, bench 7462556).
- pstc (states as separate columns), tune half, 3 seeds: known lab 84.5, IBL 74.1 (report 69.9), Allen 77.0 (report 78.0); by seed IBL 74.4 / 73.7 / 73.7 against pst 76.0 / 75.2 / 76.0. Keeping the states apart lets the network learn state-specific profiles, and IBL's theta windows (its mice hardly run) do not look like the other labs' theta. Dropped; the balanced mean (pst) carries across labs better.

### The 72-window build kept only theta (2026-12-24, /loop tick 5, continued)

- Found while the pst72 arm ran: v4's `features.stream_blocks` stops after 4 blocks (98.304 s, v4's cap), and `retoken5.py` passed all of a record's windows to it in one call. The `--per 24` state tokens (48 windows) and the next-window sets (48 each) were complete, but the `--per 72` build (job 7462554, 144 windows, theta first) kept only its first 48 windows, all of them theta. The statecat72 arm failed on it ("state token without quiet blocks"); pst72 (job 7462557) trained on it before I stopped the job.
- Fixed in `retoken5.py`: the windows go to `stream_blocks` 48 at a time (each block uses only its own 12 windows, so this equals one uncapped stream; checked locally on 144 synthetic windows, largest difference 0, and the 48-window tokens are bit for bit those of the single call), a token must hold 2 × theta windows / 12 blocks or `train5.py` refuses it, and for more than 4 blocks the states alternate (theta 0, quiet 0, theta 1, quiet 1, ...) because v4's pack shows blocks 0 to 3 as the single-block training views. `--retoken statetheta72` and `statequiet72` keep only one state of the same build.
- Kept for the record, not used further: the capped build is `store/retoken/state72_capped` and its runs `store/runs/pth72` (theta only, 48 windows chosen among the 72 highest theta/delta). Bench 7463718 (`results/pth72o.json`), tune half, 3 seeds: known lab 84.6, IBL 76.4 (report 71.1), Allen 76.8 (report 78.5); by seed Allen 75.8 / 75.0 / 75.5 against pst 76.5 / 76.8 / 76.5. Theta-only windows beat the record's first 48 windows (pvf: Allen 75.8) but not the balanced mix.
- Rebuild with the fix: job 7463719 (state72), then arms pst72 (both states, 144 windows), pqu72 (the 72 quiet windows only) and pthe72 (the 72 theta windows only) in one training job (7463720, nvgpu) and bench 7463721.
- Where the IBL misses are now (`code/confuse5.py`, all IBL mice, 3 seeds; `results/c_pvf.json`, `c_pst.json`, `c_pmr.json`, `c_pth72.json`): with Steinmetz out of training, the decoded IBL boundaries sit within 20 µm of IBL's labels at the median (cortex/white matter +20, oriens/pyramidale 0, pyramidale/radiatum +20, radiatum/lacunosum 0, lacunosum/molecular 0, molecular/granule -20, white matter/thalamus -40), against +60 to +80 µm from the cortex through CA1 in phys10 (Steinmetz in). The spread per boundary is 40 µm (median absolute deviation) in every arm. So no systematic offset is left on IBL; what remains is per-probe scatter about as large as the median shift between two IBL experts aligning the same probe (39 µm). Within one contact by class on IBL (pst): cortex 91, thalamus 89, radiatum 74, lower molecular layer 70, white matter 66, granule layer 63, upper molecular layer 63, pyramidale 61, oriens 60, lacunosum 59, CA3 56, hilus 48. On Allen held out the boundaries are centered on zero (granule/lower molecular +40).
- Label source, for the record: IBL's and the Allen pipeline's own channel tables name CA1 as one region ("CA1"; the 2017 CCF annotation has no CA1 layers, while the dentate has DG-mo, DG-sg and DG-po). v3 (`v3/sexton/labels.py`) labels CA1 oriens, pyramidale, radiatum and lacunosum from each channel's CCF position in the Seahorse laminae (v1 `common.LabelAtlas`). So the CA1 sublayer labels of every atlas source follow the laminar atlas at the registered position, not the probe's own anatomy.

### pst at 10 seeds, ensembles, and where the misses are by track shape (2026-12-24, /loop tick 5, continued)

- pst on every split with 10 seeds (`results/pstall.json`), within one contact (within 40 µm), against pns (`pnsall2.json`) and pvf (`pvfall.json`):

  | Protocol | pst tune | pst report | pns tune | pns report | pvf report |
  |---|---|---|---|---|---|
  | Known lab | 84.56 | 84.02 (85.79) | 84.33 | 84.73 (86.42) | 83.81 |
  | New lab IBL | 76.20 | 70.91 (77.04) | 75.27 | 71.82 (77.70) | 70.29 |
  | New lab Allen | 77.19 | 78.99 (80.22) | 76.38 | 78.87 (80.12) | 78.93 |

  The 3-seed gain of state-balanced tokens holds on the tune half at 10 seeds (+0.2, +0.9, +0.8) but not on the report half (-0.7, -0.9, +0.1). pns stays the quoted reference.
- Ensembles across arms (pst + pvf, pst + pns, pst + pvf + pns; `results/ens_*.json`): every protocol within 0.3 of the single arms. Averaging more models is saturated.
- The theta check (`qc5.py --vcfix`, Visual Coding raw's theta peak now read in the right channel order; `results/label_qc_*_vcfix.json`), report half, labels whose fissure lies within 150 µm of the recording's theta-power peak, within one contact: pns known lab 87.79 (89.38 within 40 µm, 452 probes), IBL 79.55 (85.73, 56), Allen 81.97 (83.10, 396); pst 87.12, 78.85, 82.02; pvf 86.92, 78.20, 82.00. IBL, all mice, pns: 80.32.
- Track shape from each record's own labels (`code/geom5.py`, `store/bench/geom5.json`): "starts inside" (the hippocampus begins within 100 µm of the first labeled contact), "reversed pass" (a dentate run above a CA1 run), "long span" (more than 1,600 µm of hippocampus), "no hippocampus", else "typical". Records: Aery Jones 269 typical, 677 starts inside; Visual Behavior 587 typical, 50 long, 110 none; Visual Coding raw 221 typical, 19 long; IBL 161 typical, 36 starts inside, 10 reversed, 12 long, 71 none; OpenScope 383 typical, 43 long; SHIELD 81 typical, 1 reversed, 5 long; Shuman 10 starts inside; Steinmetz 26 typical, 6 starts inside, 3 long.
- pns (10 seeds), report half, within one contact (within 40 µm), by track shape:

  | Protocol | Typical | Starts inside | Reversed pass | Long span |
  |---|---|---|---|---|
  | Known lab | 86.3 (87.9), 500 | | 20.0, 4 | 71.8, 35 |
  | New lab IBL | 76.6 (82.9), 61 | 49.1, 2 | 18.1, 4 | 55.8, 2 |
  | New lab Allen | 80.2 (81.4), 439 | | | 61.8 (63.3), 33 |

  Every training window enters the dorsal hippocampus from the cortex and leaves it into the thalamus, so the networks have hardly seen other shapes. If the atypical probes scored like typical ones, within 40 µm would be 80 or more in every protocol and Allen within one contact about 80; IBL within one contact would still be about 77. On the worst Allen long-span probes (`show5.py`, `results/show_allen_pns.json`) the labels run 400 to 1,400 µm of CA3 below the dentate (a lateral track through the hippocampus' ventral bend) with thick layers (oblique), and the calls put the lower molecular layer and then thalamus after the dentate with thinner layers. When Allen is held out the only long-span training records are IBL's 12. The worst IBL probes are the reversed passes (dentate on top, CA1 upside down, cortex below: f336f6a4, 1841cf1f, 49c2ea3d, c9fb5e2e), windows that start inside the hippocampus (30ac1320, 82765a73), and large shifts (a6fe3779 and others, where IBL's labels fail the theta check).
- `train5.py --flip p` (new): a share p of training probes read upside down, with the up/down feature columns swapped per band (5 and 6 with 7 and 8, 9 with 10); checked locally against features computed on a reversed probe (largest difference 1.9e-6 away from the window edges). Applied before `--stretch`, which can move the window off the grid's start. s27 (job 7463996, bench 7463997, from `sexton_v5/code_g`; `results/pfl*.json`, `pvfob*.json`), tune half, against pvf decoded in either direction (pvfob; the same networks, seed by seed):

  | Arm | Known lab by seed | IBL by seed | Allen by seed |
  |---|---|---|---|
  | pvf | 83.7 / 83.5 / 83.1 | 74.7 / 74.8 / 74.8 | 74.3 / 75.2 / 74.7 |
  | flip 0.15 | 83.5 / 83.0 / 83.3 | 76.8 / 75.5 / 76.3 | 73.3 / 72.4 / 73.5 |
  | flip 0.30 | 83.0 / 82.5 / 82.6 | 75.3 / 75.5 / 76.2 | 73.0 / 73.0 / 74.0 |

  Flipping doubles the score of IBL's reversed passes (report half 16 to 35, 4 probes) and lifts IBL by about 1.4 on every seed, but costs Allen 1 to 3 points on every seed: its long-span probes fall from 64 to 57 (tune) and its typical probes by 1.3. Crops on top of flips (pfl15c) do no better. Not kept: the up/down cue is worth more on Allen than the reversed passes are on IBL.

### Track-shape fixes, 144-window tokens, depth-scale reading (2026-12-24, /loop tick 5, continued)

- s28 (job 7464066, bench 7464067, from `sexton_v5/code_h`; `results/psx40*.json`, `pgw3*.json`, `pfl05*.json`, `pvf3.json`), tune half, 3 seeds, v5 decoder, within one contact (within 40 µm), against pvf seeds 0 to 2 (pvf3: known lab 84.0, IBL 75.8, Allen 75.8):
  - `--stretch 0.15 --stretchlo 0.40` (new `--stretchlo`: scales from 0.6 to 1.15, so layers often look thicker, as on oblique tracks), psx40: known lab 82.7, IBL 76.1 (report 69.6), Allen 76.4 (report 78.0); Visual Coding raw held out 65.1 to 69.0. Known lab loses 1.3 on every seed.
  - The same on half of the probes (new `--stretchp 0.5`), psx40h: 83.3, 75.6, 76.2.
  - Long-span and reversed-pass training records drawn 3 times as often (new `--geoweight`, from geom5's categories of each record's own labels), pgw3: 83.9, 76.0, 75.5.
  - Flip at 5%, pfl05: 83.8, 75.9, 74.2. Allen loses 2 points at 5% as at 15% (seeds 72.3, 71.7, 73.4 against 74.3, 75.2, 74.7).
  - None kept.
- s25 with the fixed 144-window build (state72 job 7463719, train 7463720, bench 7463721; `results/pst72*.json`, `pqu72*.json`, `pthe72*.json`), tune half, 3 seeds, known lab / IBL / Allen: pst72 (72 theta and 72 quiet windows) 84.6 / 76.2 / 77.6 (report IBL 71.3, Allen 79.0), the same as pst with 48 windows (84.5 / 76.0 / 77.6); the 72 quiet windows only 84.2 / 75.9 / 76.4; the 72 theta windows only 84.5 / 76.3 / 76.6. More windows add nothing once the states are balanced.
- `code/scale5.py` (job 7464305, from `code_i`; `results/scale_pvf3*.json`): the saved pvf networks read every probe with its contact depths multiplied by 0.7 to 1.25. Averaging the scales, or taking the scale whose decoded path is most probable, does not help (IBL tune 75.85 base, 74.87 mean, 73.61 most probable; Allen 75.80, 75.78, 74.98). By scale on typical probes: IBL held out 66.7 (0.7), 74.0 (0.9), 76.0 (1.0), 76.8 (1.1), 76.9 (1.25); known-lab IBL 81.0 at 1.0 and 82.1 at 1.1; Visual Behavior, SHIELD and OpenScope peak at 1.0. IBL's labeled layers sit a little thinner along the shank than the networks place them (about 1 point); Allen's long-span probes score 60 to 62 at every scale, so their loss is not layer thickness.
- s29 (job 7465030, bench 7465031): flip 0.15 on every split with 10 seeds (`results/pfl15all.json`), and averaged with pvf or pns (`ens_pvf_pfl15all.json`, `ens_pns_pfl15all.json`). Report half, within one contact (within 40 µm): pfl15 alone 83.6 / 71.5 / 77.0; pns + pfl15 84.4 (86.2) / 71.6 (77.7) / 78.8 (80.0); pns alone 84.7 (86.4) / 71.8 (77.7) / 78.9 (80.1). The 3-seed IBL report gain of the mixed ensemble (+1.5) does not hold at 10 seeds. Not kept.
- The theta check on the tune half (`qc5.py` now also groups the tune half; `results/qcx_*.json`), labels that pass at 150 µm, within one contact: IBL 82.0 (pvf3), 82.3 (pst), 82.7 (pmr, pst72), 82.5 (pthe72), 82.4 (pvf + flip); Allen 80.0, 81.0, 80.9, 80.9, 79.8, 80.1; known lab 87.5 to 88.0. On the labels that agree with their own recording every arm is within a point of the others.
- Spike counts and IBL's labels (local check, `scratchpad/ibl_spikes.py`, nothing of the model): on 139 IBL probes the row with the most spikes in IBL's own ephys-atlas features (spike_count) inside the labeled CA1 (±100 µm) sits a median 110 µm from the labeled pyramidale center (within 40 µm on 24% of probes). Like the theta peak (90 µm from the labeled fissure), it says IBL's per-probe labels scatter about 100 µm around the recording's own landmarks.
- The public IBL ephys atlas (release 2026_W50) lists 333 insertions with at least 10 hippocampal channels; 117 of them are not among our 290 IBL records (more training data for the Allen held-out and known-lab protocols, if ever built).

### Spike sorts as inputs (2026-12-24, /loop tick 5, continued)

- Why: IBL's experts align the atlas using spike features along the probe, and units mark the cell layers. v3 (`sexton/units_feats.py`) already wrote per-row units from each source's published sort (`units.npz` in the v3 shards: IBL 321, Visual Behavior 825, Visual Coding raw 273, OpenScope 521 shards; SHIELD, Aery Jones and Shuman published none). v4 and v5 never used them.
- `code/units5.py`, `train5.py --units --unitdrop p` (new): five columns after the 85 LFP columns of every row, the same in every block: log units, log summed rate, narrow-spiking share and median amplitude (each standardized over the probe's own rows, so a sorter's yield does not carry over) and a "has a sort" flag; zeros and flag 0 without a sort. The sorts' brain-area columns are never read. In training the unit columns are hidden on a share p of probes (a new lab may have no sort). MixStyle leaves them alone. Checked locally on synthetic rows. With `--units`, train5 also saves the test predictions with the unit columns hidden (`predictions_nosort.npz`), scored by `bench5.py --pred nosort`.
- s30 (job 7465289, bench 7465290, `code_h`; `results/pun*.json`), tune half, 3 seeds, against pvf (same seeds), within one contact:

  | Arm | Known lab by seed | IBL by seed | Allen by seed | IBL report | Allen report |
  |---|---|---|---|---|---|
  | pvf | 83.7 / 83.5 / 83.1 | 74.7 / 74.8 / 74.8 | 74.3 / 75.2 / 74.7 | 70.0 | 78.4 |
  | units, hidden on half the probes (pun) | 83.7 / 83.8 / 84.0 | 75.2 / 74.8 / 76.2 | 75.6 / 76.2 / 75.0 | 70.7 | 78.9 |
  | units always shown (pun0) | 84.3 / 84.1 / 84.0 | 74.1 / 75.5 / 76.4 | 74.8 / 75.3 / 74.3 | 70.0 | 78.8 |

  pun is not below pvf on any seed in any protocol (averages +0.4, +0.6, +0.9; Visual Behavior held out 79.1 to 81.4 on the tune half). On labels that pass the theta check (tune) it is level: IBL 81.4 against 82.0, Allen 80.9 against 80.0. A small gain, not a large one. s31 (job 7465918, bench 7465919): pun's recipe on every split with 10 seeds (arm pnu), scored with the sorts and without them.
- s31 result, report half, 10 seeds, within one contact (within 40 µm):

  | Arm | Known lab | IBL | Allen |
  |---|---|---|---|
  | pnu (units on the pvf base) | 84.03 (85.78) | 71.14 (77.04) | 79.31 (80.53) |
  | pnu scored without the sorts | 83.67 (85.44) | 70.37 (76.30) | 78.99 (80.21) |
  | pvf | 83.81 (85.58) | 70.29 (76.38) | 78.93 (80.15) |
  | pns | 84.73 (86.42) | 71.82 (77.70) | 78.87 (80.12) |

  Units add +0.2, +0.8 and +0.4 over pvf but stay behind pns on known lab and IBL; Allen 79.31 is the best Allen so far (VBN 86.6, Visual Coding raw 60.9, OpenScope 74.1, SHIELD 84.6). Not adopted: pns stays the reference.

### Coarse regions (2026-12-24, /loop tick 6)

- The user asked how accurate v5 is at the level of CA1, the upper (suprapyramidal) blade, the hilus and the lower (infrapyramidal) blade. `code/coarse5.py` (job 7467111; `results/coarse_pns.json`, `coarse_pns_probes.json`) scores pns (10 seeds, physiological frame, decoder order mode, gain 0) at three levels. Regions: cortex, white matter and alveus, CA1 (so to slm), upper blade (ml_up and the granule cells above the hilus, or nearer ml_up), hilus, lower blade, CA3/CA2, other. Areas: CA1, dentate gyrus, CA3/CA2, outside. Report half:

  | | Known lab | IBL | Allen |
  |---|---|---|---|
  | 16 layers, within one contact | 84.7 | 71.8 | 78.9 |
  | 8 regions, exact / within one contact / within 40 µm | 83.2 / 89.9 / 90.8 | 76.0 / 80.7 / 84.2 | 78.7 / 86.2 / 86.9 |
  | 4 areas, exact / within one contact | 89.5 / 93.5 | 84.8 / 87.5 | 86.3 / 91.1 |
  | Region right within one contact: CA1, upper blade, hilus, lower blade | 95.0, 86.6, 67.1, 80.9 | 85.2, 73.8, 43.6, 70.4 | 92.8, 84.6, 72.6, 76.5 |
  | Region found when labeled: CA1, upper, hilus, lower | 99.6, 98.5, 60.9, 87.4 | 98.5, 97.1, 34.7, 92.7 | 98.3, 98.7, 80.1, 90.7 |
  | All four found in the probe | 76.7 | 53.6 | 85.4 |

  At the region level every protocol is at or above 80% within one contact. Whether that level counts as the loop's "80% across labs" is the user's decision (asked again 2026-12-24).

### Lab check: v5 on the lab's PTEN and KCNT1 recordings (2026-12-24, the user's request)

- The user asked for decks showing, for the 16 PTEN mice of the ICA menus, the 15 PTEN mice not yet processed and the KCNT1 H3 grid (16 green and yellow, 30 others), the final DS profile and where v5 places the probe, against v3, to make sure each is a hit. That request is the constitution 2.6 go-ahead for reading these mutant recordings with frozen models; it is recorded in every output. Nothing trains, tunes or returns to v5 development.
- `lab_check/code`: `make_lists.py` (77 recordings), `vacc/*.sbatch` (Miss check v2 extract, DS reading and DS separation for 16 KCNT1 recordings with none; jobs 7467067, 7467068, 7467436), `lab5.py` (a separate read-only lab reader: the Miss check extracts, the 50 pns fold models, 144 windows spread over the recording; the desktop CLI refuses lab cohorts by design and was not changed; jobs 7467122, 7467457), `lab5diag.py`, `lab5diag2.py` (block-by-block and brain-state diagnostics), `lab5.py --state theta --theta-blocks 4` (the 48 windows of strongest theta; job 7467478), `ica_profiles.py` (step-3 DS1 and DS2 profiles of the ICA menus), `v3_collect.py` (the Localizer's Lab-S-4fold reading of the 19 KCNT1 recordings with no v3 call; running on the PC), `labfigs.py` (pictures and verdicts, `E:\Sexton Data\v5\lab_check\figs`, `summary.json`), `fail_stats.py`, `deck5.js`.
- Decks: `lab_check/PTEN_v5_lab_check_2026-12-24.pptx` (42 slides), `lab_check/KCNT1_v5_lab_check_2026-12-24.pptx` (58 slides; v3 pending for 19 KCNT1 recordings). "Places both blades" = at least 2 contacts of each blade.
- Result: of the 61 recordings the DS check calls Hit, v5 places both blades in 20 of the 23 recorded in 2026 (all KCNT1) but in only 13 of the 38 recorded 2023 to 2025 (v3: 21 of 30). On those older recordings, where v3 says CA1 v5 says white matter or cortex on 49% of contacts, and where v3 says upper blade v5 says CA3 or other on 47%.
- What it is not: brain state (theta ratio 0.49 where v5 succeeds, 0.54 where it fails; the theta reading fixes 2, PTEN WT m22 s3 and PTEN KO m1 s2, and breaks 4); line noise (six recordings checked); recording settings (the same Cheetah 6.4.2, 30 kHz, 0.1 to 7500 Hz, 3000 µV input range and channel map in PTEN m26 s2 of 2024 and KCNT1 m1619 s1 of 2026); the probe's depth (upper DS sink at contact 33 against 32). The cause is open: a lab-generalization flaw of v5 on pre-2026 recordings, to find on public data or by the user's leave, never by tuning on these recordings.
- From the deck's own summary (no new reading): the failure follows the year, not the project (older KCNT1 recordings: v5 places both blades on 6 of 16; older PTEN 7 of 22), and not the number of bad contacts (median 2 where v5 succeeds and 3 where it fails, in both eras).

### Lab-length windows on public probes, learning curve, signal changes (2026-12-24, /loop tick 7)

- Why: if short windows were the lab failure, public probes cut to a lab probe's span should fail the same way. A 64-contact, 20 µm probe spans 1,260 µm, and for dentate work its middle sits near the upper molecular layer, so it holds far less tissue above the hippocampus than the 500 µm every training window has.
- `code/h3crop5.py` (job 7468266, from `code_h`; `results/h3crop_{pns,pcr5,pcr9}.json`): each test probe whose labels hold the upper molecular layer is cut to 1,260 µm, its top 440 to 840 µm above the middle of the labeled upper molecular layer; the saved networks (seeds 0 to 2) read the cut window; scored on the kept contacts against the same contacts called from the full window. Offset 640 µm (about where the lab's upper DS sink sits, contact 32 of 64), within one contact, cut (full window on the same contacts):

  | Arm | IBL report | Allen report | Known lab f0 / f1 | Regions within one: IBL report, Allen report | CA1 called cortex/wm/alveus: IBL, Allen | Upper blade found: IBL, Allen |
  |---|---|---|---|---|---|---|
  | pns | 61.4 (66.6) | 70.6 (74.9) | 75.4 (80.9) / 76.3 (82.1) | 75.5, 81.6 | 9.5%, 1.3% | 97%, 98% |
  | pcr5 (crops in training) | 62.8 (64.4) | 71.3 (73.7) | 76.8 / 77.3 | 75.8, 81.1 | 9.2%, 1.2% | 97%, 99% |
  | pcr9 | 62.6 (63.1) | 70.0 (72.0) | 75.8 / 76.1 | 75.5, 80.3 | 9.8%, 0.7% | 97%, 99% |

  The shorter window costs pns about 4 to 6 points of layers and 1 to 3 points of regions on the same contacts; CA1 and the upper blade are still found on 94 to 100% of probes, and labeled CA1 is called cortex or white matter on 1 to 13% of contacts at every offset (lab older recordings: 49%). Crop training (pcr5, pcr9) makes the cut matter less (calls unchanged 85 to 91% against 72 to 85%) but scores about the same on cut windows and lower on full ones. Reading: window length does not reproduce the lab failure; the older lab recordings differ in their signals. (These cuts keep the features computed on the full window; a cut that also computes the common-average reference and medians on the short span alone is not yet tested.)
- `train5.py --keepfrac` (new; learning curve: a hashed share of the training mice of a source or group kept). s32 (job 7468360, bench 7468361, `code_j`): pns recipe with half or three quarters of the IBL mice (scored on Allen held out and folds 0, 1) or of the Allen-pipeline mice (scored on IBL held out and folds 0, 1), seeds 0 to 2. Question: is more public data of the same kinds worth building (117 more IBL insertions in the 2026_W50 ephys atlas; OpenScope Oddball 67 and Psycode 98 probes; more SHIELD)? Result (`results/kI50o.json` and the others), within one contact, 3 seeds together:

  | Training mice kept | Allen held out: tune / report / all | IBL held out: tune / report / all | Known lab, tune |
  |---|---|---|---|
  | IBL 50% (47 to 64 mice) | 72.8 / 76.1 / 75.0 | | 84.1 |
  | IBL 75% | 75.7 / 77.7 / 77.0 | | 84.3 |
  | Allen pipeline 50% (88 to 110 mice) | | 75.4 / 69.9 / 71.7 | 84.2 |
  | Allen pipeline 75% | | 74.8 / 70.9 / 72.2 | 84.3 |
  | all (pns, seeds 0 to 2) | 75.7 / 78.4 / 77.5 | 75.7 / 71.0 / 72.5 | 84.2 |

  The curves are flat near the full set: the last quarter of the IBL mice adds 0.5 to Allen held out (all mice) and the last quarter of the Allen mice 0.3 to IBL held out; known lab does not move. Forty percent more IBL insertions would add well under a point. More data of the same kinds is not the lever; not built.
- `code/perturb5.py` (new; job 7468402, `code_h`; `results/perturb_pns.json`): each test probe's own 48 windows changed, v4's features computed again, pns (seeds 0 to 2) reading the new token; Visual Coding raw left out, Allen held out on its tune half. The unchanged windows reproduce the stored tokens exactly (correlation 1.000000, largest difference 0). Within one contact, layers (regions), and the share of probes labeled with both blades that are called with both:

  | Change | IBL held out (103) | Allen held out, tune (197) | Known lab f0 (92) | Known lab f1 (139) |
  |---|---|---|---|---|
  | none | 72.5 (81.8), 93% | 78.2 (84.7), 85% | 83.9 (89.5), 85% | 86.9 (92.3), 84% |
  | contact gains spread, sigma 0.15 | 71.6 (81.2), 89% | 78.3 (84.3), 88% | 83.2 (89.1), 85% | 86.3 (91.5), 82% |
  | sigma 0.30 | 70.7 (80.9), 87% | 76.5 (82.9), 87% | 81.8 (88.4), 76% | 83.8 (89.6), 81% |
  | sigma 0.60 | **62.3 (75.0), 71%** | **69.5 (77.8), 82%** | **76.0 (83.5), 73%** | **76.2 (83.4), 78%** |
  | white noise, 1x the 150-600 Hz RMS | 72.0 (81.5), 95% | 78.1 (84.6), 85% | 83.6 (89.5), 83% | 86.4 (91.9), 87% |
  | 3x | 71.1 (80.3), 90% | 77.1 (83.8), 81% | 83.7 (89.5), 83% | 84.9 (90.3), 81% |
  | 10x | 67.7 (78.1), 80% | 73.2 (81.3), 82% | 82.8 (88.9), 81% | 82.5 (88.6), 79% |
  | crosstalk 30% / 60% | 73.2 / 73.4 | 78.3 / 78.5 | 83.8 / 83.8 | 87.0 / 86.8 |
  | high-pass 3 Hz | 72.6 | 78.2 | 83.7 | 86.6 |
  | sign inverted | 72.5 | 78.2 | 83.9 | 86.9 |
  | three dead contacts, not flagged | 71.6 | 78.0 | 83.0 | 85.7 |

  A spread of contact gains is the one change v5 is fragile to: at sigma 0.6, on Allen held out and the known-lab folds, the upper blade is called CA3/CA2 or other on 17 to 23% of its contacts (1.5 to 7% unchanged; IBL 7%); at sigma 0.15 IBL already loses a point. White noise costs 1 to 5 points at 10 times the probe's own high-frequency floor. Crosstalk, a 3 Hz high-pass, sign inversion and unflagged dead contacts change almost nothing. None of the changes calls labeled CA1 cortex or white matter on more than 11% of contacts, so none alone reproduces the lab failure. v4's features are relative log powers, spatial differences and second differences across 80 µm, and coherence with contacts 240 µm away; a gain mismatch between neighbors enters every one of them.
- `code/augtok5.py` (new; build job 7468584): two changed copies of every record's own 48 windows (contact gains log-normal with sigma uniform in 0 to 0.6, white noise uniform in 0 to 6 times the 150-600 Hz floor; Visual Coding raw from vcfix5's right-order windows), v4's features computed again. `train5.py --augtok 2 --augweight w` (new; requires `--vcfix`): the copies join training only, weight w each. s33 (train 7468585, bench 7468586, `code_k`): pag (w 0.5) and pagw (w 1.0) on the pvf recipe, f0, f1, IBL, Allen, seeds 0 to 2; perturb5 on pvf, pag and pagw (jobs 7468587 to 7468589; `results/perturb_{pvf,pag,pagw}.json`).
- s33 result. Standard windows, tune half, within one contact (report half): pag known lab 83.2, IBL 75.1 (70.1), Allen 77.1 (79.2); pagw 83.3, 75.2 (69.6), 76.6 (78.7); pvf 84.0, 75.8 (70.0), 75.8 (78.4). By seed against pvf: known lab lower on every seed (83.3 / 82.5 / 82.8 against 83.7 / 83.5 / 83.1), Allen higher on every seed (76.2 / 76.6 / 75.3 against 74.3 / 75.2 / 74.7), IBL level. Under changed signals (perturb5, layers within one contact, pvf then pag): gains spread sigma 0.6 IBL 59.3 to 69.3, Allen 69.5 to 77.8, f0 76.3 to 80.6, f1 75.3 to 82.1; noise 10x IBL 70.1 to 69.7, Allen 73.2 to 77.7, f0 82.5 to 81.5, f1 82.5 to 83.1. The copies make v5 nearly indifferent to contact gains and noise (sigma 0.6 now costs at most 2.5 points) at a cost of about 0.8 on clean known-lab probes. Kept as a robustness option, not adopted alone.

### The flaw: features depend on the window's extent (2026-12-24, /loop tick 7)

- `code/h3true5.py` (new; job 7468613, `code_h`; `results/h3true_{pns,pvf}.json`): the same lab-length spans as h3crop5.py, but each probe's own 48 windows are cut to the span's rows first and v4's features computed on those rows only, which is what a 64-contact probe records. Three views of the same contacts: the full window's calls (full), the full window's features cut (cut, h3crop5), and features computed on the span alone (true). pns, seeds 0 to 2, span top 640 µm above the middle of the labeled upper molecular layer, within one contact, layers (regions):

  | View | IBL held out (102) | Allen held out, tune (191) | Known lab f0 (87) | Known lab f1 (138) |
  |---|---|---|---|---|
  | full | 67.9 (79.5) | 74.9 (81.8) | 81.6 (88.0) | 84.2 (90.4) |
  | cut | 62.7 (77.1) | 71.9 (80.8) | 76.3 (84.9) | 78.2 (86.6) |
  | **true** | **36.0 (47.2)** | **58.0 (66.5)** | **59.0 (67.3)** | **49.9 (58.7)** |
  | true: labeled CA1 called cortex, white matter or alveus | 58.8% | 11.9% | 19.6% | 45.9% |
  | true: upper blade called CA3/CA2 or other | 13.5% | 18.0% | 17.6% | 19.2% |
  | true: both blades called (labeled with both) | 71% | 36% | 66% | 48% |

  At 440 µm (less tissue above the hippocampus) IBL falls to 27.6% and calls labeled CA1 cortex or white matter on 95.7% of its contacts; at 840 µm to 44.8% and 29.0%. pvf is the same (IBL 35.0, Allen 58.0, f0 57.7, f1 51.8 at 640 µm).
- Reading: this is the lab check's failure, reproduced on public probes with no lab data: on a short span v5 calls CA1 white matter or cortex and the upper blade CA3 or other. v4's features take a common-average reference over the window's good rows, express each band's power, spatial differences and second differences relative to the window's median row, and winsorize by the window's typical scale; every training window held the hippocampus with 500 µm above and below it, so the networks only ever saw features of that one window extent. A 64-contact probe placed for the dentate is mostly hippocampus, its common average is mostly hippocampal signal, and its median row sits in a different layer. The edge-cut tests (edge5, h3crop5) kept the full window's features and so missed it. v4's hippocampal-window models share the same features and windows; how v4's "Unknown or partial span" shape models were trained is not checked here.
- Fix under test: `code/spantok5.py` (new; build job 7468627, `store/spantok`): for every record 4 random spans, length uniform in 700 to 2,200 µm, placed uniformly over the window by a generator seeded with the record key (never from the labels), features computed on the span alone (245 Aery Jones records shorter than the spans get their own token repeated). `train5.py --spantok 4 --spanweight w` (new; requires `--vcfix`): the spans join training only (rows, labels and bad flags sliced, depth restarting at zero). s34 (train 7468628 on nvgpu, bench 7468629, h3true 7468630, `code_l`): psp (w 0.25, half of the sampled probes are spans) and psph (w 0.75), pvf recipe, f0, f1, IBL, Allen, seeds 0 to 2.
- s34 result (`results/psp*.json`, `h3true_psp.json`, `h3true_psph.json`). Spans with their own features (true view), top 640 µm above the middle of the upper molecular layer, within one contact, layers (regions), and both blades called:

  | Arm | IBL held out | Allen held out, tune | Known lab f0 | Known lab f1 |
  |---|---|---|---|---|
  | pns | 36.0 (47.2), 71% | 58.0 (66.5), 36% | 59.0 (67.3), 66% | 49.9 (58.7), 48% |
  | **psp (spans, w 0.25)** | **61.6 (76.0), 91%** | **69.0 (77.7), 70%** | **72.9 (80.9), 74%** | **75.1 (84.3), 80%** |
  | psph (spans, w 0.75) | 62.5 (76.2), 85% | 70.1 (78.9), 73% | 73.4 (81.9), 75% | 75.0 (84.4), 80% |

  Labeled CA1 called cortex, white matter or alveus: pns 58.8 / 11.9 / 19.6 / 45.9%, psp 6.9 / 4.3 / 4.6 / 3.5%. At 440 µm IBL goes from 27.6 to 67.2 and at 840 µm from 44.8 to 59.7; on every protocol and offset psp reads the true span within 1 to 7 points of its own full-window calls on the same contacts (pns: 14 to 43 points below). Standard windows, tune half (report half), against pvf 84.0, 75.8 (70.0), 75.8 (78.4): psp 82.5, 74.8 (69.3), 75.5 (77.6); psph 81.3, 74.4 (68.3), 76.2 (77.6); by seed psp is 1.5 lower on known lab and about 0.5 lower on IBL and Allen. Reading: the flaw is fixed for short probes at a cost of 0.5 to 1.5 points on the standard (hippocampus with 500 µm on each side) windows. The span-trained arm is the right model for probes that record a short span (the lab's 64-contact probes); the standard arm stays for full windows.
- Next (s35, s36; train 7468698 nvgpu and 7468699 gpu-debug; bench 7468700, 7468701; coarse 7468702, 7468703; h3true with 10 seeds on every split for pns, psp, pspa 7468704): psp on every split with 10 seeds, and pspa (spans plus the gain-and-noise copies of augtok5) the same. Rule fixed before any lab reading: the arm with the higher true-span score at 640 µm, tune half, averaged over the three protocols, is taken (within 1 point, the one with the smaller loss on standard windows); its 50 fold models are exported and the 77 lab recordings are read once with lab5 for new dated decks under the 12-24 go-ahead. The lab result does not feed back into the choice.

### s35 and s36: span training on every split, 10 seeds, and the choice (2026-12-24, /loop tick 7, continued)

- Jobs 7468698 (nvgpu, psp) and 7468699 (gpu-debug, pspa: spans w 0.25 plus the gain-and-noise copies of augtok5 w 0.5), every split, seeds 0 to 9; benches 7468700 and 7468701 (`results/pspall.json`, `pspaall.json`, `psp3o.json`, `pspa3o.json`); coarse 7468702 and 7468703 (`results/coarse_psp.json`, `coarse_pspa.json`); h3true 7468704 (pns, psp and pspa, 10 seeds, every split, every Allen probe; `results/h3true_{pns,psp,pspa}_s10.json`, pooled by protocol and half in `results/h3true_s10_summary.json`).
- True spans (features computed on the span alone, as a 64-contact probe records it), report half, within one contact, layers (regions):

  | Arm, span top above the upper molecular layer | Known lab (444) | IBL held out (68) | Allen held out (376) |
  |---|---|---|---|
  | pns, 440 µm | 66.5 (73.8) | 27.7 (34.5) | 63.3 (71.0) |
  | pns, 640 µm | 65.8 (73.7) | 35.9 (46.1) | 60.9 (69.5) |
  | pns, 840 µm | 62.4 (72.2) | 44.3 (58.2) | 63.6 (72.5) |
  | psp, 440 µm | 78.5 (84.3) | 66.1 (76.1) | 75.4 (82.6) |
  | psp, 640 µm | 76.3 (83.9) | 60.5 (73.8) | 73.5 (82.6) |
  | psp, 840 µm | 77.6 (84.8) | 59.1 (71.9) | 74.3 (82.2) |
  | **pspa, 440 µm** | **78.4 (84.2)** | **66.3 (76.1)** | **76.2 (82.6)** |
  | **pspa, 640 µm** | **76.1 (83.7)** | **61.3 (74.3)** | **73.6 (82.5)** |
  | **pspa, 840 µm** | **77.2 (84.4)** | **59.1 (72.4)** | **72.3 (80.3)** |

  The same contacts read inside the full window (640 µm, report): pns 83.7, 66.9, 79.2; psp 81.4, 64.1, 77.4; pspa 81.3, 63.7, 79.1. Labeled CA1 called cortex, white matter or alveus on the true span (640 µm, report): pns 11.2, 55.8, 9.7%; psp 2.4, 7.7, 1.8%; pspa 2.6, 7.5, 1.6%.
- The pre-registered rule: true span at 640 µm, tune half, mean of the three protocols: psp 74.7, 64.0, 70.4 (69.7); pspa 74.3, 63.9, 70.0 (69.4). Within 1 point, so the smaller loss on standard windows decides. Standard windows, tune half: psp 82.6, 75.6, 76.5; pspa 82.6, 75.9, 77.7. **pspa is taken.**
- Standard windows (hippocampus with 500 µm on each side), report half, 10 seeds, within one contact, layers / 8 regions / 4 broad regions (outside, CA1, CA3 and CA2, dentate gyrus):

  | Arm | Known lab | IBL held out | Allen held out |
  |---|---|---|---|
  | pns | 84.7 / 89.9 / - | 71.8 / 80.7 / - | 78.9 / 86.2 / - |
  | pvf (pns + Visual Coding raw channel order) | 83.8 | 70.3 | 78.9 |
  | psp | 82.4 / 88.5 / 92.6 | 69.3 / 78.9 / 86.1 | 78.4 / 85.7 / 90.6 |
  | **pspa** | **82.5 / 88.5 / 92.6** | **69.6 / 79.4 / 86.6** | **79.2 / 86.1 / 91.0** |

  All mice: pspa IBL 71.7 / 81.4 / 88.8, Allen 78.7 / 85.7 / 90.5.
- Reading: against its own base (pvf), span training costs 1.3 points on known lab and 0.7 on IBL at standard windows and gains 0.3 on Allen; on lab-length spans it gains 10 to 25 points and removes the CA1-called-white-matter failure. One model now serves both window kinds within 5 points of each other on known lab and Allen. On lab-length spans the 8-region score is above 80% on known lab and Allen (83.7, 82.5) and 74.3 on IBL; layers are 61 to 76.
- Lab reading under the rule: `export5.py --arms pspa --as pspa` (job 7469650, `code_l`, `store/export/pspa`) and `lab5.py --arm pspa` (new option, default pns, nothing else changed; job 7469651, `code_lab`, `labcheck5/v5pspa`), the 77 lab recordings read once under the 12-24 go-ahead. The arm was fixed on public data before this reading; the lab result does not feed back into v5 development.
- Lab reading result (`E:\Sexton Data\v5\lab_check\v5pspa`, compared by `lab_check/code/labfigs.py` with LAB_V5=v5pspa LAB_TAG=_v2 and `fail_stats.py`, `lab_check/data/fail_stats_v2.json`): of the 61 DS hits (the lab's DS check), v5 places both blades in 47 (first reading with pns 33; v3 37 of 61, all now read). By year: 2026 (all KCNT1) 23 of 23 (first 20); 2023 to 2025, 24 of 38 (first 13; v3 23 of 38); PTEN 2023 to 2025 17 of 22 (first 7; v3 17 of 22); KCNT1 2023 to 2025 7 of 16 (first 6; v3 6 of 16). Where v3 says CA1 on the older recordings, v5 now calls white matter or cortex on 19% of contacts (first 49%). The remaining failures are mostly KCNT1 recordings from 2023 to 2025, where v5 calls CA1 down most of the probe while the DS profile has both sinks. Agreement with the DS check is agreement, not accuracy (constitution 3.4). New dated decks: `lab_check/PTEN_v5_lab_check_2026-12-24_v2.pptx`, `lab_check/KCNT1_v5_lab_check_2026-12-24_v2.pptx` (`deck5.js <project> <out> _v2`).
- `code/h3tta5.py` (new; job 7469694, `code_l`, `results/h3tta_pspa_s10.json`): each lab-length span also read as three sub-spans of 75% (top, bottom, middle), the contact probabilities of the views averaged before decoding (a test-time ensemble over references; no labels, no training). pspa, 10 seeds, every split, every Allen probe; its "true" view reproduces h3true (tune 640: 74.3, 63.9, 70.0). Tune half at 640 µm, known / IBL / Allen: true 74.3 / 63.9 / 70.0, averaged views 74.4 / 63.8 / 69.9; seed by seed (0, 1, 2) the sign changes; report half 0.3 to 1.3 lower at every offset. Not kept: the gap to the full window is the missing context, not the reference.
- The theta check on pspa (`qc5.py --probes pspaall_probes.json --vcfix`, `results/label_qc_pspaall_vcfix.json`), labels that pass at 150 µm, within one contact (within 40 µm): report half known lab 85.8 (87.6), IBL 78.8 (85.5), Allen 82.1 (83.2); tune half 86.3, 81.0, 81.5; IBL all mice 79.5 (86.1). pns on the same probes: IBL report 79.6, all mice 80.3.

### s37: spans of a lab probe's length (2026-12-24, /loop tick 8)

- Why: pspa's spans are 700 to 2,200 µm, four per record; a 64-contact, 20 µm probe spans 1,260 µm, and on such spans pspa still reads 2 to 6 points below its own full-window calls on the same contacts (640 µm, report: known lab 76.1 against 81.3, IBL 61.3 against 63.7, Allen 73.6 against 79.1).
- `code/spantok5.py --name` (new): another span store under SEXTON5_ROOT, its spans drawn by a generator seeded with the store name and the record key (never the labels); the store folder is passed to every worker. `train5.py --spanstore` (new; default `spantok`, recorded in the settings only when changed). Build `spantok5.py --spans 8 --lmin 900 --lmax 1600 --name spantok_l8`.
- Arms on pspa's recipe (gain-and-noise copies w 0.5, physiological frame, MixStyle 1.0, Steinmetz out, Visual Coding raw in channel order): pspl (8 lab-length spans, w 0.125 each, the same span mass as pspa) and pspl2 (w 0.25, twice the mass); f0, f1, IBL, Allen, seeds 0 to 2 (`plan_s37.json`, `bench_s37.json`, from `sexton_v5/code_m`, a fresh copy).
- Rule fixed before any result: an arm replaces pspa only if its true-span score at 640 µm, tune half, mean of the three protocols, is at least 1 point above pspa's on the same seeds, higher on each of seeds 0, 1 and 2, and its standard-window tune-half mean is no more than 0.5 below pspa's. Then it gets 10 seeds on every split, its 50 fold models are exported and the lab recordings are read once more under the 12-24 go-ahead. Otherwise pspa stays. No lab recording enters the choice. `code/s37rule.py` applies the rule to the downloaded results.
- Jobs: span build 7469916 (67 s; 2,608 records with spans, the same 245 Aery Jones records too short), training 7469924 (gpu-debug; the nvgpu submission 7469917 waited on priority and was cancelled, but `job5.sh` traps the cancel and requeued it: it ran again from 17:54 to 17:57 and trained six runs a second time, pspl ibl seed 2 and pspl2 f0 seed 0, f1 seed 0, Allen seed 0, f0 seed 1, IBL seed 1, with the same code, settings and seed; each run folder holds one complete set from one of the two jobs, and its `done.json` gives the seconds of the job that wrote it), bench 7469925, true spans 7469926 to 7469928 (pspa, pspl, pspl2, one seed each) and 7469929 (seeds 0 to 2 together).
- Deep placements (diagnostic, job 7469943, `results/h3true_{pspa,pns}_deep.json`): the same true-span reading with the span's top only 40, 140, 240 or 340 µm above the middle of the upper molecular layer (the probe pushed deep, so its top contacts sit at the fissure or in the dentate), pspa and pns, 10 seeds, every split, every Allen probe. The h3true offsets so far (440 to 840 µm) never put the span's top inside the hippocampus. All probes of each protocol, true spans, layers within one contact, then both blades called (probes labeled with both):

  | Span top above the upper molecular layer | pspa: known lab / IBL / Allen | pns: known lab / IBL / Allen |
  |---|---|---|
  | 40 µm (IBL 10 probes) | 79.3 / 55.4 / 72.3; 74 / 86 / 72% | 73.4 / 39.6 / 64.9; 64 / 0 / 72% |
  | 140 µm | 79.3 / 69.3 / 71.5; 79 / 96 / 77% | 74.4 / 46.0 / 64.0; 72 / 33 / 74% |
  | 240 µm | 78.6 / 68.0 / 75.1; 81 / 96 / 77% | 71.0 / 42.5 / 65.0; 69 / 42 / 74% |
  | 340 µm | 78.7 / 68.0 / 77.2; 82 / 91 / 78% | 68.5 / 36.7 / 66.7; 67 / 51 / 75% |
  | 640 µm (s10, for comparison) | 75.5 / 62.1 / 72.4; 77 / 90 / 74% | 62.8 / 39.1 / 59.9; 55 / 74 / 46% |

  Reading: the span-trained model reads probes pushed deep as well as the usual placement (the first model did not: on IBL at 240 µm it called labeled CA1 white matter on 97% of its contacts). A deep placement alone does not explain the lab recordings v5 still misses.
- s37 result (`results/s37_rule.json`, `h3true_*_s37*.json`, `pspl*.json`), tune half, seeds 0 to 2, within one contact. True spans (features on the span alone), layers known lab / IBL / Allen (mean), then 8 regions and both blades called at 640 µm; standard windows (hippocampus with 500 µm on each side):

  | Arm | True span 440 µm | True span 640 µm | True span 840 µm | 640 µm: regions; both blades | Standard windows |
  |---|---|---|---|---|---|
  | pspa | 76.2 / 70.2 / 71.4 | 74.1 / 62.9 / 68.8 (68.6) | 75.5 / 61.3 / 71.0 | 83.0 / 78.3 / 77.5; 75 / 97 / 71% | 82.3 / 76.0 / 77.2 |
  | **pspl** (8 lab-length spans, w 0.125) | 76.5 / 70.7 / 72.6 | **75.0 / 64.2 / 71.8 (70.3)** | 76.5 / 62.7 / 72.4 | 83.5 / 79.6 / 79.8; 78 / 93 / 70% | 82.0 / 74.9 / 77.4 |
  | pspl2 (w 0.25) | 77.0 / 69.3 / 72.8 | 75.1 / 64.3 / 71.6 (70.3) | 76.8 / 63.1 / 72.5 | 83.3 / 79.1 / 79.4; 79 / 97 / 72% | 81.6 / 75.1 / 77.2 |

  Seed by seed, true span at 640 µm, mean of the three protocols, against pspa: pspl +1.3, +1.6, +1.5 (standard windows -0.6, -0.2, -0.2; mean -0.33); pspl2 +1.9, +2.0, +1.7 (standard windows -1.7, -0.2, 0.0; mean -0.64). **Under the rule pspl replaces pspa** (gain 1.45, every seed higher, standard windows -0.33); pspl2 gains more on spans but loses more than 0.5 on standard windows.
- s38 (from `code_m`): pspl on every split with 10 seeds (train 7470011, gpu-debug; seeds 0 to 2 of f0, f1, IBL and Allen are reused), bench 7470012 (`psplall`), coarse regions 7470013, true spans with 10 seeds 7470014 (`h3true_pspl_s10.json`), export 7470015 (`store/export/pspl`) and the lab reading 7470016 (`lab5.py --arm pspl`, from `code_lab`, `labcheck5/v5pspl`), as the rule says.
- s38 result, 10 seeds, report half, within one contact, known lab / IBL / Allen (`results/psplall.json`, `coarse_pspl.json`, `h3true_s10_summary_pspl.json` from `code/h3sum.py`, `label_qc_psplall_vcfix.json`):

  | | pspa | pspl |
  |---|---|---|
  | Standard windows, layers | 82.5 / 69.6 / 79.2 | 82.4 / 69.5 / 79.1 |
  | Standard windows, 8 regions | 88.5 / 79.4 / 86.1 | 88.5 / 79.5 / 86.3 |
  | Standard windows, 4 areas | 92.6 / 86.6 / 91.0 | 92.6 / 86.7 / 91.1 |
  | Theta-passing labels (150 µm), layers (within 40 µm) | 85.8 (87.6) / 78.8 (85.5) / 82.1 (83.2) | 85.8 (87.5) / 78.8 (85.4) / 82.1 (83.1) |
  | True span 640 µm, layers (regions) | 76.1 (83.7) / 61.3 (74.3) / 73.6 (82.5) | 76.7 (84.4) / 61.2 (74.7) / 74.7 (83.5) |
  | True span 640 µm, both blades called | 77.2 / 88.2 / 75.5% | 79.4 / 86.3 / 78.2% |
  | True span 640 µm, tune half, layers | 74.3 / 63.9 / 70.0 | 75.1 / 64.8 / 71.9 |

  At 10 seeds the lab-length spans add 0.5 to 1 point on public spans (report half; 0.8 to 1.9 on the tune half) and leave the standard windows where they were.
- Lab reading with pspl (the third, under the 12-24 go-ahead; `E:\Sexton Data\v5\lab_check\v5pspl`, `summary_v3.json`, `figs_v3` from `labfigs.py` with LAB_V5=v5pspl LAB_TAG=_v3, `lab_check/data/fail_stats_v3.json`): v5 places both blades in 47 of the 61 DS hits, as with pspa. One verdict changed (PTEN m3 s2, a DS hit: "CA3, no dentate" to "upper blade only"); the contact calls of the two readings agree on every contact in the median recording. By era: PTEN 2023 to 2025 17 of 22, KCNT1 2026 23 of 23, KCNT1 2023 to 2025 7 of 16. No new deck: nothing the user would review changed (the v2 decks stand).
- Reading: what public probes can still teach about short spans is now worth about a point; the lab's remaining misses (mostly KCNT1 2023 to 2025, CA1 called down most of the probe) are not explained by span length, deep placement, contact gains or noise, all tested on public probes. Finding their cause needs either the recordings themselves (the user's decision, still open) or a public dataset that fails the same way.

### The loop ends (2026-12-24, 18:27)

- The user stopped the /loop after tick 8 ("this is great"). No VACC job is running. The span model is pspl (`store/export/pspl`); pns stays the full-window reference. The decisions below are still open.

### Hit-check decks in the Miss check's layout (2026-12-24, evening, the user's request)

- The user asked for the final-v5 lab check "similar to the power points here [v3/miss_check] but with the updated graphics". New decks (the earlier lab-check decks stand untouched): `lab_check/PTEN_v5_hit_check_2026-12-24.pptx` (73 slides) and `lab_check/KCNT1_v5_hit_check_2026-12-24.pptx` (104 slides). Two slides per recording, each with a feedback box: (A) the figs_v3 picture (DS CSD and profile beside the v5, v3 and Sextant calls), the verdict, v3 against v5, chips; (B) where v5 thinks the probe sat, with what I found.
- The map is new: `lab_check/code/map5.py` draws the Miss check map (v3/tools/pten_map.py, imported, unchanged) from the final v5 reading's per-contact probabilities (`v5pspl/<key>.json`) instead of the Localizer's, with the recording's DS sinks, source and multiunit peak on the line. About a million straight lines scored per recording, craniotomy prior AP -2.2 / ML 1.4 (PTEN's, used for KCNT1 too), haze temperature 12 from v2's calibration (not recalibrated for v5). Output `E:\Sexton Data\v5\lab_check\maps_v5\` (png + json; blades p_upper, p_lower, p_both2 = at least 2 contacts in each blade, p_hilus). About 70 s per map at 4 to 6 jobs.
- Text from `lab_check/code/hitprep.py` (`data/hit_items_v3.json`), deck from `lab_check/code/hitdeck.js` (NODE_PATH to the scratchpad deck modules). Both decks pass validate.py.
- Checked by two independent readers (numbers; wording) before the final build, 19:25: every count, table, chip and coarse number matched its source; the wording faults they found were fixed (one-sink recordings, nested reasons, "Unclear" phrasing, undefined terms, a map caption line that ran into the front view's title on 18 maps, so all 77 maps were redrawn). One factual error fixed: v3's Lab-S-4fold was trained on the lab's 24 curated WT mice, 11 PTEN and 13 KCNT1 (`v3/lab_folds.json`), so KCNT1 WT mice were in its training (each read by the fold member that never saw it). Three KCNT1 recordings (WT m527 s1, WT m504, WT m814 s1) have only v3's public model (L-plain-5fold, December 15); their chip says "v3 (public model)".
- Counts (DS hits; both blades in v5's call / v5's map at 50% or more / v3): PTEN ICA menus 16 of 16; 11 / 9 / 13 of 16. PTEN not yet processed 6 of 15; 9 / 5 / 8 of 15. KCNT1 green and yellow 15 of 16; 15 / 15 / 9 of 16. KCNT1 rest 24 of 30; 15 / 13 / 11 of 30. The map never places both blades where the call does not; the call does where the map stays under 50% in 8 recordings (6 PTEN, 2 KCNT1).
- The user's coarse question (public report half, within one contact; known lab / IBL / Allen): CA1 93 / 85 / 93; upper blade 85 / 73 / 85; lower blade 80 / 70 / 78; hilus 66 / 44 / 77 (found on 66 / 41 / 85% of probes that have one); dentate gyrus as a whole 88 / 80 / 89; 8 regions 88 / 79 / 86; 16 layers exact 70 / 62 / 66, within one 82 / 69 / 79, within two 88 / 76 / 86. On spans of our probes' length (640 µm offset): regions 84 / 75 / 84, layers 77 / 61 / 75.

### Hit-check decks with the probe in cross-section (2026-12-24, 20:30, the user's request)

- The user: "generate a newer version of the slides where you have the probe in a crosssection visualized ... using the more modern visualizer". Read as Sexton v4's Atlas projection (`v4/anatomy.html`, `v4/atlas.js`, `v4/results/volume.json`, the 25 um Jarvis Seahorse class atlas; checked against `results/anatomy.json` as v4's render.py does). New decks, the 19:27 decks untouched: `lab_check/PTEN_v5_hit_check_2026-12-24_v2.pptx` (73 slides) and `lab_check/KCNT1_v5_hit_check_2026-12-24_v2.pptx` (104 slides); both pass validate.py.
- Slide B now shows the v5 map's most likely line (the same map as the chips: the deck refuses a picture whose summary differs) in v4's oblique coronal and sagittal cuts through the probe, zoomed on it, with the glow of every line with at least 0.2% of the best one's weight (89% or more of the map's weight in every recording), drawn as the viewer draws its own, and the DS sinks, source and cell firing on the line. Under the picture: the best position and lean, the 90% range and the CA1-pyramidal and granule-layer crossing chances (the "v5 map:" line left the right column, not repeated).
- Code (v5 only; v3 and v4 read, never changed): `lab_check/code/xsec5.py --paths` (map5.posterior, extracted from map5.one with no change in behavior; default python), `lab_check/code/xsec5_render.py <keys>` (miniconda python: Playwright + Pillow; composes v4's anatomy.html and atlas.js unchanged with `xsec5_viewer.js`), `node hitdeck.js PTEN|KCNT1 <out> xsec`. Output `E:\Sexton Data\v5\lab_check\xsec_v5` (per recording json, png, and a JPEG copy at quality 90 without chroma subsampling for the decks, so the decks are smaller than the 19:27 ones).
- Check of the picture against the map: along the best line v4's atlas and the map's atlas (v3 pten_map) name the same layer at 97% of contacts (median; 84% to 100%) and agree on whether the line crosses both blades in 76 of 77 (KCNT1 WT m815 s2: one lower-molecular contact on the map's atlas, three on v4's, at the crest). 32 best lines are oblique. Two best lines sit on the map grid's edge (KCNT1 Het m415 s3 at AP -1.2; PTEN KO m34 s5 at AP -1.2 and ML 0.4), so their true best may lie outside the searched box.

## Open decisions (the user's)

- Which yardstick defines "80% across labs" (asked 2026-12-24)? Every probe within one contact (IBL capped near its known-lab score by label noise); within 40 µm (one contact at the lab's 40 µm even-contact spacing); probes whose published labels agree with their own physiology (since tick 4 measurable without our detectors: the fissure within 150 µm of the recording's theta-power peak, IBL's own published feature for IBL); or with a few labeled mice from the new lab; or the region level (8 regions within one contact: 89.9, 80.7, 86.2, already above 80% on every protocol). Also: may the insertion's coordinates be an input (about one point on IBL)?
- Latest numbers for that choice (2026-12-24, after s35/s36), report half, within one contact: layers pns 84.7 / 71.8 / 78.9, pspa 82.5 / 69.6 / 79.2; 8 regions pns 89.9 / 80.7 / 86.2, pspa 88.5 / 79.4 / 86.1; theta-passing labels pspa 85.8 / 78.8 / 82.1 (within 40 µm 87.6 / 85.5 / 83.2); lab-length spans (pspa, 640 µm) layers 76.1 / 61.3 / 73.6, regions 83.7 / 74.3 / 82.5 (known lab / IBL / Allen).
- The lab check found v5 failing on pre-2026 lab recordings (above); span training (pspa) fixed most of it (DS hits with both blades 33 to 47 of 61). The rest are mostly KCNT1 recordings from 2023 to 2025 (7 of 16). May v5 development look for the cause on those recordings (reading only, never training), or only on public data?
- Should the span-trained model be the v5 bundle for short spans (the Localizer's partial-span mode, the lab's 64-contact probes) while pns stays for full hippocampal windows? Since s37/s38 the span model is pspl (`store/export/pspl`; pspa before it).
- May the DS review feedback train Sexton as few-shot lab labels? (v4 and v5 exclude lab feedback.)
- Is a v5 bundle the default for the Localizer's hippocampal-window mode? Should the v5 launcher open on "Hippocampal window" rather than the v4 default "Unknown or partial span"?
- The sealed test set and one-time score remain reserved.
