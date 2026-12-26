# -*- coding: utf-8 -*-
"""Sexton Global v2 on the lab's own recordings (KCNT1 and PTEN, H3 probes). Reading only (VACC GPU).

The user, 2026-12-25: "can you run our KCNT1 and PTEN mice on the most recent Global and the most recent HIP
focused one? And let me know what the results say?" That is the go-ahead to read these recordings with frozen
Global models. Nothing trains or tunes on them, and nothing read here goes back into Global development.

    python -m sg.labread --tag L3 --list <recordings.json> --root <Jarvis_temp> --out <folder> [--keys k1 k2]

Input: the same Miss check v2 extracts the v5 lab check read (1,250 Hz, 60 Hz notched, 0.25 uV per count,
CSC1 at the top; <root>/<data_dir>/lfp.npy + info.json) and the same bad contacts (the lab's list plus the
neighbour tests in results/<key>/result.json). Bad contacts are left out of their 40 um bin; a bin with no good
contact is missing.

Features: Global's own (sg.feats.extract, unchanged): 8 windows of 8 s spread over the recording (60 s skipped at
each end), H3 geometry (64 contacts, 20 um, contact 1 at the top). The extracts hold no spike band and the lab has
no published sort, so the spike-band features and unit landmarks are missing (training hid each on 25% of views).
L3 drops the LF landmarks by design.

Readout (as sg.localize): the run's final_s* networks, probabilities averaged, per 40 um bin (division, Cosmos,
Beryl). Two track searches through the CCF:
  blind    - no plan;
  planned  - the lab's craniotomy note (AP -2.2, ML 1.4 from bregma, "can vary a lot"; Sextant's loose prior),
             vertical, the tip 200 um below the deepest hippocampal-formation voxel on that vertical line (the
             probe is aimed to span CA1 to the dentate). Bregma in CCF: AP 5400, LR 5700 (the convention of
             traj.MID_LR). Plan sd 500 um and 5 deg, temp 64, radius 1,500 um, cone 15 deg: the settings chosen
             on development fold 0 for a plan off by about 500 um and 5 degrees. The plan does not use the
             recording.
"""
import argparse
import json
import os
import time

import numpy as np
import torch

from . import dataset as D, onto
from .feats import extract
from .featset import FNAMES, LM_GROUPS
from .landmarks import LM_NAMES
from .localize import load_models, posteriors
from .traj import MID_LR, Searcher, angles_of, direction, lookup, mirror, VOX

PITCH = 20.0
N_CONTACTS = 64
SCALE_V = 0.25e-6
BREGMA_AP, BREGMA_LR = 5400.0, MID_LR
PLAN_AP_MM, PLAN_ML_MM = -2.2, 1.4


class LabReader:
    """One lab extract as a Global reader: LF only, rows dorsal first, values in volts."""

    def __init__(self, d, bad):
        info = json.load(open(os.path.join(d, 'info.json')))
        self.fs = float(info.get('fs', 1250.0))
        if abs(self.fs - 1250.0) > 1e-6 or abs(float(info.get('scale_uv', 0.25)) - 0.25) > 1e-9:
            raise ValueError('unexpected extract rate or scale')
        self.lfp = np.load(os.path.join(d, 'lfp.npy'), mmap_mode='r')
        if self.lfp.shape[0] != N_CONTACTS:
            raise ValueError('expected 64 contacts')
        self.n_samples = int(self.lfp.shape[1])
        self.good = [i for i in range(N_CONTACTS) if not bad[i]]
        self.rows = [{'axial_um': float((N_CONTACTS - 1 - i) * PITCH), 'cols': [i], 'n_ch': 1, 'atlas_id': -1,
                      'ccf': [np.nan] * 3, 'bad': False} for i in self.good]
        self.has_fast = False
        self.bytes_read = 0
        self.info = {'extract': d, 'fs_raw': info.get('fs_raw')}

    def read(self, s0, s1):
        return np.asarray(self.lfp[self.good, int(s0):int(s1)], np.float64) * SCALE_V


