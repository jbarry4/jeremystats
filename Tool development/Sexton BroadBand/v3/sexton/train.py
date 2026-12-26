# -*- coding: utf-8 -*-
"""Train and evaluate Sexton-T (SEXTON_V3_PLAN.md section 8), safely resumable.

    python sexton/train.py --run <name> [--fold 0] [--size S|M|L] [--steps 20000] [--batch 48]
                           [--pretrain] [--init <run>/best.pt] [--sources a,b] [--no-feat] [--lr 5e-4]

Development folds are by mouse (data.mouse_fold); the test mice are never loaded. Every --ckpt-min
minutes the model, optimizer, scheduler, step and random states are saved atomically to
<root>/runs/<name>/last.pt (and best.pt on a better dev score); a rerun with the same --run resumes.
SIGTERM / SIGUSR1 (SLURM before the time limit or a preemption) save a checkpoint and exit cleanly.
Metrics are written to runs/<name>/log.csv and dev_<step>.json (local files only).
"""
import argparse
import json
import os
import random
import signal
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import numpy as np  # noqa: E402
import torch  # noqa: E402

from sexton import cfg, data as D, decode as DEC  # noqa: E402
from sexton.model import N_T, SextonT, losses, n_params  # noqa: E402

SIZES = {'S': dict(d=192, layers=8, heads=6), 'M': dict(d=384, layers=12, heads=8),
         'L': dict(d=768, layers=16, heads=12),
         # about 270M parameters: the constitution's working ceiling (7.5: about 300M while scores keep rising)
         'XL': dict(d=1024, layers=16, heads=16)}
STOP = {'flag': False}


def _stop(signum, frame):
    STOP['flag'] = True


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


class Sampler(torch.utils.data.IterableDataset):
    """Endless training samples: a source with probability ~ sqrt(its units), then a unit, then a window."""

    def __init__(self, units, norm, n_feat, seed, pretrain=False, no_raw=False, shift_um=None, cand=False,
                 layer_tiers=None, labs=None, dv_guess=(), no_layer_sources=(), view_opts=None, src_ids=None):
        self.units, self.norm, self.n_feat, self.seed, self.pretrain = units, norm, n_feat, seed, pretrain
        self.view_opts = dict(view_opts or {})
        self.src_ids = dict(src_ids or {})
        self.no_raw = no_raw
        self.shift_um = shift_um
        self.cand = cand
        self.layer_tiers = layer_tiers
        self.labs = labs
        self.dv_guess = tuple(dv_guess)
        self.no_layer_sources = tuple(no_layer_sources or ())

    def __iter__(self):
        D.ANCHOR_DV_GUESS = self.dv_guess  # set here: DataLoader workers re-import the module
        D.VIEW_OPTS.update(self.view_opts)
        D.SRC_IDS.clear()
        D.SRC_IDS.update(self.src_ids)
        wi = torch.utils.data.get_worker_info()
        rng = np.random.default_rng(self.seed + (wi.id if wi else 0) * 7919 + int(time.time()) % 100000)
        by = {}
        for i, u in enumerate(self.units):
            by.setdefault(u.rec['source'], []).append(i)
        srcs = sorted(by)
        p = np.array([np.sqrt(len(by[s])) for s in srcs], float)
        p /= p.sum()
        while True:
            s = srcs[rng.choice(len(srcs), p=p)]
            u = self.units[by[s][rng.integers(len(by[s]))]]
            nw = u.lfp.shape[0] if u.lfp is not None else (u.fast.shape[0] if u.fast is not None else 0)
            if nw == 0:
                continue
            try:
                yield D.make_sample(u, int(rng.integers(nw)), rng, train=True, n_feat=self.n_feat, norm=self.norm,
                                    no_raw=self.no_raw, shift_um=self.shift_um, cand=self.cand,
                                    layer_tiers=self.layer_tiers, labs=self.labs,
                                    no_layer_sources=self.no_layer_sources)
            except Exception as e:  # noqa: BLE001
                print('sample failed', u.rec['unit'], e, flush=True)


def batches(loader, batch):
    buf = []
    for s in loader:
        buf.append(s)
        if len(buf) == batch:
            yield D.collate(buf)
            buf = []


def to_dev(b, dev):
    out = {}
    for k, v in b.items():
        t = torch.from_numpy(v)
        out[k] = t.to(dev, non_blocking=True)
    return out


