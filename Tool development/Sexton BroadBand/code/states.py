# -*- coding: utf-8 -*-
"""What state was each mouse in? Wake (task, passive, free), sleep, anesthesia.

    python -I states.py

Writes, under <Sexton Data>/catalogue/:
  states_by_session.csv   one row per session: preparation, anesthesia,
                          seconds of LFP in each state, genotype, where the
                          labels come from
  state_epochs.parquet    every labelled interval we have (start, stop, state)
  model_set_wake_absolute.csv
                          the shanks for a wake-only, Absolute-precision
                          model: in the hippocampal formation, LFP on disk,
                          with their wake hours

State labels by source
  IBL        awake, head-fixed, wheel task; task window = first trial start
             to last trial end (bwm trials table); the rest of the recording
             is awake spontaneous and passive stimulation (IBL protocol)
  Steinmetz  awake, head-fixed, wheel task; trials.intervals,
             spontaneous.intervals and the passive* event times per session
  Allen VC   awake, head-fixed on a running disc, passive viewing
  Allen VBN  awake, head-fixed, change-detection task, then passive replay
  OpenScope  awake, head-fixed, passive viewing
  Stringer   awake, head-fixed, spontaneous behavior
  Buzsaki    freely moving; the lab's own scoring per session (awake, NREM,
             REM, quiet, transition), and home-cage vs maze epochs
No set here is anesthetized. (The Barry Lab's own recordings, mostly
urethane, are excluded from the pool as estimates.)
"""
import glob
import io
import os
import sys
import tarfile
import zipfile

import h5py
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data'
RAW = os.path.join(ROOT, 'raw')
CAT = os.path.join(ROOT, 'catalogue')
STATES = ['wake_task', 'wake_passive', 'wake_free', 'nrem', 'rem', 'quiet_or_transition', 'anesthesia', 'unlabelled']


def log(*a):
    print(*a, flush=True)


def row(**k):
    r = {s: 0.0 for s in STATES}
    r.update(k)
    return r


# ---------------------------------------------------------------- IBL
def ibl(sites):
    al = pd.read_parquet(os.path.join(RAW, 'ibl', 'alyx_insertions.parquet'))
    tr = pd.read_parquet(os.path.join(RAW, 'ibl', 'bwm_2026_Q2', 'trials.pqt'),
                         columns=['eid', 'intervals_0', 'intervals_1'])
    task = tr.groupby('eid').agg(t0=('intervals_0', 'min'), t1=('intervals_1', 'max'))
    dur = {}
    agg = r'E:\Sexton Data\raw\ibl\lfp_aggregates\lf_compressed_v05_a2p5_fine_all.h5'  # moved off netfiles 12-12
    with h5py.File(agg, 'r') as h:
        for pid in h.keys():
            try:
                m = h[pid]['00/meta'].attrs
                dur[pid] = float(m['ns_total']) / float(m['fs'])
            except Exception:  # noqa: BLE001
                pass
    ins = sites[sites['dataset'] == 'ibl'][['insertion', 'session', 'subject']].drop_duplicates('insertion')
    rows, ep = [], []
    for _, r in ins.iterrows():
        d = dur.get(r['insertion'], np.nan)
        t = task.loc[r['session']] if r['session'] in task.index else None
        rr = row(dataset='ibl', session=r['session'], insertion=r['insertion'], subject=r['subject'],
                 preparation='head-fixed', anesthetic='none', genotype='wild type (C57BL/6, IBL standard)',
                 lfp_seconds=d, labels='task window from the BWM trials table; rest = awake spontaneous + passive '
                 'stimulation (IBL protocol)')
        if t is not None and np.isfinite(d):
            tw = float(min(d, t['t1']) - max(0.0, t['t0']))
            rr['wake_task'] = max(0.0, tw)
            rr['wake_passive'] = max(0.0, d - rr['wake_task'])
            ep.append({'dataset': 'ibl', 'session': r['session'], 'start': float(t['t0']), 'stop': float(t['t1']),
                       'state': 'wake_task', 'source': 'bwm trials'})
        elif np.isfinite(d):
            rr['wake_passive'] = d
            rr['labels'] = 'awake head-fixed; no trials table for this session, all counted as awake passive'
        rows.append(rr)
    return rows, ep


