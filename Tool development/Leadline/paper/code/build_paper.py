# -*- coding: utf-8 -*-
"""Build the Leadline paper draft (Word, then PDF through Word if it is installed).

    python build_paper.py            -> paper/Leadline_draft_<date>.docx (+ .pdf)

Every number comes from paper_numbers.N ({{key}} in the text); a number whose result file is not there yet prints
as PENDING. Figures come from paper/figures (figures.py). Citations marked [verify] must be checked by hand before
submission: they were written from memory, not looked up.
"""
import datetime
import os
import re
import sys

from docx import Document
from docx.enum.section import WD_ORIENT  # noqa: F401
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paper_numbers import N, PENDING  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PAPER = os.path.dirname(HERE)
FIGS = os.path.join(PAPER, 'figures')
DATE = datetime.date.today().isoformat()
OUT = os.path.join(PAPER, 'Leadline_draft_%s.docx' % DATE)
MISSING = set()


def fill(s):
    def rep(m):
        k = m.group(1)
        v = N.get(k, PENDING)
        if v == PENDING or isinstance(v, (dict, list)):
            MISSING.add(k)
            return PENDING
        return str(v)
    s = re.sub(r'\{\{([^}]+)\}\}', rep, s)
    return re.sub(r'\bum\b', '\u00b5m', s)


# ---------------------------------------------------------------------------------------------------------- text
TITLE = 'Leadline reads where an extracellular probe sits in the mouse brain from the recording itself'

AUTHORS = '[Authors to be added]'
AFFIL = '[Affiliations to be added]. Correspondence: [to be added].'

ABSTRACT = (
    'Every extracellular recording is interpreted through the position of its contacts, yet that position usually '
    'rests on histology that is slow, often missing and itself uncertain by about 100 um. We present Leadline, open '
    'software that reads probe position from the recording. Leadline Brain combines a network that reads local field '
    'and spike-band physiology along the shank with a search over straight tracks through the Allen Common Coordinate '
    'Framework, guided by the craniotomy plan when one is given. Leadline Hippocampus reads hippocampal layers contact '
    'by contact. Trained only on public recordings from awake mice ({{coverage.n_shanks}} shanks, '
    '{{coverage.n_mice}} mice, seven data sets), Leadline Brain assigns the right brain division to '
    '{{folds1to4.planned_fused}}% of 40 um bins in held-out mice (95% CI {{folds1to4.planned_fused.ci}}) and to '
    '{{labs.planned_fused}}% in laboratories never seen in training, with calibrated probabilities. Leadline '
    'Hippocampus places layers within one contact of expert labels on 70 to 82% of contacts. Leadline reads the common '
    'file formats and probe layouts, runs on a laptop or a cluster, and needs neither histology nor spike sorting.')

MAIN = [
    ('p', 'Where each contact of a probe sits decides what a recording means: a population in CA1 is not one in the '
          'subiculum, and a current sink in the dentate molecular layer is not one in stratum radiatum. The standard '
          'answer is histology: the track is traced in fixed tissue, registered to an atlas and aligned to the '
          'recording by hand or with features of the recording itself [1-5]. This is slow, the tissue is sometimes '
          'lost or damaged, and the result carries its own error. Experienced annotators of the International Brain '
          'Laboratory, given the same traced track and atlas, agree on the position of a hippocampal layer within '
          'one contact only 85.5% of the time (Methods).'),
    ('p', 'The recording itself carries much of the same information. Brain divisions differ in their local field '
          'spectra, in how the field correlates along the shank, in spike-band power and firing, and in landmarks '
          'such as hippocampal sharp-wave ripples or the phase reversal of theta [6-10]. Several studies have decoded '
          'region from neural activity [11-13] [verify], but none has been released as a tool that a laboratory can '
          'point at its own files, with any common probe, and trust to say how sure it is. Large public data sets '
          'from the Allen Institute and the International Brain Laboratory (IBL) [14-17] now make it possible to '
          'train such a tool on thousands of registered shanks and to test it on laboratories it has never seen.'),
    ('p', 'Leadline does this in two parts (Fig. 1). Leadline Brain names the brain division and the most likely Allen '
          'region at each 40 um of the shank and finds the most likely track through the Allen Common Coordinate '
          'Framework (CCF) [18]. Leadline Hippocampus names the hippocampal layer at each contact where the shank '
          'crosses the hippocampus. Both are frozen networks trained on public recordings from awake mice only; no '
          'recording from the laboratory that built them was used for training or for any choice of model. We report '
          'accuracy on held-out mice, on whole laboratories held out, on probes emulated from held-out shanks, and on '
          '77 recordings from our own laboratory read once after the models were frozen.'),
]

