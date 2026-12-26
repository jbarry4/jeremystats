# -*- coding: utf-8 -*-
"""Train and score the Sexton Global v1 region network (VACC GPU).

    python -m sg.train --tag g1 --splits fold0,fold1,fold2,fold3,fold4 --seeds 0,1,2
    python -m sg.train --tag g1 --splits holdout_ibl,holdout_allen,holdout_ucl,holdout_pfcmap
    python -m sg.train --tag g1 --splits final --seeds 0,1,2,3,4      # every development mouse
    python -m sg.train --tag g1 --splits iblabs                         # each IBL lab out in turn (lab_<name>)
    python -m sg.train --tag g1 --splits source_allen_vbn,source_shield # one dataset out

Shanks are loaded once per call; every (split, seed) trains its own network.
Training views: random crops of the shank (p = --crop, 0.6 mm to the whole shank) so short probes are seen;
whole-band dropout (AP with p = --apdrop, LF with p = --lfdrop) so a source without a band is not a surprise;
a per-shank gain shift on log powers; MixStyle (v5: each shank's per-feature mean and spread swapped with
another shank's, p = --mix), which made v5 read the shape of the profile rather than a lab's gain.
Targets are one-hot atlas labels smoothed along the shank by the source's label error (constitution 3.1), in the
chosen label frame (--frame physio: v3's pre-registered per-source shifts, as v5). --omit keeps sources out of
training while still scoring them (v5's best recipe left Steinmetz out). Test mice are never loaded into a split.
Outputs under <store>/runs/<tag>/<split>_s<seed>/: metrics.json, preds.npz (per-bin log posteriors), model.pt.
"""
import argparse
import json
import os
import time

import numpy as np
import torch
import torch.nn.functional as Fn

from . import cfg, dataset as D, onto, spanmask
from .featset import FNAMES, G_AP, G_LF, G_LMLF, G_LMU, LM_GROUPS, N_LF
from .model import Net

HEADS = {'div': len(onto.DIV_NAMES), 'cosmos': None, 'beryl': None, 'layer': len(onto.LAYERS)}
THIN_PITCH = (50.0, 75.0, 100.0)      # um between contacts, for --thin (review round 3)
RARE_DIVS = ['OLF', 'HY', 'PAL', 'CTXsp', 'P', 'MY', 'CB']   # fewer than 150 mice in the 12-25 census
ALL_SOURCES = ['ibl', 'allen_vc', 'allen_vbn', 'openscope', 'shield', 'steinmetz', 'pfcmap']
LOGP_COLS = [i for i, n in enumerate(FNAMES) if n.startswith('lf_') and ('_b' in n or 'total' in n)] + \
            [FNAMES.index('ap_noise'), FNAMES.index('ap_amp90')]


def smooth_targets(lab, n_cls, sigma_bins):
    """(L, C) soft targets: one-hot labels blurred along the shank; unlabeled bins (-1) carry no weight."""
    L = len(lab)
    T = np.zeros((L, n_cls), np.float32)
    ok = lab >= 0
    T[np.flatnonzero(ok), lab[ok]] = 1.0
    if sigma_bins <= 0.05:
        w = ok.astype(np.float32)
        return T, w
    r = int(np.ceil(3 * sigma_bins))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma_bins) ** 2).astype(np.float32)
    S = np.zeros_like(T)
    W = np.zeros(L, np.float32)
    okf = ok.astype(np.float32)
    for j, kv in zip(range(-r, r + 1), k):
        a, b = max(0, -j), min(L, L - j)
        S[a:b] += kv * T[a + j:b + j]
        W[a:b] += kv * okf[a + j:b + j]
    S = S / np.maximum(W[:, None], 1e-6)
    w = (ok | (W > 0.5 * k.sum())).astype(np.float32)
    return S, w


