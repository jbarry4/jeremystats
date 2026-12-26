"""SIG 2 (attempt 2). DS1 and DS2 signatures from m26 + m61, found again inside every other control by its OWN ICA.

  python sig2_registered.py [sextant|sinks]

1. Cleaned spatial ICA per recording (sigcommon.ica_rec): dentate rows only, light smoothing across contacts, +-20 ms,
   single-contact components flagged and never used.
2. Templates: in m26 and m61 the DS1 component is the clean one whose activation best marks the old DS1s (AUC), the DS2
   component the one that best marks DS2s. Their CSD maps on the chosen depth axis, scaled to their deepest sink and
   averaged over the two mice, are the signatures.
3. Each other control: its own clean components; every ordered pair (DS1 candidate, DS2 candidate) is matched to the two
   signatures at once, with one stretch and shift of the depth axis per side (stretch 0.6-1.6, shift -0.8..0.8 layer
   units). The best pair wins. Because both signatures are matched under the same stretch, the distance between the DS1
   and the DS2 sink pins the registration, whatever mix of types the mouse has.
4. Separation: every event's activation of the two components at the peak, in CSD units; score = (a1 - a2) / (a1 + a2)
   with negative activations set to 0: +1 pure DS1, -1 pure DS2; DS3 when |score| <= 0.25 or neither is active.
5. Check: m26 with m61's signatures alone and m61 with m26's (their old separation is called perfect).
"""
import json
import os
import sys

import numpy as np
from sklearn.metrics import roc_auc_score

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402

AL = sys.argv[1] if len(sys.argv) > 1 else "sextant"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTD = os.path.join(ROOT, "data")
CUT = 0.25
KS = np.round(np.arange(0.6, 1.601, 0.05), 3)
SS = np.round(np.arange(-0.8, 0.801, 0.05), 3)
FIT = {"sextant": (-0.8, 3.6), "sinks": (-0.4, 2.4)}[AL]
GRID = C.GRID[AL]
R = C.R

ICA = {lab: C.ica_rec(C.R[lab]) for lab in C.TEMPL + C.TARGETS}


def norm(v):
    m = np.nanmax(-v)
    return v / m if m > 0 else v


# ------------------------------------------------------------------ templates
tinfo, per = {}, {}
for lab in C.TEMPL:
    r, I = R[lab], ICA[lab]
    t = C.old_types(r)
    k12 = (t == 1) | (t == 2)
    y = (t[k12] == 1).astype(int)
    auc = np.array([roc_auc_score(y, I["act"][k12, j]) for j in range(I["K"])])
    clean = ~I["spiky"]
    use = np.abs(I["act"][k12]).mean(axis=0) * I["size"]
    use = use / use.sum()
    cand = [j for j in range(I["K"]) if clean[j] and use[j] >= 0.05]
    k1 = max(cand, key=lambda j: auc[j])
    k2 = min(cand, key=lambda j: auc[j])
    xs = C.ALIGN[AL](r)
    per[lab] = dict(s1=norm(C.to_grid(I["C"][:, k1], xs, GRID)), s2=norm(C.to_grid(I["C"][:, k2], xs, GRID)))
    tinfo[lab] = dict(K=I["K"], auc=auc.tolist(), spiky=I["spiky"].tolist(), use=use.tolist(), k1=int(k1), k2=int(k2))
    print(lab, "K", I["K"], "AUC", np.round(auc, 2), "spiky", I["spiky"].astype(int), "use", np.round(use, 2),
          "-> DS1", k1, "DS2", k2)
avg = {k: np.nanmean(np.stack([per[l][k] for l in C.TEMPL]), axis=0) for k in ("s1", "s2")}
rbm = {}
for k in ("s1", "s2"):
    a, b = per["m26"][k], per["m61"][k]
    m = np.isfinite(a) & np.isfinite(b)
    rbm[k] = float(np.corrcoef(a[m], b[m])[0, 1])
print(AL, "signature agreement m26 vs m61:", {k: round(v, 2) for k, v in rbm.items()})


# ------------------------------------------------------------------ registration and component choice in one mouse
def side_curve(sig, side):
    n = GRID.size
    g = sig[:n] if side == "upper" else sig[n:]
    ok = np.isfinite(g)
    return GRID[ok], g[ok]


