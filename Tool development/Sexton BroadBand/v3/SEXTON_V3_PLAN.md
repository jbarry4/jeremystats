# Sexton v3 Plan

Written 2026-12-14. Rules live in `SEXTON_CONSTITUTION.md`, which wins any conflict with this file. Every data source, with its tier and handling, is listed in `sources_v3.csv`. Progress is tracked in `STATUS.md`.

**Answers of 2026-12-14 override this file where they differ:** awake only (D2); manipulated mice (pilocarpine, chemogenetic, aged, post-surgery) stay out, so "flagged group" entries below are excluded for now (D3); the 000638 spacing is estimated (D5); size ceiling about 300M (D6).

## 0. In one page

**Goal.** One transformer reads any hippocampal probe recording and labels every contact with its layer, subfield and region. Its readings then feed the 3D placement.

**Data.** It learns from every public mouse source with anatomy:
- two sets where the authors called the layer for each contact;
- about 2,600 atlas-placed probe units from IBL, the Allen Institute (OpenScope and SHIELD included) and the Svoboda lab's MAP;
- histology-only sets;
- region-only sets, which train the coarse outputs.

**Streaming.** Data are streamed from the public servers by byte range, and only selected awake windows are kept. The kept store is about 300 GB on VACC temp, with a verified mirror on E:.

**Views.** Every recording is turned into the poorer versions other sources have:
- 1 kHz;
- spike band only;
- 40, 50 or 200 um spacing;
- one channel.

The model therefore learns to read all of them, and our PTEN baselines can be read in every version.

**Hippocampal knowledge built in:**
- filters that start at the known bands;
- CSD as an input;
- ripple and dentate-spike averages as tokens;
- landmark side-targets;
- decoding that respects layer order.

**Development.** It runs in six measured rounds on development data, with a ladder of three sizes (about 4M, 21M and 113M parameters).

**Test.** The test set is 5% of the mice from the richest sources plus v2's 42 held-out probes. It is frozen before training and scored once.

**Order.** Plumbing, then the two hand-labeled sets (which also score v2 against human calls), then everything else, baselines, pretraining, the six rounds, and the final test.

## 1. What we will use

### 1.1 Totals

Counts are before merging duplicates and dropping bad probes.

| Tier | Sources | Mice | Hippocampal probe units | Labels |
|---|---|---|---|---|
| A | 000638 Shuman; 000165 Aery Jones 2021 | 97 | about 360 shanks (132 + 229; 220 of them are 8-contact shanks) | Layer per contact, called by the authors |
| B | IBL; Allen VC and VBN; OpenScope (8 sets); SHIELD; MAP | about 440 | about 2,600 | Atlas per channel, histology aligned with signals |
| C | Steinmetz 2019; 001260; Stringer 2019; 001701 | 33 | about 90 | Atlas per channel, histology alone |
| D | Buzsaki DANDI sets; 000939; 001371; 002096 and 12 smaller sets; Dvorak; Lopes-dos-Santos; MRC BNDU | about 200 | about 300 | Region name, landmark channel or paper target |
| none | Our PTEN WT baselines (12); our KCNT1 and other PTEN recordings (D1) | | | Localized only; pretraining only if D1 is approved |

### 1.2 How each kind of repository is handled

**DANDI (NWB, HDF5).** This covers most new sources.

1. **Locate the file.** The API gives each asset's id, size and SHA-256 digest. The download link redirects once to the public S3 object, and that address is reused for every byte-range request.
2. **Read the structure first.** `lindi.neurosift.org` serves a JSON index of most DANDI HDF5 files. It was tested on 000165: a 276 KB index, so the file's structure and chunk addresses load in one request. When no index exists, our `HttpFile` (h5py over 1–4 MB cached range reads) does the same job in more requests.
3. **Read only the data needed.**
   - Find the LFP or raw array, its chunk shape and its compression.
   - Request only the chunks that cover the chosen windows and channels.
   - Join neighboring chunks into one request.
