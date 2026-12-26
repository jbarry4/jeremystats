# -*- coding: utf-8 -*-
"""A finished run's model, rebuilt the way train.py built it, for the tools that read recordings with it
(v3_oof.py, predict_pten.py, conv_check.py, track_report.py)."""
import json
import os

import torch

from . import cfg, data as D
from .model import SextonT


def load(run, ckpt='best.pt', dev=None):
    """Returns a dict: model (eval mode, on dev), norm (None for a features-free run), n_feat, args (the run's
    args.json), rdir, dev, labs (the --conv-labs list, whose conventions the model holds), step."""
    from .train import SIZES
    rdir = run if os.path.isabs(run) and os.path.isdir(run) else os.path.join(cfg.ROOT, 'runs', run)
    args = json.load(open(os.path.join(rdir, 'args.json')))
    # the inputs the run trained on (round 6 options; absent in earlier runs, which read as before)
    D.VIEW_OPTS.update({'lowpass_all': bool(args.get('lowpass_all', False)), 'extra2': bool(args.get('extra2', False)),
                        'pitch_aug': 0.0, 'crop_ca1': 0.0, 'anchor_edge_rows': 0})
    st = torch.load(os.path.join(rdir, ckpt), map_location='cpu', weights_only=False)
    norm = D.FeatureNorm.from_state(json.load(open(os.path.join(rdir, 'feature_norm.json'))))
    n_feat = int(st.get('n_feat', len(norm.names or [])))
    labs = [x for x in (args.get('conv_labs') or '').split(',') if x]
    n_src = int(st['model']['h_src.2.weight'].shape[0]) if 'h_src.2.weight' in st['model'] else 0
    model = SextonT(n_feat, use_csd=not args.get('no_csd', False), fixed_fb=bool(args.get('fixed_fb', False)),
                    n_labs=len(labs), n_src=n_src, **SIZES[st.get('size', args.get('size', 'S'))])
    model.load_state_dict(st['model'])
    dev = dev or torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model.to(dev).eval()
    return {'model': model, 'norm': norm if n_feat else None, 'n_feat': n_feat, 'args': args, 'rdir': rdir,
            'dev': dev, 'labs': labs, 'step': st.get('step')}


def trained_families(run, index=None, _seen=None):
    """The probe families (data.family) a run's weights have seen: its own units, and those of the run it was
    initialised from (--init), recursively. A family outside this set has an untrained embedding."""
    _seen = _seen or set()
    if run in _seen:
        return set()
    _seen.add(run)
    rdir = run if os.path.isabs(run) and os.path.isdir(run) else os.path.join(cfg.ROOT, 'runs', run)
    args = json.load(open(os.path.join(rdir, 'args.json')))
    lab_fams = {r['family'] for r in D.lab_index()} if args.get('lab') else set()
    if args.get('lab') == 'only':  # our lab's curated recordings alone (all H3): units.json lists the public index it
        fams = set(lab_fams) or {3}  # never trained on (12-16 review)
    else:
        keys = set(json.load(open(os.path.join(rdir, 'units.json')))['all'])
        index = index if index is not None else D.build_index(include_never=True)
        fams = {r['family'] for r in index if '%s/%s' % (r['source'], r['unit']) in keys}
        if args.get('lab'):  # trained on our lab's curated recordings too (data.lab_index), which are all H3
            fams |= lab_fams or {3}
    init = args.get('init') or ''
    if init:
        fams |= trained_families(os.path.basename(os.path.dirname(init)), index, _seen)
    return fams


# the nearest trained family for one the run never saw (data.family: 0 Neuropixels, 1 linear single-shank
# silicon, 2 multi-shank silicon, 3 Cambridge H3, 4 other): an H3 is a 64-contact linear shank at 20 um, like
# 000638's 64-contact shank at 21.5 um
NEAREST_FAMILY = {3: (1, 2, 0), 4: (2, 1, 0), 1: (3, 2, 0), 2: (1, 3, 0), 0: (2, 1, 3)}


def family_for(fam, trained):
    if fam in trained:
        return fam
    for f in NEAREST_FAMILY.get(fam, (1, 2, 0)):
        if f in trained:
            return f
    return fam
