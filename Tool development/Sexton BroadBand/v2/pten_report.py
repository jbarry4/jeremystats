# -*- coding: utf-8 -*-
"""One PDF page per PTEN control baseline recording, for an informal look with
the PI. Nothing here is an accuracy claim: these recordings have no histology.

    python -I pten_report.py [--model-dir <RUNS>/final] [--all-days]

Each page: the recording's own depth profiles with the landmarks found in it;
the layer the model reads at every contact and the layers at its placement;
the placement drawn on a coronal slice of the laminar atlas; a landmark table
(where each landmark was seen, where its lamina falls at the placement, how
far apart against the spread measured on public probes); warnings.
"""
import argparse
import json
import os
import sys
import textwrap
import time

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths as P  # noqa: E402
import common as C  # noqa: E402
import pten_place as PP  # noqa: E402

INK, INK2, INK3, HAIR = '#0b0b0b', '#52514e', '#898781', '#e1e0d9'
LAYER_COLOR = {'ctx': '#cfcdc6', 'wm': '#e7e5df', 'alv': '#b9b6ad', 'ca1so': '#9cc59c', 'ca1sp': '#3f7f3f',
               'ca1sr': '#7fb07f', 'ca1slm': '#bcd9bc', 'ml_up': '#d9a9bd', 'gcl': '#a34b7a', 'hil': '#7c5aa6',
               'ml_lo': '#e3c2cf', 'ca3': '#9a9a3a', 'ca2': '#3fa39b', 'sub': '#b98a4e', 'th': '#a8a49a',
               'other': '#f3f2ee'}
LM_NAME = {'rip': 'ripple layer', 'spw_sink': 'sharp-wave sink', 'theta_rev': 'theta reversal',
           'theta_max': 'theta maximum', 'hilus': 'DS hilus (Toothy pick)', 'ds_rev': 'DS reversal',
           'ds1_up': 'DS1 sink, upper blade', 'ds2_up': 'DS2 sink, upper blade', 'ds1_lo': 'DS1 sink, lower blade',
           'ds2_lo': 'DS2 sink, lower blade', 'sgam_max': 'slow-gamma CSD max', 'mgam_max': 'mid-gamma CSD max'}
LM_LAMINA = {'rip': 'CA1 pyramidale', 'spw_sink': 'CA1 radiatum', 'theta_rev': 'top of radiatum',
             'theta_max': 'fissure', 'hilus': 'hilus', 'ds_rev': 'granule layer (top)',
             'ds1_up': 'fissure (OML side)', 'ds2_up': 'granule layer (MML side)', 'ds1_lo': 'lower molecular',
             'ds2_lo': 'lower molecular', 'sgam_max': 'radiatum', 'mgam_max': 'fissure'}
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 8, 'axes.edgecolor': '#c3c2b7',
                     'axes.labelcolor': INK2, 'xtick.color': INK2, 'ytick.color': INK2, 'axes.titleweight': 'bold',
                     'axes.titlesize': 9, 'axes.spines.top': False, 'axes.spines.right': False})


def profiles(feat):
    z = np.load(feat, allow_pickle=False)
    names = [str(n) for n in z['names']]
    F = z['F']

    def col(n):
        return F[:, names.index(n)] if n in names else np.full(F.shape[0], np.nan)
    tp = z['theta_pow_th'] if 'theta_pow_th' in z.files else None
    rp = z['ripple_pow_nth'] if 'ripple_pow_nth' in z.files else None
    info = json.loads(str(z['info']))
    return {'theta': None if tp is None else np.log10(tp / np.nanmax(tp)),
            'ripple': None if rp is None else np.log10(rp / np.nanmax(rp)),
            'ds_lfp': col('ds_lfp'), 'ds_csd': col('ds_csd'), 'spw_csd': col('spw_csd'),
            'theta_cos': col('theta_cos_ref'), 'info': info}


