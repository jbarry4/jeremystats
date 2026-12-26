# -*- coding: utf-8 -*-
"""Score the trajectory search on held-out shanks of a run (VACC GPU).

    python -m sg.evaltraj --tag g1 --split fold0_s0 [--limit 200]

For every validation shank of the split with a histology track: coarse + fine search on the run's per-bin
posteriors, then errors against the least-squares line through the shank's own atlas positions (tip distance,
angle, mean distance of the bins; mirror-aware), and the atlas labels along the predicted line against the
shank's labels. Two modes:
  blind   - any line within 55 degrees of vertical, anywhere in either hemisphere;
  planned - a lab's plan is known roughly: simulated as the true track moved by --plan_tip_um (random
            direction) and tilted by --plan_deg; the search keeps lines within --plan_radius_um and --plan_tol_deg
            of that plan (directions searched on the plan's own cone, so any planned angle works). The plan
            error is drawn per shank from a hash of its key (reproducible). With --prior 1 the plan is also a soft
            Gaussian prior (tip --prior_tip_um, angle --prior_deg) and the bins' summed log posteriors are divided
            by --temp (their errors run in stretches, so they are fewer independent votes than bins).
Track errors are given in the run's label frame and against the published track.
Writes <run>/traj.jsonl (one line per shank) and traj_summary.json.
"""
import argparse
import hashlib
import json
import os
import time

import numpy as np
import torch

from . import cfg, dataset as D
from .traj import Searcher, angles_of, line_errors, lookup, truth_line


def _rng(key):
    return np.random.default_rng(int(hashlib.sha256(key.encode()).hexdigest()[:12], 16))


def plan_of(key, tr, tip_um, deg):
    """A simulated lab plan: the true tip moved tip_um in a random direction, the direction tilted by deg."""
    tip, u, _ = tr
    g = _rng(key)
    v = g.normal(size=3)
    v /= np.linalg.norm(v)
    w = np.cross(u, g.normal(size=3))
    w /= np.linalg.norm(w)
    a = np.radians(deg)
    u2 = np.cos(a) * u + np.sin(a) * w
    return tip + tip_um * v, u2 / np.linalg.norm(u2)


def solve(S, ld, lb, y, topk, hint=None, keep_coarse=None):
    c = S.coarse(ld, y, topk=topk, hint=hint, logp_ber=lb)
    if not c:
        return None
    if keep_coarse is not None:
        keep_coarse[:] = c
    return S.refine(ld, lb, y, c)


def atlas_posterior(S, ld, lb, y, coarse, sol, post_temp, topb=5):
    """What the atlas says each bin is, averaged over the plausible tracks: every refined and coarse candidate line
    is scored exactly (with the plan prior when one is set), weighted by softmax(score / post_temp) (post_temp 1
    when the prior already divides the likelihood), and the atlas labels along each line are summed by weight.
    Returns (pa_div (L, C) float32, Beryl top-b classes (L, b) int16 and weights (L, b) float32)."""
    tips, us, st, _ = sol
    T = np.concatenate([tips, np.array([c[2] for c in coarse])]) if coarse else tips
    U = np.concatenate([us, np.array([c[3] for c in coarse])]) if coarse else us
    Sx = np.concatenate([st, np.ones(len(coarse))]) if coarse else st
    sc = S.score_lines(ld, lb, y, T, U, Sx)
    if S.prior is None:
        sc = sc / post_temp
    w = torch.softmax(sc - sc.max(), 0)
    top = torch.topk(w, min(400, len(w)))
    w, idx = top.values / top.values.sum(), top.indices
    dev = S.dev
    yy = torch.tensor(np.asarray(y, np.float32), device=dev)
    Tt = torch.tensor(T, dtype=torch.float32, device=dev)[idx]
    Ut = torch.tensor(U, dtype=torch.float32, device=dev)[idx]
    St = torch.tensor(Sx, dtype=torch.float32, device=dev)[idx]
    P = Tt[:, None, :] + (St[:, None, None] * yy[None, :, None]) * Ut[:, None, :]
    d = lookup(S.div, P, S.shape)                       # (M, L)
    b = lookup(S.ber, P, S.shape)
    L = len(y)
    C = S.C
    nb = int(S.ber.max().item()) + 1
    pa = torch.zeros((L, C + 1), device=dev)           # column C: voxels under no division (e.g. 'root')
    pa.scatter_add_(1, torch.where(d >= 0, d, torch.full_like(d, C)).T, w[None, :].expand(L, -1).contiguous())
    pa = pa[:, :C]
    pb = torch.zeros((L, nb + 1), device=dev)
    pb.scatter_add_(1, torch.where(b >= 0, b, torch.full_like(b, nb)).T, w[None, :].expand(L, -1).contiguous())
    pb = pb[:, :nb]
    bw, bi = torch.topk(pb, min(topb, nb), 1)
    return pa.cpu().numpy(), bi.cpu().numpy().astype(np.int16), bw.cpu().numpy().astype(np.float32)