4. **Two costly traps, both met this week:**
   - Text columns in huge files sit scattered across the file, at about 1 MB per string. Read numbers, and only one string per probe. MAP files cost 800 MB per metadata read until this was fixed.
   - Never list a group holding hundreds of video arrays; list only names that look like ephys.
5. **Pin the version.** Record the dandiset version, asset id and digest in the unit's status. Draft dandisets (001637, 001568) can change, so their digests are rechecked before the test set is frozen.

**Allen Visual Coding raw data (S3, flat binary).** Checked 2026-12-14.

- Each probe folder holds `lfp_band.dat` (2.5 kHz) and `spike_band.dat` (30 kHz), both int16 with 384 interleaved channels. One probe's files are 16.5 GB and 197.5 GB.
- A time window from t0 to t1 samples is the byte range t0×768 to t1×768. Every channel comes with it, since channels are interleaved.
- This gives Visual Coding at full channel density (20 um rows), where the NWB copies hold a subset, plus a spike band.
- Raw sample numbers are mapped to session time by finding an exact match of a short NWB LFP segment inside the raw stream. Test exact equality, not correlation.
- Visual Behavior raw data are not on Allen's bucket, and DANDI 000713's size matches its NWB files alone, so VBN uses the NWB LFP.

**IBL (SpikeGLX compressed files).** Tested 2026-12-14.

1. ONE's public login gives the download address of each probe's `.cbin`, `.ch` and `.meta` files.
2. The `.ch` file (about 150 KB) lists where every 1-second compressed chunk starts.
3. Only the chunks covering the windows are requested and decompressed with `mtscomp.Reader`. In the test, 3 s × 385 channels at 30 kHz cost 37.7 MB of transfer out of a 43 GB file, in 2.6 s.
4. Channel depths come from IBL's own channel tables, never SpikeGLX defaults, which are wrong for the 2.0 probes.
5. LF rows for about 380 probes are already on E:. Only the AP band, 5 minutes per probe, is new.

**Already on disk.** v2 packs (IBL LF, Steinmetz, Allen VC NWB, VBN, OpenScope 000690, Huszar, Dvorak), Lopes-dos-Santos, Stringer. These are re-packed into the v3 format with no new transfer. Allen VC is re-taken from the raw files.

**Whole-file downloads.** Figshare, Zenodo, GIN, the Oxford data portal and Globus cannot serve useful byte ranges for these formats.
- Download into a unit's temporary folder, resuming partial transfers with Range, and check size and digest.
- Extract the windows, then delete the download.
- Globus (Buzsaki databank) and the Oxford portal (MRC BNDU) need the user's accounts (D4).

**Our lab.**
- The PTEN baselines are raw 30 kHz on netfiles (`fs` 30000 in the StrataScope metadata). They are read on the lab PC, and all views are made from them.
- KCNT1 and other PTEN recordings enter only if D1 is approved.
- Nothing from our lab goes to any outside service.

### 1.3 Sources found on 2026-12-14 and where each fits

| Source | What it adds | Tier and use |
|---|---|---|
| 000638 Shuman | Human layer calls on 64-contact shanks, awake | A: train plus a human benchmark |
| 000165 Aery Jones 2021 | Human layer calls; 9 mice on a 50 um linear probe | A |
| OpenScope 000253, 000248, 000563, 001191, 001417/001416, 001637, 001568 | About 590 atlas-placed hippocampal probe-sessions | B |
| SHIELD 001051 | 226 probe-sessions from 24 mice | B |
| MAP 000363 | 83 probes with excellent placement; spike band only | B, fast block only |
| Allen VC raw on S3 | Full channel density plus spike band for VC | B upgrade |
| IBL AP band | Spike band for about 446 probes | B upgrade (the bridge to MAP) |
| 001260 | 10 probes, DiI + SHARP-Track, full LFP | C |
| 001701, Stringer 2019 | Spikes with atlas labels | C, unit-density tokens |
| 000939 Peyrache | 31 mice, 64-contact linear arrays (12.5 um) in postsubiculum | D, region head |
| 001371 Singer lab | 7 mice, 2×32 NeuroNexus in CA1, LFP 2 kHz | D |
| 002096, 001880, 001470, 001375, 001428, 001695, 001775, 000056, 002101 | Small or partial sets | D |
| 000687, 000696 | 512-channel recordings, CA1 by text only | D, on hold until the probe map is known |
| Curated SWR events (Sci Data 2025) | Ripple events for Allen and IBL probes | Cross-check of our ripple landmark only |