RESULTS = [
    ('h2', 'One reading from three inputs'),
    ('p', 'Leadline takes a recording, the probe layout and, if available, the craniotomy plan (Fig. 1a). It reads '
          'SpikeGLX, Open Ephys (binary and legacy), Neuralynx, NWB 2 and plain arrays directly, and other formats '
          'through neo [19] or SpikeInterface [20] (Table 1). The layout comes from the file when the file stores it '
          '(SpikeGLX metadata, Open Ephys settings, NWB electrode tables), from a catalog of common probes, or from a '
          'probeinterface [21], Kilosort or CSV file. The plan can be given as stereotaxic AP, ML, depth and tilts, as '
          'a tip depth below bregma, or as CCF tip and entry points. Leadline reads the LF band (or derives it from a '
          'wideband stream), the spike band when present, and finds broken or noisy contacts itself. Its outputs are '
          'a table with the division, region, CCF point and hippocampal layer of every channel, the IBL '
          '"channel_locations" format, a one-page report, and a record of every input, setting and model checksum.'),
    ('p', 'The same reading runs from a local web page (Extended Data Fig. 3), the command line, Python, or a Slurm '
          'array on a cluster, with Apptainer and Docker recipes for clusters without internet access. A 64-channel '
          'laboratory recording took {{timing.median_s}} s to read on eight processor cores, both models included '
          '(Methods).'),

    ('h2', 'Training data and an evaluation built to be hard to fool'),
    ('p', 'Leadline Brain was developed on {{coverage.n_shanks}} shanks from {{coverage.n_mice}} awake mice in seven '
          'public data sets: the IBL brain-wide map (12 laboratories), Allen Visual Coding, Visual Behavior '
          'Neuropixels, OpenScope and SHIELD, the Steinmetz et al. recordings from University College London (UCL) and '
          'a prefrontal map (Fig. 2a; Methods). Every shank carries the CCF label its authors registered. Coverage is '
          'uneven: the isocortex appears in 421 mice and the cerebellum in 50 (Fig. 2b), and recordings concentrate in '
          'visual cortex, hippocampus, thalamus and midbrain (Fig. 2c,d).'),
    ('p', 'All splits are by mouse. A test set of 12 mice (97 shanks) was chosen by a hash of the mouse identifier '
          'before any model was trained and has not been scored; we will report it once, with the analysis fixed in '
          'advance (Methods). The remaining mice were split into five folds. The fusion settings and the calibration '
          'temperature were fitted on fold 0 and we report folds 1 to 4 ({{folds1to4.planned_fused.mice}} mice); '
          'because the training recipe was chosen while these folds were watched, they are development '
          'cross-validation. Two harder tests, closer to a new user\'s situation, hold out '
          'whole laboratories: each of the 12 IBL laboratories in turn ({{labs.planned_fused.mice}} mice), and the UCL '
          'laboratory ({{ucl.planned_fused.mice}} mice). An audit of all 3,522 shanks found no mouse, session or '
          'identical recording on both sides of any split (Extended Data Fig. 1a). Intervals are 95% bootstrap '
          'intervals over mice.'),
    ('p', 'Public recordings come without a surgeon\'s plan, so we simulated one: the true tip moved 500 um in a '
          'random direction and the track tilted 5 degrees (Methods). We then asked how the answer changes when the '
          'plan is better or worse (below).'),

    ('h2', 'Leadline Brain names the division of 4 bins in 5'),
    ('p', 'With the simulated plan, Leadline Brain named the right division (12 divisions, plus fiber tracts, '
          'ventricles and outside the brain) for {{folds1to4.planned_fused}}% of bins in held-out mice (95% CI '
          '{{folds1to4.planned_fused.ci}}; median mouse {{folds1to4.planned_fused.mouse_median}}%, interquartile '
          'range {{folds1to4.planned_fused.mouse_iqr}}; Fig. 3a). The plan alone, read through the atlas, scored '
          '{{folds1to4.planned_plan}}%. The network alone scored {{net.tau0}}% ({{net.tau1}}% after adjusting '
          'for how common each division is, which favors rare divisions), and gradient-boosted trees on the '
          'same features {{gbm.gbm_ctx0_tau0}}% (bin alone) to {{gbm.gbm_ctx2_tau0}}% (with two bins of context on '
          'each side; Extended Data Fig. 1b). Fusing the network with the atlas along the plausible tracks kept '
          'overall accuracy while raising the mean recall over the 12 divisions from {{net.tau0.macro}}% to '
          '{{folds1to4.planned_fused.macro}}%: rare divisions gain most. Every division reached a recall of '
          '{{folds1to4.recall_min12}}% or more; {{folds1to4.recall_top6_names}} reached '
          '{{folds1to4.recall_top6_range}}% (Fig. 3b).'),
    ('p', 'Laboratories never seen in training are harder. With each IBL laboratory held out in turn, the fused call '
          'was right for {{labs.planned_fused}}% of bins ({{labs.planned_fused.ci}}); for the UCL laboratory, '
          '{{ucl.planned_fused}}% ({{ucl.planned_fused.ci}}). On the IBL laboratories, the atlas along the found '
          'track alone ({{labs.planned_line}}%) did slightly better than the fused call; we report the fused call '
          'throughout because it was chosen in advance on fold 0. Without any plan, the fused call fell to '
          '{{folds1to4.blind_fused}}% in held-out mice and {{labs.blind_fused}}% in held-out IBL laboratories.'),
    ('p', 'The probabilities Leadline reports can be taken at face value. Raw fused probabilities were '
          'overconfident (expected calibration error {{folds1to4.planned.ece_raw}}); one temperature fitted on fold 0 '
          'brought the error to {{folds1to4.planned.ece_scaled}} on folds 1 to 4 (Fig. 3d). Errors are mostly near '
          'boundaries: {{folds1to4.planned.near200}}% of wrong bins lie within 200 um of a bin of the called division '
          'on the true track, and {{folds1to4.planned.absent}}% name a division the shank never enters (Fig. 3e). '
          'Accuracy falls with distance from the training data: {{folds1to4.planned.novelty.0}}% on shanks within 50 '
          'um of a training track and {{folds1to4.planned.novelty.100}}% on shanks 100 to 200 um away (Fig. 3c).'),
    ('p', 'The track search places the probe tip a median {{folds1to4.track.planned.tip_um}} um from the registered '
          'tip (interquartile range {{folds1to4.track.planned.tip_um.iqr}} um), against 500 um for the simulated plan, '
          'and moves the track closer to the truth than the plan on {{folds1to4.track.beats_plan}}% of shanks (Fig. '
          '3f). Without a plan the search is far less certain (median tip error {{folds1to4.track.blind.tip_um}} um; '
          '{{folds1to4.track.blind_over_1mm}}% beyond 1 mm), largely because physiology alone cannot tell similar '
          'tracks apart, such as dorsal and ventral hippocampus, or the two hemispheres. We therefore recommend '
          'giving a plan, even a rough one.'),
    ('p', 'Finer labels are less reliable. At the level of the roughly 300 regions of the Allen "Beryl" grouping the '
          'fused call is right for 58% of bins in held-out mice (median recall 45% over the 119 regions with at least 200 '
          'bins), so Leadline reports the division as its answer and '
          'the region as a ranked suggestion with its probability.'),

    ('h2', 'Short probes, sparse probes and imperfect plans'),
    ('p', 'The training data come almost entirely from Neuropixels probes, which record about 3.8 mm of shank at 20 '
          'um spacing. Many laboratories use probes that cover 0.6 to 1.3 mm, or space their contacts 50 to 100 um '
          'apart. We emulated such probes by cutting and thinning held-out shanks and recomputing every feature that '
          'such a probe could not measure (Methods). Our first network (L3) lost accuracy on short spans (0.64 '
          'mm: {{emu.L3.span640}}% against {{emu.L3.span640_fullref}}% for the same bins read from the whole shank) '
          'and collapsed at 100 um spacing ({{emu.L3.pitch100}}%; Fig. 4a). Two changes fixed most of this. Reading '
          'the gaps between sparse contacts as missing rows, so the network keeps the true spacing, raised 100 um '
          'spacing to {{emu.L3.pitch100g}}%. Retraining with one view in three thinned to a random spacing and with '
          'every feature a cut view could not compute marked missing (network "L3s") raised 0.64 mm spans to '
          '{{emu.L3s.span640}}% and 100 um spacing to {{emu.L3s.pitch100g}}%, while full shanks stayed at '
          '{{emu.L3s.full}}% ({{emu.L3.full}}% before). By a rule fixed before its fused results (Methods), L3s '
          'replaced L3 as the released network: with the plan and the search it matched L3 on held-out mice '
          '({{folds1to4.planned_fused}}% against 80.7%), on the IBL laboratories ({{labs.planned_fused}}% against '
          '71.0%) and on UCL ({{ucl.planned_fused}}% against 83.4%). Every number in this paper is for L3s unless '
          'stated.'),
    ('p', 'Leadline never has a spike sort, and many laboratories save only the LF band. Reading held-out shanks '
          'without unit landmarks changed network accuracy from {{emu.rel.full}}% to {{emu.rel.nosort}}%; without the '
          'spike band as well, {{emu.rel.lfonly}}%. LF-only probes that are also short or sparse are the hardest '
          'case: {{emu.rel.lfonly_span640}}% on 0.64 mm and {{emu.rel.lfonly_pitch100g}}% at 100 um spacing '
          '({{emu.L3.lfonly_span640}}% and {{emu.L3.lfonly_pitch100g}}% for L3; Fig. 4b).'),
    ('p', 'The plan matters less than we feared (Fig. 4c,d). With a perfect plan, the atlas along the plan alone '
          'was right for {{plans.p0.plan}}% of bins and the fused call for {{plans.p0.fused}}%; with the tip 1 mm '
          'off, the plan alone fell to {{plans.p1000.plan}}% while the fused call held at {{plans.p1000.fused}}%. '
          'The search corrected the track once the plan was more than about 250 um off (median tip error '
          '{{plans.p1000.tip}} um from a plan 1 mm off). From a perfect plan it drifted to a median '
          '{{plans.p0.tip}} um, so a laboratory whose track is verified to better than 250 um should keep its own '
          'track and use Leadline\'s labels along it; the package says so in its report.'),

    ('h2', 'Leadline Hippocampus reads layers contact by contact'),
    ('p', 'Where Leadline Brain finds the hippocampus, Leadline Hippocampus reads 144 two-second windows of the LF '
          'band spread through the recording, describes the power of seven frequency bands and its profile around '
          'each contact, and passes them '
          'through 50 transformer networks (five folds, ten seeds) and a decoder that enforces the anatomical order of '
          'layers (Methods). It names 16 classes, including the four CA1 strata, the upper and lower dentate '
          'molecular layers, the granule layer, the hilus and CA3. Against expert labels on public probes, its layer '
          'calls were within one contact for 82.4% of contacts in mice from laboratories seen in training, 69.5% with '
          'the IBL held out and 79.1% with the Allen pipeline held out (Fig. 5a); at the level of eight regions, 88.5%, '
          '79.5% and 86.3%. IBL\'s own annotators agree with each other within one contact 85.5% of the time on the '
          'same probes.'),
    ('p', 'An earlier version collapsed on probes that cover only part of the hippocampal formation, because its '
          'features were normalized over the whole window and every training window was centered on the '
          'hippocampus. On public probes cut to 0.64 mm, its layer accuracy fell to 65.8%, 35.9% and 60.9%. Training '
          'on features computed from short spans fixed this (76.7%, 61.2% and 74.7%; Fig. 5b), at a cost of less '
          'than one point on whole windows. This failure was first suspected when the earlier version misread '
          'recordings from our laboratory; it was then reproduced, fixed and selected on public data alone (Methods). '
          'Because the training windows were placed around the labeled hippocampus, these held-out numbers are 2 to 5 '
          'points optimistic for windows placed otherwise (Methods).'),

    ('h2', 'Reading recordings from a laboratory the models never saw'),
    ('p', 'We read 77 recordings from our laboratory, made with 64-contact Cambridge NeuroTech H3 probes (20 um '
          'spacing, 1.26 mm) in the dorsal hippocampus of two mouse lines between 2023 and 2026, once and with frozen '
          'models. Histology was not available for most of them, so we used a physiological check: dentate spikes '
          '(DSs) are generated in the dentate gyrus, and their two current sinks mark the molecular layers of the '
          'upper and lower blades [22,23] [verify]. Lab members had marked both DS sinks during routine curation, '
          'independently of Leadline, in 61 recordings. Leadline Hippocampus placed the matching dentate blade at '
          'both sinks in {{lab.research.all.v5_both_blades}} of the 61 (Fig. 6a); the earlier hippocampus model did so '
          'in {{lab.research.all.v3_both_blades}}. Leadline Brain called the dentate gyrus within 40 um of both sinks '
          'in {{lab.leadline.all.global_dg_both}} of 61, and the atlas along its planned track in '
          '{{lab.research.all.track_dg_both}}. The two models agreed on whether each contact lay in CA1, the dentate '
          'gyrus, CA3 or outside the hippocampus for a median {{lab.leadline.all.agree_v5_median}}% of contacts '
          '(Fig. 6b). On the {{lab.leadline.all.misses}} recordings in which the curators found no DSs, Leadline '
          'Brain still called the dentate gyrus somewhere on the shank in {{lab.leadline.all.miss_global_dg}} and '
          'Leadline Hippocampus placed both blades in {{lab.research.all.miss_v5_both}}; some of these probes may '
          'have crossed the dentate gyrus in mice or states without DSs, so these are not all errors.'),
    ('p', 'Agreement was not uniform. On the most recent recordings (2026; {{lab.research.KCNT1 2026.hits}} with DSs) '
          'Leadline Hippocampus placed both blades correctly in {{lab.research.KCNT1 2026.v5_both_blades}} and '
          'Leadline Brain found the dentate gyrus at both sinks in {{lab.leadline.KCNT1 2026.global_dg_both}}. On '
          'older recordings of one line (2023 to 2025; {{lab.research.KCNT1 2023-25.hits}} with DSs) the numbers were '
          '{{lab.research.KCNT1 2023-25.v5_both_blades}} and {{lab.leadline.KCNT1 2023-25.global_dg_both}}, and the '
          'two models often disagreed. We have not found the '
          'cause; brain state, mains noise, acquisition settings and the depth of the dentate gyrus on the probe did '
          'not explain it (Methods). These recordings show that a model can fail on a laboratory\'s data without '
          'warning, and that a physiological check such as the DS sinks is worth running beside it.'),

    ('h2', 'The package reproduces the research code'),
    ('p', 'To make sure the released package computes what we evaluated, we read the 77 laboratory recordings with '
          'the package and compared them with the research code that produced every number above. On the '
          '{{reg.division_agree_no_gaps.n}} recordings without runs of bad contacts, the networks\' division calls '
          'were identical on every bin (largest difference in probability {{reg.p_maxdiff_no_gaps}}). On the '
          '{{reg.recordings_with_gaps}} recordings with runs of bad contacts they agreed on a mean '
          '{{reg.division_agree_with_gaps.mean}}% of bins, because the package keeps such gaps as missing rows (above) '
          'where the research code dropped them. Leadline Hippocampus was identical on every contact of all 77 '
          'recordings (Extended Data Fig. 1c). A suite of {{tests.n}} automated tests covers every built-in reader, '
          'probe source and plan form and passes on Windows and Linux.'),
]