def best_line_labels(S, sol, y):
    tips, us, st, sc = sol
    j = int(np.argmax(sc))
    P = torch.tensor(tips[j] + st[j] * np.asarray(y)[:, None] * us[j], dtype=torch.float32, device=S.dev)
    return (lookup(S.div, P, S.shape).cpu().numpy().astype(np.int16),
            lookup(S.ber, P, S.shape).cpu().numpy().astype(np.int16))


def describe(S, sol, sh, tr, tr_pub, dev):
    tips, us, st, sc = sol
    j = int(np.argmax(sc))
    err = line_errors(tips[j], us[j], st[j], tr, sh.y)
    err_pub = line_errors(tips[j], us[j], st[j], tr_pub, sh.y)
    P = torch.tensor(tips[j] + st[j] * sh.y[:, None] * us[j], dtype=torch.float32, device=dev)
    pd = lookup(S.div, P, S.shape).cpu().numpy()
    pb = lookup(S.ber, P, S.shape).cpu().numpy()
    okd = sh.div >= 0
    okb = sh.beryl >= 0
    top = np.argsort(-sc)[:20]
    spread = float(np.median([np.linalg.norm(tips[t] - tips[j]) for t in top]))
    t_pred, p_pred = angles_of(us[j])
    return {**err, 'published': err_pub,
            'div_acc_line': float((pd[okd] == sh.div[okd]).mean()) if okd.any() else None,
            'beryl_acc_line': float((pb[okb] == sh.beryl[okb]).mean()) if okb.any() else None,
            'theta_pred': t_pred, 'phi_pred': p_pred, 'stretch_pred': float(st[j]),
            'top20_tip_spread_um': spread, 'tip_pred': [float(v) for v in tips[j]]}


