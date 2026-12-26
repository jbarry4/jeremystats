"""Score held-out mice only. Paired deltas use the same probes and published truth."""
import argparse
from collections import Counter, defaultdict
import math

import numpy as np

from cohort import ROOT, SRC, load, split, experiment
from engine import grid, path, probabilities
from io4 import code, digest, quota, read, write
from policy import IBL, ALLEN, MAIN
from decision import decide, fit_gain
from reading import replay

KEYS = ("exact", "within1", "within2", "cell_v3", "cell_recall", "sp_recall", "gcl_recall",
        "cell_precision", "miss_rate")
SEEDS = (0, 1, 2)


def hit(p, y, k):
    i = np.arange(len(y))
    return np.logical_or.reduce([p == y[np.clip(i+delta, 0, len(y)-1)] for delta in range(-k, k+1)])


def centers(seq, d, value):
    ii = np.flatnonzero(seq == value)
    return [float(d[run].mean()) for run in np.split(ii, np.where(np.diff(ii)>1)[0]+1) if len(run)]


def metrics(p, y, d):
    ok = y >= 0
    cell = np.isin(y, (4, 8))
    detected = np.isin(p, (4, 8)) & ok
    near = hit(p, y, 1)
    recovered = hit(y, p, 1)
    errors, miss = [], 0
    for label in (4, 8):
        predicted = centers(p, d, label)
        for c in centers(y, d, label):
            if not predicted:
                miss += 1
            else:
                errors.append(min(abs(c-a) for a in predicted))
    return dict(exact=float((p == y)[ok].mean()), within1=float(near[ok].mean()),
                within2=float(hit(p, y, 2)[ok].mean()), cell_v3=float(near[cell].mean()),
                cell_recall=float(recovered[cell].mean()), sp_recall=float(recovered[y==4].mean()),
                gcl_recall=float(recovered[y==8].mean()),
                cell_precision=float(near[detected].mean()) if detected.any() else 0.,
                depth_errors=errors, miss_rate=miss/(miss+len(errors)))


def per_probe(stats):
    result = {k: float(np.mean([s[k] for s in stats])) for k in KEYS}
    depths = [err for s in stats for err in s["depth_errors"]]
    result["median_found_um"] = float(np.median(depths)) if depths else None
    result["bottom_decile"] = float(np.mean(sorted(s["within1"] for s in stats)[:math.ceil(len(stats)/10)]))
    return result


def interval(rows):
    """Resample paired mice, retaining the probe-weighted estimator."""
    mice = defaultdict(list)
    keys = ("within1", "cell_v3", "cell_recall")
    for r in rows:
        mice[r["mouse"]].append([r["v4"][k]-r["v3"][k] for k in keys])
    totals = np.array([np.sum(a, axis=0) for a in mice.values()])
    sizes = np.array([len(a) for a in mice.values()])
    rng = np.random.default_rng(20261222)
    sample = rng.integers(0, len(mice), size=(3000, len(mice)))
    delta = totals[sample].sum(1) / sizes[sample].sum(1)[:, None]
    return {k: [float(x) for x in np.quantile(delta[:, i], [.025, .975])] for i, k in enumerate(keys)}


def pool(rows):
    if not rows:
        return None
    hist = np.stack([r["bins"] for r in rows]).sum(0)
    return dict(probes=len(rows), mice=len({r["mouse"] for r in rows}),
                v4=per_probe([r["v4"] for r in rows]),
                seeds=[per_probe([r["seeds"][i] for r in rows]) for i in SEEDS],
                v3=per_probe([r["v3"] for r in rows]) if all("v3" in r for r in rows) else None,
                paired_interval=interval(rows) if all("v3" in r for r in rows) else None,
                ece=float(abs(hist[2]-hist[1]).sum()/hist[0].sum()),
                brier=float(np.mean([r["brier"] for r in rows])))


def baseline(name, dev):
    """v3 used Viterbi for LOSO and argmax for its five-fold table."""
    loso = name in ("ibl", "allen")
    folder = SRC / "runs" / ("r7_Lanc_loso_"+name if loso else "r4_LancRed_"+name)
    files = [folder/f"dev_{step:06d}.json" for step in ((16000, 18000, 20000) if loso else (20000,))]
    allowed = {(r["source"], r["unit"]): r for r in dev}
    if loso:
        args = read(folder/"args.json")
        if set(args["loso"].split(",")) != set(IBL if name == "ibl" else ALLEN):
            raise RuntimeError("Reference population changed")
    scores = defaultdict(list)
    for file in files:
        d = read(file)
        for u in d["units"]:
            key = u["source"], u["unit"]
            if key not in allowed:
                continue
            r = allowed[key]
            if not np.array_equal(u["truth"], r["y"]):
                raise ValueError(f"Truth changed for {key}")
            p = np.asarray(u["vpred" if loso else "pred"])
            scores[key].append(metrics(p, r["y"], r["depth"]))
    ref = {}
    for k, s in scores.items():
        if len(s) != len(files):
            raise RuntimeError("Incomplete baseline")
        ref[k] = {field: float(np.mean([m[field] for m in s])) for field in KEYS}
        ref[k]["depth_errors"] = [e for m in s for e in m["depth_errors"]]
    return ref, {p.parent.name+"/"+p.name: digest(p) for p in files}


