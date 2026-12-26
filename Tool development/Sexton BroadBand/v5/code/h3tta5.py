# -*- coding: utf-8 -*-
"""Reading a lab-length span several ways and averaging: does it help? Public probes only, inference only.

    job5.sh h3tta5.py --arms pspa --splits ibl allen f0 f1 --seeds 0 1 2 --offsets 440 640 840 --frac 0.75

Why (2026-12-24, /loop tick 7, after s35/s36): span training (psp, pspa) fixed v5's collapse on short spans, but on
public probes cut to a 64-contact span (h3true5.py, "true" view) it still reads 4 to 6 points below its own calls
on the same contacts inside the full window. The features of a span depend on the span's extent (common average,
median row, typical scale). Reading the same probe also as shorter sub-spans gives the network the same contacts
under other references; averaging the contact probabilities of the views is a test-time ensemble over references.
It needs no labels and no training, so it could be used on the lab's probes as is.

For each test probe and span (placed as in h3crop5.py / h3true5.py: top `offset` um above the middle of the
labeled upper molecular layer, 1,260 um), the span's own 48 windows are cut to the span's rows and v4's features
computed on those rows alone ("true", as h3true5.py), and again for `--nsub` sub-spans of `--frac` of the span's
rows (top, bottom, middle). Each view's contact probabilities (members averaged, as edge5.calls) are averaged per
contact over the views that hold it, then decoded with the v5 decoder ("tta"). Both are scored like h3true5.py.
Visual Coding raw records are left out; the Allen split is scored on its tune half unless --allen-all.
Writes <SEXTON5_ROOT>/bench/h3tta_<arm>[_<label>].json.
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
from decode5 import decode
from edge5 import cut, nets
from h3crop5 import place, summarize
from h3true5 import stats
from pitch5 import grid5, probabilities5
from train5 import predict
import retoken5 as R


def subspans(n, frac, nsub):
    m = int(round(frac * n))
    if m < 8 or m >= n:
        return []
    starts = [0, n - m, (n - m) // 2][:nsub]
    return sorted({(s, s + m) for s in starts})


def feats(Wk, d, bad, nyquist):
    blocks = []
    step = BLOCKS * GROUP
    for k in range(0, len(Wk), step):
        blocks.extend(stream_blocks((x.astype("f") * 0.25 for x in Wk[k:k + step]), d, bad, nyquist))
    return np.stack(blocks).astype("e")


def span_tokens(args):
    r, offsets, span, frac, nsub = args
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
            xs = feats(Wk, d, bad, r["nyquist"])
            subs = []
            for lo, hi in subspans(len(d), frac, nsub):
                if np.count_nonzero(~bad[lo:hi]) < 8:
                    continue
                subs.append((lo, hi, feats(Wk[:, lo:hi], d[lo:hi], bad[lo:hi], r["nyquist"])))
            out[off] = (w, xs, subs)
        return r["key"], out, None
    except Exception as exc:  # noqa: BLE001
        return r["key"], None, repr(exc)


def probs(members_, rows, dev):
    total = [0.] * len(rows)
    for m in members_:
        z = predict(m["net"], rows, dev, m["tta"], m["pitch"], m["pool"])
        for i, r in enumerate(rows):
            g = grid5(r["depth"], m["pitch"])
            total[i] = total[i] + probabilities5(z[i][:len(g)], r["depth"], m["t"], m["pitch"])
    return [p / len(members_) for p in total]


def piece(q, lo, hi, x):
    d = np.asarray(q["depth"], float)
    return dict(q, depth=(d[lo:hi] - d[lo]).astype(np.asarray(q["depth"]).dtype), x=x.astype("f"),
                bad=np.asarray(q["bad"])[lo:hi], y=np.asarray(q["y"])[lo:hi], sub=np.asarray(q["sub"])[lo:hi])


def score(ms, test, pick, qs, views, owner, spans_, dev):
    trans = ms[0]["trans"]
    P = probs(ms, views, dev)
    acc = [np.array(P[j], float) for j in range(len(pick))]
    cnt = [np.ones(len(acc[j])) for j in range(len(pick))]
    for k, (j, (lo, hi)) in enumerate(zip(owner, spans_)):
        acc[j][lo:hi] += P[len(pick) + k]
        cnt[j][lo:hi] += 1
    per = {"true": [], "tta": []}
    for j, (i, q) in enumerate(zip(pick, qs)):
        y, d = np.asarray(q["y"]), np.asarray(q["depth"], float)
        if not (y >= 0).any():
            continue
        for kind, p in (("true", P[j]), ("tta", acc[j] / cnt[j][:, None])):
            pred = np.asarray(decode(p, q["depth"], trans, 0., "order"))
            s = stats(pred, y, d)
            s.update(key=test[i]["key"], source=test[i]["source"], fold=test[i]["fold"])
            per[kind].append(s)
    return {kind: dict(all=summarize(v), tune=summarize([x for x in v if x["fold"] <= 1]),
                       report=summarize([x for x in v if x["fold"] >= 2])) for kind, v in per.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", default=["pspa"])
    ap.add_argument("--splits", nargs="+", default=["ibl", "allen", "f0", "f1"])
    ap.add_argument("--seeds", nargs="*", type=int, default=[0, 1, 2])
    ap.add_argument("--offsets", nargs="+", type=float, default=[440., 640., 840.])
    ap.add_argument("--span", type=float, default=1260.)
    ap.add_argument("--frac", type=float, default=.75)
    ap.add_argument("--nsub", type=int, default=3)
    ap.add_argument("--frame", choices=FRAMES, default="physio")
    ap.add_argument("--workers", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 4)))
    ap.add_argument("--allen-all", action="store_true", help="score every Allen held-out probe, not only the tune half")
    ap.add_argument("--label", default="")
    ap.add_argument("--each", nargs="*", type=int, default=[], help="also score these seeds one by one (rule 8.3)")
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
        jobs = [(r, a.offsets, a.span, a.frac, a.nsub) for r in unique.values()]
        for key, out, err in pool.map(span_tokens, jobs, chunksize=2):
            if err:
                errors[key] = err
            else:
                tok[key] = out
    print("Span tokens built", len(tok), "errors", len(errors), list(errors.items())[:3], flush=True)
    for arm in a.arms:
        result = dict(arm=arm, frame=a.frame, seeds=a.seeds, span=a.span, offsets=a.offsets, frac=a.frac,
                      nsub=a.nsub, errors=errors, splits={})
        for name, test in tests.items():
            ms = nets(arm, name, a.seeds, dev)
            if not ms:
                print(arm, name, "no members", flush=True)
                continue
            block = dict(members=len(ms), offsets={}, each={})
            each = {sd: nets(arm, name, [sd], dev) for sd in a.each}
            for off in a.offsets:
                pick = [i for i, r in enumerate(test) if r["key"] in tok and off in tok[r["key"]]]
                qs = [cut(test[i], *tok[test[i]["key"]][off][0])[0] for i in pick]
                views = [dict(q, x=tok[test[i]["key"]][off][1].astype("f")) for i, q in zip(pick, qs)]
                owner, spans_ = [], []
                for j, (i, q) in enumerate(zip(pick, qs)):
                    for lo, hi, xs in tok[test[i]["key"]][off][2]:
                        views.append(piece(q, lo, hi, xs))
                        owner.append(j)
                        spans_.append((lo, hi))
                e = score(ms, test, pick, qs, views, owner, spans_, dev)
                for sd, m1 in each.items():
                    if m1:
                        block["each"].setdefault(str(sd), {})[str(int(off))] = score(m1, test, pick, qs, views, owner,
                                                                                    spans_, dev)
                block["offsets"][str(int(off))] = e
                for kind in ("true", "tta"):
                    t = e[kind]["all"]
                    if t:
                        print(arm, name, int(off), kind, "probes", t["probes"],
                              *(f"{k} {t[k]['mean']}" for k in ("l_within1", "r_within1", "both_called",
                                                                "ca1_called_top", "upper_called_ca3_other")
                                if k in t), flush=True)
            result["splits"][name] = block
        write(OUT / "bench" / (f"h3tta_{arm}_{a.label}.json" if a.label else f"h3tta_{arm}.json"), result)


if __name__ == "__main__":
    main()
