# Hand-off: a quals presentation on Leadline

Written 2026-12-26 for whoever builds the talk: the student, or a later Claude session. Every path is relative to the
repo root unless it says **local only** (on the lab PC, not in git).

---

## 1. The brief

- **Audience:** three neuroscientists on a qualifying exam committee, with limited to moderate computational
  background. They know hippocampal anatomy, LFP, CSD, dentate spikes and histology. They do not need to know what a
  convolution, a transformer, a softmax or an "expected calibration error" is.
- **Goal:** they leave the room able to say, in their own words:
  1. why knowing where a probe sits matters, and why histology alone is not enough;
  2. what Leadline "listens to" in a recording (things they already know: spectra, CSD, theta reversal, DSs);
  3. how it was tested so that it could not cheat, and what it gets right and wrong;
  4. what it means for our own recordings, including where it fails.
- **Length:** not given. Plan about 25 minutes (15 to 17 main slides) plus backup slides. Ask the student for the
  time slot and whether the exam expects aims and future work at the end.
- **Name:** Leadline. A lead line is a sailor's sounding line: a weighted line dropped overboard to read the depth.
  That is the title-slide metaphor: Leadline reads how deep the probe went from what it hears. The project's internal
  name was Sexton; use "Leadline" on slides, and "Sexton" at most once on the history slide.
- **Two parts:** **Leadline Brain** (whole brain: which of 12 brain divisions each 40 µm of the shank sits in, plus the
  most likely straight track through the Allen atlas) and **Leadline Hippocampus** (which hippocampal layer each contact
  sits in, where the shank crosses the hippocampus).

## 2. Rules for the slides

These are standing lab rules. Break none of them.

- **Never show genotypes or lab recording keys.** Lab members stay blind to the KCNT1 genotype. Lab results are shown
  only by line and period (KCNT1 2026, PTEN 2023-25, KCNT1 2023-25), as counts. The per-recording lab decks and the
  files that hold recording keys are **local only** and deliberately not in git.
- **Quote every number with its test, its level and its tolerance**: for example "80.7% of 40 µm bins, right
  division, mice never seen in training, with a plan". Never write "near 100%" or "accurate" without a number.
- **The sealed test set has not been scored** (12 mice, 97 shanks). Say so if asked. Do not imply test-set results.
- **Words:** say "IEDs", "BTs", "DSs"; never "discharges". American spelling. No ellipses and no truncated labels:
  shrink or reflow text instead.
- **Figures:** light (white) backgrounds; depth runs down the vertical axis with the brain surface at the top; CSD
  sinks are blue; every panel or slide heading states the finding ("Leadline names the division of 4 bins in 5"), not
  the topic ("Results").
- **Method slides show every step, good news first**, then the limits. Committees trust a talk that shows its failures.

## 3. The story in five sentences

1. Every recording is interpreted through where its contacts sit, but histology is slow, sometimes missing, and itself
   uncertain by about 100 µm. Even the International Brain Laboratory's expert annotators, given the same traced track,
   agree on a hippocampal layer within one contact only 85.5% of the time.
2. The recording itself carries the anatomy: regions differ in their LFP spectra, in how the field correlates along the
   shank, in theta phase reversal, in spike-band activity, and in landmarks such as the two DS sinks.
3. Leadline learned those signatures from 3,338 public shanks in 438 awake mice whose tracks were traced by histology,
   and checks them against the Allen atlas and the craniotomy plan.
4. In mice it never saw, it names the right brain division for 80.7% of 40 µm bins (71.3% in whole labs it never saw),
   and its hippocampal model places layers within one contact on 70 to 82% of contacts, close to expert agreement.
5. On 77 of our own recordings, read once with frozen models, it placed the dentate gyrus at both DS sinks in 47 to 48
   of the 61 recordings with DSs, and it ships as a tool any lab can install and point at its files.

## 4. Explaining the computation in neuroscience terms

