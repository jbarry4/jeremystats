# Sexton v3 status

Update this file at every milestone (Constitution 6.7). Newest entries go at the top of the log.

## Where things stand

| Phase | State | Notes |
|---|---|---|
| P0 Constitution, plan, registry | done 2026-12-14 | Decisions D1–D6 answered (D1 yes: our recordings join no-label pretraining) |
| P1 Plumbing | built, running | `sexton/` package; VACC arrays streaming since 2026-12-14 15:10 |
| P2 Tier A + test set freeze | done 2026-12-14 | Test set frozen: 34 mice, 209 units, hash 5e0cc9303945acca (v3/test_set.json) |
| P3 Ingest everything else | running | See the source table below |
| P4 Baselines | queued | trees baseline behind enrichment |
| P5 Pretraining | queued | round 3, two arms |
| P6 Rounds R1–R6 | R1–R3 queued | |
| P7 Final | not started | |

**Target (user, 2026-12-14):** 90% within one contact and on cell-layer detection (CA1 pyramidale, granule layer), with exact-layer accuracy shown beside the label ceiling. Judged on held-out mice and leave-one-source-out, never on training mice.

## Sources

| Source | Units planned | Where built | State (2026-12-14 16:30) |
|---|---|---|---|
| shuman_000638 | 65 (22 included: controls, HPC + EC shank) | lab PC | 22 built at 21.5 µm pitch |
| aeryjones2021_000165 | 2,102 (1,011 vehicle) | PC + VACC | 926 built; 2 refused (2.2% and 2.8% clipped) |
| ibl | 446 | VACC | 83 built; 32 not public (404); 90 failed on bugs since fixed, rerun queued (7199543) |
| ibl_agg | the IBL probes marked missing | lab PC (250 Hz aggregate) | to plan after the IBL rerun |
| allen_vc_raw | 281 | VACC | 70 built, 1 missing, running |
| allen_vbn | 861 | VACC | 154 built, 20 missing, running |
| openscope_dandi | 703 (9 dandisets) | VACC | 562 built, running |
| shield_001051 | 242 (after ID dedupe) | VACC | 151 built, running |
| buzsaki_dandi | 1,396 (000003 / 000552 / 000568) | VACC | waiting for its slot (7198749) |
| buzsaki_globus | 516 | VACC | 183 built, 3 missing, running |
| steinmetz | 50 | VACC | 50 built |
| map_000363 | 82 (spike band only) | VACC | 12 built, running |
| pfcmap_001260 | | VACC | 11 built |
| peyrache_000939 | 31 | VACC | 31 built |
| cp_002096 | 212 (drug sessions out) | VACC | 94 built, 1 too short, running |
| singer_001371 | 132 | VACC | 0: files say millivolts, hold microvolts; fixed, rerun running (7199542) |
| dvorak2021 | 8 | VACC | 8 built |
| barry_kcnt1 | 156 (pretraining only) | VACC | 15 built, 1 with no awake stretch, running |
| barry_pten_other | 50 (pretraining only) | lab PC | 10 built; pushed when done |
| pten_baselines | 12 (never trained) | lab PC | 8 built; pushed when done |

## Queued to start by itself (2026-12-14 ~16:40)

| Job | What | Starts when |
|---|---|---|
| sx3_aery2, os2, vbn2, vc2 | second passes of the four big arrays | each first array ends |
| sx3_singer2 (7199542), sx3_ibl2 (7199543) | reruns with `--redo-failed` | now; after the IBL array |
| sx3_enrich (7199875, 60 tasks) | theta-gamma, ICA and waveform features for every shard | every public build array ends |
| sx3_units (7199876, 16 tasks) | spike-sorted unit features | same |
| sx3_enrich2 (7199547), sx3_units2 (7199548) | the same for late arrivals | every rerun and late array ends |
| sx3_trees (7199189) | Phase 4 baseline: v2 trees on the v3 store, fold 0 | enrichment and units end |
| sx3_r1feat / r1raw / r1both (7199190–92) | Round 1: features only, raw only, both; S model, 20k steps, fold 0 | same |
| sx3_r2nocsd / fixfb / nolm / noext (7199506–09) | Round 2: one piece of built-in knowledge removed each | round 1 ends |
| sx3_r3preall (7199532) | Round 3: no-label pretraining with our recordings (KCNT1, PTEN other days) | round 2 and KCNT1 end |
| sx3_r3prepub (7199533) | Round 3: no-label pretraining, public data only | same |
| sx3_r3ftall / r3ftpub (7199534–35) | fine-tuning of each on round 1's units | its pretraining ends |
| sx3_loso_* (7199699–701) | leave one source out: 000165, 000638, Buzsáki databank each scored unseen | round 1 ends |
| sx3_buz16, vbn3, ibl3, kcnt1b, singer3 (7199602–07) | extra parallel build tasks (16, 8, 8, 6, 4) added 16:55 | running |
| sx3_singerR, buzR, kcnt1R (7199795–97) | `--redo-failed` passes for transient failures | their source's arrays end |
| sx3_vc3, sx3_map2 (7199823–24) | 8 more VC raw tasks, 6 more MAP tasks (added 17:25) | running |

Enrichment (7199875) and unit features (7199876) now wait for every build array except KCNT1, so rounds 1–3 see all public data; enrich2/units2 wait for everything including the redo passes.

- **Speed:** the GPU smoke run (S model, batch 48) trains at about 4 steps/s on an H200, so 20k steps is about 1.5 h.
- **Data per run:** each run writes the exact unit list it used (`runs/<name>/units.json`). Later rounds pass `--units-from r1_both_f0` to train on the same data.
- **Not in round 1:** the Buzsáki databank builds (sx3_bglob, 516 units) started later and are not a round-1 dependency. They join from round 2 on.

## To do when ingest ends

1. **Mirror to E::** `bash tools/mirror_pull.sh` (pulls every source; already tested on Steinmetz).
2. **IBL probes missing from the public database:** about 30% of the IBL attempts so far are 404 on openalyx (not public, as in v2). Fill them from the local 250 Hz aggregate:
   - `bash tools/mirror_pull.sh ibl` (brings the status files);
   - `python -I sexton/run.py plan ibl_agg`;
   - `python -I sexton/run.py build ibl_agg` on the PC;
   - `bash tools/push_local_shards.sh ibl_agg pten_baselines`.
3. **Failed units:** rerun them with `--redo-failed` after reading `status/<source>/*.json` errors.

## How to run

- **Plan (PC):** `python -I sexton/run.py plan <source>` writes `E:\Sexton Data\v3\units\<source>.jsonl`.
- **Deploy (Git Bash):** `bash tools/deploy_vacc.sh` copies the code and unit lists to `<temp>/sexton_v3`.
- **Launch (VACC):** `sbatch --array=0-5%6 code/v3/slurm/build_array.sh <source> 6 [--where key=value]`
- **Status (VACC):** `bash code/v3/slurm/status.sh` gives unit states per source, the queue, the quota and the store size.
- **Resume:** jobs skip done units and free stale locks themselves, so a resubmitted array picks up where the last one stopped.

## Measured facts to build on (2026-12-14)

**VACC**
- Temp quota 295 GB used of 1,000 GB. `mmlsquota -Y` reports KiB.
- Partitions:
  - `short` 3 h; `general` 2 days; `week` 7 days.
  - `nvgpu` 2 days: H200 on 17 nodes, H100 on 2, rtx6000 on 6.
  - `gpu-preempt` H200; `gpu-debug` A100, 3 h.

**E:** 443 GB free at the start of the day.

**IBL**
- Streams by byte range through the `.ch` chunk index and `mtscomp.Reader` over `HttpFile`.
- One probe takes about 6.5 minutes and 2.9 GB of transfer (20 min of LF plus 60 AP windows). The shard is 102 MB.
- IBL warns that its shared public login "will be retired soon"; an IBL account may be needed later.

**Allen Visual Coding raw data (S3)**
- `lfp_band.dat` and `spike_band.dat`: int16, 384 channels.
- About 0.2 µV per count, against the NWB.
- Raw LFP sample = 2 × the NWB LFP index; the channel map is the identity within ±4 channels.

**OpenScope**
- Older layout: float32 volts, 31 s × 2-channel chunks; about 1.2 GB per 100-row unit.
- Newer layout: int16, 78,125 × 64 chunks; about 0.3 GB per unit.

**000165** stores microvolts with conversion 1.0 (unit attribute 'microvolts'); `to_volts()` handles it.

**000638 contact pitch**
- Estimated 21.5 µm (`tools/pitch_000638.py`).
- Authors' layer spans against the atlas: 21.0 µm (fissure) and 22.4 µm (granule).

**Buzsáki databank**
- Globus guest collection 188a6110-96db-11eb-b7a9-f57b2d55370d, HTTPS `https://g-37a367.d7cfca.08cc.data.globus.org`.
- Public: anonymous byte ranges work; listing goes through the Globus CLI login.
- Senzai sessions carry `--LFPbasedLayer.mat` (author LFP layer calls).

**Other**
- UVM VACC Globus collection: 32e1e20d-e03e-45e0-a24c-f7c1cc326fcb.
- MRC BNDU dentate-spike waveforms (8 mice) are on netfiles `raw/mrc_bndu`, licensed CC BY-SA 4.0. The C mice are 000165 mice, so they are kept for checks, not training.
- PTEN baselines are raw 30 kHz: m2, m21, m22, m23, m24, m26, m46, m47, m51, m59, m60, m61.

## Phase 2 result: v2 against human layer calls (development mice only)

From `tools/score_v2_tierA.py`, written to `scans/v2_vs_tierA.json`. "Within k" counts a contact correct when the authors' layer sits within k contacts of it.

| Set | Contact spacing | Mice / units | Exact | Within 1 | Within 2 | One-shift frame correction |
|---|---|---|---|---|---|---|
| 000165 Aery Jones, linear | 50 µm | 8 / 24 | 64% | 82% | 93% | 65% / 84% / 94% (shift 40 µm) |
| 000638 Shuman | 21.5 µm (estimated) | 10 / 10 | 36% | 43% | 50% | 54% / 61% / 67% (shift 100 µm) |

- **000638 entorhinal shanks:** v2 calls 68% of their rows hippocampal. v2 never saw entorhinal cortex.
- **The 000638 offset:** a 100 µm offset, and the authors' "Pyr" band is about 9 contacts (about 190 µm). That points to a label-convention difference, the kind v3 learns per source.

## Training side (written 2026-12-14)

- **`sexton/data.py`:** index of shards; test mice excluded; folds by mouse hash; soft layer targets; views and augmentations; lazy memory maps.
  - Python 3.14 starts DataLoader workers with forkserver, so the dataset is pickled; a pickled memmap carries the whole file. That caused an OOM on the first GPU run.
- **`sexton/model.py`:** Sexton-T. Filterbank tokens (LFP + CSD), fast-band tokens, v2 summary token, depth code, factorized depth/time attention; layer, subfield, region and landmark heads.
- **`sexton/train.py`:** AdamW, cosine schedule, bf16, checkpoints every 10 minutes with resume, development evaluation, `--pretrain` (masked filterbank powers), `--no-raw`, `--no-feat`.
- **`tools/baseline_trees.py`:** v2's ExtraTrees with depth context and frame offsets, retrained on the v3 store.
- **SLURM:** `slurm/train_gpu.sh` (nvgpu, requeue, SIGUSR1) and `slurm/cpu_job.sh`.
- **`sources/pten.py`:** the 12 PTEN baselines from raw Neuralynx (local PC). They are never trained on (`data.NEVER_TRAIN`).

