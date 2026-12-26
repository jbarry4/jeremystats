"""Vendored unchanged from Sexton v4 features.py (Leadline Hippocampus).

Streaming laminar evidence. Windows are awake, dorsal first, in microvolts."""
import numpy as np
from scipy.fft import rfft, rfftfreq

FS, SAMPLES, GROUP, BLOCKS = 1250, 2560, 12, 4
BANDS = [(1.5, 5), (5, 11), (11, 22), (22, 45), (60, 95), (125, 230), (240, 300)]
PER_BAND = 12
N_FEATURES = PER_BAND * len(BANDS) + 1
FREQ = rfftfreq(SAMPLES, 1 / FS)
TAPER = np.hanning(SAMPLES).astype("f")


def validate(depth, bad):
    if depth.ndim != 1 or len(depth) < 6 or bad.shape != depth.shape:
        raise ValueError("Expected one shank with at least six ordered rows")
    if not np.isfinite(depth).all() or not (np.diff(depth) > 0).all():
        raise ValueError("Depth must strictly increase in micrometers")
    if np.count_nonzero(~bad) < 4:
        raise ValueError("Fewer than four usable contacts")


def neighbors(d, distance):
    target = d + distance
    i = np.searchsorted(d, target).clip(1, len(d) - 1)
    return np.where(abs(d[i-1] - target) < abs(d[i] - target), i-1, i)


def energy(z):
    return (np.square(z.real) + np.square(z.imag)).mean(axis=-1)


def relative(v):
    v = np.log(np.maximum(v, 1.e-10))
    return np.clip(v - np.median(v), -5, 5)


def block_features(x, depth, bad, nyquist):
    """One group of 12 windows. No statistics across recordings or from labels."""
    validate(depth, bad)
    if x.shape != (GROUP, len(depth), SAMPLES) or not np.isfinite(x).all():
        raise ValueError("Invalid LFP window block")
    d = depth[~bad]
    x = x[:, ~bad].astype(np.float32)
    x -= x.mean(2, keepdims=True)
    x -= x.mean(1, keepdims=True)
    # Winsorize whole windows by a single gain to limit transients without
    # changing relative contact gains or the sign of spatial derivatives.
    scale = np.sqrt(np.mean(x*x, axis=(1, 2)))
    if np.median(scale) < 1.e-5:
        raise ValueError("No differential signal")
    x /= np.maximum(scale, np.median(scale) * 0.5)[:, None, None]
    z = rfft(x * TAPER, axis=-1, workers=1)
    up, down = neighbors(d, -80), neighbors(d, 80)
    far_up, far_down = neighbors(d, -240), neighbors(d, 240)
    # Second spatial difference with linear interpolation weights on irregular rows.
    da, db = (d - d[up]).clip(0), (d[down] - d).clip(0)
    a = (db / np.maximum(da + db, 1)).astype("f")[:, None, None]
    valid = (da > 0) & (db > 0)
    result = np.zeros((len(depth), N_FEATURES), "f")
    result[:, -1] = bad
    for i, (lo, hi) in enumerate(BANDS):
        if hi > nyquist:
            continue  # band mask remains false
        iz = (FREQ >= lo) & (FREQ < hi)
        f = np.ascontiguousarray(z[:, :, iz].transpose(1, 0, 2))
        e = energy(f)
        power = e.mean(1)
        dif = f[down] - f[up]
        csd = f - (a * f[up] + (1 - a) * f[down])
        csd_p = energy(csd).mean(1)
        csd_p[~valid] = np.median(csd_p[valid]) if valid.any() else 0
        cols = [relative(power), relative(energy(dif).mean(1)), relative(csd_p),
                relative(np.median(e, axis=1)), np.log1p(e.std(1) / (power + 1.e-8))]
        # Signed local phase retains reversals that a power-only model loses.
        for j in (far_up, far_down):
            cross = (f * f[j].conj()).mean((1, 2)) / np.sqrt(power * power[j] + 1.e-10)
            cols.extend((cross.real, cross.imag))
        cols.extend((relative(energy(f[down] - f).mean(1)),
                     relative(energy(f - f[up]).mean(1)), np.ones(len(d))))
        result[~bad, i*PER_BAND:(i+1)*PER_BAND] = np.stack(cols, 1)
    if not np.isfinite(result).all():
        raise ValueError("Nonfinite laminar tokens")
    return result


def stream_blocks(windows, depth, bad, nyquist):
    """Consume at most 98.304 s, retaining only a single input block."""
    it = iter(windows)
    group = np.empty((GROUP, len(depth), SAMPLES), "f")
    for _ in range(BLOCKS):
        for i in range(GROUP):
            w = next(it, None)
            if w is None:
                return
            if w.shape != group.shape[1:]:
                raise ValueError("Each window must have shape (contacts, 2560)")
            group[i] = w
        yield block_features(group, depth, bad, nyquist)