# ---------------------------------------------------------------- Steinmetz
WANT = ('trials.intervals.npy', 'spontaneous.intervals.npy', 'passiveBeeps.times.npy',
        'passiveValveClick.times.npy', 'passiveVisual.times.npy', 'passiveWhiteNoise.times.npy')


def steinmetz_state_files():
    ext = os.path.join(RAW, 'steinmetz2019', 'extracted')
    if glob.glob(os.path.join(ext, '*', 'trials.intervals.npy')):
        return ext
    z = zipfile.ZipFile(os.path.join(RAW, 'steinmetz2019', 'main', 'spikeAndBehavioralData.zip'))
    for zi in z.infolist():
        if not zi.filename.endswith('.tar'):
            continue
        with z.open(zi) as fz, tarfile.open(fileobj=fz, mode='r|') as t:
            for m in t:
                if m.name.endswith('.tar') and m.isfile():
                    with tarfile.open(fileobj=t.extractfile(m), mode='r|') as t2:
                        for m2 in t2:
                            b = m2.name.replace('\\', '/').split('/')
                            if b[-1] in WANT and m2.isfile():
                                ses = b[-2] if len(b) > 1 else m.name[:-4]
                                os.makedirs(os.path.join(ext, ses), exist_ok=True)
                                with open(os.path.join(ext, ses, b[-1]), 'wb') as f:
                                    f.write(t2.extractfile(m2).read())
    return ext


def steinmetz(sites):
    ext = steinmetz_state_files()
    rows, ep = [], []
    ins = sites[sites['dataset'] == 'steinmetz'][['insertion', 'session', 'subject']].drop_duplicates('insertion')
    for _, r in ins.iterrows():
        d = os.path.join(ext, r['session'])
        ld = lambda n: np.load(os.path.join(d, n)) if os.path.exists(os.path.join(d, n)) else None  # noqa: E731
        tri, spo = ld('trials.intervals.npy'), ld('spontaneous.intervals.npy')
        pas = [x for x in (ld(n) for n in WANT[2:]) if x is not None and x.size]
        lf = glob.glob(os.path.join(RAW, 'steinmetz2019', 'lfp', r['session'], '*.lf.bin'))
        pi = int(r['insertion'].rsplit('probe', 1)[1])
        raw = pd.read_csv(os.path.join(d, 'probes.rawFilename.tsv'), sep='\t')['rawFilename'].tolist()
        want = raw[pi].replace('.imec.ap_CAR.bin', '.imec.lf.bin').replace('.imec.ap.bin', '.imec.lf.bin')
        lfp = [p for p in lf if os.path.basename(p) == want]
        dur = os.path.getsize(lfp[0]) / 770.0 / 2500.0 if lfp else np.nan
        rr = row(dataset='steinmetz', session=r['session'], insertion=r['insertion'], subject=r['subject'],
                 preparation='head-fixed', anesthetic='none', genotype='see Steinmetz et al. 2019 Methods (not in the files)',
                 lfp_seconds=dur, labels='trials.intervals, spontaneous.intervals and passive event times from the '
                 'session files')
        if tri is not None and tri.size:
            rr['wake_task'] = float(tri[:, 1].max() - tri[:, 0].min())
            ep.append({'dataset': 'steinmetz', 'session': r['session'], 'start': float(tri[:, 0].min()),
                       'stop': float(tri[:, 1].max()), 'state': 'wake_task', 'source': 'trials.intervals'})
        if spo is not None and spo.size:
            rr['wake_passive'] += float((spo[:, 1] - spo[:, 0]).sum())
            for a, b in spo.reshape(-1, 2):
                ep.append({'dataset': 'steinmetz', 'session': r['session'], 'start': float(a), 'stop': float(b),
                           'state': 'wake_passive', 'source': 'spontaneous.intervals'})
        if pas:
            allp = np.concatenate([p.ravel() for p in pas])
            rr['wake_passive'] += float(allp.max() - allp.min())
            ep.append({'dataset': 'steinmetz', 'session': r['session'], 'start': float(allp.min()),
                       'stop': float(allp.max()), 'state': 'wake_passive', 'source': 'passive stimulation'})
        if np.isfinite(dur):
            rr['unlabelled'] = max(0.0, dur - rr['wake_task'] - rr['wake_passive'])
        rows.append(rr)
    return rows, ep


