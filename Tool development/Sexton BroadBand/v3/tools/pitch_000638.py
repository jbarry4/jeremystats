# -*- coding: utf-8 -*-
"""Estimate DANDI 000638's contact pitch (not stated by the authors).

Compares, per control hippocampal shank, the number of rows between the authors' pyramidale centre and
their LM/molecular border (the fissure) and granule-layer centre with the same distances in the Seahorse
laminar atlas along vertical tracks through dorsal CA1 (AP 1.8-2.4 mm, ML 1.1-1.7 mm).
"""
import glob
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg  # noqa: E402

sys.path.insert(0, cfg.V1)
import common as C  # noqa: E402


def main():
    rows = []
    for f in sorted(glob.glob(os.path.join(cfg.SHARDS, 'shuman_000638', '*', 'rows.npz'))):
        r = np.load(f)
        t = r['label_text']
        p = np.flatnonzero(t == 'Pyr')
        g = np.flatnonzero(t == 'GC')
        lm = np.flatnonzero(t == 'LM')
        if len(p) and len(g) and len(lm):
            rows.append((os.path.basename(os.path.dirname(f)), lm.max() + 0.5 - p.mean(), g.mean() - p.mean()))
    for name, fis, gc in rows:
        print('%-18s pyramidale->fissure %.1f rows, pyramidale->granule %.1f rows' % (name, fis, gc))
    A = C.LabelAtlas()
    CI = C.CI
    at = []
    for ap in (7200, 7400, 7600, 7800):
        for lr in (5700 + 1100, 5700 + 1400, 5700 + 1700):
            dv = np.arange(800, 3400, 5.0)
            cl = A.classes_at(np.full_like(dv, ap), dv, np.full_like(dv, lr))
            sp, gc, slm = dv[cl == CI['ca1sp']], dv[cl == CI['gcl']], dv[cl == CI['ca1slm']]
            if len(sp) and len(gc) and len(slm):
                up = gc[gc < gc.min() + 120]
                at.append((slm.max() - sp.mean(), up.mean() - sp.mean()))
    at = np.array(at)
    print('atlas (%d tracks): pyramidale->fissure %.0f um (median), pyramidale->upper granule %.0f um' %
          (len(at), np.median(at[:, 0]), np.median(at[:, 1])))
    if rows:
        fis = np.median([r[1] for r in rows])
        gc = np.median([r[2] for r in rows])
        print('000638 (%d shanks): %.1f and %.1f rows -> pitch %.1f um (fissure) / %.1f um (granule)' %
              (len(rows), fis, gc, np.median(at[:, 0]) / fis, np.median(at[:, 1]) / gc))


if __name__ == '__main__':
    main()
