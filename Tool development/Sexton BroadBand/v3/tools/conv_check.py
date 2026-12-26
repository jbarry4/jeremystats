# -*- coding: utf-8 -*-
"""Hand-label fake-error check (TRACK_ANCHORED.md 5a, hand-label style): did a run trained with --fake-conv undo
the convention change and the per-probe shifts it was given, instead of learning them?

    python -I tools/conv_check.py --run trk_fakeD_f0 --base trk_D_f0 [--ckpt best.pt] [--out <file>]

The fake run's training labels of one lab were altered (runs/<run>/fake_convention.json: the source, the class
whose band moved and widened, and each probe's injected shift in rows); its development units kept their true
labels. Four checks, each next to the base run (the same settings on true labels) as the reference:
 1. Conventions: the lab's learned border offsets around the faked class (model.conv_table()), fake minus base,
    against the border moves the fake made (measured on the altered labels, probe by probe).
 2. Per-probe shifts: on every altered training probe, the posterior over a label shift d (the training loss's
    own prior SD and range, the lab's learned convention applied first, as in training), given the model's
    reading of the probe. Recovered when the most probable d undoes the injected shift (d = -shift).
 3. The faked class on those probes: the model's band centre minus the true centre, and minus the faked centre.
 4. The lab's development units (true labels, never altered): within one contact, cell layers within one
    contact and band-centre hits, fake vs base.
A run that learned the fakes shows a band centre near the faked one, d near 0, and worse development scores.
"""
import argparse
import json
import os
import sys

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg, data as D, runload  # noqa: E402
from sexton.model import warp_targets  # noqa: E402
from sexton.train import predict_unit  # noqa: E402


def borders(lay, depth):
    out = []
    for i in range(len(lay) - 1):
        if lay[i] >= 0 and lay[i + 1] >= 0 and lay[i] != lay[i + 1]:
            out.append((0.5 * (depth[i] + depth[i + 1]), int(lay[i]) * D.N_LAYER + int(lay[i + 1])))
    return out


def longest_centre(lay, depth, k):
    idx = np.flatnonzero(lay == k)
    if not len(idx):
        return None
    runs = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)
    return float(depth[max(runs, key=len)].mean())


def rolled(lay, sh):
    if not sh:
        return lay.copy()
    out = np.roll(lay, sh)
    if sh > 0:
        out[:sh] = -1
    else:
        out[sh:] = -1
    return out


def shift_posterior(P, lay, depth, error_um, sd_rows, max_shift, table, lab):
    """log posterior over label shifts d = -max..max for one whole probe, as model.shift_layer_loss scores a
    sample: the lab's convention warp first, then mean cross-entropy at each d times the labelled weight at d = 0,
    plus the prior."""
    soft, sw = D.soft_layer_targets(lay, depth, error_um)
    z = depth - depth[0]
    if table is not None and lab >= 0:
        bb = borders(lay, z)
        M = max(1, len(bb))
        bd = np.full((1, M), np.nan, np.float32)
        bt = np.full((1, M), -1, np.int64)
        for j, (dz, t) in enumerate(bb):
            bd[0, j], bt[0, j] = dz, t
        s2, w2 = warp_targets(torch.from_numpy(soft[None]).float(), torch.from_numpy(sw[None]).float(),
                              torch.from_numpy(z[None].astype(np.float32)), torch.ones(1, len(z)),
                              torch.tensor([lab]), torch.from_numpy(bd), torch.from_numpy(bt), table.float().cpu())
        soft, sw = s2[0].numpy(), w2[0].numpy()
    logp = np.log(np.maximum(P, 1e-9))
    ds = np.arange(-max_shift, max_shift + 1)
    L, W = [], []
    for d in ds:
        t = np.roll(soft, d, axis=0)
        w = np.roll(sw, d)
        if d > 0:
            w[:d] = 0
        elif d < 0:
            w[d:] = 0
        L.append(float((-(t * logp).sum(-1) * w).sum()))
        W.append(float(w.sum()))
    L, W = np.array(L), np.array(W)
    n0 = max(W[max_shift], 1e-6)
    lp = np.where(W > 0, -0.5 * (ds / max(sd_rows, 1e-3)) ** 2 - n0 * L / np.maximum(W, 1e-6), -1e9)
    return ds, lp - np.logaddexp.reduce(lp)