def summarize(recs, mode):
    summ = {}
    rr_all = [r for r in recs if r.get(mode)]
    for fam in sorted({r['family'] for r in rr_all}) + ['all']:
        rr = [r for r in rr_all if fam == 'all' or r['family'] == fam]
        if not rr:
            continue
        g = lambda k: np.array([r[mode][k] for r in rr if r[mode].get(k) is not None], float)  # noqa: E731
        mb = g('mean_bin_um')
        summ[fam] = {'n': len(rr), 'tip_um_median': float(np.median(g('tip_um'))),
                     'mean_bin_um_median': float(np.median(mb)),
                     'mean_bin_um_median_published': float(np.median([r[mode]['published']['mean_bin_um']
                                                                      for r in rr])),
                     'angle_deg_median': float(np.median(g('angle_deg'))),
                     'within_250um': float((mb <= 250).mean()), 'within_500um': float((mb <= 500).mean()),
                     'within_1000um': float((mb <= 1000).mean()),
                     'angle_within_10deg': float((g('angle_deg') <= 10).mean()),
                     'div_acc_line': float(np.mean(g('div_acc_line'))),
                     'beryl_acc_line': float(np.mean(g('beryl_acc_line')))}
    return summ


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', required=True)
    ap.add_argument('--split', required=True)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--topk', type=int, default=300)
    ap.add_argument('--modes', default='blind,planned')
    ap.add_argument('--plan_tip_um', type=float, default=500.0)
    ap.add_argument('--plan_deg', type=float, default=5.0)
    ap.add_argument('--plan_radius_um', type=float, default=1500.0)
    ap.add_argument('--plan_tol_deg', type=float, default=15.0)
    ap.add_argument('--floor', type=float, default=0.0, help='probability floor per bin (0 = off)')
    ap.add_argument('--coarse_beryl', type=float, default=0.0, help='Beryl weight in the coarse step')
    ap.add_argument('--lam', type=float, default=1.0, help='Beryl weight in the fine step')
    ap.add_argument('--variant', default='', help='suffix of the output files (compare search settings)')
    ap.add_argument('--prior', type=int, default=0, help='planned mode: the plan as a soft Gaussian prior')
    ap.add_argument('--prior_tip_um', type=float, default=500.0)
    ap.add_argument('--prior_deg', type=float, default=5.0)
    ap.add_argument('--temp', type=float, default=1.0, help='likelihood divisor under the prior')
    ap.add_argument('--save_bins', type=int, default=0, help='write bins_<variant>.npz: per bin, the atlas '
                    'posterior over plausible tracks and the best line labels, per mode (for sg.regions)')
    ap.add_argument('--post_temp', type=float, default=64.0, help='blind mode: score divisor of the track posterior')
    a = ap.parse_args()
    modes = a.modes.split(',')
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    run = os.path.join(cfg.RUNS, a.tag, a.split)
    z = np.load(os.path.join(run, 'preds.npz'))
    keys = list(z['keys'])
    srcs = sorted({k.split('/')[0] for k in keys})
    frame = json.load(open(os.path.join(run, 'metrics.json')))['args'].get('frame', 'published')
    shanks = {s.key: s for s in D.load_all(srcs, frame=frame)}
    S = Searcher(dev, floor=a.floor, coarse_beryl=a.coarse_beryl, lam=a.lam)
    sfx = ('_' + a.variant) if a.variant else ''
    out_p = os.path.join(run, 'traj%s.jsonl' % sfx)
    done = set()
    if os.path.exists(out_p) and not a.save_bins:
        done = {json.loads(ln)['key'] for ln in open(out_p)}
    elif os.path.exists(out_p):
        os.replace(out_p, out_p + '.prev')   # bins are written in one piece at the end: start the variant over
    bins = {}
    f = open(out_p, 'a')
    t0 = time.time()
    n = 0
    for i, k in enumerate(keys):
        if k in done or k not in shanks:
            continue
        sh = shanks[k]
        tr_pub = truth_line(sh.ccf, sh.y)
        if tr_pub is None:
            continue
        # the training label frame moves the whole track along itself (frame_um < 0: the probe sat deeper)
        tr = (tr_pub[0] + tr_pub[2] * sh.frame_um * tr_pub[1], tr_pub[1], tr_pub[2]) if sh.frame_um else tr_pub
        ld = z['div_%d' % i].astype(np.float32)
        lb = z['beryl_%d' % i].astype(np.float32)
        t_true, p_true = angles_of(tr[1])
        okd = sh.div >= 0
        rec = {'key': k, 'family': sh.family, 'source': sh.source, 'n_bins': int(len(sh.y)),
               'frame_um': sh.frame_um, 'theta_true': t_true, 'phi_true': p_true, 'stretch_true': float(tr[2]),
               'tip_true': [float(v) for v in tr[0]],
               'div_acc_bins': float((ld.argmax(1)[okd] == sh.div[okd]).mean()) if okd.any() else None}
        Pt = torch.tensor(tr[0] + tr[2] * sh.y[:, None] * tr[1], dtype=torch.float32, device=dev)
        td = lookup(S.div, Pt, S.shape).cpu().numpy()
        rec['div_acc_truthline'] = float((td[okd] == sh.div[okd]).mean()) if okd.any() else None
        if 'blind' in modes:
            cc = []
            sol = solve(S, ld, lb, sh.y, a.topk, keep_coarse=cc)
            rec['blind'] = describe(S, sol, sh, tr, tr_pub, dev) if sol else None
            if a.save_bins and sol:
                pa, bi, bw = atlas_posterior(S, ld, lb, sh.y, cc, sol, a.post_temp)
                d1, b1 = best_line_labels(S, sol, sh.y)
                bins.update({'pa_div_blind_%d' % i: pa.astype(np.float16), 'pb_idx_blind_%d' % i: bi,
                             'pb_w_blind_%d' % i: bw.astype(np.float16), 'line_div_blind_%d' % i: d1,
                             'line_ber_blind_%d' % i: b1})
        if 'planned' in modes:
            ptip, pu = plan_of(k, tr, a.plan_tip_um, a.plan_deg)
            hint = {'u': pu, 'tol_deg': a.plan_tol_deg, 'tip': ptip, 'radius_um': a.plan_radius_um}
            if a.prior:
                S.set_prior(ptip, pu, a.prior_tip_um, a.prior_deg, a.temp)
            cc = []
            sol = solve(S, ld, lb, sh.y, a.topk, hint=hint, keep_coarse=cc)
            if a.save_bins and sol:
                pa, bi, bw = atlas_posterior(S, ld, lb, sh.y, cc, sol, a.post_temp)
                d1, b1 = best_line_labels(S, sol, sh.y)
                bins.update({'pa_div_planned_%d' % i: pa.astype(np.float16), 'pb_idx_planned_%d' % i: bi,
                             'pb_w_planned_%d' % i: bw.astype(np.float16), 'line_div_planned_%d' % i: d1,
                             'line_ber_planned_%d' % i: b1})
                # the plan alone: atlas labels along the planned line
                Pp = torch.tensor(ptip + sh.y[:, None] * pu, dtype=torch.float32, device=dev)
                bins['plan_div_%d' % i] = lookup(S.div, Pp, S.shape).cpu().numpy().astype(np.int16)
                bins['plan_ber_%d' % i] = lookup(S.ber, Pp, S.shape).cpu().numpy().astype(np.int16)
            S.set_prior(None)
            rec['planned'] = describe(S, sol, sh, tr, tr_pub, dev) if sol else None
            if rec['planned'] is not None:
                rec['planned']['plan_tip'] = [float(v) for v in ptip]
                # how far the plan alone is from the truth (what a lab would get by trusting its plan)
                rec['planned']['plan_only'] = line_errors(ptip, pu, 1.0, tr, sh.y)
        f.write(json.dumps(rec) + '\n')
        f.flush()
        n += 1
        if n % 25 == 0:
            print(n, 'shanks', round(time.time() - t0), 's', flush=True)
        if a.limit and n >= a.limit:
            break
    f.close()
    if a.save_bins:
        bins['keys'] = np.array(keys)
        bins['idx_done'] = np.array(sorted({int(k.rsplit('_', 1)[1]) for k in bins if k.startswith('pa_div_')}))
        tmp = os.path.join(run, 'bins%s.tmp.npz' % sfx)
        np.savez_compressed(tmp, **bins)
        os.replace(tmp, os.path.join(run, 'bins%s.npz' % sfx))
    recs = [json.loads(ln) for ln in open(out_p)]
    summ = {m: summarize(recs, m) for m in modes}
    if 'planned' in modes:
        po = [r['planned']['plan_only']['mean_bin_um'] for r in recs if r.get('planned')]
        summ['plan_only_mean_bin_um_median'] = float(np.median(po)) if po else None
    summ['plan'] = {'tip_um': a.plan_tip_um, 'deg': a.plan_deg, 'radius_um': a.plan_radius_um,
                    'tol_deg': a.plan_tol_deg}
    summ['search'] = {'floor': a.floor, 'coarse_beryl': a.coarse_beryl, 'lam': a.lam, 'topk': a.topk,
                      'prior': a.prior, 'prior_tip_um': a.prior_tip_um, 'prior_deg': a.prior_deg, 'temp': a.temp}
    vals = [r['div_acc_bins'] for r in recs if r.get('div_acc_bins') is not None]
    summ['div_acc_bins'] = float(np.mean(vals)) if vals else None
    vals = [r['div_acc_truthline'] for r in recs if r.get('div_acc_truthline') is not None]
    summ['div_acc_truthline'] = float(np.mean(vals)) if vals else None
    cfg.atomic_json(os.path.join(run, 'traj_summary%s.json' % sfx), summ)
    print(json.dumps(summ, indent=1), flush=True)


if __name__ == '__main__':
    main()
