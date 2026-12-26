# -*- coding: utf-8 -*-
"""s37 (2026-12-24, /loop tick 8): the pre-registered rule of STATUS.md, applied to downloaded results. Local only.

    python s37rule.py [--results ../results] [--arms pspl pspl2] [--ref pspa]

Reads h3true_<arm>_s37seed<k>.json (k = 0, 1, 2) and h3true_<arm>_s37all.json (h3true5.py) and the standard-window
benches <arm><k>.json (bench5.py). True spans: known lab = f0 + f1 (tune), IBL and Allen held out on their tune
half, pooled over probes like the s10 summary. Rule: an arm replaces the reference only if its true-span score at
640 um, tune half, mean of the three protocols, is at least 1 point above the reference's on the same seeds, higher
on each of seeds 0, 1 and 2, and its standard-window tune-half mean is no more than 0.5 below the reference's.
Writes s37_rule.json next to the results.
"""
import argparse
import json
from pathlib import Path

PROT = {"known": ("f0", "f1"), "ibl": ("ibl",), "allen": ("allen",)}
STD = {"known": "known_lab", "ibl": "new_lab_ibl", "allen": "new_lab_allen"}


def pooled(h, off, view, half, metric, splits):
    tot, n = 0., 0
    for s in splits:
        blk = h["splits"].get(s)
        if not blk:
            return None
        part = blk["offsets"][str(int(off)) if str(int(off)) in blk["offsets"] else str(off)][view][half]
        m = part.get(metric) if part else None
        if not m or not m.get("n"):
            continue
        tot += m["mean"] * m["n"]
        n += m["n"]
    return (tot / n, n) if n else None


def true_scores(res, arm, label, off=640, half="tune", view="true", metric="l_within1"):
    f = res / ("h3true_%s_%s.json" % (arm, label))
    if not f.exists():
        return None
    h = json.loads(f.read_text())
    out = {p: pooled(h, off, view, half, metric, sp) for p, sp in PROT.items()}
    have = [v[0] for v in out.values() if v is not None]
    if not have:
        return None
    # the mean of the three protocols; None when one is missing (f0 and f1 hold no report half)
    out["mean"] = sum(have) / 3 if len(have) == 3 else None
    return out


def std_scores(res, name, half="tune"):
    f = res / (name + ".json")
    if not f.exists():
        return None
    d = json.loads(f.read_text())["protocols"]
    out = {p: d[k][half]["all"]["within1"] for p, k in STD.items() if d[k][half].get("all")}
    if len(out) < 3:
        return None
    out["mean"] = sum(out.values()) / 3
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(Path(__file__).resolve().parent.parent / "results"))
    ap.add_argument("--arms", nargs="+", default=["pspl", "pspl2"])
    ap.add_argument("--ref", default="pspa")
    a = ap.parse_args()
    res = Path(a.results)
    table, verdict = {}, {}
    for arm in [a.ref] + a.arms:
        row = {}
        for k in (0, 1, 2):
            row["seed%d" % k] = dict(true640=true_scores(res, arm, "s37seed%d" % k), std=std_scores(res, "%s%d" % (arm, k)))
        row["three"] = {"true%d" % o: true_scores(res, arm, "s37all", off=o) for o in (440, 640, 840)}
        row["three"]["true640_report"] = true_scores(res, arm, "s37all", half="report")
        row["three"]["regions640"] = true_scores(res, arm, "s37all", metric="r_within1")
        row["three"]["both640"] = true_scores(res, arm, "s37all", metric="both_called")
        row["three"]["full640"] = true_scores(res, arm, "s37all", view="full")
        row["three"]["std"] = std_scores(res, arm + "o") if arm != a.ref else None
        table[arm] = row
    ref = table[a.ref]
    for arm in a.arms:
        row = table[arm]
        try:
            d_true = [row["seed%d" % k]["true640"]["mean"] - ref["seed%d" % k]["true640"]["mean"] for k in (0, 1, 2)]
            d_std = [row["seed%d" % k]["std"]["mean"] - ref["seed%d" % k]["std"]["mean"] for k in (0, 1, 2)]
        except (TypeError, KeyError):
            verdict[arm] = dict(decided=False, why="results missing")
            continue
        mean_true, mean_std = sum(d_true) / 3, sum(d_std) / 3
        keep = mean_true >= 1.0 and all(x > 0 for x in d_true) and mean_std >= -0.5
        verdict[arm] = dict(decided=True, keep=keep, true640_gain_by_seed=d_true, true640_gain=mean_true,
                            std_change_by_seed=d_std, std_change=mean_std)
    out = dict(rule=__doc__.split("Rule: ")[1].split("\nWrites")[0].replace("\n", " "), table=table, verdict=verdict)
    (res / "s37_rule.json").write_text(json.dumps(out, indent=1))

    def f(x):
        return "-" if x is None else "%.1f" % (x[0] if isinstance(x, (list, tuple)) else x)
    for arm, row in table.items():
        print(arm)
        for k in (0, 1, 2):
            t, s = row["seed%d" % k]["true640"], row["seed%d" % k]["std"]
            print("  seed %d  true 640 tune: known %s ibl %s allen %s mean %s | standard tune: %s %s %s mean %s" % (
                k, *(f(t and t[p]) for p in ("known", "ibl", "allen")), f(t and t["mean"]),
                *(f(s and s[p]) for p in ("known", "ibl", "allen")), f(s and s["mean"])))
        th = row["three"]
        for key in ("true440", "true640", "true840", "true640_report", "regions640", "both640", "full640", "std"):
            t = th.get(key)
            if t:
                print("  3 seeds %-15s known %s ibl %s allen %s mean %s" % (
                    key, *(f(t[p]) for p in ("known", "ibl", "allen")), f(t["mean"])))
    print(json.dumps(verdict, indent=1))


if __name__ == "__main__":
    main()