class Batcher:
    def __init__(self, shanks, med, iqr, args, rng):
        self.s = shanks
        self.med, self.iqr = med, iqr
        self.a = args
        self.rng = rng
        fam = np.array([s.family for s in shanks])
        # balance families by the square root of their size
        cnt = {f: (fam == f).sum() for f in set(fam)}
        w = np.array([1.0 / np.sqrt(cnt[f]) for f in fam])
        if getattr(args, 'rare_boost', 0.0) > 0:
            # shanks that pass through sparsely recorded divisions are drawn more often (loop target, 12-25)
            rare = np.array([onto.DIV_NAMES.index(n) for n in RARE_DIVS])
            frac = np.array([np.isin(s.div, rare).mean() if len(s.div) else 0.0 for s in shanks])
            w = w * (1.0 + args.rare_boost * np.sqrt(frac))
        self.p = w / w.sum()
        self.Z = [D.normed(s.F, med, iqr) for s in shanks]
        self.R = spanmask.rules(FNAMES)
        self.pcols = np.array([c for c in LOGP_COLS if FNAMES[c].startswith('lf_')])
        self.acols = np.array([c for c in LOGP_COLS if FNAMES[c].startswith('ap_')])
        self.T = {}
        for h in ('div', 'cosmos', 'beryl', 'layer'):
            n = HEADS[h]
            self.T[h] = [smooth_targets(getattr(s, h), n, 0.5 * s.error_um / cfg.BIN_UM) for s in shanks]

    def get(self, B):
        a, rng = self.a, self.rng
        idx = rng.choice(len(self.s), size=B, p=self.p)
        views = []
        for i in idx:
            Z, M = self.Z[i]
            L = len(Z)
            lo, hi = 0, L
            if rng.random() < a.crop and L > 16:
                n = int(rng.integers(15, L + 1))
                lo = int(rng.integers(0, L - n + 1))
                hi = lo + n
            Z = Z[lo:hi].copy()
            M = M[lo:hi].copy()
            # review round 3: a short or sparse probe cannot compute the features that need neighbors it lacks
            pres = None
            if rng.random() < getattr(a, 'thin', 0.0):
                pitch = float(rng.choice(THIN_PITCH))
                pres = spanmask.pitch_pattern(self.s[i].y[lo:hi], pitch, offset=float(rng.uniform(0, pitch)))
            if pres is not None or (hi - lo < L and rng.random() < getattr(a, 'edgemask', 0.0)):
                MM = spanmask.missing(FNAMES, self.s[i].y[lo:hi],
                                      pres if pres is not None else np.ones(hi - lo, bool), self.R)
                Z[MM] = 0.0
                M[MM] = 0.0
            if rng.random() < a.gain:
                # a gain change g shifts log10 power by 2 log10 g and log10 amplitude by log10 g
                lg = rng.normal(0, 0.15)
                Z[:, self.pcols] += (2 * lg / self.iqr[self.pcols]) * M[:, self.pcols]
                Z[:, self.acols] += (lg / self.iqr[self.acols]) * M[:, self.acols]
            if rng.random() < a.apdrop:
                Z[:, G_AP] = 0.0
                M[:, G_AP] = 0.0
            if rng.random() < getattr(a, 'udrop', 0.0):
                # v2: train for recordings that come without a spike sort as well
                Z[:, G_LMU] = 0.0
                M[:, G_LMU] = 0.0
            if rng.random() < a.lfdrop and (M[:, G_AP].any() or M[:, G_LMU].any()):
                Z[:, G_LF] = 0.0
                M[:, G_LF] = 0.0
                Z[:, G_LMLF] = 0.0
                M[:, G_LMLF] = 0.0
            tg = {h: (self.T[h][i][0][lo:hi], self.T[h][i][1][lo:hi]) for h in self.T}
            views.append((Z, M, tg))
        Lm = max(len(v[0]) for v in views)
        nf = views[0][0].shape[1]
        X = np.zeros((B, 2 * nf, Lm), np.float32)
        V = np.zeros((B, 1, Lm), np.float32)
        TG = {h: np.zeros((B, HEADS[h], Lm), np.float32) for h in self.T}
        W = {h: np.zeros((B, Lm), np.float32) for h in self.T}
        for b, (Z, M, tg) in enumerate(views):
            n = len(Z)
            X[b, :nf, :n] = Z.T
            X[b, nf:, :n] = M.T
            V[b, 0, :n] = 1.0
            for h, (t, w) in tg.items():
                TG[h][b, :, :n] = t.T
                W[h][b, :n] = w
        return X, V, TG, W


def mixstyle(X, V, nf, p, alpha=0.1, min_bins=3):
    """MixStyle (v5 train5.mixstyle, per feature over the shank's present bins). Each shank's per-feature mean and
    spread are mixed with a random partner's (Beta(alpha, alpha) weights) with probability p. A feature is mixed
    only where both shanks have it on at least min_bins bins; absent features stay absent."""
    if p <= 0:
        return X
    B = X.shape[0]
    v = X[:, :nf]
    m = X[:, nf:] * V
    n = m.sum(2, keepdim=True)
    mu = (v * m).sum(2, keepdim=True) / n.clamp_min(1.0)
    sd = (((v - mu) ** 2 * m).sum(2, keepdim=True) / n.clamp_min(1.0) + 1e-4).sqrt()
    perm = torch.randperm(B, device=X.device)
    lam = torch.distributions.Beta(alpha, alpha).sample((B, 1, 1)).to(X.device)
    mu2 = lam * mu + (1 - lam) * mu[perm]
    sd2 = lam * sd + (1 - lam) * sd[perm]
    ok = (n >= min_bins) & (n[perm] >= min_bins) & (torch.rand(B, 1, 1, device=X.device) < p)
    out = torch.where(ok, (v - mu) / sd * sd2 + mu2, v) * m
    X = X.clone()
    X[:, :nf] = out
    return X