### 1.4 Ask the authors (D5, outward-facing, the user's call)

- **000638:** contact pitch and site layout of the Masmanidis 256-channel probe. Needed to place rows in um. Until then it is estimated from the labeled layer spans.
- **001695 / the Electroanatomy paper (2025):** the full laminar recordings. DANDI holds one channel per probe.
- **SiNAPS and NP 2.0 dorsal hippocampus recordings (Frontiers 2025):** availability.
- **000687 and 000696:** probe maps.

### 1.5 Excluded

Rat data, Sextant placements and DEWEY (rats) are excluded by decision. Sleep and anesthesia segments are excluded under D2.

## 2. What we keep: the Sexton shard

### 2.1 Windows

- **Awake only.** Behavior signals mark the state where they exist: running speed, wheel, position. Otherwise a lab's own state scores are used. REM sleep looks like running theta, so home-cage data without a movement signal or lab scores are left out.
- **About 10 minutes per probe placement:** 300 windows of 2.048 s, half in movement (theta) and half still, which is when ripples and dentate spikes occur.
- **Fast bands:** 5 minutes of the same windows.

### 2.2 Streams per row

All streams are stored at 1,250 Hz, int16, with a per-file volts-per-count.

| Stream | Made from | Notes |
|---|---|---|
| LFP | Any LFP; resampled with an anti-alias filter; mains notch at 50 or 60 Hz by lab | Bands above a source's Nyquist are masked, not invented |
| CSD | Computed on the fly from LFP with the true row depths | Reference-free; not stored |
| HF envelope, 300–600 Hz | AP or wideband raw, after a single-pole 300 Hz high-pass (the NP 1.0 hardware filter) | The same recipe on every source, so MAP and our H3 match |
| MUA envelope, 600–6,000 Hz | AP or wideband raw | |
| Unit density | Spike-sorted units binned per row and window | For spike-only sources |

### 2.3 Files per unit

Folder `shards/<source>/<unit>/`:

- `meta.json`: source, dandiset version, asset ids and digests, subject, sessions, probe model, row depths (um), lateral position, shank, pitch, sample rates, Nyquist per stream, reference type, gain, label tier, error, frame-offset group, flags (manipulation, age), awake epochs used, code hashes.
- `lfp.npy` and `fast.npy`: rows × samples, int16; windows are contiguous, with their offsets in `windows.parquet`.
- `windows.parquet`: start sample, state tag, running speed, theta/delta ratio.
- `events.npz`: Incisor ripple and dentate-spike times, DS1/DS2 split by the ICA pipeline, and averaged LFP and CSD profiles per row (±150 ms) for each event type plus a theta-trough average.
- `summary.npz`: the v2 features per row for the whole session.
- `labels.npz`: per-row layer (16 classes, soft), subfield, region, atlas coordinates, landmark depths, tier and weight.
- `status.json`: written last; marks the unit complete.

### 2.4 Size

- About 150 MB of LFP per unit, plus 150 MB of fast streams where available.
- Compressed about twofold.
- About 3,000 units come to roughly 300 GB.
- That fits VACC temp, with about 700 GB free by quota on 2026-12-14, and the E: mirror (443 GB free).

## 3. Views: making every source look like every other

Poorer views are generated on the fly from the richest stored data, so they cost no storage.

