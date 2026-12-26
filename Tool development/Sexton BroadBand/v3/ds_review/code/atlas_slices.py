# -*- coding: utf-8 -*-
"""The atlas sections the review page draws the probe on (DS review, 2026-12-18 night): the same 16-class laminar atlas
the probe maps use (pten_map.Sections, 10 um Allen CCF hippocampus labels), sampled at 20 um.

    python -I atlas_slices.py <out.json>

Coronal sections every 0.1 mm from AP -1.2 to -3.6 mm; sagittal every 0.1 mm from ML 0.4 to 2.8 mm. Each is a grid of
class numbers (0-15 as pten_map.C.CLASSES, 16 = outside the brain), gzip + base64, rows = depth (CCF DV 0 to 4400 um),
columns = ML (coronal, CCF LR 5700 to 9300 um) or AP (sagittal, CCF AP 5600 to 9400 um).
"""
import base64
import gzip
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(V3, 'tools'))
import pten_map as PM  # noqa: E402

UM = 20.0


def pack(a):
    return base64.b64encode(gzip.compress(np.ascontiguousarray(a, np.uint8).tobytes(), 9)).decode('ascii')


def main():
    S = PM.Sections()
    G = PM.PP.GRID
    B = PM.PP.BREGMA
    out = {'um': UM, 'classes': list(PM.C.CLASSES), 'outside': 16, 'bregma_ccf': B,
           'dv0': float(G['dv'][0]), 'dv1': float(G['dv'][1]), 'lr0': float(G['lr'][0]), 'lr1': float(G['lr'][1]),
           'ap0': float(G['ap'][0]), 'ap1': float(G['ap'][1]),
           'base_colors': {k: PM.BASE.get(k, PM.BASE['other']) for k in PM.C.CLASSES},
           'names': {k: PM.SHORT.get(k, k) for k in PM.C.CLASSES}, 'coronal': [], 'sagittal': []}
    for ap_mm in np.round(np.arange(-1.2, -3.6 - 1e-9, -0.1), 2):
        ap_ccf = B['ap'] - 1000.0 * ap_mm
        cl, brain = S.coronal(ap_ccf, G['lr'][0], G['lr'][1], G['dv'][0], G['dv'][1], UM)
        a = np.where(brain, cl, 16)
        out['coronal'].append({'ap_mm': float(ap_mm), 'shape': list(a.shape), 'data': pack(a)})
        print('coronal', ap_mm, a.shape, flush=True)
    for ml_mm in np.round(np.arange(0.4, 2.8 + 1e-9, 0.1), 2):
        lr_ccf = B['lr'] + 1000.0 * ml_mm
        cl, brain = S.sagittal(lr_ccf, G['ap'][0], G['ap'][1], G['dv'][0], G['dv'][1], UM)
        a = np.where(brain, cl, 16)
        out['sagittal'].append({'ml_mm': float(ml_mm), 'shape': list(a.shape), 'data': pack(a)})
        print('sagittal', ml_mm, a.shape, flush=True)
    json.dump(out, open(sys.argv[1], 'w'))
    print('wrote', sys.argv[1], os.path.getsize(sys.argv[1]) // 1024, 'KB')


if __name__ == '__main__':
    main()
