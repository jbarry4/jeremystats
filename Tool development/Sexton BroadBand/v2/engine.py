# -*- coding: utf-8 -*-
"""The v2 model: probes as windows, labels, folds, training, placement, scores.

Window = 64 rows of the 20 um grid (an H3's 1.26 mm). Every public probe is
cut into windows that hold some hippocampus; each window's features are made
from the probe's stored arrays the way an H3 there would see them:
  * probe-relative features are re-centred on the window's own median row;
  * theta phase and coherence are re-referenced to the window's strongest
    theta row (exactly, from the stored cross-spectra);
  * ripple and dentate-spike features exist only if the row they were
    detected on lies inside the window; landmarks likewise;
  * each row also sees its neighbours 3, 6 and 12 rows away.
Labels are the Seahorse laminae at each row's atlas position (raw), or after
the landmark refinement (refined). Placement slides the window along its own
track (+-600 um) and scores layer probabilities, optionally with landmark
anchors calibrated on the training probes.
"""
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths as P  # noqa: E402
import common as C  # noqa: E402  (v1: atlas labels and classes)

WIN = 64
STRIDE = 8
SHIFTS = np.arange(-600, 601, 20.0)
OFFS = [-12, -6, -3, 3, 6, 12]
K = len(C.CLASSES)
HIPPO_I = np.array([C.CI[c] for c in C.HIPPO])
LABELLED = ('ibl', 'steinmetz', 'allen_vc', 'allen_vbn', 'openscope')
CENTER = ['lfp_', 'csd_', 'theta_delta_th', 'ripple_beta_nth', 'ripple_evoked']
EVENT_RIP = ['ripple_evoked', 'spw_lfp', 'spw_csd']
EVENT_DS = ['ds_lfp', 'ds_csd']
LM_EVENT = {'rip': 'ripple_row', 'spw_sink': 'ripple_row', 'hilus': 'hilus_row', 'ds_rev': 'hilus_row',
            'ds1_up': 'hilus_row', 'ds2_up': 'hilus_row', 'ds1_lo': 'hilus_row', 'ds2_lo': 'hilus_row'}
# where each landmark sits in the laminae (calibrated offsets are added on top)
LM_REF = {'rip': ('center', 'ca1sp'), 'spw_sink': ('center', 'ca1sr'), 'theta_rev': ('first', 'ca1sr'),
          'theta_max': ('first', 'ml_up'), 'ds1_up': ('first', 'ml_up'), 'ds2_up': ('first', 'gcl'),
          'ds_rev': ('first', 'gcl'), 'hilus': ('center', 'hil'), 'ds1_lo': ('first', 'ml_lo'),
          'ds2_lo': ('first', 'ml_lo'), 'sgam_max': ('center', 'ca1sr'), 'mgam_max': ('first', 'ml_up')}

_ATLAS = None


def atlas():
    global _ATLAS
    if _ATLAS is None:
        _ATLAS = C.LabelAtlas()
    return _ATLAS


# ------------------------------------------------------------------ probes
def load_probe(path, with_labels=True):
    z = np.load(path, allow_pickle=False)
    pr = {k: z[k] for k in z.files}
    pr['info'] = json.loads(str(pr['info']))
    pr['names'] = [str(n) for n in pr['names']]
    m = pr['info']['meta']
    pr['dataset'] = m['dataset']
    pr['rid'] = m['rid']
    pr['subject'] = '%s/%s' % (m['dataset'], m.get('subject'))
    pr['key'] = '%s/%s' % (m['dataset'], m['rid'])
    pr['precision'] = m.get('precision')
    pr['error_um'] = float(m.get('error_um') or 150.0)
    pr['G'] = len(pr['depth'])
    cc = pr['ccf']
    pr['has_ccf'] = bool(np.isfinite(cc).all(axis=1).sum() >= 8) and m.get('label_source') == 'ccf'
    if with_labels and pr['has_ccf']:
        add_labels(pr)
    return pr