def dev_scores(rdir, step, source):
    p = os.path.join(rdir, 'dev_%06d.json' % step)
    if not os.path.exists(p):
        fs = sorted(f for f in os.listdir(rdir) if f.startswith('dev_'))
        if not fs:
            return None
        p = os.path.join(rdir, fs[-1])
    d = json.load(open(p))
    rr = [u for u in d['units'] if u['source'] == source]
    out = {'file': os.path.basename(p), 'units': len(rr)}
    for k in ('tol1', 'cell_tol1', 'sp_center', 'gcl_center', 'v_tol1', 'v_cell_tol1'):
        v = [float(u[k]) for u in rr if u.get(k) is not None]
        out[k] = float(np.mean(v)) if v else None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--base', required=True)
    ap.add_argument('--ckpt', default='best.pt')
    ap.add_argument('--windows', type=int, default=12)
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    if cfg.V1 not in sys.path:
        sys.path.insert(0, cfg.V1)
    import common as C
    fk = json.load(open(os.path.join(cfg.ROOT, 'runs', a.run, 'fake_convention.json')))
    src, cls = fk['source'], fk['class']
    k = C.CI[cls]
    runs = {'fake': runload.load(a.run, a.ckpt), 'base': runload.load(a.base, a.ckpt)}
    index = {(r['source'], r['unit']): r for r in D.build_index()}
    # 1. conventions: fake minus base for the lab, and relative to the other labs
    conv = {}
    tabs = {}
    for name, R_ in runs.items():
        m = R_['model']
        if R_['labs'] and src in R_['labs']:
            tabs[name] = (m.conv_table().detach().float().cpu(), R_['labs'].index(src), R_['labs'])
    per_unit = []
    moves = {}
    for unit, sh in sorted(fk['probe_shift_rows'].items()):
        rec = index.get((src, unit))
        if rec is None:
            continue
        u = D.Unit(rec)
        depth = np.asarray(u.depth, float)
        pitch = float(np.median(np.diff(depth)))
        true = u.layer.copy()
        D.fake_convention(u, cls, fk['shift_um'], fk['widen'], 0.0, None, C)  # the band move only (no rng)
        band = u.layer.copy()
        fake = rolled(band, int(sh))
        u.layer = true
        u.soft, u.soft_w = D.soft_layer_targets(true, u.depth, rec['error_um'])
        # the border moves the fake made, by border type (band-only labels against the true ones)
        bt_true, bt_band = {}, {}
        for dz, t in borders(true, depth):
            bt_true.setdefault(t, []).append(dz)
        for dz, t in borders(band, depth):
            bt_band.setdefault(t, []).append(dz)
        for t, v in bt_band.items():
            if (t // D.N_LAYER == k or t % D.N_LAYER == k) and t in bt_true and len(bt_true[t]) == len(v):
                moves.setdefault(t, []).extend(list(np.array(v) - np.array(bt_true[t])))
        row = {'unit': unit, 'injected_rows': int(sh), 'pitch_um': pitch,
               'true_centre_um': longest_centre(true, depth, k), 'fake_centre_um': longest_centre(fake, depth, k)}
        for name, R_ in runs.items():
            P = predict_unit(R_['model'], u, R_['norm'], R_['n_feat'], R_['dev'], n_windows=a.windows,
                             no_raw=R_['args'].get('no_raw', False))
            args = R_['args']
            sd_um = 20.0
            for x in (args.get('shift_um') or '').split(','):
                if x.startswith('A:'):
                    sd_um = float(x[2:])
            mx = int(args.get('shift_max', 8))
            table, lab = (tabs[name][0], tabs[name][1]) if name in tabs else (None, -1)
            ds, lpost = shift_posterior(P, fake, depth, rec['error_um'], sd_um / pitch, mx, table, lab)
            ds0, lpost0 = shift_posterior(P, true, depth, rec['error_um'], sd_um / pitch, mx, table, lab)
            pc = longest_centre(P.argmax(1), depth, k)
            row[name] = {'map_d': int(ds[np.argmax(lpost)]), 'mean_d': float((np.exp(lpost) * ds).sum()),
                         'map_d_true_labels': int(ds0[np.argmax(lpost0)]),
                         'pred_centre_um': pc,
                         'pred_minus_true_um': None if (pc is None or row['true_centre_um'] is None) else pc - row['true_centre_um'],
                         'pred_minus_fake_um': None if (pc is None or row['fake_centre_um'] is None) else pc - row['fake_centre_um']}
        per_unit.append(row)
        print('%s injected %+d rows | fake run: MAP d %+d, band %s | base: MAP d %+d' % (
            unit[:40], sh, row['fake']['map_d'], None if row['fake']['pred_minus_true_um'] is None else
            '%+.0f um from true' % row['fake']['pred_minus_true_um'], row['base']['map_d']), flush=True)
    names = C.CLASSES
    for t, v in sorted(moves.items()):
        e = {'border': '%s|%s' % (names[t // D.N_LAYER], names[t % D.N_LAYER]), 'n_borders': len(v),
             'injected_move_um': float(np.median(v))}
        if 'fake' in tabs and 'base' in tabs:
            tf, lf, labs_f = tabs['fake']
            tb, lb, labs_b = tabs['base']
            e['learned_fake_um'] = float(tf[lf, t])
            e['learned_base_um'] = float(tb[lb, t])
            e['learned_change_um'] = e['learned_fake_um'] - e['learned_base_um']
            oth_f = [i for i in range(len(labs_f)) if i != lf]
            oth_b = [i for i in range(len(labs_b)) if i != lb]
            if oth_f and oth_b:
                e['relative_change_um'] = float((tf[lf, t] - tf[oth_f, t].mean()) - (tb[lb, t] - tb[oth_b, t].mean()))
            e['recovered'] = bool(abs(e['learned_change_um'] - e['injected_move_um']) <=
                                  max(10.0, 0.25 * abs(e['injected_move_um'])))
        conv[e['border']] = e
    summ = {'run': a.run, 'base_run': a.base, 'fake_config': {k: v for k, v in fk.items() if k != 'probe_shift_rows'},
            'units': len(per_unit), 'conventions': conv}
    for name in runs:  # results under 'fake' (the run given the altered labels) and 'base'
        rr = [r for r in per_unit if name in r]
        hit = [r[name]['map_d'] == -r['injected_rows'] for r in rr]
        near = [abs(r[name]['map_d'] + r['injected_rows']) <= 1 for r in rr]
        inj = np.array([-r['injected_rows'] for r in rr], float)
        md = np.array([r[name]['mean_d'] for r in rr], float)
        pt = [r[name]['pred_minus_true_um'] for r in rr if r[name]['pred_minus_true_um'] is not None]
        pf = [r[name]['pred_minus_fake_um'] for r in rr if r[name]['pred_minus_fake_um'] is not None]
        summ[name] = {'probe_shift_exact': float(np.mean(hit)) if hit else None,
                      'probe_shift_within_1row': float(np.mean(near)) if near else None,
                      'probe_shift_r': float(np.corrcoef(inj, md)[0, 1]) if len(rr) > 2 and inj.std() > 0 else None,
                      'true_labels_map_d0': float(np.mean([r[name]['map_d_true_labels'] == 0 for r in rr])) if rr else None,
                      'band_minus_true_median_um': float(np.median(pt)) if pt else None,
                      'band_minus_fake_median_um': float(np.median(pf)) if pf else None,
                      'dev_' + src: dev_scores(runs[name]['rdir'], runs[name]['step'] or 0, src)}
    f, b = summ['fake'], summ['base']
    dv_f, dv_b = f['dev_' + src], b['dev_' + src]
    ok_conv = all(e.get('recovered', False) for e in conv.values() if e['n_borders'] >= 3) if conv else False
    ok_shift = (f['probe_shift_within_1row'] or 0) >= 0.8 and \
        (f['probe_shift_within_1row'] or 0) >= (b['probe_shift_within_1row'] or 0) - 0.10
    ok_dev = bool(dv_f and dv_b and dv_f['tol1'] is not None and dv_b['tol1'] is not None and
                  dv_f['tol1'] >= dv_b['tol1'] - 0.02)
    summ['verdict'] = {'conventions_recovered': ok_conv, 'probe_shifts_recovered': ok_shift,
                       'dev_unharmed': ok_dev, 'pass': bool(ok_conv and ok_shift and ok_dev),
                       'rule': 'conventions: learned change within max(10 um, 25%) of the injected border move; '
                               'probe shifts: >= 80% undone within one row and no more than 10 points below base; '
                               'dev: within one contact no more than 2 points below base'}
    print(json.dumps(summ, indent=1, default=str))
    out = a.out or os.path.join(cfg.ROOT, 'runs', a.run, 'conv_check.json')
    json.dump({'summary': summ, 'units': per_unit}, open(out, 'w'), indent=1, default=str)
    print('wrote', out)


if __name__ == '__main__':
    main()
