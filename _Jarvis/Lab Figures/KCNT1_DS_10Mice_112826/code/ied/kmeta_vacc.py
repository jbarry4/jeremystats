"""Root Canal's Meta Workflow (backend/rcmeta.py) on KCNT1, on a VACC compute node, with Jarvis's own engine and search,
unchanged: fewest events inside both boxes (purple) at 5% grace, from today's settings (the KCNT1 pools' own). Nothing is filed.

  python kmeta_vacc.py <kmeta_specs.json> <reads folder> <out folder>

Writes <out>/kmeta.json (the search's answer) and <out>/features.npz (every event's three numbers at today's settings and
at the best, per role, with each role's Halo row numbers).
"""
import json
import os
import sys

import numpy as np

APP = os.environ.get("JAPP", "/gpfs2/scratch/sakhava1/kcnt1_n10/app")
sys.path.insert(0, APP)
from backend import rcmeta  # noqa: E402


def say(**k):
    w = k.get("words") or k.get("item")
    if w:
        print(w, {x: k[x] for x in ("done", "of", "best") if x in k}, flush=True)


def same(a, b):
    flat = lambda x: [y for z in x for y in (z if isinstance(z, tuple) else (z,))]
    fa, fb = flat(a), flat(b)
    return len(fa) == len(fb) and all((x == y) if isinstance(x, str) else abs(float(x) - float(y)) < 1e-6 for x, y in zip(fa, fb))


def main():
    S = json.load(open(sys.argv[1]))
    READS, OUT = sys.argv[2], sys.argv[3]
    os.makedirs(OUT, exist_ok=True)
    measure, base = S["measure"], S["base"]
    specs = [dict(sp, path=os.path.join(READS, sp["file"])) for sp in S["specs"]]
    for sp in specs:
        assert os.path.isfile(sp["path"]), sp["path"]
    today = (rcmeta.filt_key(measure), float(measure["win_ms"]), float(measure["cross_ms"]),
             (float(measure["band_lo"]), float(measure["band_hi"])))
    print({r: len(v) for r, v in S["index"].items()}, "| today:", rcmeta.theta_words(today), flush=True)
    fp = rcmeta.fingerprint(specs, base)
    E = rcmeta.Engine(specs, base, say=say, n_workers=int(os.environ.get("NW", "10")), cache_dir=os.path.join(OUT, "cache", fp))
    try:
        res = rcmeta.search(E, 0.05, today, say=say)
        b = res["best"]
        f = b["filter"]
        fkey = (f[0],) if f[0] in ("none", "ds", "lfp") else ("custom", float(f[1]), float(f[2]))
        want = (fkey, b["win_ms"], b["cross_ms"])
        ak = next(k for k in E._amphw if same(k, want))
        hk = next(k for k in E._hf if same(k, (b["band_lo"], b["band_hi"])))
        Ft, Fb = E.features(today), E.features((ak[0], ak[1], ak[2], hk))
    finally:
        E.close()
    np.savez(os.path.join(OUT, "features.npz"), **{"today_" + r: Ft[r] for r in Ft}, **{"best_" + r: Fb[r] for r in Fb},
             **{"row_" + r: np.array(v) for r, v in S["index"].items()})
    json.dump(dict(res, base=base, index_n={r: len(v) for r, v in S["index"].items()}), open(os.path.join(OUT, "kmeta.json"), "w"),
              indent=1, default=float)
    print("TODAY purple", res["today"]["score"]["purple"], "| BEST purple", res["best"]["score"]["purple"], "|", res["best"]["words"])
    print("seconds", res["seconds"], "evaluated", res["evaluated"], flush=True)


if __name__ == "__main__":
    main()
