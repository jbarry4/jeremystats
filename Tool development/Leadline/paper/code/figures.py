# -*- coding: utf-8 -*-
"""Figures of the Leadline paper, from the saved results only (nothing is recomputed here).

    python paper/code/figures.py

Inputs (read only): E:\\Sexton Data\\Leadline\\paper\\*.json (sg.paper on the VACC), the lab comparison
(Sexton Global v2/lab/results), the v5 lab check (E:\\Sexton Data\\v5\\lab_check), the package regression
(review/results/regression.json and E:\\Sexton Data\\Leadline\\regress). Outputs: paper/figures/*.png and *.pdf.
House rules: light figures, depth on the vertical axis, CSD sinks blue, panel headings state the finding, no lab
layer labels, no genotypes.
"""
import json
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt                   # noqa: E402
import numpy as np                                # noqa: E402
from matplotlib.patches import FancyBboxPatch     # noqa: E402
import matplotlib.patheffects as pe               # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))                      # Leadline/
OUT = os.path.join(ROOT, 'paper', 'figures')
PAPER = r'E:\Sexton Data\Leadline\paper'
REG = {'L3': r'E:\Sexton Data\Leadline\leadline_regress_v101',   # package readings, bundle 1.0.1
       'L3s': r'E:\Sexton Data\Leadline\leadline_regress_v110'}[os.environ.get('LEADLINE_RELEASE', 'L3')]
V5LAB = r'E:\Sexton Data\v5\lab_check'
LABRES = os.path.join(os.path.dirname(ROOT), 'Sexton Global', 'v2', 'lab', 'results')
os.makedirs(OUT, exist_ok=True)

plt.rcParams.update({
    'font.family': 'Arial', 'font.size': 7, 'axes.titlesize': 7, 'axes.labelsize': 7, 'xtick.labelsize': 6.5,
    'ytick.labelsize': 6.5, 'legend.fontsize': 6.5, 'legend.frameon': False, 'axes.spines.top': False,
    'axes.spines.right': False, 'axes.linewidth': 0.6, 'xtick.major.width': 0.6, 'ytick.major.width': 0.6,
    'xtick.major.size': 2.5, 'ytick.major.size': 2.5, 'savefig.dpi': 300, 'pdf.fonttype': 42,
    'axes.edgecolor': '#52514e', 'xtick.color': '#52514e', 'ytick.color': '#52514e', 'axes.labelcolor': '#0b0b0b',
    'text.color': '#0b0b0b'})
MM = 1 / 25.4
INK, SUB, GRID = '#0b0b0b', '#52514e', '#e4e3df'
COL = {'fused': '#2a78d6', 'line': '#eb6834', 'net': '#1baf7a', 'plan': '#8a8984', 'blind': '#6250d6',
       'L3': '#8a8984', 'L3s': '#2a78d6', 'gap': '#eb6834', 'ref': '#c9c8c2'}
SINK = '#1f4fbf'          # CSD sinks are blue
DIV_COLOR = {'Isocortex': '#70FF71', 'OLF': '#9AD2BD', 'HPF': '#7ED04B', 'CTXsp': '#8ADA87', 'STR': '#98D6F9',
             'PAL': '#8599CC', 'TH': '#FF7080', 'HY': '#E64438', 'MB': '#FF64FF', 'P': '#FF9B88', 'MY': '#FF9BCD',
             'CB': '#F0F080', 'fiber tracts': '#CCCCCC', 'VS': '#AAAAAA', 'outside': '#FFFFFF'}
HPC_COLOR = {'CA1': '#4C9F70', 'upper blade': '#2F5D8A', 'hilus': '#C98A1B', 'lower blade': '#a9c9e8',
             'CA3': '#8A6BB8', 'cortex': '#D9D9D9', 'white matter': '#F2F2F2', 'other': '#FFFFFF'}
HPF_REGION_COLOR = {'CA1': '#4C9F70', 'DG': '#4f86bd', 'CA3': '#8A6BB8', 'CA2': '#8A6BB8'}


