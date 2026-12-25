"""PTEN GREATEST HITS (12-23): the words. Results, legends and methods for gh_build.py, as HTML snippets.

Every number here comes from the accepted pages the panels are cut from (IO_battery_v2, J_two_sinks, What sets up an
IED v6, IED_Firing_Before_Pooled, CA1_clean z = 4.5, IED_State_MUA, Fig_DS2_PTEN_v2 and its stats table) or from the
JSON files beside them (ki_e1_pooled.json, ki_mua_sum.json, ki_peak_decoupling.json). Vocabulary rules: DSs, BTs,
IEDs, "IEDs + BTs"; raw P values, no correction language.
"""

TITLE = "ECD lab PTEN greatest hits, Volume 1"
SUBTITLE = "How a dentate spike becomes an IED in PTEN knockout mice: figures, results and methods"
DATE = "Draft of 2026-12-23"

SUMMARY = """
<p>This report consolidates the figures the lab marked as the core of the PTEN dentate story (the deck <i>ECD lab
PTEN greatest hits album</i>) into page-sized multi-panel figures, each with a results section, a legend and the
methods behind it. The supplementary section holds the two figures the deck marks as supplemental.</p>
<p><b>The story in five steps.</b></p>
<ol>
<li><b>PTEN knockout reshapes the dentate spike.</b> Mouse by mouse, PTEN DS2s differ from control DS2s in sink size,
blade balance, fast power or unit recruitment. Taken together, every PTEN mouse sits outside the controls
(Fig. 1).</li>
<li><b>Same input, more output.</b> The entorhinal current that makes a DS2 is the same size in control and IED+ mice,
yet at the same current every IED+ mouse produces more fast (250&ndash;475 Hz) power than any control mouse.
BTs and IEDs carry larger sinks still and produce far more fast power (Fig. 2).</li>
<li><b>Within IED+ mice, the current sets the odds and the state of the dentate decides.</b> IEDs and BTs gather
where both DS2 sinks are big. Whether an IED+ mouse makes a relatively normal DS or a BT or IED also depends on
whether the current arrives at a dentate that is already active: dentate firing, by sorted units and by multi-unit
activity, is higher 0.9 to 0.3 s before IEDs + BTs than before the same mice's DSs. Before DSs, the dentate of
control mice quiets in the second before the event (Fig. 3).</li>
<li><b>The biggest DS2 sinks reach CA1.</b> 143 of 725 IED+ events put a brief sink in CA1 radiatum, and the size of
the upper-blade DS2 sink predicts it in every IED+ mouse (Fig. 4).</li>
<li><b>Predicting an IED.</b> Current plus the state of the dentate before the event reach a within-mouse AUC of 0.79
for IEDs (0.72 for IEDs + BTs). Multi-unit activity adds nothing beyond current and fast activity. The predictive
fast activity 130&ndash;30 ms before the event is not the dentate's spiking: fast power and firing go together
before every event, but they come apart inside IEDs + BTs (Fig. 5, Supplementary Fig. S2). Where that fast activity
comes from is the open question this work ends on.</li>
</ol>
"""

TERMS = """
<p><b>Terms used throughout.</b></p>
<ul>
<li><b>DS, DS2.</b> Dentate spike, and its second type. Only DS2s enter any "DS" analysis; DS1s and in-between events
(DS3s) are set aside.</li>
<li><b>IED.</b> Interictal epileptiform spike (called P-spike in Jarvis). <b>BT.</b> Borderline transient: an event
that falls between the DS and IED class borders. <b>IEDs + BTs</b> means the two classes analyzed together. Each
panel says whether IEDs and BTs are shown separately or together.</li>
<li><b>Control (WT) and PTEN mice.</b> Control mice are wild type. <b>IED+</b> mice are the five PTEN mice with IEDs
(m13, m28, m3, m5, m34; all high knockout, 19&ndash;28% of granule cells). <b>IED&minus;</b> mice are the four PTEN
mice without IEDs.</li>
<li><b>The current (input).</b> The two largest sinks of each recording's own average DS2 current source density
(CSD): the <b>upper sink</b> (upper blade) and the <b>lower sink</b> (lower blade). No anatomical layer label is
used; each recording is its own ruler.</li>
<li><b>Fast power (output).</b> Power of the event itself at 250&ndash;475 Hz (Fig. 1 uses 240&ndash;420 Hz), against
the event's own baseline.</li>
<li><b>Fast activity before the event.</b> Upper-blade 100&ndash;220 Hz power in the 130&ndash;30 ms before the event's
peak.</li>
<li><b>State.</b> How active the dentate is just before the event, as four measures fixed before they were tested:
(1) putative interneuron firing in the 2 s before, (2) the share of dentate unit spikes in bursts in the 2 s before,
(3) fast activity before the event, as above, and (4) the firing of all dentate units in the 2 s before. The
<b>state index</b> is the unweighted mean of the four, each as a z-score inside its own mouse.</li>
<li><b>Units and multi-unit activity (MUA).</b> Units are Kilosort-sorted dentate units. MUA is the count of
threshold crossings of the 300&ndash;3,000 Hz signal on every dentate contact. Both are expressed against each
recording's own session rate.</li>
</ul>
<p><b>Statistics.</b> All analyses are exploratory. P values are raw, two-sided and not corrected for multiple
comparisons. Mouse-level tests treat the mouse as the unit; event-level tests are labeled as such. With five IED+ mice,
a sign test over mice cannot go below P = 0.0625.</p>
"""

