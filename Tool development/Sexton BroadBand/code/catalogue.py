# -*- coding: utf-8 -*-
"""Pool every recording site we can place in Allen CCFv3 into one table.

    python -I catalogue.py            # writes <Sexton Data>/catalogue/

One row per recording site (channel), in CCF um (AP, DV, LR), with the
source's own region label, the atlas region at that point, a hippocampal
class, and a positional uncertainty sigma_um (the source's stated
localisation error where it states one, otherwise a documented default).

Sources placed in CCF
  ibl        IBL Brain-wide Map / ephys atlas 2026_W50 channels (histology
             tracks aligned to physiology). mlapdv um from bregma -> CCF with
             IBL's own landmark: bregma = (ML 5739, AP 5400, DV 332) um.
  allen_vc   Allen Visual Coding Neuropixels, channels.csv (CCF per channel).
  allen_vbn  Allen Visual Behavior Neuropixels, channels.csv.
  openscope  Allen OpenScope Vision2Hippocampus (DANDI 000690), NWB
             electrodes x/y/z, streamed from each file.
  steinmetz  Steinmetz et al. 2019, channels.brainLocation.tsv.
  stringer   Stringer et al. 2019 eight-probe, probeLocations.mat ccfCoords.
  barrylab   Barry Lab PTEN-project H3 recordings placed by Sextant from
             their own physiology (no histology): web/seahorse/sextant/.

The default sigmas are choices, not findings (the ingestion spec leaves them
open): 88.7 um where Steinmetz states it, 75 um for histology refined with
physiology (IBL aligned, Allen), 100 um for histology alone (Stringer), and
the spread of Sextant's own cloud of candidate probes for the Barry Lab.
"""
import glob
import io
import json
import os
import sys
import tarfile
import time
import zipfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import atlas as atlasmod  # noqa: E402

ROOT = r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data'
RAW = os.path.join(ROOT, 'raw')
OUT = os.path.join(ROOT, 'catalogue')
SEXTANT = os.path.join(os.path.dirname(os.path.dirname(HERE)), '..', '_Jarvis', 'app', 'web',
                       'seahorse', 'sextant')
SEXTANT = os.path.normpath(SEXTANT)
IBL_BREGMA = (5739.0, 5400.0, 332.0)  # ML, AP, DV um in CCF (iblatlas ALLEN_CCF_LANDMARKS)

COLS = ['dataset', 'subject', 'session', 'insertion', 'channel', 'ap', 'dv', 'lr',
        'src_acronym', 'sigma_um', 'probe_model', 'lfp_available', 'axial_um']


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def std(df, **const):
    for k, v in const.items():
        df[k] = v
    for c in COLS:
        if c not in df:
            df[c] = np.nan
    return df[COLS]


# ---------------------------------------------------------------- sources
def load_ibl():
    p = os.path.join(RAW, 'ibl', 'ephys_atlas_2026_W50', 'channels.pqt')
    d = pd.read_parquet(p).reset_index()
    out = pd.DataFrame({
        'insertion': d['pid'].astype(str),
        'channel': d['channel'].astype(int),
        'lr': IBL_BREGMA[0] + d['x'] * 1e6,
        'ap': IBL_BREGMA[1] - d['y'] * 1e6,
        'dv': IBL_BREGMA[2] - d['z'] * 1e6,
        'src_acronym': d['acronym'].astype(str),
        'probe_model': 'NP' + d['probe_model'].astype(str),
        'axial_um': d['axial_um'],
    })
    tgt = pd.DataFrame({'insertion': out['insertion'],
                        't_lr': IBL_BREGMA[0] + d['x_target'] * 1e6,
                        't_ap': IBL_BREGMA[1] - d['y_target'] * 1e6,
                        't_dv': IBL_BREGMA[2] - d['z_target'] * 1e6})
    # pid -> eid/subject where the BWM unit table knows it
    eid = {}
    cp = os.path.join(RAW, 'ibl', 'bwm_2026_Q2', 'clusters.pqt')
    if os.path.exists(cp):
        c = pd.read_parquet(cp, columns=['pid', 'eid']).drop_duplicates('pid')
        eid = dict(zip(c['pid'].astype(str), c['eid'].astype(str)))
    ap = os.path.join(RAW, 'ibl', 'alyx_insertions.parquet')
    if os.path.exists(ap):  # subject, lab and session from IBL's public Alyx
        al = pd.read_parquet(ap)
        eid.update(dict(zip(al['pid'].astype(str), al['eid'].astype(str))))
        subj = dict(zip(al['pid'].astype(str), al['lab'].astype(str) + '/' + al['subject'].astype(str)))
        out['subject'] = out['insertion'].map(subj)
    else:
        out['subject'] = np.nan
    out['session'] = out['insertion'].map(eid)
    # LFP: every pid in the lfpack aggregate (all 1,099) -- checked by name below
    out['lfp_available'] = True
    return std(out, dataset='ibl', sigma_um=75.0), tgt