@torch.no_grad()
def predict_unit(model, u, norm, n_feat, dev, n_windows=12, no_raw=False):
    """Per-row layer probabilities for a whole unit: several windows, rows covered in crops of R_MAX."""
    R = len(u.depth)
    K = model.h_layer.out_features
    P = np.zeros((R, K))
    cnt = np.zeros(R)
    nw = u.lfp.shape[0] if u.lfp is not None else u.fast.shape[0]
    wins = np.unique(np.linspace(0, nw - 1, min(n_windows, nw)).round().astype(int))
    starts = [0] if R <= D.R_MAX else list(range(0, R - D.R_MAX + 1, D.R_MAX // 2)) + [R - D.R_MAX]
    rng = np.random.default_rng(0)
    for a in sorted(set(starts)):
        for w in wins:
            s = D.make_sample(u, int(w), rng, train=False, n_feat=n_feat, norm=norm, views=False, r_max=R,
                              no_raw=no_raw)
            for k in ('lfp', 'fast', 'feat', 'fmask', 'depth', 'bad', 'soft', 'soft_w', 'layer', 'sub', 'reg'):
                s[k] = s[k][a:a + D.R_MAX]
            s['depth'] = s['depth'] - s['depth'][0]
            s['n'] = len(s['depth'])
            b = to_dev(D.collate([s]), dev)
            with torch.autocast(device_type=dev.type, dtype=torch.bfloat16, enabled=dev.type == 'cuda'):
                out = model(b)
            p = torch.softmax(out['layer'].float(), -1)[0, :s['n']].cpu().numpy()
            P[a:a + s['n']] += p
            cnt[a:a + s['n']] += 1
    return P / np.maximum(cnt, 1)[:, None]


def tol_hits(pred, true, tol):
    n = len(true)
    ok = np.zeros(n, bool)
    for d in range(-tol, tol + 1):
        ok |= pred == true[np.clip(np.arange(n) + d, 0, n - 1)]
    return ok


def _scores(pred, t, depth, pitch, C, pre=''):
    ok = t >= 0
    cell = np.isin(t, [C.CI['ca1sp'], C.CI['gcl']])
    return {pre + 'exact': float(np.mean((pred == t)[ok])), pre + 'tol1': float(np.mean(tol_hits(pred, t, 1)[ok])),
            pre + 'tol2': float(np.mean(tol_hits(pred, t, 2)[ok])),
            # cell layers: rows labelled CA1 pyramidale or granule layer, found within one contact
            pre + 'cell_tol1': float(np.mean(tol_hits(pred, t, 1)[cell])) if cell.any() else None,
            # the cell layer as a band: its predicted centre within one contact of the labelled centre
            pre + 'sp_center': DEC.band_center_hit(pred, t, depth, C.CI['ca1sp'], pitch),
            pre + 'gcl_center': DEC.band_center_hit(pred, t, depth, C.CI['gcl'], pitch)}


METRICS = ('exact', 'tol1', 'tol2', 'cell_tol1', 'sp_center', 'gcl_center')


def evaluate(model, units, norm, n_feat, dev, no_raw=False, trans=None):
    """Per-unit and pooled development metrics. With trans (decode.transitions), each unit is scored twice:
    per-row argmax, and the anatomical-order (Viterbi) path, whose metrics carry a 'v_' prefix."""
    import sys as _s
    if cfg.V1 not in _s.path:
        _s.path.insert(0, cfg.V1)
    import common as C
    model.eval()
    rec = []
    for u in units:
        if not (u.layer >= 0).any():
            continue
        P = predict_unit(model, u, norm, n_feat, dev, no_raw=no_raw)
        pred = P.argmax(1)
        t = u.layer
        ok = t >= 0
        depth = np.asarray(u.depth, float)
        pitch = float(np.median(np.diff(np.sort(depth)))) if len(depth) > 1 else DEC.GRID_UM
        like = bool((t == C.CI['ca1sp']).any() and (t == C.CI['gcl']).any())
        r = {'unit': u.rec['unit'], 'source': u.rec['source'], 'tier': u.rec['tier'], 'like_ours': like,
             'n': int(ok.sum()), 'pitch_um': pitch, 'pred': pred.tolist(), 'truth': t.tolist()}
        r.update(_scores(pred, t, depth, pitch, C))
        if trans is not None:
            vp = DEC.viterbi(P, DEC.for_spacing(trans, pitch))
            r.update(_scores(vp, t, depth, pitch, C, 'v_'))
            r['vpred'] = vp.tolist()
        rec.append(r)
    model.train()
    # frame correction (v2's convention): one depth shift per source, chosen on these units, an upper bound
    by_src = {}
    for r in rec:
        by_src.setdefault(r['source'], []).append(r)
    for s, rr in by_src.items():
        best_s, best_v = 0, -1.0
        for sh in range(-6, 7):
            v = []
            for r in rr:
                p, t = np.array(r['pred']), np.array(r['truth'])
                p2 = p[np.clip(np.arange(len(p)) + sh, 0, len(p) - 1)]
                ok = t >= 0
                if ok.any():
                    v.append(np.mean((p2 == t)[ok]))
            if v and np.mean(v) > best_v:
                best_s, best_v = sh, float(np.mean(v))
        for r in rr:
            p, t = np.array(r['pred']), np.array(r['truth'])
            p2 = p[np.clip(np.arange(len(p)) + best_s, 0, len(p) - 1)]
            ok = t >= 0
            r['fc_exact'] = float(np.mean((p2 == t)[ok]))
            r['fc_tol1'] = float(np.mean(tol_hits(p2, t, 1)[ok]))
            r['fc_shift'] = best_s
    keys = list(METRICS) + ['fc_exact', 'fc_tol1'] + (['v_' + k for k in METRICS] if trans is not None else [])
    out = {'n_units': len(rec)}
    for name, sel in (('all', lambda r: True), ('like_ours', lambda r: r['like_ours']),
                      ('tierA', lambda r: r['tier'] == 'A'), ('tierB', lambda r: r['tier'] == 'B')):
        rr = [r for r in rec if sel(r)]
        if rr:
            out[name] = {}
            for k in keys:
                v = [float(r[k]) for r in rr if r.get(k) is not None]
                out[name][k] = float(np.mean(v)) if v else None
            out[name]['units'] = len(rr)
    by = {}
    for r in rec:
        by.setdefault(r['source'], []).append(r)
    out['by_source'] = {s: {k: float(np.mean([r[k] for r in v])) for k in ('exact', 'tol2')} | {'units': len(v)}
                        for s, v in by.items()}
    return out, rec


def save_ckpt(path, state):
    tmp = path + '.tmp'
    torch.save(state, tmp)
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--fold', type=int, default=0)
    ap.add_argument('--size', default='S')
    ap.add_argument('--steps', type=int, default=20000)
    ap.add_argument('--batch', type=int, default=48)
    ap.add_argument('--lr', type=float, default=5e-4)
    ap.add_argument('--wd', type=float, default=0.05)
    ap.add_argument('--warmup', type=int, default=1000)
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--eval-every', type=int, default=2000)
    ap.add_argument('--ckpt-min', type=float, default=10.0)
    ap.add_argument('--sources', default='')
    ap.add_argument('--no-feat', action='store_true')
    ap.add_argument('--no-raw', action='store_true', help='features only: hide the LFP and fast streams')
    ap.add_argument('--pretrain', action='store_true')
    ap.add_argument('--mask-frac', type=float, default=0.5)
    ap.add_argument('--init', default='')
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--max-units', type=int, default=0)
    ap.add_argument('--units-from', default='', help='use exactly the units of an earlier run (its units.json)')
    ap.add_argument('--no-csd', action='store_true', help='round 2: no CSD input')
    ap.add_argument('--fixed-fb', action='store_true', help='round 2: filterbank kernels frozen at their band-passes')
    ap.add_argument('--w-lm', type=float, default=0.1, help='weight of the landmark side-task (0 = off)')
    ap.add_argument('--w-claim', type=float, default=0.2, help='weight of the probe-level region-claim loss (0 = off)')
    ap.add_argument('--no-extra', action='store_true', help='round 2: hide the ICA, theta-gamma and unit features')
    ap.add_argument('--drop', type=float, default=0.1)
    ap.add_argument('--drop-path', type=float, default=0.1)
    ap.add_argument('--loso', default='', help='leave sources out: develop on these (comma list, e.g. ibl,ibl_agg '
                                               'for a whole lab), train on the others')
    ap.add_argument('--dev-max', type=int, default=0, help='score at most this many development probes (probes '
                                                         'holding both CA1 pyramidale and the granule layer first)')
    ap.add_argument('--shift-um', default='', help='shift-tolerant layer loss: label SD per tier, e.g. B:75,C:100')
    ap.add_argument('--shift-max', type=int, default=8, help='largest label shift tried (rows)')
    ap.add_argument('--layer-tiers', default='', help='arm A: tiers whose labels train the layer head, e.g. A')
    ap.add_argument('--no-layer-sources', default='', help='sources whose layer labels never train the layer head '
                                                         '(their subfield and region labels still do), e.g. '
                                                         'aeryjones2021_000165')
    ap.add_argument('--anchors', default='', help="physiological anchors in the loss: full, reduced, none or ids "
                                                 "(sexton/anchors.py); the rest are held out")
    ap.add_argument('--w-anchor', type=float, default=0.2, help='weight of the anchor loss')
    ap.add_argument('--stage2-at', type=int, default=0, help='curriculum: atlas candidate tracks join the layer loss '
                                                           'at this step (before it, atlas probes train subfield/region only)')
    ap.add_argument('--stage3-at', type=int, default=0, help='curriculum: hand-label per-probe shifts start here')
    ap.add_argument('--dv-guess', default='', help='anchors whose landmarks reweight atlas candidates, e.g. A01,A04')
    ap.add_argument('--conv-labs', default='', help='hand-labelling labs with their own convention (TRACK 1b), '
                                                  'e.g. aeryjones2021_000165,shuman_000638')
    ap.add_argument('--fake-conv', default='', help='fake-error test: source:class:shift_um:widen:probe_shift_sd_um')
    ap.add_argument('--atlas-offsets', default='', help='atlas_offsets.json (tools/source_offsets.py): move each atlas '
                                                        "source's training labels by its physiological offset")
    ap.add_argument('--cand-tracks', action='store_true',
                    help='atlas probes: layer loss over candidate tracks (TRACK_ANCHORED.md 1c)')
    # round 6, exploration (EXPLORE.md): ways to stop the trunk telling labs apart, and to read more probe shapes
    ap.add_argument('--lowpass-all', action='store_true', help='every LFP window through the 400 Hz low-pass, '
                                                               'Nyquist input fixed at 500 Hz (train and scoring)')
    ap.add_argument('--pitch-aug', type=float, default=0.0, help='probability of re-sampling a sample to a new '
                                                                 'contact spacing (x0.7 to x1.5)')
    ap.add_argument('--crop-ca1', type=float, default=0.0, help='probability of a CA1-only view (cut above the '
                                                                'fissure)')
    ap.add_argument('--anchor-edge-rows', type=int, default=0, help='anchors within this many rows of a '
                                                                    'sample end are not used')
    ap.add_argument('--dann', type=float, default=0.0, help='domain-adversarial weight: a head guesses each '
                                                            'row training source through a gradient reversal')
    ap.add_argument('--extra2', action='store_true', help='the second enrichment (sexton/enrich2.py) joins the '
                                                          'summary features')
    ap.add_argument('--limited', type=float, default=0.0, help='probability of the limited-recording view: a '
                                                               'high-quality probe made to look like a 1 kHz, no '
                                                               'spike band, coarser recording')
    ap.add_argument('--lab', default='', help="our lab (12-16): 'only' trains on our curated WT alone, 'mix' adds it "
                    "to the public training; development = the held-out lab fold, leave-mice-out")
    ap.add_argument('--lab-fold', type=int, default=0)
    ap.add_argument('--lab-k', type=int, default=4)
    ap.add_argument('--lab-rep', type=int, default=1, help='mix: each lab training unit listed this many times')
    ap.add_argument('--label-sd', default='', help='soft-label spread per tier in um (the label error), e.g. A:60; '
                                                   'overrides each unit own')
    a = ap.parse_args()
    signal.signal(signal.SIGTERM, _stop)
    if hasattr(signal, 'SIGUSR1'):
        signal.signal(signal.SIGUSR1, _stop)
    torch.manual_seed(a.seed)
    np.random.seed(a.seed)
    random.seed(a.seed)
    rdir = os.path.join(cfg.ROOT, 'runs', a.run)
    os.makedirs(rdir, exist_ok=True)
    dev = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    idx = [r for r in D.build_index() if not r['test']]
    if not a.pretrain:  # our own unlabeled recordings join only the no-label pretraining (D1)
        idx = [r for r in idx if not r.get('pretrain_only')]
    if a.sources:
        keep = set(a.sources.split(','))
        idx = [r for r in idx if r['source'] in keep]
    if a.units_from:  # the same data as an earlier run, so rounds compare like with like
        keep = set(json.load(open(os.path.join(cfg.ROOT, 'runs', a.units_from, 'units.json')))['all'])
        idx = [r for r in idx if '%s/%s' % (r['source'], r['unit']) in keep]
    loso = set(x for x in a.loso.split(',') if x)
    if loso:  # a whole lab's data unseen in training: the check against learning one lab's habits
        tr_idx = [r for r in idx if r['source'] not in loso or (a.pretrain and r.get('pretrain_only'))]
        dv_idx = [r for r in idx if r['source'] in loso and not r.get('pretrain_only')]
    else:
        tr_idx = [r for r in idx if r['fold'] != a.fold or (a.pretrain and r.get('pretrain_only'))]
        dv_idx = [r for r in idx if r['fold'] == a.fold and not r.get('pretrain_only')]
    if a.lab:
        lab = D.lab_index(a.lab_k)
        if not lab:
            raise SystemExit('--lab: no curated lab recordings (lab_labels.json without units, or no frozen folds)')
        lab_tr = [r for r in lab if r['fold'] != a.lab_fold]
        lab_dv = [r for r in lab if r['fold'] == a.lab_fold]
        dev_keys = {r['mouse_key'] for r in lab_dv}
        if a.pretrain:  # no-label pretraining keeps our other sessions, but never a session of a held-out mouse
            tr_idx = [r for r in tr_idx if not (r.get('pretrain_only') and
                                               D.mouse_key(r['source'], (r.get('subject') or r['unit']).split('/')[-1])
                                               in dev_keys)]
        tr_idx = (lab_tr if a.lab == 'only' else tr_idx + lab_tr * max(1, a.lab_rep))
        dv_idx = lab_dv
        split = {'train': sorted({r['mouse'] for r in lab_tr}), 'dev': sorted({r['mouse'] for r in lab_dv}),
                 'k': a.lab_k, 'fold': a.lab_fold}
        sp = os.path.join(rdir, 'lab_split.json')
        if os.path.exists(sp):  # a resumed run must keep the mice it was holding out (12-16 review)
            old = json.load(open(sp))
            if sorted(old.get('dev') or []) != split['dev'] or sorted(old.get('train') or []) != split['train']:
                raise SystemExit('--lab: this run held out %s, the folds now give %s; refusing to resume on a new split'
                                 % (old.get('dev'), split['dev']))
        json.dump(split, open(sp, 'w'), indent=1)
        # the starting weights must not have seen a held-out mouse: walk the --init chain (12-16 review)
        anc = a.init
        seen = set()
        while anc and anc not in seen:
            seen.add(anc)
            adir = os.path.dirname(anc)
            aargs = json.load(open(os.path.join(adir, 'args.json'))) if os.path.exists(os.path.join(adir, 'args.json')) else {}
            if aargs.get('pretrain') or aargs.get('lab'):
                raise SystemExit('--lab: --init %s descends from a run that read our lab recordings (pretraining or a lab '
                                 'fold): its weights may have seen a held-out mouse' % anc)
            up_ = os.path.join(adir, 'units.json')
            if os.path.exists(up_):
                bad = [u for u in json.load(open(up_)).get('all', []) if u.split('/')[0] in ('pten_baselines', 'barry_kcnt1')]
                if bad:
                    raise SystemExit('--lab: --init %s descends from a run that listed our recordings (%s ...)' % (anc, bad[0]))
            anc = aargs.get('init') or ''
    up = os.path.join(rdir, 'units.json')
    if not os.path.exists(up):
        json.dump({'all': ['%s/%s' % (r['source'], r['unit']) for r in idx], 'fold': a.fold,
                   'train': len(tr_idx), 'dev': len(dv_idx)}, open(up, 'w'))
    if a.max_units:
        tr_idx, dv_idx = tr_idx[:a.max_units], dv_idx[:max(4, a.max_units // 5)]
    log('units: train %d, dev %d (%s); test mice excluded' % (len(tr_idx), len(dv_idx),
                                                               'held-out source ' + a.loso if a.loso else 'fold %d' % a.fold))
    D.VIEW_OPTS.update({'lowpass_all': bool(a.lowpass_all), 'pitch_aug': float(a.pitch_aug),
                        'crop_ca1': float(a.crop_ca1), 'anchor_edge_rows': int(a.anchor_edge_rows),
                        'extra2': bool(a.extra2), 'limited': float(a.limited)})
    if a.dann > 0:
        D.SRC_IDS.clear()
        D.SRC_IDS.update({s_: i for i, s_ in enumerate(sorted({r['source'] for r in tr_idx}))})
        json.dump(D.SRC_IDS, open(os.path.join(rdir, 'src_ids.json'), 'w'), indent=1)
    # our confirmed WT recordings are opened for pretraining only (EXCLUDED_MUTANTS.csv status pretrain_ok)
    _cache = {}

    def _open(r, purpose):
        k = (r['source'], r['unit'])
        if k not in _cache:
            _cache[k] = D.Unit(r, purpose='lab' if r.get('lab') else purpose)
        return _cache[k]
    tr = [_open(r, 'pretrain' if r.get('pretrain_only') else 'train') for r in tr_idx]
    dv = [_open(r, 'train') for r in dv_idx]
    if a.dev_max and len(dv) > a.dev_max:  # a fixed, label-based choice (never one that looks at a model)
        import hashlib as _h
        sys.path.insert(0, cfg.V1) if cfg.V1 not in sys.path else None
        import common as _Cd
        like = lambda u: bool((u.layer == _Cd.CI['ca1sp']).any() and (u.layer == _Cd.CI['gcl']).any())  # noqa: E731
        key = lambda u: _h.sha256(('dev|' + u.rec['unit']).encode()).hexdigest()  # noqa: E731
        dv = (sorted([u for u in dv if like(u)], key=key) + sorted([u for u in dv if not like(u)], key=key))[:a.dev_max]
        log('development probes capped at %d (like ours first)' % len(dv))
    if a.atlas_offsets:  # per-source atlas offsets measured from physiology on training mice (tools/source_offsets.py)
        sys.path.insert(0, cfg.V1) if cfg.V1 not in sys.path else None
        import common as _Co
        offs = json.load(open(a.atlas_offsets))
        moved = {}
        for u in tr:
            e = offs['sources'].get(u.rec['source'])
            if e and u.rec['tier'] in ('B', 'C') and (e.get('apply_ca1_um') or e.get('apply_dg_um')):
                m = D.shift_labels(u, float(e.get('apply_ca1_um') or 0.0), float(e.get('apply_dg_um') or 0.0), _Co)
                if m is not None:
                    moved['%s/%s' % (u.rec['source'], u.rec['unit'])] = m
        json.dump({'file': a.atlas_offsets, 'offsets': offs['sources'], 'moved_um_top_bottom': moved},
                  open(os.path.join(rdir, 'atlas_offsets_applied.json'), 'w'), indent=1)
        log('atlas offsets: training labels of %d atlas probes moved' % len(moved))
    if a.fake_conv:  # TRACK 5a, hand-label style: a known convention change and per-probe shifts in one lab
        fsrc, fcls, fsh, fwid, fsd = a.fake_conv.split(':')
        frng = np.random.default_rng(5)
        sys.path.insert(0, cfg.V1) if cfg.V1 not in sys.path else None
        import common as _C
        injected = {}
        for u in tr:
            if u.rec['source'] == fsrc and u.rec['tier'] == 'A':
                injected[u.rec['unit']] = D.fake_convention(u, fcls, float(fsh), float(fwid), float(fsd), frng, _C)
        json.dump({'source': fsrc, 'class': fcls, 'shift_um': float(fsh), 'widen': float(fwid),
                   'probe_shift_sd_um': float(fsd), 'probe_shift_rows': injected},
                  open(os.path.join(rdir, 'fake_convention.json'), 'w'))
        log('fake convention injected into %d %s training units' % (len(injected), fsrc))
    if a.label_sd:  # round 6: a wider (or narrower) soft target per tier, training units only
        sd_tier = {k: float(v) for k, v in (x.split(':') for x in a.label_sd.split(',') if x)}
        nset = 0
        for u in tr:
            if u.rec['tier'] in sd_tier:  # soft_layer_targets spreads by half the label error
                u.soft, u.soft_w = D.soft_layer_targets(u.layer, u.depth, 2.0 * sd_tier[u.rec['tier']])
                nset += 1
        log('label spread set on %d training units: %s' % (nset, sd_tier))
    # layer order down a probe, from training labels only (sexton/decode.py), for the Viterbi scores
    trans = DEC.transitions(tr, D.N_LAYER)
    np.save(os.path.join(rdir, 'transitions.npy'), trans)
    if a.no_extra:  # hide the enrichment columns (they stay in the feature width, masked as missing)
        from sexton.enrich import NAMES as EN, WAVE_NAMES as WN
        from sexton.units_feats import NAMES as UN
        hide = set(EN) | set(UN) | set(WN)
        for u in tr + dv:
            if u.feat is not None:
                cols = [i for i, nm in enumerate(u.feat_names) if nm in hide]
                u.feat[:, cols] = np.nan
    norm_p = os.path.join(rdir, 'feature_norm.json')
    init_norm = os.path.join(os.path.dirname(a.init), 'feature_norm.json') if a.init else ''
    if os.path.exists(norm_p):
        norm = D.FeatureNorm.from_state(json.load(open(norm_p)))
    elif init_norm and os.path.exists(init_norm) and not a.no_feat:  # keep the feature scale the weights learned
        norm = D.FeatureNorm.from_state(json.load(open(init_norm)))
        json.dump(norm.state(), open(norm_p, 'w'))
    else:
        norm = D.FeatureNorm.fit(tr) if not a.no_feat else D.FeatureNorm()
        json.dump(norm.state(), open(norm_p, 'w'))
    n_feat = len(norm.names) if (norm.names and not a.no_feat) else 0
    labs = [x for x in a.conv_labs.split(',') if x] if a.conv_labs else []
    model = SextonT(n_feat, drop=a.drop, drop_path=a.drop_path, use_csd=not a.no_csd, fixed_fb=a.fixed_fb,
                    n_labs=len(labs), n_src=len(D.SRC_IDS) if a.dann > 0 else 0, **SIZES[a.size]).to(dev)
    log('model %s: %.2fM parameters on %s' % (a.size, n_params(model) / 1e6, dev))
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=a.wd, betas=(0.9, 0.98))

    def lr_at(step):
        if step < a.warmup:
            return (step + 1) / a.warmup
        p = (step - a.warmup) / max(1, a.steps - a.warmup)
        return 0.5 * (1 + np.cos(np.pi * min(1.0, p)))
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lr_at)
    step, best = 0, -1.0
    last_p = os.path.join(rdir, 'last.pt')
    if os.path.exists(last_p):
        st = torch.load(last_p, map_location=dev, weights_only=False)
        model.load_state_dict(st['model'])
        opt.load_state_dict(st['opt'])
        sched.load_state_dict(st['sched'])
        step, best = st['step'], st.get('best', -1.0)
        torch.set_rng_state(st['rng_cpu'].cpu() if hasattr(st['rng_cpu'], 'cpu') else st['rng_cpu'])  # saved on the CPU, loaded onto the GPU by map_location
        np.random.set_state(st['rng_np'])
        log('resumed at step', step)
    elif a.init:
        st = torch.load(a.init, map_location=dev, weights_only=False)
        missing = model.load_state_dict(st['model'], strict=False)
        log('initialized from', a.init, missing)
    json.dump(vars(a), open(os.path.join(rdir, 'args.json'), 'w'), indent=1)
    shift_um = {k: float(v) for k, v in (x.split(':') for x in a.shift_um.split(',') if x)} if a.shift_um else None
    from sexton import anchors as ANCH
    anchor_ids = ANCH.parse(a.anchors)
    dv_guess = ANCH.parse(a.dv_guess) if a.dv_guess else ()
    D.ANCHOR_DV_GUESS = dv_guess  # used by the workers too (module default set below for forkserver)
    # anchors that shaped the candidates count as used: never held-out checks for this run
    used = set(anchor_ids) | set(dv_guess)
    json.dump({'in_loss': list(anchor_ids), 'dv_guess': list(dv_guess),
               'held_out': [x for x in ANCH.ORDER if x not in used]},
              open(os.path.join(rdir, 'anchors.json'), 'w'))
    ds = Sampler(tr, norm if n_feat else None, n_feat, a.seed + step, a.pretrain, a.no_raw, shift_um,
                 a.cand_tracks, set(a.layer_tiers.split(',')) if a.layer_tiers else None, labs or None, dv_guess,
                 [x for x in a.no_layer_sources.split(',') if x], view_opts=dict(D.VIEW_OPTS),
                 src_ids=dict(D.SRC_IDS))
    loader = torch.utils.data.DataLoader(ds, batch_size=None, num_workers=a.workers, persistent_workers=a.workers > 0,
                                         prefetch_factor=4 if a.workers else None)
    it = batches(loader, a.batch)
    t_ck = time.time()
    t0 = time.time()
    logf = open(os.path.join(rdir, 'log.csv'), 'a')
    run_loss = {}
    model.train()
    while step < a.steps and not STOP['flag']:
        b = to_dev(next(it), dev)
        if a.dann > 0:  # Ganin's ramp: the reversal grows from 0 to the full weight over the run
            pr = step / max(1, a.steps)
            model.grl_lambda = a.dann * (2.0 / (1.0 + np.exp(-10.0 * pr)) - 1.0)
        mask = None
        if a.pretrain:
            B, R = b['lfp'].shape[:2]
            has_lfp = (b['meta'][:, 0] > 0)[:, None, None]  # spike-band-only units have no LFP patches to rebuild
            mask = (torch.rand(B, R, N_T, device=dev) < a.mask_frac) & (b['rowmask'][..., None] > 0) & has_lfp
        with torch.autocast(device_type=dev.type, dtype=torch.bfloat16, enabled=dev.type == 'cuda'):
            out = model(b, mask)
        if a.pretrain:
            tgt = out['pw'].detach()
            err = ((out['recon'].float() - tgt) ** 2).mean(-1)
            loss = (err * mask).sum() / mask.sum().clamp(min=1)
            parts = {'recon': float(loss)}
        else:
            shift_now = shift_um and step >= a.stage3_at
            loss, parts = losses(out, b, w_lm=a.w_lm, w_claim=a.w_claim, max_shift=a.shift_max if shift_now else 0,
                                 cand=a.cand_tracks, anchors=anchor_ids, w_anchor=a.w_anchor,
                                 conv_table=model.conv_table() if labs else None,
                                 atlas_layer_off=bool(a.cand_tracks and step < a.stage2_at))
            if a.dann > 0 and 'src' in out:  # the domain head learns at full rate; the trunk gets -lam x its gradient
                srcl = out['src'].float()
                tgt = b['src'][:, None].expand(-1, srcl.shape[1])
                ok = (b['rowmask'] > 0) & (tgt >= 0)
                if ok.any():
                    ce = torch.nn.functional.cross_entropy(srcl[ok], tgt[ok])
                    loss = loss + ce
                    parts['src_ce'] = float(ce)
                    parts['src_acc'] = float((srcl[ok].argmax(-1) == tgt[ok]).float().mean())
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        sched.step()
        step += 1
        for k, v in parts.items():
            run_loss[k] = 0.98 * run_loss.get(k, v) + 0.02 * v
        if step % 100 == 0:
            rate = step / max(1e-9, time.time() - t0)
            log('step %d loss %s lr %.2e (%.1f steps/s)' % (step, {k: round(v, 4) for k, v in run_loss.items()},
                                                             sched.get_last_lr()[0], rate))
            logf.write('%d,%s\n' % (step, json.dumps(run_loss)))
            logf.flush()
        if (not a.pretrain) and (step % a.eval_every == 0 or step == a.steps) and dv:
            m, rec = evaluate(model, dv, norm if n_feat else None, n_feat, dev, no_raw=a.no_raw, trans=trans)
            json.dump({'step': step, 'metrics': m, 'units': rec}, open(os.path.join(rdir, 'dev_%06d.json' % step), 'w'))
            score = (m.get('like_ours') or m.get('all') or {}).get('exact', 0.0)
            log('dev step %d: %s' % (step, json.dumps({k: v for k, v in m.items() if k != 'by_source'})))
            if score > best:
                best = score
                save_ckpt(os.path.join(rdir, 'best.pt'), {'model': model.state_dict(), 'step': step, 'score': score,
                                                          'size': a.size, 'n_feat': n_feat})
        if labs and step % 1000 == 0:  # the learned conventions: inter-lab disagreement in um per border type
            if cfg.V1 not in sys.path:  # (evaluate() adds it at the first evaluation; step 1,000 comes first)
                sys.path.insert(0, cfg.V1)
            import common as _Cn
            tab = model.conv_table().detach().cpu().numpy()
            seen = sorted({int(t) for t in np.flatnonzero(np.abs(tab).max(0) > 0.5)})
            json.dump({'step': step, 'labs': labs,
                       'borders': {'%s|%s' % (_Cn.CLASSES[t // D.N_LAYER], _Cn.CLASSES[t % D.N_LAYER]):
                                   [round(float(v), 1) for v in tab[:, t]] for t in seen}},
                      open(os.path.join(rdir, 'conventions.json'), 'w'), indent=1)
        if time.time() - t_ck > a.ckpt_min * 60:
            save_ckpt(last_p, {'model': model.state_dict(), 'opt': opt.state_dict(), 'sched': sched.state_dict(),
                               'step': step, 'best': best, 'rng_cpu': torch.get_rng_state(),
                               'rng_np': np.random.get_state(), 'size': a.size, 'n_feat': n_feat})
            t_ck = time.time()
    save_ckpt(last_p, {'model': model.state_dict(), 'opt': opt.state_dict(), 'sched': sched.state_dict(),
                       'step': step, 'best': best, 'rng_cpu': torch.get_rng_state(), 'rng_np': np.random.get_state(),
                       'size': a.size, 'n_feat': n_feat})
    if a.pretrain or not dv:  # no development units (pretraining, or a final model trained on every non-test
        # mouse with --fold -1): best.pt is the last weights, as the comparisons use the last evaluation
        save_ckpt(os.path.join(rdir, 'best.pt'), {'model': model.state_dict(), 'step': step, 'size': a.size,
                                                  'n_feat': n_feat})
    log('stopped at step %d (best dev %.4f)%s' % (step, best, ' on a signal' if STOP['flag'] else ''))


if __name__ == '__main__':
    main()
