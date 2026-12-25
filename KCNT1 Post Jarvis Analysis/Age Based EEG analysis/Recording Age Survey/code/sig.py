"""Signal check (memory kcnt1-m531-probe-by-session): 300-3000 Hz, common average removed,
mean correlation between CSCs 1..4 apart. A linear H3 falls off steadily; an H10-D
(three interleaved columns) has lag 3 >= lag 2."""
import json, os, sys, numpy as np
from concurrent.futures import ThreadPoolExecutor
from scipy.signal import butter, sosfiltfilt
REC = np.dtype([('ts', '<u8'), ('ch', '<u4'), ('fs', '<u4'), ('nv', '<u4'), ('s', '<i2', (512,))])
SOS = butter(3, [300, 3000], btype='band', fs=30000, output='sos')
START_S, DUR_S = 120, 4

def read(path, n_ch):
    out = []
    for i in range(1, n_ch + 1):
        p = os.path.join(path, 'CSC%d.ncs' % i)
        n = (os.path.getsize(p) - 16384) // REC.itemsize
        r0 = min(int(START_S * 30000 / 512), max(0, n - 300))
        k = min(int(DUR_S * 30000 / 512) + 1, n - r0)
        with open(p, 'rb') as f:
            f.seek(16384 + r0 * REC.itemsize)
            recs = np.fromfile(f, dtype=REC, count=k)
        out.append(recs['s'].reshape(-1).astype(np.float32))
    L = min(len(x) for x in out)
    return np.stack([x[:L] for x in out])

def check(path):
    try:
        x = read(path, 64)
        x = sosfiltfilt(SOS, x, axis=1)
        x = x - x.mean(0, keepdims=True)
        sd = x.std(1)
        good = sd > 0
        c = np.corrcoef(x)
        lags = []
        for lag in range(1, 5):
            v = [c[i, i + lag] for i in range(64 - lag) if good[i] and good[i + lag]]
            lags.append(round(float(np.nanmean(v)), 3))
        a, b, cc, d = lags
        if cc >= b - 0.01: kind = 'H10-like (lag3 >= lag2)'
        elif a > b > cc > d and a - cc > 0.08: kind = 'linear (H3-like)'
        else: kind = 'unclear'
        return dict(lags=lags, kind=kind)
    except Exception as e:
        return dict(error=str(e)[:120])

if __name__ == '__main__':
    paths = json.load(open(sys.argv[1]))
    with ThreadPoolExecutor(6) as ex:
        res = dict(zip(paths, ex.map(check, paths)))
    json.dump(res, open(sys.argv[2], 'w'), indent=1)
    for p, r in res.items(): print(r, p[-70:])
