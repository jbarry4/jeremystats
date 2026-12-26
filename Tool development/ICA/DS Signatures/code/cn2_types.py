"""CNO 2 (12-17). The final pipeline's stages 1-4 run on the 13 CNO recordings, the same code as the baseline round
(pipe1_run.py), with the CNO records, the CNO sorts and the CNO recordings' own templates in place of the baseline's.

  python cn2_types.py      -> data/cno_sig8.*, data/cno_ev4_ks_m26+m61_s30.*, data/cno_pipe.npz, data/cno_pipe.json

  1. Drift correction (cn1_spikes.py, from the CNO sorts) applied to every DS's CSD.
  2. ICA (sig8_final.py): each recording's own DS1 / DS2 generators seed a 2-group split of the sink positions.
  3. ICA + Kilosort (ev4_cells_pick.py, strength 30): the cells pick the DS1 generator; Kilosort for every mouse, as
     all 13 CNO recordings are sorted (the baseline round had sorts for 13 of its 16 and used raw crossings for the
     rest).
  4. DS3s and DSXs removed (pipe1b_remove.py).

Templates (m26, m61) and the DSX reference recordings (m26, m61, m60) are those mice's own CNO recordings, so nothing
here is measured against the baseline: the two rounds are built the same way and compared afterwards.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sigcommon as C  # noqa: E402
import cn0_common as N  # noqa: E402
from drift1_estimate import correct  # noqa: E402

D = os.path.join(os.path.dirname(HERE), "data")
SPK = np.load(os.path.join(D, "cno_spk.npz"))
LABS = N.LABS
REF = ["m26", "m61", "m60"]

# ---- the CNO round's records in place of the baseline's, everywhere
C.R = N.R
C.dentate_rows = N.rows
C.TEMPL = ["m26", "m61"]
C.TARGETS = [l for l in LABS if l not in C.TEMPL]

# ---- stage 1: drift correction, in place on the CNO records (this process only)
for lab in LABS:
    r = C.R[lab]
    d = SPK["d|" + lab]
    r.csd_peak = correct(C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows)), d).astype(np.float32)
    X = np.moveaxis(C.dsdata.fill_bad(np.moveaxis(np.asarray(r.csd, float), 1, -1), list(r.bad_rows)), -1, 1)
    r.csd = correct(X, d).astype(np.float32)
    r._drift_done = True
    print("%s drift-corrected: |shift| up to %.1f um" % (lab, np.abs(d).max()), flush=True)

# ---- the cells, in the shape ev4 and pipe1b read (one file, both keys)
cells = {}
for lab in LABS:
    cells["res|" + lab] = SPK["res|" + lab]
    cells["rec|" + lab] = SPK["rec|" + lab]
    cells["size|" + lab] = SPK["size|" + lab]
np.savez_compressed(os.path.join(D, "cno_cells.npz"), **cells)


def run(script, reps, argv):
    src = open(os.path.join(HERE, script), encoding="utf-8").read()
    for a, b in reps:
        assert a in src, (script, a)
        src = src.replace(a, b)
    sys.argv = argv
    exec(compile(src, os.path.join(HERE, script), "exec"), {"__file__": os.path.join(HERE, script), "__name__": "__cno__"})


ALL = "ALL = (%s)" % ", ".join('"%s"' % lab for lab in LABS)
# ---- stage 2: ICA
run("sig8_final.py", [('"sig8.json"', '"cno_sig8.json"'), ('"sig8.npz"', '"cno_sig8.npz"')], ["sig8"])
# What a DS1 is comes from the baseline round, not from the CNO templates. Step 3 learns two things from m26 and m61:
# how quiet a DS1's cells are (the unit signature) and how tight a DS1 cluster is (the DS1 spread). In their CNO
# recordings the ICA finds no DS1 component at all, so there is nothing there to learn from - but a DS1 is the same
# kind of event in both sessions, so the baseline round's two numbers are handed to the CNO fit, and everything else
# (where each recording's own DS2 bulk sits, which component is its DS1 generator, the posterior of every event) is
# fitted on the CNO recording as usual.
_B = json.load(open(os.path.join(D, "pipe_ev4_ks_m26+m61_s30.json")))["unit_signature"]
_Z8 = np.load(os.path.join(D, "pipe_sig8.npz"))
_E4 = np.load(os.path.join(D, "pipe_ev4_ks_m26+m61_s30.npz"))
_v = [np.nanvar(_Z8["P|raw|%s" % tl][np.asarray(_E4["tB|" + tl], int) == 1], axis=0, ddof=1) for tl in ("m26", "m61")]
_COV1 = np.diag(np.mean(_v, axis=0)).tolist()
_SIG = ("""# ---- the units' signature (templates' ICA types)
UNIT = %r
print("units' signature: the baseline round's (DS1 z %%.2f sd %%.2f | DS2 z %%.2f sd %%.2f)" %% UNIT, flush=True)
COV1 = np.array(%r)
print("DS1 spread: the baseline round's, sd %%s um per blade" %% np.round(np.sqrt(np.diag(COV1)), 1), flush=True)
""" % (tuple(_B), _COV1))

# ---- stage 3: ICA + Kilosort (every CNO recording is sorted)
_src = open(os.path.join(HERE, "ev4_cells_pick.py"), encoding="utf-8").read()
_a = _src.index("# ---- the units' signature")
_b = _src.index("def unit_llr(z):")
run("ev4_cells_pick.py", [('"data", "sig8.npz"', '"data", "cno_sig8.npz"'), ('"data", "sig8.json"', '"data", "cno_sig8.json"'),
                          ('"data", "ks6.npz"', '"data", "cno_cells.npz"'), ('"data", "mua2.npz"', '"data", "cno_cells.npz"'),
                          ('"ev4_%s.json"', '"cno_ev4_%s.json"'), ('"ev4_%s.npz"', '"cno_ev4_%s.npz"'),
                          ('ALL = ("m26", "m61", "m60", "m59", "m22", "m2", "m21")', ALL),
                          ('KS_LABS = ("m26", "m22", "m2", "m21")', "KS_LABS = tuple(%r)" % (tuple(LABS),)),
                          (_src[_a:_b], _SIG + "\n\n")],
    ["ev4", "ks", "m26,m61", "30"])
# ---- stage 4: DS3 and DSX removed. The DSX step needs DS1s and DS2s in the three reference recordings to build a
# template of each type; if the refit leaves one of them without DS1s, there is nothing to build, and the stage is
# skipped rather than faked: the types then carry stage 3's call with the DS3s removed, and cno_pipe.json says so.
try:
    run("pipe1b_remove.py", [('"pipe_sig8.npz"', '"cno_sig8.npz"'), ('"pipe_ev4_ks_m26+m61_s30.npz"', '"cno_ev4_ks_m26+m61_s30.npz"'),
                             ('"mua2.npz"', '"cno_cells.npz"'), ('"pipe.npz"', '"cno_pipe.npz"'), ('"pipe.json"', '"cno_pipe.json"'),
                             ('LABS = ["m26", "m61", "m60", "m21", "m59", "m22", "m2", "m6", "m8", "m33", "m1", "m13", '
                              '"m28", "m7", "m3", "m5", "m34"]', "LABS = %r" % (LABS,)),
                             ('REF = ["m26", "m61", "m60"]', "REF = %r" % (REF,))], ["pipe1b"])
except Exception as e:                                          # noqa: BLE001
    import json
    E4 = np.load(os.path.join(D, "cno_ev4_ks_m26+m61_s30.npz"))
    S8 = np.load(os.path.join(D, "cno_sig8.npz"))
    save, js = {}, dict(dsx_skipped=str(e), mice={})
    for lab in LABS:
        t3 = np.asarray(E4["tB|" + lab], int)
        save.update({"old|" + lab: np.asarray(C.old_types(C.R[lab]), int), "ica|" + lab: np.asarray(S8["types|raw|" + lab], int),
                     "both|" + lab: t3, "dsx|" + lab: np.zeros(t3.size, bool), "final|" + lab: np.where(t3 == 3, 0, t3)})
        js["mice"][lab] = dict(both=[int((t3 == q).sum()) for q in (1, 2, 3)], ds3=int((t3 == 3).sum()), dsx=0)
    np.savez_compressed(os.path.join(D, "cno_pipe.npz"), **save)
    json.dump(js, open(os.path.join(D, "cno_pipe.json"), "w"), indent=1)
    print("stage 4 skipped (%s); types are stage 3's with the DS3s removed" % e, flush=True)