def _dark(hexcolor):
    r, g, b = (int(hexcolor.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.45


def cell_color(div, region):
    """Brain strips: hippocampal regions in the Hippocampus column's colors, everything else by division."""
    if div == 'HPF':
        return HPF_REGION_COLOR.get(region, '#9BC59D')
    return DIV_COLOR.get(div, '#fff')


DIVS = ['Isocortex', 'OLF', 'HPF', 'CTXsp', 'STR', 'PAL', 'TH', 'HY', 'MB', 'P', 'MY', 'CB']


def J(*p):
    f = os.path.join(*p)
    if not os.path.exists(f):
        return None
    with open(f, encoding='utf-8') as fh:
        return json.load(fh)


def head(ax, letter, text, x=None):
    """Panel letter and heading (the heading states the finding)."""
    lines = text.split('\n')
    first = (r'$\mathbf{%s}$   ' % letter if letter else '') + lines[0]
    ax.set_title('\n'.join([first] + ['      ' + l if letter else l for l in lines[1:]]), loc='left', fontsize=7,
                 pad=5, color=INK)


def save(fig, name):
    for ext in ('png', 'pdf'):
        fig.savefig(os.path.join(OUT, '%s.%s' % (name, ext)), bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print('wrote', name)


def ci_dot(ax, x, v, lo, hi, color, hollow=False, size=16):
    ax.plot([x, x], [lo * 100, hi * 100], color=color, lw=1.1, solid_capstyle='round', zorder=2)
    ax.scatter([x], [v * 100], s=size, color='white' if hollow else color, edgecolor=color, lw=1.0, zorder=3)


RELEASE = os.environ.get('LEADLINE_RELEASE', 'L3')          # the Brain network the package ships (paper_numbers)
STATS = J(PAPER, 'stats.json' if RELEASE == 'L3' else 'stats_%s.json' % RELEASE)


# ------------------------------------------------------------------ figure 1: the tool
def strips(ax, key, title, show_labels=True, short=False):
    """One lab recording read by Leadline: Brain division (fused), the atlas on the planned track, the hippocampal
    regions, and the DS sink rows of the lab's own DS reading (blue). Depth increases downward."""
    R = J(REG, key, 'leadline_result.json')
    S5 = J(V5LAB, 'summary_v3.json') or {}
    if R is None:
        ax.text(0.5, 0.5, 'reading not found', ha='center', transform=ax.transAxes)
        return
    S = R['shanks'][0]
    b = S['brain']
    top = max(x['height_um'] for x in b['bins']) + 20
    cols = [('Brain', [(top - x['height_um'], cell_color(x['division'], x['region']),
                        x['region'] if x['division'] == 'HPF' else x['division']) for x in b['bins']], 40.0)]
    if b.get('tracks'):
        t = b['tracks'][0]
        cols.append(('Atlas on track', [(top - x['height_um'], cell_color(d, r), r if d == 'HPF' else d) for x, d, r in
                                        zip(b['bins'], t['atlas_division_top_down'], t['atlas_region_top_down'])],
                     40.0))
    h = S.get('hippocampus') or {}
    if h.get('regions'):
        tops = max(h['rows_height_um'])
        cols.append(('Hippocampus', [(tops - y + 10, HPC_COLOR.get(r, '#fff'), r) for y, r in
                                     zip(h['rows_height_um'], h['regions'])], 20.0))
    w = 1.0
    for j, (name, cells, step) in enumerate(cols):
        x0 = j * (w + 0.35)
        last = None
        for (d, c, lab) in cells:
            ax.add_patch(plt.Rectangle((x0, d - step / 2), w, step, facecolor=c, edgecolor='none'))
        # labels at the middle of each run
        runs = []
        for (d, c, lab) in cells:
            if runs and runs[-1][0] == lab:
                runs[-1][2] = d
            else:
                runs.append([lab, d, d])
        if show_labels:
            colof = {lab: c for (d, c, lab) in cells}
            for lab, a, bb in runs:
                if bb - a >= 60:
                    ax.text(x0 + w / 2, (a + bb) / 2, lab, ha='center', va='center', fontsize=5.5,
                            color='white' if _dark(colof.get(lab, '#fff')) else INK)
        nm = {'Brain': 'Brain', 'Atlas on track': 'Atlas', 'Hippocampus': 'Hippo-\ncampus'}.get(name, name) if short \
            else name
        ax.text(x0 + w / 2, -60, nm, ha='center', va='bottom', fontsize=5.6 if short else 6, color=SUB)
        last = x0
    ds = (S5.get(key) or {}).get('ds', {}).get('rows') or {}
    for k in ('up', 'lo'):
        if ds.get(k) is not None:
            d = float(ds[k]) * 20.0 + 10.0
            ax.plot([-0.25, last + w + 0.25], [d, d], color=SINK, lw=1.1, ls='-', zorder=4,
                    path_effects=[pe.Stroke(linewidth=2.6, foreground='white'), pe.Normal()])
    ax.set_xlim(-0.4, last + w + 0.4)
    ax.set_ylim(1300, -80)
    ax.set_xticks([])
    ax.set_ylabel('Depth below the top contact (µm)')
    ax.spines['bottom'].set_visible(False)
    ax.set_title(title, loc='left', fontsize=7, pad=12)


def fig1():
    fig = plt.figure(figsize=(183 * MM, 95 * MM))
    ax = fig.add_axes([0.0, 0.08, 0.50, 0.84])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis('off')
    ax.text(0, 101, 'a', fontsize=8.5, fontweight='bold', va='bottom')
    ax.text(4, 101, 'One reading: recording, probe and plan in; regions, track and layers out', fontsize=7,
            va='bottom')
    boxes = [
        (2, 72, 28, 20, 'Recording', 'SpikeGLX, Open Ephys,\nNeuralynx, NWB, .npy,\n.dat; neo, SpikeInterface'),
        (36, 72, 28, 20, 'Probe layout', 'from the file, a catalog,\nprobeinterface, Kilosort\nor CSV'),
        (70, 72, 28, 20, 'Craniotomy plan', 'AP, ML, depth, tilts,\nor CCF tip and entry;\noptional'),
        (2, 40, 42, 22, 'Leadline Brain', 'LF and spike-band features per\n40 µm bin; 5 networks; track\nsearch '
                                          'through the Allen CCF;\nfused, calibrated division'),
        (56, 40, 42, 22, 'Leadline Hippocampus', 'where Brain finds the hippocampus:\n144 windows, 50 networks,\n'
                                                 'layer-order decoder; CA1\nstrata and dentate blades'),
        (14, 8, 72, 22, 'Outputs', 'channels.csv: division, region, CCF point, layer per channel;\nIBL channel_locations; '
                                   'report.html; every input, setting\nand model checksum in leadline_result.json')]
    for x, y, w, h, t, s in boxes:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.6,rounding_size=2.5', facecolor='#f4f7fb',
                                    edgecolor='#9db8d9', lw=0.7))
        ax.text(x + 2, y + h - 3, t, fontsize=7, fontweight='bold', va='top', color='#1f4f86')
        ax.text(x + 2, y + h - 8.5, s, fontsize=5.8, va='top', color=INK, linespacing=1.3)
    for x0, y0, x1, y1 in ((16, 71, 18, 63.5), (50, 71, 30, 63.5), (84, 71, 74, 63.5), (45, 51, 55, 51),
                           (23, 39, 38, 31), (77, 39, 62, 31)):
        ax.annotate('', xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle='-|>', color='#6b88ad', lw=0.8,
                                                                      shrinkA=0, shrinkB=0, mutation_scale=7))
    ax2 = fig.add_axes([0.60, 0.10, 0.36, 0.76])
    strips(ax2, 'pten_m26_s2', r'$\mathbf{b}$   Lab recording (H3 probe, 64 contacts): Brain, the atlas on the'
                               '\n      planned track and Hippocampus agree; both DS sinks (blue) sit in the dentate gyrus')
    save(fig, 'fig1_leadline')


