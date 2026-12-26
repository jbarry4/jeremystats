"""Export v5 runs in the v4 portable format (engine.Model), checked against torch.

Only runs whose network has the v4 shape (width 96, 4 heads, 3 layers, no per-probe
normalization) can be exported; MixStyle is a training-time change and leaves the shape alone.
"""
import argparse
from types import SimpleNamespace

import numpy as np
import torch

import v5path
from v5path import OUT
from cohort import load, split, experiment
from engine import CLASSES, grid, interp, logits
from io4 import atomic, digest, read, write
import train as v4
from net5 import Net
from train5 import predict


def export(run, rows, arm):
    done = read(run / "done.json")
    s = done["settings"]
    if (s["width"], s["heads"], s["layers"], s["pnorm"], s["dann"]) != (96, 4, 3, "none", 0.):
        raise ValueError(f"{run} does not have the v4 network shape")
    if s.get("pitch", 40.) != 40. or s.get("pool", False):
        raise ValueError(f"{run} uses another token grid than the v4 engine")
    _, cal, _ = split(rows, done["split"])
    channels = cal[0]["x"].shape[-1]
    net = Net(channels, 96, 4, 3, s["drop"], "none", 0)
    net.load_state_dict(torch.load(run / "net.pt", map_location="cpu", weights_only=True))
    portable = {k: v.numpy() for k, v in net.state_dict().items() if not k.startswith("subfield.")}
    ref = predict(net, cal[:8], torch.device("cpu"))
    diff = []
    for r, z in zip(cal[:8], ref):
        g = grid(r["depth"])
        diff.append(float(np.max(abs(z[:len(g)] - logits(interp(r["x"].mean(0), r["depth"], g), portable)))))
    if not max(diff) < 1e-3:
        raise RuntimeError(f"Torch and portable inference disagree {diff}")
    with np.load(run / "model.npz", allow_pickle=False) as m:
        transition, t = m["transition"], float(m["temperature"])
    out = OUT / "export" / arm / run.name
    with atomic(out / "model.npz") as f:
        np.savez_compressed(f, **portable, transition=transition, classes=CLASSES, temperature=t,
                            features=channels, split=done["split"], seed=done["seed"], arm=arm,
                            provenance=digest(run / "done.json"))
    write(out / "done.json", dict(source=str(run), done=done, max_export_error=max(diff),
                                  sha256=digest(out / "model.npz")))
    return max(diff)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", required=True, help="v5 run names exported together")
    ap.add_argument("--as", dest="name", required=True, help="bundle name")
    a = ap.parse_args()
    rows = experiment(load(), "depth1")
    manifest = {}
    for arm in a.arms:
        for run in sorted((OUT / "runs" / arm).glob("*_*")):
            if (run / "done.json").exists():
                err = export(run, rows, a.name)
                key = f"{run.name}/model.npz"
                manifest[key] = digest(OUT / "export" / a.name / key)
                print("Exported", arm, run.name, "max error", round(err, 7), flush=True)
    write(OUT / "export" / a.name / "manifest.json", manifest)


if __name__ == "__main__":
    main()
