# -*- coding: utf-8 -*-
"""The v2 final report: <Sexton Data>/model_v2/Sexton_v2_final_report.pdf

    python -I report_v2.py

Reads E:\\Sexton Data\\v2_runs\\rounds_manifest.json (one entry per round: its
run folder, what changed and why, variants tried), each round's results.json,
the 3D placement tests named in the manifest ('three_d'), the held-out test
(holdout_test/results.json and its 3D test), the final model's config, the
DS1/DS2 summaries (ds_separation_summary.csv, bndu_ds_*.json) and the PTEN
placements. Every number comes from those files.

Scores: 'frame-corrected' is against each set's histology after the one
set-wide offset learned from the training mice (Allen Visual Coding,
Steinmetz and OpenScope sit in a different frame from IBL and Visual
Behavior); 'raw' is against the histology as published.
"""
import glob
import json
import os
import sys
import textwrap
import time

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths as P  # noqa: E402
import common as C  # noqa: E402

INK, INK2, INK3, HAIR = '#0b0b0b', '#52514e', '#898781', '#e1e0d9'
BLUE, ORANGE, AQUA, GREY = '#2a78d6', '#eb6834', '#1baf7a', '#9a988f'
DSN = {'ibl': 'IBL', 'steinmetz': 'Steinmetz 2019', 'allen_vc': 'Allen Visual Coding',
       'allen_vbn': 'Allen Visual Behavior', 'openscope': 'OpenScope (DANDI 000690)', 'dvorak': 'Dvorak 2021',
       'huszar': 'Huszar 2022', 'pten': 'Our PTEN controls'}
LM_NAME = {'rip': 'ripple layer', 'spw_sink': 'sharp-wave sink', 'theta_rev': 'theta reversal',
           'theta_max': 'theta maximum', 'hilus': 'DS hilus (Toothy pick)', 'ds_rev': 'DS reversal',
           'ds1_up': 'DS1 sink, upper blade', 'ds2_up': 'DS2 sink, upper blade', 'ds1_lo': 'DS1 sink, lower blade',
           'ds2_lo': 'DS2 sink, lower blade', 'sgam_max': 'slow-gamma CSD max', 'mgam_max': 'mid-gamma CSD max'}
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'axes.edgecolor': '#c3c2b7',
                     'axes.labelcolor': INK2, 'xtick.color': INK2, 'ytick.color': INK2, 'axes.titleweight': 'bold',
                     'axes.titlesize': 10, 'axes.spines.top': False, 'axes.spines.right': False})


def page(title, subtitle=''):
    fig = plt.figure(figsize=(11, 8.5))
    fig.text(0.05, 0.94, title, fontsize=17, fontweight='bold', color=INK)
    for k, w in enumerate(textwrap.wrap(subtitle, 128)):
        fig.text(0.05, 0.905 - k * 0.022, w, fontsize=10, color=INK2)
    fig.text(0.95, 0.03, 'Sexton BroadBand / Aim 3 WT placement model v2 / %s' % time.strftime('%Y-%m-%d'),
             ha='right', fontsize=7, color=INK3)
    return fig


def text(fig, x, y, lines, size=9.5, width=1.0, gap=0.031):
    for ln in lines:
        bold = ln.startswith('**')
        t = ln.strip('*')
        for k, w in enumerate(textwrap.wrap(t, int(width * 125 * 10 / size)) or ['']):
            fig.text(x + (0 if k == 0 else 0.015), y, w, fontsize=size, color=INK,
                     fontweight='bold' if bold else 'normal')
            y -= gap * size / 10
        y -= 0.006
    return y


def pct(v):
    return 'n/a' if v is None or not np.isfinite(v) else '%.0f%%' % (100 * v)


def um(v):
    return 'n/a' if v is None or not np.isfinite(v) else '%.0f um' % v