def page(pdf, rec, prof, L, cfg):
    fig = plt.figure(figsize=(11, 8.5))
    pm = rec['placement']
    lm = rec['landmarks']
    title = 'PTEN control %s, %s day (%s)' % (rec['mouse'], 'baseline' if rec['condition'] == 'base' else
                                              rec['condition'], rec['gid'])
    fig.text(0.04, 0.955, title, fontsize=15, fontweight='bold', color=INK)
    sub = ('Reading: %s.  Placement: AP %.2f mm, ML %.2f mm from bregma, top contact at CCF DV %.0f um, tilts %.0f / %.0f deg '
           '(spread of near-best placements: AP %.0f, ML %.0f, DV %.0f um).  %d landmarks found; %d ripples and %d '
           'dentate spikes in %.0f min of awake LFP.' % (
               rec['quality'], pm['ap_mm'], pm['ml_mm'], pm['top_dv_um'], pm['tilt_ap_deg'], pm['tilt_ml_deg'],
               pm['sd_ap_um'], pm['sd_ml_um'], pm['sd_dv_um'], len(lm), rec['n_ripples'], rec['n_ds'],
               (rec.get('seconds') or 1200) / 60.0))
    if cfg.get('test_3d'):
        sub += ('  On public probes placed the same way, depth along the track landed a median %.0f um from histology '
                '(AP and ML mostly follow the craniotomy).' % cfg['test_3d'])
    for k, w in enumerate(textwrap.wrap(sub, 150)):
        fig.text(0.04, 0.925 - 0.018 * k, w, fontsize=8.5, color=INK2)
    y = np.arange(1, 65)
    # A: profiles
    ax = fig.add_axes([0.05, 0.17, 0.17, 0.67])
    for key, col, nm in (('theta', '#2a78d6', 'theta power (log, raw)'), ('ripple', '#eb6834', 'ripple power (log)')):
        v = prof[key]
        if v is not None:
            ax.plot(v[:64], y[:len(v[:64])], color=col, lw=1.4, label=nm)
    for key, col, nm in (('ds_lfp', '#7c5aa6', 'DS LFP'), ('ds_csd', '#a34b7a', 'DS CSD'),
                         ('spw_csd', '#1baf7a', 'sharp-wave CSD')):
        v = prof[key]
        if np.isfinite(v).any():
            ax.plot(v[:64] - 3.0 if key != 'ds_lfp' else v[:64] - 1.5, y[:len(v[:64])], color=col, lw=1.0, label=nm)
    # landmark names beside the panel, pushed apart so none overlap, with a leader to the contact
    items = sorted(lm.items(), key=lambda t: t[1])
    ys = []
    for k, r in items:
        ys.append(max(float(r), ys[-1] + 1.9) if ys else float(r))
    if ys and ys[-1] > 64.0:  # slide the stack up if it ran off the bottom
        sh = ys[-1] - 64.0
        ys = [max(v - sh, 0.8 + 1.9 * i) for i, v in enumerate(ys)]
    for (k, r), yl in zip(items, ys):
        ax.axhline(r, color=INK3, lw=0.6, ls=':')
        ax.annotate(LM_NAME.get(k, k) + ' (%d)' % r, xy=(1.0, r), xycoords=('axes fraction', 'data'),
                    xytext=(1.04, yl), textcoords=('axes fraction', 'data'), fontsize=6, color=INK2, va='center',
                    arrowprops=dict(arrowstyle='-', color=INK3, lw=0.5, shrinkA=0, shrinkB=0))
    ax.set_ylim(64.5, 0.5)
    ax.set_ylabel('contact (1 = top), 20 um apart')
    ax.set_xlabel('relative units (curves offset)')
    ax.set_title('The recording itself')
    ax.legend(frameon=False, fontsize=6, loc='upper left', bbox_to_anchor=(-0.05, -0.09), ncol=2)
    # B: layer strips + probabilities
    ax = fig.add_axes([0.385, 0.17, 0.15, 0.67])
    read = rec['layers_read']
    at = rec['layers_at_placement']
    for i, (a_, b_) in enumerate(zip(read, at)):
        ax.add_patch(plt.Rectangle((0, i + 0.5), 0.9, 1, color=LAYER_COLOR[a_], lw=0))
        ax.add_patch(plt.Rectangle((1.1, i + 0.5), 0.9, 1, color=LAYER_COLOR[b_], lw=0))
    Pm = np.array(rec['probabilities'])
    hip = [C.CI[c] for c in ('ca1so', 'ca1sp', 'ca1sr', 'ca1slm', 'ml_up', 'gcl', 'hil', 'ml_lo')]
    ax.imshow(Pm[:, hip], extent=(2.2, 2.2 + 0.25 * len(hip), 64.5, 0.5), aspect='auto', cmap='Greys', vmin=0,
              vmax=1)
    ax.set_xlim(0, 2.3 + 0.25 * len(hip))
    ax.set_ylim(64.5, 0.5)
    ax.set_xticks([0.45, 1.55] + list(2.2 + 0.25 * np.arange(len(hip)) + 0.125),
                  ['read', 'placed'] + ['so', 'sp', 'sr', 'slm', 'mlU', 'gcl', 'hil', 'mlL'], fontsize=6, rotation=90)
    ax.set_title('Layers (agree %.0f%%)' % (100 * rec['agreement']))
    used = sorted(set(read) | set(at), key=C.CLASSES.index)
    for k, c in enumerate(used):
        fig.text(0.33 + (k % 2) * 0.125, 0.115 - (k // 2) * 0.015, '■ ' + C.CLASS_NAME[c], fontsize=6.5,
                 color=LAYER_COLOR[c] if c not in ('other', 'wm', 'ctx') else INK3)
    # C: coronal slice with the placed probe
    ax = fig.add_axes([0.6, 0.5, 0.37, 0.34])
    g = PP.GRID
    pts = np.array(rec['contacts_ccf_um'])
    ai = int(np.clip(round((pts[:, 0].mean() - g['ap'][0]) / g['um']), 0, L.shape[0] - 1))
    sl = L[ai]  # (DV, LR)
    cmap = ListedColormap([LAYER_COLOR[c] for c in C.CLASSES])
    ax.imshow(sl, cmap=cmap, vmin=0, vmax=len(C.CLASSES) - 1, origin='upper',
              extent=(g['lr'][0], g['lr'][1], g['dv'][1], g['dv'][0]), interpolation='nearest')
    ax.plot(pts[:, 2], pts[:, 1], color=INK, lw=1.5)
    ax.scatter(pts[::4, 2], pts[::4, 1], s=6, color=INK)
    ax.set_xlim(pts[:, 2].mean() - 1400, pts[:, 2].mean() + 1400)
    ax.set_ylim(pts[:, 1].max() + 700, pts[:, 1].min() - 700)
    ax.set_xlabel('CCF LR (um; midline 5,700)')
    ax.set_ylabel('CCF DV (um)')
    ax.set_title('Coronal slice at the placement (AP %.2f mm)' % pm['ap_mm'])
    # D: landmark table
    ax = fig.add_axes([0.585, 0.16, 0.39, 0.27])
    ax.axis('off')
    rows = []
    for k, v in sorted(rec['landmark_check'].items(), key=lambda t: t[1]['contact']):
        off = v['offset_um']
        rows.append([LM_NAME.get(k, k), str(v['contact']), '\n'.join(textwrap.wrap(LM_LAMINA.get(k, ''), 15)),
                     '' if v['lamina_contact'] is None else '%.0f' % v['lamina_contact'],
                     'absent' if off is None else '%+.0f' % off, '%.0f' % v['sd_um'],
                     '' if off is None else ('yes' if abs(off) <= v['sd_um'] else 'no')])
    if rows:
        t = ax.table(cellText=rows, colLabels=['Landmark', 'Seen at\ncontact', 'Its lamina', 'Lamina\ncontact',
                                               'Offset\n(um)', 'Public\nSD (um)', 'Within\none SD'],
                     loc='upper left', cellLoc='left', colLoc='left',
                     colWidths=[0.28, 0.1, 0.2, 0.1, 0.1, 0.11, 0.11])
        t.auto_set_font_size(False)
        t.set_fontsize(6.2)
        t.scale(1, 1.1)
        h0 = t[1, 0].get_height()
        for (i, j), c in t.get_celld().items():
            c.set_edgecolor(HAIR)
            if i == 0:
                c.set_text_props(fontweight='bold', color=INK2)
                c.set_height(2.0 * h0)
            elif rows[i - 1][2].count('\n'):
                c.set_height(h0 * (1 + 0.85 * rows[i - 1][2].count('\n')))
    warn = []
    if rec['quality'] != 'full':
        warn.append('Partial reading: the contacts do not read as both CA1 and dentate, or the reading and the '
                    'placement agree on fewer than 70% of contacts, or fewer than 4 landmarks were found.')
    if rec.get('bad_rows'):
        nb = rec['bad_rows']
        warn.append(('1 contact was bad or missing and was filled from its neighbors.' if nb == 1 else
                     '%d contacts were bad or missing and were filled from their neighbors.' % nb))
    if rec['theta_peak_to_fissure_um'] is not None and abs(rec['theta_peak_to_fissure_um']) > 100:
        warn.append('Theta peaks %.0f um from the placed fissure (expected within about 100).' %
                    rec['theta_peak_to_fissure_um'])
    if rec['ds_types'].get('sep', 0) and rec['ds_types']['sep'] < 1.5:
        warn.append('DS1 and DS2 did not separate (index %.2f); their sinks are not used.' % rec['ds_types']['sep'])
    if not warn:
        warn.append('No warnings.')
    y_w = 0.115
    if rows:  # start the warnings under the table, wherever its rows ended
        fig.canvas.draw()
        y_w = min(y_w, fig.transFigure.inverted().transform(t.get_window_extent().get_points())[0, 1] - 0.02)
    for k, w in enumerate(textwrap.wrap('Warnings: ' + ' '.join(warn), 85)):
        fig.text(0.59, y_w - 0.014 * k, w, fontsize=7, color=INK2)
    fig.text(0.96, 0.008, 'Sexton BroadBand v2 / PTEN controls for review / %s' % time.strftime('%Y-%m-%d'),
             ha='right', fontsize=6.5, color=INK3)
    pdf.savefig(fig)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model-dir', default=os.path.join(P.RUNS, 'final'))
    ap.add_argument('--all-days', action='store_true')
    a = ap.parse_args()
    cfg = json.load(open(os.path.join(a.model_dir, 'config.json')))
    L = PP.atlas_grid()
    cohort = json.load(open(os.path.join(P.V1, 'pten_ctl_cohort.json')))['recordings']
    if not a.all_days:
        cohort = [r for r in cohort if r['condition'] == 'base']
    out = os.path.join(P.OUTNET, 'PTEN_controls_baseline_v2.pdf')
    os.makedirs(P.OUTNET, exist_ok=True)
    with PdfPages(out) as pdf:
        for r in sorted(cohort, key=lambda x: int(x['mouse'][1:])):
            pj = os.path.join(a.model_dir, 'pten', r['gid'] + '.json')
            fe = os.path.join(P.FEATS, 'pten', r['gid'] + '.npz')
            if not (os.path.exists(pj) and os.path.exists(fe)):
                continue
            page(pdf, json.load(open(pj)), profiles(fe), L, cfg)
    print('wrote', out)


if __name__ == '__main__':
    main()
