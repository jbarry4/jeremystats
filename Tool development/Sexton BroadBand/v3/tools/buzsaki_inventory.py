# -*- coding: utf-8 -*-
"""Inventory of the Buzsaki Lab databank (Globus guest collection, anonymous HTTPS for file contents).

    python -I buzsaki_inventory.py [--folders A,B] [--depth 3] [--workers 8]

1. `globus ls -r` (the CLI login made on 2026-12-14) lists each investigator folder to a depth.
2. Every session folder that holds an LFP file (.lfp or .eeg) is kept, with the names of its metadata
   files (.session.mat, .xml, SleepState, LFPbasedLayer, ripples, chanCoords).
3. The small .session.mat files are read over HTTPS (no login needed) for species, brain regions with
   their channels, channel count and LFP rate.
Writes v3/scans/buzsaki_sessions.jsonl (one line per session) and prints a summary of mouse sessions.
"""
import argparse
import io
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton.httpfile import HttpFile  # noqa: E402

COLL = '188a6110-96db-11eb-b7a9-f57b2d55370d'
HTTPS = 'https://g-37a367.d7cfca.08cc.data.globus.org'
GLOBUS = os.path.join(os.path.dirname(sys.executable), 'Scripts', 'globus.exe')
OUT = os.path.join(os.path.dirname(HERE), 'scans', 'buzsaki_sessions.jsonl')


_TC = None


def tc():
    """A Transfer client on the Globus CLI's stored login (globus login, 2026-12-14)."""
    global _TC
    if _TC is None:
        from globus_cli.login_manager import LoginManager
        _TC = LoginManager().get_transfer_client()
    return _TC


def ls(path, depth, workers=8):
    """Recursive listing that skips folders the server refuses (the CLI's own recursion stops at the
    first refusal). Returns entries with 'name' relative to path."""
    out = []
    todo = [('', 0)]
    with ThreadPoolExecutor(workers) as ex:
        while todo:
            def one(item):
                rel, d = item
                try:
                    r = tc().operation_ls(COLL, path=path.rstrip('/') + '/' + rel)
                    return rel, d, list(r['DATA']), None
                except Exception as e:  # noqa: BLE001
                    return rel, d, [], str(e)[:120]
            res = list(ex.map(one, todo))
            todo = []
            for rel, d, items, err in res:
                if err:
                    continue
                for it in items:
                    name = (rel + it['name']) if not rel else rel + it['name']
                    if it['type'] == 'dir':
                        if d < depth and not it['name'].startswith(('.', 'revisions', 'summaryFigures', 'Figures')):
                            todo.append((name + '/', d + 1))
                    else:
                        out.append({'name': name, 'type': 'file', 'size': it.get('size', 0)})
    return out


def mat_fields(url):
    """species / regions / channels / rates from a CellExplorer .session.mat (v5 or v7.3)."""
    f = HttpFile(url)
    b = f.read_range(0, f.size)
    out = {}
    try:
        import scipy.io as sio
        m = sio.loadmat(io.BytesIO(b), squeeze_me=True, struct_as_record=False)
        s = m.get('session')
        an = getattr(s, 'animal', None)
        out['species'] = str(getattr(an, 'species', '')) if an is not None else ''
        out['strain'] = str(getattr(an, 'strain', '')) if an is not None else ''
        ex = getattr(s, 'extracellular', None)
        if ex is not None:
            out['nChannels'] = int(getattr(ex, 'nChannels', 0) or 0)
            out['srLfp'] = float(getattr(ex, 'srLfp', 0) or 0)
            out['sr'] = float(getattr(ex, 'sr', 0) or 0)
        br = getattr(s, 'brainRegions', None)
        regs = {}
        if br is not None and hasattr(br, '_fieldnames'):
            for k in br._fieldnames:
                v = getattr(br, k)
                ch = getattr(v, 'channels', None)
                regs[k] = np.atleast_1d(ch).astype(int).tolist() if ch is not None else []
        out['regions'] = regs
        ep = getattr(s, 'epochs', None)
        if ep is not None:
            eps = np.atleast_1d(ep)
            out['epochs'] = [str(getattr(e, 'name', '')) + ':' + str(getattr(e, 'behavioralParadigm', '')) for e in eps][:12]
    except NotImplementedError:
        out['note'] = 'v7.3 mat (HDF5): not parsed'
    except Exception as e:  # noqa: BLE001
        out['note'] = 'parse failed: %s' % e
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--folders', default='')
    ap.add_argument('--depth', type=int, default=3)
    ap.add_argument('--workers', type=int, default=8)
    a = ap.parse_args()
    if a.folders:
        top = a.folders.split(',')
    else:
        top = [x['name'] for x in tc().operation_ls(COLL, path='/')['DATA'] if x['type'] == 'dir']
    top = [t.strip('/') for t in top if t.strip('/') != 'NWB']
    sessions = {}
    for t in top:
        items = ls('/%s/' % t, a.depth)
        for it in items:
            if it['type'] != 'file':
                continue
            p = '/%s/%s' % (t, it['name'])
            d, fn = p.rsplit('/', 1)
            s = sessions.setdefault(d, {'folder': d, 'investigator': t, 'files': {}})
            if fn.endswith(('.lfp', '.eeg', '.dat', '.xml', '.session.mat', '.nrs')) or \
                    any(k in fn for k in ('SleepState.states', 'LFPbasedLayer', 'ripples.events', 'chanCoords',
                                          'deepSuperficial', 'brainRegions', 'MergePoints')):
                s['files'][fn] = int(it.get('size', 0))
        n_lfp = sum(1 for s in sessions.values() if s['investigator'] == t and
                    any(k.endswith(('.lfp', '.eeg')) for k in s['files']))
        print('%-22s listed %6d entries; sessions with LFP: %d' % (t, len(items), n_lfp), flush=True)
    keep = [s for s in sessions.values() if any(k.endswith(('.lfp', '.eeg')) for k in s['files'])]

    def enrich(s):
        sm = [k for k in s['files'] if k.endswith('.session.mat')]
        if sm:
            s['meta'] = mat_fields(HTTPS + s['folder'] + '/' + sm[0])
        return s
    with ThreadPoolExecutor(a.workers) as ex:
        keep = list(ex.map(enrich, keep))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        for s in keep:
            f.write(json.dumps(s) + '\n')
    sp = {}
    for s in keep:
        k = (s['investigator'], (s.get('meta') or {}).get('species', '?') or '?')
        sp[k] = sp.get(k, 0) + 1
    for k in sorted(sp):
        print(k, sp[k])
    hip = [s for s in keep if 'mouse' in str((s.get('meta') or {}).get('species', '')).lower() or
           'mus' in str((s.get('meta') or {}).get('species', '')).lower()]
    print('mouse sessions with LFP:', len(hip))


if __name__ == '__main__':
    main()
