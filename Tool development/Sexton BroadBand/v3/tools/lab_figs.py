# -*- coding: utf-8 -*-
"""Figures for the lab track (12-16), from the VACC's <root>/lab/*.json copied to v3/lab_results/:
  combine_<arm>.json  (tools/lab_combine.py), public_check.json (tools/lab_public_check.py),
  ds_blades.json (tools/ds_blades_eval.py); and v3/lab_ds_vs_curated.json (tools/ds_vs_curated.py).

    python tools/lab_figs.py  -> v3/lab_figs/*.png
"""
import json
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
RES = os.path.join(V3, 'lab_results')
OUT = os.path.join(V3, 'lab_figs')
INK, INK2, GRID = '#1f2a24', '#5b6b63', '#e3e8e5'
COL = {'base': '#8a9690', 'A': '#c9a227', 'B': '#2b6cb0', 'C': '#2f855a', 'prior': '#9b4dca'}
plt.rcParams.update({'font.size': 9, 'axes.edgecolor': INK2, 'axes.labelcolor': INK, 'xtick.color': INK2,
                     'ytick.color': INK2, 'axes.spines.top': False, 'axes.spines.right': False})


def load(name):
    p = os.path.join(RES, name)
    return json.load(open(p)) if os.path.exists(p) else None


def confusion():
    d = load('combine_base.json')
    if not d:
        return
    cls = ['ca1so', 'ca1sp', 'ca1sr', 'ca1slm', 'ml_up', 'gcl', 'hil', 'ml_lo', 'ca3', 'wm', 'th', 'other']
    nice = ['CA1 oriens', 'CA1 pyramidal', 'CA1 radiatum', 'CA1 lac.-mol.', 'molecular (upper)', 'granule', 'hilus',
            'molecular (lower)', 'CA3', 'white matter', 'thalamus', 'below / other']
    for key, title, fn in (('plain_v_path', 'Public model (L + reduced anchors) on our 24 WT', 'confusion_base.png'),):
        M = np.zeros((len(cls), len(cls)))
        tot = np.zeros(len(cls))
        for u in d['units']:
            for t, p in zip(u['truth'], u[key]):
                if t in cls:
                    tot[cls.index(t)] += 1  # every contact of the true layer, whatever it was called
                    if p in cls:
                        M[cls.index(t), cls.index(p)] += 1
        # each row is a share of ALL that layer's contacts (calls outside these 12, e.g. cortex, are left out of the
        # cells, not of the total: 12-16 fact-check)
        R = M / np.maximum(tot[:, None], 1)
        fig, ax = plt.subplots(figsize=(6.4, 5.4))
        ax.imshow(R, cmap='Greens', vmin=0, vmax=1)
        for i in range(len(cls)):
            for j in range(len(cls)):
                if M[i, j] > 0:
                    ax.text(j, i, '%d' % round(100 * R[i, j]), ha='center', va='center', fontsize=6.5,
                            color='white' if R[i, j] > 0.55 else INK)
        ax.set_xticks(range(len(cls)))
        ax.set_xticklabels(nice, rotation=60, ha='right', fontsize=7)
        ax.set_yticks(range(len(cls)))
        ax.set_yticklabels(nice, fontsize=7)
        ax.set_xlabel('called by the model')
        ax.set_ylabel("Sextant's layer (truth)")
        ax.set_title(title + '\n(% of each true layer\'s contacts; each mouse read by a model that never saw it)', fontsize=8.5)
        fig.tight_layout()
        fig.savefig(os.path.join(OUT, fn), dpi=220)
        plt.close(fig)


