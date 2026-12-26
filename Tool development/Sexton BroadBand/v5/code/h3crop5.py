"""Lab-length windows. How does an arm read a public probe cut to the span of a 64-contact, 20 um silicon probe
(1,260 um) placed the way such probes are placed for dentate work: the middle of the upper molecular layer some
hundreds of um below the top contact?

    job5.sh h3crop5.py --arms pns pcr5 pcr9 --splits ibl allen f0 f1 --seeds 0 1 2 --offsets 440 540 640 740 840

Why (2026-12-24, /loop): every training and benchmark window was cut 500 um above and below its labeled
hippocampus, and edge5.py showed that the networks partly place layers from where the window edges sit. A
silicon probe of 1.26 mm placed for the dentate has far less tissue above the hippocampus than that. This asks,
on public probes only, what happens to the calls when the window is that short.

For each test probe whose labels hold the upper molecular layer (class 7, at least 2 contacts): a window of
`--span` um whose top contact lies `offset` um above the middle of the labeled upper molecular layer. A crop that
does not fit inside the stored window (20 um tolerance) is skipped and counted. The arm's saved networks read the
cut window (features of the kept contacts unchanged; depth restarts at zero, as in edge5.py), decode with the v5
decoder (order mode, gain 0) and are scored against the labels of the kept contacts:
  layers within one contact, within 40 um; the same contacts called from the full window (the cue's worth);
  regions within one contact and region found (coarse5.py); the share of labeled CA1 contacts called white
  matter, alveus or cortex, and of labeled upper-blade contacts called CA3/CA2 or other (the two failure patterns
  of the lab check of 2026-12-24).
Inference only: no training, no tuning, public probes only. Writes <SEXTON5_ROOT>/bench/h3crop_<label>.json.
"""
import argparse

import numpy as np
import torch

import v5path  # noqa: F401
from v5path import OUT
from cohort import load, split
from score import hit
from io4 import write
from bench5 import within_um
from relabel5 import FRAMES, frame
from coarse5 import probe_stats, regions
from edge5 import cut, nets, calls

CA1 = (3, 4, 5, 6)
TOP = (0, 1, 2)          # cortex, white matter, alveus
UPPER_WRONG = (11, 12, 13, 14, 15)


def place(r, offset, span, tol=20.):
    """(top cut, bottom cut) in um for a window whose top lies `offset` um above the middle of the labeled upper
    molecular layer, or None when the probe has no such layer or the window does not fit."""
    y = np.asarray(r["y"])
    d = np.asarray(r["depth"], float)
    up = np.flatnonzero(y == 7)
    if len(up) < 2:
        return None
    top = d[up].mean() - offset
    bottom = top + span
    if top < d[0] - tol or bottom > d[-1] + tol:
        return None
    return max(0., top - d[0]), max(0., d[-1] - bottom)


def signature(pred, y):
    """Shares of labeled CA1 contacts called cortex/white matter/alveus, and of labeled upper-blade contacts
    (region code 3) called CA3/CA2 or other."""
    out = {}
    ca1 = np.isin(y, CA1)
    if ca1.sum():
        out["ca1_called_top"] = float(np.isin(pred[ca1], TOP).mean())
    ry = regions(y)
    upper = ry == 3
    if upper.sum():
        out["upper_called_ca3_other"] = float(np.isin(pred[upper], UPPER_WRONG).mean())
    return out


def summarize(group):
    if not group:
        return None
    keys = sorted({k for g in group for k in g if k not in ("key", "source", "mouse", "fold")})
    out = dict(probes=len(group))
    for k in keys:
        v = [g[k] for g in group if k in g and g[k] is not None]
        if not v:
            continue
        if k.startswith("centre_um|"):
            out[k] = dict(n=len(v), median=round(float(np.median(v)), 1))
        else:
            out[k] = dict(n=len(v), mean=round(100 * float(np.mean(v)), 2))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", required=True)
    ap.add_argument("--splits", nargs="+", default=["ibl", "allen", "f0", "f1"])
    ap.add_argument("--seeds", nargs="*", type=int, default=[0, 1, 2])
    ap.add_argument("--offsets", nargs="+", type=float, default=[440., 540., 640., 740., 840.])
    ap.add_argument("--span", type=float, default=1260.)
    ap.add_argument("--frame", choices=FRAMES, default="physio")
    ap.add_argument("--label", default="")
    a = ap.parse_args()
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    rows = frame(load(), a.frame)
    for arm in a.arms:
        result = dict(arm=arm, frame=a.frame, seeds=a.seeds, span=a.span, offsets=a.offsets, splits={})
        for name in a.splits:
            _, _, test = split(rows, name)
            ms = nets(arm, name, a.seeds, dev)
            if not ms:
                print(arm, name, "no members", flush=True)
                continue
            base = calls(ms, test, dev)
            full_stats = []
            for i, r in enumerate(test):
                y, d = np.asarray(r["y"]), np.asarray(r["depth"], float)
                s = probe_stats(np.asarray(base[i]), y, d)
                s.update(signature(np.asarray(base[i]), y), key=r["key"], source=r["source"], fold=r["fold"])
                full_stats.append(s)
            block = dict(members=len(ms), full=_halves(full_stats), crops={})
            for off in a.offsets:
                where = [place(r, off, a.span) for r in test]
                ok = [i for i, w in enumerate(where) if w is not None]
                pieces = [cut(test[i], top=where[i][0], bottom=where[i][1]) for i in ok]
                new = calls(ms, [q for q, _ in pieces], dev)
                per = []
                for j, i in enumerate(ok):
                    q, keep = pieces[j]
                    y, d = np.asarray(q["y"]), np.asarray(q["depth"], float)
                    if not (y >= 0).any():
                        continue
                    pred = np.asarray(new[j])
                    full = np.asarray(base[i])[keep]
                    s = probe_stats(pred, y, d)
                    s.update(signature(pred, y))
                    lab = y >= 0
                    s["full_l_within1"] = float(hit(full, y, 1)[lab].mean())
                    s["full_r_within1"] = float(hit(regions(full), regions(y), 1)[lab].mean())
                    s["l_within40"] = within_um(pred, y, d)
                    s["calls_unchanged"] = float((pred == full).mean())
                    s["contacts"] = float(len(d))
                    s.update(key=test[i]["key"], source=test[i]["source"], fold=test[i]["fold"])
                    per.append(s)
                e = _halves(per)
                e["skipped"] = len(test) - len(per)
                block["crops"][str(int(off))] = e
                t = e["all"]
                print(arm, name, "offset", int(off), "probes", t["probes"] if t else 0, "skipped", e["skipped"],
                      *(f"{k} {t[k]['mean']}" for k in ("l_within1", "full_l_within1", "r_within1", "full_r_within1",
                                                        "ca1_called_top", "upper_called_ca3_other", "calls_unchanged")
                        if t and k in t), flush=True)
            result["splits"][name] = block
        write(OUT / "bench" / (f"h3crop_{arm}_{a.label}.json" if a.label else f"h3crop_{arm}.json"), result)


def _halves(per):
    return dict(all=summarize(per), tune=summarize([x for x in per if x["fold"] <= 1]),
                report=summarize([x for x in per if x["fold"] >= 2]),
                by_source={s: summarize([x for x in per if x["source"] == s]) for s in sorted({x["source"] for x in per})})


if __name__ == "__main__":
    main()
