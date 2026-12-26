# -*- coding: utf-8 -*-
"""Which changes to the recorded signal break v5 the way the lab's older recordings broke it? Public probes only.

    job5.sh perturb5.py --arm pns --splits ibl allen f0 f1 --seeds 0 1 2 [--workers 16] [--limit N]

Why (2026-12-24, /loop): the lab check found v5 placing both blades on 20 of 23 DS-hit lab recordings made in
2026 but on 13 of 38 made 2023 to 2025, calling white matter or cortex where v3 sees CA1. Header settings, brain
state, line noise, bad-contact counts and probe depth were ruled out, and short (64-contact) windows do not do it
on public probes (h3crop5.py). The lab recordings are not used for development, so this asks on public probes
which plausible recording differences produce that pattern.

Each test probe's own 48 windows (the ones its v4 token averaged, from its v3 shard) are changed, v4's features
(features.stream_blocks, through retoken5.tokens) are computed again, and the arm's saved networks read the new
token. Changes, fixed per probe by a seeded generator:
  none           the windows unchanged (checks that the stored token is reproduced)
  gain30, gain60 per-contact gain, log-normal with sigma 0.3 / 0.6 (impedance spread)
  noise1, noise3 white noise added to every contact, 1x / 3x the median 150-600 Hz RMS of the probe
  xtalk30, xtalk60  each contact mixed with its two neighbours in depth (30% / 60% of its signal; crosstalk)
  hp3            high-pass 3 Hz (2nd-order Butterworth, zero phase)
  invert         every contact's sign flipped
  dead3          three random good contacts replaced by low noise and not flagged bad
Scored like h3crop5.py: layers within one contact, regions within one contact, region found, both blades placed
(at least 2 contacts of each, among probes whose labels hold both), the share of labeled CA1 contacts called
cortex/white matter/alveus and of labeled upper-blade contacts called CA3/CA2 or other. Visual Coding raw records
(their windows come from the public file over HTTP) are left out. The Allen split is scored on its tune half
only (folds 0 and 1). Inference only. Writes <SEXTON5_ROOT>/bench/perturb_<arm>.json.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import multiprocessing
import os
import time

import numpy as np
from scipy.signal import butter, sosfiltfilt
import torch

import v5path  # noqa: F401
from v5path import OUT
from cohort import load, split
from features import FS, SAMPLES
from io4 import write
from relabel5 import FRAMES, frame
from coarse5 import probe_stats, regions
from edge5 import nets, calls
from h3crop5 import signature, summarize
import retoken5 as R

VARIANTS = ("none", "gain30", "gain60", "noise1", "noise3", "xtalk30", "xtalk60", "hp3", "invert", "dead3")
HF = butter(4, 150, "hp", fs=FS, output="sos")
HP3 = butter(2, 3, "hp", fs=FS, output="sos")


def rng_for(key, name):
    return np.random.default_rng(int.from_bytes(hashlib.sha256(f"perturb5|{key}|{name}".encode()).digest()[:8], "little"))


def change(W, name, depth, bad, key):
    """W: windows x rows x samples (int16 counts, float here). Returns the changed windows (float32)."""
    X = W.astype(np.float32)
    if name == "none":
        return X
    g = rng_for(key, name)
    n_rows = X.shape[1]
    good = np.flatnonzero(~bad)
    if name.startswith("gain"):
        sigma = int(name[4:]) / 100.
        return X * np.exp(g.normal(0., sigma, n_rows)).astype(np.float32)[None, :, None]
    if name.startswith("noise"):
        f = float(name[5:])
        hf = sosfiltfilt(HF, X, axis=-1)
        rms = np.sqrt((hf ** 2).mean(axis=(0, 2)))
        level = f * float(np.median(rms[good])) if len(good) else 0.
        return X + g.normal(0., level, X.shape).astype(np.float32)
    if name.startswith("xtalk"):
        a = int(name[5:]) / 100.
        order = np.argsort(depth, kind="stable")
        Y = X[:, order]
        up = np.concatenate([Y[:, :1], Y[:, :-1]], 1)
        down = np.concatenate([Y[:, 1:], Y[:, -1:]], 1)
        Z = (1 - a) * Y + a / 2 * (up + down)
        out = np.empty_like(X)
        out[:, order] = Z
        return out
    if name == "hp3":
        return sosfiltfilt(HP3, X, axis=-1).astype(np.float32)
    if name == "invert":
        return -X
    if name == "dead3":
        if len(good) < 6:
            return X
        pick = g.choice(good, 3, replace=False)
        level = 0.05 * float(np.median(X[:, good].std(axis=(0, 2))))
        X = X.copy()
        X[:, pick] = g.normal(0., level, (X.shape[0], 3, X.shape[2])).astype(np.float32)
        return X
    raise ValueError(name)


def build(args):
    r, names = args
    try:
        t = time.time()
        p = R.plan(r, "own")
        W = R.windows(r, p["own"], False)
        with np.load(R.shard(r) / "rows.npz", allow_pickle=False) as z:
            d, bad = z["depth_um"].astype("f"), z["bad"].astype(bool)
        out = {}
        for name in names:
            out[name] = R.tokens(r, change(W, name, d, bad, r["key"])).astype("e")
        x0 = np.asarray(r["x"], np.float64)
        n0 = out["none"].astype(np.float64)
        check = dict(corr=float(np.corrcoef(x0.ravel(), n0.ravel())[0, 1]), max_abs=float(np.max(np.abs(x0 - n0))))
        return r["key"], out, check, round(time.time() - t, 1), None
    except Exception as exc:  # noqa: BLE001
        return r["key"], None, None, 0., repr(exc)


def both_blades(seq):
    rg = regions(seq)
    return int((rg == 3).sum() >= 2 and (rg == 5).sum() >= 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="pns")
    ap.add_argument("--splits", nargs="+", default=["ibl", "allen", "f0", "f1"])
    ap.add_argument("--seeds", nargs="*", type=int, default=[0, 1, 2])
    ap.add_argument("--variants", nargs="+", default=list(VARIANTS))
    ap.add_argument("--frame", choices=FRAMES, default="physio")
    ap.add_argument("--workers", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 4)))
    ap.add_argument("--limit", type=int, default=0, help="probes per split (smoke test)")
    ap.add_argument("--label", default="")
    a = ap.parse_args()
    if a.variants[0] != "none":
        a.variants = ["none"] + [v for v in a.variants if v != "none"]
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    rows = frame(load(), a.frame)
    tests = {}
    for name in a.splits:
        _, _, test = split(rows, name)
        test = [r for r in test if r["source"] != "allen_vc_raw"]
        if name == "allen":
            test = [r for r in test if r["fold"] <= 1]
        tests[name] = test[:a.limit or None]
    unique = {}
    for test in tests.values():
        for r in test:
            unique.setdefault(r["key"], r)
    print("Probes to rebuild", len(unique), "variants", a.variants, flush=True)
    tok, checks, errors, t0 = {}, [], {}, time.time()
    ctx = multiprocessing.get_context("fork")
    with ProcessPoolExecutor(a.workers, mp_context=ctx) as pool:
        for i, (key, out, check, sec, err) in enumerate(pool.map(build, [(r, a.variants) for r in unique.values()],
                                                                 chunksize=2)):
            if err:
                errors[key] = err
                print("error", key, err, flush=True)
                continue
            tok[key] = out
            checks.append(check)
            if (i + 1) % 50 == 0:
                print("%d of %d rebuilt, %.0f s" % (i + 1, len(unique), time.time() - t0), flush=True)
    corr = [c["corr"] for c in checks]
    mx = [c["max_abs"] for c in checks]
    print("Unchanged windows reproduce the stored tokens: corr min %.6f median %.6f, largest difference %.4f"
          % (min(corr), float(np.median(corr)), max(mx)), flush=True)
    result = dict(arm=a.arm, frame=a.frame, seeds=a.seeds, variants=a.variants, errors=errors,
                  check=dict(n=len(checks), corr_min=min(corr), corr_median=float(np.median(corr)), max_abs=max(mx)),
                  splits={})
    for name, test in tests.items():
        test = [r for r in test if r["key"] in tok]
        ms = nets(a.arm, name, a.seeds, dev)
        block = dict(members=len(ms), variants={})
        for v in a.variants:
            rows_v = [dict(r, x=tok[r["key"]][v].astype("f")) for r in test]
            pred = calls(ms, rows_v, dev)
            per = []
            for r, c in zip(test, pred):
                y, d, c = np.asarray(r["y"]), np.asarray(r["depth"], float), np.asarray(c)
                s = probe_stats(c, y, d)
                s.update(signature(c, y))
                if both_blades(y):
                    s["both_called"] = float(both_blades(c))
                s.update(key=r["key"], source=r["source"], fold=r["fold"])
                per.append(s)
            e = dict(all=summarize(per), tune=summarize([x for x in per if x["fold"] <= 1]),
                     report=summarize([x for x in per if x["fold"] >= 2]),
                     by_source={s_: summarize([x for x in per if x["source"] == s_])
                                for s_ in sorted({x["source"] for x in per})})
            block["variants"][v] = e
            t = e["all"]
            print(a.arm, name, v, "probes", t["probes"],
                  *(f"{k} {t[k]['mean']}" for k in ("l_within1", "r_within1", "both_called", "ca1_called_top",
                                                    "upper_called_ca3_other", "found|CA1", "found|upper blade")
                    if k in t), flush=True)
        result["splits"][name] = block
    write(OUT / "bench" / (f"perturb_{a.arm}_{a.label}.json" if a.label else f"perturb_{a.arm}.json"), result)


if __name__ == "__main__":
    main()
