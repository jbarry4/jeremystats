"""FOLLOW-UP 1 (12-15). Does the DS3 story hold up? The pipeline's step 3 (ev4_cells_pick.py ks m26,m61 30 on the
drift-corrected ICA positions, exactly as pipe1_run.py runs it) refitted here under other choices, mouse by mouse.

  python fu1_ds3.py [nboot]   -> data/fu_ds3.json, data/fu_ds3.npz

What is checked
  reproduce   the step-3 posterior of every DS is rebuilt from the saved inputs and must equal the pipeline's
  fences      DS3 = posterior strictly between f and 1 - f, for f = 0.2 (the pipeline), 0.1, 0.05, 0.01, 0.001
  variants    the two places where step 3 borrows from the controls, loosened or removed:
                DS1 spread prior (the templates' DS1 scatter in um, weight 30 events): off, or rescaled to the
                mouse's own geometry (its DS2 sink distances over the templates', per blade)
                DS1 center prior (held at the ICA generator, weight 30): off
                both off; the attempt-6 weights (10 / 5)
                the cells' signature (DS1 vs DS2 firing, from m26 + m61): from m26 alone, from m61 alone
              and the two halves alone (sinks only, cells only: the pipeline's own tC and tU)
  bootstrap   200 refits on resampled DSs (as step 3's own stability check), each applied to every DS: how many DS3s a
              refit makes, so a control that makes none in the one fit can be asked whether it ever makes any
  conflict    the sinks-only and cells-only calls per DS: do they point to different types?
The DS1 rule (12-15): a mouse with 4 or fewer DS1s is DS2 only; its DS1s and its DS3s are set aside (there is no
second type for a DS to sit between). Both counts are kept: all 16 mice, and the mice with DS1s.
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "data")
NBOOT = int(sys.argv[1]) if len(sys.argv) > 1 else 200
CTL = ["m26", "m61", "m60", "m59", "m22", "m21", "m2"]
PTEN = ["m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"]
LABS = CTL + PTEN
FENCES = [0.2, 0.1, 0.05, 0.01, 0.001]

# ---- step 3's own code, as pipe1_run.py runs it (prefix up to the per-mouse loop)
src = open(os.path.join(HERE, "ev4_cells_pick.py"), encoding="utf-8").read()
src = src[:src.index("out, save = ")]
for a, b in [('"data", "sig8.npz"', '"data", "pipe_sig8.npz"'), ('"data", "sig8.json"', '"data", "pipe_sig8.json"'),
             ('KS_LABS = ("m26", "m22", "m2", "m21")', "import kscommon as _K\nKS_LABS = tuple(l for l in _K.SESS "
              "if l not in (\"m61\", \"m60\", \"m59\"))")]:
    assert a in src, a
    src = src.replace(a, b)
sys.argv = ["ev4", "ks", "m26,m61", "30"]
G = {"__file__": os.path.join(HERE, "ev4_cells_pick.py"), "__name__": "__fu1__"}
exec(compile(src, G["__file__"], "exec"), G)
E4 = np.load(os.path.join(D, "pipe_ev4_ks_m26+m61_s30.npz"))
J4 = json.load(open(os.path.join(D, "pipe_ev4_ks_m26+m61_s30.json")))
Z, S8 = G["Z"], G["S8"]
COV1, UNIT0 = G["COV1"].copy(), tuple(G["UNIT"])
TPL_DS2 = np.mean([J4[l]["both"]["mu"][1] for l in ("m26", "m61")], axis=0)     # the templates' DS2 sinks (um)


def unit_sig(templ):
    z1, z2 = [], []
    for tl in templ:
        zt, _ = G["unit_z"](tl)
        tt = np.asarray(Z["types|raw|%s" % tl], int)
        z1.append(zt[tt == 1]); z2.append(zt[tt == 2])
    z1, z2 = np.concatenate(z1), np.concatenate(z2)
    return (float(z1.mean()), float(z1.std(ddof=1)), float(z2.mean()), float(z2.std(ddof=1)))


def inputs(lab):
    P = Z["P|raw|%s" % lab]
    ok = np.isfinite(P).all(axis=1)
    z, _ = G["unit_z"](lab)
    o8 = S8["mice"][lab]
    m2 = np.array(o8["comps"][o8["j2"]]["um"]) if o8["j2"] is not None else np.nanmedian(P, axis=0)
    kept = [c for c in J4[lab]["candidates"] if c["name"] == J4[lab]["kept"]][0]
    return P, ok, z, m2, np.array(kept["um"], float)


def fit(lab, nu=30.0, kappa=30.0, cov1=None, unit=None):
    P, ok, z, m2, m1 = inputs(lab)
    G["NU"], G["KAPPA"] = nu, kappa
    G["COV1"] = COV1 if cov1 is None else cov1
    p, par = G["em"](P[ok], z[ok], m1, m2, unit or UNIT0, True)
    G["NU"], G["KAPPA"], G["COV1"] = 30.0, 30.0, COV1
    pp = np.full(P.shape[0], np.nan); pp[ok] = p
    return pp, par


def n3(p, f=0.2):
    return int(np.sum((p > f) & (p < 1 - f)))


out = {"labs": LABS, "fences": FENCES, "nboot": NBOOT, "unit_m26+m61": UNIT0, "templates_ds2_um": TPL_DS2.tolist()}
save = {}
U26, U61 = unit_sig(["m26"]), unit_sig(["m61"])
out["unit_m26"], out["unit_m61"] = U26, U61
t0 = time.time()
for lab in LABS:
    o = {}
    pB = E4["pB|" + lab]
    p0, par0 = fit(lab)
    o["reproduced"] = bool(np.allclose(np.nan_to_num(p0, nan=-1), np.nan_to_num(pB, nan=-1), atol=1e-9))
    o["max_abs_diff"] = float(np.nanmax(np.abs(p0 - pB)))
    o["n"] = int(pB.size)
    o["n1"] = int(np.sum(pB >= 0.8))
    o["fences_both"] = [n3(pB, f) for f in FENCES]
    o["fences_sinks"] = [n3(E4["pC|" + lab], f) for f in FENCES]
    o["fences_cells"] = [n3(E4["pU|" + lab], f) for f in FENCES]
    scale = np.asarray(par0["mu"][1], float) / TPL_DS2
    o["own_scale"] = scale.tolist()
    var = {
        "pipeline": (30.0, 30.0, None, None),
        "no DS1 spread prior": (0.0, 30.0, None, None),
        "DS1 spread on own geometry": (30.0, 30.0, COV1 * np.outer(scale, scale), None),
        "no DS1 center prior": (30.0, 0.0, None, None),
        "no priors": (0.0, 0.0, None, None),
        "attempt-6 weights (10 / 5)": (10.0, 5.0, None, None),
        "cells from m26 alone": (30.0, 30.0, None, U26),
        "cells from m61 alone": (30.0, 30.0, None, U61),
    }
    o["variants"] = {}
    for k, (nu, ka, cv, un) in var.items():
        p, par = fit(lab, nu, ka, cv, un)
        o["variants"][k] = dict(ds3=n3(p), ds1=int(np.sum(p >= 0.8)), ds2=int(np.sum(p <= 0.2)),
                                ds3_01=n3(p, 0.01), pi1=float(par["pi"][0]))
        save["p|%s|%s" % (k, lab)] = p
    # sinks vs cells, per DS
    pC, pU = E4["pC|" + lab], E4["pU|" + lab]
    o["conflict_any"] = float(np.mean((pC >= 0.5) != (pU >= 0.5)))
    o["conflict_confident"] = float(np.mean(((pC >= 0.8) & (pU <= 0.2)) | ((pC <= 0.2) & (pU >= 0.8))))
    o["ds3_events"] = [int(i) for i in np.flatnonzero((pB > 0.2) & (pB < 0.8))]
    # bootstrap: how many DS3s each refit makes when applied to every DS
    P, ok, z, m2, m1 = inputs(lab)
    Pk, zk = P[ok], z[ok]
    rng = np.random.default_rng(0)
    nb3, nb1, ev3 = [], [], np.zeros(Pk.shape[0])
    for _ in range(NBOOT):
        b = rng.choice(Pk.shape[0], Pk.shape[0], replace=True)
        _, pb = G["em"](Pk[b], zk[b], m1, m2, UNIT0, True)
        q = G["post"](G["loglik"](Pk, zk, pb, UNIT0, True))[:, 0]
        is3 = (q > 0.2) & (q < 0.8)
        nb3.append(int(is3.sum())); nb1.append(int((q >= 0.8).sum()))
        ev3 += is3
    o["boot_ds3"] = nb3
    o["boot_ds1"] = nb1
    full = np.full(P.shape[0], np.nan); full[ok] = ev3 / NBOOT
    save["boot_ds3_share|" + lab] = full
    out[lab] = o
    print("%-4s n %3d DS1 %3d | reproduced %s (max diff %.1e) | DS3 at fences %s | sinks %s cells %s | variants %s | "
          "boot DS3 mean %.2f, refits with any %.0f%% | conflict %.1f%% (confident %.1f%%)  [%.0f s]" % (
              lab, o["n"], o["n1"], o["reproduced"], o["max_abs_diff"], o["fences_both"], o["fences_sinks"],
              o["fences_cells"], [v["ds3"] for v in o["variants"].values()], np.mean(nb3),
              100 * np.mean(np.array(nb3) > 0), 100 * o["conflict_any"], 100 * o["conflict_confident"],
              time.time() - t0), flush=True)
json.dump(out, open(os.path.join(D, "fu_ds3.json"), "w"), indent=1)
np.savez_compressed(os.path.join(D, "fu_ds3.npz"), **save)
print("saved")
