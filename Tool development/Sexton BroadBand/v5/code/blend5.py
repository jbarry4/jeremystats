"""Coordinates as a prior, for IBL probes: the atlas along each insertion's recorded path, slid (and, in the
"s" arms, stretched) until it agrees with Sexton's evidence, then blended with that evidence and decoded.
A port of v4 trajectory.py (same IBL Needles transform, shift grid, shift prior and blend) to the v5 models
and the v5 decoder, scored by bench5's rules on the same probes.

    python -B blend5.py --arms pns --splits ibl f0 f1 f2 f3 f4 --frame physio --label pns

Inputs per probe: the v5 ensemble's contact probabilities (bench5.probs, from the saved predictions), IBL's
micro-manipulator record of the insertion (entry point, angles and depth; the Planned record if there is
none), the axial position of each row (v3 shard spec) and the v4 class atlas. No histology track, alignment
or label enters a prediction; labels are read only to score, and the traced positions only to measure how
far the recorded path was from them. Probes without a usable record keep the signal-only calls.

Writes <SEXTON5_ROOT>/bench/blend_<label>.json and blend_<label>_probes.json.
"""
import argparse
from collections import Counter
import sys

import numpy as np
from scipy.special import softmax

import v5path
from v5path import HERE, OUT

# v4's anatomical.py and trajectory.py, byte for byte (sha256 7fa70ca7... and 707a9acf...), are not in the
# cluster's v4 code folder, which stays untouched; on the cluster they sit in code/v4extra.
if (HERE / "v4extra").is_dir():
    sys.path.insert(0, str(HERE / "v4extra"))
from cohort import ROOT, SRC, load, split
from io4 import digest, read, write
from score import metrics
from bench5 import probs, run_ids, within_um
from decode5 import decode
from relabel5 import FRAMES, frame
from anatomical import Atlas, ATLAS
from trajectory import geometry, SHIFT, PRIOR, marginal, PLAN, VOXELS

WEIGHTS = (.3, .45, .55, .7, .85)
SCALES = (.84, .92, 1., 1.08, 1.16)
SCALE_SD = .08
EXTERIOR = np.log(.02 / (.02 + 1 / 16)) / 12


def axial_of(r):
    spec = read(SRC / "shards" / r["source"] / r["unit"] / "meta.json")["spec"]
    a = np.array([q["axial_um"] for q in spec["rows"]], float)
    d = np.asarray(r["depth"], float)
    if len(a) != len(d) or not np.allclose(a[0] - a, d - d[0], atol=1.):
        raise ValueError("Row geometry differs from the shard spec")
    truth = np.array([q["ccf"] if q.get("ccf") is not None else [np.nan] * 3 for q in spec["rows"]], float)
    return a, truth


def plan_for(plans, uid, order):
    recs = plans["rows"].get(uid, [])
    for prov in order:
        q = [x for x in recs if x["provenance"] == prov]
        if len(q) == 1 and 0 < q[0]["depth"] < 15000 and 0 <= q[0]["theta"] < 90:
            return prov, q[0]
    return None, None


def candidates(atlas, q, axial, bad, ll, scales):
    """Every slide (v4 grid) of the path at each stretch about the window centre, with its score."""
    obs = np.flatnonzero(~bad)
    center = axial.mean()
    out = []
    for s in scales:
        nominal = geometry(atlas, q, center + (axial - center) * s)
        c = atlas.classes(nominal[None] + SHIFT[:, None])
        prior = PRIOR - .5 * (np.log(s) / SCALE_SD) ** 2
        out.append(dict(s=s, nominal=nominal, c=c, signal=prior + ll[obs[None], c[:, obs]].sum(1) / 12,
                        envelope=prior + (c[:, obs] == 16).sum(1) * EXTERIOR))
    return out


def posterior(entries, key):
    c = np.concatenate([e["c"] for e in entries])
    w = softmax(np.concatenate([e[key] for e in entries]))
    shift = np.concatenate([np.repeat(e["s"], len(SHIFT)) for e in entries])
    offset = np.tile(SHIFT, (len(entries), 1))
    i = int(np.argmax(w))
    return dict(z=marginal(c, w)[:, :16], best=c[i], offset=w @ offset, scale=float(w @ shift),
                best_offset=offset[i], best_scale=float(shift[i]))


def distance(truth, points):
    ok = np.isfinite(truth).all(1)
    return float(np.median(np.linalg.norm(truth[ok] - points[ok], axis=1))) if ok.any() else None


def assess(pred, y, d):
    m = metrics(pred, y, d)
    return dict(within1=m["within1"], exact=m["exact"], cell_v3=m["cell_v3"], cell_recall=m["cell_recall"],
                within40=within_um(pred, y, d))


