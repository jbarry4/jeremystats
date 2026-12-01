# PTEN poster v9 (2026-11-29)

`PTEN_poster_v9.pptx` is built from Rain's `PTEN_poster_v8_RY_edits_with_text_.pptx`. Her edits and text are kept, and v8 itself is unchanged. A PDF and a preview PNG sit beside it.

The code is in `code/v9/`. To rebuild, run `python build_v9.py RAIN_V8.pptx OUT.pptx`. The new figures come from:

- `fig_intro9.py`
- `fig_theta9.py`
- `fig_behavior9.py`
- `fig_ds9.py`

Each script's header says where its numbers come from.

## Rain's comments on v8

| Where | Comment | v9 |
|---|---|---|
| Introduction heading | Show the mTOR pathway, hippocampal anatomy with the probe, and histology next to the probe & circuit; no need for this specific circuit image | The introduction now has a figure row and a small legend (Figure 1). **A** is the mTOR pathway. **B** is new: the dorsal hippocampus at AP −1.9 mm (Allen atlas, as on the KCNT1 poster), with CA1 and its layers, both dentate blades and CA3. The 64-contact probe goes down through CA1 and both blades. It also shows LEC and MEC input, mossy fibers to CA3, and granule cells in groups along both blades. **C** is the histology. The pasted example circuit is removed. |
| Circuit (3 comments) | No CA1 or probe in the old diagram; Jeremy's many-cells idea is useful | Figure 1B shows CA1 and the probe. It draws 56 granule cells, with knockout cells (magenta, larger somata) mosaicked among them, more of them in the lower blade. |
| Methods heading | Squish to remove empty space | The band under the text is gone. Jeremy's task diagram (A), the task (B) and the head-fixed mouse (C) sit right under the text. With the new introduction figure, Introduction and Methods together end only 0.1 in lower than Methods did in v8. |
| Picture 29 (task diagram) | Add this diagram Jeremy sent us here instead | It stays as Figure 2A. |
| Methods legend | Do not edit it; I will do so later | Its text is untouched. Only its number changed, from Figure 1 to Figure 2 (see Numbering below). |
| Behavior / Theta headings | Theta/DREADD before Behavior | Column 2 is now Theta CSD and chemogenetic silencing, then Behavior. |
| Theta C (patch clamp) | Can remove/replace | Removed (from the meeting: "we'd have to explain patch"). Its place holds the new D. |
| Theta E (Shahriar) | Explain right hand side graph | Redrawn. Left, "AUC falls by 0.20 with CNO (P 0.026)", with the AUCs 0.97 and 0.78. Right, each mouse's two points are labeled "base" and "CNO", and the dashed line is named: "the best baseline cutoff; above it at baseline all 5 IED mice and 2 of the 16 others". The title says "CNO lowers it most in the IED mice". The legend explains both sides. |
| Behavior J | "These parts of figure J got cut. Very important to keep these!" | J is whole again. The trajectories (every run of M22, M10 and M34 into the goal at phase 10, colored by speed, with reward and miss dots) and one typical run each (slowing ratios) sit above the speed curves, all in one panel. They are redrawn from the behavior menu's vector page 10, not taken from the screenshot. |
| Behavior legend | Missing graph left of K: BM-13 C; simplify title | The new K is "Hidden goal, phase 10: as many entries, fewer rewards". It plots entries against rewards for each mouse, with 1-in-3 and 1-in-6 lines. Hi mice make 43 entries against 49 (P 0.77) but earn 5.5 rewards against 15.2 (P 0.004). |
| Old K | BM-22 A: CNO has no effect for visible goals; show this is visible | Now L, titled "Goal visible: CNO has no effect" (r +0.15, P 0.51), redrawn from page 24. |
| Old L | BM-22 B: CNO has an effect for hidden goals; show this is hidden | Now M, titled "Goal hidden: goal time rises more with % KO" (r +0.56, P 0.007). |

All comments are removed from the deck, since each one is answered above.

## The meeting (PTEN NOTES 2.txt)

- **Theta section order:**
  - A: rasters.
  - B: CSD by layer.
  - C: the IED before and after CNO (was D). The waveform is unchanged.
  - D (new, bottom left): "IED rate rose after CNO, in 3 of 4 IED+ mice".
    - Each IED+ mouse's IEDs per minute from the CNO supplement (`PTEN_CNO_Menu_112926`): m5 ×8.6, m28 ×2.9 and m34 ×3.2, each P < 0.001, and m13 ×0.68.
    - The four mice together: ×2.7, P 0.06.
    - m3 has no CNO recording.
  - E: the ROC, as above.
- **Figure 6 A–B at the spike level, m7 kept in Hi KO** (the user's choice).
  - Every DS is a violin, with each mouse weighted equally. Each mouse's own value is a dot, and m7 is the diamond.
  - The brackets come from a mixed model on every spike, with each mouse as its own level (t with 13 df).
  - Results:

    | Comparison | Mixed model on every spike | v8 (one number per mouse) |
    |---|---|---|
    | Fast power for a standard sink, IED+ vs control | +3.5 dB, P 0.012 | ** |
    | Fast power for a standard sink, IED+ vs IED− | P 0.001 | |
    | Fast power for a standard sink, Hi KO vs control | P 0.25 | |
    | DS sink, IED− vs control | P 0.058 | P 0.03 |
    | DS sink, IED+ vs IED− | P 0.035 | |

    Hi KO does not differ because m7, a Hi KO mouse without IEDs, has the lowest fast power of all.
  - So breaking the data down to spikes does not rescue the Hi/Lo grouping while m7 stays in Hi. The IED grouping holds.
  - Pooling the spikes as if they were independent gives P 1e-6 to 1e-135 for every contrast. That is not used, because spikes from one mouse are not independent.
  - The right-hand % KO plots are unchanged: one dot per mouse.
- **CNO and fast power: one panel, Figure 6 L.**
  - DS fast power (Root Canal, 240–420 Hz) in each mouse at baseline and after CNO.
  - The IED+ excess over control stays: baseline P 8e-05, after CNO P 0.004. The change does not differ, P 0.78.
- **Overarching story:** in the slide notes. It covers theta as the constant signal and IEDs as the intermittent one, CNO decoupling them, behavior following theta, and IEDs not being the behavior story.

## Numbering, and small fixes

- **Figures in reading order:**
  1. Introduction
  2. Methods
  3. Biomarkers
  4. Theta
  5. Behavior
  6. Dentate spikes
- **Legends:**
  - The Behavior, Theta and Figure 6 legends were updated for their new and re-lettered panels. Rain's wording is kept wherever a panel did not change.
  - The Figure 6 legend is now 17 pt, like the others (it was 19 pt), so that it fits beside L.
  - "Fsat" is corrected to "Fast" in K.
- **Discussion:** still the placeholder. Its card is shorter, and the text fits.
- **Open:**
  - Rain's Methods legend.
  - The Discussion.
  - Whether to drop m7 from the Hi/Lo plots.
