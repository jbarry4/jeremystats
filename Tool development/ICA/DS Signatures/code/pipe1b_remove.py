"""PIPE 1b. Stage 4 of the final pipeline: DS3s and DSXs removed (run by pipe1_run.py, or alone on its outputs).

  python pipe1b_remove.py   -> data/pipe.npz, data/pipe.json

DS3 = stage 3's in-between events (posterior 0.2-0.8).
DSX = a DS1 or DS2 that does not look like the other recordings' DSs of its own type:
  sinks: its CSD at the peak (each blade measured outward from its own granule layer) matches the other recordings'
    template of its own type (cosine) worse than 95% of those recordings' own events of that type do (templates from
    m26, m61, m60, each left out of its own check), or
  cells: its cells point to the other type beyond what the other recordings' events of its type ever do (a DS1 busier
    than 99% of their DS1s; a DS2 quieter than 99% of their DS2s).
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sigcommon as C  # noqa: E402
from drift1_estimate import correct  # noqa: E402
from sinkpanel import csd_all  # noqa: E402

ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "data")
LABS = ["m26", "m61", "m60", "m21", "m59", "m22", "m2", "m6", "m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"]
REF = ["m26", "m61", "m60"]
DR = np.load(os.path.join(D, "drift1.npz"))
for lab in LABS:                       # drift correction, once per process
    r = C.R[lab]
    if getattr(r, "_drift_done", False):
        continue
    d = DR["d|" + lab]
    r.csd_peak = correct(C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows)), d).astype(np.float32)
    X = np.moveaxis(C.dsdata.fill_bad(np.moveaxis(np.asarray(r.csd, float), 1, -1), list(r.bad_rows)), -1, 1)
    r.csd = correct(X, d).astype(np.float32)
    r._drift_done = True

S8 = np.load(os.path.join(D, "pipe_sig8.npz"))
E4 = np.load(os.path.join(D, "pipe_ev4_ks_m26+m61_s30.npz"))
M = np.load(os.path.join(D, "mua2.npz"))
OUTW = np.arange(-40, 421, 20.0)
GRID = np.r_[-OUTW[::-1], OUTW]


def prof(lab):
    r = C.R[lab]
    X = csd_all(r)
    tm = np.asarray(r.t_ms, float)
    at0 = X[:, :, np.abs(tm) <= 3.0].mean(axis=2)
    rows = C.dentate_rows(r)
    L = r.landmarks
    P = np.full((r.n, GRID.size), np.nan)
    for half, g0, sg in ((slice(0, OUTW.size), L["GU"], -1), (slice(OUTW.size, None), L["GL"], 1)):
        o = sg * (rows - g0) * C.PITCH
        sel = o >= -60
        oo, ix = o[sel], rows[sel]
        k = np.argsort(oo); oo, ix = oo[k], ix[k]
        want = OUTW[::-1] if sg < 0 else OUTW
        ins = (want >= oo.min()) & (want <= oo.max())
        for e in range(r.n):
            v = np.full(want.size, np.nan); v[ins] = np.interp(want[ins], oo, at0[e, ix])
            P[e, half] = v
    z = M["res|" + lab]
    z = (z - np.median(z)) / (1.4826 * np.median(np.abs(z - np.median(z))))
    return P, z


def cos(P, T):
    ok = ~np.isnan(P) & ~np.isnan(T)[None, :]
    A = np.where(ok, P, 0.0); B = np.where(ok, T[None, :], 0.0)
    return (A * B).sum(1) / np.maximum(np.linalg.norm(A, axis=1) * np.linalg.norm(B, axis=1), 1e-12)


PR = {lab: prof(lab) for lab in LABS}
TY = {lab: np.asarray(E4["tB|" + lab], int) for lab in LABS}


def templates(labs):
    T = {1: [], 2: []}
    for lab in labs:
        P, _ = PR[lab]
        for c in (1, 2):
            Q = P[TY[lab] == c]
            T[c].append(np.nanmean(Q / np.linalg.norm(np.nan_to_num(Q), axis=1, keepdims=True), axis=0))
    return {c: np.nanmean(T[c], axis=0) for c in (1, 2)}


TPL = {lab: templates([q for q in REF if q != lab]) if lab in REF else templates(REF) for lab in LABS}
own, zs = {1: [], 2: []}, {1: [], 2: []}
for lab in REF:
    P, z = PR[lab]
    for k in (1, 2):
        m = TY[lab] == k
        own[k].append(cos(P[m], TPL[lab][k]))
        zs[k].append(z[m])
FLOOR = {k: float(np.percentile(np.concatenate(own[k]), 5)) for k in (1, 2)}
ZHI1 = float(np.percentile(np.concatenate(zs[1]), 99))        # a DS1 busier than this points to DS2
ZLO2 = float(np.percentile(np.concatenate(zs[2]), 1))         # a DS2 quieter than this points to DS1
print("DSX: cosine floor DS1 %.2f, DS2 %.2f; cells: DS1 above %.1f, DS2 below %.1f" % (FLOOR[1], FLOOR[2], ZHI1, ZLO2),
      flush=True)

save, js = {}, dict(floor=FLOOR, cells=dict(ds1_above=ZHI1, ds2_below=ZLO2), mice={})
for lab in LABS:
    P, z = PR[lab]
    c1, c2 = cos(P, TPL[lab][1]), cos(P, TPL[lab][2])
    t3 = TY[lab]
    far_s = ((t3 == 1) & (c1 < FLOOR[1])) | ((t3 == 2) & (c2 < FLOOR[2]))
    far_c = ((t3 == 1) & (z > ZHI1)) | ((t3 == 2) & (z < ZLO2))
    dsx = (t3 != 3) & (far_s | far_c)
    final = np.where((t3 == 3) | dsx, 0, t3)           # 0 = removed
    save.update({"old|" + lab: np.asarray(C.old_types(C.R[lab]), int),
                 "ica|" + lab: np.asarray(S8["types|raw|" + lab], int), "both|" + lab: t3,
                 "dsx|" + lab: dsx, "final|" + lab: final, "c1|" + lab: c1, "c2|" + lab: c2})
    js["mice"][lab] = dict(
        ica=[int((S8["types|raw|" + lab] == q).sum()) for q in (1, 2, 3)], both=[int((t3 == q).sum()) for q in (1, 2, 3)],
        ds3=int((t3 == 3).sum()), dsx=int(dsx.sum()), dsx_ds1=int((dsx & (t3 == 1)).sum()),
        dsx_ds2=int((dsx & (t3 == 2)).sum()), dsx_by_sinks=int((dsx & far_s).sum()),
        dsx_by_cells=int((dsx & far_c).sum()), final=[int((final == 1).sum()), int((final == 2).sum())],
        final_ds1=np.where(final == 1)[0].tolist() if (final == 1).sum() <= 30 else None,
        dsx_events=np.where(dsx)[0].tolist())
    o = js["mice"][lab]
    print("%-4s ICA %s | ICA+Kilosort %s | removed: DS3 %d, DSX %d (DS1 %d, DS2 %d; sinks %d, cells %d) | final DS1 %d "
          "DS2 %d %s" % (lab, o["ica"], o["both"], o["ds3"], o["dsx"], o["dsx_ds1"], o["dsx_ds2"], o["dsx_by_sinks"],
                         o["dsx_by_cells"], *o["final"], o["final_ds1"] or ""), flush=True)
np.savez_compressed(os.path.join(D, "pipe.npz"), **save)
json.dump(js, open(os.path.join(D, "pipe.json"), "w"), indent=1)