# ---------------------------------------------------------------------------------------------------------- results
R1 = """
<h2>PTEN knockout reshapes the dentate spike (Fig. 1)</h2>
<p>We compared the DS2s of 7 control mice and 9 PTEN mice: 3 low knockout (4&ndash;5% of granule cells) and 6 high
knockout (19&ndash;28%), 5 of them IED+. Each mouse's DS2s were described on four axes, all read on the recording's own
depth axis so that no layer is assigned across mice: sink size on each blade, the balance between the blades, the fast
power the DS2 carries beyond what its sink predicts, and the share of dentate units it recruits (Fig. 1a&ndash;g).</p>
<p>Each axis separates some PTEN mice from the controls, and the mice differ in which axis carries them. The
upper-blade sink is smaller in IED&minus; mice (Welch P = 0.037). Blade balance tips toward the lower blade in IED+
mice (P = 0.043) and with knockout (Spearman &rho; = &minus;0.56, P = 0.024). Fast power beyond the sink is higher in IED+ mice
(P = 0.020; exact Mann-Whitney P = 0.0025). The share of units recruited is higher in IED+ mice (P = 0.0067) and rises
with knockout (&rho; = +0.60, P = 0.015).</p>
<p>Combined over the four axes, the distance of each mouse's typical DS2 from the control pattern is larger in IED+
mice (P = 0.0052), in low-knockout mice (P = 0.0014) and in high-knockout mice (P = 0.0015), and it grows with knockout
(&rho; = +0.76, P = 0.0006). Every PTEN mouse sits outside the control spread (Fig. 1h&ndash;j). The main story for the
rest of the report: in high-knockout, IED+ mice the input is similar but the output is larger, as fast oscillations and
as units recruited.</p>
"""

R2 = """
<h2>Same input, more output in IED+ mice (Fig. 2)</h2>
<p>The 3,859 events of 7 control and 5 IED+ recordings were sorted by the size of their two DS2 sinks (Fig. 2a). The
input picture is the same across groups: two sinks with a source between them, in every column. The output is not.
At the same sink, IED+ DS2s carry ×2.8 the fast power of control DS2s (median IED+ mouse over median control mouse;
every IED+ mouse above every control mouse; exact Mann-Whitney P = 0.003, 7 against 5 mice) and recruit ×1.7 the
upper-blade unit firing (P = 0.005). Inside each IED+ mouse, at the same sink, a BT carries ×6.0 and an IED ×15.6 the
fast power of the mouse's own DS2s (5/5 mice; within-mouse permutation P = 0.0002 each). Unit firing does not follow:
at the same sink a BT or an IED fires the blade's units as much as a DS2 does (×1.0, upper blade).</p>
<p>The output band was chosen by the data (Fig. 2b, c). Above 250 Hz the DS2's own slow waveform no longer fills the
spectrum, and 250&ndash;475 Hz is where fast power follows the sink most closely within each mouse. Every group rises
across the band, in the order control DS2 &lt; IED+ DS2 &lt; BT &lt; IED.</p>
<p>Mouse by mouse, the input/output line makes the same point (Fig. 2d&ndash;f). Read at the control median sink, the
five IED+ mice produce ×4.1, ×2.8, ×3.5, ×2.5 and ×2.7 the fast power of the median control mouse at the upper blade,
against ×0.6 to ×1.4 for the controls. At the lower blade the values are ×4.5, ×2.4, ×2.8, ×2.4 and ×1.8, against
×0.7 to ×1.6 for the controls. Both blades give complete separation (exact Mann-Whitney P = 0.0025, the smallest
possible). The mice rank the same way at the two blades (r = 0.96, Fig. 2f), and the slopes do not differ by group
(lower blade P = 0.20): the IED+ lines are lifted, not steepened.</p>
<p>The inputs themselves are the same size: control and IED+ DS2s do not differ in either sink at the mouse level (upper
sink medians 7.4 and 8.4 noise units, P = 0.76; lower 7.9 and 8.6, P = 0.88). Within the IED+ mice, BTs and IEDs carry
bigger sinks than the same mice's DS2s (upper sink: DS2 8.4, BT 12.8, IED 13.2; lower sink: 8.6, 9.6, 11.7;
within-mouse permutation P = 0.00005 for each, 5/5 mice; Fig. 2g).</p>
"""

R2_MUA_NOTE = """
<p><i>Does the multi-unit count agree?</i> The same input/output analysis with firing as the output, rather than fast
power, gives a partial answer. At the control median sink the multi-unit count in the event is lifted in three of the
five IED+ mice (m13, m28, m34; ×1.9 to ×6.3; exact split P = 0.028, Mann-Whitney P = 0.15), and the sorted units in one
(P = 0.086). The fast-power gain is therefore not simply more spikes. The three mice with the lifted count are the same
three whose dentate does not quiet before DSs (next section).</p>
"""

