"""Read ~4 s of one MAP ElectricalSeries remotely (hippocampal channels only) and report band power
ratios, to check whether the stored 30 kHz stream keeps the LFP (NP 2.0 wideband) or not (NP 1.0 AP band)."""
import sys
import numpy as np
import pandas as pd
from scipy.signal import welch

sys.path.insert(0, r'c:\Users\Z390\Desktop\jeremystats\Tool development\Sexton BroadBand\code')
from nwb_electrodes import open_remote  # noqa: E402

API = 'https://api.dandiarchive.org/api'
files = pd.read_csv(sys.argv[1])
for spec in sys.argv[2:]:
    sess, series = spec.split('@')
    a = files[files.path.str.contains(sess)].iloc[0]
    h, f = open_remote(f'{API}/assets/{a.asset_id}/download/')
    o = h['acquisition'][series]
    d = o['data']
    print(spec, d.shape, d.dtype, 'chunks', d.chunks, flush=True)
    t0 = d.shape[0] // 2
    n = 4 * 30000
    x = d[t0:t0 + n, 100:110].astype(float)  # 10 channels mid-probe
    fr, pw = welch(x, fs=30000, nperseg=30000 // 2, axis=0)
    pw = pw.mean(axis=1)

    def band(lo, hi):
        return pw[(fr >= lo) & (fr < hi)].mean()

    print('  power  2-4 Hz %.3g | theta 6-10 %.3g | 30-80 %.3g | ripple 150-250 %.3g | 300-600 %.3g | 1-3 kHz %.3g'
          % (band(2, 4), band(6, 10), band(30, 80), band(150, 250), band(300, 600), band(1000, 3000)))
    print('  theta / 1-3 kHz ratio %.1f ; HTTP MB %.0f' % (band(6, 10) / band(1000, 3000), f.n_bytes / 1e6), flush=True)
