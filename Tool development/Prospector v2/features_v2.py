# -*- coding: utf-8 -*-
"""Prospector v2, step 2: the new measurements per event.

Three families, computed from the same signal Prospector reads (every other
channel, decimated to 1 kHz, 60 Hz notched; bad channels repaired):

  entropy    how irregular the signal is around the event
             - permutation entropy per band, every channel (summarized)
             - spectral entropy, broadband, every channel (summarized)
             - Hjorth mobility and complexity, broadband (summarized)
             - sample entropy and approximate entropy per band, on the
               channel where the event is biggest (theta and beta over
               +-1 s, too few cycles in +-250 ms)
             - Higuchi fractal dimension, broadband, that channel
             - permutation entropy of the event minus its surround (+-1 s),
               per band, that channel
  pac        phase-amplitude coupling (Tort's modulation index) over +-1 s:
             theta phase with low-gamma and with high-gamma amplitude,
             every channel (summarized)
  bandpower  each band's share of power in the event window, on that channel
             and the median over channels

"Summarized" = median, maximum and minimum over the channels, and the value
on the event's channel: four numbers per measure.

Nothing here reads a file; `extract` takes the signal already read.
"""
import math

import numpy as np
from scipy import signal as sg

FS = 1000.0
EVENT_S = 0.25          # event window: +-250 ms
CONTEXT_S = 1.0         # surround / PAC window: +-1 s
PEAK_S = 0.015          # where the event is biggest: +-15 ms
BANDS = [("broad", 1.0, 300.0), ("theta", 4.0, 12.0), ("beta", 13.0, 30.0),
         ("lowgamma", 30.0, 55.0), ("highgamma", 65.0, 120.0)]
SUMS = ("med", "max", "min", "peak")


def _names():
    ent, pac, bp = [], [], []
    for b, _lo, _hi in BANDS:
        ent += ["pe_%s_%s" % (b, s) for s in SUMS]
    ent += ["specent_%s" % s for s in SUMS]
    ent += ["hjorth_mob_%s" % s for s in SUMS]
    ent += ["hjorth_comp_%s" % s for s in SUMS]
    ent += ["sampen_%s" % b for b, _l, _h in BANDS]
    ent += ["apen_%s" % b for b, _l, _h in BANDS]
    ent += ["higuchi_broad"]
    ent += ["pe_vs_surround_%s" % b for b, _l, _h in BANDS]
    for g in ("lowgamma", "highgamma"):
        pac += ["pac_theta_%s_%s" % (g, s) for s in SUMS]
    for b, _l, _h in BANDS[1:]:
        bp += ["relpow_%s_peak" % b, "relpow_%s_med" % b]
    return {"entropy": ent, "pac": pac, "bandpower": bp}


NAMES = _names()
SOS = {b: sg.butter(4, [lo, min(hi, 0.45 * FS)], btype="band", fs=FS,
                    output="sos") for b, lo, hi in BANDS}


def bands_of(x):
    """{band: filtered copy} of a [channels x samples] stretch."""
    return {b: sg.sosfiltfilt(SOS[b], x, axis=-1) for b, _l, _h in BANDS}


def _delay(band):
    hi = dict((b, h) for b, _l, h in BANDS)[band]
    return max(1, int(round(FS / (4.0 * hi))))


def perm_entropy(x, order=4, delay=1):
    """Normalized permutation entropy of each row of x [ch x n]."""
    n = x.shape[-1] - (order - 1) * delay
    if n < 10:
        return np.full(x.shape[0], np.nan)
    emb = np.stack([x[:, k * delay:k * delay + n] for k in range(order)], -1)
    pat = np.argsort(emb, axis=-1)
    code = np.zeros(pat.shape[:2], dtype=np.int64)
    for k in range(order):
        code = code * order + pat[..., k]
    out = np.empty(x.shape[0])
    for c in range(x.shape[0]):
        _u, cnt = np.unique(code[c], return_counts=True)
        p = cnt / cnt.sum()
        out[c] = -(p * np.log(p)).sum()
    return out / np.log(float(math.factorial(order)))


def spectral_entropy(x):
    f, p = sg.periodogram(x, fs=FS, axis=-1, window="hann")
    keep = (f >= 1) & (f <= 300)
    p = p[:, keep] + 1e-30
    p = p / p.sum(-1, keepdims=True)
    return -(p * np.log(p)).sum(-1) / np.log(p.shape[-1])


def hjorth(x):
    d1 = np.diff(x, axis=-1)
    d2 = np.diff(d1, axis=-1)
    v0, v1, v2 = x.var(-1), d1.var(-1), d2.var(-1)
    mob = np.sqrt(v1 / (v0 + 1e-30))
    comp = np.sqrt(v2 / (v1 + 1e-30)) / (mob + 1e-30)
    return mob, comp


def _phi(x, m, r):
    n = x.size - m + 1
    emb = np.stack([x[k:k + n] for k in range(m)], -1)
    d = np.max(np.abs(emb[:, None, :] - emb[None, :, :]), -1)
    return d <= r


