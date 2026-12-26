# -*- coding: utf-8 -*-
"""The automated DS reading (sexton/dsblades.py) against the lab's curated DS events (12-16).

Curated = Tool development/ICA/DS Signatures/data/bat_events.pkl: every DS of the 7 PTEN controls with its time in the
recording and its step-3 type (ICA + Kilosort, before garbage removal). Controls only (group CTL): the PTEN knockouts
in that table are never read here (HARD RULE, v3/SEXTON_CONSTITUTION.md).

The automated reading runs on the Localizer's own shard of each recording (160 two-second windows spread through it),
so only curated events inside those windows can be found. Per mouse: how many curated DSs it finds (recall), how many
of its events are curated DSs (precision), and DS1/DS2 agreement on the matched events.

    python tools/ds_vs_curated.py            (the default Python on the lab PC: it reads the curated pickle)
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
sys.path.insert(0, V3)
from sexton import dsblades as B  # noqa: E402

CUR = os.path.normpath(os.path.join(V3, '..', '..', 'ICA', 'DS Signatures', 'data', 'bat_events.pkl'))
LOC = os.path.normpath(os.path.join(V3, '..', 'Sexton Localizer', 'localizations'))
OUT = os.path.join(V3, 'lab_ds_vs_curated.json')
TOL_S = 0.03
FS = 1250.0
WIN_S = 2560 / FS


def shard_of(mouse):
    for p in sorted(glob.glob(os.path.join(LOC, 'PTEN_WT_%s_baseline_*' % mouse, 'localization.json'))):
        L = json.load(open(p))
        if L.get('shard') and os.path.isdir(L['shard']):
            return L['shard']
    return None


def run(shard, sd_pct=50.0, k_sd=10.0, quiet=False, detect_on='csd'):
    meta = json.load(open(os.path.join(shard, 'meta.json')))
    rz = np.load(os.path.join(shard, 'rows.npz'))
    w = np.load(os.path.join(shard, 'windows.npz'))
    lfp = np.load(os.path.join(shard, 'win_lfp.npy'), mmap_mode='r')
    fp = os.path.join(shard, 'win_fast.npy')
    fast = np.load(fp, mmap_mode='r') if os.path.exists(fp) else None
    fmap = {int(x): j for j, x in enumerate(w['fast_index'])} if fast is not None else {}
    acc = B.DSAccumulator(np.asarray(rz['depth_um'], float), np.asarray(rz['bad'], bool), sd_pct=sd_pct, k_sd=k_sd)
    acc.quiet_only = quiet
    acc.detect_on = detect_on
    td = np.asarray(w['theta_delta'], float) if 'theta_delta' in w.files else np.full(lfp.shape[0], np.nan)
    sc = float(meta.get('lfp_scale_v', 2.5e-7)) * 1e6
    for i in range(lfp.shape[0]):
        acc.add(lfp[i].astype(float) * sc, fast[fmap[i], 1].astype(float) if i in fmap else None, td=td[i],
                t0=float(w['t_source_s'][i]))
    return acc, np.asarray(w['t_source_s'], float)


def main():
    E = pd.read_pickle(CUR)
    E = E[E['group'] == 'CTL']
    res = []
    # default: the detector the Localizer runs (sexton/dsblades.py defaults: quality, 50th percentile, 10 SDs, every
    # window, on the CSD); other settings go to their own file
    sel_modes = sys.argv[1].split(',') if len(sys.argv) > 1 else ['quality']
    grid = [tuple(float(v) for v in g.split(':')) for g in (sys.argv[2].split(',') if len(sys.argv) > 2 else ['50:10:0:1'])]
    grid = [g if len(g) >= 3 else g + (1.0,) for g in grid]
    grid = [g if len(g) == 4 else g + (1.0,) for g in grid]  # 4th: 1 = detect on the CSD, 0 = on the LFP
    modes = ['%s|%g:%g:%g:%g' % (m, a, b, c, d) for (a, b, c, d) in grid for m in sel_modes]
    for mouse in sorted(E['lab'].unique(), key=lambda m: int(m[1:])):
        sd = shard_of(mouse)
        if sd is None:
            print(mouse, 'no local shard')
            continue
        for (pct, k, qt, dc) in grid:
            acc, t0 = run(sd, pct, k, bool(qt), 'csd' if dc else 'lfp')
            for m in sel_modes:
                acc.select = m
                res.append(score(mouse, '%s|%g:%g:%g:%g' % (m, pct, k, qt, dc), acc.summary(), t0, E))
            print(json.dumps({k: v for k, v in res[-1].items() if k in ('mouse', 'mode', 'recall', 'precision', 'two_blades', 'type_agree', 'auto_ds1', 'auto_ds2', 'lag_ms_median')}))
    for mode in modes:
        rr = [r for r in res if r['mode'] == mode and r.get('recall') is not None]
        if rr:
            print('%-8s mean recall %.3f precision %.3f two-blade %d/%d' % (mode, np.mean([r['recall'] for r in rr]),
                  np.mean([r['precision'] for r in rr]), sum(bool(r['two_blades']) for r in rr), len(rr)))
    out = OUT if len(sys.argv) <= 1 else OUT.replace('.json', '_%s.json' % '_'.join(sys.argv[1:]).replace(':', '-').replace(',', '+'))
    json.dump(res, open(out, 'w'), indent=1)
    OUT_ = out
    print('->', OUT_)


def score(mouse, mode, s, t0, E):
    if True:
        ce = E[E['lab'] == mouse].sort_values('t')
        ct = ce['t'].to_numpy(float)
        ctype = ce['type'].to_numpy(int)
        # curated events inside the shard's windows (away from the edges the reading skips)
        inside = np.zeros(len(ct), bool)
        for a in t0:
            inside |= (ct >= a + B.EDGE / FS) & (ct <= a + WIN_S - B.EDGE / FS)
        r = {'mouse': mouse, 'mode': mode, 'ok': s.get('ok'), 'two_blades': s.get('two_blades'), 'n_auto': s.get('n_events', 0),
             'n_curated_inside': int(inside.sum()), 'curated_ds1_inside': int((ctype[inside] == 1).sum()),
             'auto_ds1': s.get('ds1'), 'auto_ds2': s.get('ds2'), 'delta_bic': s.get('delta_bic')}
        if s.get('ok') and s.get('events'):
            at = np.array(s['event_t']) if s.get('event_t') else np.array([t0[wi] + smp / FS for wi, smp in s['events']])
            is1 = np.array(s.get('is_ds1') or [False] * len(at))
            # one-to-one matching in time order, within TOL_S
            j = np.searchsorted(ct, at)
            used = set()
            m_auto, m_cur = [], []
            for i, (a, jj) in enumerate(zip(at, j)):
                best = None
                for k in (jj - 1, jj):
                    if 0 <= k < len(ct) and k not in used and abs(ct[k] - a) <= TOL_S:
                        if best is None or abs(ct[k] - a) < abs(ct[best] - a):
                            best = k
                if best is not None:
                    used.add(best)
                    m_auto.append(i)
                    m_cur.append(best)
            m_auto, m_cur = np.array(m_auto, int), np.array(m_cur, int)
            r['matched'] = int(len(m_auto))
            r['recall'] = float(len(m_cur) / max(1, inside.sum()))
            r['precision'] = float(len(m_auto) / max(1, len(at)))
            if len(m_auto):
                ca = ctype[m_cur]
                aa = np.where(is1[m_auto], 1, 2)
                keep = ca != 3
                r['type_agree'] = float(np.mean(aa[keep] == ca[keep])) if keep.any() else None
                r['curated_ds1_matched'] = int((ca == 1).sum())
                r['auto_ds1_on_curated_ds1'] = int(((ca == 1) & (aa == 1)).sum())
                r['auto_ds1_on_curated_ds2'] = int(((ca == 2) & (aa == 1)).sum())
                r['lag_ms_median'] = float(np.median(np.abs(at[m_auto] - ct[m_cur])) * 1000)
        return r


if __name__ == '__main__':
    main()
