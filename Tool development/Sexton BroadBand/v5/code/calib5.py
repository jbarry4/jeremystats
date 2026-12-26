"""How far a new lab's own label frame can be learned from a few labeled mice, with one offset or with two
(one above the hippocampal fissure, one below it). Diagnostic for the calibrated protocol; inference only.

    python calib5.py --arms phys10 --splits ibl allen --frame physio --label k_phys10

Per probe, the decoded calls are re-read with a depth shift field s(z): s_top above the called fissure,
s_bottom below it, blended linearly over 200 um around it (one offset: s_top == s_bottom). For each source,
k mice are drawn (by a fixed hash rule, 200 draws), the shift pair that maximizes within-one on their probes
is chosen, and the source's other mice are scored with it. Within one contact and within 40 um are reported.
"""
import argparse
import hashlib
from collections import defaultdict

import numpy as np

import v5path
from v5path import OUT
from cohort import load, split
from score import hit
from io4 import write
from bench5 import probs, within_um
from decode5 import decode
from relabel5 import FRAMES, frame

SHIFTS = np.arange(-160, 161, 20)
BLEND = 100.


def fissure(call, d):
    """Depth between the first slm run and the ml_up below it, else between the last CA1-side contact
    (classes 2 to 6) and the first dentate-side contact (7 to 10) below it."""
    slm = np.flatnonzero(call == 6)
    if len(slm):
        below = np.flatnonzero((call == 7) & (np.arange(len(call)) > slm[0]))
        if len(below):
            return .5 * float(d[slm[slm < below[0]][-1]] + d[below[0]])
    ca1 = np.flatnonzero(np.isin(call, (2, 3, 4, 5, 6)))
    dg = np.flatnonzero(np.isin(call, (7, 8, 9, 10)))
    if len(ca1) and len(dg) and dg[-1] > ca1[0]:
        first = dg[dg > ca1[0]]
        if len(first):
            return .5 * float(d[ca1[ca1 < first[0]][-1]] + d[first[0]])
    return None


def reread(p, d, field):
    """Probabilities at depth d + field(d) (calls move up by the shift where it is positive)."""
    q = d + field
    return np.stack([np.interp(q, d, p[:, c]) for c in range(p.shape[1])], 1)


def tables(p, d, y, trans):
    ok = y >= 0
    base = decode(p, d, trans, 0., "order")
    zf = fissure(base, d)
    t1 = np.zeros((len(SHIFTS), len(SHIFTS)))
    t4 = np.zeros_like(t1)
    for i, a in enumerate(SHIFTS):
        for j, b in enumerate(SHIFTS):
            if zf is None and j != i:
                t1[i, j], t4[i, j] = t1[i, i] if j > i else np.nan, np.nan
                continue
            if zf is None:
                field = np.full(len(d), float(a))
            else:
                w = np.clip((d - (zf - BLEND)) / (2 * BLEND), 0, 1)
                field = (1 - w) * a + w * b
            call = decode(reread(p, d, field), d, trans, 0., "order")
            t1[i, j] = float(hit(call, y, 1)[ok].mean())
            t4[i, j] = within_um(call, y, d)
    if zf is None:
        # Without a called fissure only the single offset is defined; copy it along each row.
        diag1, diag4 = np.diag(t1).copy(), np.diag(t4).copy()
        t1 = np.repeat(diag1[:, None], len(SHIFTS), 1)
        t4 = np.repeat(diag4[:, None], len(SHIFTS), 1)
    return t1, t4, zf is not None