| View | How it is made | Matches |
|---|---|---|
| Full | As stored | IBL, Allen VC raw, our H3 |
| LFP only | Mask the fast streams | Most NWB sources |
| 1 kHz | Low-pass 400 Hz, mask above 500 Hz | 000638, 000165 |
| Spike band only | Mask LFP; keep HF and MUA envelopes | MAP |
| 40 um rows | Keep every second row | OpenScope 96-channel sets |
| 50 um rows | Interpolate to 50 um | 000165 linear, Dvorak |
| 200 um rows | Keep every tenth row | 000165 four-shank |
| Short shank | Crop to 64 rows at 20 um | Our H3, Buzsaki shanks |
| One channel | Keep one row, 625 Hz | 001701, 001695 |
| Re-referenced | Common average, local or tip reference | Differences between labs |

- The PTEN baselines are read in every view, and their pages show whether the views agree.
- A test recording's views are all test data.

## 4. Streaming system

### 4.1 Parts

1. **Registry** (`sources_v3.csv` plus one unit list per source): what exists, from the scans of 2026-12-14.
2. **Planner:** turns each source into units (one probe placement per unit), with the windows and channels to fetch.
3. **Claims and status:** one small file per unit.
   - A worker claims a unit by creating `claims/<unit>.lock` exclusively and refreshes it every minute.
   - When done it writes `status/<unit>.json` atomically and removes the lock.
   - Plain files, not SQLite: SQLite is unsafe on a parallel file system like GPFS.
4. **Workers:** SLURM job arrays on `short` (3 h) or `general` (2 days), throttled with `%20`. Each task loops over unclaimed units within a time budget.
5. **Guards:**
   - quota (`mmlsquota`, cached 5 minutes; stop above 900 GB);
   - E: free space;
   - a per-host request budget.
6. **Validator:** checks each unit before its status is written (4.5).
7. **Mirror** (lab PC): pulls finished units to `E:\Sexton Data\v3` over one ssh stream (about 90 MB/s; six parallel Python ssh threads hung in v2), checks digests, then marks them mirrored.
8. **Janitor:** runs at the start of every array task. It frees locks with no heartbeat for 30 minutes and lists units that failed three times.

### 4.2 Life of a unit

planned → claimed → fetched (temporary folder) → shard written → validated → done → mirrored → (later) features and events added.

- Every arrow is one atomic rename or file write, so a crash between arrows leaves either the old state or the new one.
- A crash inside a step leaves a temporary folder that the next claimant deletes.

### 4.3 Per-host limits

| Host | Concurrent streams | Request size |
|---|---|---|
| DANDI S3 | up to 16 | 4–32 MB, joined chunks |
| Allen S3 | up to 8 | 64 MB |
| IBL (flatiron / AWS) | up to 6 | one or more 1 s chunks |
| Figshare, Zenodo, GIN | 2 | whole file, resumable |

All requests use one shared session per worker, a generic client name (`sexton-broadband/0.3`), a 10 s connect timeout and a 60 s read timeout.

### 4.4 Errors and retries

| What happens | What we do |
|---|---|
| Timeout, dropped connection, 500, 502, 503, 504 | Retry with exponential backoff and jitter (1, 2, 4 up to 64 s), at most 8 tries per request |
| 429 (too many requests) | Back off as told by Retry-After; halve that host's concurrency for 10 minutes |
| 403 | Re-resolve the asset address once (redirects can expire), then mark the unit failed |
| 404 | Mark the unit missing and move on (some Allen VC probes, such as 839557629_*, are 404) |
| Short read or size mismatch | Retry the request; after three, fail the unit |
| A host fails 20 of its last 50 requests | Pause that host for 10 minutes |
| Unit fails 3 times | Leave it failed with its error; the janitor lists it for a look |

### 4.5 Checks on every unit

- Shapes and rates match the plan.
- All values are finite, and fewer than 0.1% are clipped.
- Every row's spread is between flat and implausible; flat rows are marked bad, not dropped.
- One random second is read again and must match exactly.
- Digests of the stored arrays go into the status file.
- Labels have one entry per row.

### 4.6 Measured costs (2026-12-14)

