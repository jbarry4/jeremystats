# -*- coding: utf-8 -*-
"""Build the interactive 3D coverage map (one self-contained HTML file).

    python -I heatmap.py [--out <html>]

Reads <Sexton Data>/catalogue/sites.parquet and the cached Allen CCFv3, and
writes the binned sites (sparse, per dataset, per grid), the atlas labels for
the slice view, surface meshes and probe tracks into template.html. All the
smoothing happens in the browser, so the per-dataset sigma, the dataset
choice, folding the hemispheres and the measure can change live.

Grids
  brain  whole brain at 100 um (132 x 80 x 114, AP x DV x LR)
  hpf    the hippocampal formation's bounding box (+250 um) at 50 um,
         symmetric about the midline so the hemispheres can be folded

Weights shipped per voxel (and summed in the browser)
  n    recording sites
  len  um of probe track the sites stand for (track length / sites)
  ctx  len x layer-context score (0.25-1: how many of CA1, CA2, CA3, DG-mo,
       DG-sg, DG-po, SUB/ProS the same shank crosses within 400 um)
"""
import argparse
import base64
import glob
import gzip
import json
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import atlas as atlasmod  # noqa: E402

ROOT = r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data'
CAT = os.path.join(ROOT, 'catalogue')
RAW = os.path.join(ROOT, 'raw')

DATASETS = [  # order = categorical slot order (fixed)
    ('ibl', 'IBL Brain-wide Map', 'Neuropixels; histology tracks aligned to physiology'),
    ('allen_vc', 'Allen Visual Coding', 'Neuropixels; optical tomography to CCF, refined by physiology'),
    ('allen_vbn', 'Allen Visual Behavior', 'Neuropixels; same pipeline as Visual Coding'),
    ('openscope', 'Allen OpenScope Vision2Hippocampus', 'DANDI 000690; NWB electrodes x/y/z'),
    ('steinmetz', 'Steinmetz et al. 2019', 'Neuropixels 3A; SHARP-Track refit, 88.7 um stated'),
    ('stringer', 'Stringer et al. 2019', 'eight-probe Neuropixels; histology'),
    ('barrylab', 'Barry Lab (Sextant estimate)',
     'PTEN- and KCNT1-project H3 recordings (64 ch, 20 um); placed by Sextant from their own physiology, no histology'),
    ('buzsaki', 'Buzsaki Lab (paper target + physiology)',
     'DANDI 000003 / 000552 / 000568, mouse; AP/ML from each paper\'s implant target, depth from the hilus '
     'reference or ripple layer; no histology'),
]
TIERS = ['Absolute', 'Accurate', 'About']
CTX_CLASSES = ['CA1', 'CA2', 'CA3', 'DG-mo', 'DG-sg', 'DG-po', 'SUB/ProS']
MAJOR = [  # slice-view underlay: Allen top-level divisions (Allen colors)
    ('Isocortex', 315), ('OLF', 698), ('CTXsp', 703), ('STR', 477), ('PAL', 803),
    ('TH', 549), ('HY', 1097), ('MB', 313), ('P', 771), ('MY', 354), ('CB', 512),
    ('fiber tracts', 1009), ('VS', 73)]
# Hippocampal classes. Allen paints every one of them the same green, so the map
# uses its own muted anatomy hues, kept clear of the blue (density) and orange
# (context) data ramps so the underlay never reads as data.
CLASS_COLORS = {
    'CA1': '#5f9e5f', 'CA2': '#3fa39b', 'CA3': '#9a9a3a', 'DG-mo': '#c77d9b', 'DG-sg': '#a34b7a',
    'DG-po': '#7c5aa6', 'DG': '#b06a8f', 'FC/IG': '#8a8a8a', 'SUB/ProS': '#b98a4e',
    'PRE/POST/PAR': '#8f7a5a', 'ENT': '#6f6f8f', 'HPF other': '#9a9a9a'}


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def b64gz(arr):
    return base64.b64encode(gzip.compress(np.ascontiguousarray(arr).tobytes(), 6)).decode('ascii')


# ------------------------------------------------------------- held LFP
def held_insertions():
    """{(dataset, insertion)} whose LFP is complete on disk under raw/."""
    held = set()
    for qp in glob.glob(os.path.join(HERE, 'queue_*.json')):
        for it in json.load(open(qp, 'rb')):
            if not it.get('insertion'):
                continue
            p = os.path.join(ROOT, it['dest'])
            if os.path.exists(p) and (not it.get('size') or os.path.getsize(p) == it['size']):
                for ins in str(it['insertion']).split('|'):
                    held.add((it['dataset'], ins))
    agg = r'E:\Sexton Data\raw\ibl\lfp_aggregates\lf_compressed_v05_a2p5_fine_all.h5'  # moved off netfiles 12-12
    if os.path.exists(agg):
        import h5py
        with h5py.File(agg, 'r') as h:
            for k in h.keys():
                held.add(('ibl', k))
    return held