# ---------------------------------------------------------------- Allen and OpenScope
def lfp_seconds_nwb(fp):
    try:
        with h5py.File(fp, 'r') as h:
            for k in h['acquisition'].keys():
                g = h['acquisition'][k]
                for k2 in g.keys():
                    o = g[k2]
                    if isinstance(o, h5py.Group) and 'timestamps' in o and 'data' in o and o['data'].ndim == 2 \
                            and 'lfp' in (k + k2).lower():
                        # samples x the median step: end timestamps can be padding or off-clock
                        ts = o['timestamps']
                        head = ts[:5000]
                        dt = float(np.median(np.diff(head[np.isfinite(head)])))
                        if dt > 0.1:  # most OpenScope files count LFP time in 30 kHz samples (24 per LFP sample)
                            dt = dt / 30000.0
                        return float(ts.shape[0] * dt)
    except Exception:  # noqa: BLE001
        return np.nan
    return np.nan


def allen(sites):
    rows = []
    vc = pd.read_csv(os.path.join(RAW, 'allen_visual_coding', 'metadata', 'sessions.csv'))
    vcs = dict(zip(vc['id'].astype(str), vc['session_type']))
    vcg = dict(zip(vc['id'].astype(str), vc['genotype']))
    vb = pd.read_csv(os.path.join(RAW, 'allen_visual_behavior', 'metadata', 'ecephys_sessions.csv'))
    vbs = vb.set_index(vb['ecephys_session_id'].astype(str))
    for ds in ('allen_vc', 'allen_vbn', 'openscope'):
        ins = sites[sites['dataset'] == ds][['insertion', 'session', 'subject']].drop_duplicates('insertion')
        for _, r in ins.iterrows():
            if ds == 'allen_vc':
                fp = os.path.join(RAW, 'allen_visual_coding', 'session_%s' % r['session'], 'probe_%s_lfp.nwb' % r['insertion'])
                d = lfp_seconds_nwb(fp) if os.path.exists(fp) else np.nan
                rr = row(dataset=ds, session=r['session'], insertion=r['insertion'], subject=r['subject'],
                         preparation='head-fixed on a running disc', anesthetic='none',
                         genotype=str(vcg.get(r['session'], '')), lfp_seconds=d,
                         labels='awake passive viewing (%s stimulus set), gray-screen spontaneous blocks inside; '
                                'running speed is in the session NWB (not downloaded)' % vcs.get(r['session'], '?'))
                rr['wake_passive'] = d if np.isfinite(d) else 0.0
            elif ds == 'allen_vbn':
                s = vbs.loc[r['session']] if r['session'] in vbs.index else None
                rr = row(dataset=ds, session=r['session'], insertion=r['insertion'], subject=r['subject'],
                         preparation='head-fixed on a running disc', anesthetic='none',
                         genotype=str(s['genotype']) if s is not None else '', lfp_seconds=np.nan,
                         labels='awake change-detection task (%s, %s images), then passive replay and receptive-field '
                                'mapping; abnormal histology: %s; abnormal activity: %s; LFP not downloaded' % (
                                    s['session_type'] if s is not None else '?',
                                    s['experience_level'] if s is not None else '?',
                                    s['abnormal_histology'] if s is not None else '?',
                                    s['abnormal_activity'] if s is not None else '?'))
            else:
                hits = glob.glob(os.path.join(RAW, 'dandi_000690', '*', '*ses-%s_probe-*_ecephys.nwb' % r['session']))
                d = np.nan
                for fp in hits:
                    d = lfp_seconds_nwb(fp)
                    break
                rr = row(dataset=ds, session=r['session'], insertion=r['insertion'], subject=r['subject'],
                         preparation='head-fixed on a running disc', anesthetic='none', genotype='',
                         lfp_seconds=d, labels='awake passive viewing (OpenScope Vision2Hippocampus stimuli)')
                rr['wake_passive'] = d if np.isfinite(d) else 0.0
            rows.append(rr)
    ins = sites[sites['dataset'] == 'stringer'][['insertion', 'session', 'subject']].drop_duplicates('insertion')
    for _, r in ins.iterrows():
        rows.append(row(dataset='stringer', session=r['session'], insertion=r['insertion'], subject=r['subject'],
                        preparation='head-fixed', anesthetic='none', genotype='', lfp_seconds=np.nan,
                        labels='awake spontaneous behavior, about 1 h; no LFP released'))
    return rows


