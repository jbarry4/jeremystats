# Changelog

Package versions (`leadline`) and model bundle versions (`leadline-models`, in `manifest.json`) are numbered
together from 1.1.0 on.

## 1.1.0 (2026-12-25)

Package
- Reports a note on planned reads: the track search corrects plans that are off by more than about 250 µm; a
  track verified to better than that should be kept, with Leadline's labels read along it.
- Reports a note on shanks shorter than 2 mm (short probes read less well than whole Neuropixels shanks).
- Shorter placeholder in the local page's probe-file field, with the accepted file types listed under it.

Model bundle 1.1.0
- Leadline Brain is network L3s: trained with one view in three thinned to 50, 75 or 100 µm spacing and with the
  features a cut view cannot compute marked missing. It replaced L3 by a rule fixed before its results: no worse
  on whole shanks (fused, held-out mice 80.7% against 80.7%; IBL laboratories 71.3% against 71.0%; UCL 82.8%
  against 83.4%) and better on short or sparse probes (0.64 mm spans 70.7% against 62.5%; 100 µm spacing 78.4%
  against 70.8%; network calls).
- Fusion settings and temperatures fitted on development fold 0, unchanged from 1.0.1.
- The manifest records the sealed test-set hash (2d5b29b417638fcd).
- Leadline Hippocampus unchanged (v5 pspl).

## 1.0.1

- The package computes the fused, calibrated division call that the paper evaluates (network, training prior and
  atlas along the plausible tracks), and keeps the network's own call beside it.
- Gaps between sparse contacts and runs of bad contacts are kept as missing rows, so the network sees the true
  spacing.
- The bundle carries the training prior over divisions and the fold-0 fusion settings and temperatures.

## 1.0.0

- First package: readers for SpikeGLX, Open Ephys, Neuralynx, NWB, NumPy and raw binary files (more through neo
  and SpikeInterface); probe catalog, probeinterface JSON, Kilosort channel maps and CSV; plans as AP, ML and depth,
  tip DV, tilts, CCF tip and entry, or a CSV per recording; command line, Python, local page, Slurm array and
  containers.
