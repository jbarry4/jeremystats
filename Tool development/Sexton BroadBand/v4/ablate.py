"""Sequential public-only comparisons on a single GPU. Fixed compute and matched splits."""
import argparse
import signal
from collections import Counter

import torch

import train
import score
from cohort import ROOT, experiment, load
from io4 import code, digest, read, write, quota


def evaluate(rows, arm):
    out = dict(code=code(), arm=arm, inputs={}, splits={}, groups={},
               records=len(rows), mice=len({r["mouse"] for r in rows}),
               sources=dict(Counter(r["source"] for r in rows)))
    for group in ("ibl", "allen"):
        scores, meta, ids = score.score(rows, group, arm, False)
        out["splits"][group] = meta
        out["inputs"].update(ids)
        for label, subset in (("all", scores), ("paired", [r for r in scores if "v3" in r]),
                              ("report", [r for r in scores if "v3" in r and r["fold"] >= 2])):
            out["groups"][group+"_"+label] = score.pool(subset)
        for src in sorted({r["source"] for r in scores}):
            out["groups"][group+"_"+src]=score.pool([r for r in scores if r["source"]==src])
        print(group, arm, out["groups"][group+"_paired"]["v4"])
        write(ROOT/"runs"/arm/(group+"_details.json"), scores)
    write(ROOT/"runs"/arm/"cross.json", out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arms", nargs="+", required=True,
                        choices=["weak","gamma","events","both","joint","align","spikes","terrain","mixed","transfer","shape","revisit","landmark","rankfield"])
    parser.add_argument("--steps",type=int,default=1800)
    args = parser.parse_args()
    signal.signal(signal.SIGUSR1, train.stop)
    signal.signal(signal.SIGTERM, train.stop)
    print("Group usage", quota(), torch.cuda.get_device_name())
    base = load()
    for arm in args.arms:
        rows = experiment(base, arm)
        a = argparse.Namespace(name=arm, steps=args.steps, batch=32, lr=.0012, smoke=False)
        for seed in range(3):
            for split in ("ibl", "allen"):
                if train.STOP:
                    raise SystemExit(75)
                train.run(rows, split, seed, a)
        evaluate(rows, arm)
        del rows


if __name__ == "__main__":
    main()
