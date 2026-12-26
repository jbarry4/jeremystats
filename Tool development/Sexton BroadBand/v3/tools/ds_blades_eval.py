# -*- coding: utf-8 -*-
"""The automated DS / two-blade reading (sexton/dsblades.py) on our curated WT (v3/lab_labels.json), window by window
as a live stream would see it: its reading after 30 s, 60 s, 2 min and every window, against Sextant's layers.

    python -I tools/ds_blades_eval.py [--out <root>/lab/ds_blades.json]

Nothing here is fitted: the reading has no learned parameters (its thresholds were set before looking at these
labels), so every recording is scored honestly.
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sexton import cfg, data as D, dsblades as B  # noqa: E402

CHECK_S = [30, 60, 120, 9999]


def truth_report(T, z):
    dg = ('ml_up', 'gcl', 'hil', 'ml_lo')
    rows = [i for i in range(len(T)) if T[i] is not None]
    claim = [i for i in rows if z[i] is not None]
    exact = float(np.mean([z[i] == T[i] for i in claim])) if claim else None
    tol1 = float(np.mean([z[i] in T[max(0, i - 1):i + 2] for i in claim])) if claim else None
    # DG rows of the truth the reading covers
    tdg = [i for i in rows if T[i] in dg]
    cov = float(np.mean([z[i] is not None for i in tdg])) if tdg else None
    return {'claimed': len(claim), 'exact': exact, 'tol1': tol1, 'dg_coverage': cov,
            'two_blades_true': 'ml_lo' in T, 'hil_true': 'hil' in T}


def run_unit(rec):
    u = D.Unit(rec, purpose='lab')
    T = D.lab_table()[(rec['source'], rec['unit'])]['layers']
    lfp = np.load(os.path.join(rec['dir'], 'win_lfp.npy'), mmap_mode='r')
    scale = float(u.meta.get('lfp_scale_v', 2.5e-7)) * 1e6
    fp = os.path.join(rec['dir'], 'win_fast.npy')
    fast = np.load(fp, mmap_mode='r') if os.path.exists(fp) else None
    fmap = {int(w): j for j, w in enumerate(u.fast_index)} if fast is not None else {}
    acc = B.DSAccumulator(u.depth, u.bad)
    pitch = acc.pitch
    wz = np.load(os.path.join(rec['dir'], 'windows.npz'))
    t_src = np.asarray(wz['t_source_s'], float) if 't_source_s' in wz.files else None
    out = {'unit': rec['unit'], 'mouse': rec['mouse'], 'project': rec['project'], 'checks': []}
    ci = 0
    for w in range(lfp.shape[0]):
        mua = fast[fmap[w], 1].astype(float) if w in fmap else None
        acc.add(lfp[w].astype(float) * scale, mua, t0=None if t_src is None else float(t_src[w]))
        while ci < len(CHECK_S) and (acc.seconds >= CHECK_S[ci] or (w == lfp.shape[0] - 1)):
            s = acc.summary()
            z = B.zones(s, len(T), pitch)
            r = truth_report(T, z)
            r.update({'at_s': round(acc.seconds, 1), 'ok': s.get('ok'), 'n_events': s.get('n_events'),
                      'two_blades': s.get('two_blades'), 'hilus': any(c == 'hil' for c in z),
                      'ds1': s.get('ds1'), 'ds2': s.get('ds2'), 'sep': s.get('sep'), 'cells_agree': s.get('cells_agree'),
                      'row': s.get('row'), 'why': s.get('why')})
            out['checks'].append(r)
            if w == lfp.shape[0] - 1:
                out['final'] = {k: v for k, v in s.items() if k != 'profile'}
                out['final']['profile'] = s.get('profile')
                out['zones'] = z
                out['truth'] = T
                ci = len(CHECK_S)
                break
            ci += 1
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(cfg.ROOT, 'lab', 'ds_blades.json'))
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    res = []
    for rec in D.lab_index():
        try:
            r = run_unit(rec)
        except Exception as e:  # noqa: BLE001
            r = {'unit': rec['unit'], 'error': repr(e)}
        res.append(r)
        f = (r.get('checks') or [{}])[-1]
        print('%-38s %s ev=%s two=%s/%s hil=%s/%s ds1/ds2=%s/%s exact=%s tol1=%s' % (
            r['unit'][:38], f.get('ok'), f.get('n_events'), f.get('two_blades'), f.get('two_blades_true'),
            bool(f.get('hilus')), f.get('hil_true'), f.get('ds1'), f.get('ds2'),
            None if f.get('exact') is None else round(f['exact'], 2),
            None if f.get('tol1') is None else round(f['tol1'], 2)), flush=True)
    # leave-one-mouse-out anatomy: the sink-to-granule-layer offset measured on the OTHER mice only
    def meas(r):
        f, T = r.get('final') or {}, r.get('truth') or []
        g = [i for i, c in enumerate(T) if c == 'gcl']
        v = []
        if f.get('ok') and f.get('sink_up') is not None and g:
            v.append(g[0] - f['sink_up'])
            if f.get('two_blades'):
                v.append(f['sink_lo'] - g[-1])
        return v
    pitch = 20.0
    tot = []
    for r in res:
        if 'final' not in r:
            continue
        others = [x for q in res if q is not r and q.get('mouse') != r.get('mouse') for x in meas(q)]
        off = float(np.median(others)) * pitch if others else B.ZONE['off_um']
        z = B.zones(r['final'], len(r['truth']), pitch, {'off_um': off})
        rr = truth_report(r['truth'], z)
        rr['off_um_lomo'] = off
        r['lomo'] = rr
        r['zones_lomo'] = z
        tot.append(rr)
        print('%-38s LOMO off %.0f um: exact %s tol1 %s' % (r['unit'][:38], off, rr['exact'], rr['tol1']))
    ok = [t for t in tot if t['exact'] is not None]
    if ok:
        print('LOMO pooled: %d units read; exact %.3f tol1 %.3f; two-blade calls right %d/%d' % (
            len(ok), np.mean([t['exact'] for t in ok]), np.mean([t['tol1'] for t in ok]),
            sum(bool(r['final'].get('two_blades')) == r['lomo']['two_blades_true'] for r in res if 'lomo' in r),
            len([r for r in res if 'lomo' in r])))
    json.dump(res, open(a.out, 'w'), indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o))
    print('->', a.out)


if __name__ == '__main__':
    main()