def track_axis(cc):
    c = cc[np.isfinite(cc).all(axis=1)]
    mu = c.mean(axis=0)
    _, _, vt = np.linalg.svd(c - mu, full_matrices=False)
    u = vt[0]
    if u[1] < 0:
        u = -u
    return mu, u


def add_labels(pr):
    A = atlas()
    cc = pr['ccf'].copy()
    _, u = track_axis(cc)
    pr['u'] = u
    stack = np.stack([A.classes_at(*(cc + d * u).T) for d in SHIFTS]).astype(np.int8)
    pr['stack'] = stack
    pr['labels'] = stack[len(SHIFTS) // 2].astype(int)
    pr['labels_ref'] = pr['labels'].copy()


def load_all(datasets=None, with_labels=True, verbose=True):
    out = []
    for f in sorted(glob.glob(os.path.join(P.FEATS, '*', '*.npz'))):
        ds = os.path.basename(os.path.dirname(f))
        if datasets and ds not in datasets:
            continue
        try:
            out.append(load_probe(f, with_labels))
        except Exception as e:  # noqa: BLE001
            if verbose:
                print('skip', f, e)
    return out


# ------------------------------------------------------------------ windows
def windows_of(pr, need_hip=16, stride=STRIDE, labels=True):
    """Window starts holding at least need_hip hippocampal rows (all windows if unlabelled)."""
    G = pr['G']
    if G < WIN:
        return [0] if G >= 32 else []
    starts = list(range(0, G - WIN + 1, stride))
    if starts[-1] != G - WIN:
        starts.append(G - WIN)
    if labels and 'labels' in pr:
        L = pr['labels']
        starts = [s for s in starts if np.isin(L[s:s + WIN], HIPPO_I).sum() >= need_hip]
    return starts


def window_base(pr, r0, drop_landmark=None, drop_events=False):
    """(n, f) features of rows r0..r0+n for an H3-like window, and their names."""
    F = pr['F']
    names = pr['names']
    n = min(WIN, pr['G'] - r0)
    rows = np.arange(r0, r0 + n)
    X = F[rows].astype(np.float64).copy()
    info = pr['info']
    for j, nm in enumerate(names):
        if any(nm.startswith(c) for c in CENTER):
            X[:, j] -= np.nanmedian(X[:, j])
    # theta re-referenced to the window's strongest theta row
    tp = pr.get('theta_pow_th')
    if tp is not None and 'S_th' in pr:
        ref = rows[int(np.argmax(np.convolve(np.pad(tp[rows], 1, mode='edge'), np.ones(3) / 3, 'valid')))]
        S = pr['S_th']
        Sc = pr['S_ct']
        cross = S[ref, rows]
        coh = np.abs(cross) / np.sqrt(np.abs(np.diag(S)[rows]) * abs(S[ref, ref]) + 1e-30)
        ph = np.angle(cross)
        phc = np.angle(np.conj(Sc[rows, ref]))
        for nm, v in (('theta_coh_ref', coh), ('theta_cos_ref', np.cos(ph)), ('theta_sin_ref', np.sin(ph)),
                      ('theta_csd_cos_ref', np.cos(phc)), ('theta_csd_sin_ref', np.sin(phc))):
            X[:, names.index(nm)] = v
    # events only where they were detected inside the window
    rr = info.get('ripple_row')
    if drop_events or rr is None or not (r0 <= rr < r0 + n):
        for nm in EVENT_RIP:
            X[:, names.index(nm)] = np.nan
    hr = info.get('hilus_row')
    if drop_events or hr is None or not (r0 <= hr < r0 + n):
        for nm in EVENT_DS:
            X[:, names.index(nm)] = np.nan
    # landmark distances: only landmarks inside the window (and whose detection row is inside)
    lm = window_landmarks(pr, r0, n, drop_landmark, drop_events)
    for nm in [x for x in names if x.startswith('d_')]:
        k = nm[2:]
        X[:, names.index(nm)] = (rows - lm[k]) * P.GRID_UM if k in lm else np.nan
    return X, lm


def window_landmarks(pr, r0, n, drop=None, drop_events=False):
    info = pr['info']
    out = {}
    for k, r in info['landmarks'].items():
        if k == drop or not (r0 <= r < r0 + n):
            continue
        ev = LM_EVENT.get(k)
        if ev is not None:
            er = info.get(ev)
            if drop_events or er is None or not (r0 <= er < r0 + n):
                continue
        out[k] = r
    return out


def with_context(X, offs=None):
    n, f = X.shape
    parts = [X]
    for o in (OFFS if offs is None else offs):
        Y = np.full((n, f), np.nan)
        if o > 0:
            Y[:-o] = X[o:]
        else:
            Y[-o:] = X[:o]
        parts.append(Y)
    Z = np.concatenate(parts, axis=1)
    return np.where(np.isfinite(Z), Z, -9.0).astype(np.float32)


def window_X(pr, r0, **kw):
    X, lm = window_base(pr, r0, **kw)
    return with_context(X), lm


# ------------------------------------------------------------------ model
def fit(X, y, seed=0, n_estimators=300, min_leaf=3, w_extra=None):
    from sklearn.ensemble import ExtraTreesClassifier
    cnt = np.bincount(y, minlength=K).astype(float)
    w = 1.0 / np.sqrt(np.maximum(cnt[y], 1))
    if w_extra is not None:
        w = w * w_extra
    m = ExtraTreesClassifier(n_estimators=n_estimators, min_samples_leaf=min_leaf, max_features='sqrt', n_jobs=10,
                             random_state=seed)
    m.fit(X, y, sample_weight=w * len(y) / w.sum())
    prior = (cnt + 1.0) / (cnt + 1.0).sum()
    return m, prior


def proba(m, X):
    Pr = np.full((len(X), K), 1e-6)
    Pr[:, m.classes_] = m.predict_proba(X)
    return Pr / Pr.sum(axis=1, keepdims=True)


def emissions(Pr, prior, alpha=1.0):
    """log P - alpha log prior (alpha 1 = divide by the class prior; 0 = the raw posterior)."""
    return np.log(np.maximum(Pr, 1e-9)) - alpha * np.log(np.maximum(prior, 1e-9))


# ------------------------------------------------------------------ landmarks vs laminae
def expected_row(L, k):
    """Row (fractional) where landmark k's reference lamina sits in label vector L, or nan."""
    how, cls = LM_REF[k]
    idx = np.flatnonzero(L == C.CI[cls])
    if not len(idx):
        return np.nan
    if how == 'first':
        # the first run of that class (upper blade for ml_up / gcl)
        return float(idx[0])
    runs = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)
    r = max(runs, key=len)
    return float(r.mean())


