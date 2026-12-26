# -*- coding: utf-8 -*-
"""Check the Allen Visual Coding raw lfp_band.dat against the NWB LFP of the same probe.

    python -I check_vc_raw.py <session> <probe>

Different stretches of time are compared (the raw file has no session clock), so the test uses
per-channel band-power profiles: the channel mapping is right when the raw and NWB profiles correlate
across channels, and sqrt(power ratio) gives the volts per raw count.
"""
import os
import sys

import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton.httpfile import HttpFile  # noqa: E402
from sexton.nwb import NWB  # noqa: E402

RAW = 'https://allen-brain-observatory.s3.us-west-2.amazonaws.com/visual-coding-neuropixels/raw-data/%s/%s/lfp_band.dat'
NWBU = 'https://allen-brain-observatory.s3.us-west-2.amazonaws.com/visual-coding-neuropixels/ecephys-cache/session_%s/probe_%s_lfp.nwb'


def bandpow(X, fs, lo, hi):
    f, p = signal.welch(X, fs=fs, nperseg=int(fs * 2), axis=-1)
    m = (f >= lo) & (f < hi)
    return p[:, m].mean(axis=1)


def main():
    ses, probe = sys.argv[1], sys.argv[2]
    f = HttpFile(RAW % (ses, probe), block=1 << 22)
    n = f.size // 768
    a = n // 2
    raw = np.frombuffer(f.read_range(a * 768, (a + 2500 * 60) * 768), '<i2').reshape(-1, 384).T.astype(np.float64)
    nwb = NWB(NWBU % (ses, probe))
    acq = [k for k in nwb.h['acquisition'].keys() if k.endswith('_lfp')][0]
    g = nwb.h['acquisition'][acq]
    g = g[[k for k in g.keys() if k.endswith('_data')][0]]
    d = g['data']
    el = np.asarray(g['electrodes'][()], int)
    li = nwb.el_numeric('local_index')
    li = np.asarray(li, int)[el] if li is not None else None
    m = d.shape[0] // 2
    X = np.asarray(d[m:m + 1250 * 60, :], np.float64).T
    print('raw', raw.shape, 'nwb', X.shape, 'local_index range', li.min(), li.max())
    for name, lo, hi in (('theta', 5, 10), ('delta', 1, 4), ('gamma', 30, 80), ('ripple', 150, 250)):
        pr = bandpow(raw[li], 2500.0, lo, hi)
        pn = bandpow(X, 1250.0, lo, hi)
        ok = (pr > 0) & (pn > 0)
        r = np.corrcoef(np.log(pr[ok]), np.log(pn[ok]))[0, 1]
        # the same comparison with the raw channels shifted, to see that the match is specific
        rs = []
        for sh in (-8, -4, 4, 8):
            j = np.clip(li + sh, 0, 383)
            ps = bandpow(raw[j], 2500.0, lo, hi)
            o2 = (ps > 0) & (pn > 0)
            rs.append(np.corrcoef(np.log(ps[o2]), np.log(pn[o2]))[0, 1])
        vpc = np.sqrt(np.median(pn[ok] / pr[ok]))
        print('%-6s profile r = %.3f (shifted: %s); volts per count %.3e' % (name, r, ' '.join('%.2f' % v for v in rs),
                                                                          vpc))
    print('HTTP MB raw %.0f nwb %.0f' % (f.n_bytes / 1e6, nwb.n_bytes / 1e6))


if __name__ == '__main__':
    main()
