"""PIPE 5. The final pipeline with sink CONCENTRATION inside the method (12-14).

  python pipe5_conc.py     -> data/pipec_sig8.*, data/pipec_ev4_*, data/pipec.npz, data/pipec.json

Same stages as pipe1_run.py, but each DS's sink position on each blade (what stages 2 and 3 sort on) is the center of
mass of the sharpened sink, (sink / its deepest point) ** CONC, instead of the center of the sink's top half. CONC = 3:
a contact at 90% of the peak keeps 73% of its weight, one at 50% keeps 12%, one at 30% keeps 3%.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sigcommon as C  # noqa: E402
from drift1_estimate import correct  # noqa: E402

CONC = 3.0
ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "data")
LABS = ["m26", "m61", "m60", "m21", "m59", "m22", "m2", "m6"]
DR = np.load(os.path.join(D, "drift1.npz"))
for lab in LABS:
    r = C.R[lab]
    d = DR["d|" + lab]
    r.csd_peak = correct(C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows)), d).astype(np.float32)
    X = np.moveaxis(C.dsdata.fill_bad(np.moveaxis(np.asarray(r.csd, float), 1, -1), list(r.bad_rows)), -1, 1)
    r.csd = correct(X, d).astype(np.float32)
    r._drift_done = True
C.TARGETS[:] = C.TARGETS + [lab for lab in LABS if lab not in C.TEMPL + C.TARGETS]

CENT = '''
CONC = %g


def centroid_um(r, prof, side, taper=None):
    mol = mol_rows(r, side)
    g = r.landmarks["GU"] if side == "upper" else r.landmarks["GL"]
    p = np.maximum(-np.asarray(prof, float)[mol], 0)
    if p.max() <= 0:
        return np.nan
    w = (p / p.max()) ** CONC
    return float(abs((w * mol).sum() / w.sum() - g) * C.PITCH)


def positions(r, taper=None):''' % CONC


def run(script, reps, argv):
    src = open(os.path.join(HERE, script), encoding="utf-8").read()
    for a, b in reps:
        assert a in src, (script, a)
        src = src.replace(a, b)
    sys.argv = argv
    exec(compile(src, os.path.join(HERE, script), "exec"), {"__file__": os.path.join(HERE, script), "__name__": "__pipe__"})


run("sig8_final.py", [('"sig8.json"', '"pipec_sig8.json"'), ('"sig8.npz"', '"pipec_sig8.npz"'),
                      ("\ndef positions(r, taper=None):", CENT)], ["sig8"])
run("ev4_cells_pick.py", [('"data", "sig8.npz"', '"data", "pipec_sig8.npz"'), ('"data", "sig8.json"', '"data", "pipec_sig8.json"'),
                          ('"ev4_%s.json"', '"pipec_ev4_%s.json"'), ('"ev4_%s.npz"', '"pipec_ev4_%s.npz"'),
                          ('ALL = ("m26", "m61", "m60", "m59", "m22", "m2", "m21")',
                           "ALL = (%s)" % ", ".join('"%s"' % l for l in LABS))], ["ev4", "ks", "m26,m61", "30"])
run("pipe1b_remove.py", [('"pipe_sig8.npz"', '"pipec_sig8.npz"'), ('"pipe_ev4_ks_m26+m61_s30.npz"', '"pipec_ev4_ks_m26+m61_s30.npz"'),
                         ('"pipe.npz"', '"pipec.npz"'), ('"pipe.json"', '"pipec.json"')], ["pipe1b"])