R3 = """
<h2>Within IED+ mice, the current sets the odds and an active dentate decides (Fig. 3)</h2>
<p>From here on the question is inside the IED+ mice: why does the same circuit sometimes make a relatively normal DS
and sometimes a BT or an IED? Each event's two sinks were expressed against its own mouse's median DS2 (Fig. 3a). IEDs
gather where both sinks are big: 104 of the 151 IEDs (69%) and 109 of the 174 BTs sit in that quadrant, where 24% of
events are an IED or a BT, against 15% (upper only), 11% (lower only) and 10% (both small). The two sinks interact
(logistic regression with a constant per mouse, interaction P = 9e&minus;12): the lower sink raises the odds only when
the upper sink is big too. The current alone does not decide, though: 23% of IEDs + BTs ride a current smaller than the
mouse's own median DS (Supplementary Fig. S1).</p>
<p>What the current lands on matters. Dentate firing by sorted units rises in the second before every kind of event,
but before IEDs + BTs it runs above the same mice's DSs from 0.91 to 0.26 s before the peak (cluster permutation
P = 0.0005; Fig. 3b). The multi-unit count, which samples many more cells than the sorted units, shows the same
thing (Fig. 3c). In the 500&ndash;300 ms before the peak (E1), the pooled count is ×1.37 higher before IEDs + BTs than
before IED+ DSs on all dentate contacts (×1.34 upper blade, ×1.40 lower blade; P &lt; 0.001 each, labels shuffled
across pooled events). Within each mouse the same comparison holds in 4 of 5 mice (P = 0.034; IEDs alone 5/5,
P = 0.039). Sorted units and multi-unit activity are two ways of reading the same recordings, and they agree.</p>
<p>The control data make the point from the other side. Before control DSs the dentate quiets: the multi-unit count
falls well below the session rate in the second before the event, most on the lower blade (Fig. 3c, gray). Pooled over
events, the count at E1 before IEDs + BTs is ×1.92 that before control DSs (×2.33 on the lower blade; P &lt; 0.001), and
IED+ DSs sit between the two (×1.40 over control DSs, P &lt; 0.001). Mouse by mouse, this genotype difference comes
from three of the five IED+ mice: m13, m28 and m34 quiet far less than any control mouse, while m3 and m5 quiet like
controls (lower-blade dip, 5 against 7 mice, exact P = 0.18; one value per mouse at E1, IEDs + BTs against control
DSs, P = 0.23). The picture is consistent with dentate inputs (DSs) normally arriving on a dentate that has quieted in
the 300 ms or so before, and with the loss of that quieting in IED+ mice making a more permissive state for IEDs.</p>
"""

R4 = """
<h2>The biggest DS2 sinks carry activity into CA1 (Fig. 4)</h2>
<p>Every DS, BT and IED of the five IED+ recordings (725 events) was scored for a brief sink in CA1 proper (oriens,
pyramidale or radiatum; lacunosum-moleculare excluded, since the perforant path puts a sink there in every event).
143 events put a brief sink in CA1 (z &ge; 4.5 against CA1's own quiet-moment noise), 139 of them in radiatum (Fig. 4a).
In the typical event with CA1 activity, a radiatum sink appears at the event's own peak and is over within about 9 ms;
without it, radiatum stays flat (Fig. 4b). The radiatum sink grows with the score (Fig. 4d). 71 events whose CA1 trace
stepped rather than sank (45 of them in m28) were set aside and examined one at a time (Fig. 4e).</p>
<p>Every IED+ mouse has events with CA1 activity, at very different rates: m13 110 of 187, m34 13 of 95, m3 11 of 109,
m28 5 of 135, m5 4 of 128 (Fig. 4c). By class, 48 of 372 DSs, 47 of 160 BTs and 48 of 122 IEDs reach CA1.</p>
<p>What predicts it is the size of the DS2 current. In every mouse, events with CA1 activity have a bigger upper-blade
DS2 sink relative to that mouse's median DS (within-mouse AUC m13 0.80, m28 0.76, m3 0.70, m34 0.82, m5 0.72; sign-flip
over the five mice P = 0.062; Fig. 4f). One within-mouse SD more upper sink multiplies the odds of CA1 activity by 3.3
(95% CI 2.5&ndash;4.5, P = 8e&minus;15). With every candidate in one model (mouse fixed effects), the upper sink keeps the
most (odds ratio 3.7 per SD, P = 4e&minus;6), while the lower sink falls away (1.0, P = 0.96) and event class adds
nothing (1.0, P = 0.96; Fig. 4g). The CA1 sink is not spill-over from the dentate: it sits in radiatum, about two layers
above the upper blade's sink, with lacunosum-moleculare between them, and the CSD is local to a contact or two.</p>
<p>So within IED+ mice the input/output relation is direct: the biggest DS2 sinks are the ones that propagate to CA1,
whatever the event is called. This has implications for how pathological activity in the dentate reaches regions
outside it, chiefly CA1, and for corticohippocampal communication more generally.</p>
"""

