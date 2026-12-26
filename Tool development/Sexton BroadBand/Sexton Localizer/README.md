# Sexton Localizer

Where a silicon probe sits in the dorsal hippocampus, contact by contact, and why. A small local web app: drop a
recording in, get the layer of every contact, the evidence behind each call, and a saved result you can come back to.
It also localizes live, from 30 s of incoming data, and keeps refining.

## Start

Double-click **`Start Sexton Localizer.bat`**. It opens http://127.0.0.1:8771 in the browser. Close the black window
to stop it. (Or run `python server.py --open`.)

It needs Python with numpy, scipy, scikit-learn, matplotlib and torch (CPU is enough); the .bat checks and prints
the one install line if something is missing. Model bundles go in `models/` (see below).

## Localize a recording

1. **Drop the recording folder** on the drop zone, or press **Choose a folder**, or paste a path.
   - Reads: a Neuralynx folder (`CSCn.ncs`), a Lucidify snapshot (`.npz`), a flat int16 `.dat`/`.bin` (give the
     channel count, rate and scale), or a Sexton shard folder.
   - A dropped folder is found on this computer by its name and file sizes (browsers do not tell a page where a
     dropped folder lives); if it is not found within 10 s, use **Choose a folder**.
2. **Check the probe settings.** The H3 default is 64 contacts, 20 um apart, contact 1 at the top. Bad contacts are
   suggested from 10 s in the middle of the recording (flat, far louder than the rest, unlike both neighbours);
   press a chip to keep or drop it.
3. **Localize.** Full reading: 20 minutes of the recording, every fold model (about 7 minutes on the lab PC).
   Quick look: 5 minutes, one model (about 1.5 minutes).

The result is saved in `localizations/<name>/` (`localization.json`, `calls.csv`) and listed on the right.

**The lab rule is checked at the door.** Recordings on `v3/EXCLUDED_MUTANTS.csv` as mutant or manipulated are
refused until the model is frozen and the lab says so (`allow_listed_mutants` in `localizer.json`). Our WT
recordings are localized and never trained on.

## Reading a result

- **The sentence** at the top: where the probe starts and ends, where the CA1 pyramidal layer, the fissure and the
  granule layer are (um from the top contact, and the contact number).
- **The figure**, all columns on one depth axis (hover any contact for its numbers):
  - the layer call (in anatomical order, or each contact on its own);
  - the probability of every layer at every contact;
  - whether the fold models agree;
  - the **theta CSD** (theta-cycle average, LFP drawn over it) and the **sharp-wave CSD**: sinks blue, sources red;
  - depth curves: theta power (walking), ripple power (still), multiunit (or 200-400 Hz when there is no spike band),
    slow and mid gamma, theta phase;
  - the physiology markers the model's anchors use.
  The call's borders are drawn across the evidence, so you can see whether a border sits where the signals change.
- **Why here:** for each layer, the model's confidence and every physiological marker of it (ripple peak, sharp-wave
  sink and reversal, theta peak, gamma maxima, dentate spike reversal), with where the marker says the layer is,
  where the call puts it, and whether they agree within the literature spread.
- **Dentate spikes** (12-16): dentate spikes read from the recording itself (`v3/sexton/dsblades.py`, the lab's
  curated DS1/DS2 work automated). Brief large sources in the CSD, their average CSD down the probe, and its sinks:
  a sink above and one below the source is what a probe through the dentate and out the lower blade shows. The
  panel shows the DS-triggered CSD with the sinks marked, the reading, a tentative DS1/DS2 split (not tested against
  the curated split yet), and the call again with the reading as a prior. The figure's **With dentate spikes**
  button draws that call. With the public models it cut the hilus called where there is none from 214 contacts to 22
  on our 24 curated WT. **Not yet a one-blade/two-blade test:** it said "both" on every curated recording it read,
  including 10 that Sextant stops above the lower blade; and on a model trained on our lab it does not help
  (`v3/LAB_TRACK.md`).
- **Hit or Miss for dentate-spike work** (12-17, `engine/misscheck.py`): under the dentate-spike reading, a chip says
  whether the recording shows dentate spikes with a sink on both blades, the way the lab's DS work needs them (Hit),
  or not (Miss: no reading, or one side only), with the reason. It is stricter than the reading: a blade's sink must
  be part of the event (the same contacts 50-80 ms away are subtracted) and lie 60-500 um from the source, away from
  the probe's end contacts. "Hit, borderline" means the weaker sink is under half the source. Set on the 12 PTEN WT
  baselines and frozen before it was tested; against the lab DS sheet it agrees on 36 of the 48 other PTEN sessions
  (WT CNO days 10 of 11, DKO 10 of 11, PTEN KO 16 of 26), and all 11 KCNT1 sessions the lab has Locked read as
  Hit. The reading's own two-blade flag scores 35 of 48, so most of this is the reading itself. Where it fails: the
  reading taking its source at the probe's last contacts (then no sink below can show), PTEN KO recordings whose
  blades are lopsided (the lab kept them; the check calls one blade), WT Misses near the threshold that change with
  the minutes read, and averages made by artifacts or a noisy contact. Mark bad contacts first, and check a
  surprising verdict against the panel's CSD. Details: `v3/MISS_CHECK.md`. Older localizations get it with
  `python add_misscheck.py`.