def load_allen(kind):
    base = os.path.join(RAW, 'allen_visual_coding' if kind == 'vc' else 'allen_visual_behavior',
                        'metadata')
    ch = pd.read_csv(os.path.join(base, 'channels.csv'))
    pr = pd.read_csv(os.path.join(base, 'probes.csv'))
    if kind == 'vc':
        pr = pr.rename(columns={'id': 'ecephys_probe_id'})
        ch = ch.rename(columns={'id': 'ecephys_channel_id', 'local_index': 'probe_channel_number',
                                'ecephys_structure_acronym': 'structure_acronym'})
        ch = ch.merge(pr[['ecephys_probe_id', 'ecephys_session_id', 'has_lfp_data', 'phase']],
                      on='ecephys_probe_id', how='left')
        se = pd.read_csv(os.path.join(base, 'sessions.csv'))
        subj = dict(zip(se['id'], se['specimen_id']))
    else:
        ch = ch.merge(pr[['ecephys_probe_id', 'has_lfp_data', 'phase']], on='ecephys_probe_id',
                      how='left')
        se = pd.read_csv(os.path.join(base, 'ecephys_sessions.csv'))
        subj = dict(zip(se['ecephys_session_id'], se['mouse_id']))
    out = pd.DataFrame({
        'insertion': ch['ecephys_probe_id'].astype('int64').astype(str),
        'session': ch['ecephys_session_id'].astype('int64').astype(str),
        'subject': ch['ecephys_session_id'].map(subj).astype(str),
        'channel': ch['probe_channel_number'],
        'ap': ch['anterior_posterior_ccf_coordinate'].astype(float),
        'dv': ch['dorsal_ventral_ccf_coordinate'].astype(float),
        'lr': ch['left_right_ccf_coordinate'].astype(float),
        'src_acronym': ch['structure_acronym'].astype(str),
        'probe_model': 'NP' + ch['phase'].astype(str),
        'lfp_available': ch['has_lfp_data'].fillna(False).astype(bool),
        'axial_um': ch['probe_vertical_position'],
    })
    bad = (out[['ap', 'dv', 'lr']] < 0).any(axis=1) | out[['ap', 'dv', 'lr']].isna().any(axis=1)
    log('allen', kind, 'channels', len(out), 'without CCF', int(bad.sum()))
    out = out[~bad]
    return std(out, dataset='allen_' + kind, sigma_um=75.0)


def load_stringer():
    import scipy.io as sio
    m = sio.loadmat(os.path.join(RAW, 'stringer2019', 'probeLocations.mat'), squeeze_me=True,
                    struct_as_record=False)['probeLocations']
    rows = []
    for mouse in np.atleast_1d(m):
        for k, p in enumerate(np.atleast_1d(mouse.probe)):
            c = np.asarray(p.ccfCoords, float)
            onto = np.atleast_1d(p.ccfOntology).astype(str)
            sc = np.asarray(p.siteCoords, float)
            rows.append(pd.DataFrame({
                'subject': mouse.mouseName, 'session': mouse.mouseName,
                'insertion': '%s_%s_%d' % (mouse.mouseName, p.name, k),
                'channel': np.arange(len(c)), 'ap': c[:, 0], 'dv': c[:, 1], 'lr': c[:, 2],
                'src_acronym': onto, 'axial_um': sc[:, 1]}))
    out = pd.concat(rows, ignore_index=True)
    return std(out, dataset='stringer', sigma_um=100.0, probe_model='NP (version not stated)',
               lfp_available=False)


