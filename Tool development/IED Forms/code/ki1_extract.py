"""WHAT SETS UP AN IED (12-18), step 1: the circuit's state before every event, after Klorig et al.'s pre-stimulus
battery (SfN poster, "Sleep-dependent modulation of evoked interictal discharge threshold").

  python ki1_extract.py [lab ...]   -> IED Forms/data/ki_features_<lab>.csv (one row per event)
                                       %LOCALAPPDATA%/Jarvis/ki/<lab>_traces.npz (pre-event trajectories, ~MB)

THE QUESTION. The same entorhinal current (the two DS2 sinks, io battery) sometimes gives a dentate spike and
sometimes an IED / BT in the IED+ mice, and never an IED in WT. Klorig's poster asks the same thing of a light pulse:
the pulse is fixed, and 2 s of spontaneous activity before it predicts whether it triggers a discharge. Here the
"pulse" is the event's own sink, measured; everything below is measured BEFORE the event (window ends 30 ms before
its peak, before the rise), except the ONSET family, which is the event's own first milliseconds.

Events: the 3859 of the io battery (7 WT: DS2; 5 IED+: DS2, BT, IED), with their input already measured.
Data: each recording read once, continuously, with Jarvis's CSC reader (anti-aliased to 2 kHz), only the contacts
needed (the two sink rows, halfway between them, a row toward CA1, and the neighbors for the CSD). Held in memory,
reduced to features, discarded. Kilosort: the lab's sorts, Neuralynx clock (io1: aligned within 2.5 ms).

FEATURE FAMILIES (Klorig's eight, adapted to one shank through the dentate):
  slow       log power delta 1-4, theta 5-10, beta 12-30, low gamma 30-60, high gamma 60-100 Hz; theta/delta;
             in the 2 s before, at four depths (upper sink, midway, lower sink, toward CA1)
  context    theta/delta and delta, theta power over the 10 s and 60 s before (brain state, slow)
  dynamics   line length, Hjorth mobility and complexity (2 s); upper-lower blade correlation and theta coherence
  fast       HFA 100-220 and 250-475 Hz power, 2 s, 500 ms and 100 ms before, at both blades
  aperiodic  1/f exponent, 30-200 Hz, at the midway contact (2 s)
  csd        the sink rows' CSD in the 200 ms and 50 ms before, against 2-1 s before (a sink already building)
  cells      Kilosort units of each blade and of the whole dentate: rate 2 s / 500 / 100 / 20 ms before (x the
             session rate), share of spikes in bursts (ISI < 6 ms), synchrony (5 ms bins with >= 2 units)
  timing     time since the previous event of any kind, since the previous DS, since the previous BT/IED; events in
             the 5 s and 30 s before; where in the session
  onset      the event's own first milliseconds (-15 to -5 ms): each sink's rise, the midway CSD, the cells; which
             blade's sink starts first (25% of its peak, from the +-100 ms reads)
"""
import json
import os
import pickle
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
READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "jmenu_reads")
OUTC = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
os.makedirs(OUTC, exist_ok=True)
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import kscommon as K  # noqa: E402

os.chdir(APP)
sys.path.insert(0, APP)
import logging  # noqa: E402
logging.getLogger("werkzeug").setLevel(logging.ERROR)
from backend import app as A  # noqa: E402
from backend import csc, incisor  # noqa: E402

FS = 2000.0
PIECE, PAD = 120.0, 2.0
PITCH_MM = 0.020
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
HAND = {"m13": "964aac87949e", "m28": "15de830c8b35", "m3": "754a4ab49e03", "m5": "51c1d1150100",
        "m34": "2bcb129a3db5"}
GAP = 0.030                               # the pre-event window ends this long before the peak
BANDS = {"delta": (1, 4), "theta": (5, 10), "beta": (12, 30), "lgam": (30, 60), "hgam": (60, 100),
         "hfa1": (100, 220), "hfa2": (250, 475)}
