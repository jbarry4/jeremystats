"""PIPE 9. m26 drift check (12-14): correct m26 by its dentate's own slide, rerun every stage, compare.

  python pipe9_source_drift.py   -> data/pipes_sig8.*, data/pipes_ev4_*, data/pipes.npz, data/pipes.json, data/drift_src.json

In m26 the granule layer's return current (the DS's source) and both DS sinks slide ~30 um down over the session while
the spikes (mostly CA1 units) do not move. Here m26's correction is taken from the source instead: each DS's source
position (center of the top half of the positive CSD between the two blades' main sinks), median per 60 s block, smoothed
over 3 blocks, read at each DS's time and centered on the median. Every other mouse keeps its spike-based correction.
"""
import json
import os
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sigcommon as C  # noqa: E402
from drift1_estimate import BLOCK, correct  # noqa: E402

ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "data")
LABS = ["m26", "m61", "m60", "m21", "m59", "m22", "m2", "m6"]
DR = np.load(os.path.join(D, "drift1.npz"))


def source_rows(r):
    X = gaussian_filter1d(C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows)), 0.8, axis=1, mode="nearest")
    L = r.landmarks
    a, b = int(L["rowU"]) + 1, int(L["rowL"])
    out = np.full(r.n, np.nan)
    for e in range(r.n):
        p = np.maximum(X[e, a:b], 0)
        if p.max() <= 0:
            continue
        w = np.maximum(p - p.max() / 2, 0)
        out[e] = (w * np.arange(a, b)).sum() / w.sum()
    return out


def source_drift(r):
    s = source_rows(r) * C.PITCH
    nb = int(np.ceil(r.dur_s / BLOCK))
    bi = np.clip((np.asarray(r.times_s) // BLOCK).astype(int), 0, nb - 1)
    bt = (np.arange(nb) + 0.5) * BLOCK
    med = np.array([np.nanmedian(s[bi == b]) if (bi == b).sum() >= 3 else np.nan for b in range(nb)])
    ok = np.isfinite(med)
    med = np.interp(bt, bt[ok], med[ok])
    med = median_filter(med, 3, mode="nearest")
    d = np.interp(r.times_s, bt, med)
    return d - np.median(d), s, bt, med - np.median(d)


if __name__ == "__main__":
    dsrc = {}
    for lab in LABS:
        r = C.R[lab]
        d = DR["d|" + lab]
        if lab == "m26":
            d, s, bt, bm = source_drift(r)
            dsrc = dict(block_t=bt.tolist(), block_shift=bm.tolist(), d=d.tolist(), max_abs_um=float(np.abs(d).max()),
                        range_um=float(d.max() - d.min()))
            print("m26 source-based drift: range %.1f um, max |d| %.1f um" % (dsrc["range_um"], dsrc["max_abs_um"]), flush=True)
        r.csd_peak = correct(C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows)), d).astype(np.float32)
        X = np.moveaxis(C.dsdata.fill_bad(np.moveaxis(np.asarray(r.csd, float), 1, -1), list(r.bad_rows)), -1, 1)
        r.csd = correct(X, d).astype(np.float32)
        r._drift_done = True
    json.dump(dsrc, open(os.path.join(D, "drift_src.json"), "w"))
    C.TARGETS[:] = C.TARGETS + [lab for lab in LABS if lab not in C.TEMPL + C.TARGETS]

    def run(script, reps, argv):
        src = open(os.path.join(HERE, script), encoding="utf-8").read()
        for a, b in reps:
            assert a in src, (script, a)
            src = src.replace(a, b)
        sys.argv = argv
        exec(compile(src, os.path.join(HERE, script), "exec"), {"__file__": os.path.join(HERE, script), "__name__": "__pipe__"})

    run("sig8_final.py", [('"sig8.json"', '"pipes_sig8.json"'), ('"sig8.npz"', '"pipes_sig8.npz"')], ["sig8"])
    run("ev4_cells_pick.py", [('"data", "sig8.npz"', '"data", "pipes_sig8.npz"'), ('"data", "sig8.json"', '"data", "pipes_sig8.json"'),
                              ('"ev4_%s.json"', '"pipes_ev4_%s.json"'), ('"ev4_%s.npz"', '"pipes_ev4_%s.npz"'),
                              ('ALL = ("m26", "m61", "m60", "m59", "m22", "m2", "m21")',
                               "ALL = (%s)" % ", ".join('"%s"' % l for l in LABS))], ["ev4", "ks", "m26,m61", "30"])
    run("pipe1b_remove.py", [('"pipe_sig8.npz"', '"pipes_sig8.npz"'), ('"pipe_ev4_ks_m26+m61_s30.npz"', '"pipes_ev4_ks_m26+m61_s30.npz"'),
                             ('"pipe.npz"', '"pipes.npz"'), ('"pipe.json"', '"pipes.json"')], ["pipe1b"])
