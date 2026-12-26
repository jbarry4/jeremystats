# -*- coding: utf-8 -*-
"""Place the Buzsaki Lab mouse recordings in Allen CCFv3 ("About" precision).

    python -I buzsaki_place.py

Neither the NWB files nor the lab databank carry per-animal coordinates, so
each session is placed from what its paper states, with depth set by the
session's own physiology:

  000003 Senzai & Buzsaki 2017 (Neuron 93:691, Methods): probe centre at
         AP -1.9 mm, ML -1.6 (7 mice) or -1.2 mm (8 mice) from bregma;
         6 or 8 shanks 200 um apart, sites 20 um apart; shanks parallel to
         the long axis in 6 mice and transverse in 9 (which mouse is which
         is in Table S1, not read). "The probes were slowly lowered until
         reaching the dentate hilus, characterized by the positive amplitude
         of DS2." Depth anchor: the electrode the file flags as
         hilus_reference sits in the hilus (DG-po).
  000552 Huszar et al. 2022 (Nat Neurosci 25:1201, Methods): craniotomy at
         AP -2.0, ML 1.7 mm; probe at 45 degrees to the AP axis; about half
         the mice in each hemisphere (which is in Supplementary Table 1, not
         read). Depth anchor: the channel with the most 130-200 Hz ripple
         power sits in CA1 stratum pyramidale.
  000568 Valero et al. 2022 (Science 375:570; the NWB device description):
         "Implanted over the dorsal right hippocampus (antero-posterior
         2.0 mm, mediolateral 1.5 mm, dorsoventral 0.6 mm) and advanced to
         the CA1 pyramidal layer." Same ripple anchor.

Bregma to CCF uses IBL's landmark (ML 5739, AP 5400, DV 332 um). Unknowns
are resolved by a stated choice: ML -1.4 mm (the midpoint) for Senzai,
shank rows laid out transverse (medio-lateral) for Senzai and Valero, and
Huszar's unknown hemisphere drawn on the right. Stratum pyramidale is put
125 um below CA1's dorsal border in the atlas (alveus and oriens above it).
"""
import glob
import os
import sys

import h5py
import numpy as np
import pandas as pd
from scipy.signal import butter, sosfiltfilt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import atlas as atlasmod  # noqa: E402
from nwb_electrodes import electrodes  # noqa: E402

ROOT = r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data'
B = os.path.join(ROOT, 'raw', 'buzsaki')
BREGMA = {'lr': 5739.0, 'ap': 5400.0, 'dv': 332.0}
SP_BELOW_CA1_TOP = 125.0

PAPER = {
    '000003': {'ap': -1.9, 'ml': -1.4, 'angle': 90.0, 'anchor': 'hilus',
               'basis': 'Senzai & Buzsaki 2017 Methods: probe centre AP -1.9, ML -1.6 or -1.2 mm (midpoint used), '
                        'shank row orientation per mouse not read (drawn transverse); depth from the electrode the file '
                        'flags as hilus reference, put in the atlas hilus (DG-po)'},
    '000552': {'ap': -2.0, 'ml': 1.7, 'angle': 45.0, 'anchor': 'ripple',
               'basis': 'Huszar et al. 2022 Methods: craniotomy AP -2.0, ML 1.7 mm, probe at 45 degrees to the AP axis, '
                        'hemisphere per mouse not read (drawn right); depth from the channel with the most 130-200 Hz '
                        'ripple power, put in CA1 stratum pyramidale'},
    '000568': {'ap': -2.0, 'ml': 1.5, 'angle': 90.0, 'anchor': 'ripple',
               'basis': 'Valero et al. 2022 (NWB device description): dorsal right hippocampus AP 2.0, ML 1.5 mm, '
                        'advanced to the CA1 pyramidal layer; shank row orientation not stated (drawn transverse); depth '
                        'from the channel with the most 130-200 Hz ripple power, put in CA1 stratum pyramidale'},
}


def lfp_of(h):
    pe = h['processing/ecephys']
    for k in pe.keys():
        if k.lower() == 'lfp':
            g = pe[k]
            for k2 in g.keys():
                if isinstance(g[k2], h5py.Group) and 'data' in g[k2]:
                    d = g[k2]['data']
                    rate = g[k2]['starting_time'].attrs.get('rate') if 'starting_time' in g[k2] else 1250.0
                    return d, float(rate)
    raise KeyError('no LFP')


def ripple_power(h, minutes=8.0):
    d, fs = lfp_of(h)
    n = d.shape[0]
    a = int(min(n * 0.3, 30 * 60 * fs))
    b = int(min(n, a + minutes * 60 * fs))
    x = d[a:b, :].astype(np.float32)
    sos = butter(4, [130, 200], btype='band', fs=fs, output='sos')
    y = sosfiltfilt(sos, x - x.mean(0), axis=0)
    return (y ** 2).mean(0)


def column_depths(A, ap, lr):
    """Atlas class along a vertical line at (ap, lr), 25 um steps from the surface."""
    dv = np.arange(0, 8000, 25.0)
    ids = A.ids_at(np.full(dv.shape, ap), dv, np.full(dv.shape, lr))
    return dv, A.cls_index(ids)