def table(ax, cells, cols, widths=None, size=8, wrap=None, scale=1.25):
    """A plain table; `wrap` (chars per column) wraps long cells onto extra lines, never cuts them."""
    ax.axis('off')
    if wrap:
        cells = [['\n'.join(textwrap.wrap(str(c), w)) if w else str(c) for c, w in zip(row, wrap)] for row in cells]
    t = ax.table(cellText=cells, colLabels=cols, loc='upper left', cellLoc='left', colLoc='left', colWidths=widths)
    t.auto_set_font_size(False)
    t.set_fontsize(size)
    t.scale(1, scale)
    base = t[1, 0].get_height() if len(cells) else 0.05
    for (i, j), c in t.get_celld().items():
        c.set_edgecolor(HAIR)
        c.set_text_props(va='center')
        if i == 0:
            c.set_text_props(fontweight='bold', color=INK2)
            c.set_height(base * max(1, max(str(x).count('\n') + 1 for x in cols)))
        elif wrap:
            c.set_height(base * max(str(x).count('\n') + 1 for x in cells[i - 1]))
    return t


def met(s):
    """The anchored placement scored frame-corrected when the round has it, else raw."""
    return s.get('anchF') or s.get('anch')


def load_round(d):
    r = json.load(open(os.path.join(P.RUNS, d, 'results.json')))
    r['_dir'] = d
    return r


