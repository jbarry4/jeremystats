"""Print the labeled and decoded layer sequences of chosen probes as runs (class, top um, bottom um).

    python show5.py --arms phys10 --split ibl --frame physio --worst 20 [--mice ibl/x ...]

Diagnostic only. Writes <SEXTON5_ROOT>/bench/show_<split>_<label>.json as well.
"""
import argparse

import numpy as np

import v5path
from v5path import OUT
from cohort import load, split
from score import hit
from io4 import write
from bench5 import probs
from decode5 import decode
from relabel5 import FRAMES, frame
from confuse5 import NAMES, runs_of


def rle(seq, d):
    return [(NAMES[c] if c >= 0 else "-", round(float(d[a])), round(float(d[b]))) for c, a, b in runs_of(seq)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", required=True)
    ap.add_argument("--split", required=True)
    ap.add_argument("--frame", choices=FRAMES, default="published")
    ap.add_argument("--worst", type=int, default=20)
    ap.add_argument("--mice", nargs="*", default=[])
    ap.add_argument("--label", default="x")
    a = ap.parse_args()
    rows = frame(load(), a.frame)
    _, _, dev = split(rows, a.split)
    p, trans, n = probs(a.arms, a.split, dev)
    recs = []
    for r in dev:
        d, y = r["depth"], r["y"]
        pred = decode(p[r["key"]], d, trans, 0., "order")
        ok = y >= 0
        w1 = float(hit(pred, y, 1)[ok].mean())
        top = p[r["key"]].max(1)
        recs.append(dict(unit=r["unit"], mouse=r["mouse"], source=r["source"], fold=r["fold"], within1=w1,
                         depth=[round(float(d[0])), round(float(d[-1]))], contacts=len(d),
                         pitch=float(np.median(np.diff(d))), mean_top_prob=round(float(top.mean()), 3),
                         bad=int(np.asarray(r["bad"]).sum()) if "bad" in r else None,
                         label=rle(y, d), call=rle(pred, d)))
    recs.sort(key=lambda x: x["within1"])
    chosen = [x for x in recs if x["mouse"] in a.mice] if a.mice else recs[:a.worst]
    for x in chosen:
        print(f"== {x['source']} {x['mouse']} unit {x['unit']} fold {x['fold']} within1 {100*x['within1']:.0f} "
              f"contacts {x['contacts']} pitch {x['pitch']:.0f} span {x['depth']} bad {x['bad']} "
              f"mean top prob {x['mean_top_prob']}")
        print("   label:", " ".join(f"{c}[{t}-{b}]" for c, t, b in x["label"]))
        print("   call: ", " ".join(f"{c}[{t}-{b}]" for c, t, b in x["call"]))
    write(OUT / "bench" / f"show_{a.split}_{a.label}.json", chosen)


if __name__ == "__main__":
    main()