def draw(mice, k, n, tag):
    out = []
    for i in range(n):
        order = sorted(mice, key=lambda m: hashlib.sha256(f"calib5|{tag}|{i}|{m}".encode()).digest())
        out.append(set(order[:k]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", required=True)
    ap.add_argument("--splits", nargs="+", default=["ibl", "allen"])
    ap.add_argument("--frame", choices=FRAMES, default="published")
    ap.add_argument("--label", required=True)
    ap.add_argument("--ks", nargs="+", type=int, default=[2, 4, 8])
    ap.add_argument("--draws", type=int, default=200)
    a = ap.parse_args()
    rows = frame(load(), a.frame)
    zero = int(np.flatnonzero(SHIFTS == 0)[0])
    result = dict(arms=a.arms, frame=a.frame, shifts=SHIFTS.tolist(), blend_um=BLEND, splits={})
    for name in a.splits:
        _, _, dev = split(rows, name)
        p, trans, n = probs(a.arms, name, dev)
        per = defaultdict(list)
        for r in dev:
            t1, t4, has = tables(p[r["key"]], r["depth"], r["y"], trans)
            per[r["source"]].append(dict(mouse=r["mouse"], fold=r["fold"], t1=t1, t4=t4, fissure=has))
        out = {}
        for src, g in sorted(per.items()):
            mice = sorted({x["mouse"] for x in g})
            T1 = np.array([x["t1"] for x in g])
            T4 = np.array([x["t4"] for x in g])
            m = np.array([x["mouse"] for x in g])
            e = dict(probes=len(g), mice=len(mice), with_fissure=int(sum(x["fissure"] for x in g)),
                     zero_shot=dict(w1=round(100 * T1[:, zero, zero].mean(), 2), w40=round(100 * T4[:, zero, zero].mean(), 2)))
            mean1 = np.nanmean(T1, 0)
            i1 = int(np.nanargmax(np.diag(mean1)))
            ij = np.unravel_index(int(np.nanargmax(mean1)), mean1.shape)
            e["oracle_source"] = dict(one=[int(SHIFTS[i1]), round(100 * mean1[i1, i1], 2)],
                                      two=[int(SHIFTS[ij[0]]), int(SHIFTS[ij[1]]), round(100 * mean1[ij], 2),
                                           round(100 * np.nanmean(T4, 0)[ij], 2)])
            for k in a.ks:
                if len(mice) <= k + 2:
                    continue
                res = defaultdict(list)
                for cal in draw(mice, k, a.draws, f"{name}|{src}|{k}"):
                    c = np.isin(m, list(cal))
                    cm = np.nanmean(T1[c], 0)
                    d1 = int(np.nanargmax(np.diag(cm)))
                    d2 = np.unravel_index(int(np.nanargmax(cm)), cm.shape)
                    res["zero_w1"].append(T1[~c, zero, zero].mean())
                    res["zero_w40"].append(T4[~c, zero, zero].mean())
                    res["one_w1"].append(T1[~c, d1, d1].mean())
                    res["one_w40"].append(T4[~c, d1, d1].mean())
                    res["two_w1"].append(np.nanmean(T1[~c][:, d2[0], d2[1]]))
                    res["two_w40"].append(np.nanmean(T4[~c][:, d2[0], d2[1]]))
                    res["two_pair"].append((int(SHIFTS[d2[0]]), int(SHIFTS[d2[1]])))
                e[f"k{k}"] = {kk: round(100 * float(np.mean(v)), 2) for kk, v in res.items() if kk != "two_pair"}
                pairs = np.array(res["two_pair"])
                e[f"k{k}"]["median_pair"] = [float(np.median(pairs[:, 0])), float(np.median(pairs[:, 1]))]
            out[src] = e
            print(name, src, e, flush=True)
        # Probe-weighted totals across sources (each source calibrated on its own mice).
        tot = {}
        for key in ["zero_shot"] + [f"k{k}" for k in a.ks]:
            vals = [(out[s]["probes"], out[s][key]) for s in out if key in out[s]]
            if vals:
                N = sum(v[0] for v in vals)
                tot[key] = {kk: round(sum(nn * v[kk] for nn, v in vals) / N, 2) for kk in vals[0][1]
                            if kk != "median_pair"}
        out["all"] = tot
        print(name, "all", tot, flush=True)
        result["splits"][name] = dict(members=n, sources=out)
    write(OUT / "bench" / f"{a.label}.json", result)


if __name__ == "__main__":
    main()