| Read | Transfer |
|---|---|
| DANDI electrode table (numbers only) | about 5 MB |
| MAP 4 s × 10 channels at 30 kHz | 15 MB (30 s × 4-channel chunks) |
| IBL AP 3 s × 385 channels | 37.7 MB in 2.6 s |
| Allen VC lfp_band, 10 minutes | about 1.15 GB (all 384 channels) |
| Allen VC spike_band, 5 minutes | about 6.9 GB |

**Expected total transfer is about 3–5 TB, none of it stored:**
- IBL AP, about 1–1.7 TB;
- Allen VC spike band, about 1 TB;
- NWB LFP, about 1–2 TB;
- MAP, about 0.2 TB.

With 20 workers this is one to three days of wall-clock time.

## 5. Fail-safes

| Failure | What would be lost | Guard |
|---|---|---|
| Stream drops mid-read | One request | Request retries (4.4); temporary folder discarded on failure |
| VACC task hits its time limit | Current unit | Stop taking units 20 minutes before the limit; `--signal=B:TERM@120` handler rolls back; `--requeue` |
| Node crash | Current unit | Lock heartbeat expires; janitor frees the unit |
| ssh drop on the login node | Interactive work | Everything long runs under sbatch; installs under nohup |
| Temp quota reached | New writes | Guard pauses at 900 GB; mirror then free; nothing unmirrored is deleted |
| Temp 60-day purge | Shards not yet mirrored | Mirror within a day; anything lost is restored from E: or streamed again |
| E: failure | Mirror | Sources can be streamed again; models and reports are also on netfiles |
| Training preempted or at 2 days | Up to 15 minutes | Atomic checkpoints (model, optimizer, scheduler, random states, data position); auto-resume; last three plus best kept |
| Draft dandiset changes | Reproducibility | Digests pinned; checked before the test set is frozen |
| Same recording in two repositories | Test leakage | Merge by lab, subject, date and probe serial before any split |
| Code changes mid-run | Reproducibility | File hashes and configuration saved with every output |
| Session or context reset (Claude) | The thread | `STATUS.md` and memory updated at every milestone |

## 6. Labels and losses

**Layer labels.** Per-row layer labels use v2's 16 classes from the Seahorse laminar atlas, mapped from atlas regions as in v2.
- Tier A labels map straight from the authors' layer names.
- Soft labels: each row's target is smeared along depth by the source's error (Article 3), so a 125 um source does not pretend to 20 um truth.

**Frame offsets.** One depth offset per source is learned on development data, as a shift applied to labels (v2 measured +100, +140 and -20 um). It is never applied to our recordings.

**Region-only labels** train the subfield and region heads.
- A label for one channel or a whole probe uses a "somewhere in this span" loss.
- A landmark channel trains the matching landmark head.

**Source weights.** A 1.0, B 0.7 (1.0 when IBL alignment is resolved), C 0.4, D only on its heads. These weights are tuned in round 5.

**Side targets** (our detectors, never scored):
- depth of the theta reversal;
- depth of the ripple power peak;
- DS1 and DS2 sink depths;
- granule layer;
- fissure.

**Flagged groups** (epileptic, chemogenetic, aged) train with their flag hidden from the model and are excluded from WT scores.

## 7. The transformer (Sexton-T)

### 7.1 How it reads a probe

A transformer turns its input into tokens, gives each token a note of where it sits, and then repeatedly lets every token look at the others and decide which matter.

For a probe, a token is one depth row over a short time slice. Through attention, a row near the fissure can "see" that the rows below carry a dentate-spike sink and the rows above flip theta. That is how a human reads a laminar profile.

### 7.2 Tokens

One training sample is one probe window: up to 160 rows (3.2 mm at 20 um) by 2.048 s.

| Token | What it holds | Count per row |
|---|---|---|
| Time-patch token | 256 samples (205 ms) of each stream, through a learned filterbank, then log-power and phase per band, then an MLP | 10 |
| Summary token | The row's whole-session v2 features | 1 |
| Event tokens | The row's averaged ripple, DS1, DS2 and theta-trough profiles (LFP and CSD), through a small 1-D CNN | up to 4 |

