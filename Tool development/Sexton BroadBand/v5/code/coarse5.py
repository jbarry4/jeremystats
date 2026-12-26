"""Coarse-region accuracy of a v5 arm (2026-12-24, the user's question: "outside of layer specific accuracy what is
the less detailed accuracy like? CA1, suprablade DG, hilus, infrablade DG, and generally getting those right").

    job5.sh coarse5.py --arms pns --label coarse_pns [--frame physio]

Same probes, ensemble and decoder as bench5 (v5 decoder: order mode, gain 0). Every contact's call and label are
mapped to coarse regions before scoring:
  region level: cortex | white matter and alveus | CA1 (so, sp, sr, slm) | upper (suprapyramidal) blade = upper
                molecular layer + the granule rows on its side | hilus | lower (infrapyramidal) blade = lower granule
                rows + lower molecular layer | CA3/CA2 | other (subiculum, thalamus, other)
  broad level:  CA1 | dentate gyrus (both blades and the hilus) | CA3/CA2 | outside the hippocampus
The granule layer is one class in Sexton; its rows go to the upper blade when they sit above the hilus (or, with no
hilus in the sequence, nearer the upper molecular layer than the lower one), to the lower blade otherwise. The same
rule is applied to the call and to the label, each on its own sequence.

Per probe: share of labeled contacts right (exact), right within one contact (as Sexton's main score), within 40 um;
per region: recall (labeled contacts of the region whose call is that region within one contact), whether a region
present in the labels (2 or more contacts) is called at all, and how far the called region's centre sits from the
labeled centre. Means over probes, by protocol and half (tune = folds 0-1, report = folds 2-4).
"""
import argparse

import numpy as np

import v5path  # noqa: F401
from v5path import OUT
from cohort import load, split
from score import hit
from io4 import write
from decode5 import decode
from relabel5 import FRAMES, frame
import bench5 as B

REGIONS = ["cortex", "white matter/alveus", "CA1", "upper blade", "hilus", "lower blade", "CA3/CA2", "other"]
BROAD = ["CA1", "dentate gyrus", "CA3/CA2", "outside"]
KEY4 = ["CA1", "upper blade", "hilus", "lower blade"]
BASE = {0: 0, 1: 1, 2: 1, 3: 2, 4: 2, 5: 2, 6: 2, 7: 3, 9: 4, 10: 5, 11: 6, 12: 6, 13: 7, 14: 7, 15: 7}
TO_BROAD = {0: 3, 1: 3, 2: 0, 3: 1, 4: 1, 5: 1, 6: 2, 7: 3}


def regions(seq):
    """16-class sequence (-1 = unlabeled) to region codes (-1 kept)."""
    seq = np.asarray(seq, int)
    out = np.full(len(seq), -1, int)
    for c, r in BASE.items():
        out[seq == c] = r
    g = np.flatnonzero(seq == 8)
    if len(g):
        hil = np.flatnonzero(seq == 9)
        up, lo = np.flatnonzero(seq == 7), np.flatnonzero(seq == 10)
        ca1 = np.flatnonzero(np.isin(seq, (3, 4, 5, 6)))
        for i in g:
            if len(hil):
                if i < hil.min():
                    side = 3
                elif i > hil.max():
                    side = 5
                else:
                    side = 3 if (len(up) and (not len(lo) or np.min(abs(up - i)) <= np.min(abs(lo - i)))) else 5
            elif len(up) or len(lo):
                du = np.min(abs(up - i)) if len(up) else np.inf
                dl = np.min(abs(lo - i)) if len(lo) else np.inf
                side = 3 if du <= dl else 5
            else:
                side = 3 if len(ca1) and ca1.min() < i else 5
            out[i] = side
    return out


def broad(r):
    out = np.full(len(r), -1, int)
    for a, b in TO_BROAD.items():
        out[r == a] = b
    return out


def within_um(p, y, d, tol=40.):
    ok = y >= 0
    near = abs(d[:, None] - d[None, :]) <= tol + 1e-3
    return float(((p[:, None] == y[None, :]) & near).any(1)[ok].mean())


