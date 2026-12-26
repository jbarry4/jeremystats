"""Sexton v5 benchmark. One scorer for v4 and v5 runs, on the same probes, in the published label frame
or (--frame physio) with the pre-registered per-source offsets of relabel5.py.

Protocols, always reported apart:
  known lab   five mouse folds (f0 to f4): new mice from sources seen in training
  new lab     the IBL family or the Allen pipeline held out whole (ibl, allen), no labels used
  new lab, calibrated   as above, then one depth offset per source measured on k labeled mice
                        of that source and applied to its other mice (those k mice are not scored)
Halves: tune = mice in folds 0 and 1 (decisions); report = folds 2 to 4 (numbers we quote).
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np

import v5path
from v5path import OUT
from cohort import ROOT, load, split
from score import metrics
from io4 import write
from pitch5 import grid5, probabilities5
from decode5 import decode, shape
from relabel5 import FRAMES, frame

SPLITS = ("ibl", "allen", "f0", "f1", "f2", "f3", "f4")
OFFSETS = np.arange(-200, 201, 20)
KEYS = ("within1", "exact", "cell_v3", "cell_recall", "within40", "within2")


def folder(arm):
    """'v4:depth1' reads the v4 store, a bare name reads v5 runs."""
    if arm.startswith("v4:"):
        return ROOT / "runs" / arm[3:]
    return OUT / "runs" / arm


# which saved predictions are scored: "predictions.npz", or with --pred nosort the unit columns hidden
# (train5 --units also writes predictions_nosort.npz)
PRED = {"file": "predictions.npz"}


def members(arm, name):
    """'arm@0,1,2' limits the seeds."""
    arm, _, seeds = arm.partition("@")
    base = folder(arm)
    runs = sorted(p for p in base.glob(f"{name}_*") if (p / "done.json").exists())
    if seeds:
        runs = [p for p in runs if p.name.rsplit("_", 1)[1] in seeds.split(",")]
    return runs


def run_ids(arm, name):
    runs = members(arm, name)
    if not runs:
        raise RuntimeError(f"No finished runs for {arm} {name}")
    with np.load(runs[0] / PRED["file"], allow_pickle=False) as pr:
        return list(pr["ids"])


def probs(arms, name, dev):
    """Average the temperature-scaled contact probabilities of every finished seed of every arm.
    Few-shot runs leave out their labeled mice; every member must leave out the same ones."""
    total, count, trans = {r["key"]: 0. for r in dev}, 0, None
    for arm in arms:
        for run in members(arm, name):
            with np.load(run / "model.npz", allow_pickle=False) as m:
                t = float(m["temperature"])
                pitch = float(m["pitch"]) if "pitch" in m.files else 40.
                trans = m["transition"] if trans is None else trans
            with np.load(run / PRED["file"], allow_pickle=False) as pr:
                ids, z = list(pr["ids"]), pr["z"]
            pos = {k: i for i, k in enumerate(ids)}
            if not all(r["key"] in pos for r in dev):
                raise RuntimeError(f"Different evaluation rows in {run}")
            for r in dev:
                a = z[pos[r["key"]]]
                g = grid5(r["depth"], pitch)
                total[r["key"]] = total[r["key"]] + probabilities5(a[:len(g)], r["depth"], t, pitch)
            count += 1
    return {k: v / count for k, v in total.items()}, trans, count


def within_um(p, y, d, tol=40.):
    ok = y >= 0
    near = abs(d[:, None] - d[None, :]) <= tol + 1e-3
    match = (p[:, None] == y[None, :]) & near
    return float(match.any(1)[ok].mean())


def shifted(p, d, s):
    if s == 0:
        return p
    return np.stack([np.interp(d + s, d, p[:, c]) for c in range(p.shape[1])], 1)


def score_split(arms, name, rows, offsets, subset=None, tgain=1., tmode="scale"):
    _, _, dev = split(rows, name)
    keep = None
    for arm in arms + ([subset] if subset else []):
        ids = set(run_ids(arm, name))
        keep = ids if keep is None else keep & ids
    dev = [r for r in dev if r["key"] in keep]
    p, trans, n = probs(arms, name, dev)
    out = []
    for r in dev:
        d, y = r["depth"], r["y"]
        pred = decode(p[r["key"]], d, trans, tgain, tmode)
        m = metrics(pred, y, d)
        rec = dict(key=r["key"], source=r["source"], mouse=r["mouse"], fold=r["fold"],
                   within1=m["within1"], exact=m["exact"], cell_v3=m["cell_v3"],
                   cell_recall=m["cell_recall"], within40=within_um(pred, y, d), within2=m["within2"],
                   **shape(pred, y, d, trans))
        if offsets:
            rec["table"] = [metrics(decode(shifted(p[r["key"]], d, s), d, trans, tgain, tmode), y, d)["within1"]
                            for s in OFFSETS]
        out.append(rec)
    return out, n


def summary(group):
    if not group:
        return None
    out = dict(probes=len(group), mice=len({g["mouse"] for g in group}),
               **{k: round(100 * float(np.mean([g[k] for g in group])), 2) for k in KEYS})
    for k in ("segments", "true_segments", "rare"):
        if k in group[0]:
            out[k] = round(float(np.mean([g[k] for g in group])), 2)
    return out


def calibrated(group, k=4, draws=400, seed=0):
    """One offset per source from k labeled mice; scored on that source's other mice."""
    rng = np.random.default_rng(seed)
    zero = OFFSETS.tolist().index(0)
    result = {}
    for src in sorted({g["source"] for g in group}):
        g = [x for x in group if x["source"] == src]
        mice = np.array([x["mouse"] for x in g])
        names = sorted(set(mice))
        if len(names) <= k + 2:
            continue
        t = np.array([x["table"] for x in g])
        base, tuned, chosen = [], [], []
        for _ in range(draws):
            cal = np.isin(mice, rng.choice(names, k, replace=False))
            s = int(np.argmax(t[cal].mean(0)))
            chosen.append(int(OFFSETS[s]))
            base.append(t[~cal, zero].mean())
            tuned.append(t[~cal, s].mean())
        result[src] = dict(probes=len(g), mice=len(names), k=k, zero_shot=round(100 * np.mean(base), 2),
                           calibrated=round(100 * np.mean(tuned), 2), offset_median=float(np.median(chosen)))
    total = sum(v["probes"] for v in result.values())
    if total:
        result["all"] = dict(probes=total, zero_shot=round(sum(v["zero_shot"] * v["probes"] for v in result.values()) / total, 2),
                             calibrated=round(sum(v["calibrated"] * v["probes"] for v in result.values()) / total, 2))
    return result