- **Where in the brain:** the call matched to the mouse atlas along vertical tracks around the lab's craniotomy
  (AP -2.2, ML 1.4 mm), like a car matching its sensors to a map: the best track, how deep the top contact sits below
  the brain surface, and a 90% range. Drawn (12-18) as one clean line for the most likely probe with a blue haze for
  every other track and depth that also fits, as the PTEN probability maps draw it; older saved matches are redone the
  first time they are opened. For the full map (coronal and sagittal, 50% and 90% outlines) of any saved localization:
  `python -I ../v3/tools/loc_map.py <list.json> <out_dir>`.
- **Hit or Miss, second pass (12-18):** the chip above still runs the 12-17 check. The second pass (whole recordings,
  more bad contacts found, artifact events dropped, every row tried for the source, a dominant blade allowed in mutant
  mice) runs on the VACC: `v3/miss_check/v2/code`, results in `v3/MISS_CHECK.md` (55 of 59 PTEN sessions agree with
  the sheet, not yet a clean test).
- **Review:** say it looks right or move a border, with a note. Saved beside the result with the time.
- **Read again with this model:** the same built recording with another model bundle (no raw reading again).

## Live (stream mode)

- **Replay a recording:** any CSC folder (or a Sexton shard) plays as if it were arriving: play, pause, 1x to 8x or
  as fast as possible, seek. The Lucidify replay excerpt and our recordings work the same way. On the lab PC a 64-channel
  30 kHz replay keeps up with about 1-2x real time while the localizer reads it (the filtering of each window and the
  model share the processor); the rig streams at 1x, so live use is not limited by this.
- **Rig:** the Lucidify bridge on the rig PC (Cheetah's NetCom stream). Address and token come from Lucidify Beta's
  own `lucidify.json`; nothing new runs on the rig.
- The first localization comes at 30 s of data. Every 2 s window is read by the fast model; the summary markers are
  recomputed on everything received at 30 s and every 60 s after; the four borders that matter are tracked with a
  Kalman filter, so their estimate and their steadiness show as evidence arrives.
- Behind the fast reading, the first size-L model of the default bundle reads the newest 12 windows every 60 s of data
  (about 15 s on the lab PC when nothing else runs); its borders show as open diamonds on the plot and under each
  border card. Two speeds, as a car's planner runs behind its perception.
- **Probe held still / Probe moving:** held fuses every window; moving weights recent windows (30 s time constant).
  Type the manipulator reading and press **Mark depth**: the move shifts the tracked borders (and posts a Cheetah
  event when on the rig).
- **Dentate spikes, live:** every window is also read for dentate spikes as it arrives; under the plot, the reading
  (sinks on one side of the source or both) and the borders again with the spikes as a prior. On a replay of PTEN WT
  m2 (a dentate spike every 25 s or so; Sextant takes it through both blades) the two-sided reading came at 82 s, and
  the granule layer moved from 800-980 um (the model alone) to 670-710 um (Sextant: 640 um).
- **Save this localization** puts the live result in the library, with the session's full history beside it.

## Models

`models/<bundle>/manifest.json` plus one folder per model. Bundles are made on the VACC with
`v3/tools/export_bundle.py` and copied here. The current ones are development fold models (each trained on four
fifths of the non-test mice), not the final model:

| Bundle | What | Speed on the lab PC |
|---|---|---|
| L-plain-5fold | size L (154M), five fold models, averaged | about 1.1 s per 2 s window per model |
| L-anchors-5fold | size L with the reduced physiological anchors | same |
| S-plain-fast, S-anchors-fast | size S (5M), one model: the live default | about 0.1 s per window |
| Lab-S-4fold | size S trained on our 24 curated WT only (12-16), four leave-mice-out fold models; for H3 recordings | about 0.1 s per window per model |

A lab bundle reads any recording of one of its 24 curated mice (any session, however it is opened: the raw folder, a
copy, a re-read from its shard, a replay, live) only with the fold model that never saw that mouse, and says so on the
page; any other recording is read by all four. The mouse is found through the lab list (EXCLUDED_MUTANTS.csv): a shard
is judged as the recording it was built from.

## Batch

`python localize_batch.py --pten-wt --kcnt1-wt` localizes our WT recordings in a row with the same pipeline (they
appear in the library); `--paths list.txt` for any list of folders, `--list list.json` for a list with names and bad
contacts. Recordings the lab list marks as mutant or manipulated are read only with `--allow-listed-mutants --goahead
"<who said so, when, for what>"`: for that run only (localizer.json is not changed), for scoring with frozen models,
and every such localization keeps the go-ahead (constitution 2.6). `--quiet` prints progress without the calls.

## Taking it to another computer

Run `python make_standalone.py` (copies the Sexton code and the atlas files into `vendor/`), then copy the whole
folder with its `models/`. See `INTEGRATION.md` for the rig and for the later merge into Jarvis.
