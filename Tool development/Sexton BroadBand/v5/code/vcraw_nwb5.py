# -*- coding: utf-8 -*-
"""Which column order of the Visual Coding raw lfp_band.dat matches Allen's own LFP NWB?

    python -I -B vcraw_nwb5.py <session>_<probe> [...]

Allen's ecephys-cache probe_<id>_lfp.nwb was made by Allen from the same recording, with each LFP
channel named by its probe channel number (local_index). Different stretches of time are compared (the
raw file carries no session clock), so the test uses per-channel band-power profiles along the probe,
detrended (a running median over 9 NWB channels removed) so that only fine structure, the scale a
within-block scramble would change, is compared. For each NWB channel li the raw column is taken as li
(file order, how v3 read it) or as vcraw_chan5.col_of(li) (24-block order). Diagnostic only.
"""
import json
import os
import sys

import numpy as np
from scipy import signal
from scipy.ndimage import median_filter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..', 'v3')))
from sexton.nwb import NWB  # noqa: E402
from vcraw_chan5 import col_of, read_mid  # noqa: E402

NWBU = ('https://allen-brain-observatory.s3.us-west-2.amazonaws.com/visual-coding-neuropixels/ecephys-cache/'
        'session_%s/probe_%s_lfp.nwb')
BANDS = (('delta', 1, 4), ('theta', 5, 10), ('beta', 15, 30), ('gamma', 30, 80), ('high', 100, 250))


def bandpow(X, fs, lo, hi):
    f, p = signal.welch(X, fs=fs, nperseg=int(fs * 2), axis=-1)
    m = (f >= lo) & (f < hi)
    return np.log(np.maximum(p[:, m].mean(axis=1), 1e-30))


def fine(v):
    return v - median_filter(v, size=9, mode='nearest')


def one(unit, sec=40):
    ses, probe = unit.split('_')
    raw, _ = read_mid(ses, probe, sec)
    raw = raw.T  # (384, n)
    nwb = NWB(NWBU % (ses, probe))
    acq = [k for k in nwb.h['acquisition'].keys() if k.endswith('_lfp')][0]
    g = nwb.h['acquisition'][acq]
    g = g[[k for k in g.keys() if k.endswith('_data')][0]]
    d = g['data']
    el = np.asarray(g['electrodes'][()], int)
    li = np.asarray(nwb.el_numeric('local_index'), int)[el]
    m = d.shape[0] // 2
    X = np.asarray(d[m:m + int(1250 * sec), :], np.float64).T
    order = np.argsort(li)
    li, X = li[order], X[order]
    out = {'unit': unit, 'nwb_channels': int(len(li)), 'li_step': float(np.median(np.diff(li)))}
    for name, lo, hi in BANDS:
        pn = fine(bandpow(X, 1250.0, lo, hi))
        r = {}
        for tag, cols in (('file order', li), ('24-block order', col_of(li))):
            pr = fine(bandpow(raw[cols], 2500.0, lo, hi))
            r[tag] = round(float(np.corrcoef(pn, pr)[0, 1]), 3)
        out[name] = r
    print(json.dumps(out), flush=True)
    return out


if __name__ == '__main__':
    res = [one(u) for u in sys.argv[1:]]
    with open(os.path.join(HERE, '..', 'results', 'vcraw_nwb_check.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=1)