# ---------------------------------------------------------------- Buzsaki
MAP = {'awake': 'wake_free', 'wake': 'wake_free', 'wakestate': 'wake_free', 'nrem': 'nrem', 'non-rem': 'nrem',
       'nremstate': 'nrem', 'rem': 'rem', 'remstate': 'rem', 'quiet': 'quiet_or_transition',
       'transit': 'quiet_or_transition', 'transition': 'quiet_or_transition'}


def buzsaki(sites):
    rows, ep = [], []
    pl = pd.read_parquet(os.path.join(RAW, 'buzsaki', 'plan.parquet'))
    pl['base'] = pl['path'].str.split('/').str[-1].str[:-4]
    for fp in sorted(glob.glob(os.path.join(RAW, 'buzsaki', 'dandi_*', '*', '*.nwb'))):
        did = fp.split('dandi_')[1][:6]
        base = os.path.basename(fp)[:-4]
        p = pl[pl['base'] == base]
        d = float(p['lfp_samples'].iloc[0] / p['lfp_rate'].iloc[0]) if len(p) else np.nan
        with h5py.File(fp, 'r') as h:
            sid = h['general/subject/subject_id'][()]
            sid = sid.decode() if isinstance(sid, bytes) else str(sid)
            gt = h['general/subject/genotype'][()] if 'genotype' in h['general/subject'] else b''
            gt = gt.decode() if isinstance(gt, bytes) else str(gt)
            g = None
            for k in ('processing/behavior/brain_states', 'processing/behavior/SleepStates'):
                if k in h:
                    g = h[k]
                    src = k.split('/')[-1]
                    break
            rr = row(dataset='buzsaki', session='DANDI %s %s' % (did, base), insertion='DANDI %s %s' % (did, base),
                     subject=sid, preparation='freely moving (home cage and maze)', anesthetic='none', genotype=gt,
                     lfp_seconds=d, labels='')
            if g is not None:
                lab = [x.decode() if isinstance(x, bytes) else str(x) for x in g['label'][()]]
                st, sp = g['start_time'][()], g['stop_time'][()]
                for a, b, l in zip(st, sp, lab):
                    s = MAP.get(l.lower().strip(), 'unlabelled')
                    rr[s] += float(b - a)
                    ep.append({'dataset': 'buzsaki', 'session': rr['session'], 'start': float(a), 'stop': float(b),
                               'state': s, 'source': 'lab scoring (%s: %s)' % (src, l)})
                rr['labels'] = 'the lab\'s own state scoring (%s), theta/delta and movement or SleepScoreMaster' % src
            else:
                rr['labels'] = 'no state scoring in the file'
            if 'intervals/epochs' in h:
                e = h['intervals/epochs']
                cols = [c for c in ('environment', 'behavioral_paradigm', 'task') if c in e]
                for i in range(len(e['start_time'])):
                    lab = ' / '.join((e[c][i].decode() if isinstance(e[c][i], bytes) else str(e[c][i])) for c in cols)
                    ep.append({'dataset': 'buzsaki', 'session': rr['session'], 'start': float(e['start_time'][i]),
                               'stop': float(e['stop_time'][i]), 'state': 'epoch: ' + lab, 'source': 'intervals/epochs'})
            if np.isfinite(d):
                rr['unlabelled'] += max(0.0, d - sum(rr[s] for s in STATES if s != 'unlabelled'))
        rows.append(rr)
    return rows, ep


