# -*- coding: utf-8 -*-
"""Pool h3true5.py results by protocol and half, like the s10 summary of 2026-12-24. Local only.

    python h3sum.py --arms pspa pspl --label s10 [--results ../results] [--out h3true_s10_summary_pspl.json]

Known lab = splits f0 to f4 (tune half = f0 and f1, report half = f2 to f4); IBL and Allen held out by fold
(tune = folds 0 and 1, report = folds 2 to 4). Each metric is the probe-weighted mean of the splits' means.
"""
import argparse
import json
from pathlib import Path

PROT = {"known": ("f0", "f1", "f2", "f3", "f4"), "ibl": ("ibl",), "allen": ("allen",)}
MET = ("l_within1", "r_within1", "r_exact", "both_called", "ca1_called_top", "upper_called_ca3_other")


def pooled(h, off, view, half, metric, splits):
    tot, n = 0., 0
    for s in splits:
        blk = h["splits"].get(s)
        if not blk:
            continue
        offs = blk["offsets"]
        key = str(int(off)) if str(int(off)) in offs else str(float(off))
        part = offs[key][view].get(half)
        m = part.get(metric) if part else None
        if not m or not m.get("n"):
            continue
        tot += m["mean"] * m["n"]
        n += m["n"]
    return [round(tot / n, 2), n] if n else [None, 0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", required=True)
    ap.add_argument("--label", default="s10")
    ap.add_argument("--results", default=str(Path(__file__).resolve().parent.parent / "results"))
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    res = Path(a.results)
    out = {}
    for arm in a.arms:
        h = json.loads((res / ("h3true_%s_%s.json" % (arm, a.label))).read_text())
        for off in h["offsets"]:
            for view in ("full", "cut", "true"):
                for half in ("tune", "report", "all"):
                    for p, sp in PROT.items():
                        out["%s|%d|%s|%s|%s" % (arm, off, view, p, half)] = {
                            m: pooled(h, off, view, half, m, sp) for m in MET}
    if a.out:
        (res / a.out).write_text(json.dumps(out, indent=1))
    for half in ("tune", "report"):
        print("==", half, "half: layers (regions), both blades called, labeled CA1 called cortex/wm/alveus")
        for arm in a.arms:
            for off in (440, 640, 840):
                cells = []
                for p in PROT:
                    k = "%s|%d|true|%s|%s" % (arm, off, p, half)
                    if k not in out:
                        continue
                    v = out[k]
                    cells.append("%s %s (%s), %s, %s" % (p, v["l_within1"][0], v["r_within1"][0],
                                                         v["both_called"][0], v["ca1_called_top"][0]))
                print("  %-6s %d | %s" % (arm, off, " | ".join(cells)))


if __name__ == "__main__":
    main()
