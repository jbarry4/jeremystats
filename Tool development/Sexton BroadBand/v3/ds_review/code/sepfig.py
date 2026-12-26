# -*- coding: utf-8 -*-
"""The DS separation figure (DS review, 2026-12-18): Sexton's layer call | all DSs | DS1 | DS2 (each DS minus its own
baseline, bad contacts filled) | each DS in the plane of its two sink positions | each DS on its own, grouped by type |
cells firing per type. Same look as the Miss check v2 main figure."""
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

import figs as F  # noqa: E402  (Miss check v2 colours and the layer strip)

C1, C2, C3 = '#d9822b', '#2f5d8a', '#9aa1a9'
TICKS = ([0, 15, 31, 47, 63], ['1', '16', '32', '48', '64'])


def _csd(ax, C, t, title, v, marks):
    ax.imshow(C, aspect='auto', cmap='RdBu_r', vmin=-v, vmax=v, extent=[t[0], t[-1], 63.5, -0.5],
              interpolation='nearest')
    ax.set_yticks(TICKS[0])
    ax.set_yticklabels(TICKS[1], fontsize=8)
    ax.set_xlabel('ms from the DS peak', fontsize=8)
    ax.tick_params(labelsize=8)
    ax.set_title(title, fontsize=9)
    for r, mk, col in marks:
        ax.plot([t[-1] + 4], [r], marker=mk, color=col, ms=7, clip_on=False)