# ------------------------------------------------------------- weights
def site_weights(df, A):
    """Per-site track length (um) and layer-context score."""
    df = df.copy()
    df['len_um'] = np.nan
    df['ctx'] = 0.0
    df['t_um'] = np.nan
    ctx_idx = {c: i for i, c in enumerate(CTX_CLASSES)}
    for key, g in df.groupby(['dataset', 'insertion'], sort=False):
        P = g[['ap', 'dv', 'lr']].to_numpy(float)
        if len(P) < 2:
            df.loc[g.index, 'len_um'] = 20.0
            continue
        c = P.mean(0)
        u, s, vt = np.linalg.svd(P - c, full_matrices=False)
        t = (P - c) @ vt[0]
        span = float(t.max() - t.min())
        L = max(span, 20.0) / len(P)
        df.loc[g.index, 'len_um'] = L
        df.loc[g.index, 't_um'] = t
        cls = g['hpf_class'].map(ctx_idx).fillna(-1).to_numpy(int)
        if (cls >= 0).any():
            order = np.argsort(t)
            ts, cs = t[order], cls[order]
            lo = np.searchsorted(ts, ts - 400.0, 'left')
            hi = np.searchsorted(ts, ts + 400.0, 'right')
            score = np.zeros(len(ts))
            for i in range(len(ts)):
                if cs[i] < 0:
                    continue
                w = cs[lo[i]:hi[i]]
                score[i] = min(len(set(w[w >= 0].tolist())), 4) / 4.0
            out = np.zeros(len(ts))
            out[order] = score
            df.loc[g.index, 'ctx'] = out
    return df


def bin_sparse(df, origin, res, shape):
    i = np.floor((df['ap'].to_numpy() - origin[0]) / res).astype(np.int64)
    j = np.floor((df['dv'].to_numpy() - origin[1]) / res).astype(np.int64)
    k = np.floor((df['lr'].to_numpy() - origin[2]) / res).astype(np.int64)
    ok = (i >= 0) & (i < shape[0]) & (j >= 0) & (j < shape[1]) & (k >= 0) & (k < shape[2])
    flat = (i[ok] * shape[1] + j[ok]) * shape[2] + k[ok]
    if not len(flat):
        return None
    u, inv = np.unique(flat, return_inverse=True)
    n = np.bincount(inv).astype(np.uint32)
    ln = np.bincount(inv, weights=df['len_um'].to_numpy()[ok]).astype(np.float32)
    cx = np.bincount(inv, weights=(df['len_um'] * df['ctx']).to_numpy()[ok]).astype(np.float32)
    return {'idx': b64gz(u.astype(np.uint32)), 'n': b64gz(n), 'len': b64gz(ln), 'ctx': b64gz(cx),
            'count': int(len(u))}


# ------------------------------------------------------------- atlas layers
def label_volume(A, origin, res, shape, major_ids):
    """uint8 labels at voxel centers: 1..len(CLASSES) hippocampal classes,
    then the major divisions, 0 outside the brain."""
    ap = origin[0] + (np.arange(shape[0]) + 0.5) * res
    dv = origin[1] + (np.arange(shape[1]) + 0.5) * res
    lr = origin[2] + (np.arange(shape[2]) + 0.5) * res
    ii = np.clip(np.round(ap / 25 - 0.5).astype(int), 0, A.ann.shape[0] - 1)
    jj = np.clip(np.round(dv / 25 - 0.5).astype(int), 0, A.ann.shape[1] - 1)
    kk = np.clip(np.round(lr / 25 - 0.5).astype(int), 0, A.ann.shape[2] - 1)
    sub = A.ann[np.ix_(ii, jj, kk)]
    ids = np.unique(sub)
    lut = np.zeros(len(ids), np.uint8)
    nC = len(A.cls_names)
    for n, sid in enumerate(ids):
        sid = int(sid)
        if sid == 0:
            continue
        ci = A.cls_of.get(sid, -1)
        if ci >= 0:
            lut[n] = 1 + ci
            continue
        path = A.s.get(sid, {'path': []})['path']
        lab = 0
        for m, mid in enumerate(major_ids):
            if mid in path:
                lab = 1 + nC + m
                break
        lut[n] = lab if lab else 1 + nC + len(major_ids)  # other grey matter
    return lut[np.searchsorted(ids, sub)]


