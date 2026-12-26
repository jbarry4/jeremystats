# The report's words. Read by make_report3.py; {placeholders} are filled from
# the results files. CSS braces are doubled.
TEXT = """<!doctype html>
<html><head><meta charset="utf-8"><title>Prospector v2: models, ensembles, transformers</title>
<style>
@page {{ size: letter; margin: 0.7in 0.75in; }}
body {{ font-family: "Segoe UI", Arial, sans-serif; color: #1f1f1e; background: #fff;
       font-size: 10pt; line-height: 1.4; }}
h1 {{ font-size: 18pt; margin: 0 0 2px; }}
.sub {{ color: #5f5e58; margin: 0 0 18px; }}
h2 {{ font-size: 12.5pt; margin: 20px 0 6px; border-bottom: 1px solid #e4e3de; padding-bottom: 3px; }}
p {{ margin: 6px 0; }}
ul {{ margin: 6px 0; padding-left: 20px; }}
li {{ margin: 3px 0; }}
table {{ border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 9pt; }}
th, td {{ text-align: right; padding: 3px 5px; border-bottom: 1px solid #e4e3de; }}
td {{ white-space: nowrap; }}
th:first-child, td:first-child {{ text-align: left; white-space: normal; width: 36%; }}
th {{ color: #5f5e58; font-weight: 600; vertical-align: bottom; }}
th.grp {{ text-align: center; border-bottom: 1px solid #c9c8c2; }}
.box {{ background: #f4f3ef; padding: 8px 12px; border-radius: 6px; margin: 10px 0; }}
.cap {{ color: #5f5e58; font-size: 9pt; margin-top: 2px; }}
img {{ width: 100%; }}
.keep {{ break-inside: avoid; }}
</style></head><body>

<h1>Prospector v2, steps 3&ndash;5: other models, combinations and transformers</h1>
<p class="sub">Exploratory analysis, December 2026. Scripts and raw results are in this folder.
Steps 1 and 2 are in the reports beside this one.</p>

<div class="box">
<b>In short</b>
<ul>
<li>We tested 8 kinds of model, 13 ways of combining them and 8 transformer-based
models, all on the same 10 KCNT1 sessions, each scored by models that never saw it.</li>
<li><b>Nothing ranks spikes above garbage clearly better than today's Prospector</b>
(AUC 0.886). The best models are within 0.005 of it, which is run-to-run noise.</li>
<li><b>At the strictest setting, some models confirm far more spikes.</b> Today's
model confirms {h_lo}&ndash;{h_hi} of spikes with no garbage let through. A random
forest confirms {f_lo}&ndash;{f_hi}, but lets 1 or 2 of 4,240 garbage events through.</li>
<li><b>Transformers are weaker on their own</b> (AUC 0.80&ndash;0.85), even with
&plusmn;5 s of signal and the rest of the recording to compare with, run on the VACC's
GPUs. <b>But they make good partners:</b> averaging the tree models with a transformer
gave the highest AUC of anything (0.891) and confirmed 26% of spikes at the strictest
setting, with 2 garbage events through.</li>
<li>Choosing what to ship is step 6. The options and their costs are at the end.</li>
</ul>
</div>

<h2>Background and how everything was tested</h2>
<p><b>Prospector</b> is the AI helper in Jarvis's Panning tool. It pre-sorts candidate
events into <b>Spike</b> (very sure), "likely spike" and "likely garbage". A Spike call
may go unchecked, so the goal is to let almost no garbage through, even if only some
spikes are confirmed. Today it is one set of gradient-boosted trees reading 712
measurements per event.</p>
<p>Every model here was trained on KCNT1 + all PTEN (step 1's choice) and tested the
same way. Each of the 10 locked KCNT1 sessions (6,659 spikes, 4,240 garbage) was held
out in turn. The confidence bar for a Spike call was set from garbage in the other
KCNT1 sessions that the model had not been trained on:</p>
<ul>
<li><b>Zero-garbage bar:</b> above all of that garbage.</li>
<li><b>99% bar:</b> above 99% of it (today's setting).</li>
<li><b>AUC:</b> how well spikes rank above garbage regardless of the bar; 1.0 is
perfect, 0.5 chance. "Median session" is the AUC within a single session.</li>
<li><b>Not pre-called:</b> AUC on only the events today's Prospector did not call
Spike. People curated these sessions with its calls on screen, so this column
removes some of the advantage that gives today's model.</li>
</ul>

<div class="keep">
<h2>Step 3: other kinds of model</h2>
<table>
<tr><th></th><th class=grp colspan=2>AUC</th><th class=grp colspan=2>Zero-garbage bar</th>
<th class=grp colspan=2>99% bar</th><th></th></tr>
<tr><th>Model (today's 712 inputs unless noted)</th><th>all</th><th>median session</th>
<th>spikes confirmed</th><th>garbage through</th><th>spikes confirmed</th>
<th>garbage through</th><th>AUC not pre-called</th></tr>
{t3}
</table>
</div>
<ul>
<li><b>The tree models are all close.</b> The blend of five boosted-tree sets (already an
option in Jarvis) is the best by a hair, within noise of today's model.</li>
<li><b>Random forest is the standout at the strictest bar.</b> Three runs with different
random seeds confirmed {f_lo}&ndash;{f_hi} of spikes there (today's model:
{h_lo}&ndash;{h_hi}), so this is not luck. It ranks slightly worse overall and lets 1
or 2 garbage events through.</li>
<li><b>Logistic regression and the neural network are weaker.</b> The neural network's
scores also shift from session to session, so a bar set on some sessions fails on others.</li>
</ul>

<h2>Step 5: transformers</h2>
<p>A transformer is the kind of model behind modern language models. Here it reads the
raw signal instead of Prospector's 712 measurements. The signal around an event (every
other channel, 1 kHz) is cut into 10 ms pieces, much as a language model cuts text into
words, and attention lets every piece look at every other. Most versions were first
<b>pretrained without labels</b>: some pieces were hidden and the model learned to fill
them in, on about 56,000 events from recordings that are never test sessions. Then it
was taught the spike and garbage labels.</p>
<ul>
<li><b>A, B:</b> the 480 ms around the event, with and without pretraining.</li>
<li><b>C, D:</b> pretrained transformer A's description of each event (256 numbers,
learned without labels) given to the boosted trees, with and without today's inputs.</li>
<li><b>E, F:</b> each event compared with other events of the same recording: a
transformer over 32 events at once (E), or each of today's inputs restated against the
recording's typical value (F).</li>
<li><b>G, H:</b> run on the VACC (H200 GPUs), with &plusmn;5 s of signal around every
event read straight from netfiles. G sees each event alone; H reads each event together
with up to 191 others from its recording and when they happened, without their labels.</li>
</ul>
<table class="keep">
<tr><th></th><th class=grp colspan=2>AUC</th><th class=grp colspan=2>Zero-garbage bar</th>
<th class=grp colspan=2>99% bar</th><th></th></tr>
<tr><th>Model</th><th>all</th><th>median session</th>
<th>spikes confirmed</th><th>garbage through</th><th>spikes confirmed</th>
<th>garbage through</th><th>AUC not pre-called</th></tr>
{t5}
</table>

<div class="keep">
<img src="{fig2}">
<p class="cap"><b>Figure 1.</b> AUC within each held-out session, for today's model and
three transformers.</p>
</div>
<ul>
<li><b>More signal helps the transformer, a little.</b> &plusmn;5 s (G) beats
&plusmn;0.24 s (A) in 9 of the 10 sessions, by about 0.01&ndash;0.04. It comes within 0.01
of today's model in two sessions, but is below it in every one.</li>
<li><b>Seeing the rest of the recording did not help further.</b> H beat G in 3 sessions
and lost in 7. Neither did comparing each event with its recording in E or F.</li>
<li><b>The transformers' scores drift between recordings.</b> G and H rank events well
within a session (median AUC 0.86&ndash;0.87), but pooled over sessions they drop to
0.80&ndash;0.82, and almost nothing clears the zero-garbage bar. A single bar for every
recording, as Prospector uses, needs scores that mean the same thing everywhere.</li>
<li><b>Pretraining helped</b> (A over B), and what the pretrained transformer learned
is already in today's inputs: adding its 256 numbers to the trees (C) changed nothing.</li>
<li><b>Why transformers do not win here:</b> they usually need far more data. Ours
pretrained on 8 to 40 hours of signal; published EEG transformers use thousands of hours.
Today's 712 measurements also hand the trees years of knowledge about what a spike
looks like.</li>
</ul>

<h2>Step 4: combining models</h2>
<p>Each combination turns its members' scores into one score, and its bar is set
the same way as for a single model.</p>
<table class="keep">
<tr><th></th><th class=grp colspan=2>AUC</th><th class=grp colspan=2>Zero-garbage bar</th>
<th class=grp colspan=2>99% bar</th><th></th></tr>
<tr><th>Combination</th><th>all</th><th>median session</th>
<th>spikes confirmed</th><th>garbage through</th><th>spikes confirmed</th>
<th>garbage through</th><th>AUC not pre-called</th></tr>
{t4}
</table>
<p class="cap">The 5 tree models: boosted trees, the blend, boosted trees + step-2
measurements, random forest, extremely randomized trees. Transformer letters refer to
step 5.</p>

<div class="keep">
<img src="{fig1}">
<p class="cap"><b>Figure 2.</b> Spikes confirmed at the zero-garbage bar (of 6,659), and
garbage let through (of 4,240). Hollow dots are repeat runs with different seeds,
where they were made.</p>
</div>
<ul>
<li><b>Simple averages of different tree models work best.</b> Averaging boosted trees
with a random forest confirms 23% at the strictest bar (2 garbage through); averaging all 5
tree models, 18% (1 through).</li>
<li><b>Adding the short-window transformer (A) to the trees helps most at the
strictest bar:</b> 26&ndash;27% confirmed, with 2&ndash;3 garbage through, and the best AUC
of anything (0.891). A is weaker alone but very sure about clear spikes, so it lifts them
above the garbage. The &plusmn;5 s transformers (G, H) do not add this.</li>
<li><b>Fancier combinations did worse.</b> Learning how much to trust each model
(stacking) or requiring the best 3 to agree did not beat a plain average. Including the
weak models (all 16) hurts.</li>
</ul>

<h2>Cautions</h2>
<ul>
<li><b>The zero-garbage numbers rest on very few events.</b> One garbage event more or
less moves the bar, so the share confirmed moves a few points between runs (today's
model: {h_lo}&ndash;{h_hi}; random forest: {f_lo}&ndash;{f_hi}). Differences of 10 points
or more are beyond that.</li>
<li><b>The best combination was picked after trying 13.</b> Its edge will likely be a
little smaller on new sessions.</li>
<li><b>The labels lean toward today's model.</b> On the events it did not pre-call,
every model scores lower, but the order is about the same.</li>
</ul>

<h2>Options for step 6</h2>
<p>The trade is 2 garbage events in 4,240 for roughly double the spikes confirmed: a
judgment for the people who check Prospector's calls.</p>
<ul>
<li><b>Keep today's model.</b> About 13% of spikes confirmed with no garbage let
through. No work.</li>
<li><b>Average today's model with a random forest.</b> About 23% confirmed, 2 of 4,240
garbage let through. Both models already exist in Jarvis, so this is cheap to ship and
adds a few minutes of training.</li>
<li><b>Average the tree models with the transformer.</b> About 26% confirmed, 2 garbage
let through, best AUC. It would need PyTorch and GPU code inside Jarvis plus a raw-signal
read for every event. This is the most work and the hardest to run on lab computers
without a GPU.</li>
</ul>
</body></html>
"""
