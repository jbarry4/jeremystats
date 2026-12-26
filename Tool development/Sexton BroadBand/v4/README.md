# Sexton v4 | Research preview · 23 December 2026

Use this build to inspect an awake mouse recording and form a working hypothesis about anatomy along one probe. The 90% localization and cell-layer goals remain open. Verify placements independently before relying on them. The frozen v3 test set remains sealed.

[Six-slide progress report](Sexton%20v4%20progress.pptx) · [PDF](Sexton%20v4%20progress.pdf) · [Interactive examples](Sexton%20v4.html) · [Label audit](Label%20audit.pdf) · [Experiment log](STATUS.md)

## Run on this workstation

1. Double-click **Start Sexton v4.bat** and keep its console open. The browser talks to a local Python process. **Sexton v4.html** alone is an offline demonstration.
2. Select **Open recording** for a file or **Live stream** for a growing file, CSC folder or the installed read-only Lucidify bridge. Use only a new eligible awake control outside the excluded lab and study cohorts. The eligibility check is separate from file format validation.
3. Check pitch, gain, sample rate, bad contacts (one-based) and physical order. The first channel is shallowest unless reversed. Pair only adjacent channels sharing a depth. Separate shanks first. For Neuralynx, verify common timestamps and continuous acquisition across channels.
4. Start with **Unknown or partial span**. Inspect the anatomy, uncertainty flags, signal evidence and possible misses. AP, ML, tilt and last-contact depth control a separate, conditional atlas projection. Confirm sign conventions and the distance from tip to contact before using it.
5. Allow 24.576 seconds of new data for a first live result. Four blocks (98.304 seconds) are the default. For a stationary placement compare eight blocks (196.608 seconds). Stop and restart after a move. Extra averaging across positions can obscure a boundary. Stop the reader before closing the console.

### Inputs and local dependencies

- Binary .dat or .bin files use interleaved little-endian signed 16-bit samples. Supply 6–384 channels, 625–60,000 Hz, µV per count and 10–55 µm pitch. Each 2.048-second window needs an integral sample count. Strip sync or unrelated channels before use.
- A Neuralynx CSC folder should contain a single aligned, continuous segment. Lucidify snapshots use the supported uncompressed 1,250 Hz .npz layout. Live file reading begins at the current end. The bridge requires the local Lucidify configuration and 30 kHz CSC frames. A frame gap stops acquisition.
- This installation uses the local Miniconda environment and model bundles under E:\Sexton Data\v4. Keep the neighboring v3, Sexton Localizer and Jarvis dependencies in place. The interactive HTML examples and reports can be opened separately.
- The hardware bridge was exercised with simulated frames. A physical rig and simultaneous histology were unavailable for validation. Browser checks covered import, replay, atlas, mobile layout, live file reading and stop. The older guard code can emit file-handle warnings during tests.

## Choose the model before looking at the result

| Desktop mode | Bundle | Appropriate use |
|---|---|---|
| Unknown or partial span | shape | Default for uncertain coverage. Uses 24 extra spectral features, broad tracks and short views. |
| Hippocampal window | depth1 | When other evidence already indicates a hippocampal crossing. The optional cell emphasis changes the precision and recall tradeoff. |
| Full span · Cortex to thalamus | span | Visual Coding style full in-brain spans. Confirm transfer to the recording configuration first. |

The CLI in localize.py uses the hippocampal model by default. Use --spectral to match the desktop default, or --span for full span. Run python -B localize.py --help for input options. Desktop ensembles use 15 models. The evaluation uses only models that excluded the relevant mice or source. The numbers below describe those experiments, and cannot guarantee performance on a new setup.

## Evidence and interpretation

The core development cohort contains 2,853 awake public recordings from 424 mice across nine sources. We used existing Jarvis shards in place and streamed new public recording ranges into memory on VACC. Derived features, evaluations and model bundles were retained. Additional views and repeated measurements share mice.

Within-one agreement allows an adjacent contact with the same published class. A contact does not represent a fixed distance across probes. Thin-layer recall separately asks whether a labeled CA1 pyramidal or DG granule row was recovered within one contact. Neither metric establishes histological accuracy.

| Development comparison | Observation | Evidence under results/ |
|---|---|---|
| Same crossings, entire source excluded | IBL 42.52% → 56.20% across 103 probes. Allen 68.88% → 70.63% across 279. Only the IBL gain clearly separated from zero. Thin-layer recall was 34.75% and 44.89% respectively for depth1. | report.json, paired_tests.json |
| Broad coverage | On 246 Visual Coding probes, held-mouse full-span agreement rose from 58.01% to 77.75%. | timing.json |
| Spectral model | On 2,751 short views with the source excluded, agreement rose from 50.7% to 55.6% against a matched 85-feature model. Thin-layer recall on short crossings fell from 47.8% to 42.0%. | study_source_revisit_shape_terrain.json |
| Fresh IBL stress test | Frozen models scored 271 recordings. Of 268 whole probes with no hippocampal label, shape called hippocampus anywhere on 12 with the mouse excluded and 114 with the source excluded. The corresponding depth1 counts were 170 and 194. Calls in unassigned regions count in this conservative measure. | offsite.json, whole_negative |
| Continuous duration | One probe per Visual Coding mouse, 46 mice. Agreement at one, four, eight and twelve blocks was 77.61%, 78.51%, 79.13% and 79.10%. A block is twelve 2.048-second windows. The ten-minute option is exploratory. | timing.json |
| Conditional anatomy | In 366 IBL records a manipulator prior plus signals improved agreement from 53.88% to 64.98%. Thin-layer recall fell. Nominal 90% depth ranges covered only 39%, so numerical ranges were removed. The browser projection differs from this experiment. | trajectory_needles.json supersedes trajectory.json |

### Dentate spikes, ICA and label quality

We tested 1,594 coarsely labeled records, ICA-derived gamma evidence, transient current-source density, sharp waves, ripples and possible depth offsets. The gains varied across sources. No inferred label replaced a published one. The [interactive label audit](Label%20audit.html) separates suspected offsets from measured disagreement. Check raw channel order, reference, probe geometry, anatomical frame and independent landmarks before applying any correction. A discrepancy can originate in the model.

A 5–100 Hz signed event contrast selected the authors’ exact hilar contact on 83 of 99 shanks when limited to two ends, versus 64 when all sites were eligible. In 88 cases the reference already lay at an end. These 99 shanks came from 16 mice. Treat this as exploratory evidence for orientation. The experiment cannot establish DG layer boundaries or dentate spike subtype. See results/hilus_events.json and results/points_shape.json.

The [rat ICA study by Fernández-Ruiz and colleagues](https://doi.org/10.1126/science.abf3119) informed the component analysis. The [mouse hilar reference study](https://pmc.ncbi.nlm.nih.gov/articles/PMC5293146/) and [dentate spike analysis](https://pmc.ncbi.nlm.nih.gov/articles/PMC11023929/) informed the event hypotheses. The coordinate work uses the [IBL target transform](https://int-brain-lab.github.io/ibleatools/api/feature_computation.add_target_coordinates.html).

## Verification and closeout

From this directory in the installed Python environment, run python -B render.py, python -B -m unittest -v and python -B check_views.py. The last command requires the local browser and model bundles. See STATUS.md for experiment history. The research scripts use VACC paths and frozen cohort checks. The desktop does not need a training job.

The next independent validation should include blinded histology, true misses and short shanks from an unfamiliar recording setup. Record exact and within-one agreement, thin-layer precision and recall, and false calls per probe separately. Keep the one-time evaluation sealed until a final protocol is agreed.