def predictions(atlas, plans, r, p, trans, order):
    d, bad = np.asarray(r["depth"], float), np.asarray(r["bad"], bool)
    signal = decode(p, d, trans, 0., "order")
    out = dict(electrical=signal)
    prov, q = plan_for(plans, r["unit"], order)
    info = dict(provenance=prov)
    names = ["nominal", "geometry", "track", "atlas", "track_s", "atlas_s"] + \
            [f"blend{int(100 * w)}" for w in WEIGHTS] + [f"blends{int(100 * w)}" for w in WEIGHTS] + ["prod", "prods"]
    if q is None:
        out.update({k: signal for k in names})
        return out, info
    axial, truth = axial_of(r)
    ll = np.log(.02 + np.pad(p, ((0, 0), (0, 1))))
    try:
        entries = candidates(atlas, q, axial, bad, ll, SCALES)
    except ValueError:
        out.update({k: signal for k in names})
        info["provenance"] = prov + "_exterior"
        return out, info
    one = [e for e in entries if e["s"] == 1.]
    plain, stretched, env = posterior(one, "signal"), posterior(entries, "signal"), posterior(one, "envelope")
    nominal = one[0]["nominal"]
    out["nominal"] = atlas.classes(nominal)
    out["geometry"] = env["z"].argmax(1)
    out["track"], out["atlas"] = plain["best"], plain["z"].argmax(1)
    out["track_s"], out["atlas_s"] = stretched["best"], stretched["z"].argmax(1)
    for w in WEIGHTS:
        out[f"blend{int(100 * w)}"] = decode(w * p + (1 - w) * plain["z"], d, trans, 0., "order")
        out[f"blends{int(100 * w)}"] = decode(w * p + (1 - w) * stretched["z"], d, trans, 0., "order")
    for k, post in (("prod", plain), ("prods", stretched)):
        g = p * (.02 + post["z"])
        out[k] = decode(g / g.sum(1, keepdims=True), d, trans, 0., "order")
    info.update(distance_nominal=distance(truth, nominal), distance_registered=distance(truth, nominal + plain["offset"]),
                offset=[round(float(v), 1) for v in plain["offset"]], scale=round(stretched["scale"], 3),
                best_scale=stretched["best_scale"])
    return out, info


def summary(group, names):
    if not group:
        return None
    out = dict(probes=len(group), mice=len({g["mouse"] for g in group}))
    for k in names:
        out[k] = {m: round(100 * float(np.mean([g["scores"][k][m] for g in group])), 2)
                  for m in ("within1", "within40", "cell_recall")}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--splits", nargs="+", default=["ibl", "f0", "f1", "f2", "f3", "f4"])
    ap.add_argument("--frame", choices=FRAMES, default="physio")
    ap.add_argument("--provenance", nargs="+", default=["Micro-manipulator", "Planned"])
    ap.add_argument("--pilot", type=int, default=0, help="score only this many probes per split")
    a = ap.parse_args()
    if digest(ROOT / "targets.json") != PLAN or digest(ROOT / ATLAS) != VOXELS:
        raise ValueError("Changed target metadata or atlas")
    plans = read(ROOT / "targets.json")
    atlas = Atlas(ROOT / ATLAS)
    rows = frame(load(), a.frame)
    per, counts = {}, Counter()
    for name in a.splits:
        _, _, dev = split(rows, name)
        keep = None
        for arm in a.arms:
            ids = set(run_ids(arm, name))
            keep = ids if keep is None else keep & ids
        dev = [r for r in dev if r["key"] in keep and r["source"] == "ibl"]
        if a.pilot:
            dev = dev[:a.pilot]
        p, trans, n = probs(a.arms, name, dev)
        out = []
        for r in dev:
            y, d = np.asarray(r["y"]), np.asarray(r["depth"], float)
            pred, info = predictions(atlas, plans, r, p[r["key"]], trans, a.provenance)
            counts[f"{name}:{info['provenance']}"] += 1
            out.append(dict(key=r["key"], unit=r["unit"], mouse=r["mouse"], fold=r["fold"], members=n, **info,
                            scores={k: assess(v, y, d) for k, v in pred.items()}))
        per[name] = out
        print(name, len(out), "probes,", n, "members", flush=True)
    names = list(per[a.splits[0]][0]["scores"]) if per[a.splits[0]] else []
    result = dict(arms=a.arms, frame=a.frame, provenance=a.provenance, weights=WEIGHTS, scales=SCALES,
                  scale_sd=SCALE_SD, counts=dict(counts), protocols={})
    folds = [x for s in a.splits if s.startswith("f") for x in per[s]]
    for proto, group in (("known_lab_ibl", folds), ("new_lab_ibl", per.get("ibl", []))):
        if not group:
            continue
        result["protocols"][proto] = {half: summary([x for x in group if keep(x)], names) for half, keep in
                                      (("tune", lambda x: x["fold"] <= 1), ("report", lambda x: x["fold"] >= 2),
                                       ("all", lambda x: True))}
    for proto, block in result["protocols"].items():
        for half, s in block.items():
            if s:
                print(proto, half, s["probes"], {k: (s[k]["within1"], s[k]["within40"]) for k in names}, flush=True)
    ok = [x for g in per.values() for x in g if x.get("distance_nominal") is not None]
    if ok:
        result["distance_um"] = dict(nominal=float(np.median([x["distance_nominal"] for x in ok])),
                                     registered=float(np.median([x["distance_registered"] for x in ok])),
                                     scale=float(np.median([x["scale"] for x in ok])))
        print("distance", result["distance_um"])
    write(OUT / "bench" / f"blend_{a.label}.json", result)
    write(OUT / "bench" / f"blend_{a.label}_probes.json", per)


if __name__ == "__main__":
    main()
