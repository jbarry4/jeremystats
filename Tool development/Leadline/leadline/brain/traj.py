# -*- coding: utf-8 -*-
"""Vendored from Sexton Global v2 sg/traj.py (Leadline Brain). Three changes, marked LEADLINE: the atlas volumes
come from the model bundle (atlas_25um.npz) instead of the Allen nrrd and iblatlas, and a plan tip may leave
any coordinate unknown (NaN), so a plan with AP and ML but no depth constrains the search in AP and ML only; the blind direction grid is cached only on a GPU.

Where does the probe run? A search over straight lines through the Allen CCF (VACC GPU).

Geometry: the bin at height y (um above the tip) sits at T + s * y * u, with T the tip, u the unit direction from
the tip toward the top of the shank and s a stretch (0.94, 1, 1.06, as v5). u = (sin t cos p, -cos t, sin t sin p)
in CCF (ap, dv, lr): t is the angle from vertical, p the azimuth (0 = tip pointing back... see below).

Coarse step (division level, 15 classes): for every direction on the grid (t = 0..55 deg by 5, p by 15; with a plan,
instead every direction within the plan's cone, at any angle from vertical, about 2.5 deg apart) the lines
of that direction form a 2-D family (100 um apart in the plane across u). Each line is sampled every 40 um and its
labels looked up; the shank's per-bin log posteriors slide along it as a 1-D cross-correlation (conv1d), so every
(line, depth) pair is scored at once. Fine step (Beryl level): the best coarse candidates are perturbed (tip
+-40/80 um, direction +-2.5 deg, stretch) and scored on division + Beryl posteriors.
The search covers both hemispheres; ephys cannot tell them apart, so errors are taken against the closer of the
predicted line and its mirror image.
"""
import math

import numpy as np
import torch
import torch.nn.functional as Fn

from . import onto

VOX = 25.0
MID_LR = 5700.0


def load_volumes(dev):
    """LEADLINE: division index (int8) and Beryl class index (int16) volumes, (AP, DV, LR) at 25 um."""
    z = np.load(onto.bundle_file('atlas_25um.npz'))
    div = np.asarray(z['div'], np.int8)
    ber = np.asarray(z['ber'], np.int16)
    return torch.from_numpy(div).to(dev), torch.from_numpy(ber).to(dev), div.shape


def direction(theta_deg, phi_deg):
    t, p = math.radians(theta_deg), math.radians(phi_deg)
    return np.array([math.sin(t) * math.cos(p), -math.cos(t), math.sin(t) * math.sin(p)])


def directions(tmax=45, tstep=5, pstep=15):
    out = [(0.0, 0.0)]
    for t in np.arange(tstep, tmax + 0.1, tstep):
        for p in np.arange(0, 360, pstep):
            out.append((float(t), float(p)))
    return out


def cone_directions(u0, tol_deg, step_deg=2.5):
    """Unit vectors within tol_deg of u0 (tip -> top): rings every step_deg, about step_deg apart on each ring."""
    u0 = np.asarray(u0, float)
    u0 = u0 / np.linalg.norm(u0)
    e1, e2 = basis(u0)
    out = [u0]
    for a in np.arange(step_deg, tol_deg + 1e-6, step_deg):
        n = max(6, int(round(2 * math.pi * a / step_deg)))
        ar = math.radians(a)
        for k in range(n):
            b = 2 * math.pi * k / n
            v = math.cos(ar) * u0 + math.sin(ar) * (math.cos(b) * e1 + math.sin(b) * e2)
            out.append(v / np.linalg.norm(v))
    return out


def basis(u):
    a = np.array([1.0, 0.0, 0.0]) if abs(u[0]) < 0.9 else np.array([0.0, 0.0, 1.0])
    e1 = np.cross(u, a)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(u, e1)
    return e1, e2