TR_T = np.arange(-3.0, 0.5001, 0.025)     # trajectory sample times (s, relative to the peak)

E = pd.read_csv(r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\IO_Battery_121826"
                r"\io_events.csv")                       # io2's: with the fast power and the cells' window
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


def read_rows(sess, chans_by_num, numbers):
    out, anchor = {}, None
    dur = float(sess["duration_s"])
    for num in numbers:
        ch = chans_by_num[num]
        parts, a = [], 0.0
        while a < dur:
            b = min(dur, a + PIECE)
            lo, hi = max(0.0, a - PAD), min(dur, b + PAD)
            raw, got_t0, fs = csc._read_channel_window(sess, ch, lo, hi)
            q = incisor.decimation_for(fs, FS)
            dec = incisor._decimate(np.asarray(raw, float), q)
            fs1 = fs / q
            i0 = int(round((a - got_t0) * fs1))
            i1 = int(round((b - got_t0) * fs1))
            parts.append(dec[max(0, i0):i1])
            if anchor is None:
                anchor = float(got_t0)
            a = b
        out[num] = np.concatenate(parts).astype(np.float32)
    n = min(v.size for v in out.values())
    return {k: v[:n] for k, v in out.items()}, anchor, dur


def notch(x):
    for f0 in (60.0, 120.0, 180.0):
        b, a = signal.iirnotch(f0, 30.0, FS)
        x = signal.filtfilt(b, a, x)
    return x


def bp(x, lo, hi, order=4):
    sos = signal.butter(order, [lo, hi], btype="band", fs=FS, output="sos")
    return signal.sosfiltfilt(sos, x)


def envelope_power(x, lo, hi):
    y = signal.hilbert(bp(x, lo, hi)) if len(x) < 2 ** 22 else None
    if y is None:                                            # long signals: squared band signal, smoothed
        z = bp(x, lo, hi) ** 2
        w = int(FS / max(lo, 2.0)) * 2 + 1
        return np.convolve(z, np.ones(w) / w, mode="same")
    return np.abs(y) ** 2


def win(t, a, b, n):
    i0 = int(round(t + a * FS)) if False else None
    return i0


def idx(t_s, anchor):
    return int(round((t_s - anchor) * FS))


def mean_in(x, i, a_s, b_s):
    a, b = i + int(round(a_s * FS)), i + int(round(b_s * FS))
    if a < 0 or b > x.size or b <= a:
        return np.nan
    return float(np.mean(x[a:b]))


def hjorth(x):
    d1 = np.diff(x)
    d2 = np.diff(d1)
    v0, v1, v2 = np.var(x), np.var(d1), np.var(d2)
    mob = np.sqrt(v1 / v0) if v0 > 0 else np.nan
    comp = (np.sqrt(v2 / v1) / mob) if (v1 > 0 and mob and mob > 0) else np.nan
    return mob, comp


def welch_bands(x):
    f, P = signal.welch(x, fs=FS, nperseg=1000, noverlap=500)
    out = {}
    for nm, (a, b) in BANDS.items():
        m = (f >= a) & (f <= b)
        if nm.startswith("hfa"):
            m &= ~(((f > 115) & (f < 125)) | ((f > 175) & (f < 185)) | ((f > 235) & (f < 245)) |
                   ((f > 295) & (f < 305)) | ((f > 355) & (f < 365)) | ((f > 415) & (f < 425)))
        out[nm] = float(np.log10(np.mean(P[m]) + 1e-12))
    m = (f >= 30) & (f <= 200) & ~(((f > 55) & (f < 65)) | ((f > 115) & (f < 125)) | ((f > 175) & (f < 185)))
    slope = np.polyfit(np.log10(f[m]), np.log10(P[m] + 1e-12), 1)[0]
    return out, float(-slope)


