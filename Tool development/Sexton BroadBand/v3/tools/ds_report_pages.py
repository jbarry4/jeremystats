# -*- coding: utf-8 -*-
"""The automated dentate-spike reading drawn like the lab's curated report (out/Final_Report_DS1_DS2.pdf), one panel per
PTEN control: every DS the reading kept (its CSD at the peak, sorted DS1 then DS2), the mean CSD per type, the sinks it
found, and Sextant's layers on the side. 12-16.

    python tools/ds_report_pages.py            (lab PC, the default Python; reads the Localizer's shards)
-> v3/lab_figs/ds_auto_<mouse>.png and ds_auto_all.png
"""
import json
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
sys.path.insert(0, V3)
sys.path.insert(0, HERE)
from sexton import dsblades as B  # noqa: E402
import ds_vs_curated as Q  # noqa: E402

OUT = os.path.join(V3, 'lab_figs')
CTL = ['m26', 'm61', 'm60', 'm21', 'm59', 'm22', 'm2']
NICE = {'ca1so': 'CA1 oriens', 'ca1sp': 'CA1 pyramidal', 'ca1sr': 'CA1 radiatum', 'ca1slm': 'CA1 lac.-mol.',
        'ml_up': 'molecular (upper)', 'gcl': 'granule', 'hil': 'hilus', 'ml_lo': 'molecular (lower)', 'ca3': 'CA3',
        'wm': 'white matter', 'alv': 'alveus', 'th': 'thalamus', 'other': 'below / other', 'sub': 'subiculum',
        'ctx': 'cortex', None: ''}


def layer_runs(T):
    runs, s = [], 0
    for i in range(1, len(T) + 1):
        if i == len(T) or T[i] != T[s]:
            runs.append((s, i - 1, T[s]))
            s = i
    return runs


def main():
    os.makedirs(OUT, exist_ok=True)
    LL = json.load(open(os.path.join(V3, 'lab_labels.json')))
    by_mouse = {r['mouse']: r for r in LL.values() if r['project'] == 'PTEN'}
    fig_all, axes = plt.subplots(1, len(CTL), figsize=(2.3 * len(CTL), 5.2), sharey=False)
    summary = []
    for k, mouse in enumerate(CTL):
        sd = Q.shard_of(mouse)
        if sd is None:
            continue
        acc, t0 = Q.run(sd)
        s = acc.summary()
        T = by_mouse[mouse]['layers']
        ax = axes[k]
        G = len(T)
        if s.get('ok'):
            sel = [i for i in range(len(acc.peaks))
                   if [int(acc.peaks[i][3]), int(acc.peaks[i][4])] in s['events']]
            C = B.csd(np.stack([acc.cols[i] for i in sel], 1), acc.pitch, acc.bad).T
            is1 = np.array(s.get('is_ds1') or [False] * len(C))
            order = np.r_[np.flatnonzero(is1), np.flatnonzero(~is1)]
            X = C[order]
            v = np.percentile(np.abs(X), 98)
            ax.imshow(X.T, aspect='auto', cmap='RdBu_r', vmin=-v, vmax=v, interpolation='nearest',
                      extent=[0, len(X), G - 0.5, -0.5])
            if is1.any():
                ax.axvspan(0, is1.sum(), ymin=1.0, ymax=1.04, color='#2b6cb0', clip_on=False)
            ax.axvspan(is1.sum(), len(X), ymin=1.0, ymax=1.04, color='#dd8a2e', clip_on=False)
            for r_, lab in ((s.get('sink_up'), 'upper sink'), (s.get('sink_lo'), 'lower sink')):
                if r_ is not None:
                    ax.axhline(r_, color='k', lw=0.8, ls='--')
            ttl = '%s\n%d DS (%d DS1)\n%s' % (mouse, len(X), int(is1.sum()),
                                              'both blades' if s.get('two_blades') else 'upper blade only')
        else:
            ttl = '%s\nno reading' % mouse
        runs = layer_runs(T)
        ax.set_yticks([(a + b) / 2 for a, b, _ in runs])
        ax.set_yticklabels([NICE.get(c, c) for *_, c in runs] if k == 0 else
                           [NICE.get(c, c)[:12] for *_, c in runs], fontsize=6)
        for a, b, c in runs:
            if c == 'gcl':
                ax.axhspan(a - 0.5, b + 0.5, xmin=0, xmax=0.03, color='#2f855a')
        ax.set_ylim(G - 0.5, -0.5)
        ax.set_title(ttl, fontsize=8)
        ax.set_xlabel('events', fontsize=7)
        ax.tick_params(axis='x', labelsize=6)
        summary.append({'mouse': mouse, 'two_blades': s.get('two_blades'), 'n': s.get('n_events'),
                        'ds1': s.get('ds1'), 'sink_up': s.get('sink_up'), 'sink_lo': s.get('sink_lo'),
                        'gcl_rows': [i for i, c in enumerate(T) if c == 'gcl']})
    fig_all.suptitle('Automated dentate-spike reading on the 7 PTEN controls: every DS\'s CSD at its peak (blue = sink), '
                     'sorted DS1 (blue bar) then DS2 (orange); dashed = the sinks it found; green tick = Sextant\'s '
                     'granule layer', fontsize=8)
    fig_all.tight_layout(rect=[0, 0, 1, 0.93])
    fig_all.savefig(os.path.join(OUT, 'ds_auto_all.png'), dpi=200)
    json.dump(summary, open(os.path.join(OUT, 'ds_auto_all.json'), 'w'), indent=1, default=str)
    print(json.dumps(summary, indent=0, default=str))


if __name__ == '__main__':
    main()
