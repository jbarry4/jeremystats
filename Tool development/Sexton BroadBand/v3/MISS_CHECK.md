# Hit or Miss for dentate-spike work: can the Localizer tell? (2026-12-17)

## What was asked

The user asked whether the Sexton Localizer can tell a "Miss" from a usable recording, using the lab DS sheet
("PTEN/KCNT1 Dentate Spike Data", tabs "PTEN Recording Sessions_Hits" and "_Misses") as truth on PTEN WT, mutant
and CNO recordings, and then to classify seven KCNT1 recordings from the age-bin view (48 weeks and older): WT 894 s1
and 461 s2, Het 460 s1, 812 s5 and 475 s1, Hom 827 (session not numbered) and 486 s5.

What the sheet means by a Miss, in its own notes: the DS analysis failed on the recording. "No DSs detected in the
whole recording", "Not enough DSs for meaningful CSDs", "only the top blade", "no bottom blade sink", "the highest
number of DSs appears to be listed above the HIL". It is a judgment about the dentate spikes, so the check reads the
dentate spikes.

## Rules followed

- Mutants and CNO days are scored only, with the user's go-ahead of 12-17 (constitution 2.6; v3/STATUS.md). Nothing
  here trains, tunes or selects a Sexton model. The model used, Lab-S-4fold, was frozen beforehand (hashes in STATUS);
  a curated mouse is read only by the fold model that never saw it, CNO days included.
- The rule was set on the 12 PTEN WT baselines only (8 Hits, 4 Misses) and its code hashed (sha256 1ce907b2d1f8685d
  when frozen; the frozen copy `miss_check/code/misscheck_frozen_121726.py` keeps that hash, and the test was run with
  it) before any CNO day, PTEN KO, DKO or KCNT1 reading was opened. The batch ran with `--quiet` and had already
  computed 12 test readings by then; none was looked at until the hash was written in STATUS.md. Those are the test.
  `engine/misscheck.py` has since gained a post hoc option (`screen=True`); with it off it gives the frozen file's
  verdict and reason on all 81 localizations.
- m6 is left out (the user's rule: an injected WT whose injection missed).
- Four sheet recordings were missing from EXCLUDED_MUTANTS.csv and were added: m2 s8 (CNO day), m60 s4 (CNO day,
  folder m60s7jul10), m10 s4 (KO) and m5 s2 (KO, folder M5s2bnov16). For m5 s2 and m60 s4 the folder the sheet's own
  Channel Data tab names was read (on netfiles), not the local copy of another folder of the same session.

## The check (`Sexton Localizer/engine/misscheck.py`)

From the Localizer's own dentate-spike reading (v3/sexton/dsblades.py: brief large sources in the 5-100 Hz CSD,
160 two-second windows from 20 minutes of the recording), stricter in two ways:

1. A blade's sink must belong to the event: the DS-triggered CSD (+-80 ms) has the same rows' activity 50-80 ms away
   subtracted, so a standing stripe is not a sink.
2. A blade's sink must lie 60-500 um from the source and off the two end contacts. The CSD puts a negative side lobe
   beside any peaked potential, so the contacts next to the source say nothing about a blade.

Everything else is the reading's own test: a sink at least 25% as deep as the source is tall, two blades when each
sink is at least 35% as deep as the other. Hit = a sink on both sides passes; Miss = no reading, or one side only.
One choice was made on the 12 baselines: the reach went from 300 to 500 um after m22 (its blades' sinks are 480 um
apart).

"Hit, borderline" marks a Hit whose weaker sink is under half the source; it was in the frozen code as a display
level, so it is also scored below as a second reading (borderline counted as Miss).

## PTEN: does it hold up? (frozen check, the Localizer's own reading)

60 of the sheet's 62 PTEN sessions (m6 left out). Agreement with the sheet; "Hits kept" = sheet Hits the check calls
Hit, "Misses caught" = sheet Misses the check calls Miss.