R5 = """
<h2>Predicting IEDs: current plus state (Fig. 5)</h2>
<p>Inside each IED+ mouse, logistic models were fitted to tell IEDs (and BTs) from DSs, with cross-validation inside
each mouse (Fig. 5a, b). The current (both sinks and their interaction) gives a within-mouse AUC of 0.74 for IEDs
against DSs; adding the state of the dentate before the event (the four measures defined above) raises it to 0.79.
For IEDs + BTs the same models give 0.70 and 0.72, and for BTs alone 0.67 with or without the state. The state alone,
unfitted, reaches 0.63 for IEDs. The gain from the state is uneven across mice: m3, with only 7 IEDs, jumps from 0.65 to
0.91; m5 and m34 rise a little; m13 and m28 do not. Without m3 the current-plus-state model gives 0.76 against 0.76 for
the current alone. Trained on four mice and tested on the fifth, IEDs reach 0.73.</p>
<p>The multi-unit count at E1 does not improve prediction (Fig. 5c). On its own it gives a per-mouse AUC of 0.49 to
0.58 for IEDs + BTs (0.54 to 0.61 for IEDs alone). Added to current plus fast activity (AUC 0.722), it changes the AUC
by less than 0.001, and the sorted units at E1 do the same. The lift in dentate firing before IEDs + BTs is real on
average but too small, event by event, to call a single event. Of the state measures, the one that carries the
prediction is the upper blade's fast activity in the 130&ndash;30 ms before the event (IEDs + BTs: fast activity alone 0.63;
current alone 0.70; current plus fast 0.72).</p>
<p>That predictive fast activity is not the same thing as dentate firing. Event by event, fast power and dentate firing
go together in every window before the event, and the early lift at 500&ndash;300 ms is that coupling. At 130&ndash;30 ms,
the part of fast power not explained by the spikes separates IEDs + BTs from DSs better than fast power itself. Inside
IEDs + BTs the coupling breaks: at the event's peak, fast power and sorted-unit firing are negatively correlated across
events (r = &minus;0.53, against 0.39 within IED+ DSs; below zero in all five mice; P &lt; 0.001), and the multi-unit
count shows the same decoupling (r = 0.17 against 0.40, P &lt; 0.001; Supplementary Fig. S2). Where the predictive fast
oscillations come from is not known from the variables we have, and this is where the present work ends.</p>
"""

# ---------------------------------------------------------------------------------------------------------- legends
L1 = """
<p><b>Figure 1 | PTEN knockout reshapes the dentate spike in mouse-specific ways that together set every PTEN mouse
apart from controls.</b> Control mice (n = 7, gray) and PTEN mice (n = 9; light pink, IED&minus;, no IEDs; magenta,
IED+; diamond, m7, 24% knockout without IEDs). Low knockout (KO), 4&ndash;5% of granule cells (n = 3); high KO,
19&ndash;28% (n = 6). DS2s only, 69&ndash;688 per mouse, typed by their sinks and by dentate unit firing; DS1s and
in-between events are excluded. Depth is read on each recording's own axis (0, the upper blade's mean DS sink; 1, the
lower blade's), so no layer is assigned across mice. In every trio of tests the panels run: by IED status, by
knockout group, and against % knockout with a Theil&ndash;Sen fit over all 16 mice (controls at 0) and Spearman's
&rho;. <b>a</b>, Each mouse's average DS2 CSD at the DS2 peak, by group, on one scale (control average sink = &minus;1).
<b>b</b>, Peak DS2 sink on the upper blade (top) and the lower blade (bottom); each dot is one mouse's average DS2,
with 1 the controls' average deepest DS2 sink. <b>c</b>, Balance: each DS2's upper-blade share of its own sink,
upper / (upper + lower), averaged per mouse (0.5, even). Both sinks are measured from the same probe at the same
moment, so where the electrode sat cancels. <b>d</b>, Input&ndash;output compass: the 240&ndash;420 Hz fast power of each
mouse's typical DS2 against its sink size, both relative to controls; dashed line, how fast power follows sink size
within control mice; dashed ellipse, where a new control mouse would fall with P = 0.05; pink region, more fast power
than that mouse's sink predicts. <b>e</b>, Fast power beyond what the sink predicts. <b>f</b>, The same compass for the
share of the dentate's Kilosort units each DS2 recruits. <b>g</b>, Units recruited; a unit counts as recruited when
its mean spike count in the DS2 window is at least twice the count its session-average rate predicts. <b>h</b>,
Combined distance of each mouse's typical DS2 from the control pattern over balance, size, fast power and units, each
axis in units of the controls' s.d. and each control measured against the other six. <b>i</b>, That distance split
by axis for every PTEN mouse (dashed, &plusmn;2 s.d.). <b>j</b>, The same distance for every mouse, each petal colored
by the axis that carries it; dashed ring, P = 0.05 for one mouse against a new control drawn from the controls'
spread. Bars in b, c, e, g and h are group means. Group comparisons, two-sided Welch's t-test, shown where P &lt; 0.05;
single mice in d, f and j, Hotelling's single-case test (d, f) or a simulated single-case null (j). Every group
comparison is also available as an exact Mann&ndash;Whitney test and an exact permutation test of the difference in
means (Fig_DS2_PTEN_v2_stats.tsv).</p>
"""

L2 = """
<p><b>Figure 2 | At the same entorhinal current, IED+ dentate gyri produce more fast oscillatory output.</b>
7 control and 5 IED+ recordings, 3,859 events. IEDs and BTs are shown separately throughout this figure; d&ndash;f use
DS2s only. <b>a</b>, Every event, sorted by the size of its two DS2 sinks; left, the control DS2s (1,857); right,
everything the IED+ mice make (DS2s, BTs and IEDs; 2,002). Top, the sink size; color strip, the event's class. Rows:
input, the CSD at the event's peak on the recording's own depth axis (sinks blue); fast power, 250&ndash;475 Hz;
cells, dentate unit firing (Kilosort), each against its baseline. One column per event, outputs averaged over 41
neighboring columns. Below, the summary ratios at the same sink: fast power and unit firing of IED+ DS2s over control
DS2s (median mouse over median mouse; exact Mann-Whitney, 7 against 5 mice), and the fast power of BTs and IEDs over
their own mouse's DS2s (within-mouse permutation, 5,000 shuffles). <b>b</b>, The average event's spectrum (Morlet
wavelets, depth-averaged) over time, by class; dashed lines, the 250&ndash;475 Hz band. <b>c</b>, How far each
frequency rises over baseline, by class (mean &plusmn; 1 SE); shaded, the 250&ndash;475 Hz band where fast power
follows the sink most closely within mouse. <b>d</b>, Upper blade: each mouse's DS2s, fast power against the upper
sink (its own least-squares line; gray, control mice; colors, IED+ mice); dashed, the control median upper sink.
<b>e</b>, The same at the lower blade, with the fast power at the lower sink. <b>f</b>, Each mouse's line read at the
dashed line, upper against lower blade, as a multiple of the median control mouse. <b>g</b>, Event level: the upper
(left) and lower (right) DS2 sink of every event, in units of the recording's own quiet-moment noise; bars, medians;
P values over events (Mann-Whitney, events treated as independent; the mouse-level and mixed-model tests are given in
the text and Methods).</p>
"""

