"""Exact tests over the nine tested mice (2 WT, 4 Het, 3 Hom): every relabeling that keeps the group sizes (1,260 of them)."""
import itertools

import numpy as np
from scipy import stats as st


def relabelings(n_wt=2, n_het=4, n=9):
    out = []
    for wt in itertools.combinations(range(n), n_wt):
        rest = [i for i in range(n) if i not in wt]
        for het in itertools.combinations(rest, n_het):
            g = np.full(n, 2.0)
            g[list(wt)] = 0
            g[list(het)] = 1
            out.append(g)
    return np.array(out)


PERMS = relabelings()


def dose_rho(dose, x):
    """Spearman rho of x with gene dose and its exact two-sided P over every relabeling."""
    r = st.spearmanr(dose, x)[0]
    null = np.array([st.spearmanr(g, x)[0] for g in PERMS])
    return float(r), float(np.mean(np.abs(null) >= abs(r) - 1e-12))


def wt_lowest(dose, x):
    """How often a relabeling puts both 'WT' mice below every other mouse (one-sided, exact), and whether the real one does."""
    real = bool(np.max(x[dose == 0]) < np.min(x[dose > 0]))
    hits = np.mean([np.max(x[g == 0]) < np.min(x[g > 0]) for g in PERMS])
    return float(hits), real


def pf(p):
    return "< 0.001" if p < 0.001 else ("%.3f" % p if p < 0.01 else "%.2f" % p if p >= 0.1 else "%.3f" % p)