def main():
    man = json.load(open(os.path.join(P.RUNS, 'rounds_manifest.json')))
    R = []
    for m in man['rounds']:
        r = load_round(m['dir'])
        r['_m'] = m
        r['_var'] = [dict(v, r=load_round(v['dir'])) for v in m.get('variants', [])
                     if os.path.exists(os.path.join(P.RUNS, v['dir'], 'results.json'))]
        R.append(r)
    best = next((r for r in R if r['_dir'] == man.get('chosen_dir')), R[-1])
    ht = os.path.join(P.RUNS, 'holdout_test', 'results.json')
    H = json.load(open(ht)) if os.path.exists(ht) else None
    cfg = json.load(open(os.path.join(P.RUNS, 'final', 'config.json')))
    pt = os.path.join(P.RUNS, 'final', 'pten', 'pten_placements.csv')
    pten = pd.read_csv(pt) if os.path.exists(pt) else None
    td = man.get('three_d', {})
    D3 = json.load(open(os.path.join(P.RUNS, td['dev']))) if td.get('dev') else None
    if D3 and 'configs' in D3:
        D3 = D3['configs'][td['cfg']]
    H3 = json.load(open(os.path.join(P.RUNS, td['holdout']))) if td.get('holdout') and os.path.exists(
        os.path.join(P.RUNS, td['holdout'])) else None
    v1 = man.get('v1', {})
    out = os.path.join(P.OUTNET, 'Sexton_v2_final_report.pdf')
    os.makedirs(P.OUTNET, exist_ok=True)
    A = met(best['all'])
    PL = met(best['pten_like'])
    pw = pd.read_csv(os.path.join(P.RUNS, best['_dir'], 'per_window.csv'))
    ib = pw[(pw['dataset'] == 'ibl') & (pw['precision'] == 'Absolute')]  # IBL's physiology-aligned probes (v1's yardstick)
    kk = 'anchF' if 'anchF_exact' in ib else 'anch'
    IA = {'exact': ib[kk + '_exact'].mean(), 'tol2': ib[kk + '_tol2'].mean()} if len(ib) else None
    with PdfPages(out) as pdf:
        # 1 summary
        fig = page('Placing a probe from its signals: the v2 wild-type model',
                   'Aim 3, wild-type section, second build: every public data set we hold, every technique (classical '
                   'landmarks and learned patterns), six build-look-improve rounds, then a test on mice kept aside '
                   'from the start.')
        L = ['**What it does',
             'Give it one probe shank of awake LFP (any probe: Neuropixels, an H3, a 50 um linear probe). It finds the '
             'classical landmarks a person looks for (ripple layer, sharp-wave sink, theta reversal and maximum, '
             'dentate-spike hilus and reversal, DS1 and DS2 sinks on both blades, gamma maxima), reads the layer of '
             'every contact with a model trained on %s public probes from %d mice, places the stretch along its '
             'own track with the landmarks as anchors, and then places it in the 3D laminar atlas.' % (
                 format(cfg['n_probes'], ','), man.get('n_mice', 0)),
             '**How well, on mice it never saw (H3-length stretches, 64 contacts at 20 um)']
        L.append('Depth along the track, all stretches: exact layer %s, within two contacts %s, median depth error %s '
                 '(frame-corrected; against the raw histology %s and %s).' % (
                     pct(A['exact']), pct(A['tol2']), um(A['depth_median_abs_um']),
                     pct(best['all']['anch']['exact']), pct(best['all']['anch']['tol2'])))
        L.append('Stretches like ours (crossing CA1 pyramidale and the granule layer): exact %s, within two contacts '
                 '%s, median depth error %s.' % (pct(PL['exact']), pct(PL['tol2']), um(PL['depth_median_abs_um'])))
        if D3:
            rh = D3.get('report_half', {})
            L.append('In 3D, as our recordings are placed (no histology, only the craniotomy as a loose prior): median '
                     'depth error %s, %s within 100 um; layers along the placed line exact %s. The layer read at each '
                     'contact without the atlas is right %s of the time, so the PTEN pages show both.' % (
                         um(rh.get('depth_F_median_abs_um')), pct(rh.get('within_100_F')), pct(rh.get('exactF')),
                         pct(D3.get('readF'))))
        if H:
            h = met(H['all'])
            hp = met(H['pten_like']) if H.get('pten_like') else None
            L.append('Held-out test (%d probes from whole mice never touched in development), scored once: exact %s, '
                     'within two contacts %s, median depth error %s%s.' % (
                         H['all']['n_probes'], pct(h['exact']), pct(h['tol2']), um(h['depth_median_abs_um']),
                         ('; like ours exact %s, within two %s' % (pct(hp['exact']), pct(hp['tol2']))) if hp else ''))
            if H3:
                fc = H3.get('frame_corrected', H3)
                L.append('Held-out, in 3D: median depth error %s (%d probes near vertical in dorsal hippocampus%s).' % (
                    um(fc.get('depth_median_abs_um')), H3['n'],
                    '; too few to stand as a number, so the 3D test above, where every mouse was out of training, '
                    'is the measure' if H3['n'] < 10 else ''))
        hid = best['all'].get('hide_one', {})
        if hid:
            med = np.median([v['median_abs_um'] for v in hid.values()])
            L.append('Without histology at all: hide one landmark, place the probe from everything else, and its '
                     'lamina lands a median %.0f um from where the landmark was seen (over %d landmark types).' % (
                         med, len(hid)))
        if v1 and IA:
            L.append('Against v1 on the same yardstick (IBL\'s best-placed probes): v1 read whole Neuropixels shanks '
                     '(3.8 mm of context) and scored exact %s, within two %s; v2 reads only what an H3 sees (1.28 mm) and '
                     'scores %s and %s. The narrower view costs a few points; it is the view our recordings give.' % (
                         pct(v1.get('exact')), pct(v1.get('tol2')), pct(IA['exact']), pct(IA['tol2'])))
        L += ['**Why agreement with histology cannot read 100%',
              'The yardstick is each probe\'s histology, off by 75 to 200 um depending on the set, and whole sets sit '
              'in different frames (one set\'s registration puts every probe 100 to 180 um shallower than its '
              'physiology). Frame-corrected scores remove one offset per set; each probe\'s own histology error '
              'stays in.']
        if pten is not None:
            b = pten[pten['condition'] == 'base']
            L += ['**Our PTEN controls',
                  '%d baseline recordings placed by the frozen model (%d read fully). One page each is in '
                  'PTEN_controls_baseline_v2.pdf for review with the PI; they carry no histology, so they are not part '
                  'of the accuracy numbers.' % (len(b), int((b['quality'] == 'full').sum()))]
        text(fig, 0.05, 0.84, L, size=9.0, width=1.12)
        pdf.savefig(fig)
        plt.close(fig)

        # 2 data
        fig = page('Data', 'Public, awake, mouse, high-density silicon probes only. Our own recordings never train.')
        ds = man.get('datasets', [])
        if ds:
            table(fig.add_axes([0.05, 0.42, 0.9, 0.43]), [[d['name'], d['probes'], d['mice'], d['labels'], d['rate'],
                                                          d['role']] for d in ds],
                  ['Set', 'Probes', 'Mice', 'Position labels', 'LFP used', 'Role'],
                  [0.2, 0.09, 0.06, 0.24, 0.18, 0.23], size=7.5, wrap=[30, 13, 6, 36, 25, 34], scale=1.1)
        text(fig, 0.05, 0.4, man.get('data_notes', []), size=8.5, width=1.1)
        pdf.savefig(fig)
        plt.close(fig)

        # 3 rounds
        fig = page('Six rounds: build, look, improve',
                   'Each round: train with whole mice held out (5 folds, grouped by mouse), score every H3-length window '
                   'against histology, read the failures, change one thing. Points: the round\'s main run (line) and '
                   'the variants tried beside it (gray).')
        ax = fig.add_axes([0.07, 0.56, 0.55, 0.28])
        x = np.arange(len(R))
        for key, col, nm in (('exact', BLUE, 'exact layer'), ('tol2', ORANGE, 'within 2 contacts')):
            ax.plot(x, [met(r['all'])[key] for r in R], 'o-', color=col, label=nm + ', all', lw=1.6)
            ax.plot(x, [met(r['pten_like'] or r['all'])[key] for r in R], 's--', color=col, lw=1, alpha=0.7,
                    label=nm + ', like ours')
            for i, r in enumerate(R):
                for v in r['_var']:
                    ax.plot(i + 0.12, met(v['r']['all'])[key], '.', color=GREY, ms=6)
        ax.set_xticks(x, ['R%d' % r['_m']['round'] for r in R])
        ax.set_ylim(0.5, 0.9)
        ax.set_ylabel('share of hippocampal contacts')
        ax.legend(frameon=False, fontsize=7, loc='lower right', ncol=2)
        ax.set_title('Layer agreement by round (frame-corrected from R3 on)')
        ax = fig.add_axes([0.7, 0.56, 0.25, 0.28])
        ax.bar(x, [r['all']['anch']['exact'] for r in R], color=GREY, width=0.6)
        ax.set_xticks(x, ['R%d' % r['_m']['round'] for r in R])
        ax.set_ylim(0.5, 0.75)
        ax.set_ylabel('exact layer, raw histology')
        ax.set_title('The same, against raw histology')
        cells = []
        for r in R:
            pl = met(r['pten_like'] or r['all'])
            cells.append(['R%d' % r['_m']['round'], r['_m']['change'],
                          '%s / %s' % (pct(met(r['all'])['exact']), pct(met(r['all'])['tol2'])),
                          '%s / %s' % (pct(pl['exact']), pct(pl['tol2']))])
        table(fig.add_axes([0.05, 0.07, 0.9, 0.4]), cells,
              ['Round', 'What changed (what each round showed is on the next page)', 'All: exact /\nwithin two',
               'Like ours: exact /\nwithin two'], [0.06, 0.66, 0.13, 0.15], size=6.8, wrap=[5, 112, 14, 16], scale=1.0)
        pdf.savefig(fig)
        plt.close(fig)

        # 3b what each round showed
        fig = page('What each round showed', 'Read the failures, change one thing, keep it only if it helped. '
                   'Variants are scored exact / within two contacts, all stretches.')
        L = []
        for r in R:
            vv = '; '.join('%s: %s / %s' % (v['label'], pct(met(v['r']['all'])['exact']),
                                             pct(met(v['r']['all'])['tol2'])) for v in r['_var'])
            L += ['**Round %d' % r['_m']['round'], r['_m']['why'] + ((' Variants: ' + vv + '.') if vv else '')]
        text(fig, 0.05, 0.85, L, size=7.8, width=1.12)
        pdf.savefig(fig)
        plt.close(fig)

        # 4 landmarks
        fig = page('Landmarks: where the physiology sits against the histology',
                   'For each landmark, its offset from its lamina in the atlas at the probe\'s histology position '
                   '(median over public probes) and its spread; then the histology-free test: hide it, place the probe '
                   'from everything else, see where its lamina lands.')
        cal = cfg['calibration']
        rows = []
        for k, v in sorted(cal.items(), key=lambda t: t[1]['sd']):
            h = hid.get(k, {})
            rows.append([LM_NAME.get(k, k), '%+.0f' % v['mu'], '%.0f' % v['sd'], str(v['n']), pct(v['within_100']),
                         '%.0f' % h['median_abs_um'] if h else '', pct(h.get('within_100')) if h else ''])
        table(fig.add_axes([0.05, 0.45, 0.9, 0.4]), rows, ['Landmark', 'Offset from\nlamina (um,\n+ deeper)',
                                                          'Spread\n(um)', 'Probes', 'Within\n100 um',
                                                          'Hide-one\nerror (um,\nmedian)', 'Hide-one\nwithin 100 um'],
              [0.2, 0.14, 0.1, 0.09, 0.1, 0.14, 0.15], size=7.5)
        fo = cfg.get('frame_um') or {}
        if fo:
            text(fig, 0.05, 0.36, ['**Frame offsets between sets',
                                   'Each set\'s median landmark shift from its histology, learned from the training '
                                   'mice (positive = the physiology puts the probes deeper than the histology): ' +
                                   '; '.join('%s %+.0f um' % (DSN.get(k, k), v) for k, v in sorted(fo.items())) + '.',
                                   'A whole set off in one direction is a frame difference (registration, shrinkage), '
                                   'not probe-by-probe noise. Round 2 showed that sliding each probe by its own '
                                   'landmarks adds noise; one offset per set (round 3 on) is what the model trains '
                                   'on, so its placements live in the IBL and Visual Behavior frame (offset 0).'],
                 size=9)
        pdf.savefig(fig)
        plt.close(fig)

        # 5 per set and per layer
        fig = page('Where it is good and where it is not', 'The chosen development run, anchored placement along the '
                   'track; per set frame-corrected, per layer against raw histology.')
        ax = fig.add_axes([0.07, 0.6, 0.4, 0.24])
        bd = best['by_dataset']
        ks = sorted(bd, key=lambda k: -met(bd[k])['tol2'])
        xx = np.arange(len(ks))
        ax.bar(xx - 0.2, [met(bd[k])['exact'] for k in ks], 0.4, color=BLUE, label='exact')
        ax.bar(xx + 0.2, [met(bd[k])['tol2'] for k in ks], 0.4, color=ORANGE, label='within 2 contacts')
        ax.set_xticks(xx, ['\n'.join(textwrap.wrap(DSN.get(k, k), 14)) + '\n(%d)' % bd[k]['n_probes'] for k in ks],
                      fontsize=6.5)
        ax.set_ylim(0, 1)
        ax.legend(frameon=False, fontsize=7.5)
        ax.set_title('By data set (probes)')
        ax = fig.add_axes([0.55, 0.6, 0.4, 0.24])
        rc = best['recall']['all']
        cl = [c for c in C.HIPPO if rc.get(c) is not None]
        ax.bar(np.arange(len(cl)), [rc[c] for c in cl], color=GREY, label='all stretches')
        if best['recall'].get('pten_like'):
            rp = best['recall']['pten_like']
            ax.plot(np.arange(len(cl)), [rp.get(c) or np.nan for c in cl], 'o', color=BLUE, label='stretches like ours')
        ax.legend(frameon=False, fontsize=7.5)
        ax.set_xticks(np.arange(len(cl)), [C.CLASS_NAME[c] for c in cl], rotation=35, ha='right',
                      rotation_mode='anchor', fontsize=6.5)
        ax.set_ylim(0, 1)
        ax.set_title('By layer (recall)')
        cm = np.array(best['confusion']['anch'], float)
        idx = [C.CI[c] for c in C.HIPPO]
        cm = cm[np.ix_(idx, idx)]
        cm = cm / np.maximum(cm.sum(axis=1, keepdims=True), 1)
        ax = fig.add_axes([0.33, 0.14, 0.34, 0.3])
        ax.imshow(cm, cmap='Blues', vmin=0, vmax=1)
        ax.set_xticks(range(len(idx)), [C.CLASS_NAME[c] for c in C.HIPPO], rotation=45, ha='right',
                      rotation_mode='anchor', fontsize=6)
        ax.set_yticks(range(len(idx)), [C.CLASS_NAME[c] for c in C.HIPPO], fontsize=6)
        for i in range(len(idx)):
            for j in range(len(idx)):
                if cm[i, j] >= 0.05:
                    ax.text(j, i, '%.0f' % (100 * cm[i, j]), ha='center', va='center', fontsize=5.5,
                            color='white' if cm[i, j] > 0.5 else INK)
        ax.set_title('Histology layer (rows) vs placed layer (columns), % of row')
        pdf.savefig(fig)
        plt.close(fig)

        # 6 the 3D step
        if D3:
            fig = page('From a stretch to a place in the brain: the 3D test',
                       'What our recordings get: no histology, no track. Each public H3-like stretch (near vertical, '
                       'dorsal hippocampus) is placed by the same line search through the 20 um laminar atlas used for '
                       'the PTEN controls, aimed at its true entry point moved by a random miss (SD 0.3 mm in AP and '
                       'ML), then compared with its histology.')
            L = ['**Settings chosen on one half of the probes, reported on the other half',
                 'Searched (round 6): how hard the layer reading pulls against the priors (temperature), the landmark '
                 'anchors (weight 0, 1, 3), whether the reading is divided by how common each layer is, and how much '
                 'the probe may be stretched against the atlas. Chosen: %s.' % man.get('three_d', {}).get('cfg_words',
                                                                                                       td.get('cfg')),
                 'Report half (%d probes): median depth error %s, %s within 100 um; layers along the placed line exact '
                 '%s, within two contacts %s. The layer read at each contact without any atlas: exact %s, within two '
                 '%s.' % (D3['report_half']['n'], um(D3['report_half']['depth_F_median_abs_um']),
                          pct(D3['report_half']['within_100_F']), pct(D3['report_half']['exactF']),
                          pct(D3['report_half']['tol2F']), pct(D3.get('readF')), pct(D3.get('read_tol2F'))),
                 'Entry point: AP off by a median %s and ML by %s (the aim miss alone is about 200 um): the physiology '
                 'fixes depth along the track, not where the track entered.' % (um(D3['ap_median_abs_um']),
                                                                              um(D3['ml_median_abs_um']))]
            L += man.get('three_d', {}).get('notes', [])
            y = text(fig, 0.05, 0.83, L, size=9)
            fc = D3.get('frame_corrected', {}).get('by_dataset', {})
            rows = [[DSN.get(k, k), str(v['n']), um(v['depth_median_abs_um']), pct(v['exact']), pct(v['tol2'])]
                    for k, v in fc.items()]
            if rows:
                table(fig.add_axes([0.05, 0.06, 0.55, max(0.2, y - 0.1)]), rows,
                      ['Set', 'Probes', 'Median depth\nerror', 'Exact layer\n(placed line)', 'Within two\ncontacts'],
                      [0.34, 0.12, 0.18, 0.18, 0.18], size=8)
            pdf.savefig(fig)
            plt.close(fig)

        # 7 held-out test
        if H:
            fig = page('The held-out test', 'Whole mice (about 2% of every labelled set) chosen at random before any '
                       'development, scored once, with the final settings trained on everything else.')
            rows = []
            for nm, s in [('All', H['all'])] + ([('Like ours', H['pten_like'])] if H.get('pten_like') else []) + [
                    (DSN.get(k, k), v) for k, v in H['by_dataset'].items()]:
                m_ = met(s)
                rows.append([nm, str(s['n_probes']), pct(m_['exact']), pct(m_['tol1']), pct(m_['tol2']),
                             um(m_['depth_median_abs_um']), pct(m_['depth_within_100']), pct(s['anch']['exact'])])
            table(fig.add_axes([0.05, 0.45, 0.9, 0.4]), rows,
                  ['Set', 'Probes', 'Exact', 'Within one\ncontact', 'Within two\ncontacts', 'Median depth\nerror',
                   'Within\n100 um', 'Exact, raw\nhistology'], [0.25, 0.08, 0.09, 0.11, 0.11, 0.13, 0.1, 0.13])
            if H3:
                fc = H3.get('frame_corrected', {})
                text(fig, 0.05, 0.38, ['**In 3D (as our recordings are placed)',
                                       '%d held-out probes near vertical in dorsal hippocampus: median depth error %s, %s '
                                       'within 100 um; layers along the placed line exact %s, within two contacts %s; '
                                       'layer read at each contact exact %s.' % (
                                           H3['n'], um(fc.get('depth_median_abs_um')), pct(fc.get('depth_within_100')),
                                           pct(fc.get('exact')), pct(fc.get('tol2')), pct(H3.get('readF')))] + (
                    ['That is too few to stand as a number. The 3D development test (%d probes, each scored by a model '
                     'that never saw its mouse) is the measure of the 3D step.' % (D3['n'] if D3 else 0)]
                    if H3['n'] < 10 else []),
                     size=9.5)
            pdf.savefig(fig)
            plt.close(fig)

        # 8 dentate spikes
        dsf = os.path.join(P.RUNS, 'ds_separation_summary.csv')
        if os.path.exists(dsf):
            fig = page('Dentate spikes: DS1 and DS2 in every set',
                       'Toothy\'s detector on every probe (5 to 100 Hz, the larger of 4.5 SD and 300 uV, 100 ms apart; '
                       'hilus = the row with the most and largest events below the theta reversal). Each event\'s CSD '
                       'at its peak is split two ways, by sink position and by event-wise ICA (Tool development/ICA), '
                       'and the larger separation is kept.')
            d = pd.read_csv(dsf)
            rows = []
            for k, g in d.groupby('ds'):
                t = g[g['sep'].notna()]
                rows.append([DSN.get(k, k), str(len(g)), pct((g['n_ds'] >= 20).mean()),
                             '%.1f' % t['sep'].median() if len(t) else '', pct((t['sep'] >= 1.5).mean()) if len(t) else '',
                             pct((t['method'] == 'B').mean()) if len(t) else ''])
            t = d[d['sep'].notna()]
            rows.append(['All', str(len(d)), pct((d['n_ds'] >= 20).mean()), '%.1f' % t['sep'].median(),
                         pct((t['sep'] >= 1.5).mean()), pct((t['method'] == 'B').mean())])
            table(fig.add_axes([0.05, 0.42, 0.9, 0.42]), rows,
                  ['Set', 'Probes', 'With 20 or more\ndentate spikes', 'Median\nseparation', 'Separated\n(1.5 or more)',
                   'ICA split\nwon'], [0.3, 0.1, 0.16, 0.13, 0.15, 0.13], size=8)
            L = ['Separation: gap between the two clusters\' means in pooled SD. The sink-position split had the larger '
                 'separation on %s of probes (median %.1f against %.1f for ICA); ICA won where the sinks overlap in depth.'
                 % (pct((t['method'] == 'A').mean()), t['sepA'].median(), t['sepB'].median())]
            bj = sorted(glob.glob(os.path.join(P.RUNS, 'bndu_ds_*.json')))
            if bj:
                parts = []
                for f in bj:
                    b = json.load(open(f))
                    ms = [v['types']['ch0_top'] for v in b['mice'].values()]
                    parts.append('at %g um spacing %d of %d mice separate, sink position wins in %d' % (
                        b['spacing_um_assumed'], sum((m.get('sep') or 0) >= 1.5 for m in ms), len(ms),
                        sum(m.get('method') == 'A' for m in ms)))
                L.append('An independent check, the MRC BNDU dentate spike waveforms (8 mice from three labs, linear '
                         'probes, events picked by the authors): the same split on their events: ' + '; '.join(parts) +
                         '. The channel spacing is not in the release, and the DS1 share moves with it, so this confirms '
                         'the two types in other labs\' data, not our exact boundary.')
            text(fig, 0.05, 0.36, L, size=9)
            pdf.savefig(fig)
            plt.close(fig)

        # 9 caveats
        fig = page('Caveats and what would move it next')
        text(fig, 0.05, 0.86, man.get('caveats', []), size=9.5, width=1.05)
        pdf.savefig(fig)
        plt.close(fig)
    print('wrote', out)


if __name__ == '__main__':
    main()
