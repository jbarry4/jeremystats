# Sexton v5

Written 2026-12-24, updated the same day with the v5 decoder. Read `PLAN.md` for the rules and `STATUS.md` for the job-by-job log.

## What changed

v5 keeps the v4 network, features, cohort, splits and labels. Two changes carry the gain.

1. **MixStyle (training).** On every training step each probe's per-feature statistics (the mean and spread of each feature across its contacts) are swapped with another probe's. The model can no longer lean on a lab's overall gain, reference or filtering, so it has to read the shape of the depth profile. The network is unchanged, so the v5 models load in the v4 desktop app and command line.
2. **The v5 decoder (inference).** v4 turned contact probabilities into layer calls with a transition prior learned per 20 µm. The network already reads the whole shank, so that prior smoothed a second time: calls had about 10 layer segments per probe where the labels have 13, and thin cell layers were merged away. The v5 decoder keeps only the layer order (a step never seen in the training layer order still costs its full price) and otherwise takes the most probable layer at each contact. It was chosen on the tune half, has nothing to tune, and improved each of 3 seeds in all three protocols.

## Results

Within one contact of the published label, percent. Report half = mice in folds 2 to 4 (none of them used for any decision). All = every scored mouse. v4 is depth1 as shipped (3 seeds, v4 decoder); v5 is MixStyle 1.0 with 10 seeds and the v5 decoder. Differences are paired by probe, with 95% intervals from resampling mice.

| Protocol | Probes (report / all) | v4 report | v5 report | v4 all | v5 all | v5 minus v4, report |
|---|---|---|---|---|---|---|
| Known lab: new mouse, lab seen in training | 541 / 817 | 84.5 | 85.4 | 84.4 | 85.3 | +0.8 (+0.4 to +1.3) |
| New lab: IBL never seen | 69 / 103 | 56.6 | 63.7 | 56.2 | 64.0 | +7.1 (+4.7 to +9.3) |
| New lab: Allen pipeline never seen | 472 / 714 | 73.5 | 75.7 | 72.4 | 74.9 | +2.3 (+1.2 to +3.4) |

Where it comes from (report half, paired): MixStyle with the v4 decoder gave known lab -0.5, IBL +7.0, Allen +1.6; the v5 decoder on top gave known lab +1.3, IBL +0.05, Allen +0.65. The v5 decoder alone on v4 gives known lab +0.8 and leaves the new labs unchanged.

Cell layers gain the most. Cell-layer recall, report half, v4 to v5: known lab 66.3 to 75.1; IBL 36.2 to 54.1; Allen 46.1 to 61.0.

By source, all mice. New lab, v4 to v5: Visual Behavior 78.6 to 83.2; SHIELD 74.3 to 75.2; OpenScope 71.4 to 71.7; Visual Coding 53.8 to 53.8. Visual Coding labels sit about 100 µm off the other Allen sets (one offset lifts it to 66.9), which points at the labels rather than the model. Known lab, v5: Visual Behavior 91.4, SHIELD 82.5, OpenScope 81.6, Visual Coding 78.6, IBL 77.3.

### When the new lab labels a few mice

The new lab labels k mice per source (chosen by a hash rule, 3 draws, 3 seeds each). Those mice are added to training; every other mouse of that lab is scored. Mean of the 3 draws, all remaining mice. v4 rows use the v4 decoder, v5 rows the v5 decoder.

| Recipe | k | IBL | Allen |
|---|---|---|---|
| v4, zero-shot on the same probes | 0 | 56.2 | 72.5 |
| v4, one depth offset from 4 mice | 4 | 67.0 | 74.5 |
| v4, fine-tuned | 2 | 64.2 | 79.4 |
| v4, fine-tuned | 4 | 65.8 | 81.0 |
| v4, fine-tuned | 8 | 68.5 | 82.6 |
| v5, zero-shot | 0 | 64.1 | 74.3 |
| v5, one depth offset from 4 mice | 4 | 71.5 | 77.2 |
| **v5, fine-tuned** | **4** | **71.6** | **82.9** |
| **v5, fine-tuned** | **8** | **72.3** | **84.2** |
| v5, fine-tuned, then one offset | 8 | 72.9 | 84.5 |

With the v4 decoder the v5 fine-tuned rows were 71.3 / 82.2 (k = 4) and 71.9 / 83.2 (k = 8).

