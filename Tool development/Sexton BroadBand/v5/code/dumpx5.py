"""Write per-contact band powers (the network's own input columns) of every admitted probe of the chosen sources,
for checks run off the cluster against a source's own published features. No model, no labels used.

    python -B dumpx5.py ibl [allen_vbn ...] [--vcfix]

--vcfix: Visual Coding raw records in the right channel order (vcfix5.py); the file name gains "_vcfix".

Writes <SEXTON5_ROOT>/bench/powers_<sources>.json: {unit: {source, key, mouse, fold, depth, bad, power: [band][contact]}} where power
is column 0 of each of the 7 bands (log power relative to the probe's median contact), averaged over blocks.
"""
import sys

import numpy as np

import v5path
from v5path import OUT
from cohort import load
from io4 import write
from features import BANDS, PER_BAND


def main(sources):
    fix = "--vcfix" in sources
    sources = [s for s in sources if s != "--vcfix"]
    rows = load()
    if fix:
        from vcfix5 import apply_fix
        rows, n = apply_fix(rows)
        print("Re-read Visual Coding raw records", n)
    out = {}
    for r in rows:
        if r["source"] not in sources:
            continue
        x = np.asarray(r["x"], float)          # (blocks, contacts, features)
        p = x.mean(0)
        out[r["unit"]] = dict(source=r["source"], key=r["key"], mouse=r["mouse"], fold=r["fold"], depth=[float(v) for v in np.asarray(r["depth"])],
                              bad=[bool(v) for v in np.asarray(r["bad"])],
                              power=[[round(float(v), 4) for v in p[:, b * PER_BAND]] for b in range(len(BANDS))])
    write(OUT / "bench" / f"powers_{'_'.join(sources)}{'_vcfix' if fix else ''}.json", out)
    print("Wrote", len(out), "probes")


if __name__ == "__main__":
    main(sys.argv[1:])