DISCUSSION = [
    ('p', 'Leadline reads where a probe sits from the recording, with probabilities that mean what they say, on the '
          'probes and files most laboratories use. In held-out mice it names the brain division of four bins in five '
          'with a plan; in laboratories never seen in training, seven in ten. It is not a substitute for histology '
          'where histology is good. It is a second opinion where histology is missing, a check where histology and '
          'physiology disagree, and a first answer while an experiment is still running.'),
    ('p', 'Its limits follow from its data. It was trained on awake, head-fixed mice; anesthesia changes the '
          'physiology it reads, and other species are out of scope. Its labels are the authors\' registrations, which '
          'carry their own error of about 100 um; part of what we count as Leadline\'s error is error in the labels. '
          'The plan in our evaluation is simulated; real plans can be better or worse, and Fig. 4c,d shows the cost. '
          'Folds 1 to 4 informed development, so the held-out laboratories are the honest estimate of performance on '
          'a new laboratory, and the sealed test set is still to be read. Regions finer than the 12 divisions are '
          'unreliable, and shanks far from any training track are read less well. The laboratory check rests on a '
          'physiological marker, not histology, and the older recordings of one line show that failures can cluster '
          'by laboratory and period.'),
    ('p', 'Physiological landmarks did not help Leadline Brain as much as we expected: adding hippocampal ripples, '
          'sharp waves, DSs, spindles and other landmarks moved accuracy by about 0.3 points, within noise (Extended '
          'Data Fig. 2). The along-shank network seems to learn what these landmarks carry from the spectra and '
          'correlations alone. The largest gains came instead from the atlas: fusing the network with the plausible '
          'tracks lifted rare divisions by 5 to 25 points.'),
    ('p', 'Leadline is built to be extended. A laboratory that labels a few of its own mice can test how well '
          'Leadline reads its data, and the networks can be retrained as new public data sets appear. We release the '
          'code, the frozen models with their checksums and every evaluation script.'),
]