## Log

- **2026-12-18 night: DS review page (v3/ds_review, README there).** Scoring only, nothing trained. Every recording
  Sexton uses from our lab: the 80 Miss check recordings, plus the 36 other KCNT1 WT lab shards (`lab_shards.txt`), which
  were extracted and analyzed on the VACC (`Jarvis_temp/dsreview`). That makes 116 DS separation figures
  (`E:\Sexton Data\v3\ds_review\sep`). DS1/DS2 are split by the both-blades-outward signature (1.3x the median; the DS1
  rule holds). One standalone HTML page (`ds_review/DS_review_<date>.html`) lets the user mark Sexton's placement right
  or wrong and move the probe on the atlas at its true length, with the CSD on the same depth scale. It has the
  KCNT1-seven tab and the latest report, and saves the feedback in the browser or inside a saved copy. Sexton's
  readings: 80 Lab-S (Localizer), 7 Lab-S (lab track, out of fold), 8 public L (Localizer 12-15), and 21 none. The store
  keeps those 21 for no-label pretraining only, and `data.Unit` refuses to score them; **the guard was not worked
  around**. The user decides whether the Localizer reads them. The feedback is for Sexton v4: placements on trainable
  WT may become labels (leave-mice-out), and mutant or CNO days only score. The first email (12-18
  night, 4.6 MB attachment) arrived WITHOUT the page: the deployed Jarvis Mailer has no attachments and answered
  ok/sent 1 anyway. On 12-19 the page was committed alone (2b9b8929, master) and a second email sent the GitHub link
  (`ds_review/code/send_review.py --link`).
- **2026-12-18 evening: Miss check, third round (notes on the second-pass deck).** Maps now carry the DS sinks, source
  and cell firing on the probe line and every map slide shows placement and DS signal separately (m46 s1 and m23 s5:
  right place, no two-blade DS signal). m28 s2's cropped stripes: two contacts off the lab list plus two clipped
  events. m53 s7: the sheet's path points at the wrong file (2025-03-06_13-17-00, 6.8 h of noise); the real s7 is
  2025-03-04_17-03-31 (Hit). 56/60 agree. Deck: v3/miss_check/Miss_check_v3_for_feedback.pptx.
- **2026-12-18: Miss check, second pass (the user's comments on the 12-17 deck).** Scoring only, under the 12-17
  go-ahead; nothing trained. Every recording of the 12-17 check (60 PTEN on the DS sheet, 20 KCNT1) read WHOLE on the
  VACC from netfiles (`Jarvis_temp/misscheck2`: data/ 1250 Hz LFP + 250 Hz MUA, results/; code in
  `v3/miss_check/v2/code`). Findings: the smooth streaks were slow potentials under the events (the 12-17 contact
  sheets averaged raw signal; each event minus its own 50-80 ms baseline removes them); 104 more bad contacts in 35
  recordings (bracket and gain tests against the two neighbours; on the 2026 KCNT1 probe CSC43 reads 5-13% low in 9 of
  12 sessions: the thin sink inside the source); artifact events dropped (steps, clipping past +-3 mV, bursts on every
  contact); the 12-17 source came from the reading's single best row (often the probe's end): now every row is tried,
  with shape tests (brief, events agree, cells fire within 160 um, not at a CA1 pyramidal call). Rule: 30 clean DSs,
  sinks both sides 60-500 um, each >= 0.25 of the source; WT keeps the 0.35 balance, mutants (PTEN KO, DKO, KCNT1
  Het/Hom) drop it (the user: a dominant blade is the PTEN result). 55/59 PTEN agree with the sheet (Hits 38/38, Misses
  17/21; 12-17: 48/60); leave-one-mouse-out re-tuning 53/59. NOT a clean test (steps built while looking at these).
  m53 s7 (2+ h) still extracting on the VACC. Sexton cross-sections for every recording (tools/loc_map.py, PTEN-map
  style) in E:\Sexton Data\v3\maps\misscheck_v2; the Localizer's atlas view now draws a clean line with a blue haze
  (engine/atlas_match.py `tracks`). Deck: v3/miss_check/Miss_check_v2_for_feedback.pptx. The Localizer's own chip
  still runs the 12-17 check (v2 not ported yet). bioRxiv refused the paper's full text (abstract only).
