# -*- coding: utf-8 -*-
"""Leadline Brain readout: features of one shank, the networks' calls per 40 um bin, the track search, and the
fused call of each bin (network and atlas along the plausible tracks).

The steps are those of Sexton Global v2 (sg.localize / sg.labread): features from sg.feats (vendored unchanged),
the final networks averaged in probability, then the track search through the Allen CCF (sg.traj, vendored) with
the plan as a soft prior (sd 500 um and 5 degrees, likelihood divided by 64: the settings development fold 0 chose
for a plan off by about 500 um and 5 degrees).
"""
import json
import os

import numpy as np

from . import onto
from .feats import FNAMES as V1_NAMES, extract

PLAN_SD_UM, PLAN_SD_DEG, PLAN_TEMP = 500.0, 5.0, 64.0
PLAN_RADIUS_UM, PLAN_CONE_DEG = 1500.0, 15.0
# fused readout (sg.regions; settings chosen on development fold 0) and calibration temperature (sg.paper stats, T
# fitted on fold 0 by likelihood; expected calibration error on folds 1-4: planned 0.121 -> 0.017, blind 0.074 ->
# 0.022). The bundle's model.json can override them ('fuse').
FUSE_DEFAULT = {'planned': {'beta': 0.5, 'tau': 1.0, 'eps': 0.001, 'T': 2.0},
                'blind': {'beta': 0.25, 'tau': 1.0, 'eps': 0.1, 'T': 1.25}}