L3 = """
<p><b>Figure 3 | Within IED+ mice, IEDs and BTs come on bigger currents and arrive at a dentate that is already
active.</b> <b>a</b>, Every IED+ event's two DS2 sinks, each against its own mouse's median DS2 (log axes); gray, DSs;
purple, BTs; red, IEDs; dashed lines, the mouse's median DS2. The four quadrants give the number of events, IEDs and
BTs, and the share of each quadrant's events that are IEDs and BTs. <b>b</b>, Dentate unit firing (all sorted dentate
units, log2 rate against the session) before WT DSs (1,857), IED+ DSs (1,677) and IEDs + BTs together (325): pooled
mean &plusmn; 1 SE, 3 s to the event's peak. Below, the runs of 25 ms bins where each pair of groups differs (|t| &gt; 2),
red where P &lt; 0.05 against the biggest run in 2,000 label shuffles (cluster permutation), gray where P &lt; 0.2.
Triangles, where each group's final rise starts. <b>c</b>, Multi-unit activity (threshold crossings) on all dentate
contacts, the upper-blade contacts and the lower-blade contacts, the same three groups: mean count against the
session rate (log2), 100 ms running mean, band = 1 SE. Yellow, E1 (500&ndash;300 ms before the peak); gray, the
fast window (130&ndash;30 ms). Under each panel, the E1 comparisons of IEDs + BTs against IED+ DSs (blue) and against
WT DSs (gray): the ratio of the group means and P from shuffling the labels across the pooled events (20,000). The
within-mouse and mouse-level versions of these tests are given in the text.</p>
"""

L4 = """
<p><b>Figure 4 | The biggest DS2 sinks carry activity into CA1.</b> The five IED+ recordings, 725 events (DSs, BTs
and IEDs). <b>a</b>, Every event at its own peak, sorted by its CA1 score (CSD, z against CA1's own quiet-moment noise;
sinks blue). Top strips, the mouse, the class and the events set aside because their CA1 trace stepped. Left of the
line, a sink sits in CA1 radiatum (z &ge; 4.5: 214 events, 143 brief, 71 stepped); to the right CA1 is quiet. The two
dentate sinks are in every column. <b>b</b>, The typical event, depth against time (median over events): with CA1
activity (n = 143), without it (z &lt; 4.5, n = 511), and the difference. <b>c</b>, Who has it: brief CA1 sinks over
events, by mouse and class; stepped events are left out of each count and listed at right. <b>d</b>, By score band:
left, the median CSD profile at the event's peak; right, the share whose CA1 sink is gone 25&ndash;35 ms later
(brief).
<b>e</b>, One event at a time: top, the strongest brief sinks from each mouse; bottom, the strongest steps, where CA1
changes at the event and stays changed (green line, the contact that scored; color &plusmn;10 z). <b>f</b>, Each event's
upper (left) and lower (right) DS2 sink against the same mouse's median DS; filled, with CA1 activity; open, without;
bars, medians; AUC, the chance that a random event with CA1 activity has the bigger sink. <b>g</b>, All candidates in one
logistic model with mouse fixed effects: odds ratio per within-mouse SD (normal scores) with its 95% CI; shaded rows,
the hypothesis.</p>
"""

L5 = """
<p><b>Figure 5 | Predicting IEDs from the current and the state of the dentate.</b> The five IED+ mice. <b>a</b>, ROC
curves inside each IED+ mouse, mean of the five, for three targets: IEDs + BTs against DSs (325 against 1,677), IEDs
against DSs (151; BTs set aside) and BTs against DSs (174; IEDs set aside). Dashed, single measures with nothing
fitted (upper sink alone; the state index); solid, fitted models (logistic, a constant per mouse, within-mouse
z-scores; 5-fold cross-validation inside each mouse, repeated 10 times). <b>b</b>, AUC for IEDs against DSs, mouse by
mouse, for every model, beside the means for the other two targets. "Other 4 &rarr; this": trained on the other four
IED+ mice and tested on this one (mean of the five). "Without m3": the mean of the other four mice, since m3's 7 IEDs
make its AUC unstable. <b>c</b>, The multi-unit count at E1 (500&ndash;300 ms before), one event at a time. Left, the AUC
of the E1 count alone in each IED+ mouse (filled, IEDs + BTs against DSs; open, IEDs alone). Right, every model's AUC
inside each mouse (5-fold &times; 10, the same folds); dotted lines, current + fast activity.</p>
"""

