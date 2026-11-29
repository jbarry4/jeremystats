"""The WT events in the new IED class beside ordinary WT DS, the largest WT events left out, and the user's 87 Hom IEDs:
every number from wt_check.py plus shape_extra.py, printed and saved to wt_data/wt_table.json.

  python wt_analyze.py <review folder>
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from shape_extra import extra  # noqa: E402

REV = sys.argv[1]
rows = []
for lab in ("m526", "m1619"):
    meta = json.load(open(os.path.join(HERE, "wt_data", lab + ".json")))
    Z0 = np.load(os.path.join(HERE, "wt_data", lab + ".npz"))
    Z = {k: Z0[k] for k in Z0.files}
    allx = meta["all"]
    amps = np.array([x["amp"] for x in allx])
    for i, p in enumerate(meta["pick"]):
        e = extra(Z["lfp"][i], Z["hf"][i], meta["band"], meta["loud"], meta["bad"])
        enc = Z["enc"][i]
        r = {"grp": {"check": "WT in IED class", "ordinary DS": "WT ordinary DS", "largest left out": "WT largest, not IED"}[p["why"]],
             "id": "%s_%02d" % (lab, i), "lab": lab, "i": i, "t": p["t_peak"], "rc_amp": p["rc_amp"], "rc_hf": p["rc_hf"],
             "rc_hw": p["rc_hw"], "old": p["old"], "new": p["new"], "amp": p["amp"], "x_median": p["x_median"], "hw": p["hw"],
             "spread": p["spread"], "after_wave": p["after_wave"], "isolation": p["isolation"], "n_spikes": p["n_spikes"],
             "rank_amp": int(np.sum(amps > p["amp"]) + 1), "n_lock": len(allx),
             "clip_max": float(Z["clip_max"][i].max()), "clip_contacts": int(np.sum(Z["clip_frac"][i] > 0)),
             "enc_range": float(np.nanmax(enc) - np.nanmin(enc)) if np.isfinite(enc).any() else None,
             "enc_near": float(np.nanmax(enc[250:350]) - np.nanmin(enc[250:350])) if np.isfinite(enc).any() else None,
             "marks": [m["label"] for m in p.get("marks_near", [])],
             "rate_10s": int(np.sum(np.abs(np.array([x["t_peak"] for x in allx]) - p["t_peak"]) <= 10)) - 1}
        r.update(e)
        rows.append(r)
# the user's passed Hom IEDs, same shape numbers
dec = json.load(open(os.path.join(REV, "decisions.json")))
cards = {c["id"]: c for c in json.load(open(os.path.join(REV, "cards.json")))}
for lab in ("m1603", "m306", "m1604"):
    meta = json.load(open(os.path.join(HERE, "data", lab + ".json")))
    Z0 = np.load(os.path.join(HERE, "data", lab + ".npz"))
    L, H = Z0["lfp"], Z0["hf"]
    for k, v in dec.items():
        if k.startswith("_") or v.get("call") != "pass" or not k.startswith(lab + "_"):
            continue
        i = int(k.split("_")[1])
        p = meta["pick"][i]
        e = extra(L[i], H[i], meta["band"], meta["loud"], meta["bad"])
        r = {"grp": "Hom IED (passed)", "id": k, "lab": lab, "i": i, "t": p["t_peak"], "amp": p["amp"], "hw": p["hw"], "spread": p["spread"],
             "after_wave": p["after_wave"], "isolation": p["isolation"], "n_spikes": p["n_spikes"]}
        r.update(e)
        rows.append(r)
json.dump(rows, open(os.path.join(HERE, "wt_data", "wt_table.json"), "w"), indent=0, default=float)
cols = ("amp", "x_median", "hw", "spread", "after_wave", "isolation", "n_spikes", "sink_ms", "sink_contacts", "common_mode",
        "same_sign", "far_ratio", "hf_ratio", "clip_max", "clip_contacts", "enc_near", "rate_10s")
print("%-22s %4s " % ("group", "n") + " ".join("%9s" % c[:9] for c in cols))
for g in ("WT in IED class", "WT largest, not IED", "WT ordinary DS", "Hom IED (passed)"):
    sub = [r for r in rows if r["grp"] == g]
    print("%-22s %4d " % (g, len(sub)) + " ".join("%9.2f" % np.nanmedian([np.nan if r.get(c) is None else r[c] for r in sub]) for c in cols))
print()
print("%-10s %9s %6s %5s %5s %5s %5s " % ("id", "t", "rcamp", "rchf", "rchw", "old", "rank") + " ".join("%9s" % c[:9] for c in cols), "marks")
for r in rows:
    if r["grp"] != "WT in IED class" and r["grp"] != "WT largest, not IED":
        continue
    print("%-10s %9.3f %6.0f %5.1f %5.1f %5s %5d " % (r["id"], r["t"], r["rc_amp"], r["rc_hf"], r["rc_hw"], r["old"], r["rank_amp"]) +
          " ".join("%9.2f" % (np.nan if r.get(c) is None else r[c]) for c in cols), r["marks"], "" if r["grp"] == "WT in IED class" else "(left out)")
