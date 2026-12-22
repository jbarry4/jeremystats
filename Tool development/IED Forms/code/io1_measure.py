"""INPUT-OUTPUT BATTERY, step 1 (12-18): every event's input, outputs and ICA, blade by blade.

  python io1_measure.py   -> IED Forms/data/io_events.csv (one row per event)
                             %LOCALAPPDATA%/Jarvis/io_battery/maps.npz (pictures: profiles, spectra, unit PSTHs)

Events: the 12 panel-J recordings (7 WT: their DS2s; 5 IED+: DS2, BT, IED), read at 2 kHz, +-100 ms (jx1_reads.py).
Nothing anatomical: depth is set by each recording's own two largest DS2 sinks (jx4_twosinks.py's rule) and the source
between them.

INPUT, per blade     the sink at the blade's own sink contact (+-1), at the event's peak (+-3 ms) less 10-20 ms before,
                     in units of that recording's quiet-moment noise (as jx4).
ICA, spike level     per recording, type-blind: events x contacts (CSD at the peak, the dentate span), PCA to 90% of the
                     variance (2-6 components), FastICA. Each component is turned so its activation is positive on average.
                     The blade's generator is the component with the deepest sink loading on that blade's sink contacts;
                     its activation x that loading, over the noise, is the ICA input (same units as the raw sink).
OUTPUT 1, fast power per contact and frequency (Morlet, 7 cycles, 100-800 Hz in 25 Hz steps), the event's window (-5..+10 ms)
                     over its own baseline (-75..-45 ms), log10. The band is chosen in step 2 from these spectra; here every
                     frequency is kept per event and blade (the blade's contacts: its sink to halfway to the other sink).
OUTPUT 2, cells      Kilosort (the lab's sorts, Neuralynx clock, all units). A unit belongs to a blade when its median depth
                     sits between the blade's sink (+-2 contacts outward) and halfway to the other sink. Per event and blade: spikes of the
                     blade's units in 0..+15 ms from the peak, against the same units' count expected from -500..-100 ms;
                     log2((n + 1) / (expected + 1)). Also the share of the blade's units that fire at all in the window.
"""
import json
import os
import pickle
import sys
import warnings

import numpy as np
import pandas as pd
from scipy.stats import skew
from sklearn.decomposition import PCA, FastICA

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import kscommon as K  # noqa: E402

READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "jmenu_reads")
CACHE = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "io_battery")
os.makedirs(CACHE, exist_ok=True)
DATA = os.path.join(os.path.dirname(HERE), "data")
FROZEN_DIR = (r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN_CNO_Menu_112926\data"
              r"\pten_frozen\menu")
PITCH_MM = 0.020
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
PK_MS, BASE = 3.0, (-20.0, -10.0)
NULL_T = (-80, -75, -70, -65, -60, -55, -50)
FREQS = np.arange(100, 801, 25)
EV_W, BL_W = (-5.0, 10.0), (-75.0, -45.0)
CELL_W, CELL_B = (0.0, 0.015), (-0.5, -0.1)
SPAN = 6


def fill_rows(x, bad_rows):
    x = np.array(x, float, copy=True)
    n = x.shape[-2]
    good = np.array([i for i in range(n) if i not in bad_rows])
    for b in sorted(bad_rows):
        below, above = good[good < b], good[good > b]
        if below.size and above.size:
            g0, g1 = below[-1], above[0]
            w = (b - g0) / float(g1 - g0)
            x[..., b, :] = (1 - w) * x[..., g0, :] + w * x[..., g1, :]
        else:
            x[..., b, :] = x[..., (below[-1] if below.size else above[0]), :]
    return x


def csd_of(x):
    s = x.copy()
    s[..., 1:-1, :] = 0.25 * x[..., :-2, :] + 0.5 * x[..., 1:-1, :] + 0.25 * x[..., 2:, :]
    c = np.full_like(s, np.nan)
    c[..., 1:-1, :] = -(s[..., :-2, :] - 2 * s[..., 1:-1, :] + s[..., 2:, :]) / (PITCH_MM ** 2)
    return c