def match(lab, S1, S2):
    r, I = R[lab], ICA[lab]
    xs = C.ALIGN[AL](r)
    clean = [j for j in range(I["K"]) if not I["spiky"][j]]
    use = np.abs(I["act"]).mean(axis=0) * I["size"]
    use = use / use.sum()
    clean = [j for j in clean if use[j] >= 0.05]
    best = None
    for i in clean:
        for j in clean:
            if i == j:
                continue
            tot, regs = 0.0, {}
            for side in ("upper", "lower"):
                rows = np.where(np.isfinite(xs[side]) & (xs[side] >= FIT[0]) & (xs[side] <= FIT[1]))[0]
                if rows.size < 4:
                    continue
                g1x, g1 = side_curve(S1, side)
                g2x, g2 = side_curve(S2, side)
                if g1x.size < 4 or g2x.size < 4:
                    continue
                ci, cj = I["C"][rows, i], I["C"][rows, j]
                bs = None
                for k in KS:
                    for s in SS:
                        xp = k * xs[side][rows] + s
                        t1 = np.interp(xp, g1x, g1, left=np.nan, right=np.nan)
                        t2 = np.interp(xp, g2x, g2, left=np.nan, right=np.nan)
                        m = np.isfinite(t1) & np.isfinite(t2)
                        if m.sum() < 4:
                            continue
                        v = np.corrcoef(ci[m], t1[m])[0, 1] + np.corrcoef(cj[m], t2[m])[0, 1]
                        if bs is None or v > bs[0]:
                            bs = (v, k, s)
                if bs:
                    tot += bs[0]
                    regs[side] = (float(bs[1]), float(bs[2]), float(bs[0] / 2))
            if best is None or tot > best[0]:
                best = (tot, i, j, regs)
    return dict(k1=int(best[1]), k2=int(best[2]), reg=best[3], match=float(best[0]))


def scores(lab, k1, k2):
    I = ICA[lab]
    a1 = np.maximum(I["act"][:, k1], 0) * I["size"][k1]
    a2 = np.maximum(I["act"][:, k2], 0) * I["size"][k2]
    s = np.where(a1 + a2 > 0, (a1 - a2) / np.maximum(a1 + a2, 1e-12), np.nan)
    typ = np.where(s > CUT, 1, np.where(s < -CUT, 2, 3))
    return s, typ


out = dict(align=AL, templates=tinfo, signature_agreement=rbm, mice={})
save = {"grid": GRID, "s1": avg["s1"], "s2": avg["s2"]}
for lab in C.TEMPL:
    save["s1_" + lab], save["s2_" + lab] = per[lab]["s1"], per[lab]["s2"]
for lab in C.TEMPL + C.TARGETS:
    if lab in C.TEMPL:
        other = [l for l in C.TEMPL if l != lab][0]
        S1, S2 = per[other]["s1"], per[other]["s2"]
    else:
        S1, S2 = avg["s1"], avg["s2"]
    mt = match(lab, S1, S2)
    sc, typ = scores(lab, mt["k1"], mt["k2"])
    r = R[lab]
    old = C.old_types(r)
    both = (old != 3) & (typ != 3)
    o = dict(mt, n=int(r.n), old={k: int((old == k).sum()) for k in (1, 2, 3)}, new={k: int((typ == k).sum()) for k in (1, 2, 3)},
             agree=float((old[both] == typ[both]).mean()) if both.any() else None,
             si_old=r._si_without(old), si_new=r._si_without(typ))
    if lab in C.TEMPL:
        o["picked_same_as_own"] = [mt["k1"] == tinfo[lab]["k1"], mt["k2"] == tinfo[lab]["k2"]]
    out["mice"][lab] = o
    save["score_" + lab], save["types_" + lab] = sc, typ
    save["C_" + lab] = ICA[lab]["C"]
    save["act_" + lab] = ICA[lab]["act"]
    save["spiky_" + lab] = ICA[lab]["spiky"]
    print(lab, "pick DS1 IC%d DS2 IC%d match %.2f reg %s" % (mt["k1"], mt["k2"], mt["match"], mt["reg"]),
          "| old", o["old"], "new", o["new"], "agree", None if o["agree"] is None else round(o["agree"], 2),
          "SI old", None if o["si_old"] is None else round(o["si_old"], 2), "new", None if o["si_new"] is None else round(o["si_new"], 2),
          o.get("picked_same_as_own", ""))
json.dump(out, open(os.path.join(OUTD, "sig2_%s.json" % AL), "w"), indent=1)
np.savez_compressed(os.path.join(OUTD, "sig2_%s.npz" % AL), **save)
