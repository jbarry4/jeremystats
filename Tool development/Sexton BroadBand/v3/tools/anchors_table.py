# -*- coding: utf-8 -*-
"""Write v3/anchors_v3.csv: the literature anchor table (TRACK_ANCHORED.md step 0a).

    python -I tools/anchors_table.py

One row per landmark: the signal and our detector, the layer or border it marks, the reference point the
offset is measured from, the literature offset and spread (um; + = deeper, toward the dentate), where that
number comes from (a stated value, a definition, or a prior derived from mouse layer thickness), species,
probe, reference scheme and state of the sources, whether the anchor should survive in mutant or epileptic
tissue (for the reduced-anchor mode), DOIs (each checked against Crossref on 2026-12-14), and the offset v2
measured against atlas labels on public probes (config.json calibration: biased by atlas error, shown for
comparison only). Mouse layer thicknesses come from tools/atlas_spacing.py (Allen CCFv3 + Seahorse 10 um
laminae, 86 vertical tracks at AP -1.7 to -2.7, ML 0.9 to 1.9). Step 0b (tools/anchors_measure.py) adds what
our hand-labelled WT training mice show.
"""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)

BUZ92 = '10.1126/science.1589772'
YLI95 = '10.1523/JNEUROSCI.15-01-00030.1995'
BRA95DS = '10.1152/jn.1995.73.4.1691'
BRA95G = '10.1523/JNEUROSCI.15-01-00047.1995'
BUZ02 = '10.1016/S0896-6273(02)00586-X'
WIN74 = '10.1016/0013-4694(74)90171-0'
BRK93 = '10.1016/0006-8993(93)90043-M'
COL09 = '10.1038/nature08573'
SCH14 = '10.1016/j.neuron.2014.08.051'
LK14 = '10.1016/j.neuron.2014.01.021'
LK16 = '10.1016/j.neuron.2016.05.036'
SEN17 = '10.1016/j.neuron.2016.12.011'
FR21 = '10.1126/science.abf3119'
LDS25 = '10.1016/j.celrep.2025.115808'
BEL12 = '10.1523/JNEUROSCI.4122-11.2012'
MIZ11 = '10.1038/nn.2894'
DVO21 = '10.1016/j.celrep.2021.109497'
FAR24 = '10.1038/s41586-024-07192-8'
MON09 = '10.1523/JNEUROSCI.4339-08.2009'
SUL11 = '10.1523/JNEUROSCI.0294-11.2011'
SLO11 = '10.1007/s00429-011-0322-0'
HEA17 = '10.1152/jn.00644.2016'

F = ['id', 'landmark', 'signal_and_detector', 'marks', 'ref_point', 'lit_offset_um', 'lit_spread_um', 'offset_basis',
     'species', 'probe', 'reference_scheme', 'state', 'mutant_robust', 'citations', 'v2_atlas_offset_um', 'notes']