# ------------------------------------------------------------------ figure 2: data
def fig2():
    cov = J(PAPER, 'coverage.json')
    if cov is None:
        return
    z = np.load(os.path.join(PAPER, 'coverage.npz'))
    names = {'ibl': 'IBL (12 labs)', 'allen_vbn': 'Allen Visual Behavior', 'openscope': 'Allen OpenScope',
             'shield': 'SHIELD', 'allen_vc': 'Allen Visual Coding', 'steinmetz': 'Steinmetz (UCL)',
             'pfcmap': 'PFC map'}
    src = sorted(cov['sources'], key=lambda k: -cov['sources'][k]['shanks'])
    fig, axs = plt.subplots(1, 4, figsize=(183 * MM, 58 * MM), gridspec_kw={'width_ratios': [1.0, 1.0, 1.5, 0.75]})
    ax = axs[0]
    y = np.arange(len(src))
    ax.barh(y, [cov['sources'][k]['shanks'] for k in src], color=COL['fused'], height=0.62)
    for i, k in enumerate(src):
        ax.text(cov['sources'][k]['shanks'] + 25, i, '%d mice' % cov['sources'][k]['mice'], va='center', fontsize=5.8,
                color=SUB)
    ax.set_yticks(y, [names.get(k, k) for k in src])
    ax.invert_yaxis()
    ax.set_xlabel('Shanks')
    ax.set_xlim(0, 1300)
    head(ax, 'a', '{:,} shanks, {} mice,\n7 public sources'.format(cov['n_shanks'], cov['n_mice']))
    ax = axs[1]
    dm = cov['div_mice']
    order = sorted(DIVS, key=lambda d: -dm.get(d, 0))
    ax.barh(np.arange(len(order)), [dm.get(d, 0) for d in order], color=[DIV_COLOR[d] for d in order],
            edgecolor='#7d7c78', lw=0.4, height=0.7)
    ax.set_yticks(np.arange(len(order)), order)
    ax.invert_yaxis()
    ax.set_xlabel('Mice with the division on a shank')
    head(ax, 'b', 'Hindbrain, cerebellum, subplate\nand pallidum are sparse')
    ax = axs[2]
    S = z['sagittal'].T.astype(float)            # DV x AP
    ax.imshow(np.log10(S + 1), cmap='Blues', aspect='equal', extent=[0, 13.2, 8.0, 0], interpolation='nearest')
    ax.set_xlabel('AP in the CCF (mm, posterior to the right)')
    ax.set_ylabel('DV (mm)')
    head(ax, 'c', 'Recordings concentrate in visual cortex,\nhippocampus, thalamus and midbrain', x=-0.12)
    ax = axs[3]
    Cc = z['coronal'].T.astype(float)
    ax.imshow(np.log10(Cc + 1), cmap='Blues', aspect='equal', extent=[0, 5.8, 8.0, 0], interpolation='nearest')
    ax.set_xlabel('Distance from midline (mm)')
    head(ax, 'd', 'Both hemispheres,\nfolded', x=-0.2)
    fig.tight_layout(w_pad=1.2)
    save(fig, 'fig2_data')


