# -*- coding: utf-8 -*-
"""Package finished runs as a model bundle for the Sexton Localizer (Tool development/Sexton BroadBand/Sexton Localizer).

    python -I tools/export_bundle.py --name L-plain-5fold --runs r4_L_both_f0,...,r4_L_both_f4 [--ckpt last.pt]
                                     [--title "..."] [--out <root>/bundles]

Each member keeps only what scoring needs: the weights (weights.pt, no optimiser state), args.json,
feature_norm.json, transitions.npy, the anchors used, and the probe families its weights were trained on (so the
localizer can map an H3 to the nearest trained family without the training index). manifest.json describes the
bundle: members, sizes, steps, the development scores of each member's last evaluation, and what the bundle is
(candidate fold models, never the frozen test). The last weights are exported, as every comparison uses them.
"""
import argparse
import json
import os
import shutil
import sys
import time

import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from sexton import cfg, runload  # noqa: E402
import compare_runs as CR  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', required=True)
    ap.add_argument('--runs', required=True)
    ap.add_argument('--ckpt', default='last.pt')
    ap.add_argument('--title', default='')
    ap.add_argument('--note', default='')
    ap.add_argument('--out', default=os.path.join(cfg.ROOT, 'bundles'))
    a = ap.parse_args()
    bdir = os.path.join(a.out, a.name)
    os.makedirs(bdir, exist_ok=True)
    from sexton import data as D
    index = D.build_index(include_never=True)
    members = []
    for run in a.runs.split(','):
        rdir = os.path.join(cfg.ROOT, 'runs', run)
        st = torch.load(os.path.join(rdir, a.ckpt), map_location='cpu', weights_only=False)
        md = os.path.join(bdir, run)
        os.makedirs(md, exist_ok=True)
        torch.save({'model': st['model'], 'size': st.get('size'), 'n_feat': st.get('n_feat'), 'step': st.get('step')},
                   os.path.join(md, 'weights.pt'))
        for f in ('args.json', 'feature_norm.json', 'transitions.npy', 'anchors.json', 'src_ids.json'):
            if os.path.exists(os.path.join(rdir, f)):
                shutil.copy2(os.path.join(rdir, f), os.path.join(md, f))
        fams = sorted(runload.trained_families(run, index))
        last, _ = CR.last_eval(rdir)
        m = (last or {}).get('metrics', {})
        args = json.load(open(os.path.join(rdir, 'args.json')))
        info = {'run': run, 'size': st.get('size'), 'step': st.get('step'), 'ckpt': a.ckpt, 'trained_families': fams,
                'fold': args.get('fold'), 'loso': args.get('loso'), 'anchors': args.get('anchors'),
                'dev_last': {k: (m.get(k) or {}) for k in ('like_ours', 'tierA', 'tierB', 'all')}}
        if args.get('lab'):  # our lab's leave-mice-out folds: the curated mice this member never saw
            sp = json.load(open(os.path.join(rdir, 'lab_split.json')))
            held = set(sp.get('dev') or [])
            proj = {r['mouse']: r['project'] for r in D.lab_table().values()}
            missing = [m for m in held | set(sp.get('train') or []) if m not in proj]
            if missing:
                raise SystemExit('%s: lab_labels.json does not cover %s' % (run, missing))
            info['lab'] = {'mode': args['lab'], 'fold': args.get('lab_fold'), 'held_out_mice': sorted(held),
                           # mouse keys (data.mouse_key, the Localizer's guard.mouse_key): any session of a held-out
                           # mouse is read by this member alone, not just the curated one (12-16 review)
                           'held_out_keys': sorted(D.mouse_key(proj[m], m) for m in held),
                           'trained_keys': sorted(D.mouse_key(proj[m], m) for m in (sp.get('train') or [])),
                           'held_out_units': sorted('%s/%s' % k for k, r in D.lab_table().items()
                                                    if r['mouse'] in held),
                           'trained_mice': sorted(sp.get('train') or [])}
        json.dump(info, open(os.path.join(md, 'member.json'), 'w'), indent=1)
        members.append(info)
        print(run, 'step', st.get('step'), 'families', fams, flush=True)
    man = {'name': a.name, 'title': a.title or a.name, 'note': a.note, 'made': time.strftime('%Y-%m-%d %H:%M'),
           'members': [m['run'] for m in members], 'size': members[0]['size'],
           'what': ('our lab track (12-16): fold models, each trained without one quarter of our curated WT mice; '
                    'a recording of one of those mice is read only by the member that held it out'
                    if any(m.get('lab') for m in members) else
                    'development fold models (each trained on four fifths of the non-test mice); not the final model'),
           'members_info': members}
    json.dump(man, open(os.path.join(bdir, 'manifest.json'), 'w'), indent=1)
    print('wrote', bdir)


if __name__ == '__main__':
    main()
