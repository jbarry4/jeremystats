# PTEN poster v10 (2026-11-30)

`PTEN_poster_v10.pptx`, with its PDF and preview PNG, is built from `PTEN_poster_v9_Rain_comments.pptx`, which holds Rain's and Jeremy's comments and Rain's speaker notes. That file is unchanged.

The other inputs are the 11-30 meeting (`PTEN NOTES 3.txt`) and the user's answers.

The readout Rain asked for is `PTEN_v10_figure_readout.pdf`:

- **Part 1:** the choices for v11.
  - Figure 6H, three ways to show DS per minute.
  - Spike level against mouse level for Figure 6 A, B and L: the branching diagram and every P value.
  - Figure 6L, paired dots against violins.
- **Part 2:** every graph added or changed since v7, one per page.
  - The four versions sit in fixed slots, with a poster schematic for each.
  - A gray veil marks a graph that did not change.
  - Each page gives what the graph shows, its numbers, what changed and when, and what the legend should say.
- **Last page:** each comment and note on v9, what v10 did about it, and the legend points to update.

## What changed in v10

| Comment or note | v10 |
|---|---|
| Rain: keep IED−/IED+, not Lo/Hi | Kept everywhere. |
| Rain: do not update the legends | All legends are as in v9. The readout lists where they are now out of date. |
| Rain: Upper/Lower → Supra/Infra | Done in Figure 6 F, G, J and K, labels only. Numbered layers (GCL1 etc.) are kept, as the user chose. |
| Jeremy, Figure 1B | Mossy fibers now leave the granule cells. CA1 and CA3 pyramidal cells are drawn. Schaffer collaterals reach CA1 SR, and ECIII reaches CA1 SLM. The inputs are labelled LECII and MECII. The PTEN KO granule cells are drawn as whole cells, bigger, with more dendrites, 7 of 9 in the lower blade. |
| Jeremy, Figure 4A | A border round each CSD. No background, since that would change every color bar. |
| Jeremy, Figure 5E | The title now says "Visible goal (cued), phase 8 only; first 10 directed runs". |
| Jeremy, Figure 6A–B | Brackets are per animal again, the user's choice. Dots never overlap (swarm). The spike-level results are in the readout. |
| Jeremy, Figure 6H | DS per minute is drawn on its own right-hand axis. The readout shows the other two ways. |
| Jeremy, Figure 6J | Both MML current panels share one y scale, 0–4. |
| Jeremy, Figure 6L | Violins of every DS, with per-animal brackets. The spike-level P values are in the readout. |
| Shahriar, headers | Header 2.8 in, section bands 0.78 in, heading text 38 pt, as on KCNT1 Finalizing v5. The freed height went to Figure 1B, the Methods figures (back to full size), Theta D–E, the Behavior spacing and Figure 6L. |

The comments are removed from v10. Rain's speaker notes are kept, with a short v10 list added under them.

## Code

The code is in `code/v10/`.

- **Build:** run `build_v10.py RAIN_V9.pptx OUT.pptx`, then `report_v10.py`.
- **Figures:**
  - `fig_intro10.py`
  - `fig_ds10.py`
  - `fig_ds.py` and `fig_dsx.py` (renames, H, J)
  - `fig_theta.py` (borders)
  - `fig_behavior2.py` (E)
  - `report_figs.py` (the H variants)
  - `export_cno_events.py` (every DS's fast power at baseline and after CNO)
