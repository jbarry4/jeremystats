# Leadline model card

The model bundle (`leadline-models`, version in `manifest.json`) holds two frozen models and the atlas tables they
need. It is plain arrays (`.npz`, read with `allow_pickle=False`) and JSON, with a SHA-256 for every file.

## Leadline Brain

- **What it does.** Names the brain division (12 divisions, fiber tracts, ventricles, outside the brain), the Allen
  "Beryl" region, the "Cosmos" area and the isocortical layer at each 40 µm bin of a shank, and finds the most likely
  straight track through the Allen CCF. The division is the answer; the region is a ranked suggestion.
- **Model.** Network "L3s" (bundle 1.1.0): five dilated 1-D convolutional networks (seeds), 192 channels, receptive
  field about 1.5 mm, averaged, trained with one view in three thinned to 50, 75 or 100 µm spacing and with the
  features a cut view cannot compute marked missing (it replaced "L3", bundle 1.0.x, by a rule fixed beforehand);
  then a track search over the CCF and a fused, calibrated readout (network, training prior and atlas along the
  plausible tracks; settings and temperature fitted on fold 0, stored in `brain/model.json`).
- **Inputs it uses.** LF-band features (spectra, local and CSD versions, along-shank correlations, theta phase
  reversal) and, when present, four spike-band features. Unit landmarks (from spike sorts) were seen in training but
  are never computed by the package; the networks were trained with them missing on 25% of views.
- **Training data.** Public recordings from awake, head-fixed mice only: IBL brain-wide map, Allen Visual Coding,
  Visual Behavior Neuropixels, OpenScope, SHIELD, Steinmetz et al. 2019 and a prefrontal map (3,338 shanks, 438
  mice). No anesthetized, manipulated or mutant animals; no recording from the laboratory that built it.
- **Sealed test set.** 12 mice (97 shanks; list hash 2d5b29b417638fcd) never trained or chose anything, and have not
  been scored. 87 further shanks (7 mice) on the test side of the same rule were excluded and not scored.
- **Performance** (fused, with a plan simulated 500 µm and 5 degrees off; bins with the right division; 95% intervals
  over mice): held-out mice 80.7% (79.4-81.9); each IBL laboratory held out 71.3% (69.7-72.9); the UCL laboratory
  held out 82.8% (78.4-87.0). Without a plan: 76.3% and 60.5%. Calibration error 0.025 with a plan (0.120 before the
  temperature) and 0.017 without. Plan quality
  (held-out mice): fused 81.0% with a perfect plan and 79.6% with the tip 1 mm off, against 79.3% and 44.9% for the
  atlas along the plan alone.
- **Known weaknesses.** Short spans and sparse contacts (see the paper's Fig. 4: network calls on 0.64 mm spans 71%
  with the retrained network, 62% with the first); LF-only short probes lower still. Shanks far from any training
  track. Rare divisions (cortical subplate, pallidum, hypothalamus) near 64-68% recall. Regions finer than
  divisions near 50%. Without a plan, the track can land in the mirror hemisphere or a similar laminar sequence
  elsewhere. The track search only improves on plans more than about 250 µm off; from a perfect plan it drifts a
  median 229 µm, so keep a histology-verified track and use the labels along it.

## Leadline Hippocampus

- **What it does.** Names one of 16 classes at each contact where the shank crosses the hippocampus: four CA1 strata,
  the upper and lower dentate molecular layers, the granule layer, hilus, CA3, CA2, subiculum, cortex, white matter,
  alveus, thalamus, other.
- **Model.** 50 transformer networks (five folds by ten seeds; three layers, width 96, four heads) over 40 µm tokens,
  averaged in probability, then a decoder that keeps the anatomical order of layers. Version "pspl" of Sexton v5,
  trained with tokens from short spans.
- **Training data.** Public recordings with expert hippocampal labels (IBL and Allen; the Steinmetz recordings were
  left out). Awake mice only.
- **Performance** (layers within one contact of the expert label; known laboratories / IBL held out / Allen held
  out): 82.4 / 69.5 / 79.1% on standard windows; 76.7 / 61.2 / 74.7% on 0.64 mm spans. Region level: 88.5 / 79.5 /
  86.3%. IBL's own annotators agree with each other 85.5% on the same probes. Held-out numbers are 2 to 5 points
  optimistic for windows placed away from the labeled hippocampus.
- **Known weaknesses.** Probes that start inside the hippocampus, pass through it upside down or run long through
  CA3 below the dentate. On one set of older recordings from one laboratory, both dentate blades were placed at the
  DS sinks in only 7 of 16; the cause is unknown.

## Intended use

A second opinion on probe position from the recording itself, alongside histology where it exists. Not for
anesthetized animals, other species or very young animals. Check any placement that matters.

## Ethics

Trained only on public data shared by their authors for reuse; attribution to those data sets is required.