def main(argv=None, rows=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", required=True, help="averaged together; v4:<arm> for v4 runs")
    ap.add_argument("--label", required=True)
    ap.add_argument("--splits", nargs="+", default=list(SPLITS))
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--subset", default="", help="score only the probes this arm's runs scored")
    ap.add_argument("--tgain", type=float, default=1., help="scale on the log transition prior in decoding")
    ap.add_argument("--tmode", choices=("scale", "order", "mbr", "mbrlog", "orderboth"), default="scale",
                    help="scale every transition, or only those in the training layer order")
    ap.add_argument("--frame", choices=FRAMES, default="published", help="label frame scored (relabel5.py)")
    ap.add_argument("--pred", choices=("", "nosort"), default="",
                    help="nosort: score the predictions made with the unit columns hidden (train5 --units)")
    a = ap.parse_args(argv)
    PRED["file"] = "predictions_nosort.npz" if a.pred == "nosort" else "predictions.npz"
    rows = frame(rows if rows is not None else load(), a.frame)
    result = dict(arms=a.arms, label=a.label, subset=a.subset, protocols={})
    if a.pred:
        result.update(pred=a.pred)
    if a.tgain != 1.:
        result.update(tgain=a.tgain, tmode=a.tmode)
    if a.frame != "published":
        result.update(frame=a.frame)
    per = {}
    for name in a.splits:
        out, n = score_split(a.arms, name, rows, a.calibrate and name in ("ibl", "allen"), a.subset or None,
                             a.tgain, a.tmode)
        per[name] = out
        result.setdefault("members", {})[name] = n
    folds = [x for s in a.splits if s.startswith("f") for x in per[s]]
    cross = {s: per[s] for s in a.splits if s in ("ibl", "allen")}
    for proto, group in [("known_lab", folds)] + [("new_lab_" + s, g) for s, g in cross.items()]:
        if not group:
            continue
        block = {}
        for half, keep in (("tune", lambda x: x["fold"] <= 1), ("report", lambda x: x["fold"] >= 2),
                           ("all", lambda x: True)):
            g = [x for x in group if keep(x)]
            block[half] = dict(all=summary(g), **{src: summary([x for x in g if x["source"] == src])
                                                  for src in sorted({x["source"] for x in g})})
        if proto != "known_lab" and a.calibrate:
            block["calibrated_k4"] = calibrated(group)
        result["protocols"][proto] = block
    tag = a.label
    write(OUT / "bench" / f"{tag}.json", result)
    write(OUT / "bench" / f"{tag}_probes.json", {k: [{f: x[f] for f in x if f != "table"} for x in v]
                                                  for k, v in per.items()})
    for proto, block in result["protocols"].items():
        for half in ("tune", "report", "all"):
            s = block[half]["all"]
            if s:
                print(f"{tag:14s} {proto:15s} {half:6s} n={s['probes']:4d} w1={s['within1']:.1f} "
                      f"ex={s['exact']:.1f} cell={s['cell_v3']:.1f} rec={s['cell_recall']:.1f} w40={s['within40']:.1f} "
                      f"w2={s.get('within2', float('nan')):.1f} "
                      f"seg={s['segments']:.2f}/{s['true_segments']:.2f} rare={s['rare']:.2f}")
        if "calibrated_k4" in block and "all" in block["calibrated_k4"]:
            c = block["calibrated_k4"]["all"]
            print(f"{tag:14s} {proto:15s} k4     zero={c['zero_shot']:.1f} calibrated={c['calibrated']:.1f}")


if __name__ == "__main__":
    import sys
    if "--batch" in sys.argv:
        # --batch file.json: a list of argument lists, scored one after another on rows loaded once
        items = json.loads(Path(sys.argv[sys.argv.index("--batch") + 1]).read_text())
        rows = load()
        for argv in items:
            main([str(x) for x in argv], rows)
    elif "--many" in sys.argv:
        # --many label1:arm1+arm2 label2:arm3[:tgain[:tmode]] -- <shared options>
        i = sys.argv.index("--many")
        j = sys.argv.index("--") if "--" in sys.argv else len(sys.argv)
        shared = sys.argv[j + 1:]
        rows = load()
        for item in sys.argv[i + 1:j]:
            label, arms, *rest = item.split(":")
            extra = (["--tgain", rest[0]] if rest else []) + (["--tmode", rest[1]] if len(rest) > 1 else [])
            main(["--label", label, "--arms", *arms.split("+"), *shared, *extra], rows)
    else:
        main()