Streams a source lacks are replaced by a learned "absent" embedding, never by zeros.

### 7.3 Where each token sits

- **Depth:** sinusoidal features of absolute depth in um, plus rotary encoding along depth. A 20 um probe and a 50 um probe therefore share one depth scale.
- **Time:** rotary encoding over the 10 patches.
- **Recording-level tokens:** contact pitch, probe family, sample rate and Nyquist per stream, reference type, which streams exist.
- **Never given:** dataset, lab or subject identity (Article 7.3).

### 7.4 Backbone

- Factorized attention: each block first attends down the probe within each time patch, then along time within each row, then applies a feed-forward layer (pre-norm, SwiGLU, stochastic depth).
- Every third block also lets the summary and event tokens of all rows attend to each other.
- Cost grows with rows plus time, not rows times time.

### 7.5 Outputs and decoding

| Head | What it predicts |
|---|---|
| Layer | Per row, 16 classes |
| Subfield | Per row: CA1, CA2, CA3, DG, subiculum complex, other hippocampal formation, cortex, other gray matter, white matter, outside |
| Region | Per row: hippocampus, other hippocampal formation, cortex, thalamus, midbrain, other, outside the brain |
| Landmarks | Per-row heatmaps for the side targets |
| State | Per window: movement vs still (side task) |

Reading a whole recording:
1. Average the logits over many windows (200 by default).
2. Decode with layer order enforced, either an HMM over the layer sequence or v2's atlas-line search on the new posteriors.
3. Re-tune the 3D step (temperature, anchors, stretch SD, alpha) in round 6.

### 7.6 Built-in hippocampal knowledge

1. Filterbank kernels start as band-passes:
   - 4–8 Hz and 6–10 Hz (theta);
   - 15–30 Hz (beta);
   - 30–50 Hz and 60–100 Hz (gamma);
   - 100–150 Hz;
   - 150–250 Hz (ripples);
   - 300–600 Hz (HF).

   Free kernels sit alongside them. All of them can move during training.
2. CSD is an input, so sinks and sources are given, not discovered.
3. Event tokens hand over the clearest layer signatures: the ripple sharp wave, the DS1 and DS2 sinks, the theta-trough profile.
4. Side targets teach the landmarks directly.
5. Windows are centered on the hippocampus ±0.5 mm.
6. Curriculum: early training draws mostly windows that cross CA1 pyramidale and the granule layer, then widens.
7. Decoding forbids impossible layer orders.

### 7.7 Raw, filtered, or both: decided by experiment

Round 1 trains the same small model three ways:
- (a) v2 features only, as tokens;
- (b) prepared raw streams only;
- (c) both.

The default is (c), but the measurement decides. Fully raw 30 kHz input is not planned. It is about 1,000 times more data, and it mainly invites the model to learn each lab's hardware.

### 7.8 Sizes and compute

| Size | Width | Blocks | Parameters | Expected GPU time per full training |
|---|---|---|---|---|
| S | 192 | 8 | about 3.5M | 1–2 h |
| M | 384 | 12 | about 21M | 5–10 h |
| L | 768 | 16 | about 113M | 20–40 h |
| XL (only if L clearly beats M) | 1,024 | 24 | about 300M | days |

These estimates assume one H200, bf16 and about 1,100 tokens per sample. Data loading, not arithmetic, sets the pace: a batch of 128 windows is about 190 MB of int16. To keep up:
- shards are staged on node-local disk at job start (size checked in phase 1);
- data stay int16 until the GPU;
- the loader prefetches with several workers.

### 7.9 Training efficiency

- bf16 autocast and PyTorch scaled-dot-product attention (flash kernels).
- `torch.compile` once shapes settle.
- Gradient checkpointing for L and XL.
- Gradient accumulation when only one GPU is free.
- Single-node DDP when two GPUs are free.
- Local logging only (CSV and TensorBoard files): no outside tracking service.

## 8. Training and optimization

### 8.1 Pretraining (self-supervised, no labels)

**Masked modeling.** Hide 40–80% of the time-patch tokens, in blocks of whole rows and whole time spans. Predict their band powers and normalized waveform.

