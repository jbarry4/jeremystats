"""Token grids for Sexton v5. Pitch 40 um is the v4 grid, untouched. Pitch 20 um keeps every
contact of 20 um probes (IBL, Visual Coding raw), which the 40 um grid point-samples at every
second contact. NumPy only, so the scorer and a portable engine can use it."""
import numpy as np
from scipy.special import softmax

from engine import LENGTH, PITCH, grid, interp


def length(pitch=PITCH):
    """Tokens covering the v4 span of 4,120 um at this pitch."""
    return int(round(LENGTH * PITCH / pitch))


def grid5(depth, pitch=PITCH):
    if pitch == PITCH:
        return grid(depth)
    n = int(np.ceil((depth[-1] - depth[0]) / pitch)) + 1
    if not 2 <= n <= length(pitch):
        raise ValueError("Outside the supported depth span")
    return depth[0] + pitch * np.arange(n, dtype="f")


def pooled(x, source, target, pitch=PITCH):
    """Triangle average over contacts within one pitch of each token (half-width = pitch).
    Equal to interpolation where contacts are a pitch apart; on 20 um probes at a 40 um grid it
    weighs the skipped contacts in (0.25, 0.5, 0.25). Falls back to interpolation across gaps."""
    w = np.maximum(0, 1 - abs(target[:, None] - source[None, :]) / pitch).astype("f")
    total = w.sum(1, keepdims=True)
    linear = interp(x, source, target)
    mean = np.einsum("gc,...cf->...gf", w / np.maximum(total, 1e-6), x)
    return np.where(total[:, :] > 1e-6, mean, linear).astype("f")


def token_labels(g, d, y, pitch=PITCH):
    """A token takes the label of a contact within 22 um (v4 rule at 40 um). At finer pitch a token
    takes it within 12 um, or between two contacts at most 44 um apart that carry the same label."""
    j = abs(g[:, None] - d).argmin(1)
    dist = abs(g - d[j])
    if pitch == PITCH:
        return np.where(dist <= 22, y[j], -1)
    out = np.where(dist <= 12, y[j], -1)
    lo = (np.searchsorted(d, g, side="right") - 1).clip(0, len(d) - 1)
    hi = (lo + 1).clip(0, len(d) - 1)
    mid = (dist > 12) & (hi > lo) & (d[hi] - d[lo] <= 44) & (y[lo] == y[hi]) & (g >= d[lo]) & (g <= d[hi])
    return np.where(mid, y[lo], out)


def probabilities5(z, depth, t, pitch=PITCH):
    """Contact probabilities from token scores at the model's pitch."""
    return softmax(interp(z, grid5(depth, pitch), depth) / t, -1)