def lookup(vol, P, shape):
    """Labels at CCF points P (..., 3) in um (ap, dv, lr); outside the volume -> 0 (outside the brain)."""
    idx = torch.round(P / VOX).long()
    ok = (idx[..., 0] >= 0) & (idx[..., 0] < shape[0]) & (idx[..., 1] >= 0) & (idx[..., 1] < shape[1]) & \
         (idx[..., 2] >= 0) & (idx[..., 2] < shape[2])
    i0 = idx[..., 0].clamp(0, shape[0] - 1)
    i1 = idx[..., 1].clamp(0, shape[1] - 1)
    i2 = idx[..., 2].clamp(0, shape[2] - 1)
    lab = vol[i0, i1, i2].long()
    return torch.where(ok, lab, torch.zeros_like(lab))


class Searcher:
    def __init__(self, dev, spacing=100.0, half=6500.0, tstep=40.0, tmax=55, dstep=5, pstep=15, floor=0.0,
                 coarse_beryl=0.0, lam=1.0):
        """floor: per-bin probabilities below it count as it (0 = off), so a few confidently wrong bins cannot
        outvote the rest; coarse_beryl: weight of the Beryl posteriors in the coarse step (0 = division only);
        lam: weight of the Beryl posteriors in the fine step."""
        self.dev = dev
        self.lfloor = math.log(floor) if floor > 0 else None
        self.coarse_beryl = coarse_beryl
        self.lam = lam
        self.div, self.ber, self.shape = load_volumes(dev)
        self.C = len(onto.DIV_NAMES)
        self.dirs = directions(tmax, dstep, pstep)
        self.centre = torch.tensor([self.shape[0] * VOX / 2, self.shape[1] * VOX / 2, self.shape[2] * VOX / 2],
                                   device=dev, dtype=torch.float32)
        g = torch.arange(-half, half + 0.1, spacing, device=dev, dtype=torch.float32)
        self.ga, self.gb = torch.meshgrid(g, g, indexing='ij')
        self.t = torch.arange(-half, half + 0.1, tstep, device=dev, dtype=torch.float32)
        self.tstep = tstep
        self.cache = {}
        self.use_cache = str(dev).startswith('cuda')   # LEADLINE
        self.prior = None   # soft plan prior, set per shank by set_prior (planned mode)

    def set_prior(self, tip=None, u=None, sig_tip_um=500.0, sig_deg=5.0, temp=1.0):
        """A lab's plan as a soft prior: score = log-likelihood / temp - |tip - plan|^2 / (2 sig_tip^2)
        - angle^2 / (2 sig_deg^2). temp > 1 says the bins are not independent (their errors run in stretches),
        so the sum of their log posteriors is worth fewer independent votes. None clears it."""
        if tip is None and u is None:
            self.prior = None
            return
        if tip is not None:
            tip = np.asarray(tip, float)
        if u is not None:
            u = np.asarray(u, float)
            u = u / np.linalg.norm(u)
        self.prior = {'tip': tip, 'u': u, 'sig_tip': float(sig_tip_um),
                      'sig_deg': float(sig_deg), 'temp': float(temp)}

    def _prior_terms(self, T, U):
        """Log prior of tips T (M, 3) and directions U (M, 3) (torch), 0 without a prior."""
        pr = self.prior
        out = torch.zeros(T.shape[0], device=self.dev, dtype=torch.float32)
        if pr['tip'] is not None:
            # LEADLINE: unknown plan coordinates (NaN) carry no prior
            m = torch.tensor(np.isfinite(pr['tip']).astype(np.float32), device=self.dev)
            pt = torch.tensor(np.nan_to_num(pr['tip']), device=self.dev, dtype=torch.float32)
            out = out - 0.5 * (((T - pt) ** 2) * m).sum(-1) / pr['sig_tip'] ** 2
        if pr['u'] is not None:
            pu = torch.tensor(pr['u'], device=self.dev, dtype=torch.float32)
            ang = torch.rad2deg(torch.arccos(torch.clamp((U * pu).sum(-1), -1.0, 1.0)))
            out = out - 0.5 * (ang / pr['sig_deg']) ** 2
        return out

    def family(self, k):
        """Division labels (lines, T) of direction k, lines that touch the brain only (cached; unknown = C).
        With coarse_beryl, also the Beryl class labels of the same samples (unknown = number of classes).
        k is an index into the blind grid (cached) or an explicit unit vector (a plan's cone; not cached)."""
        explicit = not isinstance(k, (int, np.integer))
        if not explicit and k in self.cache:
            return self.cache[k]
        u = np.asarray(k, float) / np.linalg.norm(k) if explicit else direction(*self.dirs[k])
        e1, e2 = basis(u)
        U, E1, E2 = (torch.tensor(v, device=self.dev, dtype=torch.float32) for v in (u, e1, e2))
        O = self.centre + self.ga.reshape(-1, 1) * E1 + self.gb.reshape(-1, 1) * E2  # (N, 3)
        P = O[:, None, :] + self.t[None, :, None] * U                               # (N, T, 3)
        lab = lookup(self.div, P, self.shape)                                       # (N, T)
        keep = (lab > 0).any(1)
        O, lab, P = O[keep], lab[keep], P[keep]
        lab = torch.where(lab < 0, torch.full_like(lab, self.C), lab).to(torch.int16)
        labb = None
        if self.coarse_beryl > 0:
            nb = len(onto.beryl_classes())
            labb = lookup(self.ber, P, self.shape)
            labb = torch.where(labb < 0, torch.full_like(labb, nb), labb).to(torch.int16)
        if explicit or not self.use_cache:   # LEADLINE: no blind-grid cache on CPU (about 3 GB)
            return (O, lab, U, labb)
        self.cache[k] = (O, lab, U, labb)
        return self.cache[k]

    def _floor(self, lp):
        lp = np.asarray(lp, np.float32)
        return np.maximum(lp, self.lfloor) if self.lfloor is not None else lp

    def coarse(self, logp_div, y, topk=300, hint=None, logp_ber=None):
        """logp_div (L, C) for bins at heights y (um above the tip, any order). Returns candidate list
        [(score, direction index, tip (3,), u (3,))], best first.
        hint (optional, a lab's plan): {'u': planned direction tip->top, 'tol_deg': cone half-angle,
        'tip': planned tip (CCF um), 'radius_um': search radius}; lines outside are not considered."""
        y = np.asarray(y, float)
        hu = hp = None
        if hint:
            if hint.get('u') is not None:
                hu = np.asarray(hint['u'], float)
                hu = hu / np.linalg.norm(hu)
                cos_tol = math.cos(math.radians(hint.get('tol_deg', 15.0)))
            if hint.get('tip') is not None:
                tip_np = np.asarray(hint['tip'], np.float32)
                hm = torch.tensor(np.isfinite(tip_np).astype(np.float32), device=self.dev)   # LEADLINE
                hp = torch.tensor(np.nan_to_num(tip_np), device=self.dev)
                r2 = float(hint.get('radius_um', 1500.0)) ** 2
        order = np.argsort(y)
        y0 = y[order[0]]
        kb = np.round((y[order] - y0) / self.tstep).astype(int)
        K = int(kb.max()) + 1
        lp = self._floor(logp_div)[order]
        W = np.zeros((K, self.C + 1), np.float32)          # per offset: score of each label (+ unknown = mean)
        for j, k in enumerate(kb):
            W[k, :self.C] += lp[j]
            W[k, self.C] += lp[j].mean()
        W = torch.tensor(W, device=self.dev)
        Wb = None
        if self.coarse_beryl > 0 and logp_ber is not None:
            lpb = self._floor(logp_ber)[order]
            nb = lpb.shape[1]
            Wb = np.zeros((K, nb + 1), np.float32)
            for j, k in enumerate(kb):
                Wb[k, :nb] += self.coarse_beryl * lpb[j]
                Wb[k, nb] += self.coarse_beryl * lpb[j].mean()
            Wb = torch.tensor(Wb, device=self.dev)
        rows = [k for k in range(K) if W[k].abs().sum() > 0]
        vals, refs = [], []
        if hu is not None:
            dlist = cone_directions(hu, hint.get('tol_deg', 15.0), hint.get('step_deg', 2.5))
            fams = {}
        else:
            dlist = list(range(len(self.dirs)))
        for d, dk in enumerate(dlist):
            if hu is not None:
                O, lab, U, labb = self.family(dk)
                fams[d] = (O, U)          # only what the candidates need; the labels are dropped after scoring
            else:
                O, lab, U, labb = self.family(dk)
            T = lab.shape[1]
            if T < K:
                continue
            S = T - K + 1
            lab = lab.long()
            sc = torch.zeros((lab.shape[0], S), device=self.dev)
            for k in rows:
                sc += W[k][lab[:, k:k + S]]
            if Wb is not None and labb is not None:
                labb = labb.long()
                for k in rows:
                    sc += Wb[k][labb[:, k:k + S]]
            if self.prior is not None:
                # soft plan: likelihood / temp + log prior (the tip term is added below, where d2 is known)
                pr = self.prior
                sc = sc / pr['temp']
                if pr['u'] is not None:
                    ud = U.detach().cpu().numpy()
                    ang = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(ud, pr['u']))))))
                    sc = sc - 0.5 * (ang / pr['sig_deg']) ** 2
            if hp is not None:
                # tip of (line n, start s) = O[n] + (t[s] - y0) U; keep tips within the radius of the plan
                # LEADLINE: distances over the known plan coordinates only (hm = 1 known, 0 unknown)
                Dv = (O - hp) * hm
                Um = U * hm
                a = (Dv * Um).sum(1, keepdim=True)
                ts = (self.t[:S] - float(y0))[None, :]
                d2 = (Dv * Dv).sum(1, keepdim=True) + 2 * ts * a + ts * ts * (Um * Um).sum()
                if self.prior is not None and self.prior['tip'] is not None:
                    sc = sc - 0.5 * d2 / self.prior['sig_tip'] ** 2
                sc = torch.where(d2 <= r2, sc, torch.full_like(sc, -1e30))
            v, i = torch.topk(sc.reshape(-1), min(topk, sc.numel()))
            keep = v > -1e29
            v, i = v[keep], i[keep]
            if not len(v):
                continue
            vals.append(v)
            refs.append(torch.stack([torch.full_like(i, d), i // S, i % S], 1))
        if not vals:
            return []
        vals = torch.cat(vals)
        refs = torch.cat(refs)
        v, i = torch.topk(vals, min(topk, len(vals)))
        out = []
        for val, (d, n, s) in zip(v.tolist(), refs[i].tolist()):
            if hu is not None:
                O, U = fams[d]
            else:
                O, _, U, _ = self.family(dlist[d])
            tip = O[n] + (self.t[s] - y0) * U
            out.append((val, d, tip.cpu().numpy(), U.cpu().numpy()))
        return out

    def score_lines(self, logp_div, logp_ber, y, tips, us, stretch, lam=None):
        """Exact scores of explicit lines: tips (M, 3), us (M, 3), stretch (M,)."""
        lam = self.lam if lam is None else lam
        logp_div, logp_ber = self._floor(logp_div), self._floor(logp_ber)
        y = torch.tensor(np.asarray(y, np.float32), device=self.dev)
        T = torch.tensor(np.asarray(tips, np.float32), device=self.dev)
        U = torch.tensor(np.asarray(us, np.float32), device=self.dev)
        S = torch.tensor(np.asarray(stretch, np.float32), device=self.dev)
        P = T[:, None, :] + (S[:, None, None] * y[None, :, None]) * U[:, None, :]   # (M, L, 3)
        d = lookup(self.div, P, self.shape)
        b = lookup(self.ber, P, self.shape)
        ld = torch.tensor(np.asarray(logp_div, np.float32), device=self.dev)
        lb = torch.tensor(np.asarray(logp_ber, np.float32), device=self.dev)
        Lidx = torch.arange(len(y), device=self.dev)[None].expand_as(d)
        sd = torch.where(d >= 0, ld[Lidx, d.clamp_min(0)], ld.mean(1)[Lidx])
        sb = torch.where(b >= 0, lb[Lidx, b.clamp_min(0)], lb.mean(1)[Lidx])
        tot = (sd + lam * sb).sum(1)
        if self.prior is not None:
            tot = tot / self.prior['temp'] + self._prior_terms(T, U)
        return tot

    def refine(self, logp_div, logp_ber, y, cands, rounds=3):
        tips = np.array([c[2] for c in cands])
        us = np.array([c[3] for c in cands])
        st = np.ones(len(cands))
        sc = self.score_lines(logp_div, logp_ber, y, tips, us, st).cpu().numpy()
        best = (tips, us, st, sc)
        step_t, step_a = 80.0, 2.5
        for _ in range(rounds):
            tips, us, st, sc = best
            top = np.argsort(-sc)[:40]
            T2, U2, S2 = [], [], []
            for i in top:
                for dt in [np.zeros(3)] + [s * step_t * e for e in np.eye(3) for s in (-1, 1)]:
                    for du in [np.zeros(3)] + [s * math.radians(step_a) * e for e in np.eye(3) for s in (-1, 1)]:
                        u = us[i] + du
                        u /= np.linalg.norm(u)
                        for s in (0.94, 1.0, 1.06):
                            T2.append(tips[i] + dt)
                            U2.append(u)
                            S2.append(s)
            T2, U2, S2 = np.array(T2), np.array(U2), np.array(S2)
            sc2 = self.score_lines(logp_div, logp_ber, y, T2, U2, S2).cpu().numpy()
            allT = np.concatenate([tips, T2])
            allU = np.concatenate([us, U2])
            allS = np.concatenate([st, S2])
            allC = np.concatenate([sc, sc2])
            keep = np.argsort(-allC)[:200]
            best = (allT[keep], allU[keep], allS[keep], allC[keep])
            step_t /= 2
            step_a /= 2
        return best


def truth_line(ccf, y):
    """Least-squares line through a shank's histology positions: tip (height 0), unit direction (tip -> top),
    stretch (um of track per um of shank). None if too few labelled bins."""
    P = np.asarray(ccf, float)
    y = np.asarray(y, float)
    ok = np.isfinite(P).all(1)
    if ok.sum() < 6:
        return None
    P, y = P[ok], y[ok]
    yc = y - y.mean()
    if np.ptp(y) < 200:
        return None
    # P = c + y * v (v = stretch * u)
    v = (yc[:, None] * (P - P.mean(0))).sum(0) / (yc ** 2).sum()
    s = np.linalg.norm(v)
    if not np.isfinite(s) or not 0.5 <= s <= 2.0:
        return None   # coordinates that do not follow the shank (constant, or far too spread) give no track
    u = v / s
    tip = P.mean(0) - y.mean() * v
    return tip, u, s


def mirror(p):
    q = np.array(p, float).copy()
    q[..., 2] = 2 * MID_LR - q[..., 2]
    return q


def line_errors(tip_p, u_p, s_p, truth, y):
    """Tip distance, angle and mean bin distance between a predicted line and the truth, mirror-aware."""
    tip_t, u_t, s_t = truth
    y = np.asarray(y, float)
    Pt = tip_t + s_t * y[:, None] * u_t
    best = None
    for m in (False, True):
        tp = mirror(tip_p) if m else tip_p
        up = u_p * np.array([1, 1, -1]) if m else u_p
        Pp = tp + s_p * y[:, None] * up
        e = {'tip_um': float(np.linalg.norm(tp - tip_t)),
             'angle_deg': float(np.degrees(np.arccos(np.clip(np.dot(up, u_t), -1, 1)))),
             'mean_bin_um': float(np.linalg.norm(Pp - Pt, axis=1).mean()), 'mirrored': m}
        if best is None or e['mean_bin_um'] < best['mean_bin_um']:
            best = e
    return best


def angles_of(u):
    """(angle from vertical, azimuth) in degrees of a direction (tip -> top)."""
    t = math.degrees(math.acos(min(1.0, max(-1.0, -u[1]))))
    p = math.degrees(math.atan2(u[2], u[0])) % 360
    return t, p