def main():
    sites = pd.read_parquet(os.path.join(CAT, 'sites.parquet'),
                            columns=['dataset', 'insertion', 'session', 'subject', 'precision', 'in_hpf',
                                     'hpf_class', 'error_um'])
    rows, eps = [], []
    for fn in (ibl, steinmetz, buzsaki):
        r, e = fn(sites)
        rows += r
        eps += e
        log(fn.__name__, len(r), 'rows')
    rows += allen(sites)
    st = pd.DataFrame(rows)
    st['wake_seconds'] = st[['wake_task', 'wake_passive', 'wake_free']].sum(axis=1)
    st['sleep_seconds'] = st[['nrem', 'rem']].sum(axis=1)
    st.to_csv(os.path.join(CAT, 'states_by_session.csv'), index=False)
    pd.DataFrame(eps).to_parquet(os.path.join(CAT, 'state_epochs.parquet'), index=False)

    summ = st.groupby('dataset').agg(shanks=('insertion', 'nunique'),
                                     wake_h=('wake_seconds', lambda x: round(x.sum() / 3600, 1)),
                                     task_h=('wake_task', lambda x: round(x.sum() / 3600, 1)),
                                     passive_h=('wake_passive', lambda x: round(x.sum() / 3600, 1)),
                                     free_h=('wake_free', lambda x: round(x.sum() / 3600, 1)),
                                     nrem_h=('nrem', lambda x: round(x.sum() / 3600, 1)),
                                     rem_h=('rem', lambda x: round(x.sum() / 3600, 1)))
    print(summ.to_string())

    # the wake + Absolute model set: hippocampal shanks with LFP on disk
    from heatmap import held_insertions
    held = held_insertions()
    ins = sites.groupby(['dataset', 'insertion']).agg(
        subject=('subject', 'first'), precision=('precision', 'first'), error_um=('error_um', 'first'),
        n_hpf=('in_hpf', 'sum'),
        classes=('hpf_class', lambda s: ' '.join(sorted(set(x for x in s if x))))).reset_index()
    ins = ins[(ins['precision'] == 'Absolute') & (ins['n_hpf'] > 0)]
    ins['lfp_on_disk'] = [(d, i) in held for d, i in zip(ins['dataset'], ins['insertion'])]
    ins = ins.merge(st[['dataset', 'insertion', 'wake_task', 'wake_passive', 'wake_free', 'wake_seconds',
                        'sleep_seconds', 'preparation']], on=['dataset', 'insertion'], how='left')
    ins['crosses_ca1_and_dg'] = ins['classes'].str.contains('CA1') & ins['classes'].str.contains('DG')
    ins.to_csv(os.path.join(CAT, 'model_set_wake_absolute.csv'), index=False)
    m = ins[ins['lfp_on_disk']]
    print('wake + Absolute, hippocampal, LFP on disk: %d shanks, %d animals, %.0f wake hours; %d cross CA1 and DG' % (
        len(m), m.groupby(['dataset', 'subject']).ngroups, m['wake_seconds'].sum() / 3600,
        int(m['crosses_ca1_and_dg'].sum())))
    print(m.groupby('dataset').agg(shanks=('insertion', 'size'), animals=('subject', 'nunique'),
                                   wake_h=('wake_seconds', lambda x: round(x.sum() / 3600, 1)),
                                   ca1_dg=('crosses_ca1_and_dg', 'sum')).to_string())


if __name__ == '__main__':
    main()
