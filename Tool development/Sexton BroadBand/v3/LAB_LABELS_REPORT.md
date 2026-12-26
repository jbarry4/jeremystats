# Why the two hand-labelled labs disagree (2026-12-15)

Written for the user, after their deck comment: "throw away labs that stray too far from the literature, and develop a
report on why those labs are so off. Did they just mess up their labeling?"

## Short answer

- **No sign of mistakes.** Both labs labelled each contact with sound methods. Their labels follow a convention, and the
  conventions differ from each other and from a cell-body atlas.
- **The biggest single difference:** both labs mark the pyramidal layer about twice as thick as the cell bodies are. In
  the dentate, both draw a thinner molecular layer than the atlas or the physiology.
- **Aery Jones sits further from the literature than Shuman.** Their CA1 labels are about 65 µm deeper than the ripple
  and theta landmarks say. At their 50 µm contact spacing that is just over one contact.
- **The model's within-lab cost of the anchors is one mouse, not the labels.** On one Aery Jones mouse (Ladybug, three
  recordings) the anchored model calls the whole hippocampus "other". Every other probe scores the same or better with
  anchors.
- **Recommendation: keep both labs.** Test whether Aery Jones's layer borders help or hurt, instead of dropping them by
  hand. That test is running (round 5, below), and the theta review pages are there for your eye.

## 1. How each lab made its labels

| | Shuman lab (DANDI 000638; Feng et al., Cell Rep 2025) | Aery Jones (DANDI 000165; Aery Jones et al., Cell Rep 2021) |
|---|---|---|
| Probe | 256-channel Masmanidis probes, 64 contacts per hippocampal shank, acute, head-fixed in VR | 32-contact single shank, 50 µm spacing (9 mice); four-shank 200 µm probes (the rest), chronic |
| Evidence | Theta peak power, theta and gamma phase shift, theta and gamma coherence, dentate spike phase reversal, spike density, plus DiI probe tracks in NeuN/DAPI sections | Nissl sections with an electrolytic lesion at every contact (30 µA, 1-2 s; every third 30 µm section stained), raw LFP, the sharp-wave-ripple spectrogram, and dentate spikes |
| Their own rule worth knowing | Shanks kept only if they covered the CA1 and dentate layers | "Only DG sites with visually confirmed dentate spikes were included" |
| What the labels were for | Layer-averaged theta power and coherence | Picking one CA1 pyramidale channel for ripples, a radiatum stretch for CSD, the dentate spike channel |
| Contact spacing | Not stated. We estimated 21.5 µm by matching their pyramidale-to-fissure distance to the atlas (tools/pitch_000638.py) | Stated: 50 µm |

Both are reasonable ways to label. Neither lab set out to draw anatomical borders to the nearest 20 µm: each needed to
know which contact sits in which layer for its own analysis.

## 2. What the labels look like

Thickness of each labelled layer (µm, median over probes; the upper dentate blade):

| Layer | Mouse atlas (86 tracks, CCFv3 + Seahorse) | Shuman (11 control probes) | Aery Jones (9 mice, single shank) |
|---|---|---|---|
| Oriens | | 194 | 100 |
| Pyramidale | 80 (70-100) | **194** | **150** |
| Radiatum | 290 (220-340) | 236 | 200 |
| Lacunosum-moleculare | 125 (100-140) | 150 | 150 |
| Dentate molecular | 215 (160-260) | 172 | **150** (100 on the review probes) |
| Granule | 110 (90-185) | 108 | 100 |

Aery Jones's numbers move in 50 µm steps: a layer gets whole contacts.

- **Pyramidale twice too thick in both labs.** This looks like a functional definition. "Pyr" marks where pyramidal
  signals (ripples, spikes) are strong, and those reach beyond the cell bodies. It is not a mistake, but it is not the
  anatomy either.
- **Dentate molecular layer thin in both** (150-172 against 215), and Aery Jones's lacunosum-moleculare is thick (150
  against 125). Their fissure is drawn deeper than the atlas would put it.
- **Labels are per mouse.** Every session of a mouse carries the same label sequence (e.g. Aphid01, 03, 05). That is
  right for a chronic implant if the probe did not move.
- **Hilus versus CA3.** Some Aery Jones probes label the stretch between the two granule layers "CA3-pyr" rather than
  hilus. Their scheme does not always separate CA3c from the hilus.

## 3. The labels against the physiology

Physiological landmark minus the lab's own label, training mice only (anchors_measured.csv). Plus means the landmark is
deeper than the label.

| Landmark | Shuman | Aery Jones | Literature |
|---|---|---|---|
| Ripple peak vs pyramidale centre | +11 µm | **-65** | 0 ± 40 |
| Sharp-wave sink vs radiatum centre | +67 | +12 | 0 ± 145 |
| Theta peak vs fissure | -14 | **-65** | 0 ± 60 |
| Dentate spike reversal vs granule top | +41 | **-80** | 0 ± 55 |
| Hilus landmark vs hilus centre | -7 | +40 | 0 ± 50 |

- **Shuman agrees with the literature on CA1.** Caveat: their contact spacing is our estimate, fitted to the atlas, so
  their distances in µm are not an independent check of spacing. Offsets of one or two contacts are fine either way.
