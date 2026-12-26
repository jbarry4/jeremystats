# -*- coding: utf-8 -*-
"""Lab-length windows with their features computed on the short span alone. Public probes only.

    job5.sh h3true5.py --arms pns pvf --splits ibl allen f0 f1 --seeds 0 1 2 --offsets 440 640 840

h3crop5.py cut each probe to the 1,260 um of a 64-contact, 20 um probe but kept the features computed on the full
window. A lab's probe only records its own span, so its common-average reference, its relative-power medians and
its spatial neighbours at the span's ends all come from that span. Here each test probe's own 48 windows are cut
to the span's rows first (the span's top `offset` um above the middle of the labeled upper molecular layer, as in
h3crop5.py) and v4's features are computed on those rows only (features.stream_blocks, 48 windows at a time as
retoken5.tokens does). The arm's saved networks read three versions of the same contacts:
  full    the full window's calls on the kept contacts
  cut     the full window's features of the kept contacts (h3crop5.py)
  true    features computed on the span alone (a lab probe's view)
and each is scored like h3crop5.py (layers and regions within one contact, regions found, both blades called on
probes labeled with both, CA1 called cortex/white matter/alveus, upper blade called CA3/other). Visual Coding raw
records (read over HTTP) are left out; the Allen split is scored on its tune half unless --allen-all. Inference only.
Writes <SEXTON5_ROOT>/bench/h3true_<arm>.json.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import multiprocessing
import os

import numpy as np
import torch

import v5path  # noqa: F401
from v5path import OUT
from cohort import load, split
from features import BLOCKS, GROUP, stream_blocks
from io4 import write
from relabel5 import FRAMES, frame
from coarse5 import probe_stats
from edge5 import cut, nets, calls
from h3crop5 import place, signature, summarize
from perturb5 import both_blades
import retoken5 as R


def span_tokens(args):
    r, offsets, span = args
    try:
        p = R.plan(r, "own")
        W = R.windows(r, p["own"], False)
        with np.load(R.shard(r) / "rows.npz", allow_pickle=False) as z:
            d_all, bad_all = z["depth_um"].astype("f"), z["bad"].astype(bool)
        d_rec = np.asarray(r["depth"], float)
        if len(d_rec) != len(d_all) or not np.allclose(d_rec - d_rec[0], d_all - d_all[0], atol=1e-3):
            return r["key"], None, "record rows differ from shard rows"
        out = {}
        for off in offsets:
            w = place(r, off, span)
            if w is None:
                continue
            q, keep = cut(r, top=w[0], bottom=w[1])
            d, bad = d_all[keep], bad_all[keep]
            if np.count_nonzero(~bad) < 8:
                continue
            Wk = W[:, keep]
            blocks = []
            step = BLOCKS * GROUP
            for k in range(0, len(Wk), step):
                blocks.extend(stream_blocks((x.astype("f") * 0.25 for x in Wk[k:k + step]), d, bad, r["nyquist"]))
            out[off] = (w, np.stack(blocks).astype("e"))
        return r["key"], out, None
    except Exception as exc:  # noqa: BLE001
        return r["key"], None, repr(exc)


def stats(pred, y, d, full=None):
    s = probe_stats(pred, y, d)
    s.update(signature(pred, y))
    if both_blades(y):
        s["both_called"] = float(both_blades(pred))
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", default=["pns"])
    ap.add_argument("--splits", nargs="+", default=["ibl", "allen", "f0", "f1"])
    ap.add_argument("--seeds", nargs="*", type=int, default=[0, 1, 2])
    ap.add_argument("--offsets", nargs="+", type=float, default=[440., 640., 840.])
    ap.add_argument("--span", type=float, default=1260.)
    ap.add_argument("--frame", choices=FRAMES, default="physio")
    ap.add_argument("--workers", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 4)))
    ap.add_argument("--allen-all", action="store_true", help="score every Allen held-out probe, not only the tune half")
    ap.add_argument("--label", default="")
    a = ap.parse_args()
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    rows = frame(load(), a.frame)
    tests = {}
    for name in a.splits:
        _, _, test = split(rows, name)
        test = [r for r in test if r["source"] != "allen_vc_raw"]
        if name == "allen" and not a.allen_all:
            test = [r for r in test if r["fold"] <= 1]
        tests[name] = test
    unique = {}
    for test in tests.values():
        for r in test:
            unique.setdefault(r["key"], r)
    print("Probes", len(unique), flush=True)
    tok, errors = {}, {}
    with ProcessPoolExecutor(a.workers, mp_context=multiprocessing.get_context("fork")) as pool:
        for key, out, err in pool.map(span_tokens, [(r, a.offsets, a.span) for r in unique.values()], chunksize=2):
            if err:
                errors[key] = err
            else:
                tok[key] = out
    print("Span tokens built", len(tok), "errors", len(errors), list(errors.items())[:3], flush=True)
    for arm in a.arms:
        result = dict(arm=arm, frame=a.frame, seeds=a.seeds, span=a.span, offsets=a.offsets, errors=errors, splits={})
        for name, test in tests.items():
            ms = nets(arm, name, a.seeds, dev)
            if not ms:
                print(arm, name, "no members", flush=True)
                continue
            base = calls(ms, test, dev)
            block = dict(members=len(ms), offsets={})
            for off in a.offsets:
                pick = [i for i, r in enumerate(test) if r["key"] in tok and off in tok[r["key"]]]
                pieces = [cut(test[i], *tok[test[i]["key"]][off][0]) for i in pick]
                cut_calls = calls(ms, [q for q, _ in pieces], dev)
                true_calls = calls(ms, [dict(q, x=tok[test[i]["key"]][off][1].astype("f"))
                                        for i, (q, _) in zip(pick, pieces)], dev)
                per = {"full": [], "cut": [], "true": []}
                for j, i in enumerate(pick):
                    q, keep = pieces[j]
                    y, d = np.asarray(q["y"]), np.asarray(q["depth"], float)
                    if not (y >= 0).any():
                        continue
                    for kind, pred in (("full", np.asarray(base[i])[keep]), ("cut", np.asarray(cut_calls[j])),
                                       ("true", np.asarray(true_calls[j]))):
                        s = stats(pred, y, d)
                        s.update(key=test[i]["key"], source=test[i]["source"], fold=test[i]["fold"])
                        per[kind].append(s)
                e = {kind: dict(all=summarize(v), tune=summarize([x for x in v if x["fold"] <= 1]),
                                report=summarize([x for x in v if x["fold"] >= 2]))
                     for kind, v in per.items()}
                block["offsets"][str(int(off))] = e
                for kind in ("full", "cut", "true"):
                    t = e[kind]["all"]
                    if t:
                        print(arm, name, int(off), kind, "probes", t["probes"],
                              *(f"{k} {t[k]['mean']}" for k in ("l_within1", "r_within1", "both_called",
                                                                "ca1_called_top", "upper_called_ca3_other",
                                                                "found|CA1", "found|upper blade") if k in t),
                              flush=True)
            result["splits"][name] = block
        write(OUT / "bench" / (f"h3true_{arm}_{a.label}.json" if a.label else f"h3true_{arm}.json"), result)


if __name__ == "__main__":
    main()
