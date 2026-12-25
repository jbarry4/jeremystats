# Graphical abstract: hippocampal and M2 IEDs in KCNT1 gain-of-function mice

`KCNT1_M2_Graphical_Abstract.pptx` is one 16:9 slide, and every part of it can be edited in PowerPoint. `.png` (4000 px wide) and `.pdf` are exports of the same slide, for submission forms.

## What it shows
1. **Recorded together.** A 3D mouse brain (Allen CCFv3, through Seahorse's stage as forked in `../_DS2 TALK`) with M2 (MOs) and the entorhinal cortex outlined from the atlas labels. It has two laminar probes: one at the lab's hippocampal site (CCF AP 7200, ML 7100 µm) and one in M2 (about AP +1.7, ML 0.7 mm from bregma, which is illustrative).
2. **Wired through the entorhinal cortex.** The seizure film's loop map, with M2 standing in for the neocortex.
   - Rose marks the way out, for "hippocampus first, Δt > 0": CA1 → subiculum → deep EC → M2.
   - Ember marks the way in, for "M2 first, Δt < 0": M2 → upper EC → perforant path → dentate.
3. **Aligned to every curated hippocampal IED.** Schematic traces with a fixed window, Δt = t(M2) − t(hippocampus), and the four measures from the abstract.
4. **Three possible answers.** Schematic latency distributions for hippocampus leads, M2 leads, and mixed or variable. **These are not data.**

The colour rule: M2 is ember (#ffad5a) and the hippocampus is rose (#ff7b8a). Whatever a region starts takes that region's colour. The node bars use the KCNT1 poster's plate.

## Rebuilding
- `code/render_brain.py` renders the brain once on the GPU (Playwright Chromium) and writes `assets/brain3d.png` (transparent) and `assets/brain3d.json` (where M2, the hippocampus, the EC and the probes land on the picture).
  - `--try` makes a contact sheet of camera angles.
  - `--cfg '{"dir":[..],"dist":..}'` changes the camera.
- `code/build_ga.py` builds the slide with python-pptx. Each shape has a name that says what it is.
  - The build warns when a text box may be too small for its text.
- `code/export_safe.ps1 -Deck X.pptx -Png X.png -Width 4000 -Pdf X.pdf` exports through PowerPoint. It closes only its own copy of the deck.

Fonts: Segoe UI and Segoe UI Semibold, which ship with Windows. On a Mac, PowerPoint substitutes a similar font, so check the line breaks there.
