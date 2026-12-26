"""Vendored from Sexton v5 decode5.py (Leadline Hippocampus); only the import is package-relative.

Layer decoding for Sexton v5. NumPy only, shared by the scorer and the desktop wrapper.

engine.path (v4) adds the log of a per-20 um transition matrix learned from training labels.
The network already sees the whole shank, so that prior counts smoothness twice: decoded calls
had 9.6 segments per probe where the labels have 13.2, and thin cell layers were merged away.

tgain scales the log prior. In "order" mode only transitions inside the training layer order
(at least RARE per step) are scaled; rarer ones keep their full cost, so the call still follows
the layer order. tgain 0 in order mode is the v5 decoder: the most probable call per contact
among paths that keep the layer order.
"""
import numpy as np

from .engine import path

RARE = 1e-3   # a transition rarer than this per step is out of the training layer order


def step_matrix(transition, dz, cache):
    step = max(1, round(float(dz) / 20))
    if step not in cache:
        cache[step] = np.linalg.matrix_power(transition, step)
    return cache[step]


def window_max(prob, k=1):
    """Per contact and layer, the largest probability of that layer within k contacts: a lower bound on
    the chance that the layer is labeled within k contacts (exact for a layer thicker than the window)."""
    out = prob.copy()
    for s in range(1, k + 1):
        out[s:] = np.maximum(out[s:], prob[:-s])
        out[:-s] = np.maximum(out[:-s], prob[s:])
    return out


def decode(prob, depth, transition, tgain=1., tmode="scale"):
    """engine.path itself at tgain 1; otherwise the scaled or order-only prior.

    "mbr" (minimum Bayes risk for within one contact): the path that keeps the layer order and maximizes
    the expected number of contacts whose call matches a label within one contact, with each layer's
    chance taken from window_max; a step out of the training order costs three contacts. "mbrlog" is the
    same windowed probability decoded like the v5 decoder (log scores, order only). "orderboth" is the v5
    decoder with the training layer order allowed in either direction."""
    if tgain == 1. and tmode not in ("mbr", "mbrlog"):
        return path(prob, depth, transition)
    if tmode == "mbr":
        scores = window_max(prob, 1)
    elif tmode == "mbrlog":
        scores = np.log(np.maximum(window_max(prob, 1), 1e-8))
    else:
        scores = np.log(np.maximum(prob, 1e-8))
    pointers, cache, costs, dp = [], {}, {}, scores[0]
    for s, dz in zip(scores[1:], np.diff(depth)):
        step = max(1, round(float(dz) / 20))
        if step not in costs:
            tp = step_matrix(transition, dz, cache)
            logt = np.log(np.maximum(tp, 1e-8))
            if tmode == "mbr":
                costs[step] = np.where(tp >= RARE, 0., -3.)
            elif tmode in ("order", "mbrlog"):
                costs[step] = np.where(tp >= RARE, tgain * logt, logt)
            elif tmode == "orderboth":
                # The layer order read either way along the probe: a probe that crosses the hippocampus from
                # below (or a second time, on a long oblique track) meets the layers in reverse.
                costs[step] = np.where((tp >= RARE) | (tp.T >= RARE), tgain * logt, logt)
            else:
                costs[step] = tgain * logt
        a = dp[:, None] + costs[step]
        pointers.append(a.argmax(0))
        dp = s + a.max(0)
    result = [int(dp.argmax())]
    for ptr in reversed(pointers):
        result.append(int(ptr[result[-1]]))
    return np.array(result[::-1])


def shape(pred, y, d, transition):
    """Segments in the call and in the labels, and calls that step out of the training layer order."""
    lab = y[y >= 0]
    cache = {}
    rare = sum(step_matrix(transition, dz, cache)[a, b] < RARE for a, b, dz in zip(pred[:-1], pred[1:], np.diff(d)))
    return dict(segments=1 + int((pred[1:] != pred[:-1]).sum()),
                true_segments=1 + int((lab[1:] != lab[:-1]).sum()) if len(lab) else 0, rare=int(rare))