def calibrate(probes, use='labels'):
    """Offset (um) and spread of each detected landmark from its lamina, over probes with labels."""
    d = {k: [] for k in LM_REF}
    for pr in probes:
        if use not in pr:
            continue
        L = pr[use]
        for k, r in pr['info']['landmarks'].items():
            if k not in LM_REF:
                continue
            e = expected_row(L, k)
            if np.isfinite(e):
                d[k].append((r - e) * P.GRID_UM)
    cal = {}
    for k, v in d.items():
        v = np.array(v)
        if len(v) >= 10:
            med = float(np.median(v))
            sd = float(1.4826 * np.median(np.abs(v - med)))
            cal[k] = {'mu': med, 'sd': max(sd, 20.0), 'n': int(len(v)),
                      'within_100': float(np.mean(np.abs(v - med) <= 100))}
    return cal


def expected_rows(Ls, k):
    """expected_row for many label vectors at once: Ls (N, n) -> (N,) rows (nan where absent)."""
    how, cls = LM_REF[k]
    m = np.asarray(Ls) == C.CI[cls]
    N, n = m.shape
    has = m.any(axis=1)
    if how == 'first':
        e = m.argmax(axis=1).astype(float)
    else:  # the middle of the longest run (the first longest, as max() picks)
        st = m & ~np.pad(m, ((0, 0), (1, 0)))[:, :-1]
        rid = np.cumsum(st, axis=1)
        g = (np.arange(N)[:, None] * (n + 1) + rid)[m]
        pos = np.broadcast_to(np.arange(n), (N, n))[m]
        ln = np.bincount(g, minlength=N * (n + 1)).reshape(N, n + 1)
        ps = np.bincount(g, weights=pos, minlength=N * (n + 1)).reshape(N, n + 1)
        b = ln.argmax(axis=1)
        e = ps[np.arange(N), b] / np.maximum(ln[np.arange(N), b], 1)
    e[~has] = np.nan
    return e


