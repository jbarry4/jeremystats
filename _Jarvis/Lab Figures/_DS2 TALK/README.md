# DS2 talk: Farrell et al., Nature 2024, as a live deck

`DS2_Talk_Farrell2024.html` is the whole talk in one file (32 MB). It needs no internet, no install and no server. Copy it to a USB stick, double-click it, and press **F** (or F5) for full screen. It is tested in Chrome and Edge (Chromium); Firefox and Safari should work but are untested.

Carry it on a USB stick or a cloud link, not as an email attachment: 32 MB is over most mail limits (Gmail's is 25 MB).

It is the February journal club (`Lit Presentation Feb 9.pptx`) rebuilt. The paper's figures are kept as they were. What changed is how they are shown: a camera glides between panels, and a spotlight dims the rest of the figure. On top of that come live scenes built on Seahorse's 3D mouse brain, plus a few animations.

## Presenting

| Key | What it does |
|---|---|
| → · ↓ · Space · Enter · Page Down · click · clicker | next build |
| ← · ↑ · Backspace · Page Up | back |
| F or F5 (Esc leaves) | full screen |
| 12 then Enter | jump to slide 12 |
| G | all slides, by section |
| B / W | black / white screen |
| L | lite mode: the 3D scenes become still pictures (for a slow computer) |
| ? | the list of keys |

A presentation clicker sends Page Up and Page Down, so it works as is. The address bar keeps your place (`#12.3` is slide 12, build 3), so a reload comes back to the same spot.

When the file opens, the brain needed for the title loads in about 2 s. The rest of the atlas (layers, cells, sections) unpacks within about 10 s while you talk. If you jump straight into a 3D slide before it has finished, a small chip at the bottom says so, and the slide fills in once the atlas is ready.

If a computer has no WebGL 2, the 3D slides show pre-rendered pictures instead. If the 3D runs but stutters, for example a weak laptop driving a 4K projector, press **L** to switch to the same pictures. Press L again to go back to live 3D.

## What is where

```
DS2_Talk_Farrell2024.html    the talk (built; this is what you present)
assets/figs/                 the slides' pictures, from the .pptx (extract_figs.py)
assets/aac1.shb.gz           the CA1 chandelier cell, placed in the atlas (place_chandelier.py)
assets/stills/               the 3D builds as JPEGs, for lite mode (shoot.py --stills)
backup/                      the last build of every slide as a PDF and a plain .pptx, for a computer with no usable browser
assets/fonts/                Inter and JetBrains Mono (SIL OFL), embedded
code/src/                    the deck: engine, figures, stage, one file per scene, talk.js (the order)
code/build.py                bundles everything into the one HTML file
code/shoot.py                screenshots of any build, for checking; --stills makes the lite-mode pictures
code/smoke.py                clicks through every build forward and back, toggles lite mode, jumps around; reports page errors
code/make_backup.py          the backup PDF and .pptx (--last: one page per slide; without it, one per build)
```

## Rebuilding

```
cd code
python extract_figs.py "C:\Users\info\Downloads\Lit Presentation Feb 9.pptx"   # only if the slides' pictures change
python place_chandelier.py                                                       # only if the chandelier should move
python build.py                                                                   # the HTML (needs Node; npx fetches esbuild once)
python shoot.py --stills                                                          # refresh the lite-mode pictures, then build again
python shoot.py 5.3 12.1                                                          # pictures of slide 5 build 3 and slide 12 build 1
```

To change a word, a spotlight or the order of slides, edit `code/src/talk.js` (the figure slides) or the scene's own file in `code/src/scenes/`, then run `build.py` again. A figure state looks like this:

```
{ box: [x, y, w, h], view: [u0, v0, u1, v1], spots: [{ r: [u0, v0, u1, v1], c: 'ds2' }], dim: 1 }
```

`box` is in stage pixels on a 1920 × 1080 stage. `view` and `spots` are fractions of the picture, so they zoom with it.

## Sources

- The paper's figures: Farrell et al., *Nature* (2024). TORO cells: Szabo, Farrell, … Soltesz, *Neuron* (2022).
- The 3D: Seahorse (`_Jarvis/app`). The Allen Mouse Brain CCFv3 (2017 annotation), its Nissl, and real neurons: MouseLight (Winnubst 2019) and NeuroMorpho.Org.
- The chandelier cell is new here: TF35, a rat CA1 axo-axonic cell recorded and filled in vivo (Forró, Valenti, Lasztóczi & Klausberger, *Cereb Cortex* 2015; NeuroMorpho.Org, Klausberger archive). NeuroMorpho has no complete 3D mouse CA1 chandelier with an axon, so it falls back to rat, as Seahorse does for other cell types. It is placed by Seahorse's rule for slice cells: 91% of its axon lies in stratum pyramidale, and one cartridge sits 3 µm from the axon initial segment of MouseLight's CA1 cell AA0306. It can be merged into Seahorse's `cells.shb.gz` unchanged.
- The theta and sharp-wave-ripple traces on slide 2 are drawn from the textbook laminar profiles, not from a recording. The place-cell and global-spike animations are illustrations of the paper's results and say so on screen.