def draw(rec, S, Z, path):
    call = rec.get('call') or ['other'] * 64
    g = S.get('geom') or {}
    marks = []
    if g.get('ok'):
        if g.get('sink_up') is not None:
            marks.append((g['sink_up'], 'v', 'navy'))
        marks.append((g['source'], 'o', 'darkred'))
        if g.get('sink_lo') is not None:
            marks.append((g['sink_lo'], '^', 'navy'))
    fig = plt.figure(figsize=(19, 7.4))
    gs = fig.add_gridspec(1, 7, width_ratios=[0.5, 1.7, 1.7, 1.7, 2.3, 3.0, 1.0], wspace=0.42)
    a0 = fig.add_subplot(gs[0])
    F.strip(a0, call, Z['bad'], S.get('lab_bad') or [], S.get('auto_bad') or [])
    a0.set_title("Sexton's layer call\nx = bad contact\n(black: lab list,\norange: found here)", fontsize=8)
    if 'csd_all' not in Z:
        ax = fig.add_subplot(gs[1:])
        ax.axis('off')
        ax.text(0.5, 0.5, S.get('verdict_why') or 'no DS reading', ha='center', va='center', fontsize=14)
    else:
        t = Z['t_ms']
        v = float(np.percentile(np.abs(Z['csd_all'][:, np.abs(t) <= 25]), 99)) or 1.0
        _csd(fig.add_subplot(gs[1]), Z['csd_all'], t, 'All DSs (%d)\neach minus its own baseline' % S.get('n_read', 0) if
             S.get('n_read') else 'All DSs', v, marks)
        for j, q in ((2, 1), (3, 2)):
            ax = fig.add_subplot(gs[j])
            k = 'csd_ds%d' % q
            if k in Z and S.get('split'):
                _csd(ax, Z[k], t, 'DS%d (%d)' % (q, S['n_ds%d' % q]), v, marks)
                ax.title.set_color(C1 if q == 1 else C2)
            else:
                ax.axis('off')
                ax.text(0.5, 0.5, 'not split' if q == 1 else '', ha='center', va='center', fontsize=11, color='#666666',
                        transform=ax.transAxes)
                if q == 1:
                    ax.set_title('DS1', fontsize=9)
        ax = fig.add_subplot(gs[4])
        if 'pos' in Z:
            P, ty = Z['pos'], Z['pos_type']
            dims = (S.get('split_info') or {}).get('dims') or []
            if len(dims) == 2:
                for q, col, lab in ((2, C2, 'DS2'), (3, C3, 'between (DS3)'), (1, C1, 'DS1')):
                    m = ty == q
                    ax.scatter(P[m, 0], P[m, 1], s=7, color=col, alpha=0.6, lw=0, label='%s %d' % (lab, m.sum()))
                med = (S.get('split_info') or {}).get('median_um')
                if med:
                    o1 = (S.get('split_info') or {}).get('out1', 1.3)
                    ax.axvline(o1 * med[0], color=C1, lw=0.8, ls='--')
                    ax.axhline(o1 * med[1], color=C1, lw=0.8, ls='--')
                    ax.text(o1 * med[0], ax.get_ylim()[1], ' DS1: past both lines', color=C1, fontsize=7, va='top')
                ax.set_xlabel('upper-blade sink, um from the source', fontsize=8)
                ax.set_ylabel('lower-blade sink, um from the source', fontsize=8)
                ax.legend(fontsize=7, loc='lower right', frameon=False)
            elif len(dims) == 1:
                d = 0 if dims[0] == 'upper' else 1
                bins = np.arange(0, 520, 20)
                for q, col, lab in ((2, C2, 'DS2'), (3, C3, 'DS3'), (1, C1, 'DS1')):
                    m = (ty == q) & np.isfinite(P[:, d])
                    if m.any():
                        ax.hist(P[m, d], bins=bins, color=col, alpha=0.7, label='%s %d' % (lab, m.sum()))
                ax.set_xlabel('%s-blade sink, um from the source' % dims[0], fontsize=8)
                ax.set_ylabel('DSs', fontsize=8)
                ax.legend(fontsize=7, frameon=False)
            si = S.get('separation_index')
            ax.set_title('Each DS by where its sinks sit%s' % ('' if si is None else '\nseparation index %.2f' % si),
                         fontsize=9)
            ax.tick_params(labelsize=8)
        else:
            ax.axis('off')
        ax = fig.add_subplot(gs[5])
        if 'peaks' in Z:
            pk, pt = Z['peaks'], Z['peaks_type']
            parts, labels = [], []
            for q in (1, 2, 3):
                m = pt == q
                if m.any():
                    if parts:
                        parts.append(np.full((3, 64), np.nan))
                    parts.append(pk[m])
                    labels.append('%s %d' % ({1: 'DS1', 2: 'DS2', 3: 'DS3'}[q], m.sum()))
            M = np.concatenate(parts, 0).T if parts else np.zeros((64, 1))
            vv = float(np.nanpercentile(np.abs(pk), 98)) or 1.0
            ax.imshow(M, aspect='auto', cmap='RdBu_r', vmin=-vv, vmax=vv, extent=[0, M.shape[1], 63.5, -0.5],
                      interpolation='nearest')
            ax.set_yticks(TICKS[0])
            ax.set_yticklabels(TICKS[1], fontsize=8)
            ax.set_xlabel('one column per DS, in time order within each type', fontsize=8)
            ax.set_title('Each DS on its own: the CSD at its peak\n' + '  |  '.join(labels), fontsize=9)
            ax.tick_params(labelsize=8)
        else:
            ax.axis('off')
        ax = fig.add_subplot(gs[6])
        bad = np.asarray(Z['bad'], bool)
        for k, col, lab in (('mua_all', '#333333', 'all'), ('mua_ds1', C1, 'DS1'), ('mua_ds2', C2, 'DS2')):
            if k in Z and (k == 'mua_all' or S.get('split')):
                ax.plot(100 * np.where(bad, np.nan, Z[k]), np.arange(64), color=col, lw=1.2 if k == 'mua_all' else 1.0,
                        label=lab)
        ax.axvline(0, color='#bbbbbb', lw=0.8)
        ax.set_ylim(63.5, -0.5)
        ax.set_yticks(TICKS[0])
        ax.set_yticklabels(TICKS[1], fontsize=8)
        ax.set_xlabel('% change', fontsize=8)
        ax.tick_params(labelsize=8)
        ax.set_title('Cells firing\n0-25 ms after the DS', fontsize=9)
        ax.legend(fontsize=7, frameon=False, loc='lower right')
    sub = '%d clean DSs over %.0f min. %s: %s.' % (S.get('n_clean', 0), S.get('minutes', 0), S['verdict'],
                                                    S['verdict_why'])
    if S.get('split'):
        sub += '  DS1 %d, DS2 %d, between %d.' % (S['n_ds1'], S['n_ds2'], S['n_ds3'])
    why = (S.get('split_info') or {}).get('why')
    if why:
        sub += '\nDS1 vs DS2: ' + why + '.'
    fig.suptitle('%s\n%s' % (rec['name'], sub), fontsize=11, y=1.05)
    fig.savefig(path, dpi=100, bbox_inches='tight')
    plt.close(fig)