- **Shuman's dentate is compressed.** The theta peak sits 14 µm above their fissure and the dentate spike reversal 41
  µm below their granule top. So the physiology puts fissure-to-granule at about 238 µm, against their 183.
- **Aery Jones's CA1 and fissure sit about 65 µm deeper than the physiology,** on several landmarks at once. That is
  what a convention or a registration offset looks like; a careless error would scatter instead. With 50 µm contacts,
  electrolytic lesions tens of µm across and sections every 90 µm, an offset of one contact is within what that
  method can resolve.
- **Their detectors are noisy too.** Aery Jones's dentate spike reversal has a robust spread of 156 µm across mice.
  Some of the disagreement is our detectors on 50 µm data, not their labels.

## 4. Where the model's errors fall

- **Within a lab (five folds):** the anchored model's lower cell-row score (81.9 vs 91.9%) comes from one mouse. On
  Ladybug's three recordings it reads the whole hippocampus as "other". On the other 31 probes:

| | Within one contact | Cell-layer rows |
|---|---|---|
| Plain L | 89.1% | 91.2% |
| L + anchors | 90.2% | 89.9% |

  This does not change the choice: dropping a mouse after seeing its score would be a post-hoc pick. It does show that
  the anchors' cost is one failure (a probe the model sees as outside the hippocampus), not a shift everywhere. A likely
  reason: Ladybug's 32 contacts end in lacunosum-moleculare, so the theta peak (one of the three anchors) is below the
  tip, and the probe holds CA1 only. Its signals are otherwise ordinary (no bad rows, usual amplitudes). Our H3 probes
  span CA1 to the dentate, so this case should not arise there, but it is a weakness to know about.
- **With a whole lab held out, errors are mostly not at the lab's borders.** Errors fall near a labelled border no
  more often than rows in general (Shuman held out: 47-50% of errors within 2.5 rows of a border, against 60% of rows;
  Aery Jones: 68-69% against 77%). They are whole-layer calls:
  - Shuman's hilus read as granule layer (71-82 rows): the model draws the molecular layer at atlas thickness, which
    Shuman's own physiology supports (above).
  - Shuman's oriens read as cortex.
  - Aery Jones's "cortex" read as oriens or "other" (134-176 rows): consistent with their CA1 sitting deeper than the
    physiology, so their cortex label reaches into what the signals call oriens.

  So the labs' conventions explain much of the unseen-lab gap, but not as a border nudge: a convention moves whole
  layers.

## 5. The theta review (for your eye)

`theta_review/theta_review.pdf` has 12 pages: 3 probes each from Shuman, Aery Jones, Allen Visual Coding and IBL, all
development mice (never the frozen test mice).

Each page shows:
- about 15 s of the most theta-rich LFP, every row, with the lab's borders drawn across it (guessed from the signal,
  no running speed; where the stored 2 s windows do not chain, 8 of them are joined and the joins marked);
- four layer rails: the lab, StrataScope's proposal, Sexton with anchors, plain Sexton (both held out);
- the physiology markers the anchors use;
- the depth curves: theta power, ripple power, multiunit, theta phase.

**StrataScope did badly here: its pyramidale lands 150-400 µm too shallow on all 12 probes.** Its rule (Toothy's
ripple power over theta, above the first theta peak) wants a multiunit curve and a clear ripple maximum. These sets
have no multiunit band, and their mean ripple power keeps rising into the dentate. On our own H3 probes the same rule
lands within 1-5 channels. So treat its rail as "StrataScope without its inputs", not as a second opinion. Sexton's
calls are within 50 µm of the lab's pyramidale on 7 probes and follow the ripple marker where the atlas labels do not
(IBL).

What to look for: does each lab's teal border line sit where the traces change (theta growing toward the fissure, the
phase turning, the dentate's own rhythm), or a contact or two away?

## 6. What is running (round 5, size L, same budget as the candidate)

| Run | What it tests | Settings |
|---|---|---|
| r5_LancNoAJ | Do Aery Jones's layer borders help or hurt an unseen lab? Their layer borders never train the layer head; their subfield and region labels still do | Five folds, Shuman held out |
| r5_LancDS | Does the dentate spike reversal help as a fourth anchor? DS1 and DS2 typing stay out | Five folds, both labs held out |

If r5_LancNoAJ does better on Shuman held out, Aery Jones's layer labels were hurting and should go. If it does worse,
they carry information despite the offset, and we keep them. Either way the data decide, not the literature distance
alone.

## Sources

- Feng, Diego, Dong et al. (2025) Distinct changes to hippocampal and medial entorhinal circuits emerge across the
  progression of cognitive deficits in epilepsy. Cell Rep 44:115131. Methods, "Acute silicon probe recordings" and
  "Post-processing and analysis of local field potential data".
  [PDF](https://zachpenn.github.io/publications/2025_Feng_Diego_Dong_etal.pdf)
- Aery Jones, Rao, Zilberter et al. (2021) Dentate gyrus and CA3 GABAergic interneurons bidirectionally modulate
  signatures of internal and external drive to CA1. Cell Rep 37:110159. Methods, "Histology" and "LFP analysis".
  [PMC9069800](https://pmc.ncbi.nlm.nih.gov/articles/PMC9069800)
- [DANDI 000165](https://dandiarchive.org/dandiset/000165), DANDI 000638 (dataset descriptions).
