"""Sexton v5, step 1: where do the v4 errors come from?

Reads the saved v4 predictions and the guarded truth. Writes only under the v5 store.
Questions:
  1. How much of the error is a constant depth offset per probe (upper bound) or per source?
  2. How much would a lab recover by measuring its offset on a few labeled mice?
  3. Which layers are confused?
  4. Does averaging the existing v4 arms help on the development half?
"""
from collections import Counter, defaultdict
import hashlib
import json

import numpy as np

import v5path
from v5path import OUT
from cohort import ROOT, load, split
from engine import grid, probabilities, path, CLASSES
from score import metrics
from io4 import digest, write

SEEDS = (0, 1, 2)
SHIFTS = np.arange(-400, 401, 20)
SPLITS = ("ibl", "allen", "f0", "f1", "f2", "f3", "f4")
ARMS = ("depth1", "align", "both", "events", "gamma", "joint", "landmark", "revisit", "shape",
        "spikes", "terrain", "transfer", "weak")


def member(arm, name, keys, rows_by_key):
    """Seed-averaged probabilities for one arm, keyed by token, or None if this arm lacks the split."""
    probs, trans = defaultdict(list), None
    for seed in SEEDS:
        folder = ROOT / "runs" / arm / f"{name}_{seed}"
        if not (folder / "done.json").exists():
            return None, None
        with np.load(folder / "model.npz", allow_pickle=False) as m:
            t = float(m["temperature"])
            if trans is None:
                trans = m["transition"]
        with np.load(folder / "predictions.npz", allow_pickle=False) as pr:
            ids, z = list(pr["ids"]), pr["z"]
        for k, a in zip(ids, z):
            if k in keys:
                r = rows_by_key[k]
                probs[k].append(probabilities(a[:len(grid(r["depth"]))], r["depth"], t))
    if set(probs) != keys or any(len(v) != len(SEEDS) for v in probs.values()):
        return None, None
    return {k: np.mean(v, 0) for k, v in probs.items()}, trans


def shifted(p, d, s):
    """Probabilities read s micrometers further along the probe, edges held."""
    if s == 0:
        return p
    return np.stack([np.interp(d + s, d, p[:, c]) for c in range(p.shape[1])], 1)


def within1_table(p, d, y, trans):
    return [metrics(path(shifted(p, d, s), d, trans), y, d)["within1"] for s in SHIFTS]


def mean_by_probe(values):
    return float(np.mean(values)) if len(values) else None


def few_shot(table, mice, k, draws=300, seed=0):
    """Pick one offset from k labeled mice of a source, apply it to the other mice of that source."""
    rng = np.random.default_rng(seed)
    names = sorted(set(mice))
    if len(names) <= k:
        return None
    mice = np.array(mice)
    base, tuned, chosen = [], [], []
    for _ in range(draws):
        pick = rng.choice(names, k, replace=False)
        cal = np.isin(mice, pick)
        s = int(np.argmax(table[cal].mean(0)))
        chosen.append(int(SHIFTS[s]))
        base.append(table[~cal, SHIFTS.tolist().index(0)].mean())
        tuned.append(table[~cal, s].mean())
    return dict(k=k, unshifted=float(np.mean(base)), calibrated=float(np.mean(tuned)),
                gain=float(np.mean(tuned) - np.mean(base)), offset_median=float(np.median(chosen)),
                offset_iqr=[float(np.percentile(chosen, 25)), float(np.percentile(chosen, 75))])


