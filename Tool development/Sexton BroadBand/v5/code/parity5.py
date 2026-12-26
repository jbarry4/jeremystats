"""Both halves of a 20 um probe: the 40 um token grid read on the even contacts and again on the odd ones.

    python -B parity5.py --arm pns --splits f0 f1 ibl allen --frame physio --seeds 0 1 2 [--vcfix]

On 20 um probes (IBL, Allen Visual Coding raw) the networks read every second contact, because the token
grid is 40 um. Removing the top contact moves the grid onto the other contacts (a different pair of
electrode columns on a Neuropixels checkerboard), so the same saved networks give a second reading of
the same shank. Here the two readings' contact probabilities are averaged before decoding (v5 decoder,
order mode, gain 0); probes at 40 um are left as they are. Inference only: no training, nothing tuned.
Scored with the bench's rules (within one contact, within 40 um), per probe, both ways side by side.

Writes <SEXTON5_ROOT>/bench/parity_<arm>.json (summary by protocol and half) and _probes.json.
"""
import argparse

import numpy as np
import torch

import v5path
from v5path import OUT
from cohort import load, split
from score import hit
from io4 import write
from bench5 import within_um
from decode5 import decode
from edge5 import cut, nets
from pitch5 import grid5, probabilities5
from relabel5 import FRAMES, frame
from train5 import predict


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
    ap.add_argument("--vcfix", action="store_true", help="Visual Coding raw in the right channel order (vcfix5.py)")
    ap.add_argument("--label", default="")
    a = ap.parse_args()
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    rows = load()
    if a.vcfix:
        from vcfix5 import apply_fix
        rows, n = apply_fix(rows)
        print("Re-read Visual Coding raw records", n, flush=True)
    rows = frame(rows, a.frame)
    probes = []
    for name in a.splits:
        _, _, test = split(rows, name)
        ms = nets(a.arm, name, a.seeds, dev)
        if not ms:
            raise SystemExit("no saved networks for %s %s" % (a.arm, name))
        trans = ms[0]["trans"]
        p_full = probs(ms, test, dev)
        fine = [i for i, r in enumerate(test) if np.median(np.diff(np.asarray(r["depth"], float))) < 30]
        pieces = [cut(test[i], top=float(test[i]["depth"][1] - test[i]["depth"][0])) for i in fine]
        p_odd = dict(zip(fine, probs(ms, [q for q, _ in pieces], dev)))
        keeps = dict(zip(fine, [k for _, k in pieces]))
        for i, r in enumerate(test):
            d = np.asarray(r["depth"], float)
            base = decode(p_full[i], d, trans, 0., "order")
            w1, w40 = score(base, r)
            rec = dict(split=name, key=r["key"], unit=r["unit"], source=r["source"], mouse=r["mouse"], fold=int(r["fold"]),
                       fine=i in p_odd, within1=w1, within40=w40)
            if i in p_odd:
                p = p_full[i].copy()
                k = keeps[i]
                p[k] = 0.5 * (p[k] + p_odd[i])
                both = decode(p, d, trans, 0., "order")
                rec["within1_parity"], rec["within40_parity"] = score(both, r)
                rec["calls_changed"] = float((both != base).mean())
            else:
                rec["within1_parity"], rec["within40_parity"] = w1, w40
            probes.append(rec)
        print(name, "probes", len(test), "fine", len(fine), flush=True)
    summary = {}
    protocols = (("known_lab", ("f0", "f1", "f2", "f3", "f4")), ("new_lab_ibl", ("ibl",)), ("new_lab_allen", ("allen",)))
    for proto, sp in protocols:
        for half, keep in (("tune", lambda f: f < 2), ("report", lambda f: f >= 2), ("all", lambda f: True)):
            g = [x for x in probes if x["split"] in sp and keep(x["fold"])]
            if not g:
                continue
            f = [x for x in g if x["fine"]]
            e = dict(probes=len(g), fine=len(f),
                     within1=round(100 * np.mean([x["within1"] for x in g]), 2),
                     within1_parity=round(100 * np.mean([x["within1_parity"] for x in g]), 2),
                     within40=round(100 * np.mean([x["within40"] for x in g]), 2),
                     within40_parity=round(100 * np.mean([x["within40_parity"] for x in g]), 2))
            if f:
                e["fine_within1"] = round(100 * np.mean([x["within1"] for x in f]), 2)
                e["fine_within1_parity"] = round(100 * np.mean([x["within1_parity"] for x in f]), 2)
                e["fine_calls_changed"] = round(100 * np.mean([x["calls_changed"] for x in f]), 2)
            summary[f"{proto} {half}"] = e
            print(proto, half, e, flush=True)
    label = a.label or a.arm
    write(OUT / "bench" / f"parity_{label}.json", dict(arm=a.arm, seeds=a.seeds, frame=a.frame, vcfix=a.vcfix,
                                                         splits=a.splits, summary=summary))
    write(OUT / "bench" / f"parity_{label}_probes.json", probes)


if __name__ == "__main__":
    main()
