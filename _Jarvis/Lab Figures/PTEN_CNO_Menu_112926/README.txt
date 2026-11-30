Jeremy menu, CNO supplement (2026-11-29)
The PTEN study's Locked CNO recordings put through the Jeremy menu's pipeline, and two questions answered in the menu's
format (kicker, the question word for word, "Results show:", panels whose headings state the finding, text column).

PTEN_CNO_Menu_112926.pdf   the 8 pages in one file
  1  cover: every question, its one-sentence answer and page; words and marks
  2  question A: IED rates after CNO (every mouse; rate ratios; the change by IED group, by Hi/Lo knockout and against % KO;
     the IED share of each mouse's events)
  3  question A, supplement: DS and BT rates, BT + IED share, the Strict set, the IED rate through each CNO recording
  4  question B: Root Canal fast power (240-420 Hz) of the DS, baseline to CNO, by group and against % KO; BT and IED class
  5  question B at a standard synaptic current (the menu's question 1: fast power for a standard sink)
  6  question B in each blade and layer (the menu's question 4: fast-power center and gain, tight layers)
  7  every mouse, both recordings, in a table
  8  how it was made: the recordings, the duplicate rule, what is in Jarvis, the statistics
pages/     each page as PDF (vector) and PNG (300 dpi)
tables/    every number: per_mouse_events.csv, per_mouse_fast_power.csv, tests.csv, event_models.csv, duplicates.csv
data/      the numbers the pages are drawn from (JSON), the Root Canal run summaries, the frozen baseline files used
code/      everything that made it (below)

Mice (13 in every test): controls m2, m21, m22, m26, m59, m60, m61; PTEN IED- m8, m33; PTEN IED+ m13, m28, m5, m34.
  Each mouse's CNO recording against the Jeremy menu's own baseline recording of that mouse.
  m59: s10 (2025-07-07, the same day as the menu's baseline m59 s4). m59 s11 (two days later) and m6 (excluded by the lab)
  are pooled in Root Canal and in no test. DKO mice are not part of the question.
  Not Locked anywhere (Jarvis and the lab's Supabase, checked 2026-11-29): m1 s8 (Incisor DS set aligned in Braces only),
  m3 s7 (Incisor and IED sets, no pool), m7 s6 (nothing run). So in CNO, High KO = IED+ and Low KO = IED- (same mice).

What is now in Jarvis (shared records, written as this laptop, home-14fe; not committed to git)
  Lock sets       a new version tagged "dedupe" of 13 CNO Lock sets: 160 duplicate Spike stamps (two stamps of one event
                  under 10 ms apart) marked Garbage by the PTEN rule (the deepest CSD sink stays). tables/duplicates.csv
  Root Canal      pool f45b70bd604d "CTL & PTEN CNO (Optimized parameters)" (15 CNO sets, 8,242 events)
                  Halo set 4b2e6c85dec8 v3: control DS border 178daabb125c v4 (5% grace) + hand-sorted IED border
                    4e5ce690d4b1 v2 + halo reach 2 / margin 1.5
                  Strict set 95848b0363a7 v2: control DS border 4a29af93e601 v4 (10% grace) + the same IED border
                  both in Root Canal's folder "CNO"; 13 read records (subsets of the lab PC's reads) and their copies on
                  the VACC shelf
  Jarvis does not need a restart for any of this; its cloud sync carries the new files when it next runs.

What is only on the VACC (private copy of Jarvis, never synced): /gpfs2/scratch/sakhava1/pten_cno
  app/ (the copy), rec/ (the CNO recordings, staged read-only), X-ray Many folder xm-7c71f7d920, the private room
  "Dentate Spike CNO" 885022b11796 v1 (default bands; m61's CNO card carries its baseline card's hand-drawn band 23-54
  because the default cut off its lower blade), deep/, battery/ (ds_v6.pkl = the CNO Halo set), menu/ (j1/j2 numbers and
  the 2 kHz reads), data/.

Code (code/)
  c0_mice.py            the mice and their recordings (cmice.json)
  c1_dedupe_pairs.py    duplicate runs; vacc/c1_sinks.py (VACC) their CSD sinks; c1_dedupe_apply.py writes the versions
  vacc/c2_rootcanal.py  pool, Halo and Strict sets (VACC, in-process Jarvis); vacc/c2b_fix.py read records and shelf
  vacc/c3_xray.py       X-ray Many folder, reads, extraction; vacc/c4_reads.py the menu's 2 kHz reads
  vacc/c5*.sbatch       the freeze (deep round, battery data) and the menu's numbers (vacc/menu: j1, j2, tight layers)
  c6_rates.py           question A numbers; c7_fast_rc.py question B (Root Canal); c8_sink_layers.py question B (sink, layers)
  cpages.py             the pages; cfig.py the figure style (the menu's figlib); cno_lib.py tests and models
  c9_tables.py          tables/; c10_package.py the merged PDF
  Rebuild locally: python c6_rates.py; python c7_fast_rc.py; python c8_sink_layers.py; python cpages.py qa qa2 qb qb2 qb3
  every how cover; python c9_tables.py; python c10_package.py

Statistics: exploratory, as in the menu. One number per mouse and the smallest P of the standard tests, no correction; two
groups need three mice each (so the two IED- mice carry no mouse-level group test). Baseline against CNO within a group is
paired. Each mouse's own change: exact rate test (counts) or Mann-Whitney (fast power). Every event together: counts as a
Poisson model with each mouse its own baseline (overdispersion estimated, quasi-likelihood ratio tests); continuous measures
as a mixed model with each mouse's own level and own CNO change (t on mice).