def sample_entropy(x, m=2, rf=0.2):
    x = np.asarray(x, float)
    r = rf * x.std()
    if r <= 0:
        return np.nan
    a = _phi(x, m + 1, r)
    b = _phi(x[:-1], m, r)          # same number of templates as m+1
    A = (a.sum() - a.shape[0]) / 2.0
    B = (b.sum() - b.shape[0]) / 2.0
    if A <= 0 or B <= 0:
        return np.nan
    return float(-np.log(A / B))


def approx_entropy(x, m=2, rf=0.2):
    x = np.asarray(x, float)
    r = rf * x.std()
    if r <= 0:
        return np.nan

    def phi(mm):
        c = _phi(x, mm, r).mean(-1)
        return np.log(c).mean()
    return float(phi(m) - phi(m + 1))


def higuchi(x, kmax=10):
    x = np.asarray(x, float)
    n = x.size
    lk, ks = [], []
    for k in range(1, kmax + 1):
        lm = []
        for m in range(k):
            idx = np.arange(m, n, k)
            if idx.size < 2:
                continue
            lm.append(np.abs(np.diff(x[idx])).sum() * (n - 1)
                      / ((idx.size - 1) * k) / k)
        if lm:
            lk.append(np.log(np.mean(lm)))
            ks.append(np.log(1.0 / k))
    if len(ks) < 3:
        return np.nan
    return float(np.polyfit(ks, lk, 1)[0])


def tort_mi(phase, amp, nbins=18):
    """Modulation index of each row: amp [ch x n] by phase [ch x n]."""
    edges = np.linspace(-np.pi, np.pi, nbins + 1)
    idx = np.clip(np.digitize(phase, edges) - 1, 0, nbins - 1)
    out = np.empty(phase.shape[0])
    for c in range(phase.shape[0]):
        s = np.bincount(idx[c], weights=amp[c], minlength=nbins)
        n = np.bincount(idx[c], minlength=nbins)
        m = s / np.maximum(n, 1)
        p = m / max(m.sum(), 1e-30) + 1e-30
        out[c] = (np.log(nbins) + (p * np.log(p)).sum()) / np.log(nbins)
    return out


def _sum4(v, peak):
    return [np.nanmedian(v), np.nanmax(v), np.nanmin(v), v[peak]]


def extract(clean, bands, i0):
    """Every new measurement for one event at sample i0 of a read stretch.

    `clean` [ch x n] is the notched 1 kHz signal; `bands` its band copies.
    Returns {family: 1-D array} or None when the windows do not fit."""
    E = int(EVENT_S * FS)
    C = int(CONTEXT_S * FS)
    P = int(PEAK_S * FS)
    n = clean.shape[1]
    if i0 - C < 0 or i0 + C + 1 > n:
        return None
    ev = slice(i0 - E, i0 + E + 1)
    cx = slice(i0 - C, i0 + C + 1)
    seg = clean[:, i0 - P:i0 + P + 1]
    peak = int(np.argmax(np.abs(seg - np.median(clean[:, cx], -1,
                                                 keepdims=True)).max(-1)))
    ent, pac, bp = [], [], []
    pe_ev = {}
    for b, _l, _h in BANDS:
        src = clean if b == "broad" else bands[b]
        pe = perm_entropy(src[:, ev], 4, _delay(b))
        pe_ev[b] = pe
        ent += _sum4(pe, peak)
    ent += _sum4(spectral_entropy(clean[:, ev]), peak)
    mob, comp = hjorth(clean[:, ev])
    ent += _sum4(mob, peak) + _sum4(comp, peak)
    for fn in (sample_entropy, approx_entropy):
        for b, _l, _h in BANDS:
            src = clean if b == "broad" else bands[b]
            # A slow band has too few cycles in +-250 ms to have an
            # entropy: theta and beta are taken over +-1 s instead.
            x = src[peak, cx if b in ("theta", "beta") else ev]
            d = 1 if b == "broad" else _delay(b)
            ent.append(fn(x[::d]))
    ent.append(higuchi(clean[peak, ev]))
    for b, _l, _h in BANDS:
        src = clean if b == "broad" else bands[b]
        sur = perm_entropy(src[peak:peak + 1, cx], 4, _delay(b))[0]
        ent.append(pe_ev[b][peak] - sur)
    ph = np.angle(sg.hilbert(bands["theta"][:, cx], axis=-1))
    for g in ("lowgamma", "highgamma"):
        amp = np.abs(sg.hilbert(bands[g][:, cx], axis=-1))
        pac += _sum4(tort_mi(ph, amp), peak)
    pw = {b: (bands[b][:, ev] ** 2).mean(-1) for b, _l, _h in BANDS[1:]}
    tot = sum(pw.values()) + 1e-30
    for b, _l, _h in BANDS[1:]:
        r = pw[b] / tot
        bp += [r[peak], np.median(r)]
    return {"entropy": np.array(ent, np.float32),
            "pac": np.array(pac, np.float32),
            "bandpower": np.array(bp, np.float32)}
