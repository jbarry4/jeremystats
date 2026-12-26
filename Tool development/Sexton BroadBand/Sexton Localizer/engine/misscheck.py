# -*- coding: utf-8 -*-
"""Hit or Miss for dentate-spike work (2026-12-17): does this recording show dentate spikes with a sink on both blades,
the way the lab's curated DS work needs them?

The lab's DS sheet calls a recording a "Miss" when the DS analysis fails on it: no DSs ("No DSs detected in the whole
recording"), too few for a mean CSD, or a CSD with only the top blade ("only the top blade", "no bottom blade sink").
This check reads the same thing from the Localizer's own dentate-spike reading (v3/sexton/dsblades.py), made stricter
in two ways that the reading needs before its "both blades" can carry a verdict (on our 24 curated WT it said "both"
on every recording, v3/LAB_TRACK.md):

  1. A blade's sink must belong to the event. The DS-triggered CSD (+-80 ms around each event the reading kept) has
     the same rows' activity 50-80 ms away subtracted, so a standing pattern (a noisy contact, a stripe) is not a sink.
  2. A blade's sink must lie 3 to 25 contacts (60-500 um) from the source and off the two end contacts at either end.
     The second difference down the probe puts a negative side lobe beside any peaked potential, so the contacts next
     to the source say nothing about a blade, and the CSD at the probe's ends is not measured. 500 um is the reach
     the reading already uses for DS1 / DS2; where the blades sit far apart (m22: sinks 480 um apart, a granule-layer
     source on each blade), the reading's 300 um from the stronger source does not reach the other blade.

Everything else is the reading's own test: a sink is at least 25% as deep as the source is tall (after a light
smoothing), and two blades need each sink at least 35% as deep as the other.

  Hit   sinks on both sides of the source pass;
  Miss  otherwise: no reading, or a sink on one side only.
'weak' marks a Hit whose weaker sink is under half the source (shown as borderline; it does not change the verdict).

Set on the 12 PTEN WT baselines (8 Hits, 4 Misses on the sheet) before any CNO day, PTEN KO, DKO or KCNT1 reading
was looked at (v3/STATUS.md, 2026-12-17). Nothing is fitted; one choice was made on those 12: the reach went from 300
to 500 um after m22. On them it agrees with the sheet 12 of 12 on the Localizer's own sample, and 10 of 12 on a second
sample of the same recordings (the Sexton store's windows): there m24 and m46, both Misses, show a sink below too.
A borderline Miss can depend on which minutes are read.
"""
import json
import os

import numpy as np
from scipy.ndimage import gaussian_filter1d

HALF_S = 0.080      # the window read around each event
PEAK_S = 0.002      # the event's own moment: +-2 ms
BASE_S = (0.050, 0.080)  # the same rows' activity away from the event
GAP_ROWS = 3        # contacts beside the source that cannot show a blade
REACH_UM = 500.0    # how far from the source a blade's sink may sit (the reading's DS1/DS2 reach)
EDGE_ROWS = 2       # contacts at each end of the probe where no sink is read
SINK = 0.25         # a sink is at least this deep, relative to the source (the reading's own threshold)
BALANCE = 0.35      # two blades: each sink at least this deep relative to the other (the reading's own threshold)
FS = 1250.0


def triggered_csd(shard_dir, events, median=False):
    """Mean CSD (rows x time) around the events, and the time axis in seconds. median=True (not the frozen check): the
    median event instead of the mean, so a few huge artifacts cannot make the pattern."""
    from sexton import dsblades as B
    with open(os.path.join(shard_dir, 'meta.json')) as f:
        meta = json.load(f)
    lfp = np.load(os.path.join(shard_dir, 'win_lfp.npy'), mmap_mode='r')
    rz = np.load(os.path.join(shard_dir, 'rows.npz'))
    bad = np.asarray(rz['bad'], bool)
    depth = np.asarray(rz['depth_um'], float)
    pitch = float(np.median(np.diff(depth))) if len(depth) > 1 else 20.0
    scale = float(meta.get('lfp_scale_v', 2.5e-7)) * 1e6
    h = int(round(HALF_S * FS))
    acc = [np.asarray(lfp[w, :, s - h:s + h + 1], float) * scale for w, s in events
           if s - h >= 0 and s + h < lfp.shape[2]]
    if not acc:
        return None, None, pitch, 0
    V = np.median(acc, 0) if median else np.mean(acc, 0)
    C = B.csd(V, pitch, bad)
    t = np.arange(-h, h + 1) / FS
    return C, t, pitch, len(acc)