# ------------------------------------------------------------------ figure 3: Leadline Brain accuracy
def fig3():
    if STATS is None:
        return
    sp = STATS['splits']
    fig = plt.figure(figsize=(183 * MM, 112 * MM))
    gs = fig.add_gridspec(2, 3, height_ratios=[1, 1], width_ratios=[1.25, 1.25, 1.0], hspace=1.1, wspace=0.45)
    ax = fig.add_subplot(gs[0, 0])
    groups = [('folds1to4', 'Development\nfolds 1-4\n314 mice'), ('labs', 'Each IBL\nlab held out\n156 mice'),
              ('ucl', 'UCL lab\nheld out\n10 mice')]
    kinds = [('plan', 'Plan only'), ('net', 'Network'), ('line', 'Atlas on track'), ('fused', 'Fused')]
    for g, (key, lab) in enumerate(groups):
        for k, (kind, _) in enumerate(kinds):
            r = sp[key].get('planned_' + kind)
            if r:
                ci_dot(ax, g + (k - 1.5) * 0.17, r['accuracy'], *r['accuracy_ci'], COL[kind])
        r = sp[key].get('blind_fused')
        if r:
            ci_dot(ax, g + 2.6 * 0.17, r['accuracy'], *r['accuracy_ci'], COL['blind'], hollow=True)
    ax.set_xticks(range(3), [l for _, l in groups])
    ax.set_ylabel('Bins with the right division (%)')
    ax.set_ylim(50, 92)
    ax.grid(axis='y', color=GRID, lw=0.5)
    ax.set_axisbelow(True)
    hs = [plt.Line2D([], [], marker='o', ls='', color=COL[k], ms=3.5, label=l) for k, l in kinds]
    hs.append(plt.Line2D([], [], marker='o', ls='', mfc='white', mec=COL['blind'], ms=3.5, label='Fused, no plan'))
    ax.legend(handles=hs, loc='upper center', ncol=3, bbox_to_anchor=(0.5, -0.33), handletextpad=0.2,
              columnspacing=0.8)
    head(ax, 'a', 'Fused calls beat the plan alone by\n9 to 20 points (95% CI by mouse)')
    ax = fig.add_subplot(gs[0, 1])
    f = sp['folds1to4']['planned_fused']
    order = sorted(DIVS, key=lambda d: -f['recall'][d])
    for i, d in enumerate(order):
        lo, hi = f['recall_ci'][d]
        ax.plot([i, i], [lo * 100, hi * 100], color=COL['fused'], lw=1.1)
        ax.scatter([i], [f['recall'][d] * 100], s=14, color=COL['fused'], zorder=3)
    ax.set_xticks(range(len(order)), order, rotation=55, ha='right')
    ax.set_ylabel('Recall, fused with a plan (%)')
    ax.set_ylim(40, 95)
    ax.grid(axis='y', color=GRID, lw=0.5)
    ax.set_axisbelow(True)
    head(ax, 'b', 'All 12 divisions reach %d%% or more; sparse\nones carry the widest intervals (folds 1-4)'
         % int(min(f['recall'][d] for d in DIVS) * 100))
    ax = fig.add_subplot(gs[0, 2])
    for mode, c in (('planned', COL['fused']), ('blind', COL['blind'])):
        nv = sp['folds1to4'][mode + '_novelty']['bins']
        xs = np.arange(len(nv))
        ax.plot(xs, [b['accuracy'] * 100 for b in nv], '-o', color=c, ms=3, lw=1,
                mfc=c if mode == 'planned' else 'white', label='With a plan' if mode == 'planned' else 'No plan')
        if mode == 'planned':
            for x_, b in zip(xs, nv):
                ax.text(x_, b['accuracy'] * 100 + 2.2, '%d' % b['shanks'], ha='center', fontsize=5.5, color=SUB)
    ax.set_xticks(range(5), ['<50', '50-\n100', '100-\n200', '200-\n400', '400-\n800'])
    ax.set_xlabel('Distance to the nearest training track (µm)')
    ax.set_ylabel('Right division (%)')
    ax.set_ylim(35, 95)
    ax.legend(loc='lower left')
    head(ax, 'c', 'Accuracy drops 16 points on shanks\nover 100 µm from any training track')
    ax = fig.add_subplot(gs[1, 0])
    cal = sp['folds1to4']['planned_calibration']
    for k, c, lab in (('raw', COL['plan'], 'Raw'), ('scaled', COL['fused'], 'T = 2')):
        bb = [b for b in cal[k]['bins'] if b['n'] >= 50]
        ax.plot([b['confidence'] * 100 for b in bb], [b['accuracy'] * 100 for b in bb], '-o', color=c, ms=2.8, lw=1,
                label='%s (ECE %.3f)' % (lab, cal[k]['ece']))
    ax.plot([0, 100], [0, 100], color=SUB, lw=0.6, ls='--')
    ax.set_xlim(15, 100)
    ax.set_ylim(15, 100)
    ax.set_xlabel('Stated probability of the call (%)')
    ax.set_ylabel('Calls that are right (%)')
    ax.legend(loc='lower right')
    head(ax, 'd', 'Raw probabilities are overconfident;\none temperature from fold 0 fixes them')
    ax = fig.add_subplot(gs[1, 1])
    nb = sp['folds1to4']['planned_near_boundary']
    xs = [40, 80, 120, 200]
    ax.plot(xs, [nb['within_%d_um' % x] * 100 for x in xs], '-o', color=COL['fused'], ms=3, lw=1)
    for x in xs:
        ax.text(x, nb['within_%d_um' % x] * 100 + 3, '%.0f%%' % (nb['within_%d_um' % x] * 100), ha='center',
                fontsize=5.8, color=SUB)
    ax.set_xlabel('Distance from a wrong bin to the nearest bin\nof the called division (µm)')
    ax.set_ylabel('Wrong bins within that distance (%)')
    ax.set_ylim(0, 60)
    ax.set_xticks(xs)
    ax.text(200, 8, '%.0f%% call a division the\nshank never enters' % (nb['called_class_absent_from_shank'] * 100),
            ha='right', fontsize=5.8, color=SUB)
    head(ax, 'e', 'Half of the errors sit within 200 µm of\nthe right boundary ({:,} wrong bins)'.format(nb['wrong_bins']))
    ax = fig.add_subplot(gs[1, 2])
    tr = sp['folds1to4']['tracks']
    rows = [('Plan only', tr['plan_only'], COL['plan']), ('Planned search', tr['planned'], COL['fused']),
            ('Blind search', tr['blind'], COL['blind'])]
    for i, (lab, r, c) in enumerate(rows):
        m = r['mean_bin_um']
        ax.plot([m['q25'], m['q75']], [i, i], color=c, lw=3, solid_capstyle='butt', alpha=0.45)
        ax.scatter([m['median']], [i], color=c, s=16, zorder=3)
        ax.text(m['q75'] + 25, i, '%.0f µm' % m['median'], va='center', fontsize=5.8, color=SUB)
    ax.set_yticks(range(3), [r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xlabel('Mean distance of the bins from\nthe true track (µm; median, IQR)')
    ax.set_xlim(0, 1500)
    head(ax, 'f', 'The search halves the plan\'s error\n(%d%% of shanks closer than the plan)' %
         round(tr['planned_beats_plan_share'] * 100), x=-0.42)
    save(fig, 'fig3_brain')


# ------------------------------------------------------------------ figure 4: probes and plans
def fig4():
    e3 = J(PAPER, 'emulate_L3_v3.json') or J(PAPER, 'emulate_L3_v2.json')
    es = J(PAPER, 'emulate_L3s_v2.json') or J(PAPER, 'emulate_L3s.json')
    pl = J(PAPER, 'plans.json' if RELEASE == 'L3' else 'plans_%s.json' % RELEASE)
    fig = plt.figure(figsize=(183 * MM, 118 * MM))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.45, 1.0], hspace=0.95, wspace=0.42)
    # a: spans and spacing
    ax = fig.add_subplot(gs[0, 0])
    sets = [('span640', '0.64 mm\nspan'), ('span1280', '1.28 mm'), ('span2560', '2.56 mm'),
            ('pitch50', '50 µm\nspacing'), ('pitch100', '100 µm')]
    P = e3['pooled'] if e3 else {}
    Q = es['pooled'] if es else {}
    w = 0.2
    for i, (k, lab) in enumerate(sets):
        g = k + 'g' if k.startswith('pitch') else k
        bars = [(P.get(k + '_fullref'), COL['ref']), (P.get(k), COL['L3']),
                (P.get(g) if k.startswith('pitch') else None, COL['gap']), (Q.get(g), COL['L3s'])]
        for j, (r, c) in enumerate(bars):
            if r:
                x = i + (j - 1.5) * w
                ax.bar(x, r['accuracy'] * 100, width=w * 0.92, color=c)
                if j in (1, 3):
                    ax.text(x, r['accuracy'] * 100 + 1, '%.0f' % (r['accuracy'] * 100), ha='center', fontsize=5.2)
    ax.set_xticks(range(len(sets)), [l for _, l in sets])
    ax.set_ylabel('Bins with the right division,\nnetwork only (%)')
    ax.set_ylim(40, 90)
    hs = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (COL['ref'], COL['L3'], COL['gap'], COL['L3s'])]
    labs = ['Same bins, whole shank', 'Short or sparse probe, first network', 'Gaps kept as missing rows',
            'Retrained on short and sparse views (L3s, released)']
    ax.legend(hs, labs, loc='upper center', bbox_to_anchor=(0.5, -0.3), ncol=2, fontsize=5.8)
    head(ax, 'a', 'Short and sparse probes cost accuracy; keeping gaps and\nretraining on such views recovers most of it',
         x=-0.1)
    # b: what the recording carries
    ax = fig.add_subplot(gs[0, 1])
    conds = [('full', 'All\ninputs'), ('nosort', 'No\nsort'), ('lfonly', 'LF\nonly'),
             ('lfonly_span640', 'LF only\n0.64 mm'), ('lfonly_pitch100g', 'LF only\n100 µm')]
    for i, (k, lab) in enumerate(conds):
        for j, (src, c) in enumerate(((P, COL['L3']), (Q, COL['L3s']))):
            r = src.get(k)
            if r:
                x = i + (j - 0.5) * 0.36
                ax.bar(x, r['accuracy'] * 100, width=0.33, color=c)
                ax.text(x, r['accuracy'] * 100 + 1, '%.0f' % (r['accuracy'] * 100), ha='center', fontsize=5.2)
    ax.set_xticks(range(len(conds)), [l for _, l in conds])
    ax.set_ylim(40, 90)
    ax.set_ylabel('Right division, network only (%)')
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=COL['L3']), plt.Rectangle((0, 0), 1, 1, color=COL['L3s'])],
              ['First network (L3)', 'Retrained, released (L3s)'], loc='upper center', bbox_to_anchor=(0.5, -0.3), ncol=2,
              fontsize=5.8)
    head(ax, 'b', 'No sort costs 1 point, no spike band 3;\nshort LF-only probes need the retrained network', x=-0.2)
    # c: plan quality
    ax = fig.add_subplot(gs[1, 0])
    if pl:
        V = pl['variants']
        xs = {'p0': 0, 'p250': 250, 'fuse': 500, 'p1000': 1000}
        for kind, c, lab in (('fused', COL['fused'], 'Fused'), ('plan', COL['plan'], 'Plan only')):
            pts = sorted((xs[v], V[v][kind]) for v in xs if v in V and isinstance(V[v], dict) and kind in V[v])
            if pts:
                ax.plot([p[0] for p in pts], [p[1]['accuracy'] * 100 for p in pts], '-o', color=c, ms=3, lw=1,
                        label=lab)
                for x_, r in pts:
                    if r.get('accuracy_ci'):
                        ax.plot([x_, x_], [r['accuracy_ci'][0] * 100, r['accuracy_ci'][1] * 100], color=c, lw=0.9)
            if 'p500d10' in V and isinstance(V['p500d10'], dict) and kind in V['p500d10']:
                r = V['p500d10'][kind]
                ax.scatter([560], [r['accuracy'] * 100], marker='D', s=12, color='white', edgecolor=c, zorder=3)
        ax.set_xticks([0, 250, 500, 1000])
        ax.legend(loc='lower left')
        ax.text(600, 88, 'diamonds: 500 µm\nand 10 degrees', fontsize=5.5, color=SUB, va='top')
    else:
        ax.text(0.5, 0.5, 'plan variants pending', transform=ax.transAxes, ha='center', color=SUB)
    ax.set_xlabel('Plan error: tip moved (µm)\n(tilt 0, 2.5, 5 and 5 degrees)')
    ax.set_ylabel('Bins with the right division (%)')
    ax.set_ylim(40, 92)
    head(ax, 'c', 'The fused call barely moves as the plan gets worse;\nthe plan alone falls from 79% to 45% (folds 1-4)')
    # d: search tip error against plan tip error
    ax = fig.add_subplot(gs[1, 1])
    if pl:
        V = pl['variants']
        xs = [(v, x) for v, x in (('p0', 0), ('p250', 250), ('fuse', 500), ('p1000', 1000)) if v in V]
        ax.plot([0, 1000], [0, 1000], color=COL['plan'], lw=1, ls='--', label='Plan only')
        for v, x_ in xs:
            m = V[v]['tracks']['tip_um']
            ax.plot([x_, x_], [m['q25'], m['q75']], color=COL['fused'], lw=2.5, alpha=0.45, solid_capstyle='butt')
        ax.plot([x for _, x in xs], [V[v]['tracks']['tip_um']['median'] for v, _ in xs], '-o', color=COL['fused'],
                ms=3, lw=1, label='Planned search (median, IQR)')
        if 'p500d10' in V:
            m = V['p500d10']['tracks']['tip_um']
            ax.scatter([560], [m['median']], marker='D', s=12, color='white', edgecolor=COL['fused'], zorder=3)
        ax.set_xticks([0, 250, 500, 1000])
        ax.set_xlim(-60, 1060)
        ax.set_ylim(0, 1050)
        ax.set_xlabel('Plan tip error (µm)')
        ax.set_ylabel('Tip error after search (µm)')
        ax.legend(loc='upper left', fontsize=5.8)
    head(ax, 'd', 'The search helps once the plan is off by\nmore than about 250 µm', x=-0.3)
    save(fig, 'fig4_probes_plans')