def two_sinks(prof):
    p = prof.copy()
    ok = np.isfinite(p)
    idx = np.flatnonzero(ok)
    p = np.interp(np.arange(len(p)), idx, p[idx])
    mins = [i for i in range(1, len(p) - 1) if ok[i] and p[i] <= p[i - 1] and p[i] <= p[i + 1] and p[i] < 0]
    mins.sort(key=lambda i: p[i])
    first = mins[0]
    for j in mins[1:]:
        a, b = sorted((first, j))
        if np.max(p[a:b + 1]) > 0:
            return a, b, int(a + np.argmax(p[a:b + 1]))
    raise RuntimeError("no second sink across a source")


def morlet_iter(x, fs, freqs, ncyc=7.0):
    """x: (..., time). Yields (k, power (..., time)) one frequency at a time (keeps memory flat)."""
    T = x.shape[-1]
    n = int(2 ** np.ceil(np.log2(T + int(3 * fs * ncyc / (2 * np.pi * freqs.min())) * 2 + 2)))
    Xf = np.fft.fft(x, n=n, axis=-1).astype(np.complex64)
    tt = np.arange(-n // 2, n // 2) / fs
    for k, f in enumerate(freqs):
        sd = ncyc / (2 * np.pi * f)
        w = np.exp(2j * np.pi * f * tt) * np.exp(-tt ** 2 / (2 * sd ** 2))
        w /= np.sum(np.abs(w))
        W = np.fft.fft(np.fft.ifftshift(w)).astype(np.complex64)
        y = np.fft.ifft(Xf * W, axis=-1)[..., :T]
        yield k, (y.real ** 2 + y.imag ** 2).astype(np.float32)


PROF = pickle.load(open(os.path.join(FROZEN_DIR, "profiles_ds.pkl"), "rb"))
S0 = pickle.load(open(os.path.join(READS, "sinks.pkl"), "rb"))["events"]
rows_out, maps, meta = [], {}, {}
for lab in CTL + IEDP:
    z = np.load(os.path.join(READS, "%s.npz" % lab), allow_pickle=True)
    fs = float(z["fs"])
    kind = z["kind"].astype(str)
    keep = np.isin(kind, ["DS", "BT", "IED"])
    kind = kind[keep]
    ev_t = z["ev_t"][keep].astype(float)
    t_pk = z["refined_s"][keep].astype(float)
    bad_rows = [int(b) - 1 for b in z["bad"]]
    notch = fill_rows(z["notch"][keep].astype(float), bad_rows)
    band = fill_rows(z["band"][keep].astype(float), bad_rows)
    T = notch.shape[-1]
    t = (np.arange(T) - T // 2) / fs * 1000.0
    n = notch.shape[1]
    good = np.array([i not in bad_rows for i in range(n)])
    good[[0, n - 1]] = False
    s0 = S0[S0.lab == lab]
    assert len(s0) == len(kind) and np.allclose(s0.t.to_numpy(float), ev_t), lab
    dst = s0.dstype.to_numpy(int)
    use = (kind != "DS") | (dst == 2)                       # DS2 only among the dentate spikes
    if lab in CTL:
        use &= kind == "DS"
    pk = np.abs(t) <= PK_MS
    bw = (t >= BASE[0]) & (t <= BASE[1])
    cb = csd_of(band)
    mine = np.nanmean(cb[kind == "DS"][:, :, pk].mean(axis=-1), axis=0)
    ref = PROF[("v6", lab)]["peak"]
    okp = np.isfinite(ref) & np.isfinite(mine) & good
    sign = 1.0 if np.corrcoef(ref[okp], mine[okp])[0, 1] >= 0 else -1.0
    del cb, band
    c = csd_of(notch) * sign
    val = c[:, :, pk].mean(axis=-1) - c[:, :, bw].mean(axis=-1)
    ds2 = (kind == "DS") & (dst == 2)
    prof = np.nanmean(val[ds2], axis=0)
    prof[~good] = np.nan
    up, lo, src = two_sinks(prof)
    mid = int(round((up + lo) / 2.0))                         # the blade boundary: halfway between the sinks
    # ---- input: the two sinks in noise units
    inp, noise = {}, {}
    for nm, r0 in (("up", up), ("lo", lo)):
        rr = np.array([r for r in (r0 - 1, r0, r0 + 1) if 0 <= r < n and good[r]], int)
        tr = c[:, rr, :].mean(axis=1)
        inp[nm] = -(tr[:, pk].mean(axis=-1) - tr[:, bw].mean(axis=-1))
        nul = []
        for tref in NULL_T:
            k = int(np.argmin(np.abs(t - tref)))
            b = (t >= tref - 20) & (t <= tref - 10)
            nul.append(-(tr[kind == "DS", k] - tr[kind == "DS"][:, b].mean(axis=-1)))
        nul = np.concatenate(nul)
        noise[nm] = 1.4826 * np.median(np.abs(nul - np.median(nul)))
    # ---- ICA, type-blind, on the events kept
    span = np.arange(max(1, up - SPAN), min(n - 1, lo + SPAN + 1))
    span = span[good[span]]
    X = val[use][:, span]
    pca = PCA().fit(X)
    ncomp = int(np.clip(np.searchsorted(np.cumsum(pca.explained_variance_ratio_), 0.90) + 1, 2, 6))
    ica = FastICA(n_components=ncomp, whiten="unit-variance", random_state=0, max_iter=2000)
    Sx = ica.fit_transform(X)                                  # events x comps
    A = ica.mixing_                                            # contacts(span) x comps
    Sx = Sx + 0.0
    raw_mean = ica.mean_
    for j in range(ncomp):                                     # switch ON: the activation's long tail points up
        if skew(Sx[:, j]) < 0:
            Sx[:, j] *= -1
            A[:, j] *= -1
    # contribution of each component at the blade's sink rows (CSD units per unit activation)
    m_j = np.linalg.lstsq(A, raw_mean, rcond=None)[0]          # the average event, in component units
    Sx = Sx + m_j[None, :]                                     # activations on the events' own (uncentered) scale
    var_share = np.array([np.var(np.outer(Sx[:, j], A[:, j])) for j in range(ncomp)])
    var_share = var_share / var_share.sum()
    ica_in, ica_pick = {}, {}
    for nm, r0 in (("up", up), ("lo", lo)):
        rr = [np.flatnonzero(span == r)[0] for r in (r0 - 1, r0, r0 + 1) if r in span]
        load = A[rr, :].mean(axis=0)                           # negative = sink at the blade's contacts
        j = int(np.argmin(load))
        ica_pick[nm] = j
        ica_in[nm] = -(Sx[:, j] * load[j]) / noise[nm]          # that component's sink at the blade, noise units
    # class loading of every component (for the ICA page)
    kk = kind[use]
    comp_tab = []
    for j in range(ncomp):
        row = {"j": j, "share": float(var_share[j]), "up_load": float(A[[np.flatnonzero(span == r)[0] for r in
                                                                       (up - 1, up, up + 1) if r in span], j].mean()),
               "lo_load": float(A[[np.flatnonzero(span == r)[0] for r in (lo - 1, lo, lo + 1) if r in span], j].mean())}
        for k_ in ("DS", "BT", "IED"):
            row["mean_" + k_] = float(np.mean(Sx[kk == k_, j])) if np.any(kk == k_) else np.nan
        comp_tab.append(row)
    # ---- output 1: fast power, every frequency, on each blade's contacts (sink to source)
    blade_rows = {"up": np.arange(up, mid + 1), "lo": np.arange(mid, lo + 1)}
    allrows = np.unique(np.concatenate(list(blade_rows.values())))
    allrows = allrows[good[allrows]]
    ui = np.flatnonzero(use)
    x = notch[ui][:, allrows, :]
    ew = (t >= EV_W[0]) & (t <= EV_W[1])
    bl = (t >= BL_W[0]) & (t <= BL_W[1])
    iis = {nm: [np.flatnonzero(allrows == r)[0] for r in br if r in allrows] for nm, br in blade_rows.items()}
    hf = {nm: np.zeros((len(ui), len(FREQS)), np.float32) for nm in blade_rows}
    spec = np.zeros((len(ui), len(FREQS), T), np.float32)
    for k, p in morlet_iter(x, fs, FREQS):                      # p: events x rows x time
        base = p[..., bl].mean(axis=-1)
        r_ = np.log10(p[..., ew].mean(axis=-1) / base)
        for nm in blade_rows:
            hf[nm][:, k] = r_[:, iis[nm]].mean(axis=1)
        spec[:, k, :] = np.log10(p.mean(axis=1) / base.mean(axis=1)[:, None])
    del x
    # ---- output 2: Kilosort cells
    s = K.Sort(lab, "nlx")
    ur = s.unit_row
    blade_units = {"up": [u for u in s.units if up - 2 <= ur[u] < mid],
                   "lo": [u for u in s.units if mid <= ur[u] <= lo + 2]}
    cells, share, nunits = {}, {}, {}
    psth_bins = np.arange(-0.05, 0.0505, 0.001)
    psth = {}
    for nm, us in blade_units.items():
        sel = np.isin(s.clu, us)
        ts = s.t[sel]
        cu = s.clu[sel]
        cnt = np.zeros(len(t_pk))
        exp_ = np.zeros(len(t_pk))
        fired = np.zeros(len(t_pk))
        H = np.zeros((len(t_pk), len(psth_bins) - 1))
        for e, t0 in enumerate(t_pk):
            a, b = np.searchsorted(ts, t0 + CELL_W[0]), np.searchsorted(ts, t0 + CELL_W[1])
            cnt[e] = b - a
            fired[e] = len(np.unique(cu[a:b]))
            a2, b2 = np.searchsorted(ts, t0 + CELL_B[0]), np.searchsorted(ts, t0 + CELL_B[1])
            exp_[e] = (b2 - a2) * (CELL_W[1] - CELL_W[0]) / (CELL_B[1] - CELL_B[0])
            a3, b3 = np.searchsorted(ts, t0 - 0.05), np.searchsorted(ts, t0 + 0.05)
            H[e] = np.histogram(ts[a3:b3] - t0, psth_bins)[0]
        cells[nm] = np.log2((cnt + 1) / (exp_ + 1))
        share[nm] = fired / max(1, len(us))
        nunits[nm] = len(us)
        psth[nm] = H
    # ---- rows
    for q, i in enumerate(ui):
        r = {"lab": lab, "grp": "ctl" if lab in CTL else "ied", "kind": kind[i], "t": ev_t[i], "t_pk": t_pk[i]}
        for nm in ("up", "lo"):
            r["%s_in" % nm] = inp[nm][i] / noise[nm]
            r["%s_ica" % nm] = ica_in[nm][q]
            r["%s_cells" % nm] = cells[nm][i]
            r["%s_share" % nm] = share[nm][i]
        rows_out.append(r)
    for nm in ("up", "lo"):
        maps["%s|hf_%s" % (lab, nm)] = hf[nm].astype(np.float32)
        maps["%s|psth_%s" % (lab, nm)] = psth[nm][ui].astype(np.float32)
    maps["%s|spec" % lab] = spec.astype(np.float16)
    maps["%s|kind" % lab] = kind[ui]
    maps["%s|csd" % lab] = val[ui].astype(np.float32)
    maps["%s|csdt" % lab] = np.nanmean(c[ui][:, :, (t >= -40) & (t <= 40)], axis=0).astype(np.float32)
    maps["%s|ica_A" % lab] = A.astype(np.float32)
    maps["%s|ica_span" % lab] = span
    meta[lab] = {"up": int(up), "lo": int(lo), "src": int(src), "mid": mid, "n_contacts": int(n), "noise_up": float(noise["up"]),
                 "noise_lo": float(noise["lo"]), "ncomp": ncomp, "ica_pick": ica_pick, "comps": comp_tab,
                 "units_up": nunits["up"], "units_lo": nunits["lo"], "units_all": int(s.units.size),
                 "n": {k_: int(np.sum(kind[use] == k_)) for k_ in ("DS", "BT", "IED")}}
    del c, notch
    print("%-4s sinks %d/%d source %d | ICA %d comps, up->%d lo->%d | units up %d lo %d of %d | %s"
          % (lab, up, lo, src, ncomp, ica_pick["up"], ica_pick["lo"], nunits["up"], nunits["lo"], s.units.size,
             meta[lab]["n"]), flush=True)

maps["freqs"] = FREQS
maps["t"] = t
maps["psth_t"] = (psth_bins[:-1] + 0.0005) * 1000
E = pd.DataFrame(rows_out)
E.to_csv(os.path.join(DATA, "io_events.csv"), index=False)
np.savez_compressed(os.path.join(CACHE, "maps.npz"), **maps)
json.dump(meta, open(os.path.join(DATA, "io_meta.json"), "w"), indent=1)
print("%d events -> io_events.csv" % len(E))
