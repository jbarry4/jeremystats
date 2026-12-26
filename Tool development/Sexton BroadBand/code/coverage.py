# -*- coding: utf-8 -*-
"""Stage 5 of the Aims roadmap: nested coverage counts, written to a table.

    python -I coverage.py

Same maps as the HTML (50 um hippocampal grid, each source smoothed by its
own sigma): map 1 is track density (tracks within ~100 um), map 2 is layer
context. A voxel is covered where track density >= 0.5 and context >= 0.25.
Counted for every placed site, for the Absolute and Accurate precision tiers
alone, and for only the shanks whose LFP is on disk, both hemispheres folded
onto the right. Writes catalogue/coverage.csv.
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import atlas as atlasmod  # noqa: E402
from heatmap import CAT, held_insertions, label_volume, site_weights, MAJOR  # noqa: E402

T_TRACKS, T_CTX = 0.5, 0.25
ROWS = [('Hippocampal formation', None), ('CA1', ['CA1']), ('CA2', ['CA2']), ('CA3', ['CA3']),
        ('Dentate gyrus', ['DG-mo', 'DG-sg', 'DG-po', 'DG']), ('DG molecular', ['DG-mo']),
        ('DG granule', ['DG-sg']), ('DG hilus (polymorph)', ['DG-po']),
        ('Subiculum + prosubiculum', ['SUB/ProS']), ('Entorhinal', ['ENT'])]


def fields(df, origin, res, shape):
    dens = np.zeros(shape, np.float32)
    ctx = np.zeros(shape, np.float32)
    lr = df['lr'].to_numpy().copy()
    lr = np.where(lr < atlasmod.MIDLINE_LR, 2 * atlasmod.MIDLINE_LR - lr, lr)  # fold onto the right
    for sig, g in df.assign(lr=lr).groupby(df['sigma_um'].round(1)):
        i = np.floor((g['ap'].to_numpy() - origin[0]) / res).astype(int)
        j = np.floor((g['dv'].to_numpy() - origin[1]) / res).astype(int)
        k = np.floor((g['lr'].to_numpy() - origin[2]) / res).astype(int)
        ok = (i >= 0) & (i < shape[0]) & (j >= 0) & (j < shape[1]) & (k >= 0) & (k < shape[2])
        a = np.zeros(shape, np.float32)
        c = np.zeros(shape, np.float32)
        np.add.at(a, (i[ok], j[ok], k[ok]), g['len_um'].to_numpy()[ok])
        np.add.at(c, (i[ok], j[ok], k[ok]), (g['len_um'] * g['ctx']).to_numpy()[ok])
        s = sig / res
        dens += gaussian_filter(a, s, mode='constant', truncate=3.0)
        ctx += gaussian_filter(c, s, mode='constant', truncate=3.0)
    k = np.pi * 100 * 100 / res ** 3
    return dens * k, ctx * k


def main():
    A = atlasmod.Atlas()
    df = pd.read_parquet(os.path.join(CAT, 'sites.parquet'))
    df = df[df['in_brain']].copy()
    held = held_insertions()
    df['held'] = [((d, i) in held) or d in ('barrylab', 'buzsaki') for d, i in zip(df['dataset'], df['insertion'])]
    df = site_weights(df, A)
    # rebuild the HTML's hippocampal grid
    sub = A.ann[::2, ::2, ::2]
    ids = np.unique(sub)
    is_h = np.array([A.cls_of.get(int(s), -1) >= 0 for s in ids])
    hp = np.argwhere(is_h[np.searchsorted(ids, sub)])
    lo = hp.min(0) * 50.0 - 250
    hi = (hp.max(0) + 1) * 50.0 + 250
    half = np.ceil(max(atlasmod.MIDLINE_LR - lo[2], hi[2] - atlasmod.MIDLINE_LR) / 50.0) * 50.0
    lo[2], hi[2] = atlasmod.MIDLINE_LR - half, atlasmod.MIDLINE_LR + half
    lo[:2] = np.floor(lo[:2] / 50.0) * 50.0
    hi[:2] = np.ceil(hi[:2] / 50.0) * 50.0
    shape = tuple(int(round((hi[d] - lo[d]) / 50.0)) for d in range(3))
    lab = label_volume(A, lo, 50.0, shape, [m[1] for m in MAJOR])
    right = np.zeros(shape, bool)
    right[:, :, shape[2] // 2:] = True
    out = []
    good = df['precision'].isin(['Absolute', 'Accurate'])
    for subset, d in [('all placed', df), ('all placed, Absolute + Accurate', df[good]),
                      ('all placed, Absolute', df[df['precision'] == 'Absolute']),
                      ('LFP on disk', df[df['held']]), ('LFP on disk, Absolute + Accurate', df[df['held'] & good])]:
        dens, ctx = fields(d, lo, 50.0, shape)
        cov = (dens >= T_TRACKS) & (ctx >= T_CTX)
        for name, cls in ROWS:
            ci = [1 + A.cls_names.index(c) for c in (cls or A.cls_names)]
            m = np.isin(lab, ci) & right
            dd = d[d['hpf_class'].isin(cls or A.cls_names)]
            out.append({'subset': subset, 'structure': name, 'voxels_right': int(m.sum()),
                        'volume_mm3_right': round(m.sum() * 0.05 ** 3, 3),
                        'covered_pct': round(100 * cov[m].mean(), 1) if m.any() else np.nan,
                        'sites': len(dd), 'shanks': int(dd.groupby(['dataset', 'insertion']).ngroups),
                        'animals': int(dd.groupby(['dataset', 'subject']).ngroups)})
    res = pd.DataFrame(out)
    res.to_csv(os.path.join(CAT, 'coverage.csv'), index=False)
    print(res.to_string(index=False))


if __name__ == '__main__':
    main()