METHODS = [
    ('h2', 'Public data'),
    ('p', 'We used registered Neuropixels recordings from awake mice in seven public data sets: the IBL brain-wide '
          'map [14,15] (995 shanks, 156 mice, 12 laboratories), Allen Brain Observatory Visual Coding [16] (272 shanks, '
          '50 mice), Visual Behavior Neuropixels [17] (820, 76), OpenScope (675, 84) and SHIELD (416, 21) [verify], '
          'the Steinmetz et al. recordings [24] (91, 10) and a prefrontal map [verify] (69, 41). Data were streamed '
          'from the public archives and processed on a university cluster; nothing was downloaded to local machines. '
          'Recordings under anesthesia, from manipulated animals or with any genetic or pharmacological intervention '
          'beyond the reporter lines of the original studies were excluded. Labels are the CCF positions the authors '
          'registered, grouped into 12 divisions plus fiber tracts, ventricles and outside the brain, 12 Allen '
          '"Cosmos" areas, 308 "Beryl" regions and six isocortical layers. Per-source label shifts measured in earlier '
          'work (Visual Behavior -50 um, Visual Coding -150 um, OpenScope -40 um) were applied before training, and '
          'targets were smoothed along the shank by each source\'s label error.'),
    ('h2', 'Splits'),
    ('p', 'A mouse is in the sealed test set when the first eight hex digits of the SHA-256 of its identifier, taken '
          'modulo 20, equal 7 (12 mice, 97 shanks: IBL 43, Visual Behavior 49, Visual Coding 5; list hash '
          '2d5b29b417638fcd). Test mice are never loaded by the training code, which asserts it. The test list was '
          'frozen over the IBL and the two Allen Visual sets; 87 shanks from seven mice in OpenScope, SHIELD and the '
          'prefrontal map fall on the test side of the same rule. They were excluded from development and will be '
          'read with the test set (listed in Supplementary Table 2). The development mice were split into five '
          'folds by mouse. Laboratory splits hold out each IBL laboratory in turn and the UCL laboratory. A leakage '
          'audit compared mouse and session identifiers and per-shank feature fingerprints across every split.'),
    ('h2', 'Features'),
    ('p', 'Each shank is put on a grid of 40 um bins. Rows of contacts within a bin are averaged for the LF band; '
          'spike-band features are computed per row and averaged. From the LF band (mains harmonics removed) we compute '
          'three signals per bin: as recorded, a local version (minus the mean of bins 80 to 200 um away on both '
          'sides) and a current-source density (second difference across 80 um). For each we take the log power in 11 '
          'bands from 1 to 495 Hz and in total, and the aperiodic slope from 30 to 95 Hz; we add a theta peak ratio, '
          'zero-lag correlations with bins 40, 80 and 160 um above and below in three bands, and the theta-band '
          'correlation with bins 400 um away (phase reversal). From the spike band (300 to 6,000 Hz, local median '
          'reference) we take the noise level, threshold-crossing rate, 90th-percentile event amplitude and a '
          'spectral ratio. Every feature depends on a bin and its neighbors only, never on how much of the shank was '
          'recorded; a feature a probe cannot measure (a neighbor beyond the shank or a missing contact) is missing, '
          'never zero. Optional landmark features from published spike sorts (15 unit statistics) were available in '
          'training; Leadline never computes them.'),
    ('h2', 'Leadline Brain network'),
    ('p', 'The network is a residual stack of ten dilated one-dimensional convolutions (192 channels; dilations 1 to '
          '16; receptive field about 1.5 mm) over the bins of a shank, with layer normalization over channels and a '
          'validity mask so that padding never enters a call. It takes each feature and a flag for whether the feature '
          'is present, and has four heads: division (15 classes), Cosmos (12), Beryl (308) and isocortical layer (6). '
          'Training views are random crops (half of the views, 0.6 mm to the whole shank), with whole-band dropout '
          '(spike band 25%, LF band 10%, unit landmarks 25%), a per-shank gain shift and MixStyle [25] (probability '
          '0.5). Division and Beryl losses are weighted per class by the class frequency to the power -0.3. Each '
          'network trains for 4,000 steps (batch 48, AdamW, learning rate 0.001, weight decay 0.02). The released '
          'models are five networks (seeds) trained on every development mouse; their posteriors are averaged. The '
          'short-and-sparse variant (L3s) adds two augmentations: in 30% of views, only contacts on a random 50, 75 or '
          '100 um spacing are kept, and in every cropped view the features a short probe could not compute are marked '
          'missing. L3s was to replace L3 as the released network if, fused with the plan, it was no worse on '
          'held-out mice, the IBL laboratories and UCL (within the bootstrap intervals) and better on short or sparse '
          'views; this rule was written down before its fused results were computed, and it was met.'),
    ('h2', 'Track search and fusion'),
    ('p', 'The search scores straight lines through the CCF at 25 um. For every direction on a grid (with a plan, '
          'every direction within the plan\'s cone, about 2.5 degrees apart; without one, 0 to 55 degrees from '
          'vertical in 5 degree steps and every 15 degrees of azimuth), a family of parallel lines 100 um apart is '
          'sampled every 40 um, and the shank\'s per-bin log posteriors are slid along each line, so every line and '
          'depth is scored at once. The best candidates are refined at the region level (tip +-40 and 80 um, direction '
          '+-2.5 degrees, a stretch of 0.94 to 1.06). With a plan, each candidate is weighted by a Gaussian prior on '
          'its tip (default s.d. 500 um) and direction (5 degrees). Errors are taken against the closer of the found '
          'track and its mirror image across the midline. The fused probability of division c in bin i is '
          'softmax_c((log p_net - tau log prior_c + beta log(p_atlas + eps)) / T), where prior_c is the training share '
          'of the division, p_atlas the posterior-weighted share of plausible tracks that put the bin in c, and '
          'beta, tau, eps and the temperature T were fitted on fold 0 (with a plan: beta 0.5, tau 1, eps 0.001, T 2; '
          'without: beta 0.25, tau 1, eps 0.1, T 1.25). The "plan only" readout is the atlas label along the '
          'simulated plan; plan bins that fall outside the atlas volume are not scored, which favors the plan by about '
          'half a point (counting them as wrong gives 60.9% instead of 61.5% on held-out mice).'),
    ('h2', 'Leadline Hippocampus'),
    ('p', 'Leadline Hippocampus is the fifth version of a hippocampal layer model developed in our laboratory. It reads '
          '144 windows of 2.048 s at 1,250 Hz, spread evenly from 60 s after the start to 30 s before the end, in 12 '
          'blocks of 12, and computes 85 features per contact: 12 for each of seven bands from 1.5 to 300 Hz, '
          'describing power and its spatial profile around the contact relative to the median of the shank, computed '
          'within the block and never across recordings. Contacts are put on 40 um tokens (up to '
          '104, 4.1 mm). A three-layer transformer (width 96, four heads) trained with MixStyle reads the tokens; 50 '
          'networks (five folds by ten seeds) are averaged, and a decoder chooses the most probable sequence of layers '
          'that respects their anatomical order. The released networks ("pspl") were trained with additional tokens '
          'computed on random spans of 0.9 to 1.6 mm. Training data were public recordings with expert hippocampal '
          'labels (IBL and Allen; the Steinmetz recordings were left out because they lowered held-out scores). The '
          'choice between span-trained variants was made by a rule written before results, on public held-out data. '
          'Windows were placed around the labeled hippocampus during training and evaluation; moving them 400 um '
          'changes about 5 points, so held-out scores are 2 to 5 points optimistic for other placements. Expert '
          'agreement was measured from the IBL\'s stored alignments of the same probes by two annotators, scored with '
          'the same within-one-contact rule.'),
    ('h2', 'Evaluation'),
    ('p', 'Accuracy is the share of labeled bins (division) or contacts (layer) called right, pooled over shanks; '
          'mean recall averages the 12 divisions. Intervals resample mice 2,000 times. Calibration is the expected '
          'calibration error over ten probability bins. Novelty is the distance from a shank\'s registered track to '
          'the nearest training track. Plans were simulated by moving the registered tip 500 um in a random direction '
          '(seeded by the shank) and tilting the track 5 degrees; variants used 0, 250 and 1,000 um, and 500 um with '
          '10 degrees. Gradient-boosted trees (scikit-learn HistGradientBoosting, 300 iterations, same class weights) '
          'were trained on the same features, per bin or with two bins of context on each side. Probe emulation cut '
          'held-out shanks to 0.64, 1.28 and 2.56 mm (two placements per shank, chosen by a hash) or kept contacts '
          'every 50 or 100 um, recomputed which features such a probe could measure, and compared the calls with those '
          'for the same bins read from the whole shank. Emulation numbers are network calls without the track search.'),
    ('h2', 'Laboratory recordings'),
    ('p', '[IACUC protocol and animal details to be added.] Recordings were made with 64-contact H3 probes (Cambridge '
          'NeuroTech; 20 um spacing) in the dorsal hippocampus of awake head-fixed mice of two lines, with wild-type '
          'and mutant littermates pooled; no comparison between genotypes was made. Signals were recorded with a '
          'Neuralynx system and read by Leadline from the laboratory\'s 1,250 Hz extracts with the laboratory\'s list '
          'of bad contacts and the craniotomy note as the plan. DS sinks were marked on the current-source density by '
          'lab members during routine curation. Each recording was read once with frozen models; nothing learned from '
          'these recordings was used to change any model. A recording counted as a match when the model called the '
          'dentate gyrus (Brain) or the matching blade (Hippocampus) within two contacts (40 um) of each sink. For the '
          'older recordings of one line we checked the theta-to-delta ratio, mains noise, acquisition settings and '
          'the depth of the dentate gyrus on the probe; none differed from the recent recordings enough to explain the '
          'misses.'),
    ('h2', 'Software'),
    ('p', 'Leadline is a Python package (numpy, scipy, PyTorch, h5py; optional neo, probeinterface, SpikeInterface). '
          'Readers convert every format to microvolts with the file\'s own gain and the probe\'s contact positions; a '
          'reader that cannot find a gain refuses to guess. The models are distributed as a separate bundle of plain '
          'arrays (no pickled code) with a SHA-256 manifest. The networks run on a processor or a GPU. Every output '
          'records the package and bundle versions, the inputs, the settings and the checksums.'),
    ('h2', 'Statistics and reproducibility'),
    ('p', 'No statistical method was used to predetermine sample size. Analyses are exploratory and uncorrected for '
          'multiple comparisons; we report effects with 95% intervals over mice. The sealed test set will be read '
          'once with the released models and the analysis above.'),
]

