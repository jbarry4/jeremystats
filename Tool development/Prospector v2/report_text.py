# The report's words. Read by make_report.py; {placeholders} are filled from
# out/step1_results.json. CSS braces are doubled.
TEXT = """<!doctype html>
<html><head><meta charset="utf-8"><title>Prospector v2: training sets</title>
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
th:first-child, td:first-child {{ text-align: left; width: 27%; }}
th {{ color: #5f5e58; font-weight: 600; vertical-align: bottom; }}
.sw {{ display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 6px; }}
.box {{ background: #f4f3ef; padding: 8px 12px; border-radius: 6px; margin: 10px 0; }}
.cap {{ color: #5f5e58; font-size: 9pt; margin-top: 2px; }}
img {{ width: 100%; }}
.keep {{ break-inside: avoid; }}
</style></head><body>

<h1>Prospector v2, step 1: which training data works best for KCNT1?</h1>
<p class="sub">Exploratory analysis, December 2026. Scripts and raw results are in this folder.</p>

<div class="box">
<b>In short</b>
<ul>
<li>We trained Prospector's model on five different sets of data and tested every
version on KCNT1 sessions it had never seen.</li>
<li><b>All the sets that include PTEN spikes perform about the same.</b> On a
threshold-free score (AUC) they sit within 0.01 of each other (0.886 to 0.901), which
is within run-to-run noise.</li>
<li><b>Adding KCNT1 to PTEN helps most at the strictest setting.</b> When no garbage
at all is allowed through, it confirms 13 to 15% of spikes, against 9% for PTEN
alone.</li>
<li><b>KCNT1 on its own is not enough yet</b> (5% at the strictest setting). <b>Using
only PTEN's garbage is the worst choice</b>: it lets the most garbage through.</li>
<li>Recommendation: carry <b>KCNT1 + all PTEN</b> into the next steps (new inputs,
more model types).</li>
</ul>
</div>

<h2>Background</h2>
<p><b>Prospector</b> is the AI helper in Jarvis's Panning tool. Panning shows a
person every candidate event in a recording, and the person labels each one a
<i>spike</i> or <i>garbage</i>. Prospector pre-sorts these events. It calls an event
<b>Spike</b> only when it is very sure. Everything else it marks "likely spike" or
"likely garbage" for a person to decide. Because a Spike call may go unchecked,
the goal is to let almost no garbage through, even if that means confirming only a
fraction of the real spikes.</p>
<p>Today's Prospector was trained only on <b>PTEN</b> mice: {p_events} events from
{F[pten_recordings]} recordings ({p_spike} spikes, {p_garbage} garbage). Since then,
<b>10 KCNT1 sessions</b> have been fully curated and locked: {k_events} events
({k_spike} spikes, {k_garbage} garbage). The question is how best to use them.</p>
<p>Left out:</p>
<ul>
<li>KCNT1 m310, because it had seizures during the recording.</li>
<li>m520 s3 and m588 s1, because they are not finished.</li>
</ul>

<h2>What we tested</h2>
<p>Five training sets, all with the same model (gradient-boosted trees, as today) and
the same {F[n_features]} measurements per event:</p>
<ul>
<li><b>PTEN only</b>: today's training data.</li>
<li><b>KCNT1 only</b>: the other 9 KCNT1 sessions.</li>
<li><b>KCNT1 + all PTEN.</b></li>
<li><b>KCNT1 + PTEN garbage only</b>: the idea that garbage looks alike in both
lines while spikes may not.</li>
<li><b>KCNT1 + all PTEN at half weight</b>: each KCNT1 event counts twice as much
as a PTEN one.</li>
</ul>
<p><b>How each was scored.</b> Each KCNT1 session was held out in turn, and the
model was trained without it. The model's confidence bar was also set without it,
from how the model scored garbage in the <i>other</i> KCNT1 sessions (garbage it had
not been trained on), so no session ever helped grade itself. Two strictness levels are shown:</p>
<ul>
<li><b>Zero-garbage bar:</b> the bar sits above every garbage event the model had
seen.</li>
<li><b>99% bar:</b> the bar sits above 99% of them. This is the setting Prospector
uses today.</li>
</ul>
<p><b>AUC</b> is a single score of how well the model ranks spikes above garbage,
regardless of the bar: 1.0 is perfect and 0.5 is chance.</p>

<h2>Results</h2>
<table class="keep">
<tr><th>Training set</th><th>AUC, all events</th><th>AUC, median session</th>
<th>Zero-garbage bar: spikes confirmed</th><th>garbage let through</th>
<th>99% bar: spikes confirmed</th><th>garbage let through</th>
<th>99% bar: median session</th></tr>
{main}
</table>
<p class="cap">All 10 KCNT1 sessions together, each scored by a model that never saw
it. Spikes confirmed = share of the {k_spike} real spikes that Prospector would call
Spike. Garbage let through = garbage events it would call Spike (out of {k_garbage}).</p>

<div class="keep">
<img src="{fig}">
<p class="cap"><b>Figure 1.</b> Share of each session's spikes confirmed at the 99%
bar, by training set. A small number beside a dot is the count of garbage events let
through in that session; no number means none.</p>
</div>

<p><b>What stands out:</b></p>
<ul>
<li><b>The sets with PTEN spikes are close.</b> PTEN only, KCNT1 + PTEN and the
half-weight version differ by less than run-to-run noise on AUC. At the 99% bar, PTEN
only confirms a few more spikes (54% vs 49%) but also lets more garbage through (45
vs 35 to 37). That is the same trade-off, not a better model.</li>
<li><b>At the strictest bar, adding KCNT1 helps.</b> The two sets that combine KCNT1
and PTEN confirm 13 to 15% of spikes with at most one garbage event. PTEN only
confirms 9%.</li>
<li><b>Dropping PTEN's spikes hurts.</b> KCNT1 + PTEN garbage only has the lowest AUC
(0.81). At the 99% bar it lets 62 garbage events through, 39 of them in m576 alone.
Extra garbage with no matching spikes teaches the model the wrong lesson.</li>
<li><b>KCNT1 alone is promising but thin.</b> It ranks well within a session (median
AUC 0.90), but with only 9 training sessions its strictest bar ends up very high and
confirms few spikes.</li>
<li><b>m531 s1 is hard for every version</b> (AUC 0.65 to 0.79; at most 12% confirmed).
It is worth a look by a person: its events may differ from the rest, for example
because of recording quality.</li>
</ul>

<h2>A caution about the labels</h2>
<p>The KCNT1 sessions were curated with today's Prospector already running, so
people saw its calls while labeling. It made {shown} Spike calls in these sessions,
and people later changed only {shown_g} of them to garbage. {left_ai} of the final
labels are still Prospector's own call, unchanged by a person. These labels may lean
toward agreeing with the AI, which flatters the PTEN-only model, since it made those
calls.</p>
<p>To check, the table below repeats the test on only the events that were <i>not</i>
pre-called Spike, which people had to decide for themselves:</p>
<table class="keep">
<tr><th>Training set</th><th>Events</th><th>AUC</th><th>99% bar: spikes confirmed</th>
<th>garbage let through</th></tr>
{unprimed}
</table>
<p>The order is the same. PTEN only still ranks slightly best, and the PTEN + KCNT1
sets are close behind. These are the harder events, so every number is lower. The
caution does not change the conclusion, but it is one reason to retrain once more
KCNT1 sessions have been labeled independently.</p>

<h2>What this means and next steps</h2>
<ul>
<li>KCNT1 data is not yet a large improvement on its own, but it does not hurt
when mixed with PTEN, and it helps at the strictest bar. With more sessions
(m520 s3, m588 s1 and the six in progress) it should matter more.</li>
<li>Do not use PTEN garbage without PTEN spikes.</li>
<li><b>Next (step 2):</b> keep KCNT1 + all PTEN as the training data, then test new
measurements per event (entropy measures and others) against today's.</li>
<li>After that: several model types and an ensemble (step 3), then a
transformer model (step 4).</li>
</ul>

<h2>Appendix: the KCNT1 sessions</h2>
<table class="keep" style="width:60%">
<tr><th>Session</th><th>Spikes</th><th>Garbage</th></tr>
{data}
</table>
<p class="cap">Labels are the people's final calls in each locked pool. "Flag" and
other labels were left out. Each model was trained once; differences in AUC below about
0.01 should be read as noise.</p>
</body></html>
"""