| Group | n | Frozen check | Borderline counted as Miss |
|---|---|---|---|
| WT baselines (development: the rule was set here) | 12 | 12 / 12 | 12 / 12 |
| WT CNO days | 11 | 10 / 11 (Hits kept 8/8, Misses caught 2/3) | 11 / 11 |
| PTEN KO baselines | 13 | 7 / 13 (Hits kept 5/9, Misses caught 2/4) | 8 / 13 |
| PTEN KO CNO days | 13 | 9 / 13 (Hits kept 4/6, Misses caught 5/7) | 9 / 13 |
| PTEN DKO baselines | 6 | 6 / 6 (Hits kept 4/4, Misses caught 2/2) | 6 / 6 |
| PTEN DKO CNO days | 5 | 4 / 5 (Hits kept 4/4, Misses caught 0/1) | 4 / 5 |
| **All 48 test sessions** | 48 | **36 / 48 (75%): Hits kept 25/31, Misses caught 11/17** | 38 / 48: Hits kept 24/31, Misses caught 14/17 |

- **WT holds up** (CNO days 10 of 11; 11 of 11 with borderline as Miss), and so does the **DKO** (10 of 11).
  **PTEN KO is where it fails**: 16 of 26, and 10 of the 12 test errors are KO.
- By kind of Miss (the sheet's notes): "no DSs / not enough DSs" caught 5 of 6 on the test; "DSs of the wrong shape
  or place" (only the top blade, sinks in the wrong layer, off center, theta-like) caught 4 of 8.
- Readings named before the test, for comparison: the reading's own "two blades" flag 35 / 48; "the lab model's call
  has a granule layer" 30 / 48. **The stricter check adds little over the reading's own flag on the test (36 vs 35 of
  48)**; on the Localizer's sample that flag is already discriminating (in the lab track's store samples it said
  "both" on every recording).