AVAIL = [
    ('h2', 'Data availability'),
    ('p', 'All training and evaluation data are public (IBL, Allen Institute, DANDI and Figshare archives; '
          'identifiers in Supplementary Table 1 [to be added]). The laboratory recordings are available from the '
          'corresponding author on request.'),
    ('h2', 'Code availability'),
    ('p', 'Leadline, the model bundle and every evaluation script will be released at [repository to be added] under '
          '[license to be chosen].'),
    ('h2', 'Acknowledgements'),
    ('p', '[To be added.] We thank the International Brain Laboratory and the Allen Institute for making their data '
          'public.'),
    ('h2', 'Author contributions'),
    ('p', '[To be added.]'),
    ('h2', 'Competing interests'),
    ('p', '[To be added.]'),
]

REFS = [
    'Shamash, P. et al. A tool for analyzing electrode tracks from slice histology. bioRxiv (2018). [verify]',
    'Liu, L. et al. Accurate localization of linear probe electrode arrays across multiple brains. eNeuro (2021). '
    '[verify: IBL alignment]',
    'Fuglstad, J. G. et al. HERBS: histological e-data registration in rodent brain spaces. eLife (2023). [verify]',
    'Tyson, A. L. et al. Accurate determination of marker location within whole-brain microscopy images. Sci. Rep. '
    '(2022). [verify: brainreg]',
    'Birman, D. et al. Pinpoint: trajectory planning for multi-probe electrophysiology and injections in an '
    'interactive web-based 3D environment. eLife (2023). [verify]',
    'Buzsaki, G., Anastassiou, C. A. & Koch, C. The origin of extracellular fields and currents. Nat. Rev. Neurosci. '
    '13, 407-420 (2012).',
    'Buzsaki, G. Hippocampal sharp wave-ripple. Hippocampus 25, 1073-1188 (2015).',
    'Bragin, A. et al. Gamma (40-100 Hz) oscillation in the hippocampus of the behaving rat. J. Neurosci. 15, 47-60 '
    '(1995).',
    'Senzai, Y., Fernandez-Ruiz, A. & Buzsaki, G. Layer-specific physiological features and interlaminar '
    'interactions in the primary visual cortex of the mouse. Neuron 101, 500-513 (2019).',
    'Jun, J. J. et al. Fully integrated silicon probes for high-density recording of neural activity. Nature 551, '
    '232-236 (2017).',
    'Tolossa, G. B. et al. [Decoding brain region from spiking activity across the mouse brain]. [verify]',
    'International Brain Laboratory et al. [Electrophysiological atlas of the mouse brain]. [verify]',
    '[A third study decoding region or layer from local field potentials]. [verify]',
    'International Brain Laboratory et al. A brain-wide map of neural activity during complex behaviour. bioRxiv '
    '(2023). [verify]',
    'International Brain Laboratory et al. Reproducibility of in vivo electrophysiological measurements in mice. '
    'eLife (2024). [verify]',
    'Siegle, J. H. et al. Survey of spiking in the mouse visual system reveals functional hierarchy. Nature 592, '
    '86-92 (2021).',
    'Allen Institute. Visual Behavior Neuropixels data set. [verify]',
    'Wang, Q. et al. The Allen Mouse Brain Common Coordinate Framework: a 3D reference atlas. Cell 181, 936-953 '
    '(2020).',
    'Garcia, S. et al. Neo: an object model for handling electrophysiology data in multiple formats. Front. '
    'Neuroinform. 8, 10 (2014).',
    'Buccino, A. P. et al. SpikeInterface, a unified framework for spike sorting. eLife 9, e61834 (2020).',
    'Garcia, S. et al. probeinterface: a unified framework for probe handling in extracellular electrophysiology. '
    'Front. Neuroinform. 16, 823056 (2022). [verify]',
    'Bragin, A. et al. Dentate EEG spikes and associated interneuronal population bursts in the hippocampal hilar '
    'region of the rat. J. Neurophysiol. 73, 1691-1705 (1995).',
    'Dvorak, D. et al. Dentate spikes and external control of hippocampal function. Cell Rep. 36, 109497 (2021). '
    '[verify]',
    'Steinmetz, N. A., Zatka-Haas, P., Carandini, M. & Harris, K. D. Distributed coding of choice, action and '
    'engagement across the mouse brain. Nature 576, 266-273 (2019).',
    'Zhou, K., Yang, Y., Qiao, Y. & Xiang, T. Domain generalization with MixStyle. ICLR (2021).',
]

