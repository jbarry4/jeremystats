"""MUA 1. Unsorted multi-unit activity from the raw 30 kHz recordings, so the Kilosort finding can be checked on the
controls that have no sort (m59, m60, m61) and validated against the sort where there is one (m2, m21, m22, m26).

  python mua1_extract.py m26 m22 m2 m21 m61 m60 m59

Per recording (Jarvis's own CSC reader, the session the battery's gid names; times on Jarvis's clock, which is the
Neuralynx clock from the start, as the battery's DS times are):
  20 s pieces (+50 ms padding each side), all 64 contacts at once; bad contacts (Jarvis's and the battery's) left out of
  everything; common median reference across the good contacts; band-pass 300-5000 Hz (Butterworth, order 3, zero
  phase); each contact's noise sigma = median(|x|) / 0.6745 over 5 pieces spread through the session; each contact
  oriented so its spikes point down (the side with more 4.5-sigma excursions in those pieces); a crossing = the signal
  going below -4.5 sigma, at most one per 1 ms per contact.
Writes %LOCALAPPDATA%/Jarvis/mua_cache/<lab>_mua.npz: t (s), row (contact number - 1), plus sigma, sign, bad.
"""
import os
import sys
import time
import warnings

warnings.filterwarnings("ignore")
APP = r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\app"
HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(APP)
sys.path.insert(0, APP)
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
from scipy import signal as sg  # noqa: E402
from backend import app as A  # noqa: E402
from backend import csc  # noqa: E402
import sigcommon as C  # noqa: E402

OUT = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "mua_cache")
os.makedirs(OUT, exist_ok=True)
PIECE, PAD, THR, REFR = 20.0, 0.05, 4.5, 0.001


def piece(sess, chans, good, sos, a, b, dur):
    lo, hi = max(0.0, a - PAD), min(dur, b + PAD)
    rows, t0, fs = [], None, None
    for ch in chans:
        raw, got_t0, fs = csc._read_channel_window(sess, ch, lo, hi)
        rows.append(np.asarray(raw, np.float32))
        if t0 is None:
            t0 = float(got_t0)
    n = min(x.size for x in rows)
    X = np.vstack([x[:n] for x in rows])
    X = X - np.median(X[good], axis=0, keepdims=True)
    return sg.sosfiltfilt(sos, X, axis=1).astype(np.float32), t0, fs


for lab in sys.argv[1:]:
    out = os.path.join(OUT, lab + "_mua.npz")
    if os.path.isfile(out):
        print(lab, "done already", flush=True)
        continue
    r = C.R[lab]
    sess, _ = A._braces_session({"gid": r.gid})
    chans = sorted(A._braces_channels(sess), key=lambda c: int(c["number"]))
    nums = np.array([int(c["number"]) for c in chans])
    bad = np.array([bool(c.get("bad")) or int(c["number"]) in set(r.bad) for c in chans])
    good = np.where(~bad)[0]
    dur = float(sess["duration_s"])
    sos = sg.butter(3, [300.0, 5000.0], btype="bandpass", fs=30000.0, output="sos")
    t_start = time.time()
    # noise and orientation from 5 pieces spread through the session
    Q = []
    for a in np.linspace(0, dur - PIECE - 1, 5):
        Y, _, _ = piece(sess, chans, good, sos, a, a + PIECE, dur)
        Q.append(Y[:, ::3])
    Q = np.concatenate(Q, axis=1)
    sigma = np.median(np.abs(Q), axis=1) / 0.6745
    sign = np.where((Q < -THR * sigma[:, None]).sum(axis=1) >= (Q > THR * sigma[:, None]).sum(axis=1), 1.0, -1.0)
    del Q
    T, RW = [], []
    a, k = 0.0, 0
    while a < dur:
        b = min(dur, a + PIECE)
        Y, t0, fs = piece(sess, chans, good, sos, a, b, dur)
        for i in good:
            x = Y[i] * sign[i]
            below = x < -THR * sigma[i]
            on = np.where(below[1:] & ~below[:-1])[0] + 1
            if on.size:
                tt = t0 + on / fs
                tt = tt[(tt >= a) & (tt < b)]
                if tt.size > 1:
                    tt = tt[np.r_[True, np.diff(tt) >= REFR]]
                T.append(tt)
                RW.append(np.full(tt.size, nums[i] - 1, np.int16))
        a, k = b, k + 1
        if k % 25 == 0:
            print("  %s %.0f / %.0f s  (%.0f s elapsed)" % (lab, a, dur, time.time() - t_start), flush=True)
    t = np.concatenate(T)
    rw = np.concatenate(RW)
    o = np.argsort(t, kind="stable")
    np.savez_compressed(out[:-4] + ".part.npz", t=t[o], row=rw[o], sigma=sigma, sign=sign, bad=bad, nums=nums, dur=dur)
    os.replace(out[:-4] + ".part.npz", out)
    print(lab, "done: %d crossings, %.1f per s per good contact, sign flips %d, %.0f s" % (
        t.size, t.size / dur / good.size, int((sign < 0).sum()), time.time() - t_start), flush=True)
