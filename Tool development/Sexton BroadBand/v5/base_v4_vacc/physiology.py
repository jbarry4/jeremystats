"""Label-free evidence from a single awake block. No anatomy-guided choice of contacts."""
import numpy as np
from scipy import signal
from scipy.fft import rfft, rfftfreq, irfft
from scipy.ndimage import gaussian_filter1d
from features import FS, GROUP, SAMPLES, validate

GAMMA = ((30, 50), (60, 80), (100, 150))
AUX = ("ica_slow", "ica_mid", "ica_fast", "ica_csd", "ica_dominance", "ica_valid",
       "source", "sink", "bilateral", "events", "ds_valid")
FREQ = rfftfreq(SAMPLES, 1/FS)


def whiten_ica(x, k=5):
    """PCA-whitened symmetric FastICA. Reject an unresolved rotation."""
    cov = (x @ x.T) / x.shape[1]
    val, vec = np.linalg.eigh(cov.astype("d"))
    k = min(k, int((val > val[-1]*1e-5).sum()))
    if k < 2:
        return None
    basis = vec[:, -k:]
    scale = np.sqrt(val[-k:])
    white = ((basis.T / scale[:, None]).astype("f") @ x)
    sample = white[:, ::3].astype("d")
    w = np.eye(k)
    for _ in range(90):
        g = np.tanh(w @ sample)
        wx = g @ sample.T / sample.shape[1] - (1 - (g*g).mean(1))[:, None]*w
        u, _, vt = np.linalg.svd(wx, full_matrices=False)
        new = u @ vt
        delta = np.max(abs(1-abs(np.diag(new @ w.T))))
        w = new
        if delta < .002:
            mixing = (basis*scale) @ w.T
            return mixing, w.astype("f") @ white
    return None


def gamma(x, d, out):
    # Keep voltage channels contiguous, before computing individual component CSD.
    z = rfft(x * signal.windows.tukey(SAMPLES, .08).astype("f"), axis=2)
    z[:, :, (FREQ < 25) | (FREQ > 200)] = 0
    band = irfft(z, axis=2)[:, :, 48:-48:2]
    r = len(d)
    decomp = whiten_ica(np.ascontiguousarray(band.transpose(1,0,2)).reshape(r, -1))
    if decomp is None:
        return
    mix, sources = decomp
    s = sources.reshape(len(sources), GROUP, -1)
    f = rfftfreq(s.shape[-1], 2/FS)
    p = np.mean(abs(rfft(s, axis=2))**2, 1)
    # Absolute curvature removes the arbitrary sign of each ICA component.
    c = np.gradient(np.gradient(mix, d, axis=0), d, axis=0)
    e = c**2
    denom = np.maximum(e.sum(1), 1e-18)
    for j, (low, high) in enumerate(GAMMA):
        power = e @ p[:, (f >= low) & (f < high)].sum(1)
        out[:, j] = np.clip(np.log((power+1e-12)/(np.median(power)+1e-12)), -4, 4)
    out[:, 3] = np.clip(np.log(denom / np.median(denom)), -4, 4)
    out[:, 4] = e.max(1)/denom
    out[:, 5] = 1
    out[[0, -1], :6] = 0


def dentate(x, d, out):
    """Candidate events, with no DS subtype or blade count assigned."""
    pitch = np.median(np.diff(d))
    if pitch > 60 or len(d) < 9:
        return 0
    y = signal.sosfiltfilt(signal.butter(3, [5, 100], btype="band", fs=FS, output="sos"), x, axis=2)
    y = gaussian_filter1d(y, max(.65, 38/pitch), axis=1, mode="nearest")
    c = -np.gradient(np.gradient(y, d, axis=1), d, axis=1)
    c[:, :2] = 0
    c[:, -2:] = 0
    std = np.median(abs(c[:, :, 100:-100:5]), axis=(0,2))*1.4826
    c /= np.maximum(std, max(np.median(std[2:-2])*.5, 1.e-8))[None, :, None]
    accepted = []
    for j, trace in enumerate(c):
        peaks, props = signal.find_peaks(trace.max(0), height=7, distance=int(.09*FS),
                                        width=(.004*FS, .040*FS))
        for t in peaks:
            if not 110 < t < SAMPLES-90 or abs(x[j, :, t-18:t+19]).max() > 3000:
                continue
            col = trace[:, t-2:t+3].mean(1) - trace[:, t-100:t-62].mean(1)
            h = col.argmax()
            if col[h] < 5 or (abs(col) > 5).mean() > .5:
                continue
            dist = d - d[h]
            lo = -col[(dist >= 60) & (dist <= 500)].min(initial=0)
            hi = -col[(dist <= -60) & (dist >= -500)].min(initial=0)
            if max(lo, hi) < .25*col[h]:
                continue
            accepted.append((col/col[h], min(lo, hi) >= .25*col[h]))
    if len(accepted) >= 3:
        profiles = np.stack([a[0] for a in accepted]).clip(-2, 2)
        out[:, 6] = np.maximum(profiles, 0).mean(0)*3
        out[:, 7] = np.maximum(-profiles, 0).mean(0)*3
        out[:, 8] = np.mean([a[1] for a in accepted])
        out[:, 9] = min(2, np.log1p(len(profiles))/3)
        out[:, 10] = 1
        out[[0, 1, -2, -1], 6:] = 0
    return len(accepted)


def evidence(x, d, bad, nyquist):
    validate(d, bad)
    out = np.zeros((len(d), len(AUX)), "f")
    # Do not span a broken electrode or infer a missing channel's ICA loading.
    ids = np.flatnonzero(~bad)
    gap = np.diff(ids) > 1
    split = np.flatnonzero(gap | (np.diff(d[ids]) > 1.6*np.median(np.diff(d)))) + 1
    total = 0
    for group in np.split(ids, split):
        if len(group) < 8:
            continue
        depth = d[group].astype("d")
        v = np.ascontiguousarray(x[:, group], dtype="f")
        v -= v.mean(1, keepdims=True)
        temp = out[group]
        if nyquist >= 200 and np.median(np.diff(depth)) <= 60:
            gamma(v, depth, temp)
        total += dentate(v, depth, temp)
        out[group] = temp
    if not np.isfinite(out).all():
        raise RuntimeError("Nonfinite physiology")
    return out, total