def check(shard_dir, ds, screen=False):
    """The verdict for one recording from its shard and its dentate-spike reading (the localization's 'ds').
    screen=True (not the frozen check; added 12-17 after the test): the median event, not the mean. In KCNT1 m894 s1
    some 'events' are the onsets of a jump of about 3 mV on every contact that stays, a few of them enough to make
    the mean."""
    out = {'verdict': 'Miss', 'n_events': int((ds or {}).get('n_events') or 0)}
    if not ds or not ds.get('ok') or not ds.get('events'):
        out['why'] = 'no dentate-spike reading (%s)' % ((ds or {}).get('why') or 'none found')
        return out
    events = ds['events']
    C, t, pitch, n = triggered_csd(shard_dir, events, median=screen)
    if C is None:
        out['why'] = 'no event far enough from a window edge'
        return out
    G = C.shape[0]
    pk = np.abs(t) <= PEAK_S + 1e-9
    bs = (np.abs(t) >= BASE_S[0] - 1e-9) & (np.abs(t) <= BASE_S[1] + 1e-9)
    prof = C[:, pk].mean(1) - C[:, bs].mean(1)  # the part of the CSD that belongs to the event
    m = gaussian_filter1d(prof, 0.7)
    s0 = int(ds.get('source') if ds.get('source') is not None else ds.get('row'))
    lo_, hi_ = max(0, s0 - 3), min(G, s0 + 4)
    src = int(lo_ + np.argmax(m[lo_:hi_]))  # the source of the event-locked CSD near the reading's own
    if m[src] <= 0:
        out['why'] = 'no event-locked source where the reading put one'
        return out
    m = m / m[src]
    reach = int(round(REACH_UM / pitch))
    up = np.arange(max(EDGE_ROWS, src - reach), src - GAP_ROWS + 1)
    dn = np.arange(src + GAP_ROWS, min(G - EDGE_ROWS, src + reach + 1))
    su = int(up[np.argmin(m[up])]) if len(up) else None
    sl = int(dn[np.argmin(m[dn])]) if len(dn) else None
    du = float(m[su]) if su is not None else None
    dl = float(m[sl]) if sl is not None else None
    ok_u = du is not None and du <= -SINK
    ok_l = dl is not None and dl <= -SINK
    two = ok_u and ok_l and dl <= BALANCE * du and du <= BALANCE * dl
    out.update({'source': src, 'sink_up': su if ok_u else None, 'sink_lo': sl if ok_l else None,
                'depth_up': du, 'depth_lo': dl, 'events_used': n, 'profile': [float(x) for x in m]})
    if two:
        out['verdict'] = 'Hit'
        out['weak'] = bool(max(du, dl) > -0.5)
        out['why'] = ('dentate spikes with a sink on both blades (contacts %d and %d, %d um apart; the source at contact '
                      '%d)%s' % (su + 1, sl + 1, int(round((sl - su) * pitch)), src + 1,
                                 '; the weaker sink is under half the source' if out['weak'] else ''))
    elif ok_u and ok_l:
        out['why'] = ('sinks on both sides, but one is much weaker than the other (%.2f vs %.2f of the source): one '
                      'blade read cleanly' % (du, dl))
    elif ok_u:
        out['why'] = 'a sink above the source only (contact %d): the top blade only' % (su + 1)
    elif ok_l:
        out['why'] = 'a sink below the source only (contact %d): the lower blade only' % (sl + 1)
    else:
        out['why'] = 'no event-locked sink 60-500 um from the source on either side'
    out['why'] += ' [%d DS-shaped events]' % out['n_events']
    return out
