"""CA1, CLEAN (12-18). Step 1: measure. Find the CA1 sink on every event, and measure the candidate predictors.

  python ca1c_measure.py   -> data/ca1c_events.csv, %LOCALAPPDATA%/Jarvis/ied_forms/ca1c_maps.npz

DECIDED WITH THE USER BEFORE RUNNING (2026-12-18):
  * CA1 activity = a SINK in CA1 proper: oriens / pyramidale / radiatum. Lacunosum-moleculare is left out.
  * Every DS, BT and IED of the five IED+ recordings (m13, m28, m5, m34, m3).
  * Broadband signal ("open the filters").
  * The two DS2 blade sinks -- the perforant-path input from the entorhinal cortex, present on every DS, BT and
    IED -- have NOTHING to do with deciding whether CA1 is active. The CA1 sink gets its own threshold.
  * Statistics: every approach, side by side (pooled, within each mouse, mouse fixed effects).

HOW THE CA1 SINK IS SCORED. Against CA1's own background, contact by contact. For each recording and each
contact, the noise is the robust spread (1.4826 x MAD) of that contact's CSD over the quiet stretch before every
event (-100 to -50 ms), after the same +-3 ms smoothing the event is measured with. An event's CA1 score is its
deepest CA1 sink in units of that noise -- a z. It depends on nothing but CA1, it cancels the recording's gain,
and a threshold on it is a threshold you can see: the depth pictures are drawn in the same units.

Contacts that are bad, next to a bad contact (the interpolation bends the second difference there), or at the
probe's ends (no neighbour on one side) are not allowed to score.

THE PREDICTORS. The hypothesis is about the two DS2 sinks, so they are measured where the recording's own V puts
them (upper blade at u = 0, lower at u = 1, from iv1_vaxis.py's ruler) and each is divided by the same
recording's median dentate-spike value -- "larger than this mouse's own sink". The rest: the source between the
blades, the l-m sink, largest amplitude (Root Canal, also relative), fast power, half-width, class, and when in
the session. DS2 sinks are read on the 5-100 Hz band, as at the ICA stage they come from; CA1 on the broadband.

Reads %LOCALAPPDATA%/Jarvis/ied_forms/<lab>.npz, data/layers.json, data/iv1.json. No Jarvis import.
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.ndimage import uniform_filter1d

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                            # noqa: BLE001
    pass
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ied_forms")
LABS = ["m13", "m28", "m5", "m34", "m3"]
POS = {"ca1_so": 0, "ca1_sp": 1, "ca1_rad": 2, "ca1_sr": 2, "ca1_slm": 3, "dg_oml1": 4, "dg_mml1": 5,
       "dg_gcl1": 6, "hil": 7, "dg_gcl2": 8, "dg_mml2": 9, "dg_oml2": 10}
CA1_TOP = 2.5                    # oriens, pyramidale, radiatum: everything above lacunosum-moleculare
LM = (2.5, 3.5)
SMOOTH_MS = 3.0
WIN_LATE = (-5.0, 10.0)          # the wider look: current that reaches CA1 a few ms either side of the peak
TWIN = 40.0


def axis_of(labels):
    items = sorted((int(k), v) for k, v in labels.items())
    nums = [n for n, _ in items]
    labs = [v for _, v in items]
    runs, i = [], 0
    while i < len(items):
        j = i
        while j + 1 < len(items) and labs[j + 1] == labs[i]:
            j += 1
        runs.append((i, j, labs[i]))
        i = j + 1
    x = {}
    for a, b, name in runs:
        if name not in POS:
            continue
        p, n = POS[name], b - a + 1
        for k in range(a, b + 1):
            x[nums[k]] = p + (k - a + 0.5) / n - 0.5
    return x


def csd(V):
    C = np.full_like(V, np.nan)
    C[:, 1:-1] = -(V[:, :-2] - 2.0 * V[:, 1:-1] + V[:, 2:])
    C[:, 0], C[:, -1] = C[:, 1], C[:, -2]
    return C


def fill_bad(V, bad_idx):
    V = np.array(V, float)
    if not len(bad_idx):
        return V
    good = np.array([i for i in range(V.shape[1]) if i not in set(bad_idx)])
    for b in bad_idx:
        lo, hi = good[good < b], good[good > b]
        if lo.size and hi.size:
            a, c = lo[-1], hi[0]
            w = (b - a) / (c - a)
            V[:, b] = (1 - w) * V[:, a] + w * V[:, c]
        elif lo.size:
            V[:, b] = V[:, lo[-1]]
        else:
            V[:, b] = V[:, hi[0]]
    return V


LAYERS = json.load(open(os.path.join(DATA, "layers.json")))
MARKS = json.load(open(os.path.join(DATA, "iv1.json")))["marks"]
rows, maps = [], {}
for lab in LABS:
    z = np.load(os.path.join(READS, "%s.npz" % lab), allow_pickle=True)
    nums = list(z["nums"])
    xs = axis_of(LAYERS[lab]["labels"])
    xcon = np.array([xs.get(int(n), np.nan) for n in nums], float)
    ucon = np.asarray(MARKS[lab]["u_contacts"], float)
    bidx = sorted(nums.index(int(b)) for b in z["bad"] if int(b) in nums)
    fs = float(z["fs"])
    nT = z["band"].shape[2]
    t = (np.arange(nT) - nT // 2) / fs * 1000.0
    t0 = int(np.argmin(np.abs(t)))
    w = int(round(SMOOTH_MS * 1e-3 * fs)) * 2 + 1

    def smooth121(V):
        """The house 1-2-1 smoothing across contacts before the second difference (the Jeremy menu's j2_freq).
        A contact whose gain is a little off makes a sink-source-sink tripole centred on itself that tracks the
        LFP, so it looks event-locked whenever the LFP is big -- which is what put m28's top contact at the head
        of the first ranking. Smoothing first spreads that over its neighbours and it cancels."""
        S = V.copy()
        S[:, 1:-1] = (V[:, :-2] + 2.0 * V[:, 1:-1] + V[:, 2:]) / 4.0
        return S

    Cn = uniform_filter1d(csd(smooth121(fill_bad(z["notch"], bidx))), size=w, axis=-1, mode="nearest")
    Cb = uniform_filter1d(csd(smooth121(fill_bad(z["band"], bidx))), size=w, axis=-1, mode="nearest")
    kinds = z["kind"].astype(str)

    # EVENT-LOCKED, AGAINST A NULL MEASURED THE SAME WAY.
    # The score is the change at the event's peak from a local baseline just before it (-20 to -10 ms), so a
    # contact sitting offset for the whole window cancels. And the noise it is divided by is the SAME statistic
    # taken at quiet moments before the event -- the change at t_ref from t_ref-20..t_ref-10, for several t_ref
    # between -80 and -50 ms, over every event of the recording. Ongoing theta or a slow wave moves CA1 over 10 to
    # 20 ms just as much at those quiet moments, so it is in the null and cannot pass for event-locked current.
    def local(C, tref):
        k = int(np.argmin(np.abs(t - tref)))
        b = (t >= tref - 20) & (t <= tref - 10)
        return C[:, :, k] - np.nanmean(C[:, :, b], axis=2)

    NULL_T = (-80, -75, -70, -65, -60, -55, -50)
    Nn = np.concatenate([local(Cn, r) for r in NULL_T], axis=0)          # (events x null times) x contacts
    noise = 1.4826 * np.nanmedian(np.abs(Nn - np.nanmedian(Nn, axis=0)), axis=0)
    noise = np.where(noise > 0, noise, np.nan)
    pre = (t >= -20) & (t <= -10)
    Cn = Cn - np.nanmean(Cn[:, :, pre], axis=2, keepdims=True)
    Cb = Cb - np.nanmean(Cb[:, :, pre], axis=2, keepdims=True)
    near_bad = set()
    for b in bidx:
        near_bad |= {b - 1, b, b + 1}
    # two from each end: the 1-2-1 smoothing and the second difference both run short there
    usable = np.array([np.isfinite(xcon[i]) and i not in near_bad and 1 < i < len(nums) - 2
                       for i in range(len(nums))])
    ca1 = usable & (xcon < CA1_TOP)
    Z = Cn / noise[None, :, None]                           # every event in CA1-noise units; sink negative

    # the DS2 sinks where this recording's own V puts them, and the rest of the depth landmarks
    upc = usable & (np.abs(ucon) <= 0.2)
    loc = usable & (np.abs(ucon - 1.0) <= 0.2)
    src = usable & (ucon >= 0.35) & (ucon <= 0.65)
    lmc = usable & (xcon >= LM[0]) & (xcon < LM[1])
    late = (t >= WIN_LATE[0]) & (t <= WIN_LATE[1])
    for e in range(Cn.shape[0]):
        zc = -Z[e][ca1]                                    # sinks positive
        j = int(np.argmax(zc[:, t0]))
        jl = np.unravel_index(int(np.argmax(zc[:, late])), zc[:, late].shape)
        rows.append({
            "lab": lab, "i": e, "kind": kinds[e], "t_s": float(z["stamp_s"][e]),
            "amp": float(z["amp"][e]), "hf": float(z["hf"][e]), "hw": float(z["hw"][e]),
            "ca1_z": float(zc[j, t0]),                                        # at the event's peak
            "ca1_anat": float(xcon[ca1][j]),
            "ca1_z_late": float(zc[:, late].max()),
            "ca1_t_late": float(t[late][jl[1]]),
            "up_sink": float(-np.nanmin(Cb[e][upc][:, t0])) if upc.any() else np.nan,
            "lo_sink": float(-np.nanmin(Cb[e][loc][:, t0])) if loc.any() else np.nan,
            "hil_src": float(np.nanmax(Cb[e][src][:, t0])) if src.any() else np.nan,
            "lm_sink": float(-np.nanmin(Cb[e][lmc][:, t0])) if lmc.any() else np.nan,
        })
    keep_t = np.abs(t) <= TWIN
    maps[lab] = {"Z": Z[:, :, keep_t].astype(np.float32), "xcon": xcon, "t": t[keep_t], "ca1": ca1,
                 "usable": usable}
    print("%-4s %3d events | CA1 contacts scoring %2d (anatomy %.2f to %.2f) | DS2 upper %d, lower %d contacts"
          % (lab, Cn.shape[0], ca1.sum(), np.nanmin(xcon[ca1]), np.nanmax(xcon[ca1]), upc.sum(), loc.sum()),
          flush=True)

E = pd.DataFrame(rows)
# "larger than this mouse's own": each measure over the same recording's median dentate spike
for c in ("up_sink", "lo_sink", "hil_src", "lm_sink", "amp"):
    E[c + "_rel"] = E[c] / E.lab.map(E[E.kind == "DS"].groupby("lab")[c].median())
E["ds2_rel"] = (E.up_sink_rel + E.lo_sink_rel) / 2.0
E["balance"] = E.up_sink / (E.up_sink + E.lo_sink)
E["t_frac"] = E.groupby("lab").t_s.rank(pct=True)
E["kind_n"] = E.kind.map({"DS": 0, "BT": 1, "IED": 2})
E.to_csv(os.path.join(DATA, "ca1c_events.csv"), index=False)
np.savez_compressed(os.path.join(READS, "ca1c_maps.npz"),
                    **{"%s_%s" % (lab, k): v for lab, d in maps.items() for k, v in d.items()})

print("\nCA1 score (z against CA1's own noise), at the peak:")
print(E.groupby("kind").ca1_z.describe(percentiles=[.5, .75, .9, .95, .99]).round(1).to_string())
print("\nper recording:")
print(E.groupby("lab").ca1_z.describe(percentiles=[.5, .75, .9, .95, .99]).round(1).to_string())
print("\nevents over each candidate threshold, at the peak | in -5..+10 ms:")
for thr in (3, 4, 5, 6, 8, 10, 15):
    a = E.ca1_z >= thr
    b = E.ca1_z_late >= thr
    print("  z >= %2d : %3d (%4.1f%%)  by mouse %s   |  wide window %3d"
          % (thr, a.sum(), 100 * a.mean(), dict(E[a].lab.value_counts()), b.sum()))