- A second sample of each recording (the Sexton store's own windows, same frozen rule): 30 / 44; where both samples
  give the same verdict, 27 of 35 match the sheet. Verdicts near the threshold change with the minutes read: on the
  store sample the WT Misses m23 s5, m24 s4 (a borderline Hit on the Localizer's sample) and m46 s7 all read as Hit.

Where it fails (`miss_check/PTEN_KO.png`, red titles). Six sheet Hits are called Miss and six sheet Misses Hit:

1. **The reading's source at the probe's end** (4 of the 6 Hits called Miss). In m34 s5, m34 s8, m5 s7 and m7 s2 the
   source was taken at contacts 59-61, where only the last contact or two can show a sink below it, so the check
   found a sink above it only. m34 s5 and s8 show two-blade DSs higher up (sinks near contacts 32-35 and 54-55); in
   m7 s2 a larger source at contact 51 has sinks at 47 and 55 that pass the rule. Fixable: look for the source away
   from the end contacts.
2. **Lopsided blades in PTEN KO.** m13 s2 has a strong lower sink and a weak upper one (the sheet's note: "bottom
   blade is too strong"); the lab kept it, the check reads one blade. m3 s2 reads top blade only. The lab's note on
   m5 s7 asks whether half-DSs are "a symptom of PTEN KO"; a two-blade rule built on WT anatomy cannot follow that.
3. **Striped contacts.** A contact whose gain differs from its neighbors turns every large event into a fixed
   source-sink stripe in the CSD. Stripes made the false Hits of m11 s10 (a stripe at contacts 22-25) and m7 s6, and
   KCNT1 461 s2 below. Fixable: mark those contacts bad, or require a sink or source to span more than one contact.
4. **Sheet Misses with a two-blade average.** m10 s4 (the lab found no DSs; the reading kept 19 events whose average
   has two blades) and m3 s7 (a two-blade average at the bottom of the probe: source at contact 57, sinks at 50 and
   61; the sheet: "No DSs detected where we claim the HIL to be"), and m48 s6 and m24 s4 (borderline Hits).
5. **Artifacts that are not DSs** (steps on many contacts at once) can make the average (KCNT1 894 s1 below).

## KCNT1

- All 11 sessions the lab has Locked read as **Hit** (WT 1619, 526, 531; Het 1609, 1606, 576, 530; Hom 1603 s2,
  306, 1604 s2, 310 s2), on the Localizer's sample and on the store's. 520 s3, Panned but not Locked, was not read.
  These are usable recordings only: the KCNT1 sheet marks no Misses, so this shows the check keeps good KCNT1
  recordings, not that it catches bad ones.
- **521 s1**, where the sheet notes "Bottom blade does not seem to have been captured", reads as **Miss: top blade
  only** (the store's sample reads Hit, from events near the top of the probe).
- 591 s2 ("weird") reads as Hit.

### The seven recordings in the picture (48 weeks and older)

Each was read three ways: the frozen check on the Localizer's reading, a blind reader (one agent shown only coded
pages and eight labeled calibration pages from the PTEN baselines and KCNT1 1619), and Sextant's placement where the
lab has one. Figure: `miss_check/KCNT1_seven.png` (one page each in `KCNT1_seven.pdf`).

| Recording | Check | Blind reader | Sextant | Verdict |
|---|---|---|---|---|
| WT 894 s1 (50 wk) | Hit on the Localizer's sample (mean event; Miss with the median event), Hit on the store's sample, Hit again with Sextant's bad contacts (41, 49, 60, 62) marked | Miss (0.75) | through both blades | **Uncertain: look at it by eye.** The automated readings mostly say Hit, but their patterns do not sit where Sextant puts the dentate: the "source" is in the molecular layer (contact 40) or, with the bad contacts marked, the lacunosum (contact 36, upper sink at contact 16 in CA1's pyramidal layer). The mean is dominated by a step on most contacts at time 0. s2 shows no DSs (store sample). |
| WT 461 s2 (54 wk) | Hit (a false Hit) | Miss (0.7) | subiculum, grazing the outer molecular layer | **Miss.** 14 events and the "source" is a striped contact; the store samples of all three sessions show only borderline DS-like events in the upper half of the probe. |
| Het 460 s1 (56 wk) | Hit | Hit (0.85) | none | **Hit.** A clean two-blade DS, but the dentate sits at the bottom of the probe (lower sink at contact 62). In s2, s3 and s5 the DS source sits about 180 um higher (contact 57 to 48) and the lower sink 100-140 um higher (contact 62 to 55-57). |
| Het 812 s5 (63 wk) | Miss (top blade only) | Miss (0.7) | none | **Miss (borderline).** 10-12 events with slow-wave contamination; on the Localizer's sample the dentate is near the tip, while the store's sample reads Hit, borderline, with the source at contact 36. s7 of the same day shows 78 DS-shaped events (store sample): worth a look. |
| Het 475 s1 (82 wk) | Hit | Hit (0.8) | none | **Hit.** A clean two-blade DS (sinks at contacts 29 and 48); few events (15-27 in about 5.5 minutes). |
| Hom 827, no session number (51 wk) | Miss | Miss (0.9) | posterior: subiculum, molecular layer only | **Miss.** No DS: the events are a step on the top contacts. The Localizer's own call says subiculum. |
| Hom 486 s5 (58 wk) | Miss | Miss (0.9) | the probe stops in the upper molecular layer | **Miss.** No DS (slow waves and one bad contact). The Localizer's call: subiculum, then the upper molecular layer. Of 486's seven other sessions read (store samples), four read Miss and three are weak (two borderline, one with 7 events). |

## In the Localizer

- Every new localization carries the check under the dentate-spike reading: "For dentate-spike work: Hit / Hit,
  borderline / Miss" with the reason (`engine/jobs.py`, `web/app.js`). Saved ones get it with
  `python add_misscheck.py`.
- `localize_batch.py --list` reads a list with names and bad contacts; `--allow-listed-mutants --goahead "..."` reads
  listed mutants for scoring only, for that run, and records the go-ahead in each localization.
- The 81 Miss-check localizations are in the library (names start with "MissCheck"; the KO, DKO, CNO and KCNT1 Het
  and Hom ones carry the go-ahead in their guard note).

## Limits

- The test is 48 sessions from 29 mice, and sessions of one mouse are not independent: in 18 of the 28 mice with two
  or more sessions, base and CNO were recorded the same day; in m1, m2, m3, m5, m7, m8, m10, m13, m53 and m59 (s11)
  the later session came 1-5 days after. The DS reading itself was tuned on 7 PTEN controls' baselines (12-16);
  their CNO days are in the test.
- The sheet's Hit/Miss is a judgment about the DS analysis, not only about placement: it also reflects DS1/DS2
  separation, the KO phenotype and the number of DSs over the whole recording (the Localizer reads about 5.5 minutes:
  160 two-second windows from 20 minutes).
- A post hoc variant (the median event instead of the mean, to resist artifacts) does no better on the test
  (34 / 48); it is in the code (`check(..., screen=True)`) but not used.

## Next steps (not done)

1. Fix failure modes 1 and 3 (source away from the end contacts; stripe-proof sinks) and test the result on
   recordings the rule has not seen, e.g. the KCNT1 sessions as the lab curates them.
2. Let the Miss check read more of the recording (all 20 minutes) so borderline verdicts stop changing with the
   sample.
3. For PTEN KO, a one-blade rule (a clean top-blade DS = usable) would follow the lab's practice there; it should be
   set by the lab, not fitted to these mice.

## Files

`Sexton Localizer/engine/misscheck.py` (the check; `screen=True` is the post hoc variant), `engine/jobs.py`,
`web/app.js`, `localize_batch.py`, `add_misscheck.py`; `v3/miss_check/` (figures, results.json, results.md, the frozen
copy of the check, the scripts used).

## Second pass (2026-12-18, after the user's comments)

Deck: `miss_check/Miss_check_v2_for_feedback.pptx` (two slides per recording: the new render; Sexton's cross-section
with the comment and what was found). Code: `miss_check/v2/code`; data: `miss_check/v2/data`; figures on
`E:\Sexton Data\v3\misscheck_v2` and `E:\Sexton Data\v3\maps\misscheck_v2`; raw extracts on the VACC
(`Jarvis_temp/misscheck2`).

What the comments pointed at, and what it was:

- **Smooth streaks ("SBC").** Mostly slow potentials under the events: the 12-17 contact sheets averaged the raw signal.
  Each event minus its own baseline (its rows 50-80 ms away) removes them. The 12-17 check already subtracted the
  baseline from its profile, so few verdicts came from streaks.
- **Bad contacts beyond the lab list.** 104 contacts in 35 of 79 recordings, by comparing each contact with its two
  neighbours (they should resemble it more than each other; its gain within 6% of the line between them). On the 2026
  KCNT1 probe CSC43 reads 5-13% low in 9 of 12 sessions, which draws a thin false sink inside the DS source (591, 1606,
  1609). PTEN probe: CSC25 low in m22 (on the lab list for m24).
- **Artifact events.** Steps, clipping past the +-3 mV input range, bursts on every contact: dropped before averaging.
- **The wrong source.** The 12-17 check took its source from the Localizer reading's single best row, often the
  probe's end (m34 s5/s8, m5 s7, m7 s2). Now every row is tried; candidates must pass shape tests (a brief event, events
  agreeing with their average, cells firing within 160 um of the source, not at a CA1 pyramidal call) and the place
  with sinks on both sides wins among those holding a quarter of the largest place's events.
- **PTEN KO's dominant blade** is the phenotype (the user), so mutant mice need both blades present, not balanced.

The rule: 30 clean DSs over the whole recording; sinks on both sides of the source 60-500 um away, each at least a
quarter of the source; WT also needs the weaker sink at 35% of the stronger (as on 12-17).

| Group | 12-17 check | Now | Hits kept | Misses caught |
|---|---|---|---|---|
| WT baseline | 12/12 (development) | 12/12 | 8/8 | 4/4 |
| WT CNO day | 10/11 | 10/11 | 8/8 | 2/3 |
| PTEN KO baseline | 7/13 | 12/13 | 9/9 | 3/4 |
| PTEN KO CNO day | 9/13 | 12/13 | 6/6 | 6/7 |
| DKO baseline | 6/6 | 6/6 | 4/4 | 2/2 |
| DKO CNO day | 4/5 | 3/4 (m53 s7 still reading) | 3/3 | 0/1 |
| **All PTEN** | **48/60** | **55/59** | **38/38** | **17/21** |

Re-choosing the thresholds by leave-one-mouse-out: 53/59. This is not a clean test: the new steps were built while
looking at these recordings and the comments. Disagreements left: m24 s4 (the user thinks it looks fine; Hit), m10 s4
(sheet: no DSs; 52 clean events in 11 min, possibly interictal spikes), m3 s7 (dentate at the probe's bottom), m48 s6
(DKO, bottom blade dominant).

KCNT1: all 11 Locked read Hit; 521 s1 Miss (top blade only). The seven: Hit 460 s1, 475 s1, 461 s2, 812 s5; Miss 827,
486 s5; 894 s1 Uncertain (the rule says Hit, but the source sits beside the CA1 pyramidal layer the cells mark, and the
events appear only in the last third of the recording).

Why the layer call has no hilus: the lab model learned from Sextant's placements, where the hilus is 35 of 1,536
contacts (10 of 24 recordings; most probes cross the dentate's crest). DSs and cells often show two granule layers
200-250 um apart (m60 s4, m34 s5, m21 s2), so a hilus the model does not call.

Not done: the Localizer's chip still runs the 12-17 check (v2 needs the whole recording and the multiunit band);
m53 s7; a test on recordings the rule has never seen; DSs and cells setting the hilus in the call; a DS-vs-IED split
for KO events.

### Third round (2026-12-18 evening, the user's notes on the second-pass deck)

- **"Sexton shows a clear hit" (m46 s1, m23 s5).** The map and the check answer two questions: placement (the layer
  model alone) and DS signal (the DSs themselves). m46 s1: the model draws the probe through both blades, but the DSs
  show only the upper sink and the cells fire at one place; m23 s5: right place, noisy recording. Every map now draws
  the recording's own DS sinks, source and cell firing on the probe line (`tools/loc_map.py --ds`, maps in
  `E:\Sexton Data\v3\maps\misscheck_v2b`), every map slide shows both answers as chips, and the Localizer's atlas view
  draws the DS sinks and source beside its line.
- **m28 s2, "is the part I cropped an artifact?"** Yes. Rebuilt from its own 185 events (times kept in the 12-17
  localization), the cropped box (contacts 2-11, -28 to +80 ms) is filled by two contacts not on the lab list (found by
  this pass; they drift after many events) and two clipped events; with those out it falls by about 90%
  (`miss_check/v2/code/crop_check.py`).
- **m53 s7 was the wrong file.** The sheet's Channel Data path (2025-03-06_13-17-00 in the m53s7mar4-2025 folder) is
  6.8 hours of amplifier noise with about 10 s of signal; the same folder holds 2025-03-04_17-03-31 (30 min, right after
  s6), which is s7: 552 clean DSs, both blades, Hit. With it, 56 of 60 PTEN sessions agree (Hits 39/39, Misses 17/21;
  leave-one-mouse-out 54/60). The analysis now also crops any file to the part that holds a brain signal (no other
  recording has a dead stretch).
- **Deck:** `miss_check/Miss_check_v3_for_feedback.pptx` (177 slides: the notes first, then before/after and map slides
  per recording, plus a slide taking m28 s2's crop apart). The first two decks, which hold the user's comments, are
  untouched; the deck builders are `miss_check/v2/code/deckprep_v3.py` and `build_v3.js`.