FIGURES = [
    ('fig1_leadline', 'Fig. 1 | Leadline in one reading.',
     'a, Inputs and outputs. A recording, the probe layout and, if available, the craniotomy plan go in; Leadline '
     'Brain reads the division and region along the shank and the track through the CCF, and Leadline Hippocampus '
     'reads the layer at each contact where the shank crosses the hippocampus. b, One laboratory recording (H3 probe, '
     '64 contacts), read once with frozen models: Leadline Brain\'s fused calls, the atlas along its planned track and '
     'Leadline Hippocampus\'s layers. Blue lines: the two DS sinks marked by lab members.'),
    ('fig2_data', 'Fig. 2 | Training data.',
     'a, Shanks and mice per public data set (development set; the sealed test mice are not counted). b, Mice with each '
     'division on at least one shank. c,d, Density of registered tracks in the CCF, sagittal (c) and coronal (d; both '
     'hemispheres folded), log scale.'),
    ('fig3_brain', 'Fig. 3 | Leadline Brain on held-out mice and laboratories.',
     'a, Bins with the right division for the simulated plan read through the atlas, the network alone, the atlas '
     'along the found track and the fused call, in folds 1 to 4, with each IBL laboratory held out and with the UCL '
     'laboratory held out; hollow: fused without a plan. Bars: 95% intervals over mice. b, Recall per division, fused '
     'with a plan, folds 1 to 4. c, Accuracy by distance from the shank\'s track to the nearest training track; '
     'numbers: shanks. d, Calibration before and after one temperature fitted on fold 0 (bins with at least 50 '
     'calls). e, Distance from each wrong bin to the nearest bin of the called division on the true track. f, Mean '
     'distance of the bins from the true track for the plan, the search with the plan and the search without one '
     '(median and interquartile range).'),
    ('fig4_probes_plans', 'Fig. 4 | Short and sparse probes, missing bands and imperfect plans.',
     'a, Network accuracy on held-out shanks cut to shorter spans or thinned to sparser spacing, for the same bins '
     'read from the whole shank, read as the short or sparse probe, with gaps kept as missing rows, and after '
     'retraining on short and sparse views (L3s). b, Network accuracy on whole held-out shanks with every input, '
     'without unit landmarks (no sort), with the LF band only, and LF only on short or sparse probes. c, Bins with '
     'the right division as the simulated plan gets worse (tip moved 0, 250, 500 and 1,000 um with tilts of 0, 2.5, '
     '5 and 5 degrees; diamonds: 500 um and 10 degrees), for the atlas along the plan alone and the fused call; bars: '
     '95% intervals over mice. d, Tip error of the found track against the plan\'s (median and interquartile range '
     'over 2,518 shanks); dashed: the plan itself. Folds 1 to 4.'),
    ('fig5_hippocampus', 'Fig. 5 | Leadline Hippocampus.',
     'a, Layer (blue) and region (orange) calls within one contact of expert labels, for mice from laboratories seen '
     'in training and with the IBL or the Allen pipeline held out; dashed: IBL annotators scored against each other. '
     'b, The same on public probes cut to 0.64 mm, before and after span training. c, Laboratory recordings with the '
     'matching dentate blade at both DS sinks, for the earlier model, before span training and as released.'),
    ('fig6_lab', 'Fig. 6 | 77 recordings from a laboratory the models never saw.',
     'a, Recordings with DSs in which each reading places the dentate gyrus at both DS sinks, by line and period. b, '
     'Contacts on which Leadline Brain and Leadline Hippocampus agree (CA1, dentate gyrus, CA3 or outside); lines: '
     'medians. c, One typical recording per group (the median of agreement): Brain, the atlas on the planned track and '
     'Hippocampus; blue: DS sinks.'),
]

