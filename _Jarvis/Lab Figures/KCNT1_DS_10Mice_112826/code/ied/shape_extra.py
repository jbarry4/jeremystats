"""Shape numbers from the saved 64-contact windows (2 kHz, -300 to +300 ms), the same for Hom IEDs and WT events.

  sink_ms        how long the deepest CSD sink at the peak lasts at half its depth (ms)
  sink_contacts  how many contacts the sink covers at half depth at the peak
  common_mode    median over live contacts of |deflection at the peak| over the largest: near 1 when every contact moves
                 together (a reference or movement artifact), low for a local dentate event
  same_sign      share of live contacts deflecting the same way as the measured contact: a real DS or IED reverses across
                 the dentate layer, an artifact usually does not
  far_ratio      |deflection| on the top 8 live contacts (cortex) over the measured contact's
  hf_ratio       240-420 Hz power at the peak (+-37.5 ms) over the rest of the 600 ms window (EMG / chewing lifts both)
"""
import numpy as np

SP_UM = 20.0
F2 = 2000.0


def fill_bad(L, bad):
    L = L.astype(np.float64).copy()
    good = [i for i in range(L.shape[0]) if (i + 1) not in bad and np.any(L[i])]
    for b in bad:
        i = b - 1
        lo = max([g for g in good if g < i], default=None)
        hi = min([g for g in good if g > i], default=None)
        if lo is not None and hi is not None:
            L[i] = L[lo] + (L[hi] - L[lo]) * (i - lo) / (hi - lo)
    return L


def csd(L):
    C = np.zeros_like(L)
    C[1:-1] = -(L[:-2] - 2 * L[1:-1] + L[2:]) / (SP_UM ** 2)
    K = np.array([0.25, 0.5, 0.25])
    return np.apply_along_axis(lambda v: np.convolve(v, K, mode="same"), 0, C)


def extra(L, hf, band, loud, bad):
    L = fill_bad(L, set(bad))
    n = L.shape[1]
    k0 = n // 2
    lo = max(1, min(band) - 12)
    hi = min(64, max(band) + 12)
    C = csd(L)
    col = C[:, k0 - 2:k0 + 3].mean(1)
    r = col[lo - 1:hi]
    sc = int(np.argmin(r)) + lo
    depth = C[sc - 1, k0 - 10:k0 + 11].min()
    tr = C[sc - 1]
    kk = k0 - 10 + int(np.argmin(C[sc - 1, k0 - 10:k0 + 11]))
    a = kk
    while a > 0 and tr[a] <= 0.5 * depth:
        a -= 1
    b = kk
    while b < n - 1 and tr[b] <= 0.5 * depth:
        b += 1
    sink_ms = (b - a - 1) / F2 * 1000.0
    j = sc - 1
    u, d = j, j
    while u > 0 and col[u - 1] <= 0.5 * col[j]:
        u -= 1
    while d < 63 and col[d + 1] <= 0.5 * col[j]:
        d += 1
    base = np.median(L[:, :300], axis=1, keepdims=True)
    D = L - base
    pk = D[:, k0 - 4:k0 + 5]
    defl = pk[np.arange(64), np.abs(pk).argmax(1)]
    live = [c for c in range(64) if (c + 1) not in bad and np.any(L[c])]
    dl = defl[live]
    m = np.abs(dl).max()
    ref = defl[loud - 1]
    top = [c for c in live][:8]
    w = int(0.0375 * F2)
    pk_hf = hf[k0 - w:k0 + w].mean()
    rest = np.r_[hf[:k0 - 2 * w], hf[k0 + 2 * w:]].mean()
    return {"sink_ms": float(sink_ms), "sink_contacts": int(d - u + 1), "sink_contact": int(sc),
            "common_mode": float(np.median(np.abs(dl)) / m), "same_sign": float(np.mean(np.sign(dl) == np.sign(ref))),
            "far_ratio": float(np.median(np.abs(defl[top])) / max(1e-9, abs(ref))), "hf_ratio": float(pk_hf / max(1e-12, rest))}