## Against the 80% goal (first release, mix10)

- **Known lab: 85.3% (report half 85.4%).** v4 was 84.4%. A perfect per-probe depth shift would only reach about 88.5%, so most of what remains is label noise and layer shape, not offset.
- **A new lab, no labels:** Allen pipeline 74.9% (Visual Behavior 83.2%), IBL 64.0%. Not 80%.
- **A new lab that labels 4 to 8 mice:** Allen 83 to 84%. IBL 72 to 73%, close to IBL's own known-lab score (77.3%): IBL probes have 20 µm contacts, so "within one contact" means within 20 µm there (within 40 µm: IBL 82.7% known lab).

Our lab is a new lab. The fine-tuned route is the one that reaches the 80s, and the DS review page feedback is exactly that kind of label, once the user decides it may train Sexton (it is excluded today, as in v4).

## Toward 80% across labs (the 2026-12-24 loop)

The user asked for 80% or more across labs and said a large gap means a flaw somewhere. What was found, in order (details and job numbers in `STATUS.md`):

1. **Label frames.** Some sources' published layers sit a fixed distance from their own physiology. Training and scoring in v3's pre-registered "physiological" frame (Visual Behavior 50 µm, Visual Coding raw 150 µm, OpenScope 40 µm shallower; nothing applied to our recordings) lifted IBL held out by 5 points on IBL's own published labels.
2. **Steinmetz's labels taught wrong boundaries.** They sit 120 µm (CA1) and 330 µm (dentate) from their own landmarks. Leaving that set out of training lifted IBL held out by 3.5 points and Allen by 1.3 (every seed). This recipe ("pns") is the current reference.
3. **Visual Coding raw was read in the wrong channel order** in v3, v4 and v5: the public `lfp_band.dat` stores each 24-channel block as its even channels then its odd channels, so every 240 µm of shank was scrambled. Fixed (`--vcfix`); the inputs are now right, but the scores did not move, because Visual Coding raw's labels sit 170 µm (spread 100 µm) from its own theta peak.
4. **Two decoder and token bugs** were fixed earlier (a second smoothing in the decoder; a 4-block cap that kept only theta windows in the 144-window build).
5. **What the windows hold matters a little.** Tokens balanced between theta and quiet windows, or three times the windows, lift the tune half by about 1 point but not the report half at 10 seeds.
6. **Track shape.** Every training window enters the hippocampus from the cortex. Probes that start inside the hippocampus, pass through it upside down, or run 400 to 1,400 µm of CA3 below the dentate score 18 to 62%. Flip, stretch and geometry-weighted training help those probes but cost the typical ones; none is kept.

Where it stands (pns, 10 seeds, physiological frame, report half; within one contact, then within 40 µm):

