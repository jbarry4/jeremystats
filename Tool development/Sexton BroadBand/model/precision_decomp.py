# -*- coding: utf-8 -*-
"""How precise is the model on its own, separately from the histology?

    python -I precision_decomp.py

Every held-out window gives a depth: where along its own track the model
says it sits, relative to the published histology (0). Two things add up in
that number: the histology's error for that shank (one offset shared by all
of its windows) and the model's error for that window. Windows of the same
shank that share no contacts (64 rows or more apart) read independent
signals, so half the mean squared difference between them estimates the
model's own error variance; the spread of the shanks' mean offsets, less
that, estimates the histology's. Uses the last round's out-of-fold
predictions. Adds 'decomposition' to results.json.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402
import train_eval as T  # noqa: E402


def main():
    res = json.load(open(os.path.join(C.OUT, 'results.json')))
    rnd = res['rounds'][-1]['round']
    z = np.load(os.path.join(C.OUT, 'oof_round%d.npz' % rnd))
    shanks = T.load_all()
    atlas = C.LabelAtlas()
    keep = [s for s in shanks if s['key'] in z.files]
    T.add_shift_stack(keep, atlas)
    allL = np.concatenate([s['labels'] for s in keep if s['meta']['precision'] == 'Absolute'])
    prior = (np.bincount(allL, minlength=T.K) + 1.0)
    prior /= prior.sum()
    out = {}
    SP, GCL = C.CI['ca1sp'], C.CI['gcl']
    like = {'exact': [], 'tol1': [], 'tol2': [], 'err': [], 'keys': set()}
    for name, sel in (('ibl_absolute', lambda s: s['meta']['dataset'] == 'ibl' and s['meta']['precision'] == 'Absolute'),
                      ('ibl_accurate', lambda s: s['meta']['dataset'] == 'ibl' and s['meta']['precision'] != 'Absolute'),
                      ('steinmetz', lambda s: s['meta']['dataset'] == 'steinmetz')):
        pair_d2, means, meds, ns = [], [], [], []
        for s in keep:
            if not sel(s):
                continue
            P = z[s['key']]
            sh, r0s = [], []
            for wi, r0 in enumerate(s['starts']):
                hip = np.isin(s['labels'][r0:r0 + C.WIN], T.HIPPO_I).sum()
                if hip < 16:  # windows that hold a real stretch of hippocampus
                    continue
                b, lab, _ = T.depth_fit(s, wi, T.emissions(P[wi], prior))
                sh.append(T.SHIFTS[b])
                r0s.append(r0)
                truth = s['labels'][r0:r0 + C.WIN]
                if name == 'ibl_absolute' and (truth == SP).any() and (truth == GCL).any():
                    # like a PTEN recording: one H3 length crossing both cell layers
                    hip = np.isin(truth, T.HIPPO_I)
                    like['exact'].append((lab == truth)[hip])
                    like['tol1'].append(T.tol_hits(lab, truth, 1)[hip])
                    like['tol2'].append(T.tol_hits(lab, truth, 2)[hip])
                    like['err'].append(T.SHIFTS[b])
                    like['keys'].add(s['key'])
            if not sh:
                continue
            sh, r0s = np.array(sh), np.array(r0s)
            means.append(sh.mean())
            meds.append(np.median(sh))
            ns.append(len(sh))
            for i in range(len(sh)):
                for j in range(i + 1, len(sh)):
                    if abs(r0s[i] - r0s[j]) >= C.WIN:
                        pair_d2.append((sh[i] - sh[j]) ** 2 / 2.0)
        if not means:
            continue
        model_var = float(np.mean(pair_d2)) if pair_d2 else np.nan
        means = np.array(means)
        meds = np.array(meds)
        between = float(np.var(means, ddof=1)) if len(means) > 1 else np.nan
        hist_var = between - model_var / np.mean(ns) if np.isfinite(model_var) else np.nan
        # Robust versions: a few windows jump to a far-off match, and squares
        # let those few dominate. Median-based spreads say what a typical
        # window and a typical shank do.
        absd = np.sqrt(2.0 * np.array(pair_d2)) if pair_d2 else np.array([])
        model_rob = 1.4826 * np.median(absd) / np.sqrt(2.0) if len(absd) else np.nan
        hist_rob = 1.4826 * np.median(np.abs(meds - np.median(meds)))
        out[name] = {'n_shanks': int(len(means)), 'n_independent_pairs': int(len(pair_d2)),
                     'model_error_sd_um': float(np.sqrt(model_var)) if np.isfinite(model_var) else None,
                     'histology_offset_sd_um': float(np.sqrt(max(hist_var, 0.0))) if np.isfinite(hist_var) else None,
                     'model_error_robust_sd_um': float(model_rob) if np.isfinite(model_rob) else None,
                     'histology_offset_robust_sd_um': float(hist_rob),
                     'pairs_within_40um': float(np.mean(absd <= 40)) if len(absd) else None,
                     'pairs_within_100um': float(np.mean(absd <= 100)) if len(absd) else None,
                     'pairs_over_300um': float(np.mean(absd > 300)) if len(absd) else None,
                     'windows_per_shank_median': float(np.median(ns)),
                     'mean_offset_um': float(means.mean()),
                     'median_offset_um': float(np.median(meds)),
                     'shank_offsets_um': [float(v) for v in meds]}
        print(name, {k: v for k, v in out[name].items() if k != 'shank_offsets_um'}, flush=True)
    e = np.abs(np.array(like['err']))
    pl = {'n_windows': int(len(e)), 'n_shanks': len(like['keys']),
          'exact': float(np.concatenate(like['exact']).mean()), 'tol1': float(np.concatenate(like['tol1']).mean()),
          'tol2': float(np.concatenate(like['tol2']).mean()), 'depth_median_abs_um': float(np.median(e)),
          'depth_within_40um': float(np.mean(e <= 40)), 'depth_within_100um': float(np.mean(e <= 100)),
          'depth_over_300um': float(np.mean(e > 300)),
          'depth_median_signed_um': float(np.median(like['err']))}
    print('pten_like', pl, flush=True)
    res = json.load(open(os.path.join(C.OUT, 'results.json')))  # re-read: other scripts add keys too
    res['decomposition'] = out
    res['pten_like_windows'] = pl
    json.dump(res, open(os.path.join(C.OUT, 'results.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
