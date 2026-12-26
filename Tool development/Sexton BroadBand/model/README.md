# Sexton BroadBand: the wild-type placement model (Aim 3)

Trained on public, awake, histology-checked ("Absolute") mouse recordings only.
Our recordings are never training data; they are only placed.

Run in this order with `C:\Users\Z390\miniconda3\python.exe -I` (lfpack lives there):

| Step | Script | Writes (under `Sexton Data\model\`) |
|---|---|---|
| 1 | `extract_public.py` | `shanks\*.npz`: per-shank features, labels, coordinates |
| 2 | `train_eval.py` | `results.json`, `per_shank_round{0,1}.csv`, `oof_round{0,1}.npz`, `refine.csv`, `model_final.pkl`, `labels_refined.npz` |
| 3 | `precision_decomp.py` | adds `decomposition` and `pten_like_windows` to `results.json` |
| 4 | `pten_place.py` | `pten\<gid>.json`, `pten_placements.csv`, `atlas_grid20.npz` |
| 5 | `validate_placement.py` | `placement_validation.csv`, adds `placement_validation` to `results.json` |
| 6 | `model_stages.py` | `map_stages.json` (the map embeds it) |
| 7 | `report_pdf.py` | `Sexton_WT_model_report.pdf` |

Then rebuild the map with `..\code\heatmap.py` (anaconda python) and copy
`Sexton Data\heatmap\sexton_coverage_map.html` next to this folder.

- `common.py`: the atlas labels (Seahorse laminar atlas, 16 classes), signal
  preparation, the 32 markers per contact, the HMM.
- `pten_ctl_cohort.json`: the 23 PTEN-project control recordings (m6 excluded).
- The PTEN H3 is read contact 1 (top) to 64, 20 um apart; scans come from
  `_Jarvis/app/GUI_logs/.cache/strata/<gid>`.
