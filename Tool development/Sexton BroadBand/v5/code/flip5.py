"""Is any probe's signal stored upside down relative to its labels? Inference only.

    python flip5.py --arm phys10 --seed 0 --frame physio --label flip_phys10

For every development probe, the held-out model of its split reads the probe twice: as stored, and with the
contact order reversed (the up/down feature columns swapped so a reversed probe reads as a normal one; the
calls are mapped back to the stored order). A probe whose stored signal runs opposite to its labels scores far
better reversed. Writes <SEXTON5_ROOT>/bench/<label>.json.
"""
import argparse

import numpy as np
import torch

import v5path
from v5path import OUT
from cohort import load, split
from score import hit
from io4 import write
from net5 import Net, BANDS, PER_BAND
from pitch5 import grid5, probabilities5
from decode5 import decode
from relabel5 import FRAMES, frame
from train5 import predict

SPLITS = ("f0", "f1", "f2", "f3", "f4", "ibl", "allen")


def swap_columns(x):
    """Per band: coherence with the contact 240 um above (cols 5, 6) <-> below (7, 8); forward <-> backward
    difference (9 <-> 10). Gradient, CSD, power, median and variability do not depend on direction."""
    x = x.copy()
    for b in range(BANDS):
        o = b * PER_BAND
        x[..., [o + 5, o + 6, o + 7, o + 8, o + 9, o + 10]] = x[..., [o + 7, o + 8, o + 5, o + 6, o + 10, o + 9]]
    return x


def reversed_row(r):
    d = r["depth"]
    return dict(r, x=swap_columns(r["x"][:, ::-1, :]), depth=(d[-1] - d)[::-1].copy(), y=r["y"][::-1].copy(),
                sub=r["sub"][::-1].copy(), bad=np.asarray(r["bad"])[::-1].copy())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="phys10")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--frame", choices=FRAMES, default="published")
    ap.add_argument("--label", required=True)
    a = ap.parse_args()
    rows = frame(load(), a.frame)
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    out = []
    for name in SPLITS:
        run = OUT / "runs" / a.arm / f"{name}_{a.seed}"
        if not (run / "done.json").exists():
            print("missing", run)
            continue
        _, _, test = split(rows, name)
        with np.load(run / "model.npz", allow_pickle=False) as m:
            t, trans, channels = float(m["temperature"]), m["transition"], int(m["features"])
        net = Net(channels, 96, 4, 3, .12, "none", 0, 40.).to(dev)
        net.load_state_dict(torch.load(run / "net.pt", map_location=dev))
        flipped = [reversed_row(r) for r in test]
        z0 = predict(net, test, dev)
        z1 = predict(net, flipped, dev)
        for r, f, a0, a1 in zip(test, flipped, z0, z1):
            d, y = r["depth"], r["y"]
            ok = y >= 0
            p0 = probabilities5(a0[:len(grid5(d))], d, t)
            p1 = probabilities5(a1[:len(grid5(f["depth"]))], f["depth"], t)
            c0 = decode(p0, d, trans, 0., "order")
            c1 = decode(p1, f["depth"], trans, 0., "order")[::-1]
            w0 = float(hit(c0, y, 1)[ok].mean())
            w1 = float(hit(c1, y, 1)[ok].mean())
            out.append(dict(split=name, source=r["source"], unit=r["unit"], mouse=r["mouse"], fold=r["fold"],
                            stored=round(w0, 4), reversed=round(w1, 4), conf_stored=round(float(p0.max(1).mean()), 3),
                            conf_reversed=round(float(p1.max(1).mean()), 3)))
        g = [x for x in out if x["split"] == name]
        better = [x for x in g if x["reversed"] - x["stored"] > .2]
        print(f"{name}: {len(g)} probes, mean stored {100*np.mean([x['stored'] for x in g]):.1f}, "
              f"reversed {100*np.mean([x['reversed'] for x in g]):.1f}, reversed better by >20 points: {len(better)}",
              flush=True)
        for x in sorted(better, key=lambda x: x["stored"] - x["reversed"]):
            print(f"   {x['source']:16s} {x['mouse']:28s} {x['unit']}: stored {100*x['stored']:.0f} reversed "
                  f"{100*x['reversed']:.0f} confidence {x['conf_stored']} -> {x['conf_reversed']}", flush=True)
    write(OUT / "bench" / f"{a.label}.json", out)


if __name__ == "__main__":
    main()
