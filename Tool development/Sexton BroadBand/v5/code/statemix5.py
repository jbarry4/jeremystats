"""Brain state of the windows each record's v4 token was made from, by source. Diagnostic only.

    python statemix5.py [--out statemix5.json]

Every v4 token averages the first 48 non-overlapping windows (chronological) of its v3 shard, whatever the
animal was doing. If one lab's windows are mostly theta (running, task) and another's mostly quiet (sharp
waves), the same layer gives different band-power profiles in the two labs. Here, per record: the v3 shard's
per-window theta/delta value (windows.npz theta_delta) for the 48 token windows and for all stored windows,
summarized by source (median over records of the record median, and the share of windows above fixed cuts).
Writes <SEXTON5_ROOT>/bench/<out>.
"""
import argparse
from collections import defaultdict

import numpy as np

import v5path
from v5path import OUT
from cohort import load, SRC, ROOT as V4ROOT
from io4 import write


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="statemix5.json")
    a = ap.parse_args()
    rows = load()
    per = defaultdict(list)
    cuts = (0.5, 1.0, 2.0, 4.0)
    first = None
    for r in rows:
        folder = SRC / "shards" / r["source"] / r["unit"]
        try:
            with np.load(folder / "windows.npz", allow_pickle=False) as z:
                td = np.asarray(z["theta_delta"], float)
                if first is None:
                    first = {k: [float(np.nanmin(z[k])), float(np.nanmedian(z[k])), float(np.nanmax(z[k]))]
                             for k in z.files if np.asarray(z[k]).dtype.kind in "fi" and np.asarray(z[k]).ndim == 1}
            with np.load(V4ROOT / "tokens" / (r["key"] + ".npz"), allow_pickle=False) as z:
                idx = np.asarray(z["indices"], int)
        except (OSError, KeyError) as exc:
            per[r["source"]].append(dict(error=repr(exc)))
            continue
        used, every = td[idx], td
        per[r["source"]].append(dict(
            n_all=int(len(every)), n_used=int(len(used)),
            used_median=float(np.nanmedian(used)), all_median=float(np.nanmedian(every)),
            used_share={str(c): float(np.nanmean(used > c)) for c in cuts},
            all_share={str(c): float(np.nanmean(every > c)) for c in cuts},
            room=int(len(every) - len(used))))
    out = dict(fields=first, sources={})
    for src, recs in sorted(per.items()):
        ok = [x for x in recs if "error" not in x]
        if not ok:
            out["sources"][src] = dict(records=len(recs), errors=len(recs))
            continue
        s = dict(records=len(recs), errors=len(recs) - len(ok),
                 used_median=float(np.median([x["used_median"] for x in ok])),
                 all_median=float(np.median([x["all_median"] for x in ok])),
                 used_q=[float(np.percentile([x["used_median"] for x in ok], q)) for q in (10, 25, 75, 90)],
                 windows_all=float(np.median([x["n_all"] for x in ok])),
                 room=float(np.median([x["room"] for x in ok])))
        for c in cuts:
            s["used_share_" + str(c)] = float(np.mean([x["used_share"][str(c)] for x in ok]))
            s["all_share_" + str(c)] = float(np.mean([x["all_share"][str(c)] for x in ok]))
        out["sources"][src] = s
        print(src, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items() if k != "used_q"},
              flush=True)
    write(OUT / "bench" / a.out, out)
    print("fields", first)


if __name__ == "__main__":
    main()