# ------------------------------------------------------------------ figure 5: Leadline Hippocampus
def fig5():
    # Sexton v5 results, 10 seeds, report half (v5/README.md, STATUS.md ticks 7 and 8; memory sexton-v5-program)
    prot = ['Known labs', 'IBL lab\nheld out', 'Allen\nheld out']
    std_layers = [82.4, 69.5, 79.1]
    std_regions = [88.5, 79.5, 86.3]
    span_before = [65.8, 35.9, 60.9]
    span_after = [76.7, 61.2, 74.7]
    span_after_reg = [84.4, 74.7, 83.5]
    fig, axs = plt.subplots(1, 3, figsize=(183 * MM, 58 * MM), gridspec_kw={'width_ratios': [1.1, 1.1, 0.9]})
    ax = axs[0]
    x = np.arange(3)
    ax.bar(x - 0.17, std_layers, 0.32, color=COL['fused'], label='Layers')
    ax.bar(x + 0.17, std_regions, 0.32, color=COL['line'], label='Regions (CA1, blades, hilus, CA3)')
    ax.axhline(85.5, color=SUB, lw=0.6, ls='--', zorder=0)
    ax.text(2.55, 85.5, 'IBL experts\nvs each other\n85.5', fontsize=5.4, color=SUB, va='center', ha='left')
    ax.set_xlim(-0.5, 2.5)
    for i in range(3):
        ax.text(i - 0.17, std_layers[i] - 3, '%.1f' % std_layers[i], ha='center', va='top', fontsize=5.4, color='white')
        ax.text(i + 0.17, std_regions[i] - 3, '%.1f' % std_regions[i], ha='center', va='top', fontsize=5.4, color='white')
    ax.set_xticks(x, prot)
    ax.set_ylim(0, 104)
    ax.set_ylabel('Within one contact (%)')
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.3), ncol=2, fontsize=5.8)
    head(ax, 'a', 'Layers within one contact: 70-82%,\nnear the experts\' own agreement')
    ax = axs[1]
    ax.bar(x - 0.26, span_before, 0.24, color=COL['plan'], label='Before span training (layers)')
    ax.bar(x, span_after, 0.24, color=COL['fused'], label='After (layers)')
    ax.bar(x + 0.26, span_after_reg, 0.24, color=COL['line'], label='After (regions)')
    for i in range(3):
        for dx, v in ((-0.26, span_before[i]), (0, span_after[i]), (0.26, span_after_reg[i])):
            ax.text(i + dx, v + 1, '%.0f' % v, ha='center', fontsize=5.6)
    ax.set_xticks(x, prot)
    ax.set_ylim(0, 100)
    ax.set_ylabel('Within one contact,\n0.64 mm spans (%)')
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.3), ncol=2, fontsize=5.8)
    head(ax, 'b', 'Training on short spans fixed the collapse\non probes that cover 0.64 mm')
    ax = axs[2]
    vals = [('Earlier model (v3)', 37), ('Before span training', 33), ('Leadline Hippocampus', 47)]
    ax.barh(range(3), [v for _, v in vals], color=[COL['plan'], COL['plan'], COL['fused']], height=0.6)
    for i, (_, v) in enumerate(vals):
        ax.text(v + 0.8, i, '%d of 61' % v, va='center', fontsize=5.8)
    ax.set_yticks(range(3), [l for l, _ in vals])
    ax.invert_yaxis()
    ax.set_xlim(0, 61)
    ax.set_xlabel('Lab recordings with a dentate blade\nat both DS sinks (of 61)')
    head(ax, 'c', 'On the lab\'s own probes, both blades\nland at the DS sinks in 47 of 61', x=-0.62)
    fig.tight_layout(w_pad=1.4)
    save(fig, 'fig5_hippocampus')