def mesh_from_mask(mask, res, origin, smooth=1.0, step=1, level=0.5):
    from scipy.ndimage import gaussian_filter
    from skimage.measure import marching_cubes
    m = gaussian_filter(mask.astype(np.float32), smooth)
    if m.max() < level:
        return None
    pad = np.pad(m, 1)
    v, f, _, _ = marching_cubes(pad, level, step_size=step)
    v = (v - 1 + 0.5) * res + np.array(origin)  # voxel centers -> um (AP, DV, LR)
    return {'v': b64gz(np.round(v).astype(np.float32)), 'f': b64gz(f.astype(np.uint32)),
            'nv': int(len(v)), 'nf': int(len(f))}


def hexcol(A, sid):
    c = A.s.get(sid, {}).get('color') or '888888'
    return '#' + c


def main():
    ap_ = argparse.ArgumentParser()
    ap_.add_argument('--out', default=os.path.join(ROOT, 'heatmap', 'sexton_coverage_map.html'))
    a = ap_.parse_args()
    A = atlasmod.Atlas()
    df = pd.read_parquet(os.path.join(CAT, 'sites.parquet'))
    df = df[df['in_brain']].copy()
    log('sites in brain', len(df))
    held = held_insertions()
    df['held'] = [((d, i) in held) or d in ('barrylab', 'buzsaki')
                  for d, i in zip(df['dataset'], df['insertion'])]
    log('held LFP insertions', len(held))
    df = site_weights(df, A)

    sub = A.ann[::2, ::2, ::2]  # 50 um is plenty for a bounding box
    ids = np.unique(sub)
    is_h = np.array([A.cls_of.get(int(s), -1) >= 0 for s in ids])
    hp = np.argwhere(is_h[np.searchsorted(ids, sub)])
    lo = hp.min(0) * 50.0 - 250
    hi = (hp.max(0) + 1) * 50.0 + 250
    half = max(atlasmod.MIDLINE_LR - lo[2], hi[2] - atlasmod.MIDLINE_LR)
    half = np.ceil(half / 50.0) * 50.0
    lo[2], hi[2] = atlasmod.MIDLINE_LR - half, atlasmod.MIDLINE_LR + half
    lo[:2] = np.floor(lo[:2] / 50.0) * 50.0
    hi[:2] = np.ceil(hi[:2] / 50.0) * 50.0
    grids = {
        'brain': {'res': 100.0, 'origin': [0.0, 0.0, 0.0], 'shape': [132, 80, 114]},
        'hpf': {'res': 50.0, 'origin': [float(x) for x in lo],
                'shape': [int(round((hi[d] - lo[d]) / 50.0)) for d in range(3)]},
    }
    major_ids = [m[1] for m in MAJOR]
    present = [d for d in DATASETS if d[0] in set(df['dataset'])]
    data = {'made': time.strftime('%Y-%m-%d %H:%M'), 'grids': {}, 'datasets': [],
            'classes': A.cls_names, 'major': [m[0] for m in MAJOR],
            'class_colors': [CLASS_COLORS[c] for c in A.cls_names],
            'major_colors': [hexcol(A, m[1]) for m in MAJOR], 'ctx_classes': CTX_CLASSES}

    for gname, g in grids.items():
        log('grid', gname, g['shape'])
        gd = {'res': g['res'], 'origin': g['origin'], 'shape': g['shape'], 'sets': {}}
        lab = label_volume(A, g['origin'], g['res'], g['shape'], major_ids)
        gd['labels'] = b64gz(lab)
        # structure volumes (voxels per class) for coverage percentages
        gd['class_voxels'] = [int((lab == 1 + c).sum()) for c in range(len(A.cls_names))]
        for key, *_ in present:
            d = df[df['dataset'] == key]
            gd['sets'][key] = {}
            for t in TIERS:
                dt = d[d['precision'] == t]
                if len(dt):
                    gd['sets'][key][t] = {'held': bin_sparse(dt[dt['held']], g['origin'], g['res'], g['shape']),
                                          'other': bin_sparse(dt[~dt['held']], g['origin'], g['res'], g['shape'])}
        # meshes
        meshes = []
        if gname == 'brain':
            brain = lab > 0
            m = mesh_from_mask(brain, g['res'], g['origin'], smooth=1.2, step=2)
            meshes.append({'name': 'Brain', 'color': '#9a9890', **m})
        else:
            groups = [('CA1', ['CA1']), ('CA2 + CA3', ['CA2', 'CA3']),
                      ('Dentate gyrus', ['DG-mo', 'DG-sg', 'DG-po', 'DG']),
                      ('Subiculum', ['SUB/ProS']), ('Entorhinal', ['ENT'])]
            for name, cls in groups:
                ids_ = [1 + A.cls_names.index(c) for c in cls]
                m = mesh_from_mask(np.isin(lab, ids_), g['res'], g['origin'], smooth=0.8, step=1)
                if m:
                    col = CLASS_COLORS['CA3' if name.startswith('CA2') else 'DG-sg' if name.startswith('Dentate') else cls[0]]
                    meshes.append({'name': name, 'color': col, **m})
            m = mesh_from_mask(lab > 0, g['res'], g['origin'], smooth=1.5, step=3)
            meshes.append({'name': 'Brain', 'color': '#9a9890', **m})
        gd['meshes'] = meshes
        data['grids'][gname] = gd

    # datasets, counts and tracks
    tracks = []
    def counts(d):
        ins = d.groupby('insertion')
        return {
            'sigma': float(d['sigma_um'].median()) if len(d) else 0.0,
            'insertions': int(d['insertion'].nunique()), 'insertions_hpf': int((ins['in_hpf'].sum() > 0).sum()),
            'sites': int(len(d)), 'sites_hpf': int(d['in_hpf'].sum()),
            'held_insertions': int(d.loc[d['held'], 'insertion'].nunique()),
            'cls_sites': {c: int((d['hpf_class'] == c).sum()) for c in A.cls_names},
            'cls_sites_held': {c: int(((d['hpf_class'] == c) & d['held']).sum()) for c in A.cls_names},
            'cls_ins': {c: int(d.loc[d['hpf_class'] == c, 'insertion'].nunique()) for c in A.cls_names},
            'cls_ins_held': {c: int(d.loc[(d['hpf_class'] == c) & d['held'], 'insertion'].nunique())
                             for c in A.cls_names}}

    for si, (key, name, how) in enumerate(present):
        d = df[df['dataset'] == key]
        ent = {'key': key, 'name': name, 'how': how, 'slot': si, 'subjects': int(d['subject'].nunique()),
               **counts(d), 'tiers': {}}
        for t in TIERS:
            dt = d[d['precision'] == t]
            if len(dt):
                ent['tiers'][t] = counts(dt)
                ent['tiers'][t]['basis'] = sorted(set(dt['precision_basis']))
        data['datasets'].append(ent)
        for insn, gi in d.groupby('insertion'):
            t = gi['t_um'].to_numpy()
            if not np.isfinite(t).any():
                continue
            a0 = gi.iloc[int(np.nanargmin(t))]
            a1 = gi.iloc[int(np.nanargmax(t))]
            tracks.append([si, round(a0['ap']), round(a0['dv']), round(a0['lr']),
                           round(a1['ap']), round(a1['dv']), round(a1['lr']),
                           int(gi['in_hpf'].sum()), int(bool(gi['held'].iloc[0])),
                           TIERS.index(gi['precision'].iloc[0])])
    tr = np.array(tracks, np.float32)
    data['tracks'] = {'n': int(len(tr)), 'cols': 10, 'data': b64gz(tr)}
    data['tiers'] = TIERS
    data['totals'] = {'sites': int(len(df)), 'sites_hpf': int(df['in_hpf'].sum()),
                      'insertions': int(df.groupby(['dataset', 'insertion']).ngroups),
                      'subjects': int(df.groupby(['dataset', 'subject']).ngroups)}
    # behavioral / brain state per dataset (states.py)
    sp = os.path.join(CAT, 'states_by_session.csv')
    if os.path.exists(sp):
        st = pd.read_csv(sp)
        for ent in data['datasets']:
            s = st[st['dataset'] == ent['key']]
            if not len(s):
                continue
            h = lambda c: round(float(s[c].sum()) / 3600.0, 1)  # noqa: E731
            parts = [('awake task', h('wake_task')), ('awake passive', h('wake_passive')),
                     ('awake free', h('wake_free')), ('NREM', h('nrem')), ('REM', h('rem'))]
            ent['state'] = {'preparation': ', '.join(sorted(set(s['preparation'].astype(str)))),
                            'anesthetic': ', '.join(sorted(set(s['anesthetic'].astype(str)))),
                            'hours': {k: v for k, v in parts if v > 0},
                            'sleep': bool(h('nrem') + h('rem') > 0)}
    src = pd.read_csv(os.path.join(CAT, 'sources.csv'))
    data['sources_table'] = src.fillna('').to_dict('records')
    ms = os.path.join(ROOT, 'model', 'map_stages.json')  # the placement model's stages (model/model_stages.py)
    if os.path.exists(ms):
        data['model'] = json.load(open(ms, 'rb'))
    up = os.path.join(CAT, 'unplaced.csv')
    data['unplaced'] = pd.read_csv(up).fillna('').to_dict('records') if os.path.exists(up) else []

    tpl = open(os.path.join(HERE, 'template.html'), 'rb').read().decode('utf-8')
    blob = json.dumps(data, separators=(',', ':'))
    html = tpl.replace('/*__DATA__*/null', blob)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    tmp = a.out + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(html.encode('utf-8'))
    os.replace(tmp, a.out)
    log('wrote', a.out, round(len(html) / 1e6, 2), 'MB')


if __name__ == '__main__':
    main()
