"""The brain's dorsal surface over Sextant's box: web/seahorse/sextant/brain_surface.json

    python tools/sextant/surface.py

Seahorse's Sextant reveal turns every probe into (entry AP, entry ML, depth,
tilts) and back, which needs the brain surface over the craniotomy. Read from
the whole-brain volume, that meant waiting for 2.6 MB (and, behind it, every
other section volume) before the first stop could play -- 4.5 s after the
click on a fresh visit (measured 2026-11-28). This grid is the same surface
(sextant10, Allen CCFv3 at 10 um, right hemisphere) every 50 um: ~20 KB.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, APP)

from backend.sextant import atlas as A  # noqa: E402

STEP = 50


def main():
    atl = A.load()
    atl.surface_dv(atl.origin[0], atl.origin[2])          # builds the 10 um surface
    surf = atl._surface
    ap0, ml0 = int(atl.origin[0]), int(atl.origin[2])
    n_ap = int(atl.shape[0] * atl.um // STEP)
    n_ml = int(atl.shape[2] * atl.um // STEP)
    rows = []
    for i in range(n_ap):
        r = []
        for k in range(n_ml):
            v = surf[min(atl.shape[0] - 1, int((i * STEP + STEP / 2) // atl.um)),
                     min(atl.shape[2] - 1, int((k * STEP + STEP / 2) // atl.um))]
            r.append(None if not np.isfinite(v) else int(v))
        rows.append(r)
    out = {"what": "DV (CCF um) of the brain's dorsal surface; rows AP, columns ML (right hemisphere; mirror ML about 5700)",
           "ap0": ap0, "ml0": ml0, "step": STEP, "dv": rows,
           "source": "web/seahorse/sextant10.shb.gz (Allen CCFv3 2017, 10 um)"}
    p = os.path.join(APP, "web", "seahorse", "sextant", "brain_surface.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    print("wrote", p, os.path.getsize(p), "bytes", n_ap, "x", n_ml)


if __name__ == "__main__":
    main()
