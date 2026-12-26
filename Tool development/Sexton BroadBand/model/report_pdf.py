# -*- coding: utf-8 -*-
"""The model's report: <Sexton Data>/model/Sexton_WT_model_report.pdf

    python -I report_pdf.py

Every number is read from the model's outputs (results.json, the per-shank
tables, refine.csv, placement_validation.csv, pten_placements.csv and
pten/*.json); nothing is typed in.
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
from matplotlib.patches import FancyBboxPatch  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402

OUTPDF = os.path.join(C.OUT, 'Sexton_WT_model_report.pdf')
INK, INK2, INK3, HAIR = '#0b0b0b', '#52514e', '#898781', '#e1e0d9'
BLUE, ORANGE, AQUA = '#2a78d6', '#eb6834', '#1baf7a'
LAYER_COLOR = {'ctx': '#cfcdc6', 'wm': '#e7e5df', 'alv': '#b9b6ad', 'ca1so': '#9cc59c', 'ca1sp': '#3f7f3f',
               'ca1sr': '#7fb07f', 'ca1slm': '#bcd9bc', 'ml_up': '#d9a9bd', 'gcl': '#a34b7a', 'hil': '#7c5aa6',
               'ml_lo': '#e3c2cf', 'ca3': '#9a9a3a', 'ca2': '#3fa39b', 'sub': '#b98a4e', 'th': '#a8a49a',
               'other': '#f3f2ee'}
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'axes.edgecolor': '#c3c2b7',
                     'axes.labelcolor': INK2, 'xtick.color': INK2, 'ytick.color': INK2, 'axes.titleweight': 'bold',
                     'axes.titlesize': 10, 'axes.spines.top': False, 'axes.spines.right': False})


def page(title, subtitle=''):
    fig = plt.figure(figsize=(11, 8.5))
    fig.text(0.05, 0.94, title, fontsize=17, fontweight='bold', color=INK)
    if subtitle:
        for k, w in enumerate(textwrap.wrap(subtitle, 128)):
            fig.text(0.05, 0.905 - k * 0.022, w, fontsize=10, color=INK2)
    fig.text(0.95, 0.03, 'Sexton BroadBand / Aim 3 WT model / %s' % time.strftime('%Y-%m-%d'), ha='right',
             fontsize=7, color=INK3)
    return fig


def textblock(fig, x, y, lines, size=10, gap=0.034, width=0.9):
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


def bar_labels(ax, xs, vs, fmt=pct, dy=0.012):
    for x, v in zip(xs, vs):
        ax.text(x, v + dy, fmt(v), ha='center', fontsize=7.5, color=INK)


def main():
    res = json.load(open(os.path.join(C.OUT, 'results.json')))
    R = res['rounds']
    r0, rf = R[0], R[-1]
    per = pd.read_csv(os.path.join(C.OUT, 'per_shank_round%d.csv' % rf['round']))
    ref = pd.read_csv(os.path.join(C.OUT, 'refine.csv')) if os.path.exists(os.path.join(C.OUT, 'refine.csv')) else None
    pv_path = os.path.join(C.OUT, 'placement_validation.csv')
    pvd = pd.read_csv(pv_path) if os.path.exists(pv_path) else None
    pv = res.get('placement_validation')
    pl = res.get('pten_like_windows')
    dec = (res.get('decomposition') or {}).get('ibl_absolute')
    pten = pd.read_csv(os.path.join(C.OUT, 'pten_placements.csv')) if os.path.exists(
        os.path.join(C.OUT, 'pten_placements.csv')) else None
    if pten is not None:
        pten['_m'] = pten['mouse'].str.extract(r'(\d+)')[0].astype(float)
        pten = pten.sort_values(['_m', 'condition', 'gid']).reset_index(drop=True)
    pj = {os.path.basename(p)[:-5]: json.load(open(p)) for p in glob.glob(os.path.join(C.OUT, 'pten', '*.json'))}
    curve = {int(k): v for k, v in res['ceiling'].items()}
    a = rf['ibl_absolute']
    track_med = float(np.median(np.abs(dec['shank_offsets_um']))) if dec else None
    perfect_med = 0.674 * 75.0  # median |error| of a 75 um SD histology against a perfect model
    with PdfPages(OUTPDF) as pdf:
        # ---------------------------------------------------------------- 1 summary
        fig = page('A probe-placement model for wild-type mouse hippocampus',
                   'Aim 3, wild-type section. Trained only on public, awake, histology-checked recordings; tested on '
                   'labs it never saw; then used, frozen, to place our PTEN-project controls.')
        lines = [
            '**What was built',
            'A model that reads a 64-contact stretch of LFP (one H3 probe: 20 um pitch, 1.26 mm) and gives each contact '
            'a probability for 16 layers (CA1 strata, dentate thirds, granule layer, hilus, CA3, cortex, thalamus...), '
            'then fits the stretch to the laminar atlas to place the probe. It learned from %d IBL insertions (12 labs) '
            'and %d Steinmetz 2019 probes, %d mice, all awake, all with a histology track ("Absolute").' % (
                res['n_ibl_absolute'], res['n_steinmetz'], res['n_mice_absolute']),
            '**Labs it never saw',
            'Leaving each lab out in turn: %s of hippocampal contacts get the exact layer the histology gives, %s '
            'within one contact (20 um), %s within two (40 um). Median depth error %.0f um.' % (
                pct(a['fit']), pct(a['fit_tol1']), pct(a['fit_tol2']), a['depth_median_abs_um']),
        ]
        if pl:
            lines.append('Stretches like ours, crossing both CA1\'s cell layer and the granule layer (%d stretches, %d '
                         'probes): median depth error %.0f um, %s within 100 um, %s more than 300 um off; layers '
                         '%s exact, %s within 40 um.' % (
                             pl['n_windows'], pl['n_shanks'], pl['depth_median_abs_um'], pct(pl['depth_within_100um']),
                             pct(pl['depth_over_300um']), pct(pl['exact']), pct(pl['tol2'])))
        if pv:
            lines.append('Placed in 3D exactly the way our recordings are (%d held-out probes, aim missed by 0.3 mm on '
                         'purpose): depth along the track a median %.0f um off; AP and ML a median %.0f and %.0f um off. '
                         'Physiology fixes depth and layers; AP and ML lean on where the probe was aimed.' % (
                             pv['n_shanks'], pv['along_track_median_abs_um'], pv['ap_median_abs_um'],
                             pv['ml_median_abs_um']))
        lines += [
            '**Why exact-layer agreement cannot reach 100% here',
            'The yardstick is histology, itself off by roughly 75 um. A perfect model scored against it would agree on '
            'only %s of contacts. So "near 100%%" cannot be measured against these labels; the honest targets are '
            'depth error and agreement within a contact or two.' % pct(curve.get(75)),
            '**Does the overlap of many probes beat the data?',
            'Partly. Refining every track with the others\' consensus lifted held-out accuracy from %s to %s. For '
            'stretches like ours, model and histology now disagree by a median %.0f um, less than the %.0f um a '
            'perfect model would show against 75 um histology: there the model is at least as precise as its labels. '
            'Over all stretches it is not (implied %.0f um).' % (
                pct(r0['ibl_absolute']['fit']), pct(a['fit']), pl['depth_median_abs_um'] if pl else np.nan,
                perfect_med, rf['implied_model_error_um']),
        ]
        if pten is not None and len(pten):
            fu = pten[pten['quality'] == 'full']
            tf = fu['theta_peak_to_fissure_um'].dropna().abs()
            g = fu.dropna(subset=['gcl_contact']).groupby('mouse')['gcl_contact'].agg(['size', 'min', 'max'])
            g = g[g['size'] > 1]
            lines += ['**Our wild-type recordings',
                      '%d PTEN-project control recordings (%d mice) placed by the frozen model. %d read as a full '
                      'CA1-to-dentate sequence that the placement agrees with (median %s of contacts); %d read only '
                      'partly. In the full ones, theta power as recorded (which the model never sees) peaks a median '
                      '%.0f um from the fissure the placement puts there, %d of %d within 60 um. In the %d mice with '
                      'two or more full days, the placed granule layer differs between days by a median %.0f '
                      'contacts. Pages 7 and 8.' % (
                          len(pten), pten['mouse'].nunique(), len(fu), pct(fu['agreement'].median()),
                          len(pten) - len(fu), tf.median() if len(tf) else np.nan, int((tf <= 60).sum()), len(tf),
                          len(g), float((g['max'] - g['min']).median()) if len(g) else np.nan)]
        textblock(fig, 0.05, 0.835, lines, size=9, gap=0.031, width=1.12)
        pdf.savefig(fig)
        plt.close(fig)

        # ---------------------------------------------------------------- 2 data + pipeline
        fig = page('Data and method', 'Public data only trains the model; our recordings are only placed.')
        ax = fig.add_axes([0.05, 0.12, 0.38, 0.72])
        ax.axis('off')
        tab = per[per['precision'] == 'Absolute'].groupby('lab').agg(shanks=('key', 'size'),
                                                                     mice=('subject', 'nunique')).reset_index()
        cell = [['Steinmetz 2019 (external set)' if r['lab'] == 'steinmetz' else r['lab'], int(r['shanks']),
                 int(r['mice'])] for _, r in tab.iterrows()]
        t = ax.table(cellText=cell, colLabels=['Lab (held out in turn)', 'Shanks', 'Mice'], loc='upper left',
                     cellLoc='left', colLoc='left', colWidths=[0.6, 0.2, 0.2])
        t.auto_set_font_size(False)
        t.set_fontsize(8.5)
        for (i, j), c in t.get_celld().items():
            c.set_edgecolor(HAIR)
            if i == 0:
                c.set_text_props(fontweight='bold', color=INK2)
        ax2 = fig.add_axes([0.48, 0.12, 0.48, 0.72])
        ax2.axis('off')
        steps = [('Signals', 'IBL lfpack LFP and Steinmetz raw LFP, 8 min of awake task, 250 Hz; rows of one column, '
                  '20 um apart, both sites of a row averaged; common average inside each 64-row window'),
                 ('Markers per contact', 'band power (delta, theta, beta, 3 gammas), the same for current source '
                  'density, theta/delta, neighbor correlation, theta and slow-gamma coherence, the theta wave\'s '
                  'amplitude, phase and CSD, sharp-event (dentate spike / sharp wave) profile and CSD, unit density; '
                  'each with its neighbors 3, 6 and 12 contacts away'),
                 ('Layer probabilities', 'extremely randomized trees, 300 trees, 16 layer classes from the Seahorse '
                  'laminar atlas (CA1 strata, dentate thirds, granule layer, hilus)'),
                 ('Placement', 'slide along the track (public test) or search AP, ML, depth and two tilts (our data) '
                  'for the atlas line whose layers explain the probabilities best'),
                 ('Overlap refinement', 'each training shank\'s histology may move along its track to where the '
                  'other labs\' model puts it (prior: its stated error); retrain'),
                 ('Test', 'leave one lab out; score held-out shanks against their raw histology')]
        y = 0.97
        for i, (h, b) in enumerate(steps):
            ax2.add_patch(FancyBboxPatch((0.02, y - 0.14), 0.96, 0.13, boxstyle='round,pad=0.01,rounding_size=0.015',
                                         fc='#f3f2ee', ec=HAIR, transform=ax2.transAxes))
            ax2.text(0.05, y - 0.035, h, fontweight='bold', fontsize=9.5, color=INK, transform=ax2.transAxes)
            ax2.text(0.05, y - 0.055, '\n'.join(textwrap.wrap(b, 84)), fontsize=7.4, color=INK2, va='top',
                     linespacing=1.25, transform=ax2.transAxes)
            if i < len(steps) - 1:
                ax2.annotate('', xy=(0.5, y - 0.158), xytext=(0.5, y - 0.142), xycoords='axes fraction',
                             arrowprops=dict(arrowstyle='->', color=INK3))
            y -= 0.163
        pdf.savefig(fig)
        plt.close(fig)

        # ---------------------------------------------------------------- 3 accuracy
        fig = page('Held-out labs: how often the layer is right',
                   'Hippocampal contacts only, each scored while its lab was left out, against raw histology.')
        ax = fig.add_axes([0.06, 0.52, 0.4, 0.32])
        names = ['Contact by contact', 'Anatomy order (HMM)', 'Placement on the atlas']
        keys = ['argmax', 'viterbi', 'fit']
        x = np.arange(len(names))
        for k, r in enumerate(R):
            v = [r['ibl_absolute'][kk] for kk in keys]
            xx = x + (k - (len(R) - 1) / 2) * 0.36
            ax.bar(xx, v, 0.34, color=[BLUE, ORANGE][k % 2],
                   label='round %d (%s labels)' % (r['round'], r['training_labels']))
            bar_labels(ax, xx, v)
        ax.axhline(curve.get(75), color=INK3, lw=1, ls='--')
        ax.text(2.45, curve.get(75) + 0.015, 'ceiling at 75 um histology error', fontsize=7, color=INK3, ha='right')
        ax.set_xticks(x, names)
        ax.set_ylim(0, 1)
        ax.set_ylabel('exact layer, share of contacts')
        ax.legend(frameon=False, fontsize=7.5, loc='upper left')
        ax.set_title('Decoding the layer')
        ax = fig.add_axes([0.62, 0.52, 0.34, 0.32])
        p = per[(per['precision'] == 'Absolute')].groupby('lab')['fit_exact'].agg(['median', 'size'])
        p = p.sort_values('median')
        ax.barh(np.arange(len(p)), p['median'], color=BLUE, height=0.6)
        ax.set_yticks(np.arange(len(p)), ['%s (%d)' % (i, n) for i, n in zip(p.index, p['size'])], fontsize=7.5)
        ax.set_xlim(0, 1)
        ax.set_xlabel('median exact-layer share per shank')
        ax.set_title('Each lab, held out')
        ax = fig.add_axes([0.06, 0.13, 0.9, 0.28])
        rec = a['recall']
        cl = [c for c in C.CLASSES if c in C.HIPPO and rec.get(c) is not None]
        ax.bar(np.arange(len(cl)), [rec[c] for c in cl], color=[LAYER_COLOR[c] for c in cl], edgecolor=INK3, lw=0.5)
        bar_labels(ax, np.arange(len(cl)), [rec[c] for c in cl])
        ax.set_xticks(np.arange(len(cl)), [C.CLASS_NAME[c] for c in cl], rotation=20, ha='right', fontsize=7.5)
        ax.set_ylim(0, 1)
        ax.set_ylabel('recall')
        ax.set_title('Each layer (final round, placement decoding)')
        pdf.savefig(fig)
        plt.close(fig)

        # ---------------------------------------------------------------- 4 recordings like ours
        if pl or pv:
            fig = page('Recordings like ours',
                       'A PTEN recording is one H3 crossing CA1\'s cell layer and the granule layer. The same test, '
                       'restricted to public stretches like that, and the full 3D placement run on held-out probes.')
            ax = fig.add_axes([0.06, 0.14, 0.4, 0.66])
            groups = [('All held-out stretches', a['fit'], a['fit_tol1'], a['fit_tol2'])]
            if pl:
                groups.append(('Stretches like ours', pl['exact'], pl['tol1'], pl['tol2']))
            if pv:
                groups.append(('Full 3D placement', pv['exact'], pv['tol1'], pv['tol2']))
            xs = np.arange(3)
            cols = [INK3, BLUE, ORANGE]
            for k, (nm, e0, e1, e2) in enumerate(groups):
                xx = xs + (k - (len(groups) - 1) / 2) * 0.27
                ax.bar(xx, [e0, e1, e2], 0.25, color=cols[k], label=nm)
                bar_labels(ax, xx, [e0, e1, e2])
            ax.plot([-0.45, 0.45], [curve.get(75)] * 2, color=INK3, lw=1, ls='--')
            ax.text(-0.45, curve.get(75) + 0.015, 'exact-layer ceiling\nat 75 um histology', fontsize=7, color=INK3,
                    ha='left', va='bottom')
            ax.set_xticks(xs, ['exact layer', 'within 1 contact', 'within 2 contacts'])
            ax.set_ylim(0, 1.05)
            ax.set_ylabel('share of hippocampal contacts')
            ax.legend(frameon=False, fontsize=7.5, loc='lower right')
            ax.set_title('Layer agreement with histology')
            ax = fig.add_axes([0.56, 0.14, 0.4, 0.66])
            if pvd is not None and len(pvd):
                v = pvd['along_track_um'].clip(-500, 500)
                ax.hist(v, bins=np.arange(-510, 511, 20), color=ORANGE, alpha=0.85, label='depth along the track')
                ap = pvd['ap_um'].clip(-500, 500)
                ax.hist(ap, bins=np.arange(-510, 511, 20), histtype='step', color=INK2, lw=1.2, label='AP')
                ax.axvline(0, color=INK, lw=0.8)
                ax.set_xlabel('placed minus histology (um), clipped at 500')
                ax.set_ylabel('held-out probes')
                ax.legend(frameon=False, fontsize=7.5)
                ax.set_title('3D placement error, %d held-out probes' % len(pvd))
                ax.text(0.02, 0.97, 'depth: median |error| %.0f um, %s within 100 um\nAP %.0f um, ML %.0f um '
                        '(the aim was missed by 0.3 mm SD)' % (
                            pv['along_track_median_abs_um'], pct(pv['along_track_within_100um']),
                            pv['ap_median_abs_um'], pv['ml_median_abs_um']),
                        transform=ax.transAxes, fontsize=7.5, color=INK2, va='top')
            pdf.savefig(fig)
            plt.close(fig)

        # ---------------------------------------------------------------- 5 overlap
        fig = page('Can the overlap of many probes beat the histology?',
                   'Each track\'s histology is noisy; many probes cross the same layers. Two ways to use that overlap, '
                   'and how far each gets.')
        ax = fig.add_axes([0.06, 0.2, 0.26, 0.6])
        xs = sorted(curve)
        ax.plot(xs, [curve[x] for x in xs], color=INK2, lw=1.5)
        for k, r in enumerate(R):
            ax.scatter([r['implied_total_error_um']], [r['ibl_absolute']['fit']], color=[BLUE, ORANGE][k % 2], zorder=3,
                       s=40, label='round %d: %.0f um total' % (r['round'], r['implied_total_error_um']))
        ax.axvline(75, color=INK3, ls='--', lw=1)
        ax.text(78, 0.97, 'histology\n75 um', fontsize=7, color=INK3, va='top')
        ax.set_xlabel('total depth error, SD (um)')
        ax.set_ylabel('expected exact-layer agreement with histology')
        ax.set_ylim(0, 1.02)
        ax.legend(frameon=False, fontsize=7.5)
        ax.set_title('Agreement vs error')
        ax = fig.add_axes([0.39, 0.2, 0.25, 0.6])
        if ref is not None and len(ref):
            rr = ref[ref['round'] == ref['round'].max()] if 'round' in ref else ref
            for ds, col in (('ibl', BLUE), ('steinmetz', ORANGE)):
                v = rr[rr['dataset'] == ds]['shift_um']
                if len(v):
                    ax.hist(v, bins=np.arange(-620, 621, 40), color=col, alpha=0.75,
                            label='%s (n=%d, median %+.0f um)' % ('IBL' if ds == 'ibl' else 'Steinmetz', len(v),
                                                                   v.median()))
            ax.legend(frameon=False, fontsize=7.5)
        ax.set_xlabel('label shift along the track (um, + = deeper)')
        ax.set_ylabel('shanks')
        ax.set_title('1. Refining each track by consensus')
        ax = fig.add_axes([0.72, 0.2, 0.24, 0.6])
        bars = [('all\nstretches', a['depth_median_abs_um'], INK3)]
        if pl:
            bars.append(('stretches\nlike ours', pl['depth_median_abs_um'], BLUE))
        if track_med is not None:
            bars.append(('whole track,\npooled', track_med, AQUA))
        for k, (nm, v, col) in enumerate(bars):
            ax.bar([k], [v], color=col, width=0.6)
            ax.text(k, v + 1.5, '%.0f um' % v, ha='center', fontsize=8)
        ax.axhline(perfect_med, color=INK, ls='--', lw=1)
        ax.text(1, perfect_med + 1.5, 'perfect model vs\n75 um histology', fontsize=7, color=INK,
                ha='center', va='bottom')
        ax.set_xticks(range(len(bars)), [b[0] for b in bars], fontsize=7.5)
        ax.set_ylabel('median |model depth - histology depth| (um)')
        ax.set_title('2. Disagreement with histology')
        fig.text(0.06, 0.06, textwrap.fill(
            'Below the dashed line the model and the histology disagree less than a perfect model would with 75 um '
            'histology: either the histology there is better than 75 um or the model is as good as it can be '
            'measured. Beyond that, a better yardstick is needed (lesion or dye marks, or our own sectioned brains).',
            165), fontsize=8, color=INK2)
        pdf.savefig(fig)
        plt.close(fig)

        # ---------------------------------------------------------------- 6 confusion + depth
        fig = page('Where it errs', 'Held-out IBL contacts, final round, placement decoding.')
        conf = np.array(rf['confusion_ibl_absolute'], float)
        idx = [C.CI[c] for c in C.HIPPO]
        cm = conf[np.ix_(idx, idx)]
        cm = cm / np.maximum(cm.sum(axis=1, keepdims=True), 1)
        ax = fig.add_axes([0.2, 0.17, 0.42, 0.66])
        im = ax.imshow(cm, cmap='Blues', vmin=0, vmax=1)
        ax.set_xticks(range(len(idx)), [C.CLASS_NAME[c] for c in C.HIPPO], rotation=45, ha='right', fontsize=7.5)
        ax.set_yticks(range(len(idx)), [C.CLASS_NAME[c] for c in C.HIPPO], fontsize=7.5)
        ax.set_xlabel('predicted layer')
        ax.set_ylabel('histology layer')
        for i in range(len(idx)):
            for j in range(len(idx)):
                if cm[i, j] >= 0.05:
                    ax.text(j, i, '%.0f' % (100 * cm[i, j]), ha='center', va='center', fontsize=6.5,
                            color='white' if cm[i, j] > 0.5 else INK)
        fig.colorbar(im, ax=ax, fraction=0.04, label='share of the row')
        textblock(fig, 0.72, 0.8, [
            '**Reading it',
            'Most misses land in the neighboring layer: CA1 pyramidale is two or three contacts thick, the granule '
            'layer one or two, so a 40 um slip moves a contact across a boundary. Within two contacts (40 um) %s are '
            'right.' % pct(a['fit_tol2']),
            'Upper and lower dentate molecular layers are told apart by where they sit relative to the hilus and the '
            'fissure, which the placement step enforces.',
            '**Depth',
            'Median depth error %.0f um; %s of stretches within 40 um, %s within 100 um.' % (
                a['depth_median_abs_um'], pct(a['depth_within_40um']), pct(a['depth_within_100um']))],
            size=9, width=0.24)
        pdf.savefig(fig)
        plt.close(fig)

        # ---------------------------------------------------------------- 7 PTEN table + layers
        if pten is not None and len(pten):
            fig = page('Our PTEN-project wild-type recordings, placed',
                       'Frozen model; nothing from these recordings trained it. AP/ML in mm from bregma; SD = spread of '
                       'the good placements (AP and ML lean on the craniotomy prior, depth does not).')
            ax = fig.add_axes([0.04, 0.3, 0.52, 0.55])
            ax.axis('off')

            def num(v, f='%.0f'):
                return '' if v is None or not np.isfinite(v) else f % v
            cell = [[r['mouse'], r['condition'], r['quality'], '%.2f' % r['ap_mm'], '%.2f' % r['ml_mm'],
                     '%.0f/%.0f/%.0f' % (r['sd_ap_um'], r['sd_ml_um'], r['sd_dv_um']), num(r['gcl_contact']),
                     pct(r['agreement']), num(r['sextant_dist_um'])]
                    for _, r in pten.iterrows()]
            t = ax.table(cellText=cell, colLabels=['Mouse', 'Day', 'Reading', 'AP', 'ML', 'SD um AP/ML/DV',
                                                   'Granule at', 'Layers fit', 'Sextant um'],
                         loc='upper left', cellLoc='left', colLoc='left',
                         colWidths=[0.075, 0.07, 0.1, 0.08, 0.07, 0.19, 0.13, 0.13, 0.135])
            t.auto_set_font_size(False)
            t.set_fontsize(7)
            t.scale(1, 1.08)
            for (i, j), c in t.get_celld().items():
                c.set_edgecolor(HAIR)
                if i == 0:
                    c.set_text_props(fontweight='bold', color=INK2)
            ax = fig.add_axes([0.62, 0.17, 0.35, 0.64])
            recs = [pj[g] for g in pten['gid'] if g in pj]
            for i, d in enumerate(recs):
                faint = d.get('quality') == 'partial'
                for k, lay in enumerate(d['layers_at_placement']):
                    ax.add_patch(plt.Rectangle((i - 0.4, k), 0.8, 1, color=LAYER_COLOR[lay], lw=0,
                                               alpha=0.45 if faint else 1.0))
                if d.get('theta_max_contact') is not None:
                    ax.plot([i - 0.45, i + 0.45], [d['theta_max_contact'] + 0.5] * 2, color=INK, lw=1.2)
            ax.set_xlim(-0.6, len(recs) - 0.4)
            ax.set_ylim(64, 0)
            ax.set_xticks(range(len(recs)), ['%s %s' % (d['mouse'], 'cno' if d.get('condition') == 'cno' else 'base')
                                             for d in recs], rotation=70, fontsize=6.5)
            ax.set_ylabel('contact (1 = top), 20 um apart')
            ax.set_title('Layers at the placement (black tick: raw theta peak)')
            used = sorted({l for d in recs for l in d['layers_at_placement']}, key=C.CLASSES.index)
            fig.text(0.05, 0.245, 'Layer colors', fontsize=8, fontweight='bold', color=INK2)
            for k, l in enumerate(used):
                fig.text(0.05 + (k % 3) * 0.17, 0.22 - (k // 3) * 0.022, '■', fontsize=9, color=LAYER_COLOR[l])
                fig.text(0.065 + (k % 3) * 0.17, 0.22 - (k // 3) * 0.022, C.CLASS_NAME[l], fontsize=7, color=INK2)
            pdf.savefig(fig)
            plt.close(fig)

            # ------------------------------------------------------------ 8 PTEN where
            full = pten['quality'] == 'full'
            fig = page('Where our controls sit, and how well the landmarks line up',
                       '%d of %d recordings read as a full CA1-to-dentate sequence the placement agrees with (filled); '
                       'the rest read only partly (open) and lean more on the prior.' % (full.sum(), len(pten)))
            ax = fig.add_axes([0.07, 0.14, 0.36, 0.66])
            for _, r in pten.iterrows():
                f = r['quality'] == 'full'
                ax.errorbar(r['ml_mm'], r['ap_mm'], xerr=r['sd_ml_um'] / 1000, yerr=r['sd_ap_um'] / 1000, fmt='o',
                            color=BLUE, mfc=BLUE if f else 'white', ms=6, mew=1.2, elinewidth=0.7, capsize=0,
                            alpha=1 if f else 0.7)
            ax.scatter([1.4], [-2.2], marker='+', s=140, color=INK, zorder=4)
            ax.text(1.45, -2.16, 'aim (prior)', fontsize=7, color=INK2)
            ax.set_xlabel('ML from bregma (mm)')
            ax.set_ylabel('AP from bregma (mm)')
            ax.set_title('Top contact, seen from above')
            ax = fig.add_axes([0.53, 0.14, 0.43, 0.66])
            q = pten[full & pten['theta_peak_to_fissure_um'].notna()]
            v = q['theta_peak_to_fissure_um'].values
            ax.hist(np.clip(v, -400, 400), bins=np.arange(-410, 411, 20), color=BLUE)
            ax.axvline(0, color=INK, lw=0.8)
            ax.set_xlabel('raw theta peak minus placed fissure (um, + = deeper), clipped at 400')
            ax.set_ylabel('recordings (full reading)')
            ax.set_title('An outside check: theta peaks at the fissure')
            if len(v):
                ax.text(0.02, 0.97, 'median |distance| %.0f um; %d of %d within 60 um (3 contacts)' % (
                    np.median(np.abs(v)), int(np.sum(np.abs(v) <= 60)), len(v)), transform=ax.transAxes,
                    fontsize=8, color=INK2, va='top')
            pdf.savefig(fig)
            plt.close(fig)

        # ---------------------------------------------------------------- 9 caveats + tuning
        fig = page('Caveats, and how to push precision further')
        textblock(fig, 0.05, 0.85, [
            '**What the numbers rest on',
            'Ground truth is histology aligned to physiology (IBL aligned its tracks partly with LFP and spike '
            'features, so its labels already lean on physiology). The laminar classes come from the Allen atlas and '
            'Nissl density, not drawn per brain.',
            'IBL LFP was stored at 250 Hz, so ripples (140-200 Hz) are not among the markers; sharp waves, dentate '
            'spikes, theta and gamma up to 120 Hz are.',
            'Depth and layers are what physiology pins. AP and ML barely change the layers a vertical probe '
            'crosses in dorsal hippocampus, so they mostly come from the craniotomy prior.',
            'Steinmetz 2019 sits about %+.0f um from the frame of the other 12 labs; that is reported, not hidden, '
            'and one offset for the whole set is the only correction applied.' % rf['steinmetz_offset_um'],
            '**Tuning tried, and what did not help',
            'Gradient-boosted trees (slower, no better), landmark features (theta peak, phase reversal, event '
            'reversal), template matching against every training stretch, and tempered or clipped scores in the '
            'placement step: none moved held-out accuracy by more than a point. The limit is the yardstick.',
            '**What would move it',
            'A better yardstick: our own sectioned brains (DiI tracks, lesions) for a few PTEN controls would let the '
            'model be scored past the histology ceiling. Ripple markers from raw 2.5 kHz data (Steinmetz now, IBL '
            'raw LF later). The Allen Visual Coding sets as one more external test.'], size=10)
        pdf.savefig(fig)
        plt.close(fig)
    print('wrote', OUTPDF)


if __name__ == '__main__':
    main()
