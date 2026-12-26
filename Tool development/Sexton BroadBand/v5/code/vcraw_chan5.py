# -*- coding: utf-8 -*-
"""Which columns of an Allen Visual Coding raw lfp_band.dat carry no brain signal?

    python -I -B vcraw_chan5.py <session>_<probe> [...] [--sec 10] [--out file.json]

Diagnostic only (nothing is trained or scored). Reads a short stretch from the middle of each probe's
public lfp_band.dat (384 interleaved int16 columns at 2.5 kHz), and per column reports the 1-100 Hz
power, the correlation with the two physical neighbours (same row partner and the row above/below),
and which columns are missing from the site catalogue (Allen leaves the phase 3a reference channels
out of its channel tables). If the file's column order is the probe's channel order, the quiet columns
are the 3a reference channels 36, 75, 112, 151, 188, 227, 264, 303, 340, 379.
"""
import argparse
import json
import os
import sys

import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.join(HERE, '..', '..', 'v3')
sys.path.insert(0, os.path.abspath(V3))
from sexton.httpfile import HttpFile  # noqa: E402

RAW = 'https://allen-brain-observatory.s3.us-west-2.amazonaws.com/visual-coding-neuropixels/raw-data/%s/%s/lfp_band.dat'
CAT = r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data\catalogue\sites.parquet'
REFS_3A = [36, 75, 112, 151, 188, 227, 264, 303, 340, 379]
NCH = 384
FS = 2500.0


def col_of(p):
    """File column of probe channel p in a Visual Coding raw .dat (found 2026-12-24 from the data).

    Each block of 24 channels is stored as its 12 even channels, then its 12 odd channels:
    column 24b + k holds channel 24b + 2k (k < 12) and column 24b + 12 + k holds channel 24b + 2k + 1.
    """
    p = np.asarray(p, int)
    b, q = p // 24, p % 24
    return 24 * b + np.where(q % 2 == 0, q // 2, 12 + (q - 1) // 2)


def channel_of(c):
    """Inverse of col_of: the probe channel stored in file column c."""
    c = np.asarray(c, int)
    b, k = c // 24, c % 24
    return 24 * b + np.where(k < 12, 2 * k, 2 * (k - 12) + 1)


def read_mid(ses, probe, sec):
    f = HttpFile(RAW % (ses, probe), block=1 << 22)
    n = f.size // (2 * NCH)
    a = n // 2
    b = a + int(sec * FS)
    raw = np.frombuffer(f.read_range(a * 2 * NCH, b * 2 * NCH), '<i2').reshape(-1, NCH).astype(np.float64)
    return raw, n


def one(unit, sec, cat):
    ses, probe = unit.split('_')
    X, n = read_mid(ses, probe, sec)
    sos = signal.butter(3, [1.0, 100.0], btype='band', fs=FS, output='sos')
    Y = signal.sosfiltfilt(sos, X - X.mean(axis=0), axis=0)
    p = np.log10(np.maximum((Y ** 2).mean(axis=0), 1e-12))
    med = np.median(p)
    Z = (Y - Y.mean(axis=0)) / np.maximum(Y.std(axis=0), 1e-9)
    C = (Z.T @ Z) / len(Z)
    # physical neighbours under the identity map: the row partner (c ^ 1) and the same column one row away (c +- 2)
    near = np.array([np.nanmean([C[c, c ^ 1]] + [C[c, d] for d in (c - 2, c + 2) if 0 <= d < NCH]) for c in range(NCH)])
    quiet = np.flatnonzero(p < med - 1.0).tolist()
    low_near = np.flatnonzero(near < np.median(near) - 0.3).tolist()
    have = sorted(set(cat.get(unit, [])))
    missing = [c for c in range(NCH) if c not in set(have)]
    # best neighbour of each column: does it sit at +-1 or +-2 (identity map)?
    Cn = C.copy()
    np.fill_diagonal(Cn, -np.inf)
    best = Cn.argmax(axis=1)
    off = best - np.arange(NCH)
    frac_local = float(np.mean(np.abs(off) <= 3))
    # the same in probe-channel order under the 24-block map (reference columns left out)
    ch = channel_of(np.arange(NCH))
    keep = ~np.isin(ch, REFS_3A)
    cols = np.flatnonzero(keep)
    Ck = Cn[np.ix_(cols, cols)]
    bestk = ch[cols][Ck.argmax(axis=1)]
    frac_map = float(np.mean(np.abs(bestk - ch[cols]) <= 3))
    quiet_ch = sorted(int(v) for v in channel_of(np.flatnonzero(p < med - 1.0)))
    out = {'unit': unit, 'n_samples': int(n), 'median_logpow': float(med),
           'quiet_cols': quiet, 'quiet_logpow': [round(float(p[c] - med), 2) for c in quiet],
           'low_neighbour_corr_cols': low_near, 'catalogue_missing': missing,
           'refs_3a_logpow': [round(float(p[c] - med), 2) for c in REFS_3A],
           'best_neighbour_within3': frac_local, 'best_neighbour_within3_mapped': frac_map,
           'quiet_as_channels': quiet_ch,
           'pow_rel': [round(float(v - med), 3) for v in p], 'near_corr': [round(float(v), 3) for v in near]}
    print('%s: quiet columns %s = channels %s | best neighbour within 3 contacts: file order %.2f, 24-block map %.2f'
          % (unit, quiet, quiet_ch, frac_local, frac_map), flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('units', nargs='+')
    ap.add_argument('--sec', type=float, default=10.0)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    import pandas as pd
    s = pd.read_parquet(CAT, columns=['dataset', 'session', 'insertion', 'channel'])
    s = s[s.dataset == 'allen_vc']
    cat = {'%s_%s' % k: g.channel.astype(int).tolist() for k, g in s.groupby(['session', 'insertion'])}
    res = [one(u, a.sec, cat) for u in a.units]
    if a.out:
        with open(a.out + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(res, f)
        os.replace(a.out + '.tmp', a.out)


if __name__ == '__main__':
    main()
