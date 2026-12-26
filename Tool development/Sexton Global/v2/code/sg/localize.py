# -*- coding: utf-8 -*-
"""Read one probe shank: regions along the shank and the track through the brain (VACC GPU or CPU).
v2: the network also reads the physiological landmarks (sg.landmarks): from the landmark store for --npz, or
computed while streaming for --source/--unit (LF landmarks always; unit landmarks when the source has a sort).

    python -m sg.localize --tag g1 --npz <store>/feats/ibl/<pid>.npz --out reading.json
    python -m sg.localize --tag g1 --source ibl --unit <pid> --out reading.json      # streams the recording
    ... [--plan-tip AP,DV,LR --plan-dir THETA,PHI]                                    # a lab's plan, if known
        [--plan-sigma-um 500 --plan-sigma-deg 5 --temp 64 --plan-radius 1500 --plan-tol 15]

With a plan the track search keeps lines whose tip lies within --plan-radius of the planned tip and whose
direction lies within --plan-tol of the planned one (any angle from vertical), and scores each line as
log-likelihood / temp + log prior (a Gaussian of sd --plan-sigma-um around the planned tip and --plan-sigma-deg
around the planned direction). temp 64 was chosen on development fold 0 (12-25) for a plan that is off by about
500 um and 5 degrees; it is the right setting only if the lab's plans are that good.

The models are the run's 'final_s*' networks (every development mouse, one per seed); their per-bin log
posteriors are averaged. The answer holds, for every 40 um bin from the top of the shank: the division, Cosmos
and Beryl calls with probabilities (and the isocortex layer where the division is isocortex); then the best
tracks (tip and top in CCF um, angle from vertical, azimuth, stretch, score), mirror images marked as such:
ephys cannot tell the hemispheres apart, so a blind reading always comes with its mirror track.
"""
import argparse
import glob
import json
import os

import numpy as np
import torch
import torch.nn.functional as Fn

from . import cfg, dataset as D, onto
from .model import Net
from .traj import MID_LR, Searcher, angles_of, direction, lookup, mirror


def load_models(tag, dev):
    paths = sorted(glob.glob(os.path.join(cfg.RUNS, tag, 'final_s*', 'model.pt')))
    if not paths:
        raise SystemExit('no final models under runs/%s' % tag)
    out = []
    for p in paths:
        ck = torch.load(p, map_location=dev, weights_only=False)
        net = Net(2 * len(ck['fnames']), ck['heads'], d=ck['args']['width'], drop=0.0).to(dev)
        net.load_state_dict(ck['state'])
        net.eval()
        out.append((net, ck))
    return out


def posteriors(models, F, dev):
    acc = {}
    for net, ck in models:
        Z, M = D.normed(F, ck['med'], ck['iqr'])
        X = torch.from_numpy(np.concatenate([Z.T, M.T], 0)[None]).to(dev)
        V = torch.ones((1, 1, len(Z)), device=dev)
        with torch.no_grad():
            o = net(X, V)
        for h, v in o.items():
            lp = Fn.log_softmax(v[0].float(), 0).T.cpu().numpy()
            acc.setdefault(h, []).append(lp)
    # average probabilities across models, back to log
    return {h: np.log(np.mean(np.exp(np.stack(v)), 0) + 1e-12) for h, v in acc.items()}