def main():
    rows = load()
    by_key = {r["key"]: r for r in rows}
    out = {"v4_ledger": digest(ROOT / "ledger.json"), "shifts_um": SHIFTS.tolist(), "splits": {}}
    probes = []
    confusion = defaultdict(lambda: np.zeros((16, 16), int))
    for name in SPLITS:
        _, _, dev = split(rows, name)
        keys = {r["key"] for r in dev}
        base, trans = member("depth1", name, keys, by_key)
        arms = {}
        for arm in ARMS:
            p, _ = member(arm, name, keys, by_key) if arm != "depth1" else (base, trans)
            if p is not None:
                arms[arm] = p
        print(name, len(dev), "arms", sorted(arms), flush=True)
        ens = {k: np.mean([arms[a][k] for a in arms], 0) for k in keys}
        for r in dev:
            k, d, y = r["key"], r["depth"], r["y"]
            table = within1_table(base[k], d, y, trans)
            pred = path(base[k], d, trans)
            ok = y >= 0
            np.add.at(confusion[(name, r["source"])], (y[ok], pred[ok]), 1)
            m = metrics(pred, y, d)
            arm_w1 = {a: metrics(path(arms[a][k], d, trans), y, d)["within1"] for a in arms}
            probes.append(dict(split=name, key=k, source=r["source"], mouse=r["mouse"], fold=r["fold"],
                               contacts=int(ok.sum()), span_um=float(d[-1] - d[0]),
                               within1=m["within1"], exact=m["exact"], cell=m["cell_v3"],
                               recall=m["cell_recall"], argmax_w1=metrics(base[k].argmax(1), y, d)["within1"],
                               table=table, arms=arm_w1,
                               ensemble=metrics(path(ens[k], d, trans), y, d)["within1"]))
    zero = SHIFTS.tolist().index(0)
    for name in SPLITS:
        group = [p for p in probes if p["split"] == name]
        info = {}
        for src in sorted({p["source"] for p in group}) + ["all"]:
            g = [p for p in group if src in ("all", p["source"])]
            t = np.array([p["table"] for p in g])
            dev_half = np.array([p["fold"] <= 1 for p in g])
            s_dev = int(np.argmax(t[dev_half].mean(0))) if dev_half.any() else zero
            mice = [p["mouse"] for p in g]
            info[src] = dict(
                probes=len(g), mice=len(set(mice)),
                within1=float(t[:, zero].mean()), argmax=mean_by_probe([p["argmax_w1"] for p in g]),
                exact=mean_by_probe([p["exact"] for p in g]), cell=mean_by_probe([p["cell"] for p in g]),
                recall=mean_by_probe([p["recall"] for p in g]),
                oracle_probe=float(t.max(1).mean()),
                oracle_probe_offsets=Counter(int(SHIFTS[i]) for i in t.argmax(1)).most_common(8),
                oracle_source=float(t.mean(0).max()), oracle_source_offset=int(SHIFTS[t.mean(0).argmax()]),
                dev_half_offset=int(SHIFTS[s_dev]),
                report_half=dict(unshifted=mean_by_probe(t[~dev_half, zero]),
                                 shifted=mean_by_probe(t[~dev_half, s_dev])),
                few_shot=[few_shot(t, mice, k) for k in (1, 2, 4, 8)],
                deciles=np.percentile(t[:, zero], np.arange(0, 101, 10)).round(3).tolist(),
                arms={a: dict(all=mean_by_probe([p["arms"][a] for p in g if a in p["arms"]]),
                              dev_half=mean_by_probe([p["arms"][a] for p, h in zip(g, dev_half) if h and a in p["arms"]]),
                              report_half=mean_by_probe([p["arms"][a] for p, h in zip(g, dev_half) if not h and a in p["arms"]]))
                      for a in ARMS},
                ensemble=dict(all=mean_by_probe([p["ensemble"] for p in g]),
                              dev_half=mean_by_probe([p["ensemble"] for p, h in zip(g, dev_half) if h]),
                              report_half=mean_by_probe([p["ensemble"] for p, h in zip(g, dev_half) if not h])))
        out["splits"][name] = info
    folds = [p for p in probes if p["split"].startswith("f")]
    t = np.array([p["table"] for p in folds])
    out["folds_main"] = dict(probes=len(folds), within1=float(t[:, zero].mean()),
                             oracle_probe=float(t.max(1).mean()))
    out["confusion"] = {f"{a}|{b}": m.tolist() for (a, b), m in confusion.items()}
    out["classes"] = list(CLASSES)
    write(OUT / "diag" / "diag_v4.json", out)
    write(OUT / "diag" / "probes_v4.json", probes)
    for name, info in out["splits"].items():
        for src, v in info.items():
            print(f"{name:6s} {src:22s} n={v['probes']:4d} w1={100*v['within1']:.1f} "
                  f"oracleP={100*v['oracle_probe']:.1f} oracleS={100*v['oracle_source']:.1f}@{v['oracle_source_offset']} "
                  f"ens={100*v['ensemble']['all']:.1f} few4={v['few_shot'][2] and round(100*v['few_shot'][2]['calibrated'],1)}")
    print("folds main", out["folds_main"])


if __name__ == "__main__":
    main()
