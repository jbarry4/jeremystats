# Probe orientations: what the public recordings cover and what labs report

Sexton Global v1, 2026-12-25. Two sources, kept apart because they measure different things:

1. **The census** of the public recordings the model learns from: the angle of every histology track, fitted by
   least squares through the shank's own atlas positions (`code/sg/census.py`, job 7476010; files in
   `census/out/`).
2. **The literature**: insertion angles written in the methods of open-access papers (`code/sg/litft.py`, job
   7475900; files `orientations_ft.jsonl` and `orientations_ft_summary.json` in this folder).

## 1. The public recordings (3,397 tracks with histology)

Angle from vertical (theta) of the fitted track. The PFC map (74 shanks) has depths but no 3-D track and is not
counted; 41 Allen VBN and 11 SHIELD shanks have no usable 3-D coordinates.

| Source | Tracks | 5th percentile | Median | 95th percentile | Over 45 degrees | Median stretch |
|---|---|---|---|---|---|---|
| IBL | 1,038 | 5.8 | 13.4 | 23.9 | 1 | 0.99 |
| Allen Visual Coding | 277 | 4.8 | 29.4 | 48.2 | 30 | 1.00 |
| Allen Visual Behavior | 828 | 4.4 | 23.7 | 41.3 | 8 | 1.12 |
| OpenScope | 716 | 6.5 | 22.0 | 35.7 | 9 | 1.05 |
| SHIELD | 447 | 6.7 | 28.5 | 44.3 | 21 | 1.06 |
| Steinmetz | 91 | 8.1 | 17.5 | 30.0 | 0 | 1.00 |
| All | 3,397 | 5.4 | 18.8 | 40.7 | 69 | |

Share of all tracks per 5-degree bin of theta: 0-5: 4.2%, 5-10: 13.7%, 10-15: 18.5%, 15-20: 17.5%, 20-25: 10.3%,
25-30: 10.8%, 30-35: 11.6%, 35-40: 7.6%, 40-45: 3.6%, 45-50: 1.2%, 50-55: 0.4%, over 55: 0.4% (14 tracks).

Stretch is microns of track per micron of shank. Allen VBN's 1.12 means its published positions spread about 12%
further than the contacts do; v3 found the same, and the track search allows a stretch of 0.94 to 1.06 around each
candidate.

Which way the top of the shank leans from its tip (percent of each source's tracks):

| Source | Top anterior, lateral | Top anterior, medial | Top posterior, lateral | Top posterior, medial |
|---|---|---|---|---|
| IBL | 47 | 39 | 8 | 6 |
| Allen VC | 41 | 1 | 57 | 1 |
| Allen VBN | 47 | 1 | 50 | 1 |
| OpenScope | 32 | 14 | 39 | 15 |
| SHIELD | 56 | 7 | 30 | 6 |
| Steinmetz | 24 | 16 | 35 | 24 |

Median tilt of the track away from vertical, split into its two planes: IBL 5.4 degrees front-to-back and 11.7
side-to-side; Allen VC 15.4 and 23.1; Allen VBN 11.7 and 19.4; OpenScope 14.1 and 15.0; SHIELD 15.9 and 21.6;
Steinmetz 10.0 and 11.2. Allen's probes nearly all come in from the side (top lateral), as their multi-probe rigs
require; IBL's lean about twice as much side to side as front to back.

Most common paths from the top of the shank down (first four divisions): Isocortex, fiber tracts, HPF, fiber
tracts (947 tracks); Isocortex, fiber tracts, HPF, TH (301); Isocortex, HPF, TH (281); Isocortex, fiber tracts,
HPF, MB (186). Cerebellar paths (CB, fiber tracts, CB) come from IBL only (63 tracks).

## 2. What labs write (PubMed Central open-access full text)

10,538 open-access articles matched the probe-recording queries (rodent brain, silicon probes, Neuropixels,
tetrodes); their methods sections were read and every sentence that gives an insertion angle was kept: **474
articles, 1,060 sentences** (2010-2014: 24 articles; 2015-2019: 101; 2020-2024: 212; 2025-2026: 137). One batch of
results (around record 640) was lost to an NCBI time-out before the retry was added.

Angles mentioned per 5-degree bin (articles): 0: 27, 5: 30, 10: 75, 15: 69, 20: 57, 25: 31, 30: 94, 35: 23,
40: 30, 45: 83, 50: 10, 55: 14, 60: 24, 65: 6, 70: 3, 75: 3, 80: 5, 85: 4, 90: 31.

**Reference frames are often unstated.** Of the 474 articles, 74 say the angle is from (or relative to) vertical,
22 from horizontal, 68 relative to the brain or skull surface, 37 use "perpendicular", 35 name a sagittal and 31 a
coronal plane, 34 measure toward the midline. Where the sentence says "from vertical", the angles are 10 degrees
(36 mentions), 30 (34), 20 (33), 15 (29), 35 (21), 25 (13), 0 (12), 45 (11), 40 (11), 55 (7): the same range as the
public recordings. The peaks at 45 and 90 degrees in the full list come mostly from sentences without a frame or
"to the horizontal" (a 60-degree angle to the horizontal is 30 degrees from vertical), and from head-plate or
stereotaxic-arm settings rather than the probe.

Per target, from sentences that also name a region (articles; median of the angles mentioned):

| Target named in the sentence | Articles | Median angle | Example PMIDs |
|---|---|---|---|
| Hippocampus | 23 | 24 | 27914197, 30664629, 32327634 |
| Visual cortex | 22 | 39 | 27501052, 28395730, 33004789 |
| Somatosensory cortex | 20 | 35 | 27891080, 29847801 |
| Cortical layers (laminar recordings) | 16 | 25 | 23060750, 27120164, 27990451 |
| CA1 | 16 | 20 | 28811461, 28391402, 30627662 |
| Prefrontal cortex | 15 | 10 | 23646166, 31263153 |
| Entorhinal cortex | 13 | 12.5 | 30703080, 31191258, 31996750 |
| Auditory cortex | 11 | 20 | 25004203, 25162524, 31375760 |
| Cerebellar cortex | 11 | 42.5 | 26321928, 30212563, 34324417 |
| Motor cortex | 8 | 15 | 31125152, 31875851, 37615347 |
| Dorsal striatum | 7 | 19 | 22163020, 38253540 |
| Thalamus | 5 | 30 | 36418401, 37615347 |
| Medulla | 4 | 45 | 22303446, 24605091, 25748028 |

Limits: the query asked for rodents, so a minority of these articles are rat studies (8 articles name rats in the
angle sentence itself, 29 name mice); the region match is by words in the same sentence; abstracts were not used
(they almost never give angles).

## 3. What this means for the model

- The blind search tries every line up to **55 degrees** from vertical (raised from 45 on 12-25 after this census:
  45 degrees missed 69 public tracks, 30 of them Allen VC). 14 public tracks (0.4%) lie beyond 55.
- With a plan (the lab's target and angle), the search looks only inside a cone around the planned direction, at
  any angle from vertical, so a horizontal approach (for example to the cerebellum or the auditory cortex, which the
  literature reports at 45 to 90 degrees) is covered when it is planned.
- The two hemispheres cannot be told apart from the signals; every track is reported together with its mirror image.
- Angles the public data rarely contain (over 45 degrees: 2% of tracks) are where calls are least tested.