def target_dv(A, ap, lr, kind):
    ci = {c: i for i, c in enumerate(A.cls_names)}
    for dx in [0, 100, -100, 200, -200, 300, -300, 400, -400, 500, -500, 600, -600, 700, -700, 800, -800]:
        dv, cl = column_depths(A, ap, lr + dx)
        if kind == 'hilus':
            hit = np.where(cl == ci['DG-po'])[0]
            if len(hit):
                run = [hit[0]]
                for i in hit[1:]:
                    if i == run[-1] + 1:
                        run.append(i)
                    else:
                        break
                return float(dv[run].mean()), dx
        else:
            hit = np.where(cl == ci['CA1'])[0]
            if len(hit):
                return float(dv[hit[0]] + SP_BELOW_CA1_TOP), dx
    return np.nan, None


def place_session(A, did, fp):
    P = PAPER[did]
    with h5py.File(fp, 'r') as h:
        e = electrodes(h).reset_index(drop=True)
        subj = h['general/subject/subject_id'][()]
        subj = subj.decode() if isinstance(subj, bytes) else str(subj)
        if did == '000003':
            e['shank_i'] = e['group_name'].str.extract(r'(\d+)')[0].astype(int)
            e['site'] = pd.to_numeric(e['shank_electrode_number'], errors='coerce')
            nsite = e.groupby('shank_i')['site'].transform('max') + 1
            real = nsite >= 8  # channel groups 7/8 of the .xml are not probe shanks
            e = e[real].copy()
            e['x_um'] = (e['shank_i'] - 1) * 200.0
            e['y_um'] = -20.0 * e['site']  # site 0 at the top, 20 um steps down (stated spacing)
            flag = pd.to_numeric(e['hilus_reference'], errors='coerce').fillna(0).astype(bool)
            if flag.any():
                anc = e[flag].iloc[0]
                how = 'hilus_reference electrode (%s site %d)' % (anc['group_name'], anc['site'])
            else:
                anc = e.sort_values('y_um').iloc[0]
                how = 'no hilus_reference flag; deepest site used'
        else:
            sh = 'shank' if 'shank' in e else 'group_name'
            e['shank_i'] = e[sh].astype(str)
            if 'rel_x' in e and 'rel_y' in e:
                e['x_um'] = pd.to_numeric(e['rel_x'], errors='coerce')
                e['y_um'] = pd.to_numeric(e['rel_y'], errors='coerce')
                geo = ''
            else:  # no site geometry in this file: shanks 200 um apart, sites 20 um apart (assumed)
                k = e['shank_i'].str.extract(r'(\d+)')[0].astype(float).fillna(0)
                e['x_um'] = k * 200.0
                e['y_um'] = -20.0 * e.groupby('shank_i').cumcount()
                geo = '; site geometry not in the file, 200 um shanks and 20 um sites assumed'
            pw = ripple_power(h)
            pw = pd.Series(pw[:len(e)], index=e.index)
            if 'bad_channel' in e:
                pw[e['bad_channel'].astype(str).str.lower().isin(['true', '1'])] = 0
            anc = e.loc[pw.idxmax()]
            how = 'most ripple power (%s, %d um)%s' % (anc['shank_i'], anc['y_um'], geo)
    # shank row direction in the horizontal plane: angle from the AP axis
    th = np.deg2rad(P['angle'])
    x0 = e['x_um'] - e['x_um'].mean()
    side = 1.0 if P['ml'] > 0 else -1.0
    ap_c = BREGMA['ap'] - P['ap'] * 1000.0      # AP -1.9 mm -> 7300 um
    lr_c = BREGMA['lr'] + P['ml'] * 1000.0
    e['ap'] = ap_c + x0 * np.cos(th)
    e['lr'] = lr_c + side * x0 * np.sin(th)
    a_ap = float(e.loc[anc.name, 'ap']) if anc.name in e.index else ap_c
    a_lr = float(e.loc[anc.name, 'lr']) if anc.name in e.index else lr_c
    tdv, dx = target_dv(A, a_ap, a_lr, P['anchor'])
    if not np.isfinite(tdv):
        raise RuntimeError('no %s within 800 um of the anchor column' % P['anchor'])
    e['dv'] = tdv - (e['y_um'] - float(anc['y_um']))  # y grows upward on the probe
    out = pd.DataFrame({
        'dataset': 'buzsaki', 'dandiset': did, 'subject': subj,
        'session': os.path.basename(fp)[:-4], 'insertion': os.path.basename(fp)[:-4],
        'channel': e.index.values, 'ap': e['ap'].values, 'dv': e['dv'].values, 'lr': e['lr'].values,
        'src_acronym': e['location'].astype(str).values if 'location' in e else '',
        'axial_um': -e['y_um'].values, 'anchor': how, 'anchor_dx_um': dx,
        'basis': P['basis']})
    return out


def main():
    A = atlasmod.Atlas()
    rows = []
    for did in PAPER:
        for fp in sorted(glob.glob(os.path.join(B, 'dandi_' + did, '*', '*.nwb'))):
            try:
                o = place_session(A, did, fp)
                rows.append(o)
                print(did, os.path.basename(fp)[:48], len(o), o['anchor'].iloc[0], 'shift', o['anchor_dx_um'].iloc[0],
                      flush=True)
            except Exception as ex:  # noqa: BLE001
                print(did, os.path.basename(fp), 'FAILED', repr(ex), flush=True)
    df = pd.concat(rows, ignore_index=True)
    df.to_parquet(os.path.join(B, 'placements.parquet'), index=False)
    ids = A.ids_at(df['ap'].values, df['dv'].values, df['lr'].values)
    df['cls'] = [A.cls_names[c] if c >= 0 else A.acronym(s) for c, s in zip(A.cls_index(ids), ids)]
    print(df.groupby('dandiset')['cls'].value_counts().groupby(level=0).head(6))


if __name__ == '__main__':
    main()
