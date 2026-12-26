"""A BETTER PER-EVENT STATE ESTIMATE (12-22): multi-unit activity (MUA) from the raw signal on every dentate contact,
and the upper blade's 100-220 Hz power on the same time grid, for every event of the io battery.

  python ki25_mua_extract.py [lab ...] -> %LOCALAPPDATA%/Jarvis/ki/<lab>_mua.npz

Why: the sorted units are ~50 cells per recording; the raw 300-3,000 Hz signal on the dentate contacts carries the
spikes of many more cells near each contact (sorted or not). Two readouts per contact:
  crossings  negative-going threshold crossings of the 300-3,000 Hz signal (4th-order Butterworth, zero phase), the
             threshold -4.5 x the contact's noise (MAD / 0.6745 over 20 x 5 s spread through the session)
  power      mean square of the same signal (MUA power)
Contacts: rows up-2 .. lo+2 of io_meta (the dentate, both blades and the hilus), bad rows skipped (never filled in:
a filled row would copy its neighbors' spikes).
Fast: the upper sink row, decimated to 2 kHz as ki1, 60/120/180 Hz notched, 100-220 Hz band, squared (as S3).
All on 5 ms bins of the recording, then per event 25 ms bins centered on -3 .. +0.5 s (TR_T of ki1, the same events
in the same order as ki_events_final.csv), each the sum (crossings) or mean (power) of the five 5 ms bins.
Saved per event: cross[ev, contact, t], power[ev, contact, t], fast_up[ev, t]; per contact the session's crossing rate
and median 5 ms power, so every event can be expressed against its recording's own level.
"""
import json
import os
import sys
import time
import warnings

import numpy as np
import pandas as pd
from scipy import signal

warnings.filterwarnings("ignore")
APP = r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\app"
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
OUTC = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
import pickle  # noqa: E402
READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "jmenu_reads")
os.chdir(APP)
sys.path.insert(0, APP)
import logging  # noqa: E402
logging.getLogger("werkzeug").setLevel(logging.ERROR)
from backend import app as A  # noqa: E402
from backend import csc, incisor  # noqa: E402

CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
HAND = {"m13": "964aac87949e", "m28": "15de830c8b35", "m3": "754a4ab49e03", "m5": "51c1d1150100",
        "m34": "2bcb129a3db5"}
PIECE, PAD = 120.0, 1.0
B5 = 0.005
TR_T = np.arange(-3.0, 0.5001, 0.025)
FS2 = 2000.0
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
META = json.load(open(os.path.join(DATA, "io_meta.json")))
SINKS = pickle.load(open(os.path.join(READS, "sinks.pkl"), "rb"))["mice"]
rc = pd.read_pickle(os.path.join(DATA, "rc_events.pkl"))
rc = rc[rc.wf == "halo"].copy()
ALL = None


def entry_on(gid):
    global ALL
    if ALL is None:
        ALL = A.BANK.all()
    for r in (ALL.values() if isinstance(ALL, dict) else ALL):
        if isinstance(r, dict) and r.get("gid") == gid:
            return A.BANK.get(r.get("id")) or r
    return None


def mua_sos(fs):
    return signal.butter(4, [300.0, min(3000.0, 0.45 * fs)], btype="band", fs=fs, output="sos")


def noise_level(sess, ch, dur, sos, fs):
    vals = []
    for t0 in np.linspace(30.0, max(31.0, dur - 40.0), 20):
        raw, _, _ = csc._read_channel_window(sess, ch, t0, t0 + 5.0)
        x = signal.sosfiltfilt(sos, np.asarray(raw, float))[int(0.2 * fs):-int(0.2 * fs)]
        vals.append(np.median(np.abs(x)) / 0.6745)
    return float(np.median(vals))