ROWS = [
    ['A01', 'ripple power peak', 'ripple band (140-230 Hz) power, quiet-waking windows; v2 landmark rip; enrich '
     'sw_contrast row', 'CA1 stratum pyramidale', 'centre of CA1 pyramidale', 0, 40, 'definition (pyramidale = '
     'maximal ripple power); spread = half the mouse pyramidale (atlas 80 um, 70-100)', 'rat (Buzsaki 1992, Ylinen '
     '1995); mouse (Lopes-dos-Santos 2025)', 'wire bundles and linear silicon probes', 'not stated for the peak; '
     'power is reference-robust', 'awake immobility and sleep (we: awake only)', 'yes: CA1 ripples persist in most '
     'models (fast ripples in epileptic tissue confound the band)', ';'.join([BUZ92, YLI95, LDS25]),
     '-40 (SD 89, n 806) vs pyramidale centre', 'Probe and reference details of the cited papers not checked here. Our PTEN lesson (Sextant): raw ripple-band power can peak in the '
     'dentate (multiunit); require a CA1 peak 0.3 log above both sides'],
    ['A02', 'sharp-wave polarity reversal', 'LFP below 50 Hz averaged on ripple peaks (wave.npz sw_lfp) changes sign',
     'lower edge of CA1 pyramidale', 'pyramidale/radiatum border', 0, 40, 'stated as the reversal of SPW polarity at '
     'the layer border (no spread reported); prior = half the pyramidale', 'rat', 'linear silicon',
     'not checked', 'awake immobility and sleep', 'partly: needs CA3 input to CA1',
     ';'.join([YLI95, BUZ92]), '', 'new detector: zero crossing of the sharp-wave profile below the ripple row'],
    ['A03', 'sharp-wave sink', 'CSD at the ripple peak: largest sink (v2 landmark spw_sink; wave.npz sw_csd)',
     'CA1 stratum radiatum', 'centre of radiatum', 0, 145, 'definition (radiatum = strongest sink with the ripple '
     'peak); spread = half the mouse radiatum (atlas 290 um, 220-340)', 'rat (Ylinen 1995); mouse (Lopes-dos-Santos '
     '2025)', 'linear silicon', 'CSD (reference-free)', 'awake immobility and sleep', 'partly: depends on Schaffer '
     'input', ';'.join([YLI95, LDS25]), '-10 (SD 119, n 965) vs radiatum centre', ''],
    ['A04', 'theta amplitude peak', 'theta (6-10 Hz) power per row in theta windows (v2 landmark theta_max)',
     'hippocampal fissure', 'fissure (lacunosum-moleculare / dentate molecular border)', 0, 60, 'definition '
     '(fissure = maximal theta power; lacunosum-moleculare 40-50 um above it, Lopes-dos-Santos 2025); spread = '
     'half of lacunosum-moleculare (atlas 125 um); the user saw up to 100-120 um in our clean recordings',
     'rat (Winson 1974, Brankack 1993, Buzsaki 2002); mouse (Lopes-dos-Santos 2025)', 'wires and linear silicon',
     'awake: amplitude large at the fissure (anaesthesia shrinks it and sharpens the phase step)', 'awake theta '
     '(running, REM)', 'partly: entorhinal input; altered in epilepsy models', ';'.join([WIN74, BRK93, BUZ02, LDS25]),
     '-40 (SD 89, n 1064) vs top of the dentate molecular layer', 'our PTEN controls (v2): raw theta peak a median '
     '30 um from the placed fissure'],
    ['A05', 'theta phase gradient', 'theta phase relative to the pyramidale row (v2 features theta_cos/sin_ref; v2 '
     'landmark theta_rev)', 'CA1 radiatum (the gradual shift is about half done in mid radiatum)', 'top of '
     'radiatum', None, None, 'qualitative: gradual phase shift from pyramidale to distal dendrites, ~180 deg by the '
     'fissure in waking; no layer-locked value reported', 'rat', 'linear silicon',
     'reference matters for phase', 'awake', 'partly', ';'.join([BUZ02, MON09]), '-80 (SD 89, n 840) vs top of '
     'radiatum', 'measure in 0b before use; a gradient, not a point'],
    ['A06', 'slow gamma maximum', 'slow gamma (25-50 Hz) CSD power maximum (v2 landmark sgam_max; enrich tng_sg)',
     'CA1 stratum radiatum (CA3 input)', 'centre of radiatum', 0, 145, 'qualitative layer assignment; spread = half '
     'the radiatum', 'rat (Colgin 2009, Schomburg 2014, Lasztoczi & Klausberger 2014); mouse (Lopes-dos-Santos 2025: '
     '~31 Hz in radiatum and ~35 Hz in the granule layer)', 'tetrodes and linear silicon', 'CSD', 'awake theta',
     'no: gamma is altered in disease models', ';'.join([COL09, SCH14, LK14, LDS25]), '+130 (SD 104, n 905) vs '
     'radiatum centre', 'two generators in mouse (radiatum and granule layer): take the CA1 one'],
    ['A07', 'mid gamma maximum', 'mid gamma (55-100 Hz) CSD power maximum (v2 landmark mgam_max; enrich tng_mg)',
     'CA1 lacunosum-moleculare (entorhinal input)', 'centre of lacunosum-moleculare', 0, 62, 'qualitative (rat CSD); '
     'spread = half of lacunosum-moleculare (atlas 125 um)', 'rat (Schomburg 2014, Lasztoczi & Klausberger 2014); '
     'mouse (Lopes-dos-Santos 2025: ~68 Hz in every CA1-to-dentate layer)', 'linear silicon', 'CSD', 'awake theta',
     'no', ';'.join([SCH14, LK14, LK16, LDS25]), '+40 (SD 119, n 1064) vs top of the dentate molecular layer',
     'DISAGREEMENT: rat CSD puts it in lacunosum-moleculare; mouse LFP finds it in every layer; v2 measured it 40 um '
     'below the fissure. Weak anchor until 0b'],
    ['A08', 'fast gamma maximum', 'fast gamma (100-150 Hz) power (enrich tng_fg)', 'CA1 stratum pyramidale',
     'centre of pyramidale', 0, 40, 'qualitative (local generator); spread = half the pyramidale', 'rat (Belluscio '
     '2012, Schomburg 2014, Sullivan 2011); mouse (Lopes-dos-Santos 2025: ~130 Hz in pyramidale, ~120 Hz in '
     'radiatum, molecular and granule layers)', 'linear silicon', 'CSD and LFP', 'awake theta', 'no',
     ';'.join([BEL12, SCH14, SUL11, LDS25]), '', 'several generators in mouse: weak'],
    ['A09', 'DS1 sink', 'dentate spike type 1: deepest sink of the outer-molecular pair (v2 landmark ds1_up; ICA '
     'split)', 'outer molecular layer (lateral entorhinal input)', 'fissure', 36, 36, 'stated layer (outer third); '
     'offset = centre of the outer third of the mouse molecular layer (atlas 215 um), spread = half a third',
     'rat (Bragin 1995); mouse (Dvorak 2021, Lopes-dos-Santos 2025, Farrell 2024)', 'linear silicon (20-50 um '
     'sites)', 'CSD', 'awake (immobility)', 'no: dentate spikes change after status epilepticus; PTEN dentate '
     'pathology', ';'.join([BRA95DS, DVO21, LDS25, FAR24]), '+40 (SD 148, n 599) vs top of the molecular layer', ''],
    ['A10', 'DS2 sink', 'dentate spike type 2: sink in the middle molecular layer (v2 landmark ds2_up)',
     'middle molecular layer (medial entorhinal input)', 'fissure', 108, 36, 'stated layer (middle third); offset = '
     'centre of the middle third (atlas molecular layer 215 um)', 'rat (Bragin 1995); mouse (Dvorak 2021, '
     'Lopes-dos-Santos 2025, Farrell 2024)', 'linear silicon', 'CSD', 'awake (immobility)', 'no',
     ';'.join([BRA95DS, DVO21, LDS25, FAR24]), '-80 (SD 148, n 561) vs top of the upper granule layer', ''],
    ['A11', 'DS reversal (granule source)', 'dentate spike polarity reversal / strongest source below the molecular '
     'layer (v2 landmark ds_rev)', 'granule cell layer (upper blade)', 'top of the upper granule layer', 0, 55,
     'definition (granule layer = strongest DS source beneath the molecular layer, Lopes-dos-Santos 2025); spread = '
     'half the granule layer (atlas 110 um)', 'rat (Bragin 1995); mouse (Senzai & Buzsaki 2017, Lopes-dos-Santos '
     '2025)', 'linear silicon', 'CSD', 'awake (immobility)', 'no', ';'.join([BRA95DS, SEN17, LDS25]),
     '-160 (SD 148, n 590) vs top of the upper granule layer', 'v2 detector sits 160 um above its layer on atlas '
     'probes: check in 0b'],
    ['A12', 'hilus positive peak and dentate gamma maximum', 'largest positive dentate spike; gamma (40-100 Hz) '
     'power maximum in the dentate (v2 landmark hilus, Toothy pick)', 'hilus', 'centre of the hilus', 0, 50,
     'stated (gamma power and DS positivity largest in the hilus); spread = half the hilus (atlas 100 um, 50-160)',
     'rat (Bragin 1995 x2)', 'linear silicon', 'LFP', 'awake', 'no', ';'.join([BRA95G, BRA95DS]), '-35 (SD 141, '
     'n 458) vs hilus centre', ''],
    ['A13', 'inner-molecular sharp-wave sink', 'secondary sink at the sharp-wave peak below the fissure (new: '
     'wave.npz sw_csd)', 'inner molecular layer (associational input)', 'fissure', 180, 36, 'stated layer (inner '
     'third, Lopes-dos-Santos 2025); offset = centre of the inner third', 'mouse', 'linear silicon', 'CSD',
     'awake and sleep', 'no', LDS25, '', 'added: in the user list implicitly (Lopes-dos-Santos layer rules)'],
    ['A14', 'pyramidal unit density peak', 'multiunit (600-6,000 Hz envelope, win_fast) or sorted-unit count per row',
     'CA1 stratum pyramidale (somata)', 'centre of pyramidale', 0, 40, 'anatomical (somata layer); spread = half '
     'the pyramidale', 'rat (Mizuseki 2011); mouse', 'silicon', 'reference-free (spikes)', 'any', 'partly (cell loss '
     'in epilepsy models)', MIZ11, '', 'needs a fast band (most sources have one; not the 250 Hz IBL file)'],
    ['A15', 'granule unit density peak', 'multiunit or sorted units per row in the dentate', 'granule cell layer',
     'centre of the upper granule layer', 0, 55, 'anatomical; spread = half the granule layer', 'mouse (Senzai & '
     'Buzsaki 2017)', 'silicon', 'spikes', 'any', 'no (PTEN granule hypertrophy and dispersion)', SEN17, '', ''],
    ['A16', 'sharp-wave and theta waveforms', 'per-row averages (wave.npz sw_lfp, sw_csd, thw): layer templates',
     'pyramidale, radiatum, mid-molecular and granule layers best; lacunosum-moleculare, fissure and outer '
     'molecular confusable', 'layer identity (not a point)', None, None, 'classifier on an embedding of the two '
     'waveforms (leave-one-out, mouse)', 'mouse', 'linear silicon', 'not stated', 'awake and sleep', 'no',
     LDS25, '', 'a template term, not a border anchor'],
    ['A17', 'dentate gamma generators (ICA)', 'independent components of the dentate CSD (enrich ica_*)', 'outer '
     'and middle molecular layer (lateral and medial entorhinal inputs)', 'fissure', None, None, 'qualitative '
     '(component loadings by sublayer)', 'species to verify in the paper', 'linear silicon', 'CSD', 'awake', 'no',
     FR21, '', 'supports A09/A10; not a separate border'],
    ['S01', 'spacing: pyramidale centre to fissure', 'distance between the A01 and A04 anchors', 'spacing', 'A01 to '
     'A04', 460, 51, 'mouse atlas: median 460 um (10th-90th 410-512) along vertical tracks', 'mouse (atlas)',
     'n/a', 'n/a', 'n/a', 'no (PTEN dentate stretch)', SLO11, '', 'Allen CCFv3 + Seahorse laminae'],
    ['S02', 'spacing: fissure to top of the upper granule layer', 'A04 to A11', 'spacing', 'A04 to A11', 220, 50,
     'mouse atlas: median 220 um (165-265)', 'mouse (atlas)', 'n/a', 'n/a', 'n/a', 'no', SLO11, '', ''],
    ['S03', 'spacing: pyramidale centre to upper granule centre', 'A01 to A15', 'spacing', 'A01 to A15', 745, 64,
     'mouse atlas: median 745 um (663-790)', 'mouse (atlas)', 'n/a', 'n/a', 'n/a', 'no', SLO11, '', ''],
    ['S04', 'thickness: CA1 pyramidale / radiatum / lacunosum-moleculare / dentate molecular / granule', 'atlas '
     'runs', 'spacing', 'layer edges', None, None, 'mouse atlas medians (10th-90th): 80 (70-100), 290 (220-340), 125 '
     '(100-140), 215 (160-260), 110 (90-185) um; oriens 110 (80-170)', 'mouse (atlas)', 'n/a', 'n/a', 'n/a', 'no',
     SLO11, '', 'vertical tracks cross the crest obliquely, so the granule layer looks thicker than in section'],
]