**Cross-view agreement.** Two views of the same window, such as full and spike-band-only, or 20 um and 200 um, should give matching row embeddings. This is what teaches the model to read poor views like rich ones.

**Data:**
- every awake window from every source, labeled or not, minus test mice;
- our lab's recordings only under D1.

### 8.2 Supervised training

- All heads at once, with the losses in section 6.
- Sources sampled with probability proportional to the square root of their size, so VBN's 861 probes do not drown 000165's nine.
- Tier A and B windows that cross CA1 pyramidale and the granule layer are up-weighted, as v2 did ×3.

### 8.3 Augmentations

- Views (section 3).
- Dropped rows (bad contacts) and depth stretch of ±15%.
- Small depth shifts.
- Re-referencing, and noise matched to each source's floor.
- Amplitude scaling.
- Polarity flip of the whole probe at a low rate. Sign carries layer information, so this rate is tuned, not assumed.

### 8.4 Hyperparameter search

**Tool.** Optuna (TPE sampler with ASHA pruning), storage in a journal file on temp, so it survives preemption and is safe for several workers.

**Phase 1: S model.** 60–100 trials on fold 0 with short budgets. The best 5 are rerun on all 5 folds.

**Phase 2: M model.** The learning rate is scaled down by about the square root of the width ratio and checked at three points. L is tried only if M beat S by more than one point.

**Search space:**
- learning rate, weight decay, warm-up;
- dropout and stochastic depth;
- mask ratio and mask shape;
- patch length (128, 256, 512);
- window length (1, 2, 4 s);
- rows per window (64, 96, 128, 160);
- learnable vs fixed filterbank;
- event tokens on or off, summary tokens on or off;
- label smoothing multiplier (0.5–2);
- tier weights and class weighting;
- view and stream dropout rates;
- stretch range;
- consistency-loss weight.

**Objective.** "Like ours" exact layer, frame-corrected, from tiers A and B, with within-two and median depth error as tie-breakers.

### 8.5 Six rounds

| Round | Question |
|---|---|
| R1 | Inputs: features, prepared raw, or both (S, no pretraining) |
| R2 | Built-in hippocampal knowledge: event tokens, CSD, filterbank start, side targets, each on and off |
| R3 | Pretraining: none, masked, masked plus cross-view; mask ratio; with or without our lab data (D1) |
| R4 | Hyperparameter search on S, transfer to M |
| R5 | Size (S, M, L), source sampling, tier weights, flagged groups in or out |
| R6 | Decoding and 3D: number of windows, order-constrained decoding, atlas-line settings, calibration |

Each round writes its what, why, numbers and decision to `rounds_manifest.json`. A gain is kept only if it holds across 3 seeds.

### 8.6 Ablations the final report must show

- Raw vs features vs both.
- With and without pretraining.
- With and without each tier.
- Each view's accuracy, especially spike band only and 64-row H3 windows.
- Leave-one-source-out (an unseen lab).
- The size ladder.
- v2 vs v3 on the same probes.

### 8.7 Final model

- The chosen configuration is trained with 3 seeds on all development data and the three are averaged.
- Temperature is calibrated on development data.
- The model is exported with its configuration, code hashes and normalization constants.
- Size is reported in parameters and GB.

## 9. Evaluation

### 9.1 Test set

**Frozen at the end of phase 2, before any v3 training.**

**Pool.** Sources with tier A or B labels and full LFP; spike band preferred where it exists.

**Size.** 5% of each source's mice, at least one mouse from any source with 8 or more mice. Selection is by a seeded script stratified by source, preferring mice whose probes cross CA1 pyramidale and the granule layer.

**v2's 42 held-out probes** stay held out, for a direct v2 vs v3 comparison.

**Stored.** `test_set.json` (mice, units, digests), with its hash in `STATUS.md`.

**Scored once in phase 7:**
- exact layer, within one and within two contacts, median depth error;
- each by tier and view, and on the "like ours" subset;
- calibration;
- 3D depth and AP/ML on near-vertical probes.

