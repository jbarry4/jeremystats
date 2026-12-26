"""PIPE 1. The final pipeline, every control, every stage.

  python pipe1_run.py      -> data/pipe_sig8.*, data/pipe_ev4_ks_m26+m61_s30.*, data/pipe.npz, data/pipe.json

  0. Old types (the battery's winner, its DS3s marked).
  1. Drift correction: each DS's CSD resampled along depth by the probe's drift at its time (drift1_estimate.py:
     Kilosort-style rigid registration of the spikes; Kilosort's spikes where there is a sort).
  2. ICA (sig8_final.py, unchanged, on the corrected CSD): each recording's own DS1 / DS2 generators seed a 2-group
     split of the per-event sink positions.
  3. ICA + Kilosort (ev4_cells_pick.py ks m26,m61 30, unchanged, on stage 2): the cells pick the ICA DS1 generator and
     are weighed with the sinks in every step. Kilosort's units where there is a sort, the raw crossings elsewhere.
  4. DS3s and DSXs removed (pipe1b_remove.py: the rule is in its header).
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sigcommon as C  # noqa: E402
from drift1_estimate import correct  # noqa: E402

ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "data")
LABS = ["m26", "m61", "m60", "m21", "m59", "m22", "m2", "m6", "m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"]
REF = ["m26", "m61", "m60"]
DR = np.load(os.path.join(D, "drift1.npz"))

# ---- stage 1: drift correction, in place on the battery records (this process only)
for lab in LABS:
    r = C.R[lab]
    d = DR["d|" + lab]
    r.csd_peak = correct(C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows)), d).astype(np.float32)
    X = np.moveaxis(C.dsdata.fill_bad(np.moveaxis(np.asarray(r.csd, float), 1, -1), list(r.bad_rows)), -1, 1)
    r.csd = correct(X, d).astype(np.float32)
    r._drift_done = True
    print("%s drift-corrected: |shift| up to %.1f um" % (lab, np.abs(d).max()), flush=True)


def run(script, reps, argv):
    src = open(os.path.join(HERE, script), encoding="utf-8").read()
    for a, b in reps:
        assert a in src, (script, a)
        src = src.replace(a, b)
    sys.argv = argv
    exec(compile(src, os.path.join(HERE, script), "exec"), {"__file__": os.path.join(HERE, script),
                                                              "__name__": "__pipe__"})


# every control the pipeline runs that the older scripts did not list (12-14: m6 back in)
C.TARGETS[:] = C.TARGETS + [lab for lab in LABS if lab not in C.TEMPL + C.TARGETS]
ALL = "ALL = (%s)" % ", ".join('"%s"' % lab for lab in LABS)

# ---- stage 2: ICA
run("sig8_final.py", [('"sig8.json"', '"pipe_sig8.json"'), ('"sig8.npz"', '"pipe_sig8.npz"')], ["sig8"])
# ---- stage 3: ICA + Kilosort
run("ev4_cells_pick.py", [('"data", "sig8.npz"', '"data", "pipe_sig8.npz"'), ('"data", "sig8.json"', '"data", "pipe_sig8.json"'),
                          ('"ev4_%s.json"', '"pipe_ev4_%s.json"'), ('"ev4_%s.npz"', '"pipe_ev4_%s.npz"'),
                          ('ALL = ("m26", "m61", "m60", "m59", "m22", "m2", "m21")', ALL),
                          # m61 / m60 / m59 were sorted on the VACC after the final run (12-14 evening); they stay on
                          # raw crossings here so a rerun reproduces the step-3 labels the user accepted
                          ('KS_LABS = ("m26", "m22", "m2", "m21")', "import kscommon as _K\nKS_LABS = tuple(l for l in _K.SESS "
                           "if l not in (\"m61\", \"m60\", \"m59\"))")],
    ["ev4", "ks", "m26,m61", "30"])

# ---- stage 4: DS3 and DSX removed
run("pipe1b_remove.py", [], ["pipe1b"])