labs = sys.argv[1:] or (IEDP + CTL)
for lab in labs:
    t_start = time.time()
    dest = os.path.join(DATA, "ki_features_%s.csv" % lab)
    if os.path.exists(dest):
        print(lab, "already done", flush=True)
        continue
    mt = META[lab]
    up, lo, mid = mt["up"], mt["lo"], mt["mid"]
    n_ct = mt["n_contacts"]
    top = max(2, up - int(round(0.75 * (lo - up))))
    sign = float(SINKS[lab]["sign"])
    bad_rows = set(int(b) for b in SINKS[lab]["bad"])
    need_rows = set()
    for r in (up, lo, mid, top):
        need_rows |= {r - 2, r - 1, r, r + 1, r + 2}
    need_rows = sorted(r for r in need_rows if 0 <= r < n_ct)
    # bad rows among them are filled from the nearest good rows: read those too
    good_rows = [r for r in range(n_ct) if r not in bad_rows]
    extra = set()
    for r in need_rows:
        if r in bad_rows:
            below = [g for g in good_rows if g < r]
            above = [g for g in good_rows if g > r]
            if below:
                extra.add(below[-1])
            if above:
                extra.add(above[0])
    read_set = sorted((set(need_rows) - bad_rows) | extra)
    ev_lab = rc[(rc.lab == lab) & np.isfinite(rc.t.astype(float))]
    rec = A.BANK.get(HAND[lab]) if lab in HAND else None
    if rec is None:
        rec = entry_on(ev_lab.gid.iloc[0])
    sess, _row = A._braces_session(rec)
    chans = A._braces_channels(sess)
    by_num = {int(c["number"]): c for c in chans}
    X, anchor, dur = read_rows(sess, by_num, [r + 1 for r in read_set])
    print("%-4s read %d contacts in %.0f s (%.1f min of recording)" % (lab, len(read_set), time.time() - t_start,
                                                                       dur / 60), flush=True)
    L = {}
    for r in need_rows:
        if r in bad_rows:
            below = [g for g in read_set if g < r]
            above = [g for g in read_set if g > r]
            if below and above:
                g0, g1 = below[-1], above[0]
                w = (r - g0) / float(g1 - g0)
                L[r] = (1 - w) * X[g0 + 1] + w * X[g1 + 1]
            else:
                L[r] = X[(below[-1] if below else above[0]) + 1]
        else:
            L[r] = X[r + 1]
    del X
    for r in list(L):
        L[r] = notch(L[r].astype(float))
    n = min(v.size for v in L.values())

    def smooth(r):
        return 0.25 * L[r - 1][:n] + 0.5 * L[r][:n] + 0.25 * L[r + 1][:n]

    def csd_row(r):
        return sign * -(smooth(r - 1) - 2 * smooth(r) + smooth(r + 1)) / (PITCH_MM ** 2)

    C = {nm: csd_row(r) for nm, r in (("up", up), ("lo", lo), ("mid", mid))}
    V = {nm: L[r][:n] for nm, r in (("up", up), ("lo", lo), ("mid", mid), ("top", top))}
    # continuous helpers
    ENV = {}
    for site in ("up", "lo", "mid"):
        for bnd in ("hfa1", "hfa2", "theta", "delta", "hgam"):
            a_, b_ = BANDS[bnd]
            ENV[(site, bnd)] = (bp(V[site], a_, b_) ** 2).astype(np.float32)
    lp = signal.butter(4, 40, btype="low", fs=FS, output="sos")
    CL = {k: signal.sosfiltfilt(lp, v).astype(np.float32) for k, v in C.items()}
    noise = {k: float(1.4826 * np.median(np.abs(np.diff(v[::20]) - np.median(np.diff(v[::20]))))) for k, v in CL.items()}
    print("%-4s filtered in %.0f s" % (lab, time.time() - t_start), flush=True)
    # cells
    s = K.Sort(lab, "nlx")
    ur = s.unit_row
    groups = {"up": [u for u in s.units if up - 2 <= ur[u] < mid], "lo": [u for u in s.units if mid <= ur[u] <= lo + 2]}
    groups["dg"] = groups["up"] + groups["lo"]
    SP = {}
    for g, us in groups.items():
        sel = np.isin(s.clu, us)
        SP[g] = (s.t[sel], s.clu[sel], max(1, len(us)), sel.sum() / max(s.dur, 1.0))
    # event lists (every Halo event of this recording, for timing)
    allev = ev_lab.sort_values("t")
    at = allev.t.to_numpy(float)
    ak = allev.kind.astype(str).to_numpy()
    targets = E[E.lab == lab].reset_index(drop=True)
    rows, TR = [], {k: [] for k in ("theta_mid", "delta_mid", "hfa2_up", "hfa2_lo", "hgam_mid", "csd_up", "csd_lo",
                                    "cells_dg", "lfp_mid")}
    # onset lag from the +-100 ms reads
    z = np.load(os.path.join(READS, "%s.npz" % lab), allow_pickle=True)
    zk = z["kind"].astype(str)
    zkeep = np.isin(zk, ["DS", "BT", "IED"])
    zt = z["refined_s"][zkeep].astype(float)
    for e, r in targets.iterrows():
        tp = float(r.t_pk)
        i = idx(tp, anchor)
        te = i - int(GAP * FS)
        f = {"lab": lab, "grp": r.grp, "kind": r.kind, "t_pk": tp, "up_in": r.up_in, "lo_in": r.lo_in,
             "up_ica": r.up_ica, "lo_ica": r.lo_ica, "up_hf": r.up_hf, "lo_hf": r.lo_hf, "up_cells": r.up_cells,
             "lo_cells": r.lo_cells}
        ok = te - int(2.0 * FS) >= 0 and i + int(0.5 * FS) < n
        if ok:
            # slow + dynamics + aperiodic, 2 s before
            for site in ("up", "lo", "mid", "top"):
                seg = V[site][te - int(2 * FS):te]
                bw, slope = welch_bands(seg)
                for k_, v_ in bw.items():
                    f["%s_%s" % (site, k_)] = v_
                f["%s_theta_delta" % site] = bw["theta"] - bw["delta"]
                b1 = bp(seg, 1, 100) if False else seg
                f["%s_linelen" % site] = float(np.mean(np.abs(np.diff(b1))))
                mob, comp = hjorth(seg)
                f["%s_mobility" % site], f["%s_complexity" % site] = mob, comp
                if site == "mid":
                    f["mid_aperiodic"] = slope
            a1 = V["up"][te - int(2 * FS):te]
            a2 = V["lo"][te - int(2 * FS):te]
            f["blade_corr"] = float(np.corrcoef(a1, a2)[0, 1])
            fc, Cxy = signal.coherence(a1, a2, fs=FS, nperseg=1000)
            f["blade_theta_coh"] = float(np.mean(Cxy[(fc >= 5) & (fc <= 10)]))
            f["blade_gamma_coh"] = float(np.mean(Cxy[(fc >= 30) & (fc <= 100)]))
            # context: 10 s and 60 s of state
            for span in (10, 60):
                a0 = max(0, te - int(span * FS))
                th = float(np.mean(ENV[("mid", "theta")][a0:te]))
                de = float(np.mean(ENV[("mid", "delta")][a0:te]))
                f["ctx%d_theta" % span] = np.log10(th + 1e-12)
                f["ctx%d_delta" % span] = np.log10(de + 1e-12)
                f["ctx%d_theta_delta" % span] = np.log10(th + 1e-12) - np.log10(de + 1e-12)
            # fast, short windows
            for site in ("up", "lo"):
                for bnd in ("hfa1", "hfa2"):
                    x_ = ENV[(site, bnd)]
                    for nm, a_s in (("2s", 2.0), ("500", 0.5), ("100", 0.1)):
                        f["%s_%s_%s" % (site, bnd, nm)] = np.log10(np.mean(x_[te - int(a_s * FS):te]) + 1e-12)
            # csd, building before the event (noise units of this recording)
            for site in ("up", "lo", "mid"):
                x_ = CL[site]
                base = float(np.mean(x_[te - int(2 * FS):te - int(1 * FS)]))
                f["csd_%s_200" % site] = -(float(np.mean(x_[te - int(0.2 * FS):te])) - base) / noise[site]
                f["csd_%s_50" % site] = -(float(np.mean(x_[te - int(0.05 * FS):te])) - base) / noise[site]
                f["csd_%s_sd2s" % site] = float(np.std(x_[te - int(2 * FS):te])) / noise[site]
            # onset: the event's own first milliseconds (-15..-5 ms), against -30..-20 ms
            for site in ("up", "lo", "mid"):
                x_ = CL[site]
                b0 = float(np.mean(x_[i - int(0.030 * FS):i - int(0.020 * FS)]))
                f["onset_csd_%s" % site] = -(float(np.mean(x_[i - int(0.015 * FS):i - int(0.005 * FS)])) - b0) / noise[site]
            for site in ("up", "lo"):
                x_ = ENV[(site, "hfa2")]
                b0 = float(np.mean(x_[i - int(0.030 * FS):i - int(0.020 * FS)])) + 1e-12
                f["onset_hfa2_%s" % site] = float(np.log10(np.mean(x_[i - int(0.015 * FS):i - int(0.005 * FS)]) / b0 + 1e-12))
        # cells (before, and at onset)
        for g, (ts, cu, nu, rate) in SP.items():
            for nm, a_s, b_s in (("2s", -2.0 - GAP, -GAP), ("500", -0.5 - GAP, -GAP), ("100", -0.1 - GAP, -GAP),
                                 ("20", -0.02 - GAP, -GAP), ("onset", -0.015, -0.005)):
                a, b = np.searchsorted(ts, tp + a_s), np.searchsorted(ts, tp + b_s)
                f["cells_%s_%s" % (g, nm)] = np.log2(((b - a) / (b_s - a_s) + rate * 0.1) / (rate + rate * 0.1))
            a, b = np.searchsorted(ts, tp - 2.0 - GAP), np.searchsorted(ts, tp - GAP)
            tt, cc = ts[a:b], cu[a:b]
            nb = 0
            for u in np.unique(cc):
                tu = tt[cc == u]
                nb += int(np.sum(np.diff(tu) < 0.006))
            f["cells_%s_burst" % g] = nb / max(1, b - a)
            a, b = np.searchsorted(ts, tp - 0.5 - GAP), np.searchsorted(ts, tp - GAP)
            tt, cc = ts[a:b], cu[a:b]
            if b - a > 1:
                bins = np.floor((tt - (tp - 0.5 - GAP)) / 0.005).astype(int)
                multi = sum(1 for k_ in np.unique(bins) if len(np.unique(cc[bins == k_])) >= 2)
                f["cells_%s_sync" % g] = multi / 100.0
            else:
                f["cells_%s_sync" % g] = 0.0
        # timing
        j = np.searchsorted(at, tp - 0.05)
        prev_t, prev_k = at[:j], ak[:j]
        f["since_any"] = np.log10(tp - prev_t[-1]) if j else np.log10(tp)
        m_ds = prev_k == "DS"
        m_ie = np.isin(prev_k, ["BT", "IED"])
        f["since_ds"] = np.log10(tp - prev_t[m_ds][-1]) if m_ds.any() else np.log10(tp)
        f["since_ied_bt"] = np.log10(tp - prev_t[m_ie][-1]) if m_ie.any() else np.log10(max(tp, 1.0) + 600)
        f["n_5s"] = int(np.sum(prev_t > tp - 5))
        f["n_30s"] = int(np.sum(prev_t > tp - 30))
        f["prev_ied_bt"] = int(prev_k[-1] in ("BT", "IED")) if j else 0
        f["t_frac"] = tp / dur
        # onset lag (which blade's sink starts first), from the +-100 ms reads
        k_ = int(np.argmin(np.abs(zt - tp)))
        if abs(zt[k_] - tp) < 0.005:
            notch_ = z["notch"][zkeep][k_].astype(float)
            fsr = float(z["fs"])
            tz = (np.arange(notch_.shape[-1]) - notch_.shape[-1] // 2) / fsr * 1000
            t25 = {}
            for nm, rr in (("up", up), ("lo", lo)):
                tr = []
                for r_ in (rr - 1, rr, rr + 1):
                    if 1 <= r_ < notch_.shape[0] - 1:
                        sm = lambda q: 0.25 * notch_[q - 1] + 0.5 * notch_[q] + 0.25 * notch_[q + 1]  # noqa: E731
                        if 2 <= r_ <= notch_.shape[0] - 3:
                            tr.append(sign * -(sm(r_ - 1) - 2 * sm(r_) + sm(r_ + 1)))
                if not tr:
                    continue
                tr = -np.mean(tr, axis=0)
                tr = tr - np.mean(tr[(tz >= -30) & (tz <= -20)])
                pk_ = np.max(tr[np.abs(tz) <= 5])
                pre = np.flatnonzero((tz <= 5) & (tz >= -30) & (tr >= 0.25 * pk_))
                t25[nm] = float(tz[pre[0]]) if pre.size and pk_ > 0 else np.nan
            f["onset_lead_lo_ms"] = (t25.get("up", np.nan) - t25.get("lo", np.nan))
            f["onset_t25_up"] = t25.get("up", np.nan)
            f["onset_t25_lo"] = t25.get("lo", np.nan)
        rows.append(f)
        # trajectories
        cols = (TR_T * FS).astype(int) + i
        valid = (cols >= 0) & (cols < n)
        cc_ = np.clip(cols, 0, n - 1)
        sm25 = int(0.025 * FS)

        def tr_of(x):
            k2 = np.ones(sm25) / sm25
            a0, b0 = max(0, cols[0] - sm25), min(n, cols[-1] + sm25)
            y = np.convolve(x[a0:b0], k2, mode="same")
            out = np.full(len(cols), np.nan, np.float32)
            jj = cols - a0
            okk = valid & (jj >= 0) & (jj < y.size)
            out[okk] = y[jj[okk]]
            return out

        TR["theta_mid"].append(tr_of(ENV[("mid", "theta")]))
        TR["delta_mid"].append(tr_of(ENV[("mid", "delta")]))
        TR["hfa2_up"].append(tr_of(ENV[("up", "hfa2")]))
        TR["hfa2_lo"].append(tr_of(ENV[("lo", "hfa2")]))
        TR["hgam_mid"].append(tr_of(ENV[("mid", "hgam")]))
        TR["csd_up"].append(tr_of(CL["up"]) / noise["up"])
        TR["csd_lo"].append(tr_of(CL["lo"]) / noise["lo"])
        TR["lfp_mid"].append(tr_of(V["mid"]))
        ts, cu, nu, rate = SP["dg"]
        h = np.histogram(ts - tp, np.r_[TR_T - 0.0125, TR_T[-1] + 0.0125])[0] / 0.025
        TR["cells_dg"].append((h / max(rate, 1e-9)).astype(np.float32))
    F_ = pd.DataFrame(rows)
    np.savez_compressed(os.path.join(OUTC, "%s_traces.npz" % lab), t=TR_T,
                        **{k: np.array(v, np.float32) for k, v in TR.items()})
    F_.to_csv(dest + ".part", index=False)
    os.replace(dest + ".part", dest)
    print("%-4s %d events, %d features, %.0f s total" % (lab, len(F_), F_.shape[1], time.time() - t_start), flush=True)
    del L, V, C, CL, ENV