def score(rows, name, experiment, calibrated):
    fit, cal, dev = split(rows, name)
    meta = {k: dict(records=len(part), mice=len({r["mouse"] for r in part}),
                    sources=dict(Counter(r["source"] for r in part)))
            for k, part in zip(("fit", "calibration", "evaluation"), (fit, cal, dev))}
    folders = [ROOT / "runs" / experiment / f"{name}_{seed}" for seed in SEEDS]
    meta["decision"] = fit_gain(folders, cal) if calibrated else {"gain": 1.}
    gain = meta["decision"]["gain"]
    if name in ("ibl", "allen"):
        # Select solely by identifier before baseline or model predictions are read.
        import hashlib
        chosen = min(dev, key=lambda r: hashlib.sha256(r["unit"].encode()).digest())
        demo = replay(chosen, folders, gain)
        suffix = "_calibrated" if calibrated else ""
        write(ROOT / "runs" / experiment / ("replay_" + name + suffix + ".json"), demo)
    ref, provenance = baseline(name, dev)
    probs, calls, trans = [], [], []
    for seed in SEEDS:
        folder = ROOT / "runs" / experiment / f"{name}_{seed}"
        state = read(folder/"done.json")
        for k, v in state["artifacts"].items():
            if digest(folder/k) != v["sha256"]:
                raise RuntimeError("Run artifact mismatch")
        conf = read(folder/"config.json")
        if conf["split"] != name or conf["seed"] != seed or conf["ledger"] != digest(ROOT/"ledger.json"):
            raise RuntimeError("Different run")
        for k, part in zip(("train", "cal", "dev"), (fit, cal, dev)):
            if conf["units"][k] != [r["key"] for r in part]:
                raise RuntimeError("Unmatched split")
        with np.load(folder/"model.npz", allow_pickle=False) as model:
            t = float(model["temperature"])
            trans.append(model["transition"])
        with np.load(folder/"predictions.npz", allow_pickle=False) as pred:
            if list(pred["ids"]) != [r["key"] for r in dev]:
                raise RuntimeError("Mismatched predictions")
            p = [probabilities(a[:len(grid(r["depth"]))], r["depth"], t) for a, r in zip(pred["z"], dev)]
        probs.append(p)
        calls.append([decide(a, r["depth"], trans[-1], gain) for a, r in zip(p, dev)])
        provenance[folder.name] = digest(folder/"done.json")
    results = []
    for i, r in enumerate(dev):
        d, y = r["depth"], r["y"]
        p = np.mean([a[i] for a in probs], 0)
        pred = decide(p, d, trans[0], gain)
        m = y >= 0
        c = p[m].max(1)
        idx = np.minimum(9, np.floor(c*10).astype(int))
        bins = np.stack([np.bincount(idx, weights=w, minlength=10) for w in
                         (None, c, (p[m].argmax(1) == y[m]).astype(float))])
        out = dict(source=r["source"], mouse=r["mouse"], key=r["key"], fold=r["fold"],
                   v4=metrics(pred, y, d), seeds=[metrics(a[i], y, d) for a in calls],
                   bins=bins.tolist(), brier=float(((p[m]-np.eye(16)[y[m]])**2).sum(1).mean()))
        if (r["source"], r["unit"]) in ref:
            out["v3"] = ref[r["source"], r["unit"]]
        results.append(out)
    return results, meta, provenance


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="depth1")
    ap.add_argument("--cross-only", action="store_true")
    ap.add_argument("--calibrated", action="store_true")
    a = ap.parse_args()
    print("Usage", quota())
    rows = experiment(load(), a.name)
    result = {"code": code(), "experiment": a.name, "records": len(rows),
              "mice": len({r["mouse"] for r in rows}), "groups": {}, "splits": {}, "inputs": {},
              "sources": dict(Counter(r["source"] for r in rows)),
              "block_counts": dict(Counter(len(r["x"]) for r in rows)),
              "ledger": digest(ROOT/"ledger.json")}
    folds, all_results = [], {}
    for name in ["ibl", "allen"] + ([] if a.cross_only else [f"f{i}" for i in range(5)]):
        out, info, ids = score(rows, name, a.name, a.calibrated)
        print("Scored", name, info["decision"]["gain"], flush=True)
        result["splits"][name] = info
        all_results[name] = out
        result["inputs"].update(ids)
        if name.startswith("f"):
            folds.extend(out)
            continue
        for label, group in [("all", out), ("paired", [r for r in out if "v3" in r]),
                             ("report", [r for r in out if r["fold"] >= 2 and "v3" in r])]:
            result["groups"][name+"_"+label] = pool(group)
        for src in sorted({r["source"] for r in out}):
            result["groups"][name+"_"+src] = pool([r for r in out if r["source"] == src])
    if folds:
        if len({r["key"] for r in folds}) != len(folds):
            raise RuntimeError("Repeated holdout")
        for title, group in [("full", MAIN[:2]), ("lfp", MAIN[2:])] + [(s, [s]) for s in MAIN]:
            match = [r for r in folds if r["source"] in group]
            result["groups"]["folds_"+title] = pool(match)
            result["groups"]["folds_"+title+"_paired"] = pool([r for r in match if "v3" in r])
    tag = "cross" if a.cross_only else "report"
    if a.calibrated:
        tag += "_calibrated"
    base = ROOT/"runs"/a.name
    write(base/(tag+"_details.json"), all_results)
    write(base/(tag+".json"), result)
    for k, g in result["groups"].items():
        if g:
            print(k, g["probes"], g["mice"], "v4/v3 within1, cell, strict",
                  *[tuple(round(100*s[m], 2) for m in ("within1", "cell_v3", "cell_recall"))
                    for s in (g["v4"], g["v3"]) if s])


if __name__ == "__main__":
    main()