def binned_contact(sess, ch, dur, nb, anchor, fast=False):
    """5 ms bins over the whole recording: (crossings, power) of 300-3,000 Hz, or 100-220 Hz power when fast."""
    cnt = np.zeros(nb, np.float32)
    pw = np.zeros(nb, np.float64)
    nn = np.zeros(nb, np.float64)
    sos = thr = None
    a = 0.0
    while a < dur:
        b = min(dur, a + PIECE)
        lo, hi = max(0.0, a - PAD), min(dur, b + PAD)
        raw, got_t0, fs = csc._read_channel_window(sess, ch, lo, hi)
        x = np.asarray(raw, float)
        if fast:
            q = incisor.decimation_for(fs, FS2)
            x = incisor._decimate(x, q)
            fs = fs / q
            for f0 in (60.0, 120.0, 180.0):
                bb, aa = signal.iirnotch(f0, 30.0, fs)
                x = signal.filtfilt(bb, aa, x)
            y = signal.sosfiltfilt(signal.butter(4, [100, 220], btype="band", fs=fs, output="sos"), x) ** 2
        else:
            if sos is None:
                sos = mua_sos(fs)
                thr = -4.5 * noise_level(sess, ch, dur, sos, fs)
            y = signal.sosfiltfilt(sos, x)
        t = got_t0 + np.arange(y.size) / fs
        keep = (t >= a) & (t < b)
        bi = np.floor((t[keep] - anchor) / B5).astype(np.int64)
        okb = (bi >= 0) & (bi < nb)
        if fast:
            pw += np.bincount(bi[okb], weights=y[keep][okb], minlength=nb)[:nb]
        else:
            yk = y[keep]
            pw += np.bincount(bi[okb], weights=(yk ** 2)[okb], minlength=nb)[:nb]
            below = yk < thr
            onset = np.zeros(yk.size, bool)
            onset[1:] = below[1:] & ~below[:-1]
            cnt += np.bincount(bi[okb & onset], minlength=nb)[:nb].astype(np.float32)
        nn += np.bincount(bi[okb], minlength=nb)[:nb]
        a = b
    return cnt, (pw / np.maximum(nn, 1)).astype(np.float32), thr


labs = sys.argv[1:] or (IEDP + CTL)
for lab in labs:
    t_start = time.time()
    dest = os.path.join(OUTC, "%s_mua.npz" % lab)
    if os.path.exists(dest):
        print(lab, "already done", flush=True)
        continue
    mt = META[lab]
    up, lo, mid, n_ct = mt["up"], mt["lo"], mt["mid"], mt["n_contacts"]
    bad = set(int(b) for b in SINKS[lab]["bad"])
    rows = [r for r in range(max(0, up - 2), min(n_ct, lo + 3)) if r not in bad]
    ev_lab = rc[(rc.lab == lab) & np.isfinite(rc.t.astype(float))]
    rec = A.BANK.get(HAND[lab]) if lab in HAND else None
    if rec is None:
        rec = entry_on(ev_lab.gid.iloc[0])
    sess, _row = A._braces_session(rec)
    chans = A._braces_channels(sess)
    by_num = {int(c["number"]): c for c in chans}
    dur = float(sess["duration_s"])
    _, anchor, fs0 = csc._read_channel_window(sess, by_num[rows[0] + 1], 0.0, 0.01)
    anchor = float(anchor)
    nb = int(np.ceil(dur / B5)) + 2
    CNT, PW, THR = [], [], []
    for r in rows:
        c_, p_, th = binned_contact(sess, by_num[r + 1], dur, nb, anchor)
        CNT.append(c_)
        PW.append(p_)
        THR.append(th)
    _, FU, _ = binned_contact(sess, by_num[(up if up not in bad else rows[0]) + 1], dur, nb, anchor, fast=True)
    print("%-4s fs %.0f, %d contacts read and binned in %.0f s (%.1f min)" % (lab, fs0, len(rows),
                                                                             time.time() - t_start, dur / 60), flush=True)
    CNT, PW = np.array(CNT), np.array(PW)
    valid_b = np.zeros(nb, bool)
    valid_b[: int(dur / B5)] = True
    rate = CNT[:, valid_b].mean(axis=1) / B5                          # crossings per s, per contact
    pmed = np.median(PW[:, valid_b], axis=1)
    fmed = float(np.median(FU[valid_b]))
    q = E[E.lab == lab].reset_index(drop=True)
    nE, nT, nC = len(q), len(TR_T), len(rows)
    cross = np.full((nE, nC, nT), np.nan, np.float32)
    power = np.full((nE, nC, nT), np.nan, np.float32)
    fast_up = np.full((nE, nT), np.nan, np.float32)
    for e, tp in enumerate(q.t_pk.astype(float)):
        st0 = np.round((tp + TR_T - 0.0125 - anchor) / B5).astype(np.int64)
        idx = st0[:, None] + np.arange(5)[None, :]
        ok = (idx[:, 0] >= 0) & (idx[:, -1] < int(dur / B5))
        ii = np.clip(idx, 0, nb - 1)
        cross[e][:, ok] = CNT[:, ii].sum(axis=2)[:, ok]
        power[e][:, ok] = PW[:, ii].mean(axis=2)[:, ok]
        fast_up[e][ok] = FU[ii].mean(axis=1)[ok]
    np.savez_compressed(dest, t=TR_T, rows=np.array(rows), up=up, lo=lo, mid=mid, rate=rate, pmed=pmed,
                        thr=np.array(THR), fmed=fmed, cross=cross, power=power, fast_up=fast_up, fs=fs0,
                        t_pk=q.t_pk.to_numpy(float), kind=q.kind.astype(str).to_numpy())
    print("%-4s %d events, %.0f s total; crossing rate per contact %s" % (
        lab, nE, time.time() - t_start, np.round(rate, 1).tolist()), flush=True)
print("done")
