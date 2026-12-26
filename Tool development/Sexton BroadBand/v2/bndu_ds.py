# -*- coding: utf-8 -*-
"""MRC BNDU 'Dentate Spike Waveforms' (8 mice, linear probes): a check of the DS1/DS2 split.

    python -I bndu_ds.py [--spacing 50] [--shapes]

The set holds, per mouse, every dentate spike's LFP on every channel (channels x
spikes x 401 ms, 1 kHz) and the hilus channel used for detection; no positions
and no continuous LFP, so it cannot train or test placement. What it can test
is the DS1/DS2 split: each spike's CSD at its peak goes through the same
features.ds_types() the public probes went through (sink position vs event-wise
ICA, larger separation kept), with the channels resampled to the 20 um grid.

The files are Python pickles. They are read with an unpickler that only
accepts numpy arrays (nothing else in a pickle can run).
Writes <RUNS>/bndu_ds.json.
"""
import argparse
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths as P  # noqa: E402

SRC = os.path.join(P.NETROOT, 'raw', 'mrc_bndu', 'dentate_spike_waveforms', 'DS_waveforms')
HILUS = {'A': 8, 'B1': 31, 'B2': 25, 'B3': 30, 'C1': 15, 'C2': 27, 'C3': 26, 'C4': 31}  # from the readme
ALLOWED = {('numpy.core.multiarray', '_reconstruct'), ('numpy._core.multiarray', '_reconstruct'),
           ('numpy', 'ndarray'), ('numpy', 'dtype'), ('numpy.core.multiarray', 'scalar'),
           ('numpy._core.multiarray', 'scalar')}


class NumpyOnly(pickle.Unpickler):
    def find_class(self, module, name):
        if (module, name) not in ALLOWED:
            raise pickle.UnpicklingError('refused %s.%s' % (module, name))
        if module.startswith('numpy.core'):
            module = module.replace('numpy.core', 'numpy._core') if hasattr(np, '_core') else module
        return super().find_class(module, name)


def load(mouse):
    with open(os.path.join(SRC, 'DS_waveforms_mouse_%s.txt' % mouse), 'rb') as f:
        return np.asarray(NumpyOnly(f).load())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--spacing', type=float, default=50.0, help='channel spacing in um (not in the readme)')
    ap.add_argument('--shapes', action='store_true')
    a = ap.parse_args()
    import features as F
    out = {'spacing_um_assumed': a.spacing, 'mice': {}}
    for m, hil_ch in HILUS.items():
        X = load(m)  # (channels, spikes, 401)
        if a.shapes:
            pk = X[:, :, 198:203].mean(axis=2).mean(axis=1)
            print(m, X.shape, 'hilus', hil_ch, 'peak profile', np.round(pk / np.abs(pk).max(), 2).tolist())
            continue
        C, Ev, T = X.shape
        pk = X[:, :, 198:203].mean(axis=2)  # (channels, spikes): the peak, +-2 ms, like features.py
        z_ch = np.arange(C) * a.spacing
        z = np.arange(0, z_ch[-1] + 1e-6, P.GRID_UM)
        res = {}
        # channel 0 is the top: every mouse's DS profile is negative above the hilus out to the
        # first channel, and B1 / C4 end at the hilus (checked with --shapes)
        for orient in ('ch0_top',):
            V = pk
            hil = hil_ch
            Vg = np.stack([np.interp(z, z_ch, V[:, e]) for e in range(Ev)], 1)  # (G, E)
            Cpk = np.stack([F.csd_of(Vg[:, e]) for e in range(Ev)], 0)
            hg = int(round(hil * a.spacing / P.GRID_UM))
            t = F.ds_types(Cpk, hg, None)
            res[orient] = {k: (v if not isinstance(v, np.ndarray) else None) for k, v in t.items() if k != 'is_ds1'}
        out['mice'][m] = {'channels': int(C), 'spikes': int(Ev), 'hilus_channel': hil_ch, 'types': res}
        print(m, C, Ev, {o: (r.get('method'), round(r.get('sep') or 0, 2), r.get('sep_A') and round(r['sep_A'], 2),
                             r.get('sep_B') and round(r['sep_B'], 2), r.get('n_ds1'), r.get('n_ds2'))
                         for o, r in res.items()}, flush=True)
    if not a.shapes:
        json.dump(out, open(os.path.join(P.RUNS, 'bndu_ds.json'), 'w'), indent=1, default=float)


if __name__ == '__main__':
    main()