### 9.2 Development numbers (every round)

- 5-fold by mouse.
- Leave-one-source-out.
- The human-label benchmark: tier A development mice only.

## 10. PTEN deliverable

One page per baseline recording, as in v2, plus:
- v3 readings in the full view and the H3 view;
- agreement across views;
- v2 vs v3 agreement;
- per-row confidence;
- warnings.

The final report credits every source with its citation and license. DANDI sets are mostly CC-BY.

## 11. Phases, gates and timeline

| Phase | Work | Gate | Rough length |
|---|---|---|---|
| P0 | Constitution, plan, registry (done 2026-12-14) | User answers D1–D6 | today |
| P1 | Plumbing: planner, claims and status, readers for DANDI (LINDI + HttpFile), Allen .dat, IBL .cbin, local, downloads; validator, guards, SLURM templates, mirror, janitor. Smoke test of 2 units per kind; measure throughput. Also: node-local disk size, 000638 pitch, the Allen raw-to-NWB time match, the VBN exclusion list, duplicate keys | Smoke test report in `STATUS.md` | 2–3 days |
| P2 | Tier A first: 000638 and 000165 to shards; freeze `test_set.json`; score frozen v2 on the development mice of tier A (human-label check) | Short report to the user | 1–2 days |
| P3 | Everything else, in order: (1) IBL LF repack plus AP; (2) Allen VC raw; (3) OpenScope, SHIELD, VBN; (4) Buzsaki all sessions; (5) MAP; (6) the rest of C and D; (7) account-gated downloads as accounts arrive | Unit counts per source; failures listed | 3–5 days, mostly unattended |
| P4 | Baselines on the unified data: v2 trees and v2 net retrained; per-tier development numbers | Numbers to beat, to the user | 1–2 days |
| P5 | Pretraining | Loss curves; cross-view check | 2–3 days |
| P6 | Rounds R1–R6 with the search | User picks the final configuration | 5–8 days |
| P7 | Final training, one test scoring, final report PDF, PTEN PDF, memory and status | Delivered to netfiles `model_v3` | 2 days |

## 12. Risks and what answers them

**Our rig differs from every public lab** (H3, amplifier, reference). Answered by:
- leave-one-source-out numbers;
- the H3 view and re-referencing augmentation;
- D1 pretraining on our own recordings;
- the agreement checks on the PTEN pages.

**Big sources dominate.** Square-root sampling and per-source reporting.

**Label noise and frames.** Tiers, depth smoothing and learned offsets.

**Data loading too slow for the GPU.** Node-local staging and int16 to the GPU. If needed, precompute filterbank outputs.

**GPUs busy.** `gpu-preempt` with checkpoints. The search runs on S, which fits anywhere.

**Draft dandisets change.** Digests are pinned and rechecked.

**Over-large model memorizes mice.** Size ladder and Article 7.5.

## 13. Code layout (`v3/`)

```
v3/
  SEXTON_CONSTITUTION.md  SEXTON_V3_PLAN.md  STATUS.md  sources_v3.csv
  test_set.json  rounds_manifest.json            (written in P2 and P6)
  sexton/                                        (the package)
    registry.py  planner.py  claims.py  guards.py  validate.py
    stream/  httpfile.py  dandi.py  allen_raw.py  ibl_cbin.py  local.py  download.py
    prep/    resample.py  notch.py  csd.py  envelopes.py  state.py  windows.py
    events.py  summary.py  labels.py  views.py  shard.py
    model/   tokens.py  backbone.py  heads.py  losses.py  decode.py
    train/   pretrain.py  finetune.py  search.py  evaluate.py
    report/  report_v3.py  pten_v3.py
  slurm/  stream_array.sh  shard_array.sh  train_gpu.sh  search_worker.sh
  tools/  mirror_pull.py  quota.py  status.py  freeze_test.py
```

v2 code is reused rather than copied where it already does the job: `features.py`, `engine.py`, `validate3d.py` and `pten_report.py`.
