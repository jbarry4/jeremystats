# -*- coding: utf-8 -*-
"""Localize many recordings in a row, with the same pipeline the page uses (results appear in its library).

    python localize_batch.py --pten-wt [--bundle L-plain-5fold] [--mode full]
    python localize_batch.py --kcnt1-wt [--per-mouse 1]
    python localize_batch.py --paths list.txt

--pten-wt   our 12 PTEN WT baselines (Sexton BroadBand/model/pten_ctl_cohort.json; raw folders and the contacts
            StrataScope skipped, from Jarvis's StrataScope cache). Score-only recordings: localized, never trained on.
--kcnt1-wt  our KCNT1 WT recordings (EXCLUDED_MUTANTS.csv status pretrain_ok), the first session of each mouse by
            default. Mutants are never read (the guard refuses them).
Writes batch_<time>.csv in localizations/ with one line per recording.
"""
import argparse
import csv
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from engine import core  # noqa: E402


def pten_wt(sb):
    m = json.load(open(os.path.join(sb, 'model', 'pten_ctl_cohort.json')))
    strata = os.path.normpath(os.path.join(sb, '..', '..', '_Jarvis', 'app', 'GUI_logs', '.cache', 'strata'))
    out = []
    for r in m['recordings']:
        if r.get('condition') != 'base':
            continue
        mp = os.path.join(strata, r['gid'], 'meta.json')
        if not os.path.exists(mp):
            print('no StrataScope metadata for', r['mouse'], r['gid'])
            continue
        meta = json.load(open(mp))
        out.append({'path': meta['path'], 'name': 'PTEN WT %s (baseline %s)' % (r['mouse'], r['gid']),
                    'bad': [int(x) for x in meta.get('skipped') or []]})
    return out


def kcnt1_wt(csv_path, per_mouse=1):
    rows = [r for r in csv.DictReader(open(csv_path, encoding='utf-8'))
            if r['source'] == 'barry_kcnt1' and r['status'] == 'pretrain_ok']
    by = {}
    for r in sorted(rows, key=lambda r: r['session']):
        by.setdefault(r['mouse'], []).append(r)
    out = []
    for mouse, rr in sorted(by.items()):
        for r in rr[:per_mouse]:
            out.append({'path': r['raw_path'], 'name': 'KCNT1 WT %s (%s)' % (mouse, r['session']), 'bad': []})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pten-wt', action='store_true')
    ap.add_argument('--kcnt1-wt', action='store_true')
    ap.add_argument('--per-mouse', type=int, default=1)
    ap.add_argument('--paths', default='')
    ap.add_argument('--list', default='', help='a JSON list of {"path", "name", "bad": [CSC numbers]}')
    ap.add_argument('--bundle', default='')
    ap.add_argument('--mode', default='full')
    ap.add_argument('--allow-listed-mutants', action='store_true',
                    help='read recordings EXCLUDED_MUTANTS.csv lists as mutant or manipulated, for this run only (never '
                         'changes localizer.json). Scoring with a frozen bundle only, and only with the user\'s go-ahead '
                         '(constitution 2.6): --goahead says who and when, and every localization records it')
    ap.add_argument('--goahead', default='')
    ap.add_argument('--quiet', action='store_true', help='print progress, not the calls (a blind run)')
    a = ap.parse_args()
    cfg = core.load_config()
    core.setup(cfg)
    if a.allow_listed_mutants:
        if not a.goahead.strip():
            raise SystemExit('--allow-listed-mutants needs --goahead "<who said so, when, for what>"')
        cfg['allow_listed_mutants'] = True
    from engine import jobs, readers
    todo = []
    if a.pten_wt:
        todo += pten_wt(core.SB)
    if a.kcnt1_wt:
        todo += kcnt1_wt(cfg['exclusions_csv'], a.per_mouse)
    if a.paths:
        todo += [{'path': ln.strip(), 'name': os.path.basename(ln.strip()), 'bad': []}
                 for ln in open(a.paths, encoding='utf-8') if ln.strip()]
    if a.list:
        todo += [{'path': t['path'], 'name': t.get('name') or os.path.basename(t['path'].rstrip('\\/')),
                  'bad': [int(b) for b in t.get('bad') or []]} for t in json.load(open(a.list, encoding='utf-8'))]

    class App:
        pass
    app = App()
    app.cfg = cfg
    out_csv = os.path.join(cfg['localizations'], 'batch_%s.csv' % time.strftime('%Y%m%d-%H%M%S'))
    os.makedirs(cfg['localizations'], exist_ok=True)
    with open(out_csv, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['name', 'path', 'result_id', 'seconds', 'sentence', 'sp_centre_um', 'fissure_um', 'gcl_centre_um',
                    'hilus_centre_um', 'error'])
        for i, t in enumerate(todo):
            t0 = time.time()
            print('[%d/%d] %s' % (i + 1, len(todo), t['name']), flush=True)
            try:
                det = readers.detect(t['path'])
                bad = sorted(set(t['bad']))
                if det['kind'] == 'neuralynx':
                    try:
                        sug = readers.suggest_bad(readers.make_reader(det, dict(cfg['probe'], bad_channels=bad)))
                        bad = sorted(set(bad) | {s['channel'] for s in sug})
                    except Exception as e:  # noqa: BLE001
                        print('   bad-contact check failed:', e)
                opts = {'mode': a.mode, 'bundle': a.bundle or cfg['default_bundle']}
                if a.allow_listed_mutants:
                    opts['goahead'] = a.goahead.strip()
                rid = jobs.run_localization(app, {'path': t['path'], 'name': t['name'], 'probe': {'bad_channels': bad},
                                                  'options': opts},
                                            lambda s, fr, m: None, lambda: False)
                L = jobs.load(cfg, rid)
                b = L['result']['borders']
                w.writerow([t['name'], t['path'], rid, round(time.time() - t0, 1),
                            '' if a.quiet else L['result']['sentence'],
                            *(('',) * 4 if a.quiet else (b.get('sp_centre'), b.get('fissure'), b.get('gcl_centre'),
                                                          b.get('hilus_centre'))), ''])
                print('   %s (%.0f s)' % ('done: ' + rid if a.quiet else L['result']['sentence'], time.time() - t0),
                      flush=True)
            except Exception as e:  # noqa: BLE001
                w.writerow([t['name'], t['path'], '', round(time.time() - t0, 1), '', '', '', '', '', '%s: %s' % (type(e).__name__, e)])
                print('   FAILED %s: %s' % (type(e).__name__, e), flush=True)
            f.flush()
    print('wrote', out_csv)


if __name__ == '__main__':
    main()
