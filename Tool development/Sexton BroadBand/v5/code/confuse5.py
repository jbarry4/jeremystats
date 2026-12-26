"""Where the within-one misses are: which label is called what, how far each miss is from a labeled boundary,
and how far each decoded boundary sits from the labeled one. Diagnostic only; nothing here is chosen by it.

    python confuse5.py --arms phys10 --splits ibl allen f0 f1 --frame physio --label c_phys10

Writes <SEXTON5_ROOT>/bench/<label>.json. Tune half (folds 0 and 1) unless --half all.
"""
import argparse
from collections import Counter, defaultdict

import numpy as np

import v5path
from v5path import OUT
from cohort import load, split
from score import hit
from io4 import write
from bench5 import probs, run_ids
from decode5 import decode
from relabel5 import FRAMES, frame

NAMES = ["ctx", "wm", "alv", "ca1so", "ca1sp", "ca1sr", "ca1slm", "ml_up", "gcl", "hil", "ml_lo", "ca3", "ca2",
         "sub", "th", "other"]


def runs_of(seq):
    """(class, first index, last index) for each run of equal values."""
    out, start = [], 0
    for i in range(1, len(seq) + 1):
        if i == len(seq) or seq[i] != seq[start]:
            out.append((int(seq[start]), start, i - 1))
            start = i
    return out


def boundaries(seq, d):
    """Labeled transitions a->b at depth midway between the two contacts (ignoring unlabeled -1)."""
    out = []
    ok = np.flatnonzero(seq >= 0)
    for i, j in zip(ok[:-1], ok[1:]):
        if seq[i] != seq[j]:
            out.append((int(seq[i]), int(seq[j]), float((d[i] + d[j]) / 2)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", required=True)
    ap.add_argument("--splits", nargs="+", default=["ibl", "allen", "f0", "f1"])
    ap.add_argument("--frame", choices=FRAMES, default="published")
    ap.add_argument("--label", required=True)
    ap.add_argument("--half", choices=("tune", "all"), default="tune")
    a = ap.parse_args()
    rows = frame(load(), a.frame)
    result = dict(arms=a.arms, frame=a.frame, half=a.half, splits={})
    for name in a.splits:
        _, _, dev = split(rows, name)
        keep = None
        for arm in a.arms:
            ids = set(run_ids(arm, name))
            keep = ids if keep is None else keep & ids
        dev = [r for r in dev if r["key"] in keep and (a.half == "all" or r["fold"] <= 1)]
        p, trans, n = probs(a.arms, name, dev)
        per_src = defaultdict(lambda: dict(n=0, hits=0, miss_pairs=Counter(), miss_far=Counter(),
                                           cls_n=Counter(), cls_hit=Counter(), disp=defaultdict(list),
                                           unmatched=Counter(), label_b=Counter()))
        for r in dev:
            d, y = r["depth"], r["y"]
            pred = decode(p[r["key"]], d, trans, 0., "order")
            ok = y >= 0
            near = hit(pred, y, 1)
            lb = boundaries(y, d)
            cb = boundaries(pred, d)
            bd = np.array([b[2] for b in lb]) if lb else np.array([1e9])
            for src in (r["source"], "all"):
                s = per_src[src]
                s["n"] += int(ok.sum())
                s["hits"] += int((near & ok).sum())
                for i in np.flatnonzero(ok):
                    s["cls_n"][NAMES[y[i]]] += 1
                    if near[i]:
                        s["cls_hit"][NAMES[y[i]]] += 1
                    else:
                        s["miss_pairs"][f"{NAMES[y[i]]}>{NAMES[pred[i]]}"] += 1
                        far = float(np.min(np.abs(bd - d[i])))
                        s["miss_far"]["<=40" if far <= 40 else "40-100" if far <= 100 else "100-200" if far <= 200
                                      else ">200"] += 1
                # Displacement of each labeled boundary to the nearest decoded boundary of the same type.
                for (fa, fb, z) in lb:
                    key = f"{NAMES[fa]}>{NAMES[fb]}"
                    s["label_b"][key] += 1
                    same = [c[2] for c in cb if c[0] == fa and c[1] == fb]
                    if same:
                        dz = min(same, key=lambda q: abs(q - z)) - z
                        if abs(dz) <= 300:
                            s["disp"][key].append(dz)
                            continue
                    s["unmatched"][key] += 1
        out = {}
        for src, s in per_src.items():
            total = max(s["n"], 1)
            misses = total - s["hits"]
            out[src] = dict(
                contacts=s["n"], within1=round(100 * s["hits"] / total, 2),
                miss_share_by_distance={k: round(100 * v / max(misses, 1), 1) for k, v in s["miss_far"].items()},
                top_misses=[(k, round(100 * v / total, 2)) for k, v in s["miss_pairs"].most_common(25)],
                class_within1={c: [s["cls_n"][c], round(100 * s["cls_hit"][c] / s["cls_n"][c], 1)]
                               for c in NAMES if s["cls_n"][c]},
                boundaries={k: dict(labeled=s["label_b"][k], matched=len(s["disp"][k]),
                                    unmatched=s["unmatched"][k],
                                    median_um=round(float(np.median(s["disp"][k])), 1) if s["disp"][k] else None,
                                    mad_um=round(float(np.median(np.abs(np.array(s["disp"][k])
                                                                         - np.median(s["disp"][k])))), 1)
                                    if s["disp"][k] else None,
                                    within20=round(100 * float(np.mean(np.abs(s["disp"][k]) <= 20)), 1)
                                    if s["disp"][k] else None)
                            for k, _ in s["label_b"].most_common(20)})
        result["splits"][name] = dict(members=n, sources=out)
        al = out["all"]
        print(name, "within1", al["within1"], "miss by distance to a labeled boundary", al["miss_share_by_distance"])
        print("  top misses", al["top_misses"][:12])
        print("  class within1", al["class_within1"])
        for k, v in al["boundaries"].items():
            print("  boundary", k, v)
    write(OUT / "bench" / f"{a.label}.json", result)


if __name__ == "__main__":
    main()