EXTENDED = [
    ('ed1_audit_baseline_regression', 'Extended Data Fig. 1 | Leakage audit, baselines and regression.',
     'a, Leakage audit over every development, test and excluded shank. b, Gradient-boosted trees on the same '
     'features against the network and the fused call (folds 1 to 4). c, Calls of the released package against the '
     'research code on the 77 laboratory recordings: networks\' division calls per bin and hippocampal layers per '
     'contact.'),
    ('ed2_sources_landmarks', 'Extended Data Fig. 2 | Accuracy by data set, and physiological landmarks.',
     'Fused accuracy with a plan by data set (folds 1 to 4) and the effect of adding landmark features (none, LF '
     'landmarks, LF and unit landmarks).'),
    ('ed3_formats', 'Extended Data Fig. 3 | Inputs and interface.',
     'File formats, probe sources and plan forms Leadline reads, and the local page from which a reading is run.'),
]

TABLE1 = [
    ['Input', 'Forms accepted', 'Tested on real files'],
    ['Recording', 'SpikeGLX (.bin + .meta), Open Ephys binary and legacy, Neuralynx .ncs, NWB 2, .npy, raw .dat '
                  'with sidecar; Intan, Blackrock, Plexon, Spike2, TDT, Axon, EDF, BrainVision, MCS through neo; any '
                  'SpikeInterface recording', 'Built-in readers: synthetic and public files; neo and SpikeInterface '
                                              'paths: not yet'],
    ['Probe layout', 'From the file (SpikeGLX, Open Ephys settings, NWB); catalog (Neuropixels 1.0, 2.0 one and four '
                     'shanks, Cambridge NeuroTech H3, NeuroNexus A1x16, A1x32, A4x8, A4x16, Buzsaki32 and 64, '
                     'linear:N:pitch); probeinterface JSON; Kilosort chanMap.mat; CSV', 'Yes'],
    ['Plan', 'AP, ML, depth along the track, tip DV, AP and ML tilts; CCF tip and entry; JSON or CSV per recording; '
             'none', 'Yes'],
    ['Where it runs', 'Laptop processor or GPU; local web page, command line, Python, Slurm array, Apptainer, Docker',
     'Windows and Linux'],
]