def probe_stats(pred, y, d):
    rp, ry = regions(pred), regions(y)
    bp, by = broad(rp), broad(ry)
    ok = ry >= 0
    s = dict(r_exact=float((rp == ry)[ok].mean()), r_within1=float(hit(rp, ry, 1)[ok].mean()),
             r_within40=within_um(rp, ry, d), b_exact=float((bp == by)[ok].mean()),
             b_within1=float(hit(bp, by, 1)[ok].mean()), l_within1=float(hit(pred, y, 1)[ok].mean()))
    near = hit(rp, ry, 1)
    for k, name in enumerate(REGIONS):
        m = ry == k
        if m.sum() >= 1:
            s["recall|" + name] = float(near[m].mean())
        if m.sum() >= 2:
            found = rp == k
            s["found|" + name] = float(found.any())
            if found.any():
                s["centre_um|" + name] = float(abs(d[found].mean() - d[m].mean()))
    for k, name in enumerate(BROAD):
        m = by == k
        if m.sum() >= 1:
            s["brecall|" + name] = float(hit(bp, by, 1)[m].mean())
    have = [n for n in KEY4 if ("found|" + n) in s]
    if have:
        s["all_key_within100"] = float(all(s.get("centre_um|" + n, np.inf) <= 100 for n in have))
        s["all_key_found"] = float(all(s["found|" + n] for n in have))
    return s


def summarize(group):
    if not group:
        return None
    keys = sorted({k for g in group for k in g if k not in ("key", "source", "mouse", "fold")})
    out = dict(probes=len(group))
    for k in keys:
        v = [g[k] for g in group if k in g]
        if k.startswith("centre_um|"):
            out[k] = dict(n=len(v), median=round(float(np.median(v)), 1),
                          within40=round(100 * float(np.mean(np.array(v) <= 40)), 1),
                          within100=round(100 * float(np.mean(np.array(v) <= 100)), 1))
        else:
            out[k] = dict(n=len(v), mean=round(100 * float(np.mean(v)), 2))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--frame", choices=FRAMES, default="physio")
    a = ap.parse_args()
    rows = frame(load(), a.frame)
    per = {}
    for name in B.SPLITS:
        _, _, dev = split(rows, name)
        keep = set(B.run_ids(a.arms[0], name))
        dev = [r for r in dev if r["key"] in keep]
        p, trans, n = B.probs(a.arms, name, dev)
        out = []
        for r in dev:
            pred = decode(p[r["key"]], r["depth"], trans, 0., "order")
            s = probe_stats(np.asarray(pred), np.asarray(r["y"]), np.asarray(r["depth"], float))
            s.update(key=r["key"], source=r["source"], mouse=r["mouse"], fold=r["fold"])
            out.append(s)
        per[name] = out
        print(name, n, "members", len(out), "probes", flush=True)
    result = dict(arms=a.arms, frame=a.frame, regions=REGIONS, broad=BROAD, protocols={})
    folds = [x for s in B.SPLITS if s.startswith("f") for x in per[s]]
    for proto, group in (("known_lab", folds), ("new_lab_ibl", per["ibl"]), ("new_lab_allen", per["allen"])):
        block = {}
        for half, keep in (("tune", lambda x: x["fold"] <= 1), ("report", lambda x: x["fold"] >= 2),
                           ("all", lambda x: True)):
            g = [x for x in group if keep(x)]
            block[half] = dict(all=summarize(g), **{src: summarize([x for x in g if x["source"] == src])
                                                    for src in sorted({x["source"] for x in g})})
        result["protocols"][proto] = block
        s = block["report"]["all"]
        print(a.label, proto, "report", "layers w1 %.1f" % s["l_within1"]["mean"],
              "regions exact %.1f w1 %.1f w40 %.1f" % (s["r_exact"]["mean"], s["r_within1"]["mean"], s["r_within40"]["mean"]),
              "broad exact %.1f w1 %.1f" % (s["b_exact"]["mean"], s["b_within1"]["mean"]),
              " ".join("%s %.1f" % (n, s["recall|" + n]["mean"]) for n in KEY4), flush=True)
    write(OUT / "bench" / f"{a.label}.json", result)
    write(OUT / "bench" / f"{a.label}_probes.json", per)


if __name__ == "__main__":
    main()