# ---------------------------------------------------------------------------------------------------------- supplement
RS = """
<h2>Supplementary results</h2>
<h3>Weak-current IEDs are not a different kind (Supplementary Fig. S1)</h3>
<p>About a quarter of IEDs + BTs (75 of 325: 34 of the 151 IEDs and 41 of the 174 BTs) come on two sinks smaller than
the mouse's typical DS. If these were a second kind of IED, made by current from somewhere else, their sinks would sit
elsewhere or their timing would differ. Most IEDs sit where both sinks are big in every mouse (Supplementary Fig. S1a;
both big 104 of 151; the share of each quadrant's own events that are IEDs, mean of the mice: both big 12%, upper only
4%, lower only 5%, both small 4%).</p>
<p>Each small-current IED or BT was paired with a DS of the same mouse with the closest two sinks, so the current is
held fixed. The pairs carry the same current in the same place (Supplementary Fig. S1b; CSD profile at the peak, mice
averaged, r = 0.94). What differs is the upper blade's 100&ndash;220 Hz activity, which rises from about 130 ms before
the small-current IEDs + BTs in every mouse (5/5, P = 0.002; Supplementary Fig. S1c). Where both sinks are small, the
same fast activity predicts an IED as it does where both are big (AUC 0.66 and 0.62; odds per spread ×1.90 and ×1.67;
measure × quadrant interaction P = 0.57). Weak-current IEDs are the same event arriving with a smaller current at an
already active moment; they are rarer because the current is small.</p>
<h3>Fast oscillations and dentate firing decouple inside IEDs + BTs (Supplementary Fig. S2)</h3>
<p>Event by event, inside each mouse, fast power and dentate firing in the same window are correlated before every
kind of event (multi-unit count r about 0.5 before WT DSs and 0.65&ndash;0.7 before IED+ events; sorted units 0.7&ndash;0.8;
Supplementary Fig. S2a). About 150 ms before the peak the coupling loosens by the same amount before every event type
(130&ndash;30 ms: drop 0.09 before IED+ DSs and 0.12 before IEDs + BTs; difference P = 0.45; Supplementary Fig. S2b). In
the last 100 ms, and above all during the event, it breaks far more for IEDs + BTs (sorted units: 0.12 more drop in the
last 100 ms, P = 0.006; during the event r falls from 0.78 to 0.14). At 25 ms resolution the decoupling sits at the
peak itself (Supplementary Fig. S2c): fast power and sorted-unit firing are negatively correlated within IEDs + BTs
(r = &minus;0.53 against 0.39 within IED+ DSs, P &lt; 0.001; below zero in all five mice), and the multi-unit count, which
does not depend on spike sorting, shows less coupling as well (0.17 against 0.40, P &lt; 0.001). Bins with P &lt; 0.01 were
&minus;150, &minus;25, 0 and +25 ms for the units and &minus;150, 0 and +25 ms for the count; from 200 to 50 ms before the
peak the coupling is otherwise the same for IEDs + BTs and DSs. Part of the units' reversal may be spikes lost to
sorting inside the most synchronous IEDs (the multi-unit count sees about twice the firing in IEDs that the units do); a
true brief silence cannot be ruled out without the raw signal at 1&ndash;5 ms resolution.</p>
"""

LS1 = """
<p><b>Supplementary Figure S1 | Weak-current IEDs are not a different kind of event.</b> <b>a</b>, Where each IED+
mouse's IEDs fall among the four sink quadrants of Fig. 3a (numbers, IEDs). <b>b</b>, The small-current IEDs + BTs
(both sinks below the mouse's median DS; 75 events) and their matched DSs (same mouse, closest two sinks): CSD around
the peak, median of the five mice (sinks blue). <b>c</b>, Upper-blade 100&ndash;220 Hz power (log10, against the
mouse's own 1.0&ndash;0.6 s before; mice averaged, band = 1 SE) for WT small-current DSs, IED+ matched DSs and IED+
small-current IEDs + BTs. Pink, 130&ndash;30 ms before the peak, where the small-current IEDs + BTs run higher in 5/5
mice (P = 0.002; pair differences sign-flipped inside each mouse); gray, the event itself.</p>
"""

LS2 = """
<p><b>Supplementary Figure S2 | Fast oscillations go with dentate firing before every event, and come apart inside
IEDs + BTs.</b> <b>a</b>, Same-window r between upper-blade fast power (100&ndash;220 Hz) and the multi-unit count (left
pair) or the sorted units (right pair), 50 ms windows every 25 ms, event by event inside each mouse (both robust z inside
the mouse, mouse mean removed), for WT DSs (1,857), IED+ DSs (1,677) and IEDs + BTs (325); 2 s before to 100 ms after,
and a close-up of the last 600 ms. Band, 95% interval from resampling events inside each mouse (300 resamples). Green,
the reference window (400&ndash;300 ms before); gray, the fast window (130&ndash;30 ms). <b>b</b>, The drop in r from the
reference window to three later 100 ms windows, on the same events (bar, all mice pooled inside each mouse; line, 95%
interval from 1,000 resamples; dots, each IED+ mouse). Above each set of bars, whether the drop is bigger before
IEDs + BTs than before IED+ DSs (difference of the two drops and its P from the same resampling). <b>c</b>, The same
correlation in 25 ms bins from 200 ms before to 100 ms after the peak, IED+ DSs and IEDs + BTs, for the sorted units
and the multi-unit count; right, each mouse at the peak bin (units). P at the peak: IEDs + BTs against IED+ DSs, labels
shuffled inside each mouse (5,000).</p>
"""

