# -*- coding: utf-8 -*-
"""Bring v2.1 feature files to v2.2 without re-reading the LFP.

    python -I relandmark.py

v2.2 changed only where the gamma maxima are searched for (slow gamma between
the ripple layer and the theta maximum, mid gamma within 150 um of the theta
maximum), and both are argmaxes of CSD power profiles the feature files
already hold (csd_sgam_th, csd_mgam_th). This rewrites those two landmarks,
their distance columns and the info record, in place.
"""
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths as P  # noqa: E402
import features as FT  # noqa: E402


def fix(path):
    z = np.load(path, allow_pickle=False)
    d = {k: z[k] for k in z.files}
    z.close()
    info = json.loads(str(d['info']))
    if info.get('version') == 'v2.2':
        return 'already'
    names = [str(n) for n in d['names']]
    F = d['F']
    G = F.shape[0]
    lm = info['landmarks']
    conf = info['landmark_conf']
    ref = lm.get('theta_max', info.get('theta_ref_row'))
    rev = lm.get('theta_rev')
    for bn in ('sgam', 'mgam'):
        sv = FT.smooth1(np.nan_to_num(F[:, names.index('csd_%s_th' % bn)], nan=-9))
        if bn == 'sgam':
            lo_ = lm.get('rip', rev if rev is not None else max(0, ref - int(400 / P.GRID_UM)))
            rows = np.arange(lo_, ref + 1)
        else:
            rows = np.arange(max(0, ref - int(150 / P.GRID_UM)), min(G, ref + int(150 / P.GRID_UM) + 1))
        k = bn + '_max'
        if len(rows) >= 2:
            lm[k] = int(rows[np.argmax(sv[rows])])
            conf[k] = float(sv[rows].max() - np.median(sv))
            F[:, names.index('d_' + k)] = (np.arange(G) - lm[k]) * P.GRID_UM
        else:
            lm.pop(k, None)
            conf.pop(k, None)
            F[:, names.index('d_' + k)] = np.nan
    info['version'] = 'v2.2'
    d['F'] = F
    d['info'] = json.dumps(info)
    np.savez_compressed(path + '.tmp.npz', **d)
    os.replace(path + '.tmp.npz', path)
    return 'ok'


def main():
    n = 0
    for f in sorted(glob.glob(os.path.join(P.FEATS, '*', '*.npz'))):
        if fix(f) == 'ok':
            n += 1
    print('updated', n)


if __name__ == '__main__':
    main()