def table2_rows():
    r = [['Test', 'Mice', 'Plan only', 'Network (adjusted)', 'Atlas on track', 'Fused', 'Fused, no plan']]
    for sp, lab in (('folds1to4', 'Held-out mice (folds 1-4)'), ('labs', 'Each IBL laboratory held out'),
                    ('ucl', 'UCL laboratory held out')):
        r.append([lab, fill('{{%s.planned_fused.mice}}' % sp), fill('{{%s.planned_plan}}' % sp),
                  fill('{{%s.planned_net}}' % sp), fill('{{%s.planned_line}}' % sp),
                  fill('{{%s.planned_fused}} ({{%s.planned_fused.ci}})' % (sp, sp)), fill('{{%s.blind_fused}}' % sp)])
    return r


# ---------------------------------------------------------------------------------------------------------- build
def style(doc):
    st = doc.styles['Normal']
    st.font.name = 'Arial'
    st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Arial')
    st.font.size = Pt(10)
    st.paragraph_format.space_after = Pt(6)
    st.paragraph_format.line_spacing = 1.15
    for name, size in (('Title', 18), ('Heading 1', 13), ('Heading 2', 11)):
        s = doc.styles[name]
        s.font.name = 'Arial'
        s.font.size = Pt(size)
        s.font.color.rgb = RGBColor(0x1f, 0x2a, 0x44)
        s.font.bold = True
    for sec in doc.sections:
        sec.page_width, sec.page_height = Mm(210), Mm(297)
        sec.left_margin = sec.right_margin = Mm(22)
        sec.top_margin = sec.bottom_margin = Mm(20)


def para(doc, text, italic=False, size=None, align=None):
    p = doc.add_paragraph()
    run = p.add_run(fill(text))
    run.italic = italic
    if size:
        run.font.size = Pt(size)
    if align:
        p.alignment = align
    return p


def block(doc, items):
    for kind, text in items:
        if kind == 'h2':
            doc.add_heading(text, level=2)
        else:
            para(doc, text)


def table(doc, rows, widths=None, size=8):
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = 'Light Grid Accent 1'
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = t.cell(i, j)
            c.text = ''
            run = c.paragraphs[0].add_run(str(v))
            run.font.size = Pt(size)
            run.bold = i == 0
            if widths:
                c.width = Mm(widths[j])
    return t


def figure(doc, name, title, legend, width_mm=166):
    png = os.path.join(FIGS, name + '.png')
    if os.path.exists(png):
        doc.add_picture(png, width=Mm(width_mm))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    else:
        para(doc, '[Figure %s not rendered yet]' % name, italic=True)
        MISSING.add('figure:' + name)
    p = doc.add_paragraph()
    r = p.add_run(title + ' ')
    r.bold = True
    r.font.size = Pt(8.5)
    r2 = p.add_run(fill(legend))
    r2.font.size = Pt(8.5)


def main():
    if 'tests.n' not in N:
        # counted from the suite itself
        tf = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tests', 'test_leadline.py')
        N['tests.n'] = str(sum(1 for ln in open(tf, encoding='utf-8') if ln.lstrip().startswith('def test_')))
    doc = Document()
    style(doc)
    para(doc, 'DRAFT %s, not for circulation. Target: Nature Methods (Article). Numbers are filled from the result '
              'files; PENDING marks a result not yet in. References marked [verify] were written from memory and '
              'must be checked.' % DATE, italic=True, size=8)
    doc.add_heading(TITLE, level=0)
    para(doc, AUTHORS)
    para(doc, AFFIL, italic=True, size=9)
    doc.add_heading('Abstract', level=1)
    para(doc, ABSTRACT)
    doc.add_heading('Main', level=1)
    block(doc, MAIN)
    doc.add_heading('Results', level=1)
    block(doc, RESULTS)
    doc.add_heading('Discussion', level=1)
    block(doc, DISCUSSION)
    doc.add_heading('Methods', level=1)
    block(doc, METHODS)
    block(doc, AVAIL)
    doc.add_heading('References', level=1)
    for i, r in enumerate(REFS, 1):
        para(doc, '%d. %s' % (i, r), size=8.5)
    doc.add_heading('Tables', level=1)
    para(doc, 'Table 1 | What Leadline reads.', size=9).runs[0].bold = True
    table(doc, TABLE1, widths=[25, 105, 36])
    doc.add_paragraph()
    para(doc, 'Table 2 | Leadline Brain, bins with the right division (%). Plan: simulated (500 um, 5 degrees). '
              'Network: logit-adjusted network call. Parentheses: 95% interval over mice.', size=9).runs[0].bold = True
    table(doc, table2_rows(), widths=[44, 12, 18, 18, 22, 30, 22])
    doc.add_heading('Figures', level=1)
    for name, title, legend in FIGURES:
        figure(doc, name, title, legend)
    doc.add_heading('Extended Data', level=1)
    for name, title, legend in EXTENDED:
        figure(doc, name, title, legend)
    doc.save(OUT)
    print('wrote', OUT)
    if MISSING:
        print('pending:', ', '.join(sorted(MISSING)))
    pdf = OUT[:-5] + '.pdf'
    # Word through PowerShell COM (pywin32 is not installed here); the .docx stays the draft if Word is missing
    ps = ("$w = New-Object -ComObject Word.Application; $w.Visible = $false; "
          "$d = $w.Documents.Open('%s'); $d.SaveAs([ref] '%s', [ref] 17); $d.Close([ref] $false); $w.Quit()"
          % (os.path.abspath(OUT).replace("'", "''"), os.path.abspath(pdf).replace("'", "''")))
    import subprocess
    r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', ps], capture_output=True,
                       text=True, timeout=240)
    print('wrote', pdf) if os.path.exists(pdf) and r.returncode == 0 else print('no PDF:', r.stderr.strip()[:300])


if __name__ == '__main__':
    main()
