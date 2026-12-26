"""How high can within-one agreement go when the labels themselves carry a per-probe registration error?

    python ceiling5.py --frame physio --label ceiling5

Labels only; no model. For each scored probe, a copy of its labels is moved along the probe by a random
offset drawn from N(0, sigma^2) (20 draws per probe) and scored against the labels as they are. The result is
the within-one (and within-40-um) score that a perfect placement would get if the published label of every
probe were off by such an offset. Constant source offsets are a separate matter (relabel5.py).
"""
import argparse
from collections import defaultdict

import numpy as np

import v5path
from v5path import OUT
from cohort import load
from policy import MAIN
from score import hit
from io4 import write
from bench5 import within_um
from relabel5 import FRAMES, frame, moved

SIGMAS = (0, 20, 30, 40, 50, 60, 80, 100, 125)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frame", choices=FRAMES, default="published")
    ap.add_argument("--label", required=True)
    ap.add_argument("--draws", type=int, default=20)
    a = ap.parse_args()
    rows = [r for r in frame(load(), a.frame) if r["source"] in MAIN and r["crossing"]]
    rng = np.random.default_rng(20261224)
    acc = defaultdict(lambda: defaultdict(list))
    for r in rows:
        d, y = np.asarray(r["depth"], float), r["y"]
        for sigma in SIGMAS:
            w1, w4 = [], []
            for s in rng.normal(0, sigma, a.draws) if sigma else [0.]:
                z = moved(y, d, float(s))
                ok = (y >= 0) & (z >= 0)
                if ok.sum() < 5:
                    continue
                w1.append(float(hit(z, y, 1)[ok].mean()))
                w4.append(within_um(np.where(z >= 0, z, -2), np.where(ok, y, -1), d))
            if w1:
                for src in (r["source"], "all"):
                    acc[src][sigma].append((np.mean(w1), np.mean(w4)))
    out = {}
    for src, per in sorted(acc.items()):
        out[src] = {str(s): dict(probes=len(v), within1=round(100 * float(np.mean([x[0] for x in v])), 2),
                                 within40=round(100 * float(np.mean([x[1] for x in v])), 2))
                    for s, v in sorted(per.items())}
        print(src, " ".join(f"sigma {s}: {e['within1']}/{e['within40']}" for s, e in out[src].items()), flush=True)
    write(OUT / "bench" / f"{a.label}.json", dict(frame=a.frame, sigmas=list(SIGMAS), draws=a.draws, sources=out))


if __name__ == "__main__":
    main()
