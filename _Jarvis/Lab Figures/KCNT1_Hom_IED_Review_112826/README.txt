KCNT1 Hom IED review (2026-11-28)

ROUND 2 (what the page shows now): m1603, m306 and m1604 to the user's round-1 standard (a clean, sharp spike clearly bigger
than the mouse's ordinary DS; single, double or triple; DS-shaped or not); m310 left out. 520 candidates from every event of
each recording: every solo spike (1.1 times the mouse's median Lock event or more, half-width 12 ms or less, twice anything
else within 1 s), every very large event (15 SD or more and twice the median), and the 100 largest of the rest, narrowed by
size against the median and by how clear of its surroundings it stands. The user's round-1 calls are carried to the same
events (49 of them). Round 1 (four mice, spike-and-wave calls, the user's 79 calls) is kept in round1/. Code: build2.py and
ied_cands3.py.

ROUND 1 (below; kept in round1/)
IED candidates from every KCNT1 Hom recording with Lock done (m1603 s2, m306 s1, m1604 s2, m310 s2), each with my call, for
you to pass or fail. Separate from Jarvis: nothing here reads or writes Jarvis's records.

To review: double-click start_review.bat (or run "python server.py" here), and the page opens at http://127.0.0.1:8765.
Your calls save to decisions.json in this folder as you go (the previous save is kept as decisions.prev.json); "Export
CSV" downloads every candidate with my call and yours. Keys: J / K next and previous, P pass, F fail, U unsure, Z enlarge.

Where the candidates come from (two sources, labeled on every card)
  Lock      every event of the recording's Lock set (Incisor and Doppler detections, merged in Confluence)
  scan      an independent scan of the whole recording: peaks of the 10-150 Hz signal on the DS band's loudest contact above
            6 robust SD, 300 ms apart, more than 50 ms from any Lock event (events neither detector found)
All 64 contacts were read once, whole recording, 1-300 Hz at 2 kHz (Jarvis's own CSC reader, read-only copies on the VACC's
scratch), bad contacts filled from their neighbours (59 dead; 43 for its gain fault).

What each event is measured on
  reach        the share of the shank's contacts the spike reaches at its peak (+-2 ms): at least 30% of the largest
               deflection and 4 times that contact's own baseline noise
  after-wave   the slow wave after the spike on the measured contact (+50 to +250 ms against -300 to -150 ms), in units of
               the spike, positive when opposite to it: the "wave" of spike and wave
  amplitude, fast power, half-width   as close to Root Canal's as this reader allows (10-150 Hz amplitude within 16.5 ms;
               240-420 Hz power over 75 ms in dB over the recording's median; half-width at half height)
  IED score    against the mouse's own Lock events: z(reach) + z(after-wave) + z(log amplitude) + 0.5 z(fast power); only
               events of 6 SD or more compete for the top places

Each image: a, CSD down the shank (sinks blue) -100 to +100 ms with the LFP over it, orange line the measured contact;
b, the measured contact -300 to +300 ms with its 240-420 Hz power under it (purple); c, 3 s of context.

My call (shown on every card with its reason; the "What I would do" section of the page says how I would use this)
  IED       spike and wave: the spike reaches far along the shank AND a slow wave follows it, opposite in sign
  unsure    one of the two
  not IED   a dentate spike, however large: local to the dentate, no slow after-wave
  Set first by a rule against each mouse's ordinary DS, then checked by eye on contact sheets; the cards say where my eye
  overruled the rule.

Code: _Jarvis/Lab Figures/KCNT1_DS_10Mice_112826/code/ied/ (make_hom_json.py, ied_cands2.py and its sbatch on the VACC,
render.py, shape numbers, build.py, my_overrides.json, my_notes.json).

THE BANDS (2026-11-28, evening): bands.html ("Pick the bands" on the review page) shows each of the ten recordings' average
CSD over every event and the whole shank, with the band the KCNT1 room's DS1 / DS2 algorithms work in (room 953d3a5a81a7 v3 /
v4; data in bands_data.json, made by code/ied/make_bands_data.py). Drag, click or nudge a band; tick "This one is set" per
recording. Your bands save to bands.json (the server's /api/bands; the last save is kept as bands.prev.json). They will be
used for both sets in the VACC rerun (the KCNT1 IED border, then the battery and the ML battery).

BORDERS AND THE WT CHECK (2026-11-28): borders.html compares the Halo 5% grace set under the old (PTEN) and the new (KCNT1,
from the user's 87 round-3 passes) IED border (code: borders.py). wt_check.html looks at the 11 WT events the new border puts
in the IED class: one whole-shank saturation artifact, listed twice in the Lock set, and 9 real, very large DS (code:
make_wt_json.py, wt_check.py and its sbatch on the VACC, hom_clip.py, shape_extra.py, wt_analyze.py, wt_render.py, wt_page.py).

ROUND 3 (what the page shows now): 90 single spikes with a thin CSD sink (the deepest sink lasts 10 ms or less at half
depth): m1603 6, m306 36, m1604 48, from round 2's IEDs and the user's round-2 passes, minus anything failed. Every card starts
as Pass; the user fails anything odd. Round 2 (with the double / triple spikes and wide sinks) is kept in round2/.

DS1/DS2 SEPARATION CHECK (sep.html, added 2026-11-28)
Per recording: the 11-28 classification page (contact 43 raw) beside the new one (KCNT1 IED border, your band, contact 43 filled
from 41/42/44/45). Mark each looks right / wrong / unsure, with a note. Saves to sep.json (previous kept as sep.prev.json).

POSTER STORIES (stories.html, added 2026-11-29)
Twenty candidate stories from the round 2 reports, each set against the KCNT1 poster. Keep ten with the buttons; notes
save to stories_pick.json (previous kept as stories_pick.prev.json). stories.json and img/stories/ come from
KCNT1_DS_10Mice_IED_112826/code/menus/kstories.py.

POSTER STORIES, ROUND 3 (stories.html, 2026-11-29)
Three stories from round 3 (PTEN borders, the 87 hand-sorted IEDs out of the pool), each with a poster-style figure, the
numbers, how sure, where it goes on the poster and a caption to paste. Figures: img/stories/r3_fig*.png (also as PDF in
KCNT1_DS_10Mice_IED_112826/story/). "Use it" and notes save to stories_pick.json.