| Idea | Say it like this | Show |
|---|---|---|
| What the model reads | "The shank is cut into 40 µm slices. Each slice is described by a few dozen measurements you already use: LFP power in 11 bands, the CSD, how similar the signal is to its neighbors above and below, whether theta flips phase 400 µm away, and spike-band activity." | Fig. 1b; the DS two-sink picture (section 9) |
| The network | "A pattern reader that looks at about 1.5 mm of shank at once, the way you read a laminar profile by looking at neighbors rather than one channel. It learned from graded examples: shanks whose answer is known from histology." | Fig. 1a |
| Five networks | "Five readers trained separately each give an answer; we average them, so where they disagree the answer is less sure." | |
| Atlas and track search | "The network says what each slice sounds like. The atlas says which sequences of regions a straight probe through this craniotomy can actually cross. Leadline slides the network's reading along every plausible straight track through the Allen atlas, keeps the tracks that fit, and combines the two opinions." Analogy: a GPS fix that lands in a lake gets snapped to the nearest road. | Fig. 1a; Fig. 3f |
| Rare regions | "The model is told not to ignore a region just because it is rare in the training data." Rare divisions gained 5 to 25 points from the atlas. | Fig. 3b |
| Calibration | "When Leadline says 70% sure, it is right about 70% of the time, like a good weather forecast." | Fig. 3d |
| Honest testing | "Train on some mice, test on mice it never saw. Harder: leave out a whole lab. Hardest: a sealed final exam of 12 mice, picked by a fixed rule on the mouse ID before any training, still unopened." | Fig. 2a; ED Fig. 1a |
| No peeking | "An audit found no mouse, session or identical recording on both sides of any split." | ED Fig. 1a |
| Pre-written rules | "Before seeing the results, we wrote down the rule for choosing between two versions, then applied it." Used for L3 vs L3s, and for the hippocampal span-trained model. | |
| Probes like ours | "We cut Neuropixels recordings (3.8 mm, 20 µm spacing) down to what an H3 probe (1.26 mm) or a probe with 100 µm spacing would see, recomputed everything, and asked again." | Fig. 4a,b |
| Hippocampal layers | "A second reader goes contact by contact through the hippocampus and must respect anatomical order: it cannot put the granule layer above stratum oriens." | Fig. 5 |
| The DS check | "In our lab we rarely have histology. But DS sinks mark the molecular layers of both blades, and lab members had marked them during curation, independently. Did Leadline put the dentate gyrus at both sinks?" | Fig. 6; Fig. 1b |

## 5. Suggested slide outline (about 17 slides)

Headings are suggestions; each states the finding.

| # | Heading | Visual | Points and numbers |
|---|---|---|---|
| 1 | Leadline reads where a probe sits from the recording itself | Title; sounding-line motif (summary deck slide 1) | Brain + Hippocampus; open software |
| 2 | Where a probe sits decides what a recording means | Simple schematic: same signal, CA1 vs subiculum; or Fig. 1b | Histology is slow, can be lost, and is off by about 100 µm; experts agree within one contact 85.5% |
| 3 | The anatomy is already in the signal | DS two-sink picture; Fig. 1b | Spectra, CSD, correlations, theta reversal, spike band; DS sinks mark both blades |
| 4 | 3,338 shanks from 438 awake mice, all traced by histology | Fig. 2 | Seven public data sets; mouse only, awake only; no mutant or manipulated animals in training |
| 5 | What the model listens to | A plain table of the measurements (section 4) | Every measurement depends on a slice and its neighbors, never on how much shank was recorded |
| 6 | Hearing plus a map: the network meets the atlas | Fig. 1a | Network, track search through the Allen atlas, plan; the two opinions combined |
| 7 | Tested on mice and labs it never saw | Split diagram (draw it), ED Fig. 1a | Held-out mice (folds 1-4, 314 mice); each of 12 IBL labs held out (156 mice); UCL held out (10); sealed test of 12 mice not opened |
| 8 | Leadline names the right division for 4 bins in 5 | Fig. 3a; Table 2 of the paper | 80.7% (95% CI 79.4-81.9) held-out mice; 71.3% IBL labs; 82.8% UCL; plan alone 61.5%; without a plan 76.3% and 60.5% |
| 9 | Its mistakes sit near boundaries, and it knows how sure it is | Fig. 3d,e | 49% of wrong bins within 200 µm of the right division; calibration error 0.120 to 0.025 |
| 10 | Every division reaches 64%; the atlas lifts the rare ones | Fig. 3b | Mean recall over 12 divisions 67.4% to 77.1%; hippocampal formation, medulla, midbrain, isocortex, thalamus, cerebellum 82-87% |
| 11 | Short and sparse probes needed retraining, and got it | Fig. 4a,b | 0.64 mm: 62.5% to 70.7%; 100 µm spacing: 53.2% to 78.4%; whole shanks unchanged (79.0%) |
| 12 | The plan matters less than we feared | Fig. 4c,d | Perfect plan: plan alone 79.3%, Leadline 81.0%. Tip 1 mm off: plan alone 44.9%, Leadline 79.6% |
| 13 | Hippocampal layers within one contact, close to experts | Fig. 5a,b | 82.4% (labs seen), 69.5% (IBL held out), 79.1% (Allen held out); experts 85.5%; short-probe fix 65.8/35.9/60.9 to 76.7/61.2/74.7 |
| 14 | On our recordings it finds the dentate at both DS sinks in most, not all | Fig. 6 | Table below; the older KCNT1 recordings are the open problem |
| 15 | How we got here | Timeline (section 6) | What failed and what fixed it |
| 16 | Download, point at your files, get a table | ED Fig. 3 + `gui_page.png`; summary deck slide 11 | SpikeGLX, Open Ephys, Neuralynx, NWB; Neuropixels, H3, NeuroNexus; 36 s per 64-channel recording on 8 cores |
| 17 | What it is, what it is not, and what comes next | Text + one small figure | A second opinion where histology is missing; awake mouse only; division reliable, fine regions about half; next: open the sealed test, histology on a few of our mice, find the cause of the older KCNT1 misses |

