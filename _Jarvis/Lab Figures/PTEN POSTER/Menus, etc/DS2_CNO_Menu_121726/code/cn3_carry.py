"""CNO 3 (12-17). The second way of typing the CNO events: each mouse's own baseline model, carried over.

  python cn3_carry.py      -> data/cno_carry.npz, data/cno_carry.json

Why a second way. Step 3 fits each recording on its own, and a CNO recording is not always a fair thing to fit: m2's
is 7.6 minutes, m28's holds 156 DSs, and a recording whose DS1s have gone quiet after CNO gives the fit nothing to
hold the DS1 group with, so it can wander. Carrying the mouse's baseline model over asks a narrower question, which
is the one the report asks: where does this CNO event fall against the DS1 and DS2 this mouse had at baseline?

How. The baseline step-3 mixture of that mouse is rebuilt exactly as the pipeline fitted it (ev4_cells_pick's own code
on the pipeline's saved inputs, the way fu1_ds3.py reproduces it), and its two groups - their centres, spreads and
weights, and the templates' unit signature - are applied to the CNO events unchanged. Both sides are measured the same
way: sink position in um outward from that recording's own granule-layer source on each blade (so the probe's depth
cancels), and the cells as the residual recruitment z-scored within the recording (so the sort's yield cancels).

DS1 / DS2 at posterior >= 0.8, DS3 in between, as everywhere else. cn2_types.py refits the whole pipeline on the CNO
recordings instead; cn4 reports what the two ways agree on.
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
ARGV = list(sys.argv[1:])                                      # kept: ev4's own argv is set below, before __main__
_spk = os.path.join(D, "cno_spk.npz")
SPK = np.load(_spk) if os.path.isfile(_spk) else {}            # cn1_spikes.py writes it; base_fit does not need it
BASE_R = dict(C.R)

# ---- ev4's own code and the pipeline's baseline inputs (fu1_ds3.py's recipe)
src = open(os.path.join(HERE, "ev4_cells_pick.py"), encoding="utf-8").read()
src = src[:src.index("out, save = ")]
for a, b in [('"data", "sig8.npz"', '"data", "pipe_sig8.npz"'), ('"data", "sig8.json"', '"data", "pipe_sig8.json"'),
             ('KS_LABS = ("m26", "m22", "m2", "m21")', "import kscommon as _K\nKS_LABS = tuple(l for l in _K.SESS "
              "if l not in (\"m61\", \"m60\", \"m59\"))")]:
    assert a in src, a
    src = src.replace(a, b)
sys.argv = ["ev4", "ks", "m26,m61", "30"]
G = {"__file__": os.path.join(HERE, "ev4_cells_pick.py"), "__name__": "__cno_carry__"}
exec(compile(src, G["__file__"], "exec"), G)
J4 = json.load(open(os.path.join(D, "pipe_ev4_ks_m26+m61_s30.json")))
E4 = np.load(os.path.join(D, "pipe_ev4_ks_m26+m61_s30.npz"))
Z8, S8, UNIT = G["Z"], G["S8"], G["UNIT"]

# ---- sig8's sink positions, as a function (it is written as a script)
_s8 = open(os.path.join(HERE, "sig8_final.py"), encoding="utf-8").read()
S8G = {"__file__": os.path.join(HERE, "sig8_final.py"), "__name__": "__cno_pos__"}
exec(compile(_s8[:_s8.index("D = {lab: decompose")], S8G["__file__"], "exec"), S8G)
positions = S8G["positions"]


def base_fit(lab):
    """The baseline mixture of that mouse, refitted exactly as the pipeline fitted it."""
    P = Z8["P|raw|%s" % lab]
    ok = np.isfinite(P).all(axis=1)
    z, _ = G["unit_z"](lab)
    o8 = S8["mice"][lab]
    m2 = np.array(o8["comps"][o8["j2"]]["um"]) if o8["j2"] is not None else np.nanmedian(P, axis=0)
    kept = [c for c in J4[lab]["candidates"] if c["name"] == J4[lab]["kept"]][0]
    p, par = G["em"](P[ok], z[ok], np.array(kept["um"], float), m2, UNIT, True)
    agree = bool(np.allclose(np.nan_to_num(p, nan=-1), np.nan_to_num(E4["pB|" + lab][ok], nan=-1), atol=1e-9))
    return par, agree


def zres(lab):
    v = SPK["res|" + lab]
    med = np.median(v)
    return (v - med) / (1.4826 * np.median(np.abs(v - med)))


# The final report's DS1 rule: a mouse with fewer than 5 DS1s at baseline has no second type for a DS to sit between,
# so every DS of it is a DS2. Carrying its baseline mixture over would be carrying a DS1 group that was never there:
# in m2 (2 DS1s at baseline) it calls 112 of 212 CNO events DS1, on a 20 um shift of the whole cloud. Those mice are
# marked here and their CNO events are all DS2, as their baseline events are.
_T = np.array
DS1_MIN = 5
BASE_T = {l: np.asarray(E4["tB|" + l], int) for l in N.LABS}
DS2_ONLY = [l for l in N.LABS if (BASE_T[l] == 1).sum() < DS1_MIN]


if __name__ == "__main__":
    labs = [a for a in ARGV if a in N.LABS] or N.LABS
    _p, _j = os.path.join(D, "cno_carry.npz"), os.path.join(D, "cno_carry.json")
    save = dict(np.load(_p)) if os.path.isfile(_p) else {}          # a run of some mice keeps the others
    js = json.load(open(_j)) if os.path.isfile(_j) else {}
    js.update({"labs": N.LABS, "post": G["POST"], "unit_signature": list(UNIT)})
    js.setdefault("mice", {})
    for lab in labs:
        par, agree = base_fit(lab)
        r = N.R[lab]
        if not getattr(r, "_drift_done", False):
            d = SPK["d|" + lab]
            r.csd_peak = correct(C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows)), d).astype(np.float32)
            r._drift_done = True
        C.R, C.dentate_rows = N.R, N.rows                      # positions() reads both
        P = positions(r)
        C.R, C.dentate_rows = BASE_R, C.dentate_rows
        z = zres(lab)
        ok = np.isfinite(P).all(axis=1)
        p1 = np.full(r.n, np.nan)
        p1[ok] = G["post"](G["loglik"](P[ok], z[ok], par, UNIT, True))[:, 0]
        t = np.where(np.isfinite(p1), G["types_of"](np.nan_to_num(p1)), 3)
        if lab in DS2_ONLY:                                    # the DS1 rule: no DS1 group to carry
            t = np.full(r.n, 2)
        tb = np.asarray(E4["tB|" + lab], int)                  # the mouse's baseline types, for the comparison
        save.update({"P|" + lab: P, "z|" + lab: z, "p1|" + lab: p1, "t|" + lab: t})
        js["mice"][lab] = dict(reproduced_baseline=agree, n=int(r.n), ds2_only=lab in DS2_ONLY,
                               cno={q: int((t == q).sum()) for q in (1, 2, 3)},
                               base={q: int((tb == q).sum()) for q in (1, 2, 3)},
                               base_mu=[np.asarray(m).tolist() for m in par["mu"]],
                               base_pi=np.asarray(par["pi"]).tolist(), gap_days=N.GAP[lab],
                               cno_mu_ds2=np.nanmean(P[t == 2], axis=0).tolist() if (t == 2).any() else None,
                               base_mu_ds2=np.nanmean(Z8["P|raw|%s" % lab][tb == 2], axis=0).tolist()
                               if (tb == 2).any() else None)
        o = js["mice"][lab]
        print("%-4s baseline rebuilt %-5s | baseline DS1/DS2/DS3 %4d %4d %4d -> CNO %4d %4d %4d | DS2 sinks %s -> %s um"
              % (lab, agree, o["base"][1], o["base"][2], o["base"][3], o["cno"][1], o["cno"][2], o["cno"][3],
                 np.round(o["base_mu"][1]).astype(int).tolist(),
                 None if o["cno_mu_ds2"] is None else np.round(o["cno_mu_ds2"]).astype(int).tolist()), flush=True)
    np.savez_compressed(os.path.join(D, "cno_carry.npz"), **save)
    json.dump(js, open(os.path.join(D, "cno_carry.json"), "w"), indent=1)
    print("saved data/cno_carry.*")
