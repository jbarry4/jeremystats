"""Paired comparison of two bench5 results on the same probes, by protocol, half and source.

python paired5.py results/<new>_probes.json results/<old>_probes.json
Mice are resampled (3,000 draws) for a 95% interval on the probe-weighted difference.
"""
from collections import defaultdict
import json
import sys

import numpy as np

KEYS = ("within1", "within40", "exact", "cell_v3", "cell_recall")
PITCH20 = ("ibl", "allen_vc_raw")


def interval(pairs, key):
    mice = defaultdict(list)
    for a, b in pairs:
        mice[a["mouse"]].append(a[key] - b[key])
    totals = np.array([sum(v) for v in mice.values()])
    sizes = np.array([len(v) for v in mice.values()])
    rng = np.random.default_rng(20261224)
    pick = rng.integers(0, len(mice), size=(3000, len(mice)))
    delta = totals[pick].sum(1) / sizes[pick].sum(1)
    return [round(100 * float(x), 2) for x in np.quantile(delta, [.025, .975])]


def main(new, old):
    a, b = json.load(open(new)), json.load(open(old))
    rows = []
    for split in sorted(set(a) & set(b)):
        bk = {x["key"]: x for x in b[split]}
        proto = "known_lab" if split.startswith("f") else "new_lab_" + split
        rows += [(proto, x, bk[x["key"]]) for x in a[split] if x["key"] in bk]
    out = {}
    for proto in sorted({p for p, _, _ in rows}):
        for half, keep in (("tune", lambda x: x["fold"] <= 1), ("report", lambda x: x["fold"] >= 2),
                           ("all", lambda x: True)):
            sel = [(x, y) for p, x, y in rows if p == proto and keep(x)]
            if not sel:
                continue
            groups = {"all": sel, "20 um sources": [s for s in sel if s[0]["source"] in PITCH20],
                      "40 um sources": [s for s in sel if s[0]["source"] not in PITCH20]}
            groups.update({src: [s for s in sel if s[0]["source"] == src] for src in sorted({s[0]["source"] for s in sel})})
            for name, g in groups.items():
                if not g:
                    continue
                rec = dict(probes=len(g))
                for k in KEYS:
                    rec[k] = [round(100 * float(np.mean([x[k] for x, _ in g])), 2),
                              round(100 * float(np.mean([y[k] for _, y in g])), 2)]
                rec["within1_delta_ci"] = interval(g, "within1")
                out[f"{proto}|{half}|{name}"] = rec
    for k, v in out.items():
        w, w40 = v["within1"], v["within40"]
        print(f"{k:45s} n={v['probes']:4d} w1 {w[1]:5.1f} -> {w[0]:5.1f} ({w[0]-w[1]:+5.2f} {v['within1_delta_ci']}) "
              f"w40 {w40[1]:5.1f} -> {w40[0]:5.1f}  rec {v['cell_recall'][1]:5.1f} -> {v['cell_recall'][0]:5.1f}")
    return out


if __name__ == "__main__":
    res = main(sys.argv[1], sys.argv[2])
    if len(sys.argv) > 3:
        with open(sys.argv[3], "w") as f:
            json.dump(res, f, indent=1)