**Backup slides:** the fusion formula in plain words; Beryl regions (58% of bins; median recall 45% over 119
regions); trees vs network (ED Fig. 1b: 72.0-74.3% vs 79.0%); literature landmarks (ED Fig. 2); package vs research
code (ED Fig. 1c); the five review rounds (summary deck slide 12); per-mouse spread (median mouse 83.1%, IQR
74.7-87.6).

**Our recordings (slide 14):**

| Group | Recordings | With DSs | Brain: dentate at both sinks | Hippocampus: both blades | Agreement, median |
|---|---|---|---|---|---|
| KCNT1 2026 | 24 | 23 | 22 | 23 | 97% |
| PTEN 2023-25 | 31 | 22 | 17 | 17 | 70% |
| KCNT1 2023-25 | 22 | 16 | 9 | 7 | 84% |
| All | 77 | 61 | 48 | 47 | 87% |

Agreement is the share of contacts on which Brain and Hippocampus agree on CA1, dentate gyrus, CA3 or outside. The
earlier hippocampal model managed 37 of 61. On the older KCNT1 recordings we have not found the cause; brain state,
mains noise, acquisition settings and the depth of the dentate on the probe did not explain it. Say that plainly: it
is the best argument for running a physiological check (the DS sinks) beside any model.

## 6. How the final result was achieved (the history slide)

A committee appreciates the path more than the endpoint. Tell it as a sequence of problems and fixes.

| When (2026) | Step | What we learned |
|---|---|---|
| Dec 11 | First placement model: decision trees on IBL and UCL hippocampal probes, 142 mice | 61% exact layer, 68% within one contact (each lab held out in turn). Histology labels themselves cap exact agreement (about 72% for 75 µm histology), so "100%" is not even measurable. Physiology pins depth well but not AP/ML, which come from the plan |
| Dec 13 | Version 2: trees on 1,462 probes, six build-and-check rounds | 66% exact, 80% within two contacts (mice held out); tuning rounds gave a few points, not a new level |
| Dec 14 | Version 3: a learned network on every public source, streamed on the cluster; a hard rule written down: no mutant or manipulated recording anywhere in training or model choice; a sealed test set | Rules first, then models |
| Dec 24 | Hippocampal version 5: style mixing across labs and an anatomical-order decoder | 82-85% within one contact in labs seen; the lab check then exposed a failure on our probes |
| Dec 24 | The flaw: features computed on a 1.26 mm probe differ from those on a 3.8 mm probe. Reproduced on public probes cut to H3 length, fixed by training on short spans, chosen by a pre-written rule on public data only | Our recordings with both blades right went from 33 to 47 of 61, without training on a single lab recording |
| Dec 24-25 | Whole-brain model (Global v1, v2): 3,523 shanks, 457 mice; 46 literature landmarks tested (20 of 46 held) | Landmarks added about 0.3 points; weighting rare regions and the atlas did more |
| Dec 25-26 | Five rounds of reviewer-style critique (6 fatal, 20 major, 5 minor issues), each fixed; short-and-sparse retraining (L3s) adopted by a pre-written rule; package 1.1.0 released and checked | The released package reproduces the research code: identical calls on 67 of 77 lab recordings, 96.7% on the other 10 |