# ---------------------------------------------------------------------------------------------------------- methods
METHODS = """
<h2>Methods</h2>
<h3>Mice and recordings</h3>
<p>Seven control (wild-type) and nine PTEN knockout mice were recorded with a 64-contact linear silicon probe
(Cambridge NeuroTech H3, 20 &micro;m between contacts) spanning CA1 and both blades of the dentate gyrus. PTEN mice
were grouped by knockout (low, 4&ndash;5% of granule cells; high, 19&ndash;28%) and by whether IEDs were present (IED+:
m13, m28, m3, m5, m34; IED&minus;: m1, m7, m8, m33). <i>[Animals, surgery,
recording conditions, knockout quantification and histology: to be inserted from the lab's standard methods.]</i></p>
<h3>Events and classes</h3>
<p>Dentate spikes were detected and typed in each recording's own frame (detection, drift correction, ICA and Kilosort
of each recording, then DS1/DS2 typing by their sinks and by dentate unit firing; details in the Supplementary
Methods). Only DS2s enter any DS analysis; a mouse with four or fewer DS1s was treated as DS2 only. Events were
classed as DS, BT or IED by the class borders of the lab's event space (Jarvis Root Canal, the same run used for the DS
story figures); BTs are the events between the DS and IED borders. The IED+ recordings gave 1,677 DS2s, 174 BTs and
151 IEDs; the control recordings 1,857 DS2s (3,859 events). Where "IEDs + BTs" is written, the two classes were analyzed
together.</p>
<h3>The two sinks (input)</h3>
<p>For each recording, the CSD (second spatial difference of the LFP across contacts) was averaged over its DS2s at the
DS2 peak (&plusmn;3 ms, less 10&ndash;20 ms before). The deepest sink, and then the deepest sink on the far side of a
source, define the recording's two sinks; the shallower is the upper sink and the deeper the lower sink. No anatomical
layer label is used. Per event, each sink is the negative CSD at the peak (&plusmn;3 ms) less its 10&ndash;20 ms
pre-event baseline, averaged over the sink's contact and the contact on either side. Because recordings differ about
three-fold in gain, each recording is expressed in units of its own background: the same statistic at quiet moments
(80&ndash;50 ms before each DS, with its own baseline), as a robust SD (1.4826 &times; MAD). Within the IED+ mice, sinks
are also expressed against the mouse's own median DS2 (Fig. 3a, 4f).</p>
<h3>Fast power (output)</h3>
<p>The LFP was read at 2 kHz (anti-aliased) and transformed with Morlet wavelets (7 cycles, 100&ndash;800 Hz in 25 Hz
steps). Per event and blade (the blade's contacts, from its sink to halfway to the other sink), power in the event
window (&minus;5 to +10 ms) was taken against the same event's baseline (&minus;75 to &minus;45 ms), log10. The output band,
250&ndash;475 Hz, is every frequency within 5% of the best within-mouse rank correlation with the sink (Fig. 2c). Fig. 1
uses the DS battery's 240&ndash;420 Hz band.</p>
<h3>Input/output per mouse (the circuit)</h3>
<p>For each mouse, the fast power of its DS2s was fitted by least squares against the log sink, and the line was read at
the control mice's median sink; the value is expressed as a multiple of the median control mouse. Control against IED+
mice: exact Mann-Whitney over mice (7 against 5; smallest possible P = 0.0025). A mixed model (output ~ input &times;
group, random intercept per mouse) over every DS2 gave the same answer (upper blade fast power P = 2e&minus;7). BTs and IEDs
were compared with their own mouse's DS2 line at the same input by a within-mouse permutation (5,000 shuffles).
Sinks of control and IED+ DS2s were compared over mouse medians (exact Mann-Whitney), and IED+ DSs against BTs or IEDs
by shuffling event classes inside each mouse (20,000 shuffles; statistic, the mean over mice of the median difference);
Fig. 2g also shows event-level Mann-Whitney P values, which treat events as independent.</p>
<h3>Units and multi-unit activity</h3>
<p>Units are the lab's Kilosort sorts on the Neuralynx clock (aligned within 2.5 ms). A unit is a dentate unit when its
median depth lies between the two sinks (&plusmn;2 contacts outward); putative interneurons are dentate units firing at
&ge;8 Hz over the session. Unit firing was binned at 25 ms from 3 s before to 0.5 s after each event and expressed
against the session rate. Multi-unit activity was taken from the raw signal on every dentate contact (two contacts
beyond each sink; bad contacts skipped): the 300&ndash;3,000 Hz band (4th-order Butterworth, zero phase), negative-going
crossings of &minus;4.5 &times; the contact's noise (MAD / 0.6745 over 20 &times; 5 s spread through the session),
counted in 25 ms bins. Per event, crossings were summed over contacts and over the window before any log, as
log2((count + 0.5) / (expected + 0.5)) with the expected count from the contacts' session rates; upper-blade contacts
are those above the midpoint between the sinks and lower-blade contacts those below.</p>
<h3>Firing before the event</h3>
<p>Time courses (Fig. 3b, c) are pooled means over events with &plusmn; 1 SE. In Fig. 3b, runs of 25 ms bins where a pair of
groups differ (|t| &gt; 2) were tested against the biggest run in 2,000 label shuffles (cluster permutation). In Fig. 3c,
the E1 (500&ndash;300 ms) comparison uses each event's mean count against its session rate over E1; the statistic is
log2 of one group's mean minus the other's, with P from shuffling labels across the pooled events (20,000). The same
comparison was made within mice (labels shuffled inside each mouse, 20,000) and at the mouse level (one value per
mouse; every 5 + 7 split of the 12 mice, 792). The quieting before DSs was measured as the change from 2&ndash;1.5 s to
500&ndash;300 ms before, per mouse.</p>
<h3>CA1 activity</h3>
<p>At each CA1 contact (oriens, pyramidale, radiatum; lacunosum-moleculare left out because the perforant path puts a
sink there in every event), the CSD change at the event's peak from 10&ndash;20 ms before it was expressed in units of
how much the same change wanders at quiet moments (50&ndash;80 ms before events). An event's score is its deepest sink
among those contacts (broadband CSD, 1-2-1 smoothed across contacts, &plusmn;3 ms; end and bad contacts not scored).
Nothing about the dentate sinks enters the score. CA1 activity is a score of z &ge; 4.5 that is brief: the sink at the
scoring contact has fallen below half its peak 25&ndash;35 ms later. Events whose CA1 trace stepped and stayed changed
were set aside (71) and put back both ways as checks. The cut of 4.5 is the strictest at which every mouse keeps at
least 4 brief CA1 sinks; a sweep from 3 to 8 left the effect on a plateau (within-mouse AUC 0.76&ndash;0.80). Depth for
the maps is each recording's own dentate axis (upper DS2 sink 0, source 0.5, lower DS2 sink 1). Predictors were tested
by within-mouse AUC (sign-flip over mice and Stouffer's method), by pooled logistic regression with mouse fixed effects
on within-mouse normal scores (rank, then normal quantile), and all together in one model.</p>
<h3>Prediction</h3>
<p>Inside the IED+ mice, IEDs, BTs or IEDs + BTs were told from DSs by logistic regression with a constant per mouse.
Current: the log upper and lower sinks against the mouse's median DS2, and their product. State: the four measures
defined in the Terms (interneuron firing, burst share (ISI &lt; 6 ms) and dentate firing in the 2 s before, each against
the session rate; upper-blade 100&ndash;220 Hz power in the 100 ms ending 30 ms before the peak), each as a within-mouse
robust z-score (median / MAD); the state index is their unweighted mean, fixed before it was tested on the outcome. The
fast activity in the multi-unit models (Fig. 5c) is the upper-blade 100&ndash;220 Hz power over 130&ndash;30 ms. Models
were evaluated by 5-fold stratified cross-validation inside each mouse, repeated 10 times, with the AUC computed within
each mouse and averaged over the mice; single measures were evaluated with nothing fitted. Leave-one-mouse-out models
were trained on four mice and tested on the fifth.</p>
<h3>Statistics</h3>
<p>All analyses are exploratory; P values are raw and two-sided, with no correction for multiple comparisons. Mouse-level
tests (exact Mann-Whitney over mice; sign-flip over the five IED+ mice, smallest possible P = 0.0625) and within-mouse
permutation tests (labels shuffled inside each mouse, so every event counts and each mouse is its own control) are
reported alongside event-level tests, which treat events as independent and are labeled as such. Analyses were run in
Python (NumPy, SciPy, scikit-learn, statsmodels); figures were made with matplotlib.</p>
"""

