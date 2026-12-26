# -*- coding: utf-8 -*-
"""Anatomical-order decoding: the layer sequence down a probe as a hidden Markov chain over its rows.

Layers follow each other in a fixed order along a probe (oriens, pyramidale, radiatum, lacunosum-moleculare,
molecular layer, granule layer, hilus, ...), so a row's layer depends on its neighbours'. Transitions are
counted on a 20 um grid from training units' row labels (tiers A and B: each labelled row's label is
carried to the grid points nearest it), lightly smoothed, and raised to the power (row spacing / 20 um) for
a probe with another spacing. Viterbi then finds the most probable layer sequence given the model's per-row
probabilities. Training units only: the matrix never sees development or test labels.
"""
import numpy as np

GRID_UM = 20.0


def transitions(units, n_cls, tiers=('A', 'B'), alpha=0.5):
    """(n_cls, n_cls) row-stochastic transition matrix per 20 um step down the probe."""
    C = np.zeros((n_cls, n_cls))
    for u in units:
        if u.rec.get('tier') not in tiers:
            continue
        ok = u.layer >= 0
        if ok.sum() < 2:
            continue
        d = np.asarray(u.depth, float)[ok]
        lab = np.asarray(u.layer)[ok]
        o = np.argsort(d, kind='stable')
        d, lab = d[o], lab[o]
        g = np.arange(d[0], d[-1] + 1e-6, GRID_UM)
        j = np.clip(np.searchsorted(d, g), 1, len(d) - 1)
        j = np.where(np.abs(d[j - 1] - g) <= np.abs(d[j] - g), j - 1, j)
        gl = lab[j]
        np.add.at(C, (gl[:-1], gl[1:]), 1.0)
    C += alpha
    return C / C.sum(axis=1, keepdims=True)


def for_spacing(T, spacing_um):
    """The transition matrix for one step of spacing_um (a fractional power of the 20 um matrix)."""
    k = max(0.25, float(spacing_um) / GRID_UM)
    if abs(k - 1.0) < 1e-6:
        return T
    from scipy.linalg import fractional_matrix_power
    M = np.real(fractional_matrix_power(T, k))
    M = np.clip(M, 1e-6, None)
    return M / M.sum(axis=1, keepdims=True)


def stationary(T, iters=500):
    """The layer frequencies the chain implies (left eigenvector of T by power iteration): the class prior that
    the model's per-row posteriors already carry."""
    p = np.full(T.shape[0], 1.0 / T.shape[0])
    for _ in range(iters):
        p = p @ T
    return p / p.sum()


def viterbi(P, T, floor=1e-6, prior=None):
    """Most probable label path for per-row probabilities P (R, K) under transitions T (K, K). With prior (K,),
    the emissions are P / prior (scaled likelihoods, the hybrid-HMM form): the posteriors already hold the class
    prior and the chain holds it again, which favours long common layers over thin ones (12-14: at 50 um pitch
    the chain merged both granule blades across a one-row hilus)."""
    R, K = P.shape
    lE = np.log(np.maximum(P, floor))
    if prior is not None:
        lE = lE - np.log(np.maximum(np.asarray(prior, float), floor))[None, :]
    lT = np.log(np.maximum(T, floor))
    dp = lE[0].copy()
    bp = np.zeros((R, K), int)
    for i in range(1, R):
        sc = dp[:, None] + lT
        bp[i] = sc.argmax(axis=0)
        dp = sc.max(axis=0) + lE[i]
    path = np.zeros(R, int)
    path[-1] = int(dp.argmax())
    for i in range(R - 1, 0, -1):
        path[i - 1] = bp[i, path[i]]
    return path


def _runs(mask):
    idx = np.flatnonzero(mask)
    return np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1) if len(idx) else []


def band_center_hit(pred, truth, depth, cls, pitch):
    """Share of the labelled bands of class cls (each contiguous run of rows: the granule layer's two blades
    are two bands) whose centre has a predicted band of that class centred within one contact of it. None when
    the truth has no such rows; 0 when the class is never predicted. (The first version compared the mean of
    all labelled rows, which for two blades falls in the hilus.)"""
    t_runs = _runs(np.asarray(truth) == cls)
    if not t_runs:
        return None
    p_runs = _runs(np.asarray(pred) == cls)
    if not p_runs:
        return 0.0
    pc = np.array([np.mean(depth[r]) for r in p_runs])
    return float(np.mean([np.min(np.abs(pc - np.mean(depth[t]))) <= pitch + 1e-6 for t in t_runs]))
