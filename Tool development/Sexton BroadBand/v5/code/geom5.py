"""Track geometry of every record, from its own labels: does the window start or end inside the hippocampus,
does the track meet the layers in reverse (a dentate run above a CA1 run: a shank that leaves the hippocampus
through CA1, or meets it from below), and how long is the labeled hippocampal span along the shank.

Every training window of the Allen pipeline and the hand-labeled sets enters the dorsal hippocampus from the
cortex; some IBL tracks start inside it or cross it back out (STATUS, tick 5). This tags each record so that
scores can be split by geometry. Labels are read only to describe the track; nothing is trained or chosen here.

    python geom5.py            writes <SEXTON5_ROOT>/bench/geom5.json
"""
import json

import numpy as np

import v5path
from v5path import OUT
from cohort import load
from io4 import write

CA1, DG, CA3 = {3, 4, 5, 6}, {7, 8, 9, 10}, {11, 12}


def region(c):
    return "CA1" if c in CA1 else "DG" if c in DG else "CA3" if c in CA3 else None


def geometry(depth, y):
    ok = y >= 0
    d, lab = np.asarray(depth, float)[ok], np.asarray(y)[ok]
    if not len(d):
        return dict(labeled=False)
    o = np.argsort(d, kind="stable")      # shallow first
    d, lab = d[o], lab[o]
    reg = [region(int(c)) for c in lab]
    hip = [i for i, r in enumerate(reg) if r]
    if not hip:
        return dict(labeled=True, hippocampus=False)
    top, bottom = d[hip[0]], d[hip[-1]]
    runs = []
    for r in reg:
        if r and (not runs or runs[-1] != r):
            runs.append(r)
    rev = any(runs[i] == "DG" and "CA1" in runs[i + 1:] for i in range(len(runs)))
    return dict(labeled=True, hippocampus=True, span_um=float(bottom - top),
                starts_inside=bool(top - d[0] < 100), ends_inside=bool(d[-1] - bottom < 100),
                reversed=bool(rev), runs="-".join(runs[:10]))


def category(g):
    if not g.get("hippocampus"):
        return "no hippocampus"
    if g["reversed"]:
        return "reversed pass"
    if g["starts_inside"]:
        return "starts inside"
    if g["span_um"] > 1600:
        return "long span"
    return "typical"


def main():
    out = {}
    for r in load():
        g = geometry(r["depth"], r["y"])
        g["category"] = category(g)
        out[r["key"]] = dict(source=r["source"], unit=r["unit"], **g)
    counts = {}
    for v in out.values():
        counts.setdefault(v["source"], {}).setdefault(v["category"], 0)
        counts[v["source"]][v["category"]] += 1
    for s, c in sorted(counts.items()):
        print(s, c, flush=True)
    write(OUT / "bench" / "geom5.json", dict(counts=counts, records=out))


if __name__ == "__main__":
    main()