SMETHODS = """
<h2>Supplementary methods</h2>
<h3>Dentate spike detection and DS1/DS2 typing</h3>
<p>Dentate spikes were found and typed recording by recording, in each recording's own frame: (1) events in time order;
(2) drift correction following Kilosort's datashift (spike-depth histograms; 2&ndash;60 s blocks gave the same &le;5 &micro;m);
(3) ICA of the CSD and Kilosort of the dentate units, with each DS typed as DS1 or DS2 by its sinks and, separately, by
the firing of dentate units, and the two calls combined. A mouse with four or fewer DS1s is reported as DS2 only and its
DS1s are set aside. DS3s (in-between events) are excluded. <i>[Full description and supplementary figures of the detection
and DS1/DS2 typing pipeline to be added.]</i></p>
<h3>Small-current pairs (Supplementary Fig. S1)</h3>
<p>Small-current events are those whose two sinks' mean lies below the mouse's median DS2. Each small-current IED or BT
was paired with the DS of the same mouse with the closest two sinks (also below the median), by optimal assignment. The
CSD maps are medians over the five mice; the 100&ndash;220 Hz traces are log10 power against the mouse's own 1.0&ndash;0.6 s
before the peak, averaged over mice. Pair differences were tested by sign-flip within mouse. In the both-small and
both-big quadrants, single measures were compared by pooled AUC with bootstrap 95% CIs, and the measure &times; quadrant
interaction by logistic regression with a constant per mouse.</p>
<h3>Same-window coupling (Supplementary Fig. S2)</h3>
<p>For each window (50 ms windows every 25 ms in a and b; 25 ms bins in c), upper-blade 100&ndash;220 Hz power and the
firing measure (multi-unit count or sorted dentate units) were each robust-z scored inside the mouse, the mouse mean was
removed, and r was computed over events. Intervals come from resampling events inside each mouse (300 resamples for
curves, 1,000 for tests). The drop is r in the reference window (400&ndash;300 ms before) minus r in a later 100 ms window
on the same events. In c, P compares IEDs + BTs with IED+ DSs by shuffling the labels inside each mouse (5,000).</p>
"""
