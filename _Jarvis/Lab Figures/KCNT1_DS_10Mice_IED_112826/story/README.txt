KCNT1 dentate spikes, round 3: the poster stories (2026-11-29)

Round 3 = PTEN's borders (WT BTs about 1%, as PTEN), the 87 hand-sorted Hom IEDs left out of the pool, contacts 42 and 43
rebuilt from 40/41/44/45, the hand-drawn depth bands, PTEN's tight layers. Each figure is drawn in the poster's own style
(v11 style.py and cells.py, Aptos), PNG at 300 dpi and PDF.

fig_oml_r3     Story 1 (recommended): the dentate spike's sink spills into the outer molecular layer in KCNT1 mice.
               Share of DS whose sink reaches v 1.4: WT 32% and 40%; Het 61-91%; Hom 82-96%. Gene dose rho +0.75, P 0.027;
               both WT below every mutant, P 0.028 (exact, every relabeling of the nine mice). Same on Strict and variant B.
fig_gamma_r3   Story 2: after each DS, 30-60 Hz gamma rises about 9% in WT and fails with gene dose (rho -0.77, P 0.019);
               13 of 14 depths and windows the same way, family P 0.020.
fig_ladder_r3  Story 3: events outside the WT DS envelope rise with gene dose (rho +0.77, P 0.019); with the hand-sorted IEDs
               as the border (variant B, 45 IEDs chosen by WT alone) Hom > Het >= WT at every border size.

Captions, numbers and caveats: the review site's stories.html (KCNT1_Hom_IED_Review_112826).
Code: code/story/ (fig_oml.py, fig_gamma.py, fig_ladder.py; ev_spill.py runs on the VACC; spill_stats.py, perm.py).

THE STORY MENU (2026-11-29, later the same day): KCNT1_DS_Story_Menu_112926.pdf
Drawn as the PTEN DS story menu was (a claim for a title, panels that say what they show, a text column with the claim,
how to read it, what it shows, why it matters, caveats, to replicate), with mouse-level brackets and spike-level tests on
every story (stars: all spikes pooled; in brackets: a mixed model with the mouse as a random effect).
  menu/01_menu                  the three stories in one paragraph, the menu, the headline numbers mouse by mouse
  menu/02_story1_outer_layer    the DS sink spills into the outer molecular layer (Halo, Strict, variant B; DS2 alone)
  menu/03_story2_power          THE POWER ANALYSIS: time-frequency maps around the DS, band by band, every depth; the rise
                                of 15-250 Hz activity after each DS in WT and Het is gone in Hom
  menu/04_story3_shape          PTEN's Root Canal numbers: DS half-width falls with dose on the main set (a lead); fast power
                                (PTEN's signal) does not move; BTs carry IED-like fast power as in PTEN; side by side with PTEN
  menu/05_how_sure              every story on four event sets, and a statistical power analysis for the next batch
data/   the small inputs (made on the VACC: ev_spill.py, ev_tf.py + tf_reduce.py, ev_around.py; the battery's around.pkl)
code/story/kstory_menu.py builds the pages and the PDF; kstory_site.py puts them on the review site (stories.html).

THE TIGHT-BORDER MENU (2026-11-29, evening): KCNT1_DS_Story_Menu_Tight_112926.pdf   (menu_tight/, code/story/kstory_tight.py)
The user's rules: contacts 42 and 43 always rebuilt (Root Canal's reads too); no IED ever taken out of the pool. Every event read
once on the VACC (kcnt1_n10/b4; code/b4/), four IED borders applied to all of them (Direct PTEN, Curated from all 87, Tight from
the 30 most WT-distant, Optimized search); the Tight border's DS are the main set, the other three the checks (page 5). Spike level
(mixed model, mouse as a random effect) is the main test. Data: story/data/b4/ (borders4.json, csd_all, evar_all, depth_all,
tf_tight). The round 3 menu above stays as it was.