def predict(net, shanks, med, iqr, dev):
    net.eval()
    out = []
    with torch.no_grad():
        for s in shanks:
            Z, M = D.normed(s.F, med, iqr)
            X = torch.from_numpy(np.concatenate([Z.T, M.T], 0)[None]).to(dev)
            V = torch.ones((1, 1, len(Z)), device=dev)
            o = net(X, V)
            out.append({h: Fn.log_softmax(o[h][0].float(), 0).T.cpu().numpy() for h in o})
    net.train()
    return out


def tol_hits(pred, lab, k):
    """Bin counts as right if the prediction equals the label of any labelled bin within +-k bins."""
    L = len(lab)
    hit = np.zeros(L, bool)
    for j in range(-k, k + 1):
        a, b = max(0, -j), min(L, L - j)
        hit[a:b] |= (pred[a:b] == lab[a + j:b + j]) & (lab[a + j:b + j] >= 0)
    return hit


def labels_of(s, published=False):
    """Per-head label arrays of a shank in its training frame, or as published."""
    if not published or not s.frame_um:
        return {h: getattr(s, h) for h in ('div', 'cosmos', 'beryl', 'layer')}
    d, b, c, l = onto.levels(s.atlas_pub)
    bidx = {int(v): i for i, v in enumerate(onto.beryl_classes())}
    cidx = {int(v): i for i, v in enumerate(onto.cosmos_classes())}
    return {'div': d, 'beryl': np.array([bidx.get(int(v), -1) for v in b]),
            'cosmos': np.array([cidx.get(int(v), -1) for v in c]), 'layer': l}


def score(shanks, preds, published=False):
    res = {}
    labs = [labels_of(s, published) for s in shanks]
    for h in ('div', 'cosmos', 'beryl', 'layer'):
        rows = {'exact': [], 'k1': [], 'k2': []}
        per_cls = {}
        fam_rows = {}
        src_rows = {}
        for s, p, lb in zip(shanks, preds, labs):
            lab = lb[h]
            ok = lab >= 0
            if not ok.any():
                continue
            pr = p[h].argmax(1)
            ex = (pr == lab)[ok]
            k1 = tol_hits(pr, lab, 1)[ok]
            k2 = tol_hits(pr, lab, 2)[ok]
            rows['exact'].append(ex)
            rows['k1'].append(k1)
            rows['k2'].append(k2)
            fam_rows.setdefault(s.family, {'exact': [], 'k1': []})
            fam_rows[s.family]['exact'].append(ex)
            fam_rows[s.family]['k1'].append(k1)
            src_rows.setdefault(s.source, []).append(ex)
            for c in np.unique(lab[ok]):
                per_cls.setdefault(int(c), []).append((pr[ok][lab[ok] == c] == c))
        if not rows['exact']:
            continue
        r = {k: float(np.concatenate(v).mean()) for k, v in rows.items()}
        rec = [np.concatenate(v).mean() for v in per_cls.values() if sum(len(x) for x in v) >= 20]
        r['balanced'] = float(np.mean(rec)) if rec else None
        r['n_bins'] = int(sum(len(x) for x in rows['exact']))
        r['n_shanks'] = len(rows['exact'])
        r['by_family'] = {f: {k: float(np.concatenate(v[k]).mean()) for k in v} for f, v in fam_rows.items()}
        r['by_source'] = {f: float(np.concatenate(v).mean()) for f, v in src_rows.items()}
        res[h] = r
    return res


