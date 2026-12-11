# The report's words. Read by make_report2.py; {placeholders} are filled from
# out/step2_results.json. CSS braces are doubled.
TEXT = """<!doctype html>
<html><head><meta charset="utf-8"><title>Prospector v2: new inputs</title>
<style>
@page {{ size: letter; margin: 0.7in 0.75in; }}
body {{ font-family: "Segoe UI", Arial, sans-serif; color: #1f1f1e; background: #fff;
       font-size: 10.5pt; line-height: 1.45; }}
h1 {{ font-size: 18pt; margin: 0 0 2px; }}
.sub {{ color: #5f5e58; margin: 0 0 18px; }}
h2 {{ font-size: 12.5pt; margin: 20px 0 6px; border-bottom: 1px solid #e4e3de; padding-bottom: 3px; }}
p {{ margin: 6px 0; }}
ul {{ margin: 6px 0; padding-left: 20px; }}
li {{ margin: 3px 0; }}
table {{ border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 9.5pt; }}
th, td {{ text-align: right; padding: 4px 6px; border-bottom: 1px solid #e4e3de; }}
th:first-child, td:first-child {{ text-align: left; width: 26%; }}
td {{ white-space: nowrap; }}
th.grp {{ text-align: center; border-bottom: 1px solid #c9c8c2; }}
th {{ color: #5f5e58; font-weight: 600; vertical-align: bottom; }}
.box {{ background: #f4f3ef; padding: 8px 12px; border-radius: 6px; margin: 10px 0; }}
.cap {{ color: #5f5e58; font-size: 9pt; margin-top: 2px; }}
img {{ width: 100%; }}
.keep {{ break-inside: avoid; }}
</style></head><body>

<h1>Prospector v2, step 2: do entropy and other new measurements help?</h1>
<p class="sub">Exploratory analysis, December 2026. Scripts and raw results are in this folder.
Step 1 (which training data to use) is in the report beside this one.</p>

<div class="box">
<b>In short</b>
<ul>
<li>We added 64 new measurements per event to Prospector's inputs: entropy
measures, phase-amplitude coupling (PAC) and band power, as used in recent
seizure-onset-zone work.</li>
<li><b>They do not improve Prospector.</b> With or without them, the model scores
the same (AUC 0.885 to 0.888) and confirms the same share of spikes at the strictest
setting (13 to 14%). Repeating the same model three times moves these numbers by as
much.</li>
<li><b>The measurements are not useless.</b> On their own they separate spikes from
garbage fairly well (AUC 0.79), and some single entropy measures do better on KCNT1
than on PTEN. But what they capture is already in today's inputs.</li>
<li>Recommendation: <b>do not add them to the shipped Prospector</b>; they would
make every run slower for no gain. Keep them available as a possible input to
a different model type in step 3 and the ensemble in step 4.</li>
</ul>
</div>

<h2>Background</h2>
<p><b>Prospector</b> is the AI helper in Jarvis's Panning tool. It pre-sorts
candidate events into <b>Spike</b> (very sure), "likely spike" and "likely garbage",
so a person has fewer to check. A Spike call may go unchecked, so the goal is to
let almost no garbage through, even if only a fraction of real spikes get confirmed.</p>
<p>Today, Prospector describes each event with 712 numbers taken from the signal
around it: its shape, size and timing on each channel, the frequencies it contains,
and where on the probe it is biggest. Step 1 settled the training data: KCNT1 + all
PTEN. This step keeps that data and the model (gradient-boosted trees) fixed and
asks only whether new kinds of measurements help.</p>

<h2>The new measurements</h2>
<p>Every new measurement is taken from the same signal Prospector already reads
(every other channel, 1 kHz, 60 Hz removed). The signal is split into five bands:
broadband (1 to 300 Hz), theta (4 to 12), beta (13 to 30), low gamma (30 to 55) and
high gamma (65 to 120). The windows are &plusmn;250 ms around the event, or &plusmn;1 s
where a slow rhythm needs more cycles.</p>
<ul>
<li><b>Entropy (48 numbers):</b> how irregular or unpredictable the signal is.
Permutation entropy per band; spectral entropy; Hjorth mobility and complexity;
sample and approximate entropy per band; Higuchi fractal dimension; and how much
the event's permutation entropy differs from the &plusmn;1 s around it.</li>
<li><b>Phase-amplitude coupling (8 numbers):</b> how strongly the size of
gamma waves follows the phase of theta over &plusmn;1 s (Tort's modulation
index), for low and high gamma.</li>
<li><b>Band power (8 numbers):</b> each band's share of the total power
in the event window.</li>
</ul>
<p>Most measures are taken on every channel and summarized four ways: the median,
highest and lowest over channels, and the value on the channel where the event is
biggest. Reading them for all 35,289 training events took about 53 minutes on 6 processor
cores. The measurement was missing for almost no events.</p>
<p>Not tried here: wPLI (phase synchrony between channels) from the same poster. It
can be added if wanted.</p>

<h2>How it was tested</h2>
<p>Exactly as in step 1. Each of the 10 locked KCNT1 sessions was held out in turn,
and the model was trained on the other nine plus all PTEN. Its confidence bar was
set from garbage in those nine sessions that the model had not been trained on.
The strictest bar (<b>zero-garbage</b>) sits above all of that garbage; the
<b>99% bar</b> (today's setting) sits above 99% of it. <b>AUC</b> is a single score
of how well spikes rank above garbage, regardless of the bar: 1.0 is perfect and 0.5
is chance.</p>
<p>The model has some randomness. To see how much a result moves on its own,
today's inputs and the best new set (today's + entropy) were each trained two more
times with different random seeds.</p>

<h2>Results</h2>
<table class="keep">
<tr><th></th><th></th><th class=grp colspan=2>AUC</th>
<th class=grp colspan=2>Zero-garbage bar</th><th class=grp colspan=2>99% bar</th></tr>
<tr><th>Inputs</th><th>Numbers per event</th><th>all events</th>
<th>median session</th><th>spikes confirmed</th><th>garbage let through</th>
<th>spikes confirmed</th><th>garbage let through</th></tr>
{main}
</table>
<p class="cap">All 10 KCNT1 sessions together (6,659 spikes, 4,240 garbage), each
scored by a model that never saw it. First run (seed 0) of each.</p>

<div class="keep">
<img src="{fig1}">
<p class="cap"><b>Figure 1.</b> Each set of inputs, first run (filled) and the two
repeat runs (hollow) where they were made. Note the narrow scales: the whole AUC
axis spans 0.012. The new-only set (AUC 0.79, 0.2%) is off these scales.</p>
</div>

<table class="keep" style="width:80%">
<tr><th>Inputs, three runs</th><th>AUC</th><th>Zero-garbage bar:<br>spikes confirmed</th>
<th>99% bar:<br>garbage let through</th></tr>
{seeds}
</table>
<p class="cap">The range across three runs that differ only in the random seed.</p>

<p><b>What stands out:</b></p>
<ul>
<li><b>No set of new measurements beats today's inputs by more than the
run-to-run spread.</b> Today's inputs alone range over 0.885 to 0.887 AUC and 12 to 13%
confirmed at the zero-garbage bar. Every addition lands inside or next to that range.</li>
<li><b>Session by session, nothing moves either.</b> Every session's AUC changes by
less than 0.01 with any addition. m531 s1 stays the hardest session (about 0.79).</li>
<li><b>The new measurements carry real information, but not new
information.</b> Alone, the 64 new numbers reach AUC 0.79, well above chance.
Added to the 712 existing ones, they add nothing, so the trees were already finding
the same differences through the existing inputs.</li>
</ul>

<div class="keep">
<h2>Which single measurements separate spikes from garbage?</h2>
<img src="{fig2}">
<p class="cap"><b>Figure 2.</b> The 12 new measurements that best separate KCNT1
spikes from garbage on their own, with the same measurement on PTEN. Scored over
all labeled events; no model involved.</p>
</div>
<ul>
<li>The best single measurements are irregularity measures on the event's own
channel: <b>fractal dimension</b> (0.72), <b>permutation entropy</b> and the
<b>share of high-gamma power</b>. Spikes are sharper and more irregular than most
garbage.</li>
<li>Best per family on KCNT1: entropy {best_ent}, band power {best_bp}, PAC
{best_pac}. PAC is close to chance for single events. It is usually
measured over long stretches of signal, and the 2 s around one event is short.</li>
<li>{n_kcnt1_better} of the {n_single} measurements separate better on KCNT1
than on PTEN. KCNT1 garbage may be noisier or broader-band than PTEN garbage. Worth
keeping in mind if KCNT1 is ever trained on its own.</li>
</ul>

<h2>What this means and next steps</h2>
<ul>
<li>Keep today's inputs for Prospector. Adding these measurements would slow every
run with no measurable gain.</li>
<li>The new measurements stay saved (out/feat2). A different kind of model
might use them differently than gradient-boosted trees do.</li>
<li><b>Next (step 3):</b> train several model types on KCNT1 + all PTEN with
today's inputs (for example logistic regression, random forest, a small neural
network), each tested the same way.</li>
<li>Then step 4, an ensemble that combines them, and step 5, a transformer model
that learns from the raw signal itself.</li>
</ul>
</body></html>
"""