The lessons worth saying out loud:
- **What did not help:** more data of the same kind, hand-built landmark detectors, decision trees.
- **What helped:** the atlas as a second opinion, telling the model not to ignore rare regions, training on probes
  shaped like real lab probes, and choosing between versions by rules written before the results.
- **What kept it honest:** splits by mouse and by lab, a leakage audit, a sealed test set, and a lab check against
  DS sinks marked by people who never saw the model's answer.

## 7. Questions the committee is likely to ask

| Question | Short answer |
|---|---|
| Why not just do histology? | Do it when you can. Leadline is a second opinion where histology is missing or damaged, a check where histology and physiology disagree, and an answer while the experiment is still running. |
| How do you know it is not memorizing? | Every split is by mouse; whole labs were held out; an audit found no shared mouse, session or recording across splits; the sealed test set is untouched. |
| Aren't the training labels themselves wrong? | Yes, by about 100 µm. Part of what we count as Leadline's error is error in the labels; expert agreement (85.5% within one contact) is the realistic ceiling for layers. |
| Why does it fail on the older KCNT1 recordings? | Unknown. Brain state, mains noise, acquisition settings and dentate depth on the probe were ruled out. The models were never tuned on these recordings. |
| Anesthesia? Rats? Other probes? | Awake mice only. Short and sparse probes were tested by emulation; formats and probe catalogs in ED Fig. 3. |
| Do mutant brains break it? | No mutant animal was used in training or in choosing a model; lab mutant recordings were only read, and no genotype comparison was made. In the aims, the localizer's error on mutant brains is the future measure of circuit distortion; this wild-type yardstick comes first. |
| Why did the literature landmarks barely help? | The network seems to learn what the landmarks carry from the spectra and correlations alone (ED Fig. 2). |
| How fast is it? | About 36 s for a 64-channel lab recording on 8 processor cores, both models. |
| What is the sealed test set? | 12 mice (97 shanks) chosen by a hash of the mouse ID before training; it will be scored once, with the analysis fixed in advance. |

## 8. Headline numbers card

All with the simulated plan (true tip moved 500 µm, tilted 5 degrees) unless stated. Brain = 40 µm bins, right
division of 12 (plus fiber tracts, ventricles, outside). Hippocampus = contacts within one contact of the expert label.

- Brain, held-out mice (folds 1-4, 314 mice): **80.7%** (79.4-81.9). Without a plan 76.3%. Plan alone 61.5%.
- Brain, each IBL lab held out (156 mice): **71.3%** (69.7-72.9). Without a plan 60.5%.
- Brain, UCL lab held out (10 mice): **82.8%** (78.4-87.0).
- Calibration error 0.120 before, 0.025 after one temperature; 0.017 without a plan.
- Track: tip a median 329 µm from the traced tip (plan 500 µm); better than the plan on 84% of shanks. Without a plan,
  690 µm.
- Short probes (0.64 mm) 70.7%; 100 µm spacing 78.4%; LF band only on 0.64 mm 64.5% (network calls, held-out mice).
- Hippocampus: 82.4% labs seen, 69.5% IBL held out, 79.1% Allen held out; 8 regions 88.5%, 79.5%, 86.3%. Experts
  85.5%.
- Our lab: dentate at both DS sinks, Brain 48/61, Hippocampus 47/61; the two agree on a median 87% of contacts.

Never round these up, and never drop the test name.

## 9. Files and figures to use