- **2026-12-17: Miss check, and the go-ahead to SCORE mutants and CNO days (constitution 2.6).** The user asked
  whether the Localizer can tell a "Miss" from a usable recording, using the lab DS sheet's PTEN Hits / Misses tabs
  ("you can use those to see if on the WT, and Mutant variants (and CNO variants) if our localizer holds up"), and
  then to classify seven KCNT1 recordings (WT 894 s1, 461 s2; Het 460 s1, 812 s5, 475 s1; Hom 827 'None', 486 s5).
  - Scoring only. Nothing trains, tunes or selects a Sexton model on these readings.
  - Frozen before any mutant or CNO reading: bundle Lab-S-4fold (manifest a16bdfa42954b099; weights k0 bd1991526e9f4372,
    k1 9fec239e91bdacd0, k2 849fe33a0d48b808, k3 1dbfbbec008b13e4) and sexton/dsblades.py 1b28ca835f76536d. The
    held-out member reads every session of a curated mouse, CNO days included (jobs.lab_choice).
  - Protocol: the Miss rule is set on the 12 PTEN WT baselines alone (8 Hits, 4 Misses) and written down before any
    CNO, PTEN KO, DKO or KCNT1 reading is opened; those are the test. m6 stays out (user's rule).
  - Mutants are read with `localize_batch.py --allow-listed-mutants --goahead "<words>"` (this run only;
    localizer.json unchanged); every such localization records the go-ahead.
  - EXCLUDED_MUTANTS.csv gained four sheet recordings it lacked: m2 s8 and m60 s4 (folder m60s7jul10), CNO days;
    m10 s4 and m5 s2 (folder M5s2bnov16), KO.
  - **Rule frozen 2026-12-17 ~13:20, before any test reading was opened:** `Sexton Localizer/engine/misscheck.py`
    sha256 1ce907b2d1f8685d. Hit = event-locked DS sinks on both sides of the source, 60-500 um from it, off the end
    contacts, each at least 25% of the source and 35% of the other (the reading's own thresholds). Development (12 PTEN
    WT baselines): 12 of 12 on the Localizer's sample; 10 of 12 on the store's sample of the same recordings (m24 and
    m46 flip to Hit there). One choice made on those 12: reach 300 -> 500 um (m22).
  - Secondary readings named before the test (descriptive only): the reading's own two_blades, and "the lab model's
    call has a granule layer".
  - **Result (v3/MISS_CHECK.md, figures and data in v3/miss_check/):** on the 48 PTEN test sessions (29 mice) the
    frozen check agrees with the sheet on 36 (Hits kept 25/31, Misses caught 11/17); with borderline Hits counted as
    Miss 38. WT CNO days 10/11, DKO 10/11, PTEN KO 16/26 (10 of the 12 errors: the reading's source picked at the
    probe's end, lopsided blades the lab kept, striped contacts). The reading's own two-blade flag scores 35/48, so
    the stricter check adds little. A second sample (store shards): 30/44. KCNT1: all 11 Locked sessions read Hit
    (520 s3, Panned only, not read); 521 s1 ("Bottom blade does not seem to have been captured") reads Miss.
  - The seven pictured KCNT1 recordings (check, blind reader, Sextant): Hit 460 s1 and 475 s1; Miss 461 s2
    (subiculum; the check's Hit came from a striped contact), 812 s5 (borderline), 827, 486 s5; 894 s1 uncertain
    (the check says Hit, but its patterns do not sit at Sextant's dentate and a step artifact dominates the mean).
  - A fact-check (one agent, read-only) found 14 problems in the first draft; all corrected. The method-critique
    agent did not run (usage limit); its checks were done by hand (frozen-file hash asserted in run_check.py; the
    engine's check equals the frozen file on all 81 localizations).
  - In the Localizer: the check under the DS reading (engine/misscheck.py, jobs.py, app.js; add_misscheck.py for
    saved ones); localize_batch.py --list / --allow-listed-mutants --goahead.

- **2026-12-16 evening: our lab track (v3/LAB_TRACK.md).** The user allowed our WT to train, leave-mice-out only
  (mutants never), with Sextant's layers and the curated DS work as truth, and asked for lab-only vs whole-model
  training and an automated DS1/DS2 reading for offline and live use.
  - 24 curated WT (11 PTEN controls, 13 KCNT1 WT), 4 folds by mouse (`tools/lab_labels.py`, `train.py --lab`).
  - The public model (L + reduced anchors) on them: 41.2% exact, 48.1% within one contact; it calls the lower blade's
    molecular layer hilus 64% of the time (`lab_figs/confusion_base.png`).
  - Our lab only, S from scratch: 59.2% / 66.8% (the best); public model fine-tuned on our lab only: 52.3% / 60.0%;
    our lab added to the public training: 50.7% / 58.4%.
  - On 114 public probes like ours: adding our lab costs nothing (76.5 vs 76.6 full band, 83.0 vs 82.7 LFP only, within
    one); fine-tuning on our lab only loses 13-15 points; the lab-only S model cannot read them (9.6 / 0.2).
  - `sexton/dsblades.py`: dentate spikes from the CSD (the LFP misses them where the reference carries them), the
    two-sided reading (all 7 PTEN controls, as curated; but it reads "both" on every recording, so it does not yet tell one blade from two), zones, a prior. As a prior on the public model: hilus where there
    is none 214 -> 22 contacts, lower blade found 15% -> 64%, 41.2 -> 48.2% exact; on the 13 KCNT1 WT (never used to
    design it) 39.0 -> 42.9% exact, false hilus 110 -> 12. In the Localizer (panel, "With dentate spikes" call, live)
    and the `Lab-S-4fold` bundle.
  - A three-agent code review found 22 issues (21 confirmed), all fixed before the final numbers: the guard let copies
    of listed KCNT1 mutants through (fixed, 2,152 path forms tested); the held-out member is now chosen by mouse for
    every input (raw, copy, re-read, replay, live); folds frozen (`lab_folds.json`); DS events deduplicated across
    overlapping windows; live DS reading resets on seeks and probe moves. A fact-check of the write-up and deck (245
    claims, 12 problems, all corrected) found the DS reading says "both blades" on every recording (it does not yet tell
    one blade from two) and that its prior helps only the public models out of sample. Deck:
    v3/Sexton_lab_track_121626.pptx (14 slides).

- **2026-12-16 03:20: the program the user set on 12-15 is complete; the loop is stopped.** Theta CSD review pages,
  rounds 5-7 (35 GPU runs), the offline studies (ensembles, views, atlas-track decoding, live replay benchmarks), the
  Sexton Localizer with its stream mode (Lucidify bridge), our 29 WT recordings localized in it, and the deck
  v3/Sexton_v3_localizer_and_exploration_121626.pptx. Findings and the recommendation (L + reduced anchors) in
  v3/EXPLORE.md "Conclusion of the exploration". Waiting on the user: the selection rule, then the final model on every
  non-test mouse, the one-time test score and the v3 PTEN maps; atlas-track decoding as default; review notes as
  labels; rotating the Lucidify token. Nothing is queued on the VACC.

- **2026-12-15 23:15: our WT through the localizer (L-plain-5fold, full reading; localizations/batch_20261215-182218.csv).**
  25 of 29 localized. 3 KCNT1 sessions failed on a spike-band window that crossed a recording gap (the read came
  back empty; `readers.read_fast` now pads short reads with zeros) and one (m591 s1) had only 60 s awake: retried with
  the fix and m591's second session (running). The batch began before the CSD odd-contact fix, so every result's
  evidence is being recomputed (`refresh_evidence.py`; calls unchanged).
  - **PTEN WT baselines:** 8 of 12 read as one CA1-to-dentate sequence (pyramidale centre 80-210 um below the top
    contact, fissure 510-630 um, granule layer 700-950 um). 4 do not: m23 (oriens, then "other" for 58 contacts), m24
    (no pyramidale), m47 (subiculum, molecular layer, "other"), m51 (subiculum, then dentate). The five fold models
    agree on only half their contacts there (0.49-0.75). The 12-14 readings showed the same pattern for models that
    read the summary features (about 7 of 12 clean; raw-only models were clean on all 12). Not used to choose
    anything (Constitution 2.5); reported as the localizer's honest output, with its own low agreement.
  - **KCNT1 WT (first session per mouse):** 10 of 13 localized read as CA1-to-dentate stretches at various depths
    (m815 enters at cortex and ends at the granule layer; m894 ends in CA3); m461 and m814 read as cortex or white
    matter then "other".
  - **00:00: all 29 done.** The four retries localized (m1619, m416, m529 first sessions with the padded spike-band
    read; m591 from its second session): m529 runs from cortex to CA1 lacunosum-moleculare, the other three span CA1
    to the hilus. Every result's evidence recomputed with the corrected CSD rule (0-6 isolated contacts left out per
    probe). The library holds 29 localizations: 12 PTEN WT baselines, 17 KCNT1 WT mice.

- **2026-12-15 20:40: loop ticks (every 30 min, the user's /loop).** Every round 6 pack is on a GPU now (B on
  gpu-debug, C finished, D-J on nvgpu). Results so far in v3/EXPLORE.md: the live call settles by 30 s with full markers
  and is 85% (VBN) at 30 s with markers from the data so far, 88% by 4 minutes; full band 62% at 30 s, 70% by 2 minutes
  (fold 1). The localizer gained a size-L reading behind the fast live one (every 60 s of data) and a bounded marker
  refresh (last 10 minutes). WT batch at 17 of 29. Dumps 21 of 25; offline study and template decoding wait on them.

- **2026-12-15 18:45: the main test moves to recordings like ours; the localizer GUI and its stream mode are built.**
  - **The user, mid-turn:** "the main test should be done on the high recording LFP data sets ... similar to ours ...
    not the limited weird ones"; then "limited recordings add complementary info/training; high quality recordings
    will be modified to match the limited recordings ... But limited recordings should not be tested as a measure of
    performance." So: Shuman (000638) and Aery Jones (000165) train only and are never a score. The main test = the
    Neuropixels sets (full band: IBL, Allen VC raw; LFP only: VBN, OpenScope, SHIELD), probes holding CA1 pyramidale and
    the granule layer, scored against the published atlas labels, in the physiology frame, and with one best shift
    per probe (`tools/main_test.py`, v3/main_test.md). Unseen-lab test = IBL held out and the Allen pipeline held out
    (`--loso` now takes a list; `--dev-max` caps scored probes, like-ours first).
  - **Where the models stand on the main test (five folds):** full band within one contact 70-72%, cell rows 52-57%,
    best shift 77-79%; LFP-only sets 86-88% / 75-77%. Size barely matters (S 71.7, XL 72.4); the anchors cost 1-2
    points here (their gain was on the two hand-labelled labs). Allen VC is 41% in the physiology frame: the models
    reproduce its 150 um registration offset. The proposed selection rule is revised accordingly (EXPLORE.md), for the
    user's approval.
  - **Round 6 re-planned (`slurm/launch_round6b.sh`, `launch_round6c.sh`):** every pending pack now holds IBL / Allen
    hold-outs only; limited-lab hold-outs cancelled (pack A, r5 *_loso_shuman/aery). New arms `--limited` (a
    high-quality probe shown as a limited one: the user's rule, and domain randomisation) and `--no-extra` (what ICA
    and the Kilosort sorts add on the main test). Packs B (gpu-debug) and C (nvgpu) running; D-J queued.
  - **ICA and Kilosort (the user asked):** ICA has been in the inputs since 12-14 (8 FastICA generator loadings per
    row on the CSD, sexton/enrich.py); Kilosort enters as the sorts the sources published (IBL, Allen VC, VBN,
    OpenScope: 1,940 probes; sexton/units_feats.py), hidden half the time in training because our recordings have none.
    We never ran Kilosort ourselves. `--no-extra` on the main test measures their worth.
  - **Self-driving principles (v3/SELF_DRIVING_IDEAS.md):** map-matching localization (Monte Carlo localization against
    the atlas), temporal fusion and Kalman border tracking, domain randomisation, a data engine (shadow mode, triggers,
    auto-labelling), uncertainty, two speeds, replay benchmarks. Built into the localizer: atlas match, Kalman borders,
    session logging; `tools/live_bench.py` (7226398-99) scores live localization after 30 s, 1, 2, 4 minutes.
  - **Sexton Localizer** (`Tool development/Sexton BroadBand/Sexton Localizer/`, README.md, INTEGRATION.md): a local web
    app (127.0.0.1:8771; `Start Sexton Localizer.bat`). Drop a recording (Neuralynx folder, Lucidify snapshot, flat
    binary, shard) -> the same shard builder, v2 features and enrichment as training -> model bundle (five fold models
    averaged) -> anatomical-order call, per-contact probabilities, fold-model agreement, evidence (theta CSD,
    sharp-wave CSD, depth curves, markers and their agreement), atlas match, review notes; saved and listed. The lab
    rule is checked at the door (EXCLUDED_MUTANTS.csv by folder; listed mutants refused). Live mode: replay any folder
    (play, pause, speed, seek) or the rig through the Lucidify bridge; first call at 30 s, Kalman-tracked borders,
    checkpoints. Bundles exported with `tools/export_bundle.py` (L-plain-5fold default, L-anchors-5fold, S fast).
  - **Our WT through the localizer:** `localize_batch.py --pten-wt --kcnt1-wt` running on the PC (12 PTEN baselines,
    17 KCNT1 WT mice, first session each; L-plain-5fold). Scoring only; none of it tunes anything (Constitution 2.5).
    The five fold models often disagree on these recordings (m2: 53% agreement in the pyramidale band).

- **2026-12-15 18:00: the user's next program (theta CSD, exploration, then a localizer GUI with a stream mode).**
  - **Theta CSD review (the user: "not the raw theta traces. A theta CSD please"):** `theta_review_extract.py` now
    averages every high-theta window on the theta troughs of the strongest-theta row (about 400-450 troughs per
    probe; 4-12 Hz and 2-30 Hz); `theta_review_figs.py` draws the theta-cycle CSD with the averaged LFP over it,
    one 2 s stretch of theta CSD, then the rails and curves as before. Contacts whose own CSD swamps the rest are
    left out of the CSD and marked. v3/theta_review/theta_review_csd.pdf (the raw-trace PDF is kept).
  - **Round 6, exploration (v3/EXPLORE.md):** new options `--lowpass-all`, `--pitch-aug`, `--crop-ca1`,
    `--anchor-edge-rows`, `--dann`, `--extra2`, `--label-sd` (data.VIEW_OPTS / SRC_IDS; runload sets the inputs a
    run trained on, so older runs read as before). Smoke-tested on the PC (all options at once, 4 steps, scoring).
    `sexton/enrich2.py` (26 literature markers per row) running as 7225682 (60 tasks). Size-S packs of 3-4 runs per
    GPU (`slurm/train_pack.sh`): A 7225749 (gpu-debug, running), B 7225750 (gpu-debug), C 7225751, D 7225752.
    Probability dumps for the offline track: 7225753-56. Round 5 (13 L runs) moved to `nvgpu,gpu-preempt`.
  - **GPU access:** fair share 0.31; an nvgpu job was estimated to start 2026-12-18. CPU training is not viable
    (more than 40 s per size-S step on a 32-core EPYC); PC inference: S 0.1 s, L 1.1 s per 64-row window.

- **2026-12-15 15:30: the user's comments on the overnight deck; all four follow-ups started ("go for all of them"; walking theta may be guessed from the signal).**
  - **Round 5 on the VACC (`slurm/launch_round5.sh`, size L, same budget as r4_LancRed):** r5_LancDS_f0-f4 + _loso_shuman + _loso_aery (reduced anchors + the DS reversal A11; DS1/DS2 stay out; 7220542-48) and r5_LancNoAJ_f0-f4 + _loso_shuman (Aery Jones's layer borders never train the layer head, its subfield/region labels still do: `train.py --no-layer-sources aeryjones2021_000165`, `data.make_sample(no_layer_sources=)`, checked on two 000165 units: layer weight 8 -> 0, subfields unchanged; 7220549-54). All pending on GPU priority at 15:30.
  - **Theta review for the user's eye (`tools/theta_review_extract.py` on the VACC, `tools/theta_review_figs.py` on the PC; v3/theta_review/theta_review.pdf):** 3 development probes each from Shuman, Aery Jones (single shank), Allen VC and IBL; about 15 s of the most theta-rich LFP (continuous where the shard's windows chain, else 8 x 2 s windows joined and marked), the lab's labels, StrataScope's own proposal (stratasteps suggest_ca1 -> suggest_hilus -> suggest_ml, depth curves only), Sexton's held-out calls (L + anchors, plain L), v2's physiology markers and the depth curves. StrataScope's sp lands 150-400 um too shallow on 12 of 12 (Toothy's ripple-over-theta rule picks the low-theta top of the stretch: no multiunit in these sets, and mean ripple power does not peak at sp); Sexton is within 50 um of the lab's pyramidale on 7 of 9-12.
  - **Why L + anchors loses within-lab cell rows (81.9 vs 91.9):** one Aery Jones mouse. On Ladybug's three recordings the anchored model calls the whole hippocampus "other"; every other probe is equal or better. Without Ladybug (31 of 34 probes): L + anchors 90.2% within one contact, cell rows 89.9%; plain L 89.1% / 91.2%. Reported, not used to choose (dropping a mouse after seeing it would be a post-hoc choice).
  - **Why the labs differ (v3/LAB_LABELS_REPORT.md):** conventions, not mistakes. Both mark the pyramidale about twice the cell-body thickness (Shuman 194 um, Aery Jones 150, atlas 80) and draw a thin dentate molecular layer (172 and 150 vs 215); Aery Jones's CA1 and fissure sit about 65 um deeper than its physiology. Methods read from Feng et al. 2025 and Aery Jones et al. 2021. Recommendation: keep both labs; r5_LancNoAJ decides on data.
  - **Deck v2 for the user:** v3/Sexton_v3_overnight_update_121526_v2.pptx (12 slides; the user's commented v1 left untouched).
  - **Unseen-lab errors are not mostly at the lab's borders:** errors fall within 2.5 rows of a border less often than rows do (Shuman held out 47-50% vs 60%; Aery Jones 68-69% vs 77%). They are whole-layer calls: Shuman's hilus read as granule layer (71-82 rows), oriens read as cortex; Aery Jones's cortex read as oriens or other (134-176 rows).

- **2026-12-15 09:45: everything that can run without the user is done; the 30-minute loop is stopped.** The held-out window readings for both candidates are written: 299 windows each over the five folds (runs/r4_L_both_f*/oof_h3.pkl, runs/r4_LancRed_f*/oof_h3.pkl). Nothing is queued on the VACC. Next, on the user's word:
  1. Approve the selection.
  2. Final model on every non-test mouse (`--fold -1`).
  3. Score the frozen test set once.
  4. Calibrate the haze on the chosen candidate's 299 windows (`pten_map.py calibrate --oof`), read the PTEN baselines with the final model, and draw the v3 maps.

- **2026-12-15 09:30: XL (273M) on five folds: worse than L, so the size curve has peaked at L.**
  - **Five folds:** XL scores 87.4% within one contact (L 88.8), 88.6% within 50 um (89.8), cell rows 85.8% (91.9), pyramidale bands 61.8 (73.5), granule bands 69.6 (73.2). Per fold it ties or edges L on folds 0, 1 and 4 and loses fold 3 (84.1 vs 90.5).
  - **Constitution 7.5 (grow only while scores rise):** the size is L. XL + anchors is not needed.
  - **The experiments are complete.** The remaining steps need the user: approve the selection (L + reduced anchors by the proposed rule, or plain L); train the final model on every non-test mouse (`--fold -1`; train.py now saves the last weights as best.pt when there is no development set); score the frozen test set once; draw the v3 PTEN maps.
  - **Prepared for the maps:** held-out 64-row window readings (v3_oof.py) for the five fold models of both candidates (7213739-48). These are the haze calibration's input; public data only.

- **2026-12-15 08:50: every selection run final; the proposed rule picks size L with reduced anchors (not yet approved by the user).**

  | Arm | Five folds: within 1 / within 50 um / cell rows | 000638 held out: within 1 / cell rows | 000165 held out: within 1 / cell rows | Mean unseen cell rows |
  |---|---|---|---|---|
  | S (5M) | 86.6 / 87.9 / 84.6 | 54.7 / 59.6 | 24.5 / 28.1 | 43.9 |
  | S + reduced anchors | 85.0 / 86.1 / 88.5 | 51.7 / 72.8 | 34.2 / 49.6 | 61.2 |
  | M (29M) | 86.8 / 87.9 / 88.4 | 50.7 / 39.6 | 23.9 / 23.3 | 31.5 |
  | M + reduced anchors | 85.0 / 86.1 / 82.8 | 50.6 / 62.6 | 39.6 / 57.9 | 60.3 |
  | L (154M) | 88.8 / 89.8 / 91.9 | 46.3 / 49.1 | 28.9 / 32.7 | 40.9 |
  | **L + reduced anchors** | 87.1 / 88.0 / 81.9 | **62.4** / 72.4 | 38.3 / 53.0 | **62.7** |

  - **Rule (primary: mean unseen-lab cell rows; guard: five-fold within one contact at least 88.8 - 2 = 86.8):** passes the guard: L (88.8), L + anchors (87.1), M (86.8); fails: S (86.6), S + anchors and M + anchors (85.0). Among those passing, L + reduced anchors has the highest unseen-lab cell rows (62.7 vs 40.9 for L), and also the best unseen-lab within one contact on 000638 (62.4%, the best of every arm).
  - **The cost the guard does not see:** within one lab, L + anchors finds cell-layer rows less often than plain L (81.9 vs 91.9%) and the pyramidale band less often (70.6 vs 73.5%), while finding the granule band more often (83.9 vs 73.2%). The rule weighs the unseen-lab gain (+21.8 points of cell rows) above this; the user decides.
  - With all five folds the anchors' within-lab cost on L is 1.7 points of within one contact (four folds had suggested a gain; fold 3 reversed it).
  - Waiting on XL (273M, five folds, about 09:15): if it beats L within a lab, XL + anchors needs the same two held-out labs before the choice is final.

- **2026-12-15 05:45: size M with reduced anchors, five folds and 000638 held out.**
  - **Five folds:** 85.0% within one contact (M plain 86.8), within 50 um 86.1, cell rows 82.8 (88.4), pyramidale bands 67.6 (64.7), granule bands 85.7 (71.4). On M, as on S, the anchors cost 1.6-1.8 points of within-one-contact; here they also cost cell rows but find the bands better.
  - **000638 held out:** M 50.7% within one contact, cell rows 39.6; M + anchors 50.6%, cell rows 62.6 (+23). **000165 held out (interim, step 16k):** M + anchors 38.8%, cell rows 56.9 (S + anchors 34.2 / 49.6; baseline 24.5 / 28.1).
  - Across S and M, anchors raise cell-layer detection on an unseen lab by 13-23 points and lower within-lab within-one-contact by under 2 points.
  - **Rule check (guard: five-fold within one contact at least the best minus 2 = 86.8):** S + anchors and M + anchors (85.0) fail the guard, M (86.8) and L (88.8) pass. The choice now rests on L and L + anchors in the unseen-lab setting (running: 7209197-205).

- **2026-12-15 04:00: size L (154M) on five folds: the first arm at or above 90% on cell-layer rows.**
  - Five folds pooled, 34 fine-pitch hand-labelled probes:

    | Size (parameters) | Within one contact | Within 50 um | Cell rows | Pyramidale / granule bands |
    |---|---|---|---|---|
    | S (5M) | 86.6% | 87.9% | 84.6% | 61.8 / 67.9 |
    | M (29M) | 86.8% | 87.9% | 88.4% | 64.7 / 71.4 |
    | L (154M) | 88.8% | 89.8% | **91.9%** | 73.5 / 73.2 |

    All hand-labelled probes 90.7%; atlas probes 74.4%. Fold 0 alone showed no gain (86.1%); pooled, the curve rises at every step, most for cell rows and band centres.
  - **Constitution 7.5 (grow while the scores rise, ceiling about 300M):** XL added (d 1024, 16 layers, 273.3M parameters) and queued on five folds (r4_XL_both_f0-f4: 7209206-10, lr 1.5e-4).
  - **The selection rule now needs L in the unseen-lab setting:** with L the best within-lab arm (88.8%), the guard (no more than 2 points below the best) excludes S + reduced anchors (85.0). Queued: L on both held-out labs (7209197-98), and L + reduced anchors on five folds and both held-out labs (7209199-205). M + reduced anchors (7209152-58) and plain M held out (7209159-60) are running or queued. GPU share is about 10-13 at a time, so these land through the morning.

- **2026-12-15 03:25: five folds pooled for size M and the reduced anchors; the selection rule fixed before the next results.**

  | Arm (five folds, 34 fine-pitch hand-labelled probes) | Within 1 / within 50 um / cell rows | Pyramidale / granule bands | All tier A | Tier B |
  |---|---|---|---|---|
  | S, both inputs (5M) | 86.6 / 87.9 / 84.6 | 61.8 / 67.9 | 90.7 | 74.2 |
  | S, raw only | 83.3 / 85.1 / 79.8 | 58.8 / 75.0 | 89.3 | 74.6 |
  | M (29M) | 86.8 / 87.9 / 88.4 | 64.7 / 71.4 | 90.2 | 74.4 |
  | L (154M), folds 0-1 only | 87.0 / 88.5 / 87.8 | 70.0 / 75.0 | 89.9 | 74.9 |
  | S + reduced anchors | 85.0 / 86.1 / 88.5 | 55.9 / 62.5 | 89.6 | 73.5 |

  - **Size:** M matches S on within one contact and adds about 4 points of cell rows; L so far adds nothing over M. The model is not capacity-bound; the data (about 600 mice) and the label conventions are.
  - **Reduced anchors, every setting now measured:** within a lab 1.6 points below S on within one contact (inside the noise), 3.9 points above on cell rows. Unseen lab: 000638 51.7% within one contact / 72.8% cell rows (baseline 54.7 / 59.6); 000165 34.2 / 49.6 (baseline 24.5 / 28.1). Cell-layer detection on an unseen lab rises 13 and 21 points.
  - **Queued:** size M with reduced anchors on five folds and both held-out labs (r4_MancRed_f0-f4, _loso_shuman, _loso_aery: 7209152-58), and plain M on both held-out labs (7209159-60) to separate size from anchors.
  - **Selection rule for the model that will draw the PTEN maps, fixed now, before those results (proposed to the user):** our recordings are an unseen lab judged by anatomy, so the primary score is cell-layer rows on an unseen lab (mean of 000638 and 000165 held out); guard: five-fold fine-pitch within one contact no more than 2 points below the best arm. Today that picks S + reduced anchors (61.2% mean unseen cell rows vs the baseline's 43.9%; within a lab 85.0 vs the best 86.8). The PTEN readings never enter the choice (Constitution 2.5).

- **2026-12-15 02:45: size L (153.9M parameters), fold 0:** fine-pitch tier A within one contact 86.1% (S 86.7, M 88.0), cell rows 86.5 (S 80.8, M 87.0), all units 73.3 (S 74.5), tier B 72.2 (S 72.2). No gain from 30x the parameters on this fold; the remaining folds finish about 03:00 (M) and 04:00 (L).

- **2026-12-15 01:45: size M (29.1M parameters) on folds 0 and 1:** no clear gain over S (5M). Fold 0: fine-pitch tier A within one contact 88.0% vs 86.7%, cell rows 87.0 vs 80.8, all units 74.0 vs 74.5, tier B 72.6 vs 72.2. Fold 1: tier A 91.0 vs 92.4, tier B 77.0 vs 76.5. Folds 2-4 of M (about 02:30) and L (153.9M parameters; about 03:00-04:30) decide on five folds.

- **2026-12-15 01:20: the track's report-back written (v3/TRACK_ANCHORED_REPORT.md)**, in the order the user asked. Queued to settle the leading candidate (reduced anchors): trk_Ered0_loso_aery (7205719) and trk_anc_reduced_f1-f4 (7205720-23). Model sizes M and L run on all five folds.

- **2026-12-15 01:10: the hand-label fake-error test FAILS too; every unseen-lab arm final.**
  - **5a, hand-label style (`tools/conv_check.py`: trk_fakeDn_f0 against trk_Dn_f0, no candidate tracks, convention table fixed):** the learned Shuman offsets for the pyramidale borders are 0.0 um against injected moves of 21.5 and 64.5 um (not recovered). The fake run's predicted pyramidale sits on the faked band in Shuman's training probes (0 um from the faked centre, +32 um from the true one; the base run: 0 um from the true centre). On Shuman's 3 development probes (true labels) within one contact is unharmed (89.5% vs 90.9%) but the pyramidale band centre is found in 1 of 3 instead of 2 of 3. The per-probe shift check reads training probes the model has memorised, so it cannot tell recovery from memorisation (MAP shift 0 on every hippocampal shank in both runs); the entorhinal shanks have no pyramidale and hit the edge of the shift range. Verdict: the trunk takes a lab's convention in, because it can tell the labs apart from its inputs (500 Hz LFP band only in the two hand-labelled labs; 21.5 vs 50 um pitch), so a per-lab table has nothing to absorb. Both halves of 5a have now failed: by the user's rule, the correction machinery (candidate tracks, per-lab conventions, per-probe slips) is stopped and nothing running uses it.
  - **Unseen labs, final (last evaluation; mean of the last three in brackets):**

    | Arm | 000638 held out: within 1 / within 50 um / cell rows | 000165 fine-pitch held out: within 1 / cell rows |
    |---|---|---|
    | B baseline | 54.7 (52.8) / 62.1 / 59.6 | 24.5 (24.2) / 28.1 |
    | F per-source offsets | 42.6 (42.2) / 49.3 / 39.7 | 31.5 (31.3) / 34.5 |
    | anchors full | 40.0 (40.2) / 46.0 / 60.8 | 33.9 (33.7) / 51.1 |
    | anchors reduced (ripple, sharp-wave sink, theta) | 51.7 (51.8) / 58.7 / 72.8 | |
    | offsets + anchors full | 48.7 (48.4) / 54.2 / 66.9 | |

    Nothing beats the baseline on within-one-contact for 000638; every treatment beats it for 000165. Anchors raise cell-layer detection on an unseen lab in both cases (000638: 59.6 -> 72.8% with the reduced set; 000165: 28.1 -> 51.1% with the full set), the part of the target ("down to cell layer") where physiology is most direct.

- **2026-12-15 00:15: anchors in the loss, 000638 held out, final (trk_E0_loso_shuman):** 40.0% within one contact (Viterbi 49.3%) against the baseline's 54.7%. CA1 improves (pyramidale rows 80% vs 65%; ripple anchor 27 um from the predicted pyramidale vs 66) but the dentate flips the other way (lacunosum-moleculare read as molecular layer 54%, hilus as lower molecular layer 65%; DS reversal 154 um from the predicted granule top vs 42, theta peak 89 um vs 48, both in its own loss). The dentate detectors are noisy in the other lab's training data (Aery Jones: DS reversal against their granule top -80 um, robust SD 156; theta -65), so tying the dentate to them pulls it off.
  - **The convention table, fixed, still barely moves (step 10,000):** the largest learned offsets are 1-13 um, none on the faked pyramidale borders. The trunk can tell the labs apart from its inputs (LFP band 500 Hz exists only in the two hand-labelled labs; their pitches differ: 21.5 vs 50 um), so it can learn each lab's convention directly and the table has nothing left to absorb. The hand-label fake test (7205082, about 01:05) will show it: if Shuman's held-out development probes lose accuracy in fakeDn, the trunk took the fake convention in.

- **2026-12-15 00:05: the first five-fold estimate, and the unseen-lab results so far.**
  - **Five folds, round 1 (every non-test mouse a development mouse once; v3/track_summary.md):** both inputs: fine-pitch hand-labelled probes (34) 86.6% within one contact, 87.9% within 50 um, cell rows 84.6%, pyramidale bands 62%, granule bands 68%; all hand-labelled probes (incl. the 200 um four-shank ones) 90.7%; atlas probes 74.2%. Raw only: 83.3% / 85.1% / 79.8% (its fold-0 lead was noise). Per fold (both, fine pitch): 86.7 (9 probes), 95.3 (1), 93.8 (9), 82.0 (8), 81.3 (7). So within a lab the model sits about 3 points under the 90% target on fine-pitch probes; the folds differ by more than any arm does.
  - **Round 3 (pretraining, fold 0, final):** public-only 85.6%, with our KCNT1 WT recordings 86.6% (the 91.0% at step 6,000 was noise). Pretraining does not move within-lab accuracy; its purpose (our recording domain) has no labels to score.
  - **Unseen lab, final:** 000638: B 54.7% (mean of the last three evaluations 52.8), F 42.6% (42.2): the offsets hurt here. 000165 fine-pitch: B 24.5% (24.2), F 31.5% (31.3): they help here. Anchor arms (still running, interim): 000638 anchors full 41.2% at 16k, reduced 51.9% at 8k, offsets + anchors 43.3% at 8k; 000165 anchors full 38.0% at 6k.
  - **Next for the within-lab gap: model size (Constitution 7.5, grow only while development scores improve).** Every run so far is size S (about 5M parameters). Queued on all five folds with round 1's settings: size M (d 384, 12 layers, lr 3e-4; 7205367/69/71/73/75) and size L (d 768, 16 layers, lr 2e-4; 7205368/70/72/74/76). Judged only on the five folds pooled (`track_summary.py`), since single folds differ by up to 14 points.
  - **Why an unseen lab is capped well below 90% at fine pitch:** the two labs place the same borders differently against the same physiology (training folds, anchors_measured.csv): ripple peak against their pyramidale centre +11 um (Shuman) vs -65 um (Aery Jones); theta peak against their fissure -14 vs -65; DS reversal against their granule top +41 vs -80; hilus landmark against their hilus centre -7 vs +40. Their conventions differ by 50-120 um, 2-6 contacts at 21.5 um. A model can match one lab's convention, not both, so "within one contact of an unseen lab's labels" mixes model error with that disagreement. For our recordings (no labels at all) the anatomy, measured by physiology, is the yardstick: hold-out-anchor distances, and the within-50-um score.

- **2026-12-14 23:45: round 2, arm A and the anchor-only arms final (fold 0; v3/track_summary.md).** Fine-pitch tier A within one contact (9 probes, about 11 points each, so read differences under 5 points as noise): B 86.7%; A (atlas labels train subfield and region only) 88.6; no CSD 82.9 (the CSD input is worth about 4 points); fixed filterbank 88.0, no landmark head 87.3, no extra features 88.5, features only + slip 87.5 (none of these pieces matters within one lab); per-probe slip 85.9; anchors in the loss 82.7-84.0 (about 3 points below B within one lab: the literature offsets pull against each lab's own convention); F 87.8. Tier B within one contact 70-73% for every arm that trains on atlas layers (A: 47%, as expected). Hold-out anchors: in-loss anchors sit where the literature puts them (by construction); of the held-out ones only F moves the sharp-wave reversal (40 vs 80 um) and the DS reversal (180 vs 235 um). `track_summary.py` now also shows the mean of the last three evaluations and pools the five folds.

- **2026-12-14 23:20: interim comparison (tools/track_summary.py -> v3/track_summary.md); convention table bug fixed; hand-label fake test rerun.**
  - **Fold 0, fine-pitch tier A (9 probes) within one contact, last evaluation:** baseline B 86.7%, raw only 88.3, features only 84.9, A (atlas trains subfield/region only) 88.2, F (per-source offsets) 87.8, round 2 no extra features 88.5, fixed filterbank 88.0, per-probe slip 85.9, anchor-only arms 82.5-84.3 (at 16-18k), and round 3 with our KCNT1 WT recordings in pretraining 91.0% at fine-tune step 6,000 (within 50 um 92.1%, pyramidale bands 89%; interim). Nine probes move about 11 points each: folds 1-4 (running) decide.
  - **F against B:** tier B within one contact 69.3 vs 72.2 against the published labels, 71.1 vs 67.8 against the offset-moved labels (it learned the physiological frame, as intended). Hold-out anchors that did not set the offsets: sharp-wave reversal 40 vs 80 um, DS reversal 180 vs 235 um; gammas unchanged.
  - **Unseen labs, interim:** F ahead of the baseline at equal steps (000638: 46.9% at step 6,000 vs 35-38% for B at 4-8k; 000165 fine-pitch: 33.7% at 4k vs 27.5% for B at 4k). Final numbers about 00:00.
  - **Bug: the per-lab convention table never moved.** It was held in um and trained by Adam, which moves a parameter by about the learning rate (5e-4) per step: at most about 10 um in a whole run, and arm D's and fakeD's conventions.json stayed empty (no border above 0.5 um). Now held in units of 100 um (`model.CONV_SCALE_UM`, `SextonT.conv_table()`); unit test (scratchpad test_conv_scale.py): a known 40 um border offset is learned as -40.0 um in 20,000 steps, against -7.9 um before. So the hand-label fake test as run could not pass: D stopped (checkpoint at step ~15,000), its check cancelled.
  - **Hand-label fake test, rerun without candidate tracks** (the stopped atlas mechanism stays off): trk_Dn_f0 (conventions for 000165 and 000638 + per-probe slip from step 8,000; 7205080) and trk_fakeDn_f0 (the same with Shuman's pyramidale moved 40 um deeper, widened 1.3x, per-probe shifts SD 20 um; 7205081); conv_check after both (7205082).

- **2026-12-14 22:45: 000638 held out, final (losoc_shuman_000638, step 20,000):** within one contact 54.7% (Viterbi 60.3%), cell rows 59.6%, pyramidale bands 70%, granule bands 0%. CA1 is mostly right (pyramidale 65%, radiatum 71%, lacunosum-moleculare 81% of rows); the dentate is read one layer too deep (their granule layer -> molecular layer 74%, their hilus -> granule layer 90%). The model's molecular layer is about 11 rows (236 um) where Shuman's is 6 (129 um). The labs disagree with the atlas here: fissure to granule top is 183 um in Shuman's labels and 125 um in Aery Jones's, against 210-250 um in every atlas source. Physiology sits between: on Shuman's probes the theta peak is 14 um above their fissure and the DS reversal 41 um below their granule top, so theta peak to DS reversal is about 238 um. The unseen-lab gap in the dentate is a convention gap. The anchor arms in the leave-one-out setting (7204737-40) test whether tying the dentate to its physiology closes it.

- **2026-12-14 22:20: leave-one-source-out, interim: an unseen lab is the real gap.**
  - **Interim scores (step 8,000-10,000 of 20,000; development = the whole held-out lab):** 000638 (Shuman, 10 labelled probes at 21.5 um) 37.6-46.5% within one contact; 000165 (Aery Jones) fine-pitch probes (24, at 50 um) 24.7-27.5%, its 926 four-shank probes (200 um rows) 42.8%. Within-lab (round 1, fold 0) the same kinds of probes score 85-92%. The 90% target is out of reach for an unseen lab as things stand.
  - **Not a frame offset:** the best single depth shift lifts 000638 only from 46.5% to 49.7% (+64 um), 000165 fine-pitch from 24.7% to 36.8% (-150 um), its 200 um probes from 43% to 57.5% (+200 um). The confusions show layers read as the layer above (000638: granule layer -> molecular layer 89%, hilus -> granule layer 87%, radiatum -> alveus 45%; 000165: lacunosum-moleculare -> radiatum 76%, molecular layer -> radiatum 47%). For 000165 the four-shank probes are also outside the training pitch range once that lab is held out (200 um rows exist nowhere else).
  - **Queued to test the anchored premise where it matters (unseen lab):** trk_F_loso_shuman / trk_F_loso_aery (per-source atlas offsets; 7204735-36), trk_E0_loso_shuman / trk_E0_loso_aery (anchors "full" in the loss, no candidate tracks; 7204737-38), trk_Ered0_loso_shuman (reduced anchors; 7204739), trk_FE_loso_shuman (offsets + anchors full; 7204740). Each against losoc_<lab> (round 1 settings). Caveat: anchors_measured.csv compared the literature offsets with Shuman's training-fold labels (step 0b); the loss uses the literature values, not Shuman's.

- **2026-12-14 22:05: input audit clean; per-source offsets measured; option (a) launched as an exploratory arm (not adopted); five folds queued.**
  - **Five-fold estimate:** fold 0 has only 9 fine-pitch hand-labelled probes, so round 1 (both inputs, and raw only) is queued on folds 1-4 with the same unit pool (r1c_both_f1-f4, r1c_raw_f1-f4: 7204703-10).
  - **Input audit (`tools/input_audit.py`, r1c_both_f0, 40 units per source, the arrays the model is given):** after the two fixes, every PTEN input (six meta values, both fast-band envelopes, LFP spread, all 111 summary features and their presence) lies inside the training sources' 1st-99th percentile: 0 flags. (The same audit on the PC flagged 52 missing enrichment features: the PC's PTEN shards had not been enriched; fixed by copying extra.npz and wave.npz from the VACC.)
  - **Per-source atlas offsets (`tools/source_offsets.py`, training folds only, fold 0 and test mice out; <store>/atlas_offsets.json, copied to v3/atlas_offsets.json):** CA1 side = ripple and unit peaks against the labelled pyramidale centre; dentate side = theta peak against the labelled fissure and the hilus landmark against the labelled hilus; median over mice, bootstrap over mice (90% interval). A source is moved only by a plain shift, when both sides agree within 60 um:

    | Source | CA1 side | Dentate side | Applied (labels move) |
    |---|---|---|---|
    | Allen VC | -150 (-168 to -130), 40 mice | -190 (-210 to -150) | 150 um shallower |
    | Allen VBN | -60 (-65 to -50), 62 mice | -40 (-50 to -20) | 50 um shallower |
    | OpenScope | -20 (-40 to +35), 67 mice | -62 (-98 to -40) | 40 um shallower |
    | SHIELD | +20 (-10 to +30), 17 mice | -20 (-40 to -10) | none (pooled +5) |
    | IBL | +108 (+80 to +170), 84 mice | +12 (-8 to +26) | none: the sides disagree (a CA1-only move would leave 320 um from pyramidale to fissure, against 410-512 in the atlas) |
    | Steinmetz | -75 (-190 to +150), 7 mice | -275 (-415 to -95) | none: the sides disagree |

  - **The baseline model learned each source's frame:** scored against Allen VC's labels moved by -150 um, round 1 (both inputs) falls from 74.1% to 46.1% within one contact, and its best per-probe shift against the published labels is 0 um. The transformer reproduces VC's registration offset, so its depth for an unseen lab (ours) inherits a mix of every atlas source's frame. `compare_runs.py --atlas-offsets atlas_offsets.json` now adds a row "tierB*" (tier B in the offset frame) so every run is scored both ways.
  - **Exploratory arms (option (a) of the 21:55 question; nothing adopted until the user decides):** trk_F_f0 (7204696: round 1's settings, atlas training labels moved by the offsets above; `train.py --atlas-offsets`, `data.shift_labels`) and trk_Fs_f0 (7204697: the same plus the per-probe slip, `--shift-um B:75,C:100`, against r2c_shift_f0). Judged on tier A (fine pitch), leave-one-source-out, tier B in both frames, and the hold-out anchors not used to measure the offsets (A02, A03, A06, A07, A11, A15).

- **2026-12-14 21:55: atlas fake-error test FAILS: candidate-track arms stopped, waiting for the user. Two PTEN input bugs fixed.**
  - **5a, atlas style (`tools/fake_error.py` on round 1's 41 held-out 64-row windows, 3 known errors each: AP/ML/DV +-100 um, tilts +-3 deg):** the correction makes things worse on average. Median DV error 63-71 um after correction against 44 um before; DV within 40 um 29-38% against 46%; sequence match 50-53% against 64% (features only, raw only and both alike). By source (combined run): IBL improves (median DV 53 -> 37 um, within 40 um 42% -> 53%), Allen VC is flat (49 -> 48 um), MAP (spike band only, no LFP) and Steinmetz get worse (35 -> 91 um; 50 -> 117 um, 6 trials). The user's rule: "If recovery is poor in either, stop and tell me."
  - **Stopped with a checkpoint (resumable with the same --run):** C (step 875), E1, E2, E-reduced (step 762) and fakeE (step 809); their reports cancelled. Still running: D and fakeD, only to finish the hand-label fake-error test (conv_check 7204630 when both end), and every arm without candidate tracks (A, the anchor-only arms, round 2, leave-one-source-out, round 3).
  - **Arm D had crashed at step 1,000** (conventions.json imported `common` before the first evaluation put it on the path) and its job still ended "COMPLETED", because train_gpu.sh ended with rm's exit code; fixed both (train.py adds the path; every SLURM script now exits with Python's code). D restarted as 7204629.
  - **PTEN readings of round 1 were noise (max class probability about 0.2, no dentate anywhere), from two input bugs:**
    1. The meta input "LFP band" was the raw file's Nyquist: 15,000 Hz for the 30 kHz PTEN files, 24 in model units against a training range of 0.8-2. Now capped at 1,250 Hz (data.make_sample): IBL's 2.5 kHz LF band and a 30 kHz raw file pass the same anti-alias step into the 1,250 Hz stream, so they are the same input. No public training source changes.
    2. Probe family 3 (Cambridge H3) exists only in our recordings, so a public-only run never trains its embedding (random, norm about 14). `runload.trained_families` / `family_for`: a reading uses the nearest family the run trained on (H3 -> linear single shank, like 000638's 64-contact shank); the output JSON records `family` and `family_used`. Chosen by geometry before looking at any PTEN output (PTEN must not tune anything).
    - With both fixes, on the VACC (correction 22:00: an earlier local check said "5 of 12 still read as other", but the PC's PTEN shards had never been enriched, so every enrichment feature was missing there; the PC copies now have extra.npz and wave.npz): readings are confident (mean max probability 0.6-0.87). Raw only: all 12 mice read as one clean CA1-to-dentate sequence (oriens, pyramidale, radiatum, lacunosum-moleculare, molecular layer, granule layer, hilus; m47's bottom third "other"). Features only: about 9 of 12 clean. Both inputs: about 7 of 12 clean, the rest with "other"/"subiculum" stretches. These readings choose nothing (Constitution 2.5): the PTEN maps come from the final model, chosen on development and leave-one-source-out scores only. The v2 maps stand until then.
    - Round 3's "with our recordings" pretraining (KCNT1 WT, the arm meant to close that gap) had started with the bad value 24 for every KCNT1 unit: restarted clean (7204627, fine-tune 7204628; the stopped run kept as runs/r3c_pre_all_f0.stopped_nyq24).
    - Round 1's PTEN readings redone with the fixes (7204631-33, runs/<run>/predict_pten_baselines).
  - **Atlas labels carry source-level offsets (`anchors_measure.py --atlas`, training folds only, <store>/anchors_measured_atlas.csv).** Physiological landmark minus the atlas-labelled reference, median um (+ = landmark deeper than the label):

    | Source | Ripple vs pyramidale | Unit peak vs pyramidale | Sharp-wave reversal | Theta peak vs fissure | Hilus | Granule unit peak |
    |---|---|---|---|---|---|---|
    | Allen VBN | -80 (369 probes) | -60 | -40 | -40 | -60 | +20 |
    | Allen VC | -170 (167) | -140 | -80 | -170 | -160 | -140 |
    | IBL | +120 (127) | +110 | +140 | +30 | 0 | +100 |
    | OpenScope | -20 (233) | 0 | 0 | -80 | -60 | -60 |
    | SHIELD | 0 (108) | | +40 | 0 | -40 | |
    | Steinmetz | -120 (17) | | -100 | -230 | -265 | |

    Two independent detectors (ripple power in the LFP, sorted-unit density) agree within 10-30 um per source, and on the hand labels the ripple detector sits on the pyramidale (Shuman +11 um). So the offsets are in the labels: Allen VC's labels sit about 150 um too deep at every landmark, Steinmetz's 100-250 um, VBN's 40-80 um; IBL's CA1 labels about 115 um too shallow while its dentate labels are close. A per-source offset measured this way is far better conditioned than a per-probe search (the fake-error test above). Proposed to the user as the alternative to the stopped candidate arms; nothing trained with it yet.
  - **Decoders (`tools/decode_check.py`, round 1 development units):** no decoder wins everywhere. Scaled-likelihood Viterbi raises cell-row detection (both inputs: 65.7 -> 68.4%) and band hits over plain Viterbi (granule 21 -> 29%, raw only 15 -> 32%) but costs 2-4 points within one contact; per-row argmax keeps the best granule-band hits on fine-pitch probes (both 50%, raw only 78%). Argmax stays the primary score; the Viterbi columns stay as reported.

- **2026-12-14 21:45: clean round 1 done; every arm of the track running; new checks and detectors.**
  - **Clean round 1, final (development fold 0, 514 units; `tools/compare_runs.py`):**

    | Run | Fine-pitch tier A (9 probes): within 1 contact / within 50 um / cell rows | Same, Viterbi | Tier B within 1 |
    |---|---|---|---|
    | features only (last, step 20k) | 84.9% / 86.8% / 83.0% | 85.5% / 87.2% / 82.3% | 72.2% |
    | raw only (last) | 88.3% / 89.8% / 90.1% | 89.5% / 91.2% / 89.3% | 73.2% |
    | raw only (best, step 16k) | 89.2% / 90.9% / 92.5% | 89.9% / 91.6% / 89.3% | 73.2% |
    | both | finishing | | |

    Nine fine-pitch probes are too few to call the 90% target (one probe moves the number by about 11 points); the leave-one-source-out runs are the real test.
  - **Viterbi loses granule bands:** band-centre hits for the granule layer drop from 89% (argmax) to 44% (Viterbi) on the fine-pitch probes. In Aery Jones's 50 um probes the hilus is one or two rows (labelled CA3), and the chain, which carries the class prior on top of posteriors that already hold it, fills them with granule layer and merges both blades into one band. `decode.viterbi(..., prior=decode.stationary(T))` (scaled likelihoods) is the candidate fix; `tools/decode_check.py` compares argmax, Viterbi and scaled Viterbi on rounds 1's development units (7204483-85, waiting for GPUs). The PTEN maps use the per-row probabilities, not the Viterbi path, so they are unaffected; predict_pten's band depths are.
  - **Hold-out anchors, arm B (r1c, no anchor in any loss), median distance (90th percentile):** ripple 40 um (300), sharp-wave reversal 64-80 (250-318), sharp-wave sink 60 (480), theta peak 80 (170-190), slow gamma 180-200, mid gamma 100 (200), DS1 106-136, DS2 248, DS reversal 235-260, hilus 50-55 (160-212), pyramidal unit peak 80-100 (560), granule unit peak 80-100 (340-380). Written to runs/r1c_both_f0/anchor_check_r1c.json on the VACC.
  - **Running now (21 GPUs, all at once):** round 2's six clean ablations, leave-one-source-out for 000165 and 000638, both pretraining arms of round 3, and the whole track: A (7204018), the first anchor arms (7204025-27), C (7204404: candidate tracks from step 4,000, anchor DV guess from ripple and theta), D (7204405: C + per-lab conventions for 000165 and 000638 + per-probe shifts from step 8,000), E1 (7204406: D + anchors A04, A06, A07, A11, A12; ripple and sharp-wave sink held out), E2 (7204407: D + A01, A03, A11, A12; theta and gammas held out), E-reduced (7204408: D + A01, A03, A04), and the two hand-label fake-error runs fakeD and fakeE (7204409-10: Shuman's pyramidale moved 40 um deeper and widened 1.3x, plus a per-probe shift with SD 20 um, in training labels only).
  - **New tools:**
    - `tools/conv_check.py` (5a, hand-label style): learned border offsets against the moves the fake made, per-probe shift posteriors on the altered probes, where the model puts the faked band, and the lab's development scores, each next to the base run. Queued: fakeD vs D (7204441), fakeE vs E1 (7204442).
    - `tools/track_report.py` (5c and 7): per atlas probe, the candidate the model prefers, the perturbation behind it (AP, DV, ML, tilts, stretch; `candidate_tracks.tracks_for(..., with_params=True)`, checked to regenerate the saved lists exactly), whether it changes the sequence beyond a depth shift, and development scores against the published labels and against that candidate. Queued for r1c_both (baseline), C, D and E1 (7204443-46).
    - `sexton/runload.py`: one loader for finished runs (v3_oof.py and predict_pten.py could not load a run with per-lab conventions before).
    - `slurm/gpu_job.sh`, and `slurm/post_run_cpu.sh`: round 1's readings for the PTEN maps run on CPUs (7204502/04/06) because every GPU is training; the atlas fake-error tests follow them (7204503/05/07).
  - **Detectors (anchors A02, A13, A14, A15):**
    - A02, sharp-wave polarity reversal (`anchors.detect_extra`, wave.npz): the steepest fall of the sharp-wave amplitude within 250 um below the ripple row, free of the reference's offset. Training-fold hand labels: Shuman -22 um from the pyramidale/radiatum border (7 mice) but robust SD 96 um; Aery Jones 0 um at their 50 um pitch. Too noisy for its 40 um prior: held out (validation only).
    - A13, inner-molecular sharp-wave sink: tried (largest sharp-wave sink 60-320 um below the theta peak) and dropped: Shuman +161 um from the fissure with robust SD 128, Aery Jones +75 (literature +180).
    - A14 and A15, unit-density peaks (units.npz sorted units, within 150 um of the ripple row, and 120-450 um below the theta peak): the hand-labelled sources published no spike band, so they are measured against atlas labels instead (`anchors_measure.py --atlas`, 7204476); held out until then.
    - Reduced mode stays ripple, sharp-wave sink and theta peak (A01, A03, A04) plus the pyramidale-to-fissure spacing.
    - Each new detector uses a v2 landmark for its search window, so as a held-out check it is not independent of that landmark (A02 and A14 of the ripple row, A15 of the theta peak).

- **2026-12-14 ~21:35: track steps 1a/1c; clean round 1 at step 6,000.**
  - **Candidate tracks (`tools/candidate_tracks.py`, `slurm/tracks_array.sh`):** 2,437 atlas probes (VBN 825, OpenScope 521, IBL 321, VC 273, SHIELD 242, IBL 250 Hz 123, MAP 82, Steinmetz 50), 0 whose published sequence was missing from its kept set. The kept 256 sequences differ from the published one in a median 9-23% of rows.
  - **Loss:** `--cand-tracks` (model.cand_layer_loss); arm A `--layer-tiers A`. trk_A_f0 (7204018) and trk_C0_f0 (7204019) queued after round 1.
  - **Clean round 1, step 6,000 (development fold 0, 514 units; preliminary):** tier A within one contact 86.9-88.7%; but only 9 tier-A development probes have fine rows (148 are 200 um four-shank). On those 9: features only 87.9% within one contact, 89.8% within 50 um (Viterbi 92.3%); raw only 87.4% / 88.9%; both 83.4% / 85.5%. Tier B 71-73% within one contact. Too few fine-pitch hand-labelled probes in one fold to judge the 90% target: the leave-one-source-out runs (000165: 27 fine probes; 000638: 22) and more folds are the real test.
- **2026-12-14 ~21:20: the user's answers.** (1) KCNT1 WT: "Use all of them": all 17 mice, every session, for no-label pretraining only (EXCLUDED_MUTANTS.csv status pretrain_ok; the loader opens them only with purpose='pretrain'; 42 built shards released from quarantine). Round 3's "with our recordings" arm is back: r3c_pre_all_f0 (7203954) and its fine-tune r3c_ft_all_f0 (7203955), after the clean round 1; the exact pretraining list is that run's units.json. (2) Keep 000165's vehicle sessions, 002096's saline sessions and the optogenetic-tagging lines. (3) DS1 and DS2 stay out of the loss ("the literature on DS1 and DS2 is quite new"): anchors_v3.csv now has 'use' and 'reduced_mode' columns; A09/A10 are validation only.
- **2026-12-14 ~21:05: track "Anchored" started (TRACK_ANCHORED.md), steps 0a and 0b.**
  - **anchors_v3.csv (`tools/anchors_table.py`):** 17 anchors (ripple peak, sharp-wave reversal and sink, theta peak and phase gradient, slow/mid/fast gamma, DS1 and DS2 sinks, DS reversal, hilus, inner-molecular sharp-wave sink, pyramidal and granule unit peaks, waveform templates, dentate gamma ICA) and 4 spacing rows. Each with detector, layer, reference point, literature offset and spread (most published rules are definitions, so the spread is a prior from mouse layer thickness), species, state, mutant robustness, DOIs (all 22 checked against Crossref), and v2's offset against atlas labels for comparison. Added beyond the user's list: the inner-molecular sharp-wave sink (Lopes-dos-Santos 2025's rule for the inner molecular layer) and the sharp-wave polarity reversal as its own border anchor.
  - **Mouse spacing (`tools/atlas_spacing.py`, 86 vertical tracks, Allen CCFv3 + Seahorse laminae):** pyramidale 80 um (70-100), radiatum 290 (220-340), lacunosum-moleculare 125 (100-140), dentate molecular 215 (160-260), granule 110 (90-185); pyramidale centre to fissure 460 (410-512), fissure to granule top 220 (165-265).
  - **0b (`tools/anchors_measure.py`, `anchors_measured.csv`):** training-fold, non-test mice; fine-pitch probes only (000638 at 21.5 um, 7 mice; 000165 single-shank at 50 um, 6 mice). Shuman agrees with the literature on ripple (+11 um from the pyramidale centre), sharp-wave sink (+67), theta peak (-14 from the fissure), slow and mid gamma, DS reversal (+41 from the granule top), hilus (-7) and all three spacings. Disagreements, flagged and not used: DS1 and DS2 sinks sit +159 and +198 um below Shuman's fissure (literature +36 and +108; Aery Jones -30 and +75), so v2's DS typing or the thirds rule is off; Aery Jones's labels put the pyramidale centre 65 um below the ripple peak, the fissure 65 um below the theta peak, and the granule layer top only 125 um below the fissure (atlas 220): these look like lab conventions (step 1b), and Aery Jones's 50 um sampling and 6 mice make them noisy.
  - **Finding:** 982 of 000165's 1,009 probes are four-shank probes with 200 um rows, so "within one contact" on tier A mostly meant within 200 um. compare_runs.py now also reports tier A fine-pitch (<= 55 um) and coarse (200 um) separately, and within 50 um.

- **2026-12-14 ~20:50: HARD RULE — no exposure of mutant or manipulated mice (user). Contamination audit.**
  - **Rule:** no recording of a mutant or manipulated mouse may reach any part of training or model selection (supervised heads, no-label pretraining, normalisation statistics, filterbank or tokenizer fitting, anchor and convention fitting, candidate-track tuning, hyperparameter search, early stopping, checkpoint or ablation choice, haze calibration). It overrides D1: our KCNT1 and non-baseline PTEN days are out of pretraining. PTEN WT baselines: scored for the PTEN pages only, as before. Mutants are scored only after the model is frozen, with the user's go-ahead.
  - **`EXCLUDED_MUTANTS.csv` (single source of truth; `tools/exclusions.py` + `tools/public_exclusions.py`):** 1,020 rows.
    - excluded, ours: KCNT1 Hom and Het (112 sessions, 29 mice); PTEN KO and DKO (40 sessions); PTEN WT CNO days (10 sessions: every non-baseline CTL day on record is a CNO day).
    - excluded, public (the source audit, `E:\Sexton Data\v3\audit_dandi.json`): the Buzsáki databank (516: SoulaM "IED Manuscript", interictal epileptiform discharges, so disease-model mice; HainmuellerT 2026, a PV/SST interneuron manipulation study with no per-session condition); DANDI 000568 (96: pulsed optogenetics in every session, CNO and injection sessions); DANDI 000552 (8: two sessions whose subject strain is recorded as Long Evans rat); OpenScope 000253 (84: optogenetic silencing sessions) and 001417 (98: psilocybin mid-session).
    - pending (held until the user confirms each group): KCNT1 WT, 44 sessions, 17 mice.
    - score_only: the 12 PTEN WT baselines.
  - **Enforced:** `data.exclusions()` loads the list (no list, nothing loads); `build_index` never lists excluded or pending recordings (score_only only with include_never); `data.Unit()` raises `ExcludedRecording` for any listed recording whatever asked for it (score_only only with purpose='score'); `run.py build` skips listed units. Tested: a quarantined PTEN KO shard and a PTEN baseline (for training) both raise.
  - **Quarantine:** `tools/quarantine.py` moved 996 shard folders on the VACC and 51 on E: to `<store>/quarantine/<source>/<unit>` (renames, nothing deleted; log in quarantine/MOVED.csv).
  - **Audit (`tools/audit_runs.py`, `<store>/audit_runs.json`):** every v3 run so far is **CONTAMINATED** and its results are void: r1_feat_f0, r1_raw_f0, r1_both_f0, r2_nocsd_f0, r2_fixedfb_f0, r2_nolm_f0, r2_noextra_f0, r2_shift_f0, r2_featshift_f0, loso_aeryjones2021_000165, loso_shuman_000638, loso_buzsaki_globus, and the round 1 trees baseline. Each read the same 798 excluded public recordings (Buzsáki databank 512, DANDI 000568/000552 104, OpenScope 182), in training and in development scoring. None read our own KCNT1 or PTEN recordings (they were pretraining-only, and round 3 never ran: its jobs were held, then cancelled). Local smoke runs smoke_cpu3/4 read one OpenScope 000253 unit (smoke tests only); smoke_decode_1214, _1214b and smoke_shift_1214 are clean. The numbers reported earlier today (tier A 91% within one contact, etc.) come from contaminated runs and must not be used.
  - **Clean of the rule:** Sexton v2 (trained on IBL, Steinmetz, Allen VC/VBN, OpenScope 000690, DANDI 000552, Dvorak pre-training baselines), so the v2-based PTEN maps and the haze calibration (VBN, VC, IBL, OpenScope 000690, Steinmetz) stand; one caveat: if v2's 000552 packs include the two "Long Evans" sessions, that is a species question, not a manipulation.
  - **Kept, flagged for the user:** 000165 vehicle sessions of hM4D or control-virus mice (constitution 2.7 allows them); 002096 saline and pre-infusion sessions of iPKR mice; Senzai 000003 and Huszar 000552 optogenetic tagging lines; Peyrache 000939 (its optogenetic epoch is outside the wake epochs used); Allen and OpenScope Cre;Ai32 tagging lines.
  - **Clean reruns queued (`slurm/launch_clean.sh`):** round 1 (r1c_*), trees, round 2's six ablations (r2c_*), leave-one-source-out for 000165 and 000638 (losoc_*; the Buzsáki databank is excluded), post-run readings, and round 3's public-only pretraining arm. The "with our recordings" arm is skipped: no recording of ours is confirmed.

- **2026-12-14 ~20:20:**
  - **Shift-tolerant loss (`model.shift_layer_loss`, `--shift-um B:75,C:100 --shift-max 8`):** atlas-labelled samples (tiers B and C) may slide their labels by a latent shift, marginalised under N(0, 75 um) (Steinmetz 100 um); hand labels never slide, so they hold the frame. Unit test: labels misregistered by 4 rows cost 0.89 with the plain loss and 0.08 with this one; aligned labels cost the same as before plus a small prior constant. Queued: r2_shift_f0 (both inputs) and r2_featshift_f0 (features only), 7203558–59, after round 1.
  - **Shift scores:** `compare_runs.py` now also scores tier B and C units with the best label shift within +-100 um per probe (beside the raw score). Round 1 at step 16,000: IBL 62.7% -> 68.4% within one contact (median shift +40 um), Allen VC 75% -> 81%, SHIELD 73.5% -> 77.5%, OpenScope 80% -> 83%, VBN 86% -> 87%: atlas error is part of the gap, not all of it.
  - **Round 1 trend:** features-only peaked at step 8,000 (tier A 91.3% within one contact) and eased to 89.4% by 16,000 while its training loss kept falling: it overfits; best.pt keeps the step-8,000 weights.
  - **v3 maps path:** `tools/v3_oof.py` (held-out 64-row windows read exactly as PTEN is), `pten_map.py calibrate --oof`, and `slurm/post_run.sh <run>` (oof windows + PTEN readings on a GPU) queued after each round 1 run (7203326, 7203328, 7203330).
  - **PTEN maps (v2 stand-in):** all 12 redrawn with the footnote and label spacing fixed: `E:\Sexton Data\v3\maps\pten_v2\PTEN_controls_probe_maps.pdf`.

- **2026-12-14 ~19:45: round 1 halfway, PTEN probability maps.**
  - **All public builds finished:** 5,866 public recordings (plus 198 of ours for pretraining and the 12 PTEN baselines); IBL's 125 non-public probes are all in the 250 Hz file (39 built, 85 building on the PC). Enrichment (60 tasks) took 6 minutes: every LFP shard has extra.npz and wave.npz.
  - **Round 1 at steps 8,000–10,000 of 20,000** (development fold 0, 572 scored units; `tools/compare_runs.py`, which now rescores every run from its saved predictions):

    | Run | Tier A exact | Tier A within 1 | Tier A cell rows within 1 | All within 1 |
    |---|---|---|---|---|
    | features only (best, step 8,000) | 83.9% | 91.3% | 86.1% (Viterbi 88.6%) | 74.4% |
    | raw only (best, step 6,000) | 80.3% | 87.8% | 80.9% | 73.3% |
    | both (step 8,000) | 77.9% | 86.7% | 84.6% | 73.4% |
    | trees baseline (v2 on the v3 store) | 48.8% | 65.3% | | 66.5% |

    By source (features only): Aery-Jones 90.1% within 1 (154 units), Shuman 92.6% (3 units), VBN 85.5%, OpenScope 79.3%, IBL 61.0%, Steinmetz 36.2%, MAP 43.0% (no LFP). The 29 Buzsáki DANDI units score near 0: their only label is one hilus channel (tier D).
  - **Band metric fixed:** the granule layer's two blades are now two bands (the first version compared the mean of all granule rows, which falls in the hilus).
  - **PTEN probability maps (`tools/pten_map.py`):** the user's request: the most likely probe as a solid line and a haze that fades with probability (like a phone map's position). About 1 million candidate lines (AP, ML, depth, two tilts, stretch) scored as v2 places probes; one temperature turns scores into probabilities.
  - **Calibration (195 public probes with histology, v2 out-of-fold readings, centre of the probe):** temperature 12 puts the true centre inside the 50% range 54% and the 90% range 87% of the time (90% range about 520 um wide; median depth error of the most likely line 78 um). AP and ML are over-covered (99%): they come from the craniotomy prior. Comparing top contacts instead of centres was wrong (VBN tracks run about 14% long in atlas um).
  - The 12 maps are drawn from v2's readings as a stand-in until the v3 transformer finishes (`--from v3 --run <run>` swaps them in; calibrate again with v3's out-of-fold readings then).

- **2026-12-14 ~18:10: feature check with trees (before any transformer run).**
  - Setup: gradient-boosted trees on per-row features plus two rows of context either side; 50 development units (000165: 24, 000638: 10, Steinmetz: 16); 5 folds grouped by mouse (each fold's mice unseen); script in the session scratchpad (`feat_value.py`).
  - Pooled (all three sources):

    | Features | Exact | Within 1 contact | Cell layer within 1 | Cell layer, Viterbi |
    |---|---|---|---|---|
    | v2 (55) | 64.3% | 74.7% | 65.9% | 69.0% |
    | v2 + theta-gamma + ICA | 63.9% | 75.0% | 67.1% | 68.8% |
    | v2 + theta-gamma + ICA + waveforms | 64.5% | 75.7% | 70.7% | 73.7% |
    | v2 + waveforms | 63.7% | 74.9% | 68.4% | 71.2% |

  - With every feature, per source: 000165 74.9% exact, 92.4% within 1, cell layer 89.2%; 000638 83.5%, 91.4%, 93.1%; Steinmetz (atlas labels) 37.0%, 41.0%, 29.0%.
  - Reading: the waveform features raise cell-layer detection by about 5 points (Viterbi adds about 3 more); the two human-labelled sets already pass 90% within one contact when other mice of the same lab are in training. Steinmetz's atlas labels hold the pooled number down. Cross-lab transfer is what the leave-one-source-out runs measure.
- **IBL aggregate:** 39 of 40 built and pushed (one had 36 s of signal). A second round (`scratchpad/ibl_agg_round2.sh`) starts by itself when the IBL arrays end, for the probes the reruns marked missing.

- **2026-12-14 ~17:15:**
  - **Progress:** 000165 (1,009), OpenScope (703), Buzsáki databank (512) and 002096 (211) are complete; Buzsáki DANDI went from 0 to 690 in 25 minutes once given 16 tasks.
  - **Evaluation (`sexton/decode.py`, `train.evaluate`):** every development unit is now also scored on its anatomical-order (Viterbi) path, with a transition matrix counted on a 20 µm grid from training labels only (saved per run as transitions.npy), and on band centres: the predicted CA1 pyramidale and granule-layer bands' centres within one contact of the labelled ones (sp_center, gcl_center). `tools/compare_runs.py` prints the table and a confusion matrix.
  - **Leave-one-source-out:** `train.py --loso <source>`; three runs queued.
  - **Unit-feature dropout:** half of training samples hide the spike-sort columns, since most sources and our own recordings have no sort.
  - **Fixes:** a reader that returns a short chunk (three KCNT1 files shorter than their headers) is skipped instead of failing the unit; the deploy now stages and renames files (an in-place extract made one Buzsáki build fail mid-import).
  - **`tools/predict_pten.py`:** runs a finished model over the PTEN baselines (per-row probabilities, calls, Viterbi path, CA1 pyramidale / fissure / granule depths). Tested end to end on a smoke run.
  - **IBL aggregate:** 40 probes planned from the 250 Hz file, building on the PC (about 2 minutes each).
  - **Region-claim loss (`model.claim_loss`, `--w-claim` 0.2):** about 1,750 tier-D probes carry only a probe-level claim ("CA1": 002096 and Singer; "dentate gyrus" or "CA1": the Buzsáki DANDI sets). Their most claim-like row is now pushed to be confidently in that subfield (the maximum over rows of log p; a noisy-OR is already near 1 for a 64-row probe at chance). Used only when no row of the probe has a subfield label and the sample holds every row.
  - **Enrichment widened** to 60 tasks and unit features to 16 (about 5,150 units in the index now, 169 of them in test mice).

- **2026-12-14 ~16:45:**
  - **Singer 001371:** all 8 first attempts failed the scale check. The LFP series says conversion 0.001 (millivolts) but the values are microvolts (median 47–127, peaks near 600, theta-led). `dandi_more` now carries `volts_per_unit` 1e-6 for it; rerun 7199542.
  - **IBL:** the 64 "fileno" and 26 "session=None" failures predate the range-read and 404 fixes; rerun 7199543 after the IBL array.
  - **New features (wave.npz, `enrich.waves`):** from Lopes-dos-Santos et al. 2025 (Cell Reports), where per-channel sharp-wave and theta waveforms alone separate pyramidale, radiatum, mid-molecular and granule layers. Per row: the sharp-wave average (9 points, -80 to +80 ms) and its CSD, the theta-cycle average (12 phase bins), ripple rate and ripple contrast; 32 columns, 111 features in all. Checked on 000165, 000638 and Steinmetz: radiatum has the most negative sharp wave, hilus the most positive, and the theta waveform turns over between pyramidale and lacunosum-moleculare. About 1–7 s per shard. The pending enrichment arrays compute them.
  - **Training:** pretraining now skips spike-band-only units in its loss; a fine-tune reuses its pretraining run's feature scaling.
  - **Lopes-dos-Santos data:** shared only under a data transfer agreement (email to the lab), so not used (D5: no emails). Only their code is on disk.

- **2026-12-14 15:47:** GPU smoke run.
  - Setup: S model, 520 training units at that moment, 1,000 steps (4 minutes).
  - Development fold: 66% exact, 80% within 2 contacts (179 units; raw labels, not frame-corrected); tier A 72% / 86%, tier B 59% / 73%.
  - This is only a pipeline check, not a result.
  - Round 1 and the trees baseline are queued behind ingest.
  - Buzsáki databank builds started (516 units).
  - Steinmetz mirrored to E: as a test.
  - PTEN baselines building on the PC.

- **2026-12-14 ~16:30:**
  - Test set frozen (hash above).
  - v2 scored against tier A.
  - VBN planned from the catalogue (861).
  - MAP planned (82).
  - Buzsáki DANDI planned (1,396).
  - Steinmetz planned on the VACC (50, of which 30 have no LF band on temp).
  - Buzsáki databank inventory: 201 mouse sessions with species, about 10 with layer-level channel regions. Planning runs on the VACC.
  - Training code written (`data.py`, `model.py`, `train.py`) and smoke-tested on CPU; a GPU smoke run is submitted.

- **2026-12-14 15:10:**
  - Code: v3 data layer written (claims, guards, HTTP reader, NWB, prep, labels, shard builder, sources for tier A / Allen / IBL / other).
  - Tier A built on the PC.
  - VACC arrays launched: OpenScope 6, SHIELD 2, 000165 four-shank 2, IBL 6, VC raw 4 tasks.
  - Globus login done (user's UVM account).
- **2026-12-14:** Constitution, plan and registry written. Scans this session: all 130 remaining mouse ephys dandisets, per-probe hippocampal counts for 8 Allen-pipeline sets, MAP coverage and band check, the IBL streaming test, and the Allen raw S3 layout.