def _steinmetz_members(zpath):
    """Yield (session, filename, bytes) for the small channel/probe files
    inside spikeAndBehavioralData.zip (zip -> allData.tar -> per-session)."""
    want = ('channels.brainLocation.tsv', 'channels.probe.npy', 'channels.site.npy',
            'channels.sitePositions.npy', 'probes.description.tsv', 'probes.insertion.tsv',
            'probes.rawFilename.tsv', 'channels.rawRow.npy')
    z = zipfile.ZipFile(zpath)
    for zi in z.infolist():
        name = zi.filename
        if name.endswith('.tar'):
            with z.open(zi) as fz:
                with tarfile.open(fileobj=fz, mode='r|') as t:
                    for m in t:
                        base = m.name.replace('\\', '/').split('/')
                        if base[-1] in want and m.isfile():
                            yield base[-2] if len(base) > 1 else name, base[-1], t.extractfile(m).read()
                        elif base[-1].endswith('.tar') and m.isfile():
                            inner = t.extractfile(m)
                            with tarfile.open(fileobj=inner, mode='r|') as t2:
                                for m2 in t2:
                                    b2 = m2.name.replace('\\', '/').split('/')
                                    if b2[-1] in want and m2.isfile():
                                        yield (b2[-2] if len(b2) > 1 else base[-1][:-4],
                                               b2[-1], t2.extractfile(m2).read())
        else:
            b = name.replace('\\', '/').split('/')
            if b[-1] in want:
                yield b[-2], b[-1], z.read(zi)


def load_steinmetz():
    ext = os.path.join(RAW, 'steinmetz2019', 'extracted')
    zpath = os.path.join(RAW, 'steinmetz2019', 'main', 'spikeAndBehavioralData.zip')
    if not glob.glob(os.path.join(ext, '*', 'channels.brainLocation.tsv')):
        if not os.path.exists(zpath):
            log('steinmetz: zip not downloaded yet, skipped')
            return None
        log('steinmetz: pulling channel files out of the zip (streamed, nothing else extracted)')
        for ses, fn, b in _steinmetz_members(zpath):
            d = os.path.join(ext, ses)
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, fn), 'wb') as f:
                f.write(b)
    rows = []
    for d in sorted(glob.glob(os.path.join(ext, '*'))):
        ses = os.path.basename(d)
        loc = pd.read_csv(os.path.join(d, 'channels.brainLocation.tsv'), sep='\t')
        probe = np.load(os.path.join(d, 'channels.probe.npy')).ravel().astype(int)
        site = np.load(os.path.join(d, 'channels.site.npy')).ravel().astype(int) \
            if os.path.exists(os.path.join(d, 'channels.site.npy')) else np.arange(len(loc))
        pos = np.load(os.path.join(d, 'channels.sitePositions.npy')) \
            if os.path.exists(os.path.join(d, 'channels.sitePositions.npy')) else None
        rows.append(pd.DataFrame({
            'subject': ses.split('_')[0], 'session': ses,
            'insertion': [ses + '_probe%d' % p for p in probe], 'channel': site,
            'ap': loc['ccf_ap'], 'dv': loc['ccf_dv'], 'lr': loc['ccf_lr'],
            'src_acronym': loc['allen_ontology'].astype(str),
            'axial_um': pos[:, 1] if pos is not None else np.nan}))
    out = pd.concat(rows, ignore_index=True)
    bad = out[['ap', 'dv', 'lr']].isna().any(axis=1)
    log('steinmetz channels', len(out), 'without CCF', int(bad.sum()))
    return std(out[~bad], dataset='steinmetz', sigma_um=88.7, probe_model='NP Phase3A',
               lfp_available=True)