# ------------------------------------------------------------------ figure 6: lab recordings
def fig6():
    T = J(LABRES, 'lab_compare_%s_pspl.json' % RELEASE)
    TL = J(LABRES, 'lab_compare_leadline.json' if RELEASE == 'L3' else 'lab_compare_leadline_%s.json' % RELEASE)
    if T is None:
        return
    groups = [('KCNT1 2026', 'KCNT1 line\n2026'), ('PTEN 2023-25', 'PTEN line\n2023-25'),
              ('KCNT1 2023-25', 'KCNT1 line\n2023-25')]
    fig = plt.figure(figsize=(183 * MM, 150 * MM))
    gs = fig.add_gridspec(2, 6, height_ratios=[1.0, 1.15], hspace=0.95, wspace=1.1)
    ax = fig.add_subplot(gs[0, :4])
    series = [('global_dg_both', 'Brain network alone', COL['net'], T),
              ('global_dg_both', 'Leadline Brain (fused, as released)', COL['fused'], TL),
              ('track_dg_both', 'Atlas on the planned track', COL['line'], T),
              ('v5_both_blades', 'Leadline Hippocampus (matching blade)', COL['blind'], T)]
    series = [x for x in series if x[3] is not None]
    w = 0.8 / len(series)
    for g, (key, lab) in enumerate(groups):
        n = T['table'][key]['hits']
        for j, (f, name, c, src) in enumerate(series):
            v = src['table'][key][f]
            x = g + (j - (len(series) - 1) / 2) * w
            ax.bar(x, v / n * 100, w * 0.9, color=c, label=name if g == 0 else None)
            ax.text(x, v / n * 100 + 1.5, str(v), ha='center', fontsize=5.4)
    ax.set_xticks(range(3), ['%s\n(%d with DSs)' % (l, T['table'][k]['hits']) for k, l in groups])
    ax.set_ylim(0, 110)
    ax.set_ylabel('Recordings with the dentate gyrus\nat both DS sinks (%)')
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.36), ncol=2, fontsize=5.8)
    a_all = (TL or T)['table']['all']
    head(ax, 'a', 'Physiological check on %d lab recordings with DSs: Brain %d, Hippocampus %d;\n'
                  'both models do well on the recent recordings, less well on older ones of one line'
         % (T['table']['all']['hits'], a_all['global_dg_both'], T['table']['all']['v5_both_blades']))
    rows = (TL or T)['recordings']
    ax = fig.add_subplot(gs[0, 4:])
    meds = []
    for g, (key, lab) in enumerate(groups):
        proj, era = key.split()
        v = [r['agree_v5'] * 100 for r in rows if r['project'] == proj and r['era'] == era and r.get('agree_v5')]
        xs = g + (np.random.default_rng(g).random(len(v)) - 0.5) * 0.35
        ax.scatter(xs, v, s=6, color=COL['fused'], alpha=0.7, lw=0)
        ax.plot([g - 0.25, g + 0.25], [np.median(v)] * 2, color=INK, lw=1.0)
        meds.append(np.median(v))
    ax.set_xticks(range(3), [l for _, l in groups])
    ax.set_ylim(0, 102)
    ax.set_ylabel('Contacts on which the two\nmodels agree (%)')
    head(ax, 'b', 'The two models agree on a median\n%.0f%% of contacts' % (100 * (TL or T)['table']['all']['agree_v5_median']))
    ex = []
    for key, _ in groups:
        proj, era = key.split()
        cand = [r for r in rows if r['project'] == proj and r['era'] == era and r.get('verdict') == 'Hit'
                and r.get('dg_both') and r.get('agree_v5') is not None]
        if cand:
            ex.append(sorted(cand, key=lambda r: -r['agree_v5'])[len(cand) // 2]['key'])
    for i, key in enumerate(ex[:3]):
        ax = fig.add_subplot(gs[1, 2 * i:2 * i + 2])
        strips(ax, key, groups[i][1].replace('\n', ', '), show_labels=False, short=True)
        if i:
            ax.set_ylabel('')
    hs = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (HPF_REGION_COLOR['CA1'], HPF_REGION_COLOR['DG'],
                                                         HPC_COLOR['upper blade'], HPC_COLOR['hilus'],
                                                         HPC_COLOR['lower blade'], HPF_REGION_COLOR['CA3'])]
    fig.legend(hs, ['CA1', 'Dentate gyrus (Brain, atlas)', 'Upper blade', 'Hilus', 'Lower blade', 'CA3'],
               loc='lower center', ncol=6, fontsize=5.8, bbox_to_anchor=(0.5, -0.02))
    fig.text(0.07, 0.47, r'$\mathbf{c}$   One typical recording per group (median agreement); DS sinks in blue',
             fontsize=7)
    save(fig, 'fig6_lab')


# ------------------------------------------------------------------ extended data
def ed_tables():
    L = J(PAPER, 'leak.json')
    G = J(PAPER, 'gbm.json')
    reg = J(ROOT, 'review', 'results', 'regression.json')
    fig = plt.figure(figsize=(183 * MM, 125 * MM))
    gsp = fig.add_gridspec(2, 2, height_ratios=[0.9, 1.0], hspace=0.55, wspace=0.75)
    axs = [fig.add_subplot(gsp[0, :]), fig.add_subplot(gsp[1, 0]), fig.add_subplot(gsp[1, 1])]
    ax = axs[0]
    ax.axis('off')
    if L:
        rows = [['Shanks audited', '%d' % L['n_shanks']],
                ['Shanks without a mouse id', str(sum(v['unknown_mouse_shanks'] for v in L['sources'].values()))],
                ['Sessions with several mouse ids', str(L['sessions_with_several_mouse_ids'])],
                ['Sessions split across folds or the test line', str(L['sessions_split_across_folds_or_test'])],
                ['Session ids in several sources', str(len(L['session_ids_in_several_sources']))],
                ['Identical recordings under different mice', str(L['identical_features_different_mice'])],
                ['Identical recordings across the test line', str(L['identical_features_across_test_line'])],
                ['Sealed test shanks (IBL 43, Visual Behavior 49, Visual Coding 5), never scored', '97'],
                ['Test-side shanks of sets added later (OpenScope 41, SHIELD 42, PFC map 4), excluded, never scored',
                 '87']]
        tb = ax.table(cellText=rows, colLabels=['Check', 'Count'], loc='upper left', cellLoc='left',
                      colWidths=[0.82, 0.12])
        tb.auto_set_font_size(False)
        tb.set_fontsize(6)
        for (r, c), cell in tb.get_celld().items():
            cell.set_edgecolor(GRID)
            cell.set_height(0.095)
            if r == 0:
                cell.set_text_props(fontweight='bold')
    head(ax, 'a', 'Leakage audit: no mouse, session or recording\ncrosses a fold or the test line', x=0.0)
    ax = axs[1]
    if G:
        P = G['pooled']
        items = [('gbm_ctx0_tau0', 'Boosted trees, bin alone'), ('gbm_ctx2_tau0', 'Boosted trees, +-2 bins'),
                 ('net_tau0', 'Network'), ('fused_planned', 'Fused, with plan')]
        vals = {k: P[k]['accuracy'] * 100 for k, _ in items}
        # the network and the fused call as released (the trees do not depend on the network)
        er = J(PAPER, 'emulate_%s_v3.json' % RELEASE) or J(PAPER, 'emulate_%s_v2.json' % RELEASE)
        if er and 'full' in er['pooled']:
            vals['net_tau0'] = er['pooled']['full']['accuracy'] * 100
        if STATS:
            vals['fused_planned'] = STATS['splits']['folds1to4']['planned_fused']['accuracy'] * 100
        for i, (k, lab) in enumerate(items):
            v = vals[k]
            ax.barh(i, v, color=COL['fused'] if k == 'fused_planned' else (COL['net'] if k == 'net_tau0' else
                                                                          COL['plan']), height=0.6)
            ax.text(v + 0.5, i, '%.1f' % v, va='center', fontsize=5.8)
        ax.set_yticks(range(len(items)), [l for _, l in items])
        ax.invert_yaxis()
        ax.set_xlim(50, 90)
        ax.set_xlabel('Bins with the right division (%), folds 1-4')
    head(ax, 'b', 'The network beats boosted trees on\nthe same features', x=-0.62)
    ax = axs[2]
    if reg:
        rr = reg['rows']
        d0 = [r['division_agree'] * 100 for r in rr if r.get('division_agree') is not None and not r.get('gap_bins')]
        d1 = [r['division_agree'] * 100 for r in rr if r.get('division_agree') is not None and r.get('gap_bins')]
        la = [r['layer_agree'] * 100 for r in rr if r.get('layer_agree') is not None]
        rng = np.random.default_rng(3)
        for i, (v, c) in enumerate(((d0, COL['fused']), (d1, COL['line']), (la, COL['blind']))):
            xs = i + (rng.random(len(v)) - 0.5) * 0.35
            ax.scatter(xs, v, s=6, color=c, alpha=0.75, lw=0)
            ax.text(i, 103, 'n = %d' % len(v), ha='center', fontsize=5.6, color=SUB)
        ax.set_xticks([0, 1, 2], ['Brain,\nno gaps', 'Brain, gaps\nkept missing', 'Hippo-\ncampus'])
        ax.set_ylabel('Calls identical to the research code (%)')
        ax.set_ylim(50, 107)
    head(ax, 'c', 'The package reproduces the research code;\ngaps now kept as missing rows explain the rest', x=-0.3)
    save(fig, 'ed1_audit_baseline_regression')


def ed_sources():
    if STATS is None:
        return
    f = STATS['splits']['folds1to4']
    names = {'ibl': 'IBL', 'allen_vbn': 'Allen VBN', 'openscope': 'OpenScope', 'shield': 'SHIELD',
             'allen_vc': 'Allen VC', 'steinmetz': 'Steinmetz'}
    src = [s for s in names if s in f['planned_fused_by_source']]
    fig, axs = plt.subplots(1, 2, figsize=(183 * MM, 55 * MM), gridspec_kw={'width_ratios': [1.3, 1]})
    ax = axs[0]
    w = 0.2
    for j, (k, c, lab) in enumerate((('planned_plan', COL['plan'], 'Plan only'), ('planned_net', COL['net'], 'Network'),
                                     ('planned_fused', COL['fused'], 'Fused'), ('blind_fused', COL['blind'],
                                                                                 'Fused, no plan'))):
        ax.bar(np.arange(len(src)) + (j - 1.5) * w, [f[k + '_by_source'][s]['accuracy'] * 100 for s in src], w * 0.92,
               color=c, label=lab)
    ax.set_xticks(range(len(src)), [names[s] for s in src])
    ax.set_ylim(40, 95)
    ax.set_ylabel('Bins with the right division (%)')
    ax.legend(ncol=4, loc='upper left', fontsize=5.8)
    head(ax, 'a', 'IBL recordings, which reach the most divisions, are the hardest (folds 1-4)', x=-0.1)
    ax = axs[1]
    vals = [('First version, no landmarks', 79.8), ('Second version, no landmarks (L0)', 80.4), ('Second version, unit landmarks (L3)', 80.7)]
    ax.barh(range(3), [v for _, v in vals], color=[COL['plan'], COL['plan'], COL['fused']], height=0.6)
    for i, (_, v) in enumerate(vals):
        ax.text(v + 0.1, i, '%.1f' % v, va='center', fontsize=5.8)
    ax.set_yticks(range(3), [l for l, _ in vals])
    ax.invert_yaxis()
    ax.set_xlim(76, 82)
    ax.set_xlabel('Fused accuracy with a plan, folds 1-4 (%)')
    head(ax, 'b', '46 literature landmarks add 0.3 points,\nwithin retraining noise', x=-0.75)
    fig.tight_layout(w_pad=1.5)
    save(fig, 'ed2_sources_landmarks')


def ed_formats():
    rows = [['SpikeGLX (.bin + .meta)', 'built in', 'yes', 'Neuropixels 1.0, 2.0 (1 and 4 shanks), NHP'],
            ['Open Ephys binary / legacy', 'built in', 'Neuropixels', 'any probe with a layout'],
            ['Neuralynx .ncs', 'built in', 'no', 'Cambridge NeuroTech, NeuroNexus, custom'],
            ['NWB 2 (ElectricalSeries)', 'built in (h5py)', 'rel_x, rel_y', 'any'],
            ['.npy, .dat/.bin with sidecar', 'built in', 'no', 'any'],
            ['Intan, Blackrock, Plexon, Spike2,\nTDT, Axon, EDF, BrainVision, MCS', 'neo (optional, untested)', 'no',
             'any'],
            ['SpikeInterface recording', 'SpikeInterface (optional,\nuntested)', 'when attached', 'any']]
    fig = plt.figure(figsize=(183 * MM, 150 * MM))
    gs = fig.add_gridspec(2, 2, height_ratios=[0.62, 1.0], width_ratios=[1.0, 0.85], hspace=0.12, wspace=0.08)
    ax = fig.add_subplot(gs[0, :])
    ax.axis('off')
    tb = ax.table(cellText=rows, colLabels=['Recording format', 'Reader', 'Layout in file',
                                            'Probes seen in practice'], loc='upper left', cellLoc='left',
                  colWidths=[0.28, 0.19, 0.15, 0.38])
    tb.auto_set_font_size(False)
    tb.set_fontsize(6.2)
    for (r, c), cell in tb.get_celld().items():
        cell.set_edgecolor(GRID)
        cell.set_height(0.105 if r not in (6, 7) else 0.15)
        if r == 0:
            cell.set_text_props(fontweight='bold')
    head(ax, 'a', 'Inputs Leadline reads (every built-in reader is tested on synthetic files)')
    png = os.path.join(OUT, 'gui_page.png')
    ax = fig.add_subplot(gs[1, 0])
    ax.axis('off')
    if os.path.exists(png):
        ax.imshow(plt.imread(png))
    head(ax, 'b', 'The local page: recording, probe, plan, read')
    ax = fig.add_subplot(gs[1, 1])
    ax.axis('off')
    txt = ('Probe layouts: catalog (Neuropixels 1.0 and 2.0,\nCambridge NeuroTech H3, NeuroNexus A1x16,\n'
           'A1x32, A4x8, A4x16, Buzsaki 32 and 64,\nlinear:N:PITCH), probeinterface JSON and\nlibrary, Kilosort '
           'chanMap.mat, CSV, SpikeGLX\n.meta, Open Ephys settings.xml.\n\n'
           'Plans: AP, ML, depth below the surface or tip\nDV, tilts; or CCF tip and entry from Pinpoint,\n'
           'HERBS, brainreg or SHARP-Track.\n\n'
           'Command line:\n'
           '  leadline check run_g0_t0.imec0.lf.bin\n'
           '  leadline read run_g0_t0.imec0.lf.bin \\\n'
           '      --ap -2.0 --ml 1.6 --depth 3.8 --out m1\n'
           '  leadline batch recordings.csv --out results\n\n'
           'Cluster: one Slurm array task per row,\n'
           '  leadline batch list.csv --index $SLURM_ARRAY_TASK_ID\n'
           'Apptainer and Docker recipes; LEADLINE_MODELS\npoints at an unpacked model bundle.\n\n'
           'Python:\n  leadline.read(path, plan={"ap_mm": -2.0,\n                      "ml_mm": 1.6})')
    ax.text(0.02, 0.98, txt, va='top', ha='left', fontsize=5.6, family='monospace', linespacing=1.35,
            transform=ax.transAxes)
    head(ax, 'c', 'The same reading from the shell, a cluster or Python')
    save(fig, 'ed3_formats')


if __name__ == '__main__':
    which = sys.argv[1:] or ['fig1', 'fig2', 'fig3', 'fig4', 'fig5', 'fig6', 'ed_tables', 'ed_sources', 'ed_formats']
    for name in which:
        try:
            globals()[name]()
        except Exception as e:  # noqa: BLE001
            import traceback
            print('FAILED', name, type(e).__name__, e)
            traceback.print_exc()
