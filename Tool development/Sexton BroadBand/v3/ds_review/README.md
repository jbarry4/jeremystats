# DS review (2026-12-18 night)

The user asked for a DS separation figure for every valid recording Sexton uses. They also asked for one standalone,
emailed HTML page where they can go through the recordings, say whether Sexton's probe placement is right (quick
feedback) and move the probe on the atlas (precise feedback). The probe in the atlas must be as long as the CSD depth
profile, and a separate tab must hold the latest report on the original KCNT1 mice. The user's feedback goes into
Sexton v4 and the battery analyses that follow.

## What is in it

116 recordings:
- the 80 recordings of Miss check v2 (60 PTEN on the DS sheet, 20 KCNT1, including the seven that started it);
- every other lab shard Sexton holds (`v3/lab_shards.txt`), which adds 36 KCNT1 WT sessions.

Each recording has:
- the DS separation figure: `E:\Sexton Data\v3\ds_review\sep\<key>\sep.png`, plus the numbers in `sep.json` and
  `sep.npz`;
- Sexton's placement: `E:\Sexton Data\v3\ds_review\place\<key>.json`, with the most likely line, the 50% and 90% ranges
  and the 300 most likely lines.

## Pipeline

On the PC:

- `code/make_list.py` builds `data/list.json` from the Miss check list and the shard specs (`data/shard_meta.raw`).
- `code/readings.py` collects Sexton's layer reading for every recording and writes `data/list_full.json` and
  `data/loc/`. Where the readings come from:

  | Recordings | Reading |
  |---|---|
  | 80 | Lab-S-4fold localizations, the Localizer, 12-17 |
  | 7 | The lab track's own out-of-fold Lab-S reading (`store/lab/probs_A.pkl`) |
  | 8 | Public L-plain-5fold localizations, 12-15 |
  | 21 | None |

  The 21 without a reading are KCNT1 WT sessions that the store keeps for no-label pretraining only. `data.Unit`
  refuses to score them, and **the guard was left in place**. `code/loc_shards.py` stops at that guard. The page marks
  each of these and gives it a starting line copied from the same mouse, shifted so the DS sources line up. Whether
  the Localizer should read them is the user's decision.

On the VACC, in `Jarvis_temp/dsreview`. The 80 Miss check extracts and results are symlinked from `misscheck2`:

- `extract.sbatch` and `analyze.sbatch` run the Miss check v2 pipeline on the 36 new sessions.
- `sep.sbatch` runs `code/ds_sep.py`, which draws the figure with `code/sepfig.py`, on all 116.

Back on the PC:

- `code/place.py` runs the probe-map search (`tools/pten_map.py`) on each reading. It takes about 24 s per recording.
- `code/atlas_slices.py` writes `data/atlas.json`: the 16-class laminar atlas at 20 um, with coronal sections every
  0.1 mm from AP -1.2 to -3.6 and sagittal sections from ML 0.4 to 2.8.
- `code/build_page.py` fills `code/page_template.html` and writes `DS_review_<date>.html`.
- `code/page_shots.py` checks the page in headless Edge over DevTools. Run it from PowerShell. It takes screenshots and
  catches script errors.

## DS1 / DS2 (first pass)

The signature comes from Tool development/ICA/DS Signatures (m26, m61): a DS1's sinks sit outward of the main DS sink
on both blades at once.

How each DS is classed:
- Each DS's sink position on each blade is the centroid of the sink's upper half, in um from the source.
- That position is divided by the recording's median.
- DS1 is at least 1.3x on both blades. DS2 averages under 1.15x. Anything in between is DS3, which is kept apart.
- The lab's rule applies: 4 or fewer DS1s means DS2 only.
- A recording with only one blade is not split.

Against the curated controls:
- It agrees on m26 and m61 (DS1s present), on m21, m2 and m22 (DS2 only), and on m28 (has DS1s).
- It misses m60's DS1s, which only the event-wise ICA found.

Tried and dropped: an event-wise ICA seed with a 2-group mixture, and a mixture seeded at 1.6x the median. Both broke
m26.

## Feedback format

The page saves to the browser's localStorage under the key `dsreview:dsreview-2026-12-18`. "Save a copy with my
feedback" writes the feedback into the `<script id="saved">` block of a downloaded copy of the page. The JSON is:

```
{build, saved_at,
 by: {key: {placement: right|wrong|unsure, probe: {ap, ml, top, tap, tml} | null, ds_call: agree|disagree|unsure,
            ds_split: right|wrong|unsure, note, reviewed, t}},
 seven: {key: {verdict: Hit|Miss|unsure, note, t}},
 general: {report, send}}
```

`probe` is the user's line, in mm from bregma. `top` is the depth of contact 1, `tap` and `tml` are the AP and ML tilts
in degrees, and the line is the true length (stretch 1).

For Sexton v4:
- Placements on recordings marked `trainable` (our WT, baseline days) may become labels, leave-mice-out.
- Mutant and CNO-day recordings only score v4.

## Sending the page

Jarvis Mailer has no attachments. On 12-18 it answered `ok, sent 1` and quietly dropped the 4.6 MB page. So the page
goes on GitHub (commit only the HTML; the repo is public) and the email carries the link:

    python -I code/send_review.py DS_review_2026-12-18.html <address> --link <github blob url> [--dry]

GitHub does not preview a file this big: the reader clicks "Download raw file" and opens the download.
