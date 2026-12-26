"""Read each probe at several depth scales: does a probe whose layers look too thick or too thin to the network
score better when its contact spacing is rescaled before reading? Inference only.

    python -B scale5.py --arm pvf --splits f0 f1 ibl allen --frame physio --seeds 0 1 2 --vcfix

An oblique track crosses each layer over a longer stretch of shank than a straight one (thicker layers), and
the long-span probes of Allen held out score about 18 points below typical ones. Here the saved networks read
every probe with its contact depths multiplied by s (s < 1 makes the layers look thinner), and the contact
probabilities come back at the same contacts. Three ways to use the readings, none tuned on labels:
  base       s = 1 only (the bench's reading of these networks)
  mean       probabilities averaged over every scale that fits the 104-token grid
  confident  per probe, the scale whose decoded path has the highest mean log probability
Each is decoded with the v5 decoder (order mode, gain 0) and scored with the bench's rules. The best scale by
score is also kept per probe ("oracle"), as a diagnostic only.

Writes <SEXTON5_ROOT>/bench/scale_<label>.json (summary by protocol, half and track shape) and _probes.json.
"""
import argparse
import json

import numpy as np
import torch

import v5path
from v5path import OUT
from cohort import load, split
from score import hit
from io4 import write
from bench5 import within_um
from decode5 import decode
from edge5 import nets
from engine import LENGTH, PITCH
from pitch5 import grid5, probabilities5
from relabel5 import FRAMES, frame
from train5 import predict


def fits(r, s):
    d = np.asarray(r["depth"], float) * s
    return 2 <= int(np.ceil((d[-1] - d[0]) / PITCH)) + 1 <= LENGTH


def probs(ms, rows, dev):
    total = [0.] * len(rows)
    for m in ms:
        z = predict(m["net"], rows, dev, m["tta"], m["pitch"], m["pool"])
        for i, r in enumerate(rows):
            g = grid5(r["depth"], m["pitch"])
            total[i] = total[i] + probabilities5(z[i][:len(g)], r["depth"], m["t"], m["pitch"])
    return [t / len(ms) for t in total]


def score(call, r):
    y, d = np.asarray(r["y"]), np.asarray(r["depth"], float)
    lab = y >= 0
    return float(hit(call, y, 1)[lab].mean()), within_um(call, y, d)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True)
    ap.add_argument("--splits", nargs="+", default=["f0", "f1", "ibl", "allen"])
    ap.add_argument("--frame", choices=FRAMES, default="physio")
    ap.add_argument("--seeds", nargs="*", type=int, default=[])
    ap.add_argument("--scales", nargs="+", type=float, default=[0.7, 0.8, 0.9, 1.0, 1.1, 1.25])
    ap.add_argument("--vcfix", action="store_true", help="Visual Coding raw in the right channel order (vcfix5.py)")
    ap.add_argument("--label", default="")
    a = ap.parse_args()
    if 1.0 not in a.scales:
        raise SystemExit("--scales must include 1.0")
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    rows = load()
    if a.vcfix:
        from vcfix5 import apply_fix
        rows, n = apply_fix(rows)
        print("Re-read Visual Coding raw records", n, flush=True)
    rows = frame(rows, a.frame)
    gpath = OUT / "bench" / "geom5.json"
    geo = json.loads(gpath.read_text())["records"] if gpath.exists() else {}
    probes = []
    for name in a.splits:
        _, _, test = split(rows, name)
        ms = nets(a.arm, name, a.seeds, dev)
        if not ms:
            raise SystemExit("no saved networks for %s %s" % (a.arm, name))
        trans = ms[0]["trans"]
        per = {}
        for s in a.scales:
            idx = [i for i, r in enumerate(test) if fits(r, s)]
            scaled = [dict(test[i], depth=(np.asarray(test[i]["depth"], float) * s).astype(np.asarray(test[i]["depth"]).dtype))
                      for i in idx]
            per[s] = dict(zip(idx, probs(ms, scaled, dev)))
            print(name, "scale", s, "probes read", len(idx), "of", len(test), flush=True)
        for i, r in enumerate(test):
            d = np.asarray(r["depth"], float)
            rec = dict(split=name, key=r["key"], unit=r["unit"], source=r["source"], mouse=r["mouse"],
                       fold=int(r["fold"]), category=geo.get(r["key"], {}).get("category", "?"), scales={})
            best_ll, pick = -np.inf, 1.0
            for s in a.scales:
                if i not in per[s]:
                    continue
                p = per[s][i]
                call = decode(p, d, trans, 0., "order")
                ll = float(np.mean(np.log(np.maximum(p[np.arange(len(call)), call], 1e-9))))
                w1, w40 = score(call, r)
                rec["scales"][str(s)] = dict(within1=w1, within40=w40, ll=round(ll, 4))
                if ll > best_ll:
                    best_ll, pick = ll, s
            rec["within1"], rec["within40"] = rec["scales"]["1.0"]["within1"], rec["scales"]["1.0"]["within40"]
            mean_p = np.mean([per[s][i] for s in a.scales if i in per[s]], 0)
            rec["within1_mean"], rec["within40_mean"] = score(decode(mean_p, d, trans, 0., "order"), r)
            rec["pick"] = pick
            rec["within1_confident"] = rec["scales"][str(pick)]["within1"]
            rec["within40_confident"] = rec["scales"][str(pick)]["within40"]
            rec["within1_oracle"] = max(v["within1"] for v in rec["scales"].values())
            probes.append(rec)
        print(name, "probes", len(test), flush=True)
    summary = {}
    protocols = (("known_lab", ("f0", "f1", "f2", "f3", "f4")), ("new_lab_ibl", ("ibl",)), ("new_lab_allen", ("allen",)))
    keys = ("within1", "within1_mean", "within1_confident", "within1_oracle", "within40", "within40_mean",
            "within40_confident")
    for proto, sp in protocols:
        for half, keep in (("tune", lambda f: f < 2), ("report", lambda f: f >= 2), ("all", lambda f: True)):
            g = [x for x in probes if x["split"] in sp and keep(x["fold"])]
            if not g:
                continue
            e = dict(probes=len(g), **{k: round(100 * np.mean([x[k] for x in g]), 2) for k in keys})
            e["picked"] = {str(s): sum(x["pick"] == s for x in g) for s in a.scales}
            shapes = {}
            for c in sorted({x["category"] for x in g}):
                h = [x for x in g if x["category"] == c]
                shapes[c] = dict(probes=len(h), **{k: round(100 * np.mean([x[k] for x in h]), 2) for k in keys})
            e["by_shape"] = shapes
            summary[f"{proto} {half}"] = e
            print(proto, half, {k: e[k] for k in ("probes",) + keys}, flush=True)
    label = a.label or a.arm
    write(OUT / "bench" / f"scale_{label}.json", dict(arm=a.arm, seeds=a.seeds, frame=a.frame, vcfix=a.vcfix,
                                                        splits=a.splits, scales=a.scales, summary=summary))
    write(OUT / "bench" / f"scale_{label}_probes.json", probes)


if __name__ == "__main__":
    main()
