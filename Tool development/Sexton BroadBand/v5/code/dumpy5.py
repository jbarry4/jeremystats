"""Write the scored labels (y) and row depths of every admitted probe of the chosen sources, for checks run off the
cluster. Labels only; no model, no features.

    python -B dumpy5.py ibl [allen_vbn ...]

Writes <SEXTON5_ROOT>/bench/labels_<sources>.json: {unit: {source, mouse, fold, depth: [...], y: [...]}}.
"""
import sys

import numpy as np

import v5path
from v5path import OUT
from cohort import load
from io4 import write


def main(sources):
    out = {}
    for r in load():
        if r["source"] not in sources:
            continue
        out[r["unit"]] = dict(source=r["source"], mouse=r["mouse"], fold=r["fold"], tier=r["tier"],
                              depth=[float(v) for v in np.asarray(r["depth"])],
                              y=[int(v) for v in np.asarray(r["y"])])
    write(OUT / "bench" / f"labels_{'_'.join(sources)}.json", out)
    print("Wrote", len(out), "probes")


if __name__ == "__main__":
    main(sys.argv[1:])