def parse(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', required=True)
    ap.add_argument('--sources', default=','.join(ALL_SOURCES))
    ap.add_argument('--splits', default='fold0')
    ap.add_argument('--seeds', default='0')
    ap.add_argument('--frame', default='physio', choices=['published', 'physio'])
    ap.add_argument('--omit', default='', help='sources kept out of training (still scored)')
    ap.add_argument('--steps', type=int, default=4000)
    ap.add_argument('--bsz', type=int, default=48)
    ap.add_argument('--lr', type=float, default=1e-3)
    ap.add_argument('--wd', type=float, default=0.02)
    ap.add_argument('--width', type=int, default=192)
    ap.add_argument('--drop', type=float, default=0.1)
    ap.add_argument('--crop', type=float, default=0.5)
    ap.add_argument('--apdrop', type=float, default=0.25)
    ap.add_argument('--lfdrop', type=float, default=0.10)
    ap.add_argument('--gain', type=float, default=0.5)
    ap.add_argument('--mix', type=float, default=0.0, help='MixStyle probability (v5 used 1.0)')
    ap.add_argument('--mixalpha', type=float, default=0.1)
    ap.add_argument('--wbe', type=float, default=1.0, help='weight of the Beryl head')
    ap.add_argument('--save_model', type=int, default=1)
    ap.add_argument('--rare_boost', type=float, default=0.0, help='draw shanks through sparse divisions more '
                    'often: weight x (1 + boost x sqrt(share of their bins in those divisions))')
    ap.add_argument('--cls_weight', type=float, default=0.0, help='division and Beryl loss weight per class = '
                    '(training share) ^ -cls_weight (0 = off, 0.5 = inverse square root)')
    ap.add_argument('--lm', default='all', choices=sorted(LM_GROUPS),
                    help='v2 landmark groups kept: all, lf (LF landmarks only), units (sort landmarks only), none')
    ap.add_argument('--udrop', type=float, default=0.25, help='share of training views without unit landmarks')
    ap.add_argument('--edgemask', type=float, default=0.0, help='share of cropped views whose features that need '
                    'neighbors outside the crop are set missing, as a short probe gives them (sg.spanmask)')
    ap.add_argument('--thin', type=float, default=0.0, help='share of views thinned to one contact every 50, 75 or '
                    '100 um: bins without a contact are missing whole (sg.spanmask)')
    ap.add_argument('--drop_feats', default='', help='feature-name prefixes set to missing for every shank '
                    '(ablation), e.g. lf_raw_,lf_corr_')
    return ap.parse_args(argv)


def train_one(a, tr, va, seed, out, dev, test_hash):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    os.makedirs(out, exist_ok=True)
    med, iqr = D.norm_stats(tr)
    nf = len(FNAMES)
    net = Net(2 * nf, HEADS, d=a.width, drop=a.drop).to(dev)
    opt = torch.optim.AdamW(net.parameters(), lr=a.lr, weight_decay=a.wd)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=a.lr, total_steps=a.steps, pct_start=0.08)
    bat = Batcher(tr, med, iqr, a, rng)
    hw = {'div': 1.0, 'cosmos': 0.5, 'beryl': a.wbe, 'layer': 0.5}
    cw = {}
    if a.cls_weight > 0:
        # per-class loss weights (training share ^ -cls_weight), scaled to average 1 over the training bins
        for h in ('div', 'beryl'):
            n = np.ones(HEADS[h])
            for s in tr:
                lab = getattr(s, h)
                n += np.bincount(lab[lab >= 0], minlength=HEADS[h])[:HEADS[h]]
            share = n / n.sum()
            wt = share ** (-a.cls_weight)
            wt = wt / (wt * share).sum()
            cw[h] = torch.tensor(np.minimum(wt, 20.0), dtype=torch.float32, device=dev)[None, :, None]
    t0 = time.time()
    for step in range(a.steps):
        X, V, TG, W = bat.get(a.bsz)
        X = torch.from_numpy(X).to(dev)
        V = torch.from_numpy(V).to(dev)
        X = mixstyle(X, V, nf, a.mix, a.mixalpha)
        with torch.autocast(device_type='cuda', dtype=torch.bfloat16, enabled=dev == 'cuda'):
            o = net(X, V)
        loss = 0.0
        for h, w_h in hw.items():
            lp = Fn.log_softmax(o[h].float(), 1)
            t = torch.from_numpy(TG[h]).to(dev)
            w = torch.from_numpy(W[h]).to(dev)
            if h in cw:
                ce = -(t * cw[h] * lp).sum(1)
                ww = w * (t * cw[h]).sum(1)
                loss = loss + w_h * (ce * w).sum() / ww.sum().clamp_min(1.0)
            else:
                ce = -(t * lp).sum(1)
                loss = loss + w_h * (ce * w).sum() / w.sum().clamp_min(1.0)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        opt.step()
        sched.step()
        if step % 1000 == 0 or step == a.steps - 1:
            print('  step', step, 'loss %.4f' % loss.item(), '%.0fs' % (time.time() - t0), flush=True)
    if a.save_model:
        torch.save({'state': net.state_dict(), 'med': med, 'iqr': iqr, 'fnames': FNAMES, 'heads': HEADS,
                    'args': vars(a), 'seed': seed, 'beryl_classes': onto.beryl_classes(),
                    'cosmos_classes': onto.cosmos_classes()}, os.path.join(out, 'model.pt'))
    res = {'args': vars(a), 'seed': seed, 'n_train': len(tr), 'n_valid': len(va), 'test_hash': test_hash,
           'seconds': round(time.time() - t0)}
    if va:
        pr = predict(net, va, med, iqr, dev)
        res['scores'] = score(va, pr)
        if any(s.frame_um for s in va):
            res['scores_published'] = score(va, pr, published=True)
        np.savez_compressed(os.path.join(out, 'preds.npz'), keys=np.array([s.key for s in va]),
                            **{'%s_%d' % (h, i): p[h].astype(np.float16) for i, p in enumerate(pr) for h in p})
        sc = res['scores']
        print('  ', {h: (round(sc[h]['exact'], 3), round(sc[h]['k1'], 3)) for h in sc}, flush=True)
    cfg.atomic_json(os.path.join(out, 'metrics.json'), res)
    return res


