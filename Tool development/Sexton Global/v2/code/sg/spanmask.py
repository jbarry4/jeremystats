# -*- coding: utf-8 -*-
"""Features a shorter or sparser probe could not compute (review round 3, 12-25).

The features of a bin come from the full Neuropixels shank. A probe that covers only some of those bins (a short
span, or one contact every 50 or 100 um) cannot compute the features that need neighbors it lacks:
  lf_loc_*         local reference: needs 4 of the 8 bins 80-200 um away
  lf_csd_*         second spatial difference: needs the bins 80 um above and below
  lf_corr_{up,dn}k correlation with the bin k x 40 um above / below
  lf_theta_rev_*   theta phase 400 um above / below
missing(names, y, present) returns the (n_bins, n_features) mask of values to set missing; bins that are not present
are missing whole. The same rules drive the probe emulation (sg.paper emulate) and the training augmentation
(sg.train --edgemask / --thin), so the model is trained on what short and sparse probes really give it.
"""
import numpy as np

RING = (-200, -160, -120, -80, 80, 120, 160, 200)


def rules(names):
    """Column groups per rule: {rule: int array of columns}."""
    g = {'loc': [], 'csd': [], 'theta_up': [], 'theta_dn': []}
    for j, nm in enumerate(names):
        if nm.startswith('lf_loc_'):
            g['loc'].append(j)
        elif nm.startswith('lf_csd_'):
            g['csd'].append(j)
        elif nm.startswith('lf_corr_'):
            k = int(nm[-1])
            g.setdefault(('up' if '_up' in nm else 'dn', k), []).append(j)
        elif nm == 'lf_theta_rev_up':
            g['theta_up'].append(j)
        elif nm == 'lf_theta_rev_dn':
            g['theta_dn'].append(j)
    return {k: np.array(v, int) for k, v in g.items() if v}


def missing(names, y, present, R=None):
    R = R if R is not None else rules(names)
    y = np.round(np.asarray(y, float)).astype(np.int64)
    present = np.asarray(present, bool)
    have = y[present]

    def has(d):
        return np.isin(y + d, have)
    n = len(y)
    M = np.zeros((n, len(names)), bool)
    M[~present] = True
    for k, cols in R.items():
        if k == 'loc':
            bad = sum(has(d).astype(int) for d in RING) < 4
        elif k == 'csd':
            bad = ~(has(80) & has(-80))
        elif k == 'theta_up':
            bad = ~has(400)
        elif k == 'theta_dn':
            bad = ~has(-400)
        else:
            side, kk = k
            bad = ~has(40 * kk if side == 'up' else -40 * kk)
        M[np.ix_(bad & present, cols)] = True
    return M


def pitch_pattern(y, pitch, offset=0.0):
    """Bins that hold a contact when contacts sit every `pitch` um from the top (less offset): bin c is present when
    some contact top - pitch x m (m = 0, 1, ...) falls in [c - 20, c + 20)."""
    y = np.asarray(y, float)
    top = float(y.max()) + 20.0 - offset
    lo = (top - y - 20.0) / pitch
    m = np.floor((top - y + 20.0) / pitch)
    return (m > lo) & (m >= 0)