class BrainModel:
    def __init__(self, brain_dir, device='cpu'):
        import torch
        from .model import Net
        onto.set_bundle(brain_dir)
        self.meta = json.load(open(os.path.join(brain_dir, 'model.json'), encoding='utf-8'))
        if list(self.meta['fnames'][:len(V1_NAMES)]) != list(V1_NAMES):
            raise RuntimeError('model bundle and feature code disagree on the feature list')
        self.device = device
        self.nets = []
        files = sorted(f for f in os.listdir(brain_dir) if f.startswith('model_s') and f.endswith('.npz'))
        if not files:
            raise RuntimeError('no Leadline Brain networks in ' + brain_dir)
        for f in files:
            z = np.load(os.path.join(brain_dir, f), allow_pickle=False)
            state = {k: torch.from_numpy(np.asarray(z[k])) for k in z.files if k not in ('med', 'iqr')}
            net = Net(2 * len(self.meta['fnames']), self.meta['heads'], d=self.meta['width'], drop=0.0)
            net.load_state_dict(state)
            net.to(device).eval()
            self.nets.append((net, np.asarray(z['med'], np.float32), np.asarray(z['iqr'], np.float32)))
        pre = tuple(self.meta['dropped_prefixes'])
        self.dropped = np.array([n.startswith(pre) for n in self.meta['fnames']]) if pre else \
            np.zeros(len(self.meta['fnames']), bool)
        self._searcher = None

    # ------------------------------------------------------------------ features and calls
    def featurize(self, reader, edge_s=60.0, log=print):
        """Features of one shank reader (see leadline.pipeline.ShankReader). Returns bin heights y on the full 40 um
        grid from the top bin to the bottom one, the feature matrix in the order the networks expect, the meta, and
        `present` (bins that hold a usable contact). Bins without a contact (a sparse probe, or a run of bad
        contacts) stay in as missing rows, so the networks keep the true spacing along the shank; the networks
        were trained that way (sg.train --thin, review round 3). Landmark columns are missing: no published sort."""
        r = extract({'unit': 'shank', 'source': 'leadline', 'usable': [0.0, 1.0], 'edge_s': edge_s}, reader, log=log)
        k = np.round(np.asarray(r['y'], float) / 40.0 - 0.5).astype(int)          # dorsal first
        grid = np.arange(k.max(), k.min() - 1, -1)
        present = np.isin(grid, k)
        y = ((grid + 0.5) * 40.0).astype(np.float32)
        F = np.full((len(y), len(self.meta['fnames'])), np.nan, np.float32)
        F[np.flatnonzero(present), :len(V1_NAMES)] = r['F']
        F[:, self.dropped] = np.nan
        return y, F, r['meta'], present

    def posteriors(self, F):
        import torch
        import torch.nn.functional as Fn
        acc = {}
        for net, med, iqr in self.nets:
            Z = (F - med) / iqr
            M = np.isfinite(Z)
            Z = np.where(M, np.clip(Z, -6.0, 6.0), 0.0).astype(np.float32)
            X = torch.from_numpy(np.concatenate([Z.T, M.T.astype(np.float32)], 0)[None]).to(self.device)
            V = torch.ones((1, 1, len(Z)), device=self.device)
            with torch.no_grad():
                o = net(X, V)
            for h, v in o.items():
                acc.setdefault(h, []).append(Fn.log_softmax(v[0].float(), 0).T.cpu().numpy())
        return {h: np.log(np.mean(np.exp(np.stack(v)), 0) + 1e-12) for h, v in acc.items()}

    def bins(self, y, lp, fused=None):
        """One row per bin. With a track search, the division is the fused call (network and atlas along the
        plausible tracks, calibrated); the network's own call is kept beside it. The region is the most likely Allen
        (Beryl) region inside the called division."""
        bd = self.beryl_division() if fused is not None else None
        out = []
        for i in range(len(y)):
            pn = np.exp(lp['div'][i])
            pd_ = fused['p'][i] if fused is not None else pn
            d = int(pd_.argmax())
            pb = np.exp(lp['beryl'][i])
            top = np.argsort(-pb)[:3]
            r = int(top[0])
            if bd is not None:
                inside = np.flatnonzero(bd == d)
                if len(inside) and pb[inside].max() > 0:
                    r = int(inside[np.argmax(pb[inside])])
            c = int(lp['cosmos'][i].argmax())
            row = {'height_um': float(y[i]), 'division': onto.DIV_NAMES[d], 'p_division': float(pd_[d]),
                   'division_probabilities': {n: round(float(p), 4) for n, p in zip(onto.DIV_NAMES, pd_)},
                   'division_network': onto.DIV_NAMES[int(pn.argmax())], 'p_division_network': float(pn.max()),
                   'cosmos': onto.cosmos(c)['acronym'], 'p_cosmos': float(np.exp(lp['cosmos'][i, c])),
                   'region': onto.beryl(r)['acronym'], 'region_name': onto.beryl(r)['name'],
                   'p_region': float(pb[r]),
                   'region_top3': [[onto.beryl(k)['acronym'], round(float(pb[k]), 4)] for k in top]}
            if fused is not None:
                row['p_atlas_division'] = float(fused['p_atlas'][i, d])
            if onto.DIV_NAMES[d] == 'Isocortex':
                k = int(lp['layer'][i].argmax())
                row['layer'], row['p_layer'] = onto.LAYERS[k], float(np.exp(lp['layer'][i, k]))
            out.append(row)
        return out

    def beryl_division(self):
        """Division of each Beryl class (its most common division in the atlas volume)."""
        if getattr(self, '_bd', None) is None:
            S = self.searcher()
            div = S.div.cpu().numpy().ravel().astype(np.int64)
            ber = S.ber.cpu().numpy().ravel().astype(np.int64)
            m = (div >= 0) & (ber >= 0)
            C = len(onto.DIV_NAMES)
            nb = int(ber.max()) + 1
            M = np.bincount(ber[m] * C + div[m], minlength=nb * C).reshape(nb, C)
            self._bd = np.where(M.sum(1) > 0, M.argmax(1), -1)
        return self._bd

    # ------------------------------------------------------------------ track and fused calls
    def searcher(self):
        if self._searcher is None:
            from .traj import Searcher
            self._searcher = Searcher(self.device)
        return self._searcher

    def fuse_settings(self, mode):
        st = dict(FUSE_DEFAULT[mode])
        st.update((self.meta.get('fuse') or {}).get(mode) or {})
        return st

    def locate(self, lp, y, plan=None, n=3):
        """The track search and the fused division calls (as sg.evaltraj + sg.regions, review round 2).

        Returns (tracks, fused). tracks: the best distinct tracks (tips 300 um apart, mirror images folded). fused:
        {'mode', 'p' (bins x divisions, calibrated), 'p_atlas' (share of the plausible tracks that put each bin in
        each division), 'settings'}; None when no track was found. fused = softmax((log p_net - tau log prior +
        beta log(p_atlas + eps)) / T), with beta, tau, eps chosen on development fold 0 and T fitted there by
        likelihood (planned T 2.0, blind T 1.25). plan: dict with 'tip' (CCF um, NaN for an unknown coordinate)
        and/or 'u' (unit direction tip -> top), and optional sd/temp overrides."""
        import torch
        from .traj import MID_LR, angles_of, lookup, mirror
        S = self.searcher()
        hint = None
        if plan:
            hint = {'radius_um': plan.get('radius_um', PLAN_RADIUS_UM), 'tol_deg': plan.get('cone_deg', PLAN_CONE_DEG)}
            if plan.get('tip') is not None:
                hint['tip'] = np.asarray(plan['tip'], float)
            if plan.get('u') is not None:
                hint['u'] = np.asarray(plan['u'], float)
            S.set_prior(hint.get('tip'), hint.get('u'), plan.get('sd_um', PLAN_SD_UM), plan.get('sd_deg', PLAN_SD_DEG),
                        plan.get('temp', PLAN_TEMP))
        else:
            S.set_prior(None)
        try:
            c = S.coarse(lp['div'], y, hint=hint, logp_ber=lp['beryl'])
            if not c:
                return [], None
            sol = S.refine(lp['div'], lp['beryl'], y, c)
            pa = self._atlas_posterior(S, lp, y, c, sol)
        finally:
            S.set_prior(None)
        tips, us, st, sc = sol
        out, seen = [], []
        for j in np.argsort(-sc):
            t = tips[j]
            if any(min(np.linalg.norm(t - s), np.linalg.norm(mirror(t) - s)) < 300 for s in seen):
                continue
            seen.append(t)
            th, ph = angles_of(us[j])
            P = torch.tensor(t + st[j] * np.asarray(y)[:, None] * us[j], dtype=torch.float32, device=self.device)
            pb = lookup(S.ber, P, S.shape).cpu().numpy()
            pdv = lookup(S.div, P, S.shape).cpu().numpy()
            top = t + st[j] * float(np.max(y)) * us[j]
            out.append({'score': float(sc[j]), 'tip_ccf_um': [float(v) for v in t],
                        'top_ccf_um': [float(v) for v in top], 'theta_deg': th, 'phi_deg': ph,
                        'stretch': float(st[j]), 'hemisphere': 'right' if t[2] > MID_LR else 'left',
                        'mirror_tip_ccf_um': [float(v) for v in mirror(t)],
                        'atlas_region_top_down': [onto.beryl(v)['acronym'] if v >= 0 else '?' for v in pb],
                        'atlas_division_top_down': [onto.DIV_NAMES[int(v)] if v >= 0 else '?' for v in pdv]})
            if len(out) >= n:
                break
        mode = 'planned' if plan else 'blind'
        fs = self.fuse_settings(mode)
        prior = self.meta.get('div_log_prior')
        prior = np.zeros(len(onto.DIV_NAMES)) if prior is None else np.asarray(prior, float)
        z = (lp['div'] - fs['tau'] * prior[None, :] + fs['beta'] * np.log(pa + fs['eps'])) / fs['T']
        z = z - z.max(1, keepdims=True)
        p = np.exp(z)
        p /= p.sum(1, keepdims=True)
        return out, {'mode': mode, 'p': p, 'p_atlas': pa, 'settings': fs,
                     'prior_from_bundle': self.meta.get('div_log_prior') is not None}

    def _atlas_posterior(self, S, lp, y, coarse, sol, post_temp=64.0):
        """sg.evaltraj.atlas_posterior, division level: what the atlas says each bin is, averaged over the plausible
        tracks (refined and coarse candidates scored exactly, weighted by softmax(score), the score divided by
        post_temp when no plan prior already divides the likelihood)."""
        import torch
        from .traj import lookup
        tips, us, st, _ = sol
        T = np.concatenate([tips, np.array([c[2] for c in coarse])]) if coarse else tips
        U = np.concatenate([us, np.array([c[3] for c in coarse])]) if coarse else us
        Sx = np.concatenate([st, np.ones(len(coarse))]) if coarse else st
        sc = S.score_lines(lp['div'], lp['beryl'], y, T, U, Sx)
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
        d = lookup(S.div, P, S.shape)
        C = S.C
        pa = torch.zeros((len(y), C + 1), device=dev)
        pa.scatter_add_(1, torch.where(d >= 0, d, torch.full_like(d, C)).T, w[None, :].expand(len(y), -1).contiguous())
        return pa[:, :C].cpu().numpy().astype(np.float64)

    def tracks(self, lp, y, plan=None, n=3):
        return self.locate(lp, y, plan, n)[0]
