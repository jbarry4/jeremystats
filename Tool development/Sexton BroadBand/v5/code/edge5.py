"""Does the network place layers from the signals, or from where the window edges sit?

    python -B edge5.py --arm pns --splits ibl allen --frame physio --seeds 0 1 2 3 4 --cuts 200 400

Every probe window was cut around the labeled hippocampus (500 um above and below it), so the window edges
carry label information. Here the saved networks of an arm are run again on the same probes with the top or the
bottom of the window removed (the features of the remaining contacts are unchanged). A network that reads the
signals keeps its calls on the contacts that remain; one that leans on the edges moves them with the cut.
Inference only: no training, no tuning, nothing chosen.

Writes <SEXTON5_ROOT>/bench/edge_<arm>.json.
"""
import argparse
import json

import numpy as np
import torch

import v5path
from v5path import OUT
from cohort import load, split
from score import hit
from io4 import read, write
from bench5 import members, within_um
from decode5 import decode
from net5 import Net
from pitch5 import grid5, probabilities5
from relabel5 import FRAMES, frame
from train5 import predict


def cut(r, top=0., bottom=0.):
    """The probe with `top` um removed above and `bottom` um removed below; depth restarts at zero."""
    d = np.asarray(r["depth"], float)
    keep = (d >= d[0] + top - 1e-3) & (d <= d[-1] - bottom + 1e-3)
    out = dict(r, depth=(d[keep] - d[keep][0]).astype(np.asarray(r["depth"]).dtype), x=r["x"][:, keep],
               bad=np.asarray(r["bad"])[keep], y=np.asarray(r["y"])[keep], sub=np.asarray(r["sub"])[keep])
    return out, keep


def nets(arm, name, seeds, dev):
    out = []
    for run in members(arm, name):
        if seeds and int(run.name.rsplit("_", 1)[1]) not in seeds:
            continue
        done = read(run / "done.json")
        s = done["settings"]
        with np.load(run / "model.npz", allow_pickle=False) as m:
            t, ch = float(m["temperature"]), int(m["features"])
            pitch = float(m["pitch"]) if "pitch" in m.files else 40.
            pool = bool(m["pool"]) if "pool" in m.files else False
            trans = m["transition"]
        net = Net(ch, s["width"], s["heads"], s["layers"], s["drop"], s["pnorm"], 8 if s["dann"] else 0, pitch)
        net.load_state_dict(torch.load(run / "net.pt", map_location="cpu"))
        out.append(dict(net=net.to(dev).eval(), t=t, pitch=pitch, pool=pool, tta=bool(s["tta"]), trans=trans))
    return out


def calls(members_, rows, dev):
    total = [0.] * len(rows)
    for m in members_:
        z = predict(m["net"], rows, dev, m["tta"], m["pitch"], m["pool"])
        for i, r in enumerate(rows):
            g = grid5(r["depth"], m["pitch"])
            total[i] = total[i] + probabilities5(z[i][:len(g)], r["depth"], m["t"], m["pitch"])
    trans = members_[0]["trans"]
    return [decode(p / len(members_), r["depth"], trans, 0., "order") for p, r in zip(total, rows)]


def sp_center(call, d):
    i = np.flatnonzero(call == 4)
    return float(d[i].mean()) if len(i) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True)
    ap.add_argument("--splits", nargs="+", default=["ibl", "allen"])
    ap.add_argument("--frame", choices=FRAMES, default="physio")
    ap.add_argument("--seeds", nargs="*", type=int, default=[])
    ap.add_argument("--cuts", nargs="+", type=float, default=[200., 400.])
    a = ap.parse_args()
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    rows = frame(load(), a.frame)
    result = dict(arm=a.arm, frame=a.frame, seeds=a.seeds, cuts=a.cuts, splits={})
    for name in a.splits:
        _, _, test = split(rows, name)
        ms = nets(a.arm, name, a.seeds, dev)
        base = calls(ms, test, dev)
        block = {}
        for side in ("top", "bottom"):
            for c in a.cuts:
                pieces = [cut(r, top=c) if side == "top" else cut(r, bottom=c) for r in test]
                ok = [i for i, (q, keep) in enumerate(pieces) if len(q["depth"]) >= 8 and (q["y"] >= 0).any()]
                new = calls(ms, [pieces[i][0] for i in ok], dev)
                same, w_full, w_cut, w40_full, w40_cut, moved = [], [], [], [], [], []
                for j, i in enumerate(ok):
                    q, keep = pieces[i]
                    full = base[i][keep]
                    y, d = q["y"], q["depth"]
                    lab = y >= 0
                    same.append(float((full == new[j]).mean()))
                    w_full.append(float(hit(full, y, 1)[lab].mean()))
                    w_cut.append(float(hit(new[j], y, 1)[lab].mean()))
                    w40_full.append(within_um(full, y, d))
                    w40_cut.append(within_um(new[j], y, d))
                    a0, a1 = sp_center(full, d), sp_center(new[j], d)
                    if a0 is not None and a1 is not None:
                        moved.append(a1 - a0)
                e = dict(probes=len(ok), calls_unchanged=round(100 * np.mean(same), 2),
                         within1_full=round(100 * np.mean(w_full), 2), within1_cut=round(100 * np.mean(w_cut), 2),
                         within40_full=round(100 * np.mean(w40_full), 2), within40_cut=round(100 * np.mean(w40_cut), 2),
                         sp_moved_median_um=float(np.median(moved)) if moved else None,
                         sp_moved_iqr_um=[float(np.percentile(moved, 25)), float(np.percentile(moved, 75))] if moved else None)
                block[f"{side}{int(c)}"] = e
                print(name, side, int(c), e, flush=True)
        result["splits"][name] = dict(members=len(ms), cuts=block)
    write(OUT / "bench" / f"edge_{a.arm}.json", result)


if __name__ == "__main__":
    main()
