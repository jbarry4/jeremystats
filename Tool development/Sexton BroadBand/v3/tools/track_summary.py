# -*- coding: utf-8 -*-
"""The track's comparison in one place (TRACK_ANCHORED.md step 6): every arm's LAST evaluation, scored the same way.

    python -I tools/track_summary.py [--offsets atlas_offsets.json] [--out <file.md>] [--runs-file <json>]

Last evaluation, never the best: for a leave-one-source-out run the best step would be picked on the held-out
lab itself, and within a setting every arm gets the same budget. Per run:
  hand labels   tier A within one contact, within 50 um and cell rows, on fine-pitch probes (<= 55 um rows),
                and the share of pyramidale and granule bands found (band centre within one contact);
  atlas labels  tier B within one contact against the published labels, and against the labels moved by the
                per-source physiological offsets (tools/source_offsets.py), so arms trained in either frame are
                compared like with like;
  anchors       hold-out-anchor distances (median um, tools/anchor_check.py) for the anchors that did not shape
                the run, pooled over the development units, plus the count held out.
Settings: fold 0 (development mice of every source) and leave-one-source-out per hand-labelled lab.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from sexton import cfg, data as D  # noqa: E402
import anchor_check as AC  # noqa: E402
import compare_runs as CR  # noqa: E402

SETTINGS = {
    'fold 0 (development mice)': [
        ('B baseline (round 1, both inputs)', 'r1c_both_f0'), ('raw only (round 1)', 'r1c_raw_f0'),
        ('features only (round 1)', 'r1c_feat_f0'), ('A: atlas trains subfield/region only', 'trk_A_f0'),
        ('anchors, ripple/sink held out', 'trk_anc_hoRip_f0'), ('anchors, theta/gamma held out', 'trk_anc_hoTheta_f0'),
        ('anchors, reduced', 'trk_anc_reduced_f0'), ('per-probe slip (shift)', 'r2c_shift_f0'),
        ('F: per-source offsets', 'trk_F_f0'), ('F + slip', 'trk_Fs_f0'),
        ('D: candidates + conventions (base of the fake test)', 'trk_D_f0'),
        ('round 2: no CSD', 'r2c_nocsd_f0'), ('round 2: fixed filterbank', 'r2c_fixedfb_f0'),
        ('round 2: no landmark head', 'r2c_nolm_f0'), ('round 2: no extra features', 'r2c_noextra_f0'),
        ('round 2: features only + slip', 'r2c_featshift_f0'),
        ('round 3: public pretraining, fine-tuned', 'r3c_ft_pub_f0'),
        ('round 3: + our WT pretraining, fine-tuned', 'r3c_ft_all_f0')],
    '000638 (Shuman) unseen': [
        ('B baseline', 'losoc_shuman_000638'), ('F: per-source offsets', 'trk_F_loso_shuman'),
        ('anchors full', 'trk_E0_loso_shuman'), ('anchors reduced', 'trk_Ered0_loso_shuman'),
        ('offsets + anchors full', 'trk_FE_loso_shuman'), ('size M', 'r4_M_loso_shuman'),
        ('size M + anchors reduced', 'r4_MancRed_loso_shuman'), ('size L', 'r4_L_loso_shuman'),
        ('size L + anchors reduced', 'r4_LancRed_loso_shuman'),
        ('size L + anchors reduced + DS reversal', 'r5_LancDS_loso_shuman'),
        ('size L + anchors reduced, no Aery Jones layer labels', 'r5_LancNoAJ_loso_shuman')],
    '000165 (Aery Jones) unseen': [
        ('B baseline', 'losoc_aeryjones2021_000165'), ('F: per-source offsets', 'trk_F_loso_aery'),
        ('anchors full', 'trk_E0_loso_aery'), ('anchors reduced', 'trk_Ered0_loso_aery'),
        ('size M', 'r4_M_loso_aery'), ('size M + anchors reduced', 'r4_MancRed_loso_aery'),
        ('size L', 'r4_L_loso_aery'), ('size L + anchors reduced', 'r4_LancRed_loso_aery'),
        ('size L + anchors reduced + DS reversal', 'r5_LancDS_loso_aery')],
}


def pct(v):
    return '-' if v is None else '%.1f' % (100 * v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--offsets', default=os.path.join(cfg.V3, 'atlas_offsets.json'))
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    offs = json.load(open(a.offsets))['sources'] if os.path.exists(a.offsets) else None
    CI = CR.common().CI
    index = {(r['source'], r['unit']): r for r in D.build_index()}
    cache = {}
    lines = ['# Track comparison (last evaluation of every run)', '']
    rows_json = {}
    for setting, runs in SETTINGS.items():
        lines += ['## ' + setting, '',
                  '| Arm | Run | Step | Fine-pitch tier A: within 1 (mean of last 3 evaluations) / within 50 um / cell rows '
                  '| Pyramidale / granule bands | Tier B within 1: published / offset frame '
                  '| Hold-out anchors, median um (anchor: um) |',
                  '|---|---|---|---|---|---|---|']
        for label, run in runs:
            rdir = os.path.join(cfg.ROOT, 'runs', run)
            if not os.path.isdir(rdir):
                continue
            last, _ = CR.last_eval(rdir)
            if last is None:
                lines.append('| %s | %s | not evaluated yet | | | | |' % (label, run))
                continue
            m = CR.rescore(last, offs)
            fine = m.get('tierA_fine') or m.get('tierA') or {}
            # the mean of the last three evaluations (a fixed rule, no choice made on the development units):
            # with 9-24 fine-pitch probes one evaluation swings by 10 points or more
            import glob as _g
            fs = sorted(_g.glob(os.path.join(rdir, 'dev_*.json')))[-3:]
            last3 = []
            for f in fs:
                mm = CR.rescore(json.load(open(f)), None)
                x = (mm.get('tierA_fine') or mm.get('tierA') or {}).get('tol1')
                if x is not None:
                    last3.append(x)
            fine = dict(fine, tol1_last3=float(np.mean(last3)) if last3 else None, n_last3=len(last3))
            tb, tbs = m.get('tierB') or {}, m.get('tierB*') or {}
            rep = AC.check_run(run, index, CI, 0, cache) or {}
            held = {aid: v['median_um'] for aid, v in (rep.get('pooled') or {}).items() if v['role'] == 'held out'}
            anc = ', '.join('%s %.0f' % (k, v) for k, v in sorted(held.items()) if k not in ('A09', 'A10'))
            lines.append('| %s | %s | %s | %s (%s) / %s / %s | %s / %s | %s / %s | %s |' % (
                label, run, last['step'], pct(fine.get('tol1')), pct(fine.get('tol1_last3')), pct(fine.get('w50um')),
                pct(fine.get('cell_tol1')),
                pct(fine.get('sp_center')), pct(fine.get('gcl_center')), pct(tb.get('tol1')), pct(tbs.get('tol1')),
                anc or '-'))
            rows_json[run] = {'setting': setting, 'arm': label, 'step': last['step'], 'tierA_fine': fine,
                              'tierB': tb, 'tierB_offset_frame': tbs, 'held_out_anchors_um': held,
                              'anchors_in_run': rep.get('in_loss')}
        lines.append('')
    # five-fold estimate (every non-test mouse is a development mouse exactly once): per-unit records of each fold's
    # last evaluation pooled, so each probe counts once
    lines += ['## Five folds pooled (last evaluation of each fold)', '',
              '| Arm | Folds done | Fine-pitch tier A probes | Within 1 / within 50 um / cell rows | Pyramidale / granule bands '
              '| Tier A, all pitches: within 1 | Tier B within 1 |', '|---|---|---|---|---|---|---|']
    for label, stem in (('round 1, both inputs (S, 5M parameters)', 'r1c_both_f'), ('round 1, raw only', 'r1c_raw_f'),
                        ('size M (d 384, 12 layers)', 'r4_M_both_f'), ('size L (d 768, 16 layers)', 'r4_L_both_f'),
                        ('anchors reduced (S)', 'trk_anc_reduced_f'),
                        ('size M + anchors reduced', 'r4_MancRed_f'),
                        ('size L + anchors reduced', 'r4_LancRed_f'),
                        ('size XL (d 1024, 16 layers, 273M)', 'r4_XL_both_f'),
                        ('size L + anchors reduced + DS reversal', 'r5_LancDS_f'),
                        ('size L + anchors reduced, no Aery Jones layer labels', 'r5_LancNoAJ_f')):
        units, done = [], []
        for k in range(5):
            last, _ = CR.last_eval(os.path.join(cfg.ROOT, 'runs', '%s%d' % (stem, k)))
            if last is not None and last.get('step') == 20000:
                units += last.get('units', [])
                done.append(k)
        if not units:
            continue
        m = CR.rescore({'units': units, 'metrics': {}, 'step': 20000}, offs)
        fine, ta, tb = m.get('tierA_fine') or {}, m.get('tierA') or {}, m.get('tierB') or {}
        lines.append('| %s | %s | %s | %s / %s / %s | %s / %s | %s | %s |' % (
            label, ','.join(map(str, done)), fine.get('units', 0), pct(fine.get('tol1')), pct(fine.get('w50um')),
            pct(fine.get('cell_tol1')), pct(fine.get('sp_center')), pct(fine.get('gcl_center')), pct(ta.get('tol1')),
            pct(tb.get('tol1'))))
        rows_json['five_fold_' + stem] = {'folds': done, 'tierA_fine': fine, 'tierA': ta, 'tierB': tb}
    lines.append('')
    txt = '\n'.join(lines)
    print(txt)
    if a.out:
        open(a.out, 'w', encoding='utf-8').write(txt)
        json.dump(rows_json, open(os.path.splitext(a.out)[0] + '.json', 'w'), indent=1, default=float)


if __name__ == '__main__':
    main()