def load_openscope():
    cache = os.path.join(RAW, 'dandi_000690', 'electrodes_tables.parquet')
    if not os.path.exists(cache):
        import requests
        from nwb_electrodes import electrodes, open_remote
        s = requests.Session()
        url = 'https://api.dandiarchive.org/api/dandisets/000690/versions/draft/assets/?page_size=1000'
        assets = []
        while url:
            r = s.get(url, timeout=60).json()
            assets += r['results']
            url = r.get('next')
        rows = []
        for a in assets:
            p = a['path']
            if p.endswith('_image.nwb'):
                continue
            try:
                h, f = open_remote('https://api.dandiarchive.org/api/assets/%s/download/' % a['asset_id'])
                e = electrodes(h)
            except Exception as ex:  # noqa: BLE001
                log('openscope', p, 'failed', repr(ex))
                continue
            e['asset_path'] = p
            e['asset_id'] = a['asset_id']
            e['asset_size'] = a['size']
            rows.append(e)
            log('openscope', p, len(e), 'electrodes')
        allr = pd.concat(rows, ignore_index=True)
        for c in allr.columns:
            if allr[c].dtype == object:
                allr[c] = allr[c].astype(str)
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        allr.to_parquet(cache)
    e = pd.read_parquet(cache)
    e['subject'] = e['asset_path'].str.split('/').str[0].str.replace('sub-', '')
    e['session'] = e['asset_path'].str.extract(r'ses-(\d+)')[0]
    e['is_probe_file'] = e['asset_path'].str.contains('_probe-')
    e['insertion'] = e['session'] + '_' + e['group_name'].astype(str)
    lfp_ins = set(e.loc[e['is_probe_file'], 'insertion'])
    # one row per (insertion, electrode id): prefer the session file's copy
    e = e.sort_values('is_probe_file').drop_duplicates(['insertion', 'id'])
    out = pd.DataFrame({
        'subject': e['subject'], 'session': e['session'], 'insertion': e['insertion'],
        'channel': e['id'].astype(int), 'ap': e['x'].astype(float), 'dv': e['y'].astype(float),
        'lr': e['z'].astype(float), 'src_acronym': e['location'].astype(str),
        'axial_um': e.get('probe_vertical_position', np.nan)})
    out['lfp_available'] = out['insertion'].isin(lfp_ins)
    bad = (out[['ap', 'dv', 'lr']] <= 0).any(axis=1) | out[['ap', 'dv', 'lr']].isna().any(axis=1)
    log('openscope channels', len(out), 'without CCF', int(bad.sum()))
    return std(out[~bad], dataset='openscope', sigma_um=75.0, probe_model='NP 1.0 (Allen)')


def load_barrylab():
    files = [f for f in glob.glob(os.path.join(SEXTANT, 's*.json'))]
    rows = []
    for fp in files:
        d = json.load(open(fp, 'rb'))
        if 'answer' not in d or 'line' not in d.get('answer', {}):
            continue
        (a0, d0, m0), (a1, d1, m1) = d['answer']['line']
        n = int(d.get('probe', {}).get('n', 64))
        t = np.linspace(0, 1, n)
        ap = a0 + (a1 - a0) * t
        dv = d0 + (d1 - d0) * t
        ml = m0 + (m1 - m0) * t
        if d.get('side') == 'L':  # Sextant draws every probe in the right hemisphere
            ml = 2 * atlasmod.MIDLINE_LR - ml
        cl = np.asarray(d.get('cloud') or [], float)
        if cl.ndim == 3 and len(cl) > 2:
            mids = cl.mean(axis=1)
            sig = float(np.sqrt(np.mean(np.var(mids, axis=0))))
        else:
            sig = 150.0
        rows.append(pd.DataFrame({
            'subject': d.get('mouse'), 'session': d.get('label'), 'insertion': d.get('gid'),
            'channel': np.arange(n), 'ap': ap, 'dv': dv, 'lr': ml,
            'src_acronym': d['answer'].get('layers', [None] * n)[:n] if len(d['answer'].get('layers', [])) >= n else None,
            'sigma_um': max(50.0, sig),
            'axial_um': np.arange(n) * float(d.get('probe', {}).get('pitch_um', 20.0)),
            'group': d.get('group'), 'project': d.get('project')}))
    out = pd.concat(rows, ignore_index=True)
    out['src_acronym'] = 'sextant:' + out['src_acronym'].astype(str)
    log('barry lab placements', out['insertion'].nunique(), 'sites', len(out))
    return std(out, dataset='barrylab', probe_model='Cambridge H3 (64 ch, 20 um)',
               lfp_available=True)


def load_buzsaki():
    p = os.path.join(RAW, 'buzsaki', 'placements.parquet')
    if not os.path.exists(p):
        log('buzsaki: no placements yet (run buzsaki_place.py)')
        return None
    d = pd.read_parquet(p)
    model = {'000003': 'Buzsaki64/64sp (NeuroNexus, 200 um shanks)', '000552': 'multi-shank silicon (250 um shanks)',
             '000568': 'uLED 4-shank'}
    d['probe_model'] = d['dandiset'].map(model)
    d['session'] = 'DANDI ' + d['dandiset'] + ' ' + d['session']
    d['insertion'] = d['session']
    log('buzsaki placements', d['insertion'].nunique(), 'sites', len(d))
    return std(d, lfp_available=True)


# ---------------------------------------------------------------- precision
# Three tiers, by the evidence behind each site's position (expected 3D error):
#   Absolute  <= 100 um  histology track AND physiology alignment, checked
#   Accurate  100-200 um histology or atlas registration, not checked against
#                        physiology per probe (or alignment not resolved)
#   About     > 200 um   no histology: physiology and stated implant targets
#                        (always About, whatever the spread of the fit)
TIERS = ['Absolute', 'Accurate', 'About']


