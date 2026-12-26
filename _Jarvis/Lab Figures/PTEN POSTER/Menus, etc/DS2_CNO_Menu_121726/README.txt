CNO menu (2026-12-17)
The final report's analysis (DS2_PTEN_vs_CTL_Final_121626) run again on the CNO recordings: the same four measures,
the same scale, baseline against CNO, for the 13 mice whose CNO recording is Locked.

DS2_CNO_Menu_121726.pdf   the 7 pages in one file
  1  what this is, the 13 mice, the mean change in each measure, and what this many mice could have caught
  2  the two blades' sinks
  3  the balance (the upper blade's share of the sink)
  4  the fast power the DS2 carries beyond what its sink predicts
  5  the dentate units the DS2 recruits
  6  all four as one distance from the baseline control pattern
  7  how it was made: the recordings, the typing, the sorts, two repairs, two recordings that are not stationary,
     the statistics, and what the next experiment would need
pages/    each page as PDF (vector) and PNG (300 dpi)
cno_facts.json    every number and every test (the refit typing; cno_facts_carry.json in the code folder's data is
                  the other typing)
cno_typing.json   what each typing did to each mouse's events
code/     everything that made it

What it found
  Nothing moves. No measure changes after CNO in any group, and no group's change differs from the controls'. The
  control mice, which have no DREADD, move about as much between their two recordings as the PTEN mice do.
  That is not evidence of no effect: every measure's PTEN change is a third to a half of the smallest effect 7 and 6
  mice could have caught. Page 1, panel c.

What is in the way, and what to do about it
  - m1, m3 and m7 have no Locked CNO recording, so in CNO the high-knockout mice and the IED+ mice are the same four
    and the low-knockout mice are the two IED- mice. Nothing here separates a knockout effect from an IED effect.
  - A mouse's whole DS2 cloud sits somewhere else in the second recording: 18 um away on average when the probe was
    never pulled, 47 um when it was (rho +0.61, P 0.027).
  - m13's and m21's recordings are not stationary within themselves; m26's baseline is not either.
  - Two of m2's and m28's recordings are very short (7.6 minutes; 156 DSs).
  The cheapest gain in the next round is not more mice but less wander between the two recordings: the same day, the
  probe left in place, and neither session a few minutes long.

Rebuild (from Tool development/ICA/DS Signatures/code):
  python cn1_spikes.py fetch     # the VACC sorts into %LOCALAPPDATA%/Jarvis/ks_cache
  python cn1_spikes.py           # drift, recruitment, units
  python cn1c_stationary.py      # does each recording hold still
  python cn2_types.py            # the refit; python cn3_carry.py for the carried model
  python cn4_measures.py
  python cn5_facts.py refit      # and: python cn5_facts.py carry
  python cn6_pages.py            # then: <miniconda python> cn6_pages.py merge
