"""Vendored from Sexton v4 engine.py (Leadline Hippocampus); only the import is package-relative.

Portable inference for Sexton v4. No PyTorch, network, registry or atlas needed."""
from pathlib import Path
import numpy as np
from scipy.special import softmax, erf

from .features import N_FEATURES, stream_blocks, validate

CLASSES = ("ctx", "wm", "alv", "ca1so", "ca1sp", "ca1sr", "ca1slm", "ml_up",
           "gcl", "hil", "ml_lo", "ca3", "ca2", "sub", "th", "other")
PITCH = 40.
WIDTH, HEADS, LAYERS, LENGTH = 96, 4, 3, 104
SHIFTS = (0, -1, 1, -3, 3)


def grid(depth):
    """40 um tokens, always restore probabilities to measured contacts."""
    n = int(np.ceil((depth[-1] - depth[0]) / PITCH)) + 1
    if not 2 <= n <= LENGTH:
        raise ValueError("Outside the supported depth span of 40 to 4,120 um")
    return depth[0] + PITCH * np.arange(n, dtype="f")


def interp(x, source, target):
    j = np.searchsorted(source, target).clip(1, len(source)-1)
    t = ((target-source[j-1])/(source[j]-source[j-1])).clip(0, 1).astype("f")[:, None]
    return x[..., j-1, :] * (1-t) + x[..., j, :] * t


def bias():
    """Fixed local, dorsal, ventral and global attention kernels on physical depth."""
    i = np.arange(LENGTH)
    d = i[None, :] - i[:, None]
    return np.stack([-abs(d)/3, -abs(d+6)/6, -abs(d-6)/6, d*0]).astype("f")


def path(prob, depth, transition):
    """Maximum likelihood path with a per-20 um training-only transition prior."""
    scores = np.log(np.maximum(prob, 1e-8))
    pointers = []
    cache = {}
    dp = scores[0]
    for s, dz in zip(scores[1:], np.diff(depth)):
        step = max(1, round(float(dz)/20))
        if step not in cache:
            cache[step] = np.log(np.maximum(np.linalg.matrix_power(transition, step), 1e-8))
        a = dp[:, None] + cache[step]
        pointers.append(a.argmax(0))
        dp = s + a.max(0)
    result = [int(dp.argmax())]
    for ptr in reversed(pointers):
        result.append(int(ptr[result[-1]]))
    return np.array(result[::-1])


def logits(x, weights):
    """NumPy copy of the training network, checked against torch at export."""
    def linear(z, name):
        return z @ weights[name + ".weight"].T + weights[name + ".bias"]

    def norm(z, name):
        return ((z - z.mean(-1, keepdims=True)) / np.sqrt(z.var(-1, keepdims=True) + 1.e-5)
                * weights[name + ".weight"] + weights[name + ".bias"])

    def gelu(z):
        return .5*z*(1 + erf(z/np.sqrt(np.float32(2))))

    n = len(x)
    padded = np.pad(x, ((3, 3), (0, 0)))
    local = np.concatenate([padded[3+k:3+k+n] for k in SHIFTS], -1)
    h = gelu(linear(local, "stem"))
    for i in range(LAYERS):
        pre = f"blocks.{i}."
        qkv = linear(norm(h, pre+"ln1"), pre+"qkv")
        q, k, v = qkv.reshape(n, 3, HEADS, -1).transpose(1, 2, 0, 3)
        scores = (q @ k.swapaxes(1, 2)) * (q.shape[-1] ** -.5) + bias()[:, :n, :n]
        att = (softmax(scores, axis=-1) @ v).transpose(1, 0, 2).reshape(n, WIDTH)
        h += linear(att, pre+"out")
        h += linear(gelu(linear(norm(h, pre+"ln2"), pre+"up")), pre+"down")
    return linear(norm(h, "ln"), "layer")


def probabilities(z, depth, t):
    return softmax(interp(z, grid(depth), depth) / t, -1)


class Model:
    def __init__(self, file):
        with np.load(Path(file), allow_pickle=False) as z:
            self.w = dict(z)
        self.channels = int(self.w["features"])
        self.arm = str(self.w.get("arm", "depth1"))
        if tuple(self.w["classes"]) != CLASSES or self.channels not in (N_FEATURES, N_FEATURES+11, N_FEATURES+24):
            raise ValueError("Incompatible bundle")
        self.split = str(self.w["split"])

    def predict(self, blocks, depth, bad):
        validate(depth, bad)
        if blocks.shape[1:] != (len(depth), self.channels) or not 1 <= len(blocks) <= 24:
            raise ValueError("Unexpected number or shape of signal blocks")
        x = interp(blocks.mean(0), depth, grid(depth))
        p = probabilities(logits(x, self.w), depth, float(self.w["temperature"]))
        return p, path(p, depth, self.w["transition"])

    def stream(self, windows_uv, depth, bad, nyquist):
        """Yield a revised reading after every 24.576 seconds of awake window input."""
        depth, bad = np.asarray(depth, "f"), np.asarray(bad, bool)
        blocks = []
        for b in stream_blocks(windows_uv, depth, bad, nyquist):
            if self.channels!=N_FEATURES:
                raise ValueError("Auxiliary models require explicitly prepared evidence or availability masks")
            blocks.append(b)
            yield self.predict(np.stack(blocks), depth, bad)