def anchor_scores(stack_w, lm, cal, r0, weight=1.0):
    """Landmark log-likelihood for every shift: stack_w (S, n) labels of the window at each shift."""
    sc = np.zeros(stack_w.shape[0])
    for k, r in lm.items():
        if k not in cal:
            continue
        mu, sd = cal[k]['mu'], cal[k]['sd']
        e = expected_rows(stack_w, k)
        z = ((r - r0) - e - mu / P.GRID_UM) * P.GRID_UM / sd
        sc += np.where(np.isfinite(e), -0.5 * np.minimum(np.nan_to_num(z * z, nan=16.0), 16.0), -8.0)
    return weight * sc


def anchor_scores_loop(stack_w, lm, cal, r0, weight=1.0):
    """The original one-line-at-a-time version (kept to check anchor_scores against)."""
    S = stack_w.shape[0]
    sc = np.zeros(S)
    for k, r in lm.items():
        if k not in cal:
            continue
        mu, sd = cal[k]['mu'], cal[k]['sd']
        for s in range(S):
            e = expected_row(stack_w[s], k)
            if np.isfinite(e):
                z = ((r - r0) - e - mu / P.GRID_UM) * P.GRID_UM / sd
                sc[s] += -0.5 * min(z * z, 16.0)
            else:
                sc[s] += -8.0  # the landmark was seen but its lamina is absent at this shift
    return weight * sc


def depth_fit(stack_w, em, anchors=None):
    """Best shift index for a window: stack_w (S, n) labels per shift; em (n, K) emissions."""
    n = em.shape[0]
    sc = em[np.arange(n)[None, :], stack_w.astype(int)].sum(axis=1)
    if anchors is not None:
        sc = sc + anchors
    b = int(np.argmax(sc))
    return b, sc


def tol_hits(pred, true, tol):
    n = len(true)
    ok = np.zeros(n, bool)
    for d in range(-tol, tol + 1):
        ok |= pred == true[np.clip(np.arange(n) + d, 0, n - 1)]
    return ok


# ------------------------------------------------------------------ refinement by landmarks
def refine_by_landmarks(pr, cal, max_shift=300.0):
    """Slide the probe's labels along its track so its detected landmarks sit where the
    calibrated offsets say, under a Gaussian prior of the probe's stated error."""
    if 'stack' not in pr:
        return 0.0
    lm = {k: r for k, r in pr['info']['landmarks'].items() if k in cal}
    if len(lm) < 2:
        pr['labels_ref'] = pr['labels'].copy()
        pr['ref_shift'] = 0.0
        return 0.0
    best = (-np.inf, len(SHIFTS) // 2)
    for s, d in enumerate(SHIFTS):
        if abs(d) > max_shift:
            continue
        L = pr['stack'][s]
        sc = -0.5 * (d / pr['error_um']) ** 2
        for k, r in lm.items():
            e = expected_row(L, k)
            if np.isfinite(e):
                z = (r - e - cal[k]['mu'] / P.GRID_UM) * P.GRID_UM / cal[k]['sd']
                sc += -0.5 * min(z * z, 9.0)
            else:
                sc += -4.5
        if sc > best[0]:
            best = (sc, s)
    pr['labels_ref'] = pr['stack'][best[1]].astype(int)
    pr['ref_shift'] = float(SHIFTS[best[1]])
    return pr['ref_shift']