def featurize(source, unit_id):
    """v1 features plus the v2 landmarks of one planned public shank, streamed."""
    from .feats import bins_of, extract
    from .landmarks import LM_LF, LM_NAMES, lf_landmarks, unit_landmarks
    from .lmunits import load_units
    from .readers import load_plan, open_reader
    u = next((u for u in load_plan(source) if u['unit'] == unit_id), None)
    if u is None:
        raise SystemExit('unit %s not in the %s plan' % (unit_id, source))
    rd = open_reader(u)
    r = extract(u, rd)
    _, members, centre, _, _, _ = bins_of(rd.rows)
    L = np.full((len(centre), len(LM_NAMES)), np.nan, np.float32)
    if getattr(rd, 'fs', 0) and getattr(rd, 'n_samples', 0):
        L[:, :len(LM_LF)], _ = lf_landmarks(rd, u, centre, members)
    try:
        L[:, len(LM_LF):], _ = unit_landmarks(load_units(u), centre)
    except Exception as e:  # noqa: BLE001
        print('no unit landmarks:', type(e).__name__, str(e)[:200], flush=True)
    return r['y'], np.concatenate([r['F'], L], 1), r.get('atlas'), r.get('ccf')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', required=True)
    ap.add_argument('--npz')
    ap.add_argument('--source')
    ap.add_argument('--unit')
    ap.add_argument('--out', required=True)
    ap.add_argument('--tracks', type=int, default=5)
    ap.add_argument('--plan-tip')
    ap.add_argument('--plan-dir')
    ap.add_argument('--plan-radius', type=float, default=1500.0)
    ap.add_argument('--plan-tol', type=float, default=15.0)
    ap.add_argument('--plan-sigma-um', type=float, default=500.0)
    ap.add_argument('--plan-sigma-deg', type=float, default=5.0)
    ap.add_argument('--temp', type=float, default=64.0)
    a = ap.parse_args()
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    if a.npz:
        z = np.load(a.npz, allow_pickle=False)
        y, F = z['y'].astype(np.float32), z['F'].astype(np.float32)
        # v2: the shank's landmarks from the landmark store (same source folder and file name), if any
        F = np.concatenate([F, D._landmarks(os.path.basename(os.path.dirname(a.npz)), os.path.basename(a.npz), y)],
                           1)
    else:
        y, F, _, _ = featurize(a.source, a.unit)
    models = load_models(a.tag, dev)
    from .featset import FNAMES, LM_GROUPS
    ar = models[0][1]['args']
    drop = [x for x in (ar.get('drop_feats') or '').split(',') if x] + list(LM_GROUPS[ar.get('lm', 'all')])
    if drop:   # a model trained with features removed reads the same features as missing
        pre = tuple(drop)
        F = F.copy()
        F[:, [i for i, n in enumerate(FNAMES) if n.startswith(pre)]] = np.nan
    lp = posteriors(models, F, dev)
    bcls = models[0][1]['beryl_classes']
    ccls = models[0][1]['cosmos_classes']
    bins = []
    for i in range(len(y)):
        d = int(lp['div'][i].argmax())
        b = int(lp['beryl'][i].argmax())
        c = int(lp['cosmos'][i].argmax())
        row = {'height_um': float(y[i]), 'division': onto.DIV_NAMES[d], 'p_division': float(np.exp(lp['div'][i, d])),
               'cosmos': onto.acronym(int(ccls[c])), 'p_cosmos': float(np.exp(lp['cosmos'][i, c])),
               'beryl': onto.acronym(int(bcls[b])), 'p_beryl': float(np.exp(lp['beryl'][i, b]))}
        if onto.DIV_NAMES[d] == 'Isocortex':
            k = int(lp['layer'][i].argmax())
            row['layer'], row['p_layer'] = onto.LAYERS[k], float(np.exp(lp['layer'][i, k]))
        bins.append(row)
    S = Searcher(dev)
    hint = None
    if a.plan_tip or a.plan_dir:
        hint = {'radius_um': a.plan_radius, 'tol_deg': a.plan_tol}
        if a.plan_tip:
            hint['tip'] = [float(v) for v in a.plan_tip.split(',')]
        if a.plan_dir:
            th, ph = (float(v) for v in a.plan_dir.split(','))
            hint['u'] = direction(th, ph)
        S.set_prior(hint.get('tip'), hint.get('u'), a.plan_sigma_um, a.plan_sigma_deg, a.temp)
    c = S.coarse(lp['div'], y, hint=hint, logp_ber=lp['beryl'])
    tracks = []
    if c:
        tips, us, st, sc = S.refine(lp['div'], lp['beryl'], y, c)
        order = np.argsort(-sc)
        seen = []
        for j in order:
            # one entry per distinct track (tips 300 um apart), mirrors folded together
            t = tips[j]
            if any(min(np.linalg.norm(t - s), np.linalg.norm(mirror(t) - s)) < 300 for s in seen):
                continue
            seen.append(t)
            th, ph = angles_of(us[j])
            top = t + st[j] * float(np.max(y)) * us[j]
            P = torch.tensor(t + st[j] * y[:, None] * us[j], dtype=torch.float32, device=dev)
            pb = lookup(S.ber, P, S.shape).cpu().numpy()
            pdv = lookup(S.div, P, S.shape).cpu().numpy()
            # Beryl folds fiber tracts and ventricles into 'root': name those bins by their division instead
            path = [(onto.acronym(int(bcls[v])) if v >= 0 else '?') if onto.acronym(int(bcls[v])) != 'root' or dv < 0
                    else onto.DIV_NAMES[int(dv)] for v, dv in zip(pb, pdv)]
            tracks.append({'score': float(sc[j]), 'tip_ccf_um': [float(v) for v in t],
                           'top_ccf_um': [float(v) for v in top], 'theta_deg': th, 'phi_deg': ph,
                           'stretch': float(st[j]), 'hemisphere': 'right' if t[2] > MID_LR else 'left',
                           'mirror_tip_ccf_um': [float(v) for v in mirror(t)],
                           'atlas_path_top_down': path})
            if len(tracks) >= a.tracks:
                break
    out = {'tag': a.tag, 'models': len(models), 'bins_top_down': bins, 'tracks': tracks, 'plan': hint and
           {k: (list(map(float, v)) if hasattr(v, '__len__') else v) for k, v in hint.items()},
           'note': 'Blind readings cannot tell the hemispheres apart: each track has a mirror twin across the '
                   'midline (LR 5700 um) that scores the same.'}
    with open(a.out + '.tmp', 'w') as f:
        json.dump(out, f, indent=1)
    os.replace(a.out + '.tmp', a.out)
    print('bins', len(bins), 'tracks', len(tracks), 'best', tracks[0] if tracks else None, flush=True)


if __name__ == '__main__':
    main()