def arms():
    rows = []
    for arm, label in (('base', 'Public\nmodel'), ('A', 'Our lab\nonly (S)'),
                       ('B', 'Fine-tuned\non our lab'), ('C', 'Our lab +\npublic')):
        d = load('combine_%s.json' % arm)
        if d:
            rows.append((arm, label, d['pooled']))
    if not rows:
        return
    fig, axes = plt.subplots(1, 3, figsize=(10.5, 3.6))
    for ax, (k, ttl) in zip(axes, (('exact', 'Exact layer'), ('tol1', 'Within one contact'), ('dg_exact', 'Dentate contacts exact'))):
        x = np.arange(len(rows))
        for i, (arm, label, P) in enumerate(rows):
            v = P['plain_v'][k]
            ax.bar(i - 0.18, 100 * v, width=0.34, color=COL.get(arm, '#888'))
            ax.text(i - 0.18, 100 * v + 1, '%.0f' % (100 * v), ha='center', fontsize=7.5, color=INK)
            v2 = P['prior_v'][k]
            ax.bar(i + 0.18, 100 * v2, width=0.34, color=COL.get(arm, '#888'), alpha=0.55, hatch='//', edgecolor='white')
            ax.text(i + 0.18, 100 * v2 + 1, '%.0f' % (100 * v2), ha='center', fontsize=7.5, color=INK)
        ax.set_xticks(x)
        ax.set_xticklabels([r[1] for r in rows], fontsize=6.8)
        ax.set_ylim(0, 100)
        ax.set_title(ttl, fontsize=9)
        ax.yaxis.grid(True, color=GRID)
        ax.set_axisbelow(True)
    axes[0].set_ylabel('% of labelled contacts (24 WT, leave-mice-out)')
    fig.text(0.5, 0.005, 'Solid: the model\'s own call. Hatched: the same with the dentate-spike reading as a prior.',
             ha='center', fontsize=7.5, color=INK2)
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    fig.savefig(os.path.join(OUT, 'arms.png'), dpi=220)
    plt.close(fig)


def public():
    d = load('public_check.json')
    if not d:
        return
    R = d['runs']
    groups = [('Public model', ['r4_LancRed_f0'], COL['base']),
              ('Our lab added\nto the public', [k for k in R if k.startswith('lab_C_')], COL['C']),
              ('Fine-tuned on\nour lab only', [k for k in R if k.startswith('lab_B_')], COL['B']),
              ('Our lab only\n(S, from scratch)', [k for k in R if k.startswith('lab_A_')], COL['A'])]
    groups = [g for g in groups if g[1]]
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.5))
    for ax, (grp, ttl) in zip(axes, (('full', 'Full band (IBL, Allen VC)'), ('lfp', 'LFP only (VBN, OpenScope, SHIELD)'))):
        for i, (name, runs, c) in enumerate(groups):
            vals = [100 * R[r][grp]['tol1'] for r in runs]
            v = float(np.mean(vals))
            ax.bar(i, v, color=c, width=0.6)
            if len(vals) > 1:
                ax.plot([i] * len(vals), vals, 'o', color=INK, ms=3)
            ax.text(i, v + 2, '%.1f' % v, ha='center', fontsize=8, color=INK)
        ax.set_xticks(range(len(groups)))
        ax.set_xticklabels([g[0] for g in groups], fontsize=7.2)
        ax.set_ylim(0, 100)
        ax.set_title(ttl + ': within one contact', fontsize=8.5)
        ax.yaxis.grid(True, color=GRID)
        ax.set_axisbelow(True)
    axes[0].set_ylabel('% of contacts (114 public probes like ours,\nnever seen by any of these models)')
    fig.text(0.5, 0.005, 'Bars: mean over the fold models scored (dots: each one).', ha='center', fontsize=7.5, color=INK2)
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    fig.savefig(os.path.join(OUT, 'public_check.png'), dpi=220)
    plt.close(fig)


def prior_effect():
    d = load('combine_base.json')
    if not d:
        return
    P = d['pooled']
    items = [('Hilus called where\nthere is none\n(contacts)', P['plain_v']['hil_false_rows'], P['prior_v']['hil_false_rows'], False),
             ('Lower blade\'s molecular\nlayer found (%)', 100 * P['plain_v']['ml_lo_recall'], 100 * P['prior_v']['ml_lo_recall'], True),
             ('Dentate contacts\nexact (%)', 100 * P['plain_v']['dg_exact'], 100 * P['prior_v']['dg_exact'], True)]
    fig, axes = plt.subplots(1, 3, figsize=(8.8, 3.2))
    for ax, (ttl, a, b, pct) in zip(axes, items):
        ax.bar([0, 1], [a, b], color=[COL['base'], COL['prior']], width=0.6)
        for i, v in enumerate((a, b)):
            ax.text(i, v * 1.02 + 0.5, ('%.0f' % v), ha='center', fontsize=9, color=INK)
        ax.set_xticks([0, 1])
        ax.set_xticklabels(['Public model', 'With the\nDS reading'], fontsize=8)
        ax.set_title(ttl, fontsize=8.5)
        ax.yaxis.grid(True, color=GRID)
        ax.set_axisbelow(True)
        if pct:
            ax.set_ylim(0, 100)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, 'prior_effect.png'), dpi=220)
    plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    confusion()
    arms()
    public()
    prior_effect()
    print('figures ->', OUT, sorted(os.listdir(OUT)))


if __name__ == '__main__':
    main()
