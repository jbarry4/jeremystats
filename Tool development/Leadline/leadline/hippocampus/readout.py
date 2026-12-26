# -*- coding: utf-8 -*-
"""Leadline Hippocampus readout: hippocampal layers along one shank (Sexton v5 pspl, NumPy only).

As the v5 lab check (lab5.py) read the lab's recordings: 144 windows of 2.048 s at 1,250 Hz, spread evenly from
60 s after the start to 30 s before the end, grouped in 12 blocks of 12 (v4 block_features); the 50 fold models
(5 folds x 10 seeds) averaged in probability, then the v5 decoder (order mode, gain 0): the most probable layer per
contact among paths that keep the training layer order. Bad contacts are zeroed and flagged, as in training.
"""
import hashlib
import json
import os

import numpy as np

from .decode import decode
from .engine import CLASSES, Model
from .features import FS, GROUP, SAMPLES, block_features

N_BLOCKS = 12
SKIP_S, TAIL_S = 60.0, 30.0
LONG = {'ctx': 'cortex', 'wm': 'white matter', 'alv': 'alveus', 'ca1so': 'CA1 stratum oriens',
        'ca1sp': 'CA1 pyramidal layer', 'ca1sr': 'CA1 stratum radiatum', 'ca1slm': 'CA1 lacunosum-moleculare',
        'ml_up': 'upper blade molecular layer', 'gcl': 'granule cell layer', 'hil': 'hilus',
        'ml_lo': 'lower blade molecular layer', 'ca3': 'CA3', 'ca2': 'CA2', 'sub': 'subiculum', 'th': 'thalamus',
        'other': 'other'}


def _sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


class HippocampusModel:
    def __init__(self, hpc_dir, verify=True):
        man = json.load(open(os.path.join(hpc_dir, 'manifest.json'), encoding='utf-8'))
        self.models = []
        for f in sorted(man):
            p = os.path.join(hpc_dir, f)
            if verify and _sha(p) != man[f]:
                raise RuntimeError('Leadline Hippocampus model checksum mismatch: ' + f)
            self.models.append(Model(p))
        if len(self.models) != 50:
            raise RuntimeError('expected 50 Leadline Hippocampus models, found %d' % len(self.models))
        self.transition = np.mean([m.w['transition'] for m in self.models], 0)

    @staticmethod
    def window_starts(n_samples):
        n_win = N_BLOCKS * GROUP
        a, b = int(SKIP_S * FS), n_samples - int(TAIL_S * FS) - SAMPLES
        if b <= a:
            a, b = 0, n_samples - SAMPLES
        if b <= a:
            raise ValueError('recording too short for Leadline Hippocampus (needs at least 2.048 s, ideally 3 min)')
        return np.linspace(a, b, n_win).astype(np.int64)

    def read(self, windows_uv, depth_um, bad, nyquist):
        """windows_uv: (144, rows, 2560) microvolts at 1,250 Hz, rows dorsal first; depth_um: (rows,) strictly
        increasing from the top row; bad: (rows,) bool; nyquist: of the original recording (bands above it are
        masked, as in training)."""
        depth = np.asarray(depth_um, 'f')
        bad = np.asarray(bad, bool)
        W = np.asarray(windows_uv, 'f').copy()
        W[:, bad] = 0
        blocks = []
        for g in range(len(W) // GROUP):
            b = block_features(W[g * GROUP:(g + 1) * GROUP], depth, bad, nyquist)
            blocks.append(b.astype('e').astype('f'))
        blocks = np.stack(blocks)
        ps, paths = [], []
        for m in self.models:
            p, _ = m.predict(blocks, depth, bad)
            ps.append(p)
            paths.append(decode(p, depth, m.w['transition'], 0., 'order'))
        prob = np.mean(ps, 0)
        y = decode(prob, depth, self.transition, 0., 'order')
        layers = [CLASSES[j] for j in y]
        return {'layers': layers, 'layer_names': [LONG[x] for x in layers], 'classes': list(CLASSES),
                'probability': np.round(prob, 5).tolist(),
                'confidence': np.round(prob[np.arange(len(y)), y], 4).tolist(),
                'agreement': np.round(np.mean(np.stack(paths) == y, 0), 4).tolist(),
                'regions': regions(layers), 'placement': placement(layers)}


def regions(layers):
    """Coarse regions of a call (as the v5 lab check): CA1, upper blade, hilus, lower blade, CA3, cortex, wm, other."""
    L = list(layers)
    hil = [i for i, x in enumerate(L) if x == 'hil']
    ups = [i for i, x in enumerate(L) if x == 'ml_up']
    los = [i for i, x in enumerate(L) if x == 'ml_lo']
    out = []
    for i, x in enumerate(L):
        if x in ('ca1so', 'ca1sp', 'ca1sr', 'ca1slm'):
            r = 'CA1'
        elif x == 'ml_up':
            r = 'upper blade'
        elif x == 'ml_lo':
            r = 'lower blade'
        elif x == 'hil':
            r = 'hilus'
        elif x == 'gcl':
            if hil:
                r = 'upper blade' if i < hil[0] else ('lower blade' if i > hil[-1] else 'hilus')
            else:
                du = min([abs(i - j) for j in ups], default=999)
                dl = min([abs(i - j) for j in los], default=999)
                r = 'upper blade' if du <= dl else 'lower blade'
        elif x in ('ca3', 'ca2'):
            r = 'CA3'
        elif x == 'ctx':
            r = 'cortex'
        elif x in ('wm', 'alv'):
            r = 'white matter'
        else:
            r = 'other'
        out.append(r)
    return out


def placement(layers):
    rr = regions(layers)
    reg = {r for r in set(rr) if rr.count(r) >= 2}
    if 'upper blade' in reg and 'lower blade' in reg:
        return 'both blades'
    if 'upper blade' in reg:
        return 'upper blade only'
    if 'lower blade' in reg:
        return 'lower blade only'
    if 'hilus' in reg:
        return 'hilus, no blades'
    if 'CA1' in reg:
        return 'CA1, no dentate'
    if 'CA3' in reg:
        return 'CA3, no dentate'
    return 'no hippocampus'
