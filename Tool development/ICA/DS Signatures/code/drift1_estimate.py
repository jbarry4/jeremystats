"""DRIFT 1. Probe drift through each session, Kilosort-style, from the spikes; applied to every DS's CSD.

  python drift1_estimate.py            -> data/drift1.npz, data/drift1.json

The four sorts were run with Kilosort's drift correction off (kilosort4.log: nblocks = 0, "skipping drift
correction"), so the registration is redone here the way Kilosort does it (rigid): the session is cut into 60 s
blocks; each block's spikes make a depth histogram (5 um bins, smoothed 10 um, log(1 + count)); each block is shifted
(-80..+80 um, 2.5 um steps) to best correlate with the reference, the reference is rebuilt from the shifted blocks, five
times over. Spikes: Kilosort's (spike_positions, on the Neuralynx clock) where there is a sort, else the unsorted
threshold crossings from the raw 30 kHz recording (mua_cache), which match Kilosort per DS at r 0.86-0.91. Bad contacts
are bridged from their neighbors so they cannot pin the shift at 0.
The drift is smoothed over 3 blocks, read at each DS's time, and centered on the DSs' median (the landmarks were set
on the session's mean CSD, so the typical DS is not moved). Correction: each DS's CSD is resampled along depth at
row + drift / 20 um.
Check: the same registration on the CSD itself (each DS's profile against the session mean, running median of 15
DSs), which is noisier (a DS1's sinks sit further out than a DS2's) but independent of the spikes.
"""
import json
import os
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402
from kscommon import SESS, Sort  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
MUA = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "mua_cache")
LABS = ["m26", "m61", "m60", "m21", "m59", "m22", "m2", "m6", "m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"]
BLOCK, BIN, SMOOTH, MAXS, STEP = 60.0, 5.0, 10.0, 80.0, 2.5
SHIFTS = np.arange(-MAXS, MAXS + STEP / 2, STEP)


def spikes(lab):
    if lab in SESS:
        s = Sort(lab, clock="nlx")
        return s.t, s.row * C.PITCH, "Kilosort"
    z = np.load(os.path.join(MUA, "%s_mua.npz" % lab))
    return z["t"], z["row"].astype(float) * C.PITCH, "unsorted crossings"


def hist_blocks(t, y, dur, bad):
    edges = np.arange(-10, 64 * C.PITCH + 10, BIN)
    nb = int(np.ceil(dur / BLOCK))
    H = np.zeros((nb, edges.size - 1))
    bi = np.clip((t // BLOCK).astype(int), 0, nb - 1)
    for b in range(nb):
        H[b] = np.histogram(y[bi == b], edges)[0]
    ctr = (edges[:-1] + edges[1:]) / 2
    # bridge bad contacts: replace their bins by the mean of the neighbors' bins
    for row in bad:
        m = np.abs(ctr - row * C.PITCH) <= C.PITCH / 2
        nbr = (np.abs(ctr - row * C.PITCH) > C.PITCH / 2) & (np.abs(ctr - row * C.PITCH) <= 1.5 * C.PITCH)
        H[:, m] = H[:, nbr].mean(axis=1, keepdims=True)
    H = gaussian_filter1d(np.log1p(H), SMOOTH / BIN, axis=1)
    return H, ctr


def shift_rows(h, s_um, ctr):
    return np.interp(ctr + s_um, ctr, h, left=h[0], right=h[-1])


def register(H, ctr):
    Z = (H - H.mean(1, keepdims=True)) / (H.std(1, keepdims=True) + 1e-9)
    shift = np.zeros(len(Z))
    for _ in range(5):
        ref = np.mean([shift_rows(Z[b], shift[b], ctr) for b in range(len(Z))], axis=0)
        ref = (ref - ref.mean()) / ref.std()
        for b in range(len(Z)):
            cc = [np.corrcoef(shift_rows(Z[b], s, ctr), ref)[0, 1] for s in SHIFTS]
            shift[b] = SHIFTS[int(np.argmax(cc))]
        shift -= np.median(shift)
    return shift


def csd_check(r):
    X = C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows))
    rows = np.arange(64)
    ref = X.mean(0)
    out = np.zeros(r.n)
    for e in range(r.n):
        cc = [np.corrcoef(np.interp(rows + s / C.PITCH, rows, X[e]), ref)[0, 1] for s in SHIFTS]
        out[e] = SHIFTS[int(np.argmax(cc))]
    o = np.argsort(r.times_s)
    sm = np.empty(r.n)
    sm[o] = median_filter(out[o], 15, mode="nearest")
    return sm - np.median(sm)


def correct(arr, d_um):
    """arr: events x 64 (x time); each event resampled along depth at row + d / pitch."""
    rows = np.arange(64)
    out = np.empty_like(arr)
    for e in range(arr.shape[0]):
        q = rows + d_um[e] / C.PITCH
        if arr.ndim == 2:
            out[e] = np.interp(q, rows, arr[e])
        else:
            for k in range(arr.shape[2]):
                out[e, :, k] = np.interp(q, rows, arr[e, :, k])
    return out


if __name__ == "__main__":
    save, js = {}, {}
    for lab in LABS:
        r = C.R[lab]
        t, y, src = spikes(lab)
        H, ctr = hist_blocks(t, y, r.dur_s, r.bad_rows)
        sh = median_filter(register(H, ctr), 3, mode="nearest")
        bt = (np.arange(len(sh)) + 0.5) * BLOCK
        d = np.interp(r.times_s, bt, sh)
        d = d - np.median(d)
        chk = csd_check(r)
        rr = float(np.corrcoef(d, chk)[0, 1]) if d.std() > 0 and chk.std() > 0 else None
        save.update({"block_t|" + lab: bt, "block_shift|" + lab: sh, "d|" + lab: d, "csd_check|" + lab: chk,
                     "H|" + lab: H, "ctr|" + lab: ctr})
        js[lab] = dict(src=src, range_um=float(d.max() - d.min()), sd_um=float(d.std()),
                       max_abs_um=float(np.abs(d).max()), csd_check_r=rr, csd_check_range=float(chk.max() - chk.min()))
        print("%-4s %-18s drift at the DSs: range %5.1f um, sd %4.1f, max |d| %5.1f | CSD check range %5.1f, r %s"
              % (lab, src, js[lab]["range_um"], js[lab]["sd_um"], js[lab]["max_abs_um"], js[lab]["csd_check_range"],
                 "n/a" if rr is None else "%.2f" % rr), flush=True)
    np.savez_compressed(os.path.join(D, "drift1.npz"), **save)
    json.dump(js, open(os.path.join(D, "drift1.json"), "w"), indent=1)
