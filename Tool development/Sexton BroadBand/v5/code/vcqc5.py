"""Visual Coding raw before and after the channel-order fix: does the theta peak meet the labelled fissure?

Local diagnostic, nothing trained. For every admitted Visual Coding raw probe, the depth of the largest
5-11 Hz power (qc5.theta_peak, the network's own input column) is compared with the fissure of the
published labels (frames5 refs), once with the v4 tokens (old order) and once with the re-read tokens
(vcfix5.py). Theta power is largest near the fissure, so a right channel order should bring the two
closer together and tighten the spread. Prints the median signed gap (peak minus label, + = the label
should move deeper), the median absolute gap and the share within 100 and 150 um; writes
results/vcraw_qc.json.
"""
import json

import numpy as np

from qc5 import RES, theta_peak

OLD = RES + r"\powers_ibl_allen_vbn_allen_vc_raw_openscope_dandi_shield_001051.json"
NEW = RES + r"\powers_allen_vc_raw_vcfix.json"


def gaps(powers, frames):
    out = {}
    for unit, rec in powers.items():
        if rec["source"] != "allen_vc_raw" or unit not in frames:
            continue
        fis = frames[unit]["refs"].get("fissure")
        peak = theta_peak(rec)
        if fis is None or peak is None:
            continue
        out[unit] = dict(gap=peak - fis, mouse=rec["mouse"], fold=rec["fold"])
    return out


def summary(g):
    v = np.array([x["gap"] for x in g.values()], float)
    return dict(probes=int(len(v)), median_signed_um=float(np.median(v)), median_abs_um=float(np.median(np.abs(v))),
                mad_um=float(np.median(np.abs(v - np.median(v)))),
                within100=round(float(np.mean(np.abs(v) <= 100)), 3), within150=round(float(np.mean(np.abs(v) <= 150)), 3),
                within150_after_minus150=round(float(np.mean(np.abs(v + 150) <= 150)), 3))


def main():
    frames = {x["unit"]: x for x in json.load(open(RES + r"\frames\frames5.json"))["probes"]}
    old = gaps(json.load(open(OLD)), frames)
    new = gaps(json.load(open(NEW)), frames)
    both = sorted(set(old) & set(new))
    res = {"old order": summary({u: old[u] for u in both}), "right order": summary({u: new[u] for u in both})}
    for half, keep in (("tune folds 0-1", lambda f: f < 2), ("report folds 2-4", lambda f: f >= 2)):
        res["right order, " + half] = summary({u: new[u] for u in both if keep(new[u]["fold"])})
        res["old order, " + half] = summary({u: old[u] for u in both if keep(old[u]["fold"])})
    res["per probe"] = {u: dict(old=old[u]["gap"], new=new[u]["gap"]) for u in both}
    for k, v in res.items():
        if k != "per probe":
            print(k, v)
    with open(RES + r"\vcraw_qc.json", "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