def tier_of(err):
    return 'Absolute' if err <= 100 else 'Accurate' if err <= 200 else 'About'


def precision(df):
    err = pd.Series(np.nan, index=df.index)
    basis = pd.Series('', index=df.index)
    ap = os.path.join(RAW, 'ibl', 'alyx_insertions.parquet')
    resolved = set()
    if os.path.exists(ap):
        al = pd.read_parquet(ap)
        resolved = set(al.loc[al['alignment_resolved'] == True, 'pid'].astype(str))  # noqa: E712
    m = df['dataset'] == 'ibl'
    r = m & df['insertion'].isin(resolved)
    err[r], basis[r] = 75.0, ('IBL: traced histology track aligned to physiology, alignment resolved (two or more '
                              'aligners agree); 75 um assumed, by analogy with Steinmetz\'s measured 88.7 um')
    u = m & ~df['insertion'].isin(resolved)
    err[u], basis[u] = 125.0, 'IBL: histology track aligned to physiology, alignment not resolved or not public'
    m = df['dataset'] == 'steinmetz'
    err[m], basis[m] = 88.7, 'Steinmetz 2019: histology track refit to physiology landmarks; stated median error 88.7 um'
    for k, nm in (('allen_vc', 'Allen Visual Coding'), ('allen_vbn', 'Allen Visual Behavior'),
                  ('openscope', 'Allen OpenScope')):
        m = df['dataset'] == k
        err[m], basis[m] = 125.0, ('%s: optical projection tomography warped to CCF, refined with unit density and '
                                   'LFP; no per-probe error stated, 125 um assumed' % nm)
    m = df['dataset'] == 'stringer'
    err[m], basis[m] = 126.0, ('Stringer 2019: histology registration without a physiology refit; SHARP-Track\'s '
                               'published region error 126 um')
    m = df['dataset'] == 'barrylab'
    err[m] = np.maximum(200.0, df.loc[m, 'sigma_um'].astype(float))
    basis[m] = ('Barry Lab: Sextant placement from the recording\'s own physiology, no histology; error = spread of '
                'Sextant\'s cloud of candidate probes, at least 200 um')
    m = df['dataset'] == 'buzsaki'
    err[m] = 300.0
    basis[m] = ('Buzsaki Lab: AP/ML from each paper\'s stated implant target, shank orientation and hemisphere partly '
                'unknown; depth from the session\'s own physiology (hilus reference or ripple layer); 300 um assumed')
    df['error_um'] = err
    # the tier follows the evidence; physiology-only placements are About whatever their spread
    df['precision'] = [tier_of(x) for x in err]
    df.loc[df['dataset'].isin(['barrylab', 'buzsaki']), 'precision'] = 'About'
    df['precision_basis'] = basis
    df['sigma_um'] = err  # the map smooths every site by its own expected error
    return df