def main(argv=None):
    a = parse(argv)
    HEADS['cosmos'] = len(onto.cosmos_classes())
    HEADS['beryl'] = len(onto.beryl_classes())
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    srcs = [s for s in a.sources.split(',') if os.path.isdir(os.path.join(cfg.FEATS, s))]
    omit = {s for s in a.omit.split(',') if s}
    test = D.testset()
    shanks = D.load_all(srcs, frame=a.frame)
    have = {g: sum(int(np.isfinite(s.F[:, sl]).any()) for s in shanks) for g, sl in (('lm_lf', G_LMLF), ('lm_u', G_LMU))}
    print('shanks with landmarks:', have, 'of', len(shanks), '; kept group:', a.lm, flush=True)
    drop = [x for x in a.drop_feats.split(',') if x] + list(LM_GROUPS[a.lm])
    if drop:
        pre = tuple(drop)
        cols = [i for i, n in enumerate(FNAMES) if n.startswith(pre)]
        for s in shanks:
            s.F[:, cols] = np.nan
        print('features set to missing:', len(cols), [FNAMES[i] for i in cols][:6], flush=True)
    tset = set(test['mice'])
    leak = [s.key for s in shanks if s.mouse in tset and not D.is_test(s.mouse)]
    assert not leak, 'test-set rule and test-set list disagree: %s' % leak[:3]
    print('sources', srcs, 'shanks', len(shanks), 'test hash', test['hash'], 'frame', a.frame, 'omit', sorted(omit),
          flush=True)
    splits = a.splits.split(',')
    if 'iblabs' in splits:   # every IBL lab out in turn (labs with at least 5 development shanks)
        from collections import Counter
        n = Counter(D.lab_of(s) for s in shanks if s.source == 'ibl' and not D.is_test(s.mouse))
        labs = ['lab_' + l.split('/', 1)[1] for l, c in sorted(n.items()) if c >= 5]
        i = splits.index('iblabs')
        splits = splits[:i] + labs + splits[i + 1:]
        print('IBL labs held out in turn:', labs, flush=True)
    for split in splits:
        if split == 'final':
            tr, va = [s for s in shanks if not D.is_test(s.mouse)], []
        elif split.startswith('lab_'):
            tr, va = D.split(shanks, holdout_lab='ibl/' + split[len('lab_'):])
        elif split.startswith('source_'):
            tr, va = D.split(shanks, holdout_source=split[len('source_'):])
        elif split.startswith('holdout_'):
            tr, va = D.split(shanks, holdout_family=split[len('holdout_'):])
        else:
            tr, va = D.split(shanks, fold=int(split.replace('fold', '')))
        tr = [s for s in tr if s.source not in omit]
        assert not any(D.is_test(s.mouse) for s in tr + va), 'test mouse in a development split'
        for seed in [int(x) for x in a.seeds.split(',')]:
            out = os.path.join(cfg.RUNS, a.tag, '%s_s%d' % (split, seed))
            if os.path.exists(os.path.join(out, 'metrics.json')):
                print(split, seed, 'done before', flush=True)
                continue
            print(split, 'seed', seed, 'train', len(tr), 'valid', len(va), flush=True)
            train_one(a, tr, va, seed, out, dev, test['hash'])


if __name__ == '__main__':
    main()
