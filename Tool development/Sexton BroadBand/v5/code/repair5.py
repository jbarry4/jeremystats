"""Dead rows: contacts whose signal is mostly missing (a reference channel averaged into a 20 um row, or a broken
site) show as a one-row dip in every band. Raw Neuropixels LF data put reference channels inside the probe
(channel 191 on NP1, ten channels on phase 3A probes), and in our 20 um rows they are averaged with a working
neighbour: on Visual Coding raw (phase 3a) six rows dip in 50 to 82% of probes, on IBL phase 3A probes the
3A reference rows dip in 25 to 42%, on IBL NP1 probes the row holding channel 191 in about 40%. The Allen
NWB LFP sources leave reference channels out and dip at a background rate (0.5 to 1% of rows).

dead_rows() finds them per probe from the band powers alone (no labels, no source names): a row whose power is
below the mean of its two neighbours by more than `drop` (natural log) in at least `bands` of the 7 bands.
repaired() replaces each such row's tokens with the mean of its nearest working rows (an approximation: the
spatial features of rows near it were computed with the dead row in place).

    python -B repair5.py --arm pns --splits ibl allen f0 f1 f2 f3 f4 --frame physio

runs the saved networks of an arm on every probe as stored and as repaired (inference only, nothing trained or
chosen) and writes <SEXTON5_ROOT>/bench/repair_<arm>.json.
"""
import argparse
from collections import Counter, defaultdict

import numpy as np
import torch

import v5path
from v5path import OUT
from cohort import load, split
from features import BANDS, PER_BAND
from score import hit
from io4 import write

DROP, BANDS_MIN = .5, 4


def dead_rows(x, drop=DROP, bands=BANDS_MIN):
    """x: (blocks, rows, features) tokens. Interior rows only; returns a boolean mask over rows."""
    p = np.asarray(x, np.float32).mean(0)[:, [b * PER_BAND for b in range(len(BANDS))]]
    n = len(p)
    dead = np.zeros(n, bool)
    if n < 3:
        return dead
    nb = (p[:-2] + p[2:]) / 2
    dead[1:-1] = ((p[1:-1] - nb) < -drop).sum(1) >= bands
    return dead


def repaired(r, drop=DROP, bands=BANDS_MIN):
    """The probe with dead rows' tokens replaced by the mean of the nearest working rows above and below.
    Dense probes only (rows at most 40 um apart): one row cannot dip alone in physiology at that spacing."""
    d = np.asarray(r["depth"], float)
    if len(d) < 3 or np.median(np.diff(d)) > 40.:
        return r, 0
    dead = dead_rows(r["x"], drop, bands)
    if not dead.any():
        return r, 0
    x = np.array(r["x"], copy=True)
    good = np.flatnonzero(~dead)
    for i in np.flatnonzero(dead):
        lo, hi = good[good < i], good[good > i]
        nbrs = ([lo[-1]] if len(lo) else []) + ([hi[0]] if len(hi) else [])
        x[:, i] = x[:, nbrs].mean(1)
    return dict(r, x=x), int(dead.sum())


def repair_all(rows, drop=DROP, bands=BANDS_MIN):
    out, counts = [], Counter()
    for r in rows:
        q, n = repaired(r, drop, bands)
        counts[r["source"]] += n
        out.append(q)
    return out, counts


def main():
    from bench5 import within_um
    from edge5 import calls, nets
    from relabel5 import FRAMES, frame
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True)
    ap.add_argument("--splits", nargs="+", default=["ibl", "allen", "f0", "f1", "f2", "f3", "f4"])
    ap.add_argument("--frame", choices=FRAMES, default="physio")
    ap.add_argument("--seeds", nargs="*", type=int, default=[])
    ap.add_argument("--drop", type=float, default=DROP)
    ap.add_argument("--bands", type=int, default=BANDS_MIN)
    a = ap.parse_args()
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    rows = frame(load(), a.frame)
    per_source = defaultdict(list)
    for r in rows:
        per_source[r["source"]].append(float(dead_rows(r["x"], a.drop, a.bands).mean()))
    result = dict(arm=a.arm, frame=a.frame, drop=a.drop, bands=a.bands,
                  dead_share={s: round(100 * float(np.mean(v)), 2) for s, v in sorted(per_source.items())},
                  probes_with_dead={s: int(sum(1 for x in v if x > 0)) for s, v in sorted(per_source.items())},
                  splits={})
    print("dead rows, % of rows by source", result["dead_share"], flush=True)
    recs = {}
    for name in a.splits:
        _, _, test = split(rows, name)
        ms = nets(a.arm, name, a.seeds, dev)
        fixed = [repaired(r, a.drop, a.bands) for r in test]
        touched = [i for i, (_, n) in enumerate(fixed) if n]
        base = calls(ms, [test[i] for i in touched], dev)
        new = calls(ms, [fixed[i][0] for i in touched], dev)
        out = []
        for j, i in enumerate(touched):
            r = test[i]
            y, d = np.asarray(r["y"]), np.asarray(r["depth"], float)
            lab = y >= 0
            out.append(dict(key=r["key"], source=r["source"], mouse=r["mouse"], fold=r["fold"], dead=fixed[i][1],
                            within1=float(hit(base[j], y, 1)[lab].mean()), within1_repaired=float(hit(new[j], y, 1)[lab].mean()),
                            within40=within_um(base[j], y, d), within40_repaired=within_um(new[j], y, d),
                            unchanged=float((base[j] == new[j]).mean())))
        recs[name] = out
        print(name, len(test), "probes,", len(touched), "with dead rows", flush=True)
    for proto, splits in (("known_lab", [s for s in a.splits if s.startswith("f")]), ("new_lab_ibl", ["ibl"]),
                          ("new_lab_allen", ["allen"])):
        g = [x for s in splits if s in recs for x in recs[s]]
        block = {}
        for half, keep in (("tune", lambda x: x["fold"] <= 1), ("report", lambda x: x["fold"] >= 2), ("all", lambda x: True)):
            h = [x for x in g if keep(x)]
            by = {}
            for src in sorted({x["source"] for x in h}):
                s = [x for x in h if x["source"] == src]
                by[src] = dict(probes=len(s), dead_rows=round(float(np.mean([x["dead"] for x in s])), 2),
                               within1=round(100 * np.mean([x["within1"] for x in s]), 2),
                               within1_repaired=round(100 * np.mean([x["within1_repaired"] for x in s]), 2),
                               within40=round(100 * np.mean([x["within40"] for x in s]), 2),
                               within40_repaired=round(100 * np.mean([x["within40_repaired"] for x in s]), 2),
                               calls_unchanged=round(100 * np.mean([x["unchanged"] for x in s]), 2))
            block[half] = by
            print(proto, half, by, flush=True)
        result["splits"][proto] = block
    write(OUT / "bench" / f"repair_{a.arm}.json", result)
    write(OUT / "bench" / f"repair_{a.arm}_probes.json", recs)


if __name__ == "__main__":
    main()
