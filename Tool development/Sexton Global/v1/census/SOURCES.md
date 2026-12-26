# Sexton Global v1: public mouse recordings with localized channels

Census of 2026-12-24/25. It covers four places:

- the v1 Sexton catalogue (IBL, Allen, Steinmetz, Stringer, Buzsaki);
- whole-probe scans of the Allen-pipeline DANDI sets;
- the v3 DANDI sweep of 130 mouse electrophysiology dandisets (12-14), re-read for regions beyond the hippocampus;
- the Allen Institute for Neural Dynamics open-data bucket.

"Shanks" are planned whole-probe units. Every number below was counted from the source on the dates above.

## Streaming now (P2, whole probes, per-channel atlas labels)

| Source | Access (byte ranges) | Shanks | Mice | Labels (tier) | Bands | Notes |
|---|---|---|---|---|---|---|
| IBL Brain Wide Map + repeated site | openalyx / AWS, mtscomp chunks | 1,049 | 150 | CCF per channel; histology aligned to ephys (B for resolved, C otherwise) | LF 2.5 kHz, AP 30 kHz | 719 resolved alignments |
| Allen Visual Coding Neuropixels | Allen S3 raw `lfp_band.dat` / `spike_band.dat` | 284 | 52 | CCF per channel (B) | LF 2.5 kHz, AP 30 kHz | LF columns in blocks of 24 (v5 fix); spike band in channel order (measured 12-24); windows 10-80% of the session |
| Allen Visual Behavior Neuropixels | Allen S3 probe LFP NWB (DANDI 000713 copy) | 905 | 81 | CCF per channel (B) | LF 1.25 kHz, every 4th channel | windows 10-80% |
| OpenScope 000248, 000563, 001191, 001637, 001568, 000690 | DANDI S3 NWB | 716 | see plans | CCF per channel (B) | LF 1.25 kHz | 000253 (optogenetic silencing) and 001417/001416 (psilocybin) excluded |
| SHIELD 001051 | DANDI S3 NWB | 458 | 24 | CCF per channel (B) | LF 1.25 kHz | |
| Steinmetz et al. 2019 | VACC copy + figshare tar byte ranges | 91 | 10 | CCF per channel from histology (C) | LF 2.5 kHz | |
| PFC map 001260 (Nat Neurosci 2025) | DANDI S3 NWB | 74 | see plan | Allen acronym per channel, DiI + SHARP-Track (C) | LF 2.5 kHz | no CCF coordinates in the file: region training only, no track scoring |

Total planned: 3,577 shanks.

## Catalogued, reader still to write (v1.1)

| Source | What it holds | Why not yet |
|---|---|---|
| MAP, DANDI 000363 (Chen et al., Cell 2024) | brain-wide Neuropixels with light-sheet + ephys-landmark CCF per electrode | the 30 kHz band is spike band only, stored as 30 s x 4-channel chunks: a 1 s window costs about 0.7 GB per probe; units-only features are cheap and planned |
| DANDI 000302 (habenular neurophysiology) | Neuropixels, Allen acronym per channel (SF, fx, LSr, act), 12 mice | condition check (2.7) and reader |
| DANDI 001419 / 001420 / 001421 (short-latency auditory pathways) | per-channel area and layer labels (A1L1, A2L5, ICc, ICe, MGd, BIC, SG); 41, 12 and 26 mice | probe geometry and condition check |
| DANDI 000473 (Esr1+ hypothalamic-habenula neurons) | Neuropixels with acronyms (AON, PL5, ACAd5, ORBvl5), 25 mice | listed as an optogenetic study: condition check before any use |
| DANDI 000458 (simultaneous EEG + extracellular) | Neuropixels with acronyms (MOs, RSPagl, SSp-bfd, VISp), 23 mice | electrical stimulation and anesthesia epochs: awake, unstimulated windows only after a check |
| DANDI 001530 (contextual gating of whisker responses by frontal cortex) | 260 channels (ALM, wM2), 21 mice | label granularity check |
| Stringer et al. 2019 (figshare) | 8 probes x 3 mice, region per channel, spikes only | units-only features |
| Allen Institute for Neural Dynamics open data (s3://aind-open-data) | 2,350 ecephys prefixes (raw Zarr + 781 sorted NWB assets, 2022-2026) | the CCF channel locations were not found in the sorted assets; the SmartSPIM / alignment assets must be matched first |

## Region name per probe or shank only (tier D: presence labels, not per-bin)

These sets name a region for a probe or shank but do not place each channel:

| Region | Dandisets |
|---|---|
| ALM | 000006, 000007, 000010, 000011, 000060, 000221, 000894, 001848, 002045 |
| thalamus | 000005, 000009 |
| entorhinal | 000230 |
| barrel cortex | 000231 |
| superior colliculus | 000301 |
| cerebellar cortex | 000572 |
| postsubiculum | 000939 |
| head direction circuits (ADn, PoSub) | 000056 |
| retrosplenial | 000987 |
| amygdala | 001203 |
| A1 | 001259 |
| striatum | 001610 |
| superior paraolivary | 001687 |
| S1 trunk | 001868 |
| MOp5 | 002056 |

Also in this group: the Buzsaki databank mouse sessions (39 shanks in the v1 catalogue).

## Out (manipulated, not mouse, not in vivo, or no positions)

| Reason | Dandisets |
|---|---|
| Manipulated | 001171 whisker deprivation; 001177 and 001180 Parkinson's models; 001375 DREADDs; 001428 aged or post-surgery; 002101 receptor knockdown; 000253 optogenetic silencing; 001416/001417 psilocybin; 000114 and 001511/001512 optogenetic tagging studies (condition check pending) |
| Simulations and test sets | 000028, 000029, 000034, 000411, 000544, 000618, 001951 |
| Not in vivo | organoids and cultures: 001374, 001603, 002174; spinal cord: 001469 |
| Not mouse | human: 001347 |
| No channel positions | 000957 Neuropixels Ultra motion set |
| Duplicates | 000017 (Steinmetz 2019 as NWB), 000021 (Allen Visual Coding), 000409 (IBL Brain Wide Map) |

## Next census steps

1. Run a fresh DANDI listing for mouse electrophysiology sets created after 2026-12-14.
2. Add the datasets named in the literature harvest's `open_data` and `brainwide_datasets` topics (figshare, Zenodo, GIN).
3. Match the AIND sorted assets to their histology alignment assets.