def bad_of(rec, root):
    res_dir = 'dsreview/results' if rec['ds_reading'] == 'dsreview' else 'labcheck5/results'
    R = json.load(open(os.path.join(root, res_dir, rec['key'], 'result.json')))
    found = [b['csc'] if isinstance(b, dict) else b for b in (R.get('auto_bad') or [])]
    cs = sorted({int(c) for c in list(R.get('lab_bad') or []) + found if 1 <= int(c) <= N_CONTACTS})
    bad = np.zeros(N_CONTACTS, bool)
    bad[[c - 1 for c in cs]] = True
    return bad, cs


def plan_tip(S):
    """The craniotomy's vertical line; the tip 200 um below its deepest hippocampal-formation voxel."""
    ap = BREGMA_AP - PLAN_AP_MM * 1000.0
    lr = BREGMA_LR + PLAN_ML_MM * 1000.0
    i, k = int(round(ap / VOX)), int(round(lr / VOX))
    col = S.div[i, :, k].cpu().numpy()
    hpf = np.flatnonzero(col == onto.DIV_NAMES.index('HPF'))
    if not len(hpf):
        raise RuntimeError('no HPF on the plan line')
    return np.array([ap, hpf.max() * VOX + 200.0, lr])


def tracks_of(S, lp, y, bcls, dev, hint, n):
    c = S.coarse(lp['div'], y, hint=hint, logp_ber=lp['beryl'])
    out = []
    if not c:
        return out
    tips, us, st, sc = S.refine(lp['div'], lp['beryl'], y, c)
    seen = []
    for j in np.argsort(-sc):
        t = tips[j]
        if any(min(np.linalg.norm(t - s), np.linalg.norm(mirror(t) - s)) < 300 for s in seen):
            continue
        seen.append(t)
        th, ph = angles_of(us[j])
        P = torch.tensor(t + st[j] * y[:, None] * us[j], dtype=torch.float32, device=dev)
        pb = lookup(S.ber, P, S.shape).cpu().numpy()
        pdv = lookup(S.div, P, S.shape).cpu().numpy()
        path_b = [onto.acronym(int(bcls[v])) if v >= 0 else '?' for v in pb]
        path_d = [onto.DIV_NAMES[int(v)] if v >= 0 else '?' for v in pdv]
        out.append({'score': float(sc[j]), 'tip_ccf_um': [float(v) for v in t], 'theta_deg': th, 'phi_deg': ph,
                    'stretch': float(st[j]), 'hemisphere': 'right' if t[2] > MID_LR else 'left',
                    'tip_bregma_mm': {'AP': round((BREGMA_AP - t[0]) / 1000.0, 2),
                                      'ML': round(abs(t[2] - BREGMA_LR) / 1000.0, 2)},
                    'path_beryl_top_down': path_b, 'path_division_top_down': path_d})
        if len(out) >= n:
            break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', default='L3')
    ap.add_argument('--list', required=True)
    ap.add_argument('--root', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--keys', nargs='*')
    ap.add_argument('--tracks', type=int, default=3)
    a = ap.parse_args()
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    recs = json.load(open(a.list, encoding='utf-8'))
    if a.keys:
        recs = [r for r in recs if r['key'] in set(a.keys)]
    models = load_models(a.tag, dev)
    ar = models[0][1]['args']
    drop = [x for x in (ar.get('drop_feats') or '').split(',') if x] + list(LM_GROUPS[ar.get('lm', 'all')])
    bcls, ccls = models[0][1]['beryl_classes'], models[0][1]['cosmos_classes']
    S = Searcher(dev)
    ptip = plan_tip(S)
    pu = direction(0.0, 0.0)
    os.makedirs(a.out, exist_ok=True)
    print('models', len(models), 'plan tip', ptip, flush=True)
    for rec in recs:
        out = os.path.join(a.out, rec['key'] + '.json')
        if os.path.exists(out):
            print('done before', rec['key'], flush=True)
            continue
        t0 = time.time()
        try:
            bad, bad_cs = bad_of(rec, a.root)
            rd = LabReader(os.path.join(a.root, rec['data_dir']), bad)
            u = {'unit': rec['key'], 'source': 'lab', 'usable': [0.0, 1.0], 'edge_s': 60.0}
            r = extract(u, rd, log=lambda *x: print(*x, flush=True))
        except (OSError, ValueError, KeyError) as e:
            print('FAILED', rec['key'], type(e).__name__, e, flush=True)
            continue
        y = r['y']
        F = np.concatenate([r['F'], np.full((len(y), len(LM_NAMES)), np.nan, np.float32)], 1)
        if drop:
            pre = tuple(drop)
            F[:, [i for i, n in enumerate(FNAMES) if n.startswith(pre)]] = np.nan
        lp = posteriors(models, F, dev)
        bins = []
        for i in range(len(y)):
            pd_ = np.exp(lp['div'][i])
            d, b, c = int(pd_.argmax()), int(lp['beryl'][i].argmax()), int(lp['cosmos'][i].argmax())
            top = np.argsort(-np.exp(lp['beryl'][i]))[:3]
            # contacts (0 = CSC1, the top) whose height falls in this 40 um bin
            row = {'height_um': float(y[i]), 'contacts': [k for k in range(N_CONTACTS) if int(np.floor(
                       (N_CONTACTS - 1 - k) * PITCH / 40.0 + 1e-6)) == int(np.floor(y[i] / 40.0))],
                   'division': onto.DIV_NAMES[d], 'p_division': float(pd_[d]), 'p_hpf': float(pd_[3]),
                   'cosmos': onto.acronym(int(ccls[c])), 'p_cosmos': float(np.exp(lp['cosmos'][i, c])),
                   'beryl': onto.acronym(int(bcls[b])), 'p_beryl': float(np.exp(lp['beryl'][i, b])),
                   'beryl_top3': [[onto.acronym(int(bcls[k])), round(float(np.exp(lp['beryl'][i, k])), 4)]
                                  for k in top]}
            if onto.DIV_NAMES[d] == 'Isocortex':
                k = int(lp['layer'][i].argmax())
                row['layer'], row['p_layer'] = onto.LAYERS[k], float(np.exp(lp['layer'][i, k]))
            bins.append(row)
        S.set_prior(None, None)
        blind = tracks_of(S, lp, y, bcls, dev, None, a.tracks)
        hint = {'tip': ptip, 'u': pu, 'radius_um': 1500.0, 'tol_deg': 15.0}
        S.set_prior(ptip, pu, 500.0, 5.0, 64.0)
        planned = tracks_of(S, lp, y, bcls, dev, hint, a.tracks)
        S.set_prior(None, None)
        res = {'key': rec['key'], 'tag': a.tag, 'models': len(models), 'bad_contacts': bad_cs,
               'bins_top_down': bins, 'tracks_blind': blind, 'tracks_planned': planned,
               'plan': {'tip_ccf_um': [float(v) for v in ptip], 'bregma_mm': {'AP': PLAN_AP_MM, 'ML': PLAN_ML_MM},
                        'direction': 'vertical', 'sd_um': 500, 'sd_deg': 5, 'temp': 64, 'radius_um': 1500,
                        'cone_deg': 15},
               'lf_windows_s': r['meta']['lf_windows_s'], 'seconds': round(time.time() - t0, 1),
               'goahead': 'the user, 2026-12-25: run our KCNT1 and PTEN mice on the most recent Global; reading '
                          'only, frozen models, nothing trains on these recordings'}
        tmp = out + '.tmp'
        with open(tmp, 'w') as f:
            json.dump(res, f)
        os.replace(tmp, out)
        print('read', rec['key'], '%.1f s' % (time.time() - t0),
              ' '.join(b['beryl'] for b in bins[::4]), '| planned', planned[0]['tip_bregma_mm'] if planned else None,
              flush=True)


if __name__ == '__main__':
    main()
