# -*- coding: utf-8 -*-
"""Find where a stretch of the NWB LFP sits inside the raw lfp_band.dat, channel by channel.

    python -I align_vc_raw.py <session> <probe> [--search-s 40]

The NWB LFP is a decimated copy of the raw LFP band, so at the right lag and the right channel the two
agree almost exactly (r near 1). A channel-mapping error shows up as the best match on another channel.
"""
import argparse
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('session')
    ap.add_argument('probe')
    ap.add_argument('--search-s', type=float, default=40.0)
    a = ap.parse_args()
    nwb = NWB(NWBU % (a.session, a.probe))
    acq = [k for k in nwb.h['acquisition'].keys() if k.endswith('_lfp')][0]
    g = nwb.h['acquisition'][acq]
    g = g[[k for k in g.keys() if k.endswith('_data')][0]]
    d = g['data']
    ts = g['timestamps']
    el = np.asarray(g['electrodes'][()], int)
    li = np.asarray(nwb.el_numeric('local_index'), int)[el]
    i0 = 1250 * 600  # 10 minutes in
    seg = np.asarray(d[i0:i0 + 2500, :], np.float64)  # 2 s
    t_nwb = float(ts[i0])
    print('NWB sample', i0, 'time %.4f s' % t_nwb, 'channels', len(li))
    f = HttpFile(RAW % (a.session, a.probe), block=1 << 22)
    centre = int(t_nwb * 2500)
    w = int(a.search_s * 2500)
    lo = max(0, centre - w)
    raw = np.frombuffer(f.read_range(lo * 768, (centre + w + 6000) * 768), '<i2').reshape(-1, 384).astype(np.float64)
    # NWB = every second raw sample (maybe filtered); test both phases with a fast normalized correlation
    best = None
    for ci in (len(li) // 4, len(li) // 2, 3 * len(li) // 4):
        k = li[ci]
        x = seg[:, ci] - seg[:, ci].mean()
        res = []
        for kk in (k - 4, k - 2, k, k + 2, k + 4):
            if not 0 <= kk < 384:
                continue
            for ph in (0, 1):
                y = raw[ph::2, kk]
                y = y - np.convolve(y, np.ones(len(x)) / len(x), mode='same')
                c = signal.correlate(y, x, mode='valid')
                nrm = np.sqrt(np.convolve(y ** 2, np.ones(len(x)), mode='valid') * (x ** 2).sum()) + 1e-12
                r = c / nrm
                j = int(np.argmax(r))
                res.append((float(r[j]), kk, ph, j))
        res.sort(reverse=True)
        print('NWB channel local_index %d: best raw channel %d (r %.4f, phase %d, lag %d); next %s' %
              (k, res[0][1], res[0][0], res[0][2], res[0][3], [(round(v[0], 3), v[1]) for v in res[1:4]]))
        best = res[0]
    if best:
        raw_sample = lo + best[2] + 2 * best[3]
        print('raw sample of NWB index %d = %d (offset %.4f s vs NWB time)' % (i0, raw_sample, raw_sample / 2500 - t_nwb))
    print('HTTP MB %.0f + %.0f' % (f.n_bytes / 1e6, nwb.n_bytes / 1e6))


if __name__ == '__main__':
    main()