| Protocol | Every probe | Labels that pass the theta check (fissure within 150 µm of the recording's theta peak) | 4 labeled mice from the new lab |
|---|---|---|---|
| Known lab | 84.7 (86.4) | 87.8 (89.4) | |
| New lab IBL | 71.8 (77.7) | 79.6 (85.7); all mice 80.3 | 71.5 (77.3) |
| New lab Allen | 78.9 (80.1) | 82.0 (83.1) | 82.9 (84.0) |

What limits the new-lab numbers is the labels, not the reading:

- IBL's own experts, scoring each other's alignments of the same probes with Sexton's rule, agree 85.5% within one contact, while sharing the traced track and the atlas.
- On about a fifth of IBL's held-out probes, IBL's own published theta power (nothing of ours) peaks more than 150 µm from IBL's labeled fissure. Sexton follows the physiology there and scores 35 to 60%; on the rest it scores 80 (86 within 40 µm).
- A perfect reader scored against labels that are each moved by a random 80 µm (standard deviation) would get 77% within one contact on IBL's 20 µm contacts, and 71% at 100 µm (`ceiling5.py`). IBL's labeled fissure sits a median 90 µm from IBL's own theta-power peak.
- Per source, held-out scores follow each source's label scatter: Visual Behavior 85.8, SHIELD 84.5, OpenScope 74.4, IBL 71.8, Visual Coding raw 60.4.

So 80% within one contact on every probe of every new lab is not reachable from the recording alone while the yardstick includes labels that the recording contradicts. Which yardstick counts is the user's decision (see `STATUS.md`, "Open decisions").

## What did not help (tune half, 3 seeds)

- Longer training (6,000 steps) and a 5-times larger model raised known-lab scores slightly but dropped IBL by 5 to 14 points: they learn the training labs.
- Depth-stretch augmentation, per-probe normalization, a source-adversarial head, test-time averaging over blocks, 10 instead of 3 seeds, averaging all 13 v4 arms, and self-training on the new lab's own calls.
- MixStyle variants (cross-source partners, perturbed statistics, hidden-layer mixing) were within noise of plain MixStyle 1.0.
- A 20 µm token grid, and pooling the skipped contacts of 20 µm probes into the 40 µm grid: no known-lab gain (the 20 µm grid lost 0.75 points); Visual Coding rose when the Allen pipeline was held out and IBL fell when IBL was held out.
- A stronger transition prior (1.5 to 3 times the v4 one) lowered every score.

## Using it

- Desktop: `desktop/Start Sexton v5.bat` opens the v4 app. Choose **"Hippocampal window"** under "Recording span" to get v5: the 50 v5 models (5 folds by 10 seeds) and the v5 decoder. The app opens on "Unknown or partial span", which, like "Full span" and the cell-sensitive rule, keeps the v4 models and the v4 decoder. The banner still says v4; a v5 result records `arm: mix10`, model keys beginning `v5/`, and `v5/decode5.py` with its checksum.
- Command line: `python -B desktop/sexton5.py localize <input> --out reading.json --new-awake-control --pitch 20 ...` (same options as v4 `localize.py`).
- Models: `E:\Sexton Data\v5\mix10` (70 models, checksums verified against `manifest.json`; the VACC copy is `sexton_v5/store/export/mix10`). Each one matches its torch original within 7e-6. The decoder lives in `code/decode5.py`, which the wrapper reads.
- Checked on the public IBL demo shard (IBL held out): v5 56.4% within one contact, v4 48.2%; and on a synthetic new control.
- "Hippocampal window" assumes the shank crosses the hippocampus. On 268 public IBL shanks that miss it, v5 called some hippocampal layer on 130 with each mouse held out (v4 in the same mode: 170), confidently on 22 (v4: 89). The v5 decoder adds low-probability calls there (the same v5 models with the v4 decoder: 89). For a shank that may miss the hippocampus, use "Unknown or partial span" (v4 shape models: 12 of 268), which keeps the v4 decoder on purpose. Details: `STATUS.md`, "Off target".

## Files

- `PLAN.md`, `STATUS.md`: rules and log.
- `code/`: `train5.py` (trainer, all options, including `--pitch` and `--pool`), `net5.py`, `pitch5.py` (token grids), `decode5.py` (decoders), `bench5.py` (one scorer for v4 and v5), `paired5.py` (paired comparison by probe), `fewshot5.py` (few-shot summary), `offsite5.py` (shanks that miss the hippocampus), `diag.py` (error anatomy), `export5.py` (v4 portable format), `job5.sh`, `plan_s*.json` and `bench_*.json` (every sweep as run), `check_pitch5.py` and `check_decode.py` (local checks on synthetic data).
- `results/`: every benchmark (`<label>.json` and per-probe `<label>_probes.json`; labels ending in `o` and `v5ord`, `v4ord` use the v5 decoder), `diag_v4.json`, `paired_*.json`, `fewshot_summary.json` (v4 decoder), `fewshot_order_summary.json` (v5 decoder), `offsite5.json` (off target), `shape1.json` and `shapeo.json` (v4 shape models, v4 and v5 decoders).
- `desktop/`: `sexton5.py` and the launcher.
- `base_v4_vacc/`: untouched copy of the VACC v4 code.

## Next steps

1. With the user's go-ahead, turn the DS review feedback into per-contact labels and fine-tune v5 on them (the few-shot route that reached 83 to 84% on Allen).
2. MixStyle for the "Unknown or partial span" (shape) models, which the desktop opens on. They were trained from a v4 stage snapshot, so this needs that pipeline first. The v5 decoder alone lifts them (known lab 82.7 to 83.6, report half) but raises their off-target calls (12 to 19 of 268 shanks, mouse held out; 109 to 143 with IBL held out), so that mode keeps the v4 decoder.
3. Stack the v4 IBL coordinate prior (+11 points in v4) on v5, and our own surgical coordinates for lab recordings.
4. The sealed test set and the one-time score remain the lab's call.