# how each anchor may be used (TRACK_ANCHORED.md 2a/2c). The user, 2026-12-14: DS1 and DS2 stay out of the loss
# ("the literature on DS1 and DS2 is quite new"); they are held-out checks only. Reduced-anchor mode keeps the
# anchors most likely to survive in mutant or epileptic tissue (CA1 ripples and CA1 borders).
USE = {'A01': ('loss', 'yes'), 'A02': ('loss (needs its detector)', 'yes'), 'A03': ('loss', 'yes'),
       'A04': ('loss', 'yes'), 'A05': ('held out (a gradient, measure first)', 'no'), 'A06': ('loss', 'no'),
       'A07': ('loss (weak: wide spread)', 'no'), 'A08': ('held out (several generators)', 'no'),
       'A09': ('held out: validation only (user 12-14)', 'no'), 'A10': ('held out: validation only (user 12-14)', 'no'),
       'A11': ('loss', 'no'), 'A12': ('loss', 'no'), 'A13': ('loss (needs its detector)', 'no'),
       'A14': ('loss (needs its detector)', 'yes'), 'A15': ('loss (needs its detector)', 'no'),
       'A16': ('template term, not a border', 'no'), 'A17': ('supports A09/A10 only', 'no'),
       'S01': ('spacing term', 'yes'), 'S02': ('spacing term', 'no'), 'S03': ('spacing term', 'no'),
       'S04': ('spacing reference', 'no')}


def main():
    p = os.path.join(V3, 'anchors_v3.csv')
    with open(p, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(F + ['use', 'reduced_mode'])
        for r in ROWS:
            u = USE.get(r[0], ('', ''))
            w.writerow(['' if v is None else v for v in r] + list(u))
    print('wrote', p, len(ROWS), 'rows')


if __name__ == '__main__':
    main()