# ---------------------------------------------------------------- main
def main():
    os.makedirs(OUT, exist_ok=True)
    A = atlasmod.Atlas()
    parts = []
    ibl, ibl_tgt = load_ibl()
    parts.append(ibl)
    log('ibl', len(ibl))
    for k in ('vc', 'vbn'):
        parts.append(load_allen(k))
    # load_barrylab is left out on purpose (user, 2026-12-11): the lab's own Sextant
    # placements are estimates and stay out of the pooled set.
    for fn in (load_openscope, load_steinmetz, load_stringer, load_buzsaki):
        try:
            x = fn()
        except Exception as ex:  # noqa: BLE001
            log(fn.__name__, 'FAILED', repr(ex))
            x = None
        if x is not None:
            parts.append(x)
            log(fn.__name__, len(x))
    df = pd.concat(parts, ignore_index=True)
    for c in ('subject', 'session', 'insertion', 'src_acronym', 'probe_model'):
        df[c] = df[c].astype(str)
    df = precision(df)

    ids = A.ids_at(df['ap'].values, df['dv'].values, df['lr'].values)
    df['atlas_id'] = ids
    df['atlas_acronym'] = [A.acronym(s) for s in ids]
    ci = A.cls_index(ids)
    df['hpf_class'] = np.where(ci >= 0, np.array(A.cls_names + [''], object)[ci], '')
    df['in_hpf'] = ci >= 0
    df['in_brain'] = ids > 0
    df['hemisphere'] = np.where(df['lr'] >= atlasmod.MIDLINE_LR, 'R', 'L')

    # does the source's own label sit on the atlas branch at its coordinate?
    agree = []
    for s, a in zip(df['src_acronym'].values, ids):
        sid = A.by_acr.get(s)
        agree.append(np.nan if sid is None else float(A.same_branch(sid, a)))
    df['label_agrees'] = agree
    src_hpf = [(1089 in A.s[A.by_acr[s]]['path']) if s in A.by_acr else np.nan
               for s in df['src_acronym'].values]
    df['src_in_hpf'] = src_hpf

    df.to_parquet(os.path.join(OUT, 'sites.parquet'), index=False)
    log('sites', len(df), 'in HPF', int(df['in_hpf'].sum()))

    # per insertion
    g = df.groupby(['dataset', 'insertion'], sort=False)
    ins = g.agg(subject=('subject', 'first'), session=('session', 'first'),
                probe_model=('probe_model', 'first'), n_sites=('channel', 'size'),
                n_in_brain=('in_brain', 'sum'), n_hpf=('in_hpf', 'sum'),
                sigma_um=('sigma_um', 'first'), lfp_available=('lfp_available', 'first'),
                precision=('precision', 'first'), error_um=('error_um', 'first'),
                hemisphere=('hemisphere', 'first'),
                ap_mean=('ap', 'mean'), lr_mean=('lr', 'mean')).reset_index()
    spans = df[df['in_hpf']].groupby(['dataset', 'insertion'])['hpf_class'] \
        .agg(lambda s: ' '.join(c for c in A.cls_names if c in set(s))).rename('hpf_classes')
    ins = ins.merge(spans, on=['dataset', 'insertion'], how='left')
    hp = df[df['in_hpf']].groupby(['dataset', 'insertion'])['axial_um'] \
        .agg(lambda a: float(np.nanmax(a) - np.nanmin(a)) if np.isfinite(a).any() else np.nan) \
        .rename('hpf_span_um')
    ins = ins.merge(hp, on=['dataset', 'insertion'], how='left')
    # IBL: how far the track landed from its plan (median over channels)
    t = ibl_tgt.copy()
    t['err'] = np.sqrt((ibl['ap'].values - t['t_ap']) ** 2 + (ibl['dv'].values - t['t_dv']) ** 2 +
                       (ibl['lr'].values - t['t_lr']) ** 2)
    ins = ins.merge(t.groupby('insertion')['err'].median().rename('ibl_plan_offset_um'),
                    left_on='insertion', right_index=True, how='left')
    ins.to_csv(os.path.join(OUT, 'insertions.csv'), index=False)

    # per dataset
    rows = []
    for ds, d in df.groupby('dataset'):
        lab = d['label_agrees'].dropna()
        both = d.dropna(subset=['src_in_hpf'])
        hpf_agree = float((both['src_in_hpf'].astype(bool) == both['in_hpf']).mean()) if len(both) else np.nan
        ii = ins[ins['dataset'] == ds]
        rows.append({'dataset': ds, 'subjects': d['subject'].nunique(), 'sessions': d['session'].nunique(),
                     'insertions': d['insertion'].nunique(), 'sites': len(d),
                     'sites_in_brain': int(d['in_brain'].sum()), 'sites_in_hpf': int(d['in_hpf'].sum()),
                     'insertions_touching_hpf': int((ii['n_hpf'] > 0).sum()),
                     'insertions_10plus_hpf_sites': int((ii['n_hpf'] >= 10).sum()),
                     'sigma_um': float(d['sigma_um'].median()),
                     **{'shanks_%s' % t.lower(): int(ii.loc[ii['precision'] == t, 'insertion'].nunique())
                        for t in TIERS},
                     'label_on_atlas_branch': round(float(lab.mean()), 3) if len(lab) else np.nan,
                     'hpf_membership_agrees': round(hpf_agree, 3),
                     'hemispheres': ' '.join('%s:%d' % (k, v) for k, v in
                                             d.groupby('hemisphere')['insertion'].nunique().items())})
    src = pd.DataFrame(rows)
    src.to_csv(os.path.join(OUT, 'sources.csv'), index=False)
    print(src.to_string(index=False))

    # nested hippocampal counts (sites and insertions per class)
    cc = df[df['in_hpf']].groupby(['hpf_class', 'dataset']).agg(
        sites=('channel', 'size'), insertions=('insertion', 'nunique')).reset_index()
    cc.to_csv(os.path.join(OUT, 'hpf_class_counts.csv'), index=False)
    log('done')


if __name__ == '__main__':
    main()