| What | Path | Use for |
|---|---|---|
| Summary deck (14 slides, light theme, all numbers) | `Tool development/Leadline/Leadline_summary_122626.pptx` | Reuse layouts, stat cards, the install slide, the review table |
| Paper draft (13 pages) | `Tool development/Leadline/paper/Leadline_draft_2026-12-26.pdf` (and `.docx`) | Speaker notes, Table 1 (inputs), Table 2 (results), figure legends |
| Fig. 1 | `Tool development/Leadline/paper/figures/fig1_leadline.png` (`.pdf` for vector) | a: inputs and outputs; b: one lab recording with DS sinks in blue |
| Fig. 2 | `Tool development/Leadline/paper/figures/fig2_data.png` | Training data and coverage |
| Fig. 3 | `Tool development/Leadline/paper/figures/fig3_brain.png` | Accuracy, recall per division, novelty, calibration, errors, track |
| Fig. 4 | `Tool development/Leadline/paper/figures/fig4_probes_plans.png` | Short and sparse probes, missing bands, plan quality |
| Fig. 5 | `Tool development/Leadline/paper/figures/fig5_hippocampus.png` | Hippocampal layers vs experts; the short-span fix |
| Fig. 6 | `Tool development/Leadline/paper/figures/fig6_lab.png` | Our 77 recordings by group |
| Extended Data 1-3 | `Tool development/Leadline/paper/figures/ed1_audit_baseline_regression.png`, `ed2_sources_landmarks.png`, `ed3_formats.png` | Backup: audit, trees, landmarks, formats |
| The tool's page | `Tool development/Leadline/paper/figures/gui_page.png` | Slide 16 |
| DS two-sink picture | `_Jarvis/Lab Figures/PTEN POSTER/Menus, etc/DS2_Blade_by_Blade_121626/deck_figs/01_two_sinks.png` | Slide 3: what a DS sink is (a control mouse) |
| Whole-brain findings deck | `Tool development/Sexton Global/v2/Sexton_Global_findings_122526.pptx` | History slide; landmark results |
| Literature landmarks | `Tool development/Sexton Global/v2/literature/LANDMARKS.md` | Backup: the 46 landmarks and their sources |
| Hippocampal model history | `Tool development/Sexton BroadBand/v5/README.md` and `STATUS.md` | The short-span flaw and its fix |
| DS1/DS2 method deck | `Tool development/ICA/DS Signatures/out/DS1_DS2_Pipeline 2026-12-14 v2.pptx` | Background on DSs if the committee asks |
| Coverage map (interactive 3D) | `Tool development/Sexton BroadBand/sexton_coverage_map.html` | Optional live demo. It shows the earlier hippocampal data pool of Dec 11, not Leadline's training set; say so |
| Reviewer rounds | `Tool development/Leadline/review/REVIEW_ROUNDS.md` | Backup: how the work was stress-tested |
| Model card, README, changelog | `Tool development/Leadline/MODEL_CARD.md`, `README.md`, `CHANGELOG.md` | Intended use, limits, what changed |
| Example inputs | `Tool development/Leadline/examples/` | A live "this is all you give it" moment |
| Release files | **local only**: `E:\Sexton Data\Leadline\release_1.1.0` | Not needed for the talk |

**Rebuilding figures or the deck** needs the lab PC: the result files are local only (`E:\Sexton Data\Leadline\paper`)
and the lab comparison files are kept out of git because they hold recording keys. On any other machine, use the PNG
and PDF figures as they are. On the lab PC: `LEADLINE_RELEASE=L3s python paper/code/figures.py fig3` (any figure
name, or none for all), and `python deck/deck_data.py` then `node deck/build_deck.js` (pptxgenjs; see the top of the
script for its module path).

## 10. Do not

- Do not show per-recording lab pages, recording names, or anything split by genotype.
- Do not present the DS check as accuracy against histology. It is a physiological check, and older recordings fail it
  more often.
- Do not type numbers by hand into new figures; take them from the paper, the summary deck or `paper_numbers.py`.
- Do not call any result a test-set result.
- Do not crowd slides: one message per slide, one figure (or two panels) per slide, the finding in the heading.
