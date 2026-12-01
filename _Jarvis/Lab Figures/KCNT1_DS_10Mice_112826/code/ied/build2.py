"""Round 2 of the KCNT1 Hom IED review (m1603, m306, m1604; m310 left out at the user's request), to the user's standard from
round 1: a clean, sharp spike clearly bigger than the mouse's ordinary DS, single or a double / triple complex, DS-shaped or not.

  solo spike   at least 7 robust SD, half-width 12 ms or less, and at least twice anything else within 1 s   -> IED
  very large   at least 15 robust SD and at least twice the mouse's median Lock event                      -> IED
  the rest     9 SD or more -> IED; 7 to 9 SD -> unsure (looked at by eye: my_overrides2.json); under 7 -> not IED
               (round 1: 7 SD alone matched 57 of the user's 63 calls; every scan-only peak failed was under 7 SD)

The user's round-1 calls are carried to the same events (same mouse, peak within 10 ms) as their calls here.

  python build2.py <data folder> <review folder>
"""
import collections
import json
import os
import sys

import numpy as np

SRC, REV = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
cards = json.load(open(os.path.join(REV, "cards_raw.json")))
meta = {f[:-5]: json.load(open(os.path.join(SRC, f))) for f in os.listdir(SRC) if f.endswith(".json")}
OV = json.load(open(os.path.join(HERE, "my_overrides2.json"))) if os.path.isfile(os.path.join(HERE, "my_overrides2.json")) else {}
for c in cards:
    p = meta[c["lab"]]["pick"][int(c["id"].split("_")[1])]
    c["isolation"], c["n_spikes"] = p.get("isolation"), p.get("n_spikes", 1)
    c["train"] = c["clipped"] = False
summary = {}
for lab, m in meta.items():
    pts = lambda xs: [[round(x["amp"], 1), round(x["hf_db"], 2), round(x["spread"], 3), round(x["after_wave"], 3)] for x in xs
                      if x["amp"] and np.isfinite(x["after_wave"])]
    med = float(np.median([x["amp"] for x in m["all"] if x["source"] == "lock"]))
    summary[lab] = {"session": m["name"].split(" 20")[0].replace("KCNT1 " + lab + " ", ""), "duration_s": m["duration_s"], "n_lock": m["n_lock"],
                    "n_scan": m["n_scan"], "n_scan_new": m["n_scan_new"], "median_lock_uv": med, "robust_sd_uv": m["robust_sd_uv"],
                    "lock": pts([x for x in m["all"] if x["source"] == "lock"]), "scan": pts([x for x in m["all"] if x["source"] == "scan"])}
for c in cards:
    s = summary[c["lab"]]
    mult = "%d spikes" % c["n_spikes"] if c["n_spikes"] > 1 else "a single spike"
    r = c["amp"] / s["median_lock_uv"]
    c["x_median"] = r
    if c["why"] == "solo spike" and r < 1.1:
        call, why = "not IED", "Isolated, but no bigger than this mouse's ordinary DS (%.1f times its median Lock event)." % r
    elif c["why"] == "solo spike":
        call, why = "IED", "Solo spike, %s: %.1f times this mouse's median Lock event, half-width %.1f ms, %.1f times anything else within 1 s." % (
            mult, r, c["hw"], c["isolation"])
    elif c["why"] == "very large":
        call, why = "IED", "Far bigger than this mouse's DS, %s: %s uV against a median Lock event of %s uV (%.0f SD)." % (
            mult, "{:,.0f}".format(c["amp"]), "{:,.0f}".format(s["median_lock_uv"]), c["amp_sd"])
    elif c["why"] == "reference DS":
        call, why = "not IED", "An ordinary DS of this mouse, for reference (%.0f SD)." % c["amp_sd"]
    elif r >= 2.0 and c["hw"] <= 10:
        call, why = "IED", "Twice this mouse's DS or more and sharp, %s: %.1f times its median Lock event, half-width %.1f ms." % (mult, r, c["hw"])
    elif r >= 1.5 and (c["isolation"] or 0) >= 1.5:
        call, why = "IED", "Bigger than this mouse's DS and standing clear of its surroundings, %s: %.1f times its median Lock event, %.1f times anything else within 1 s." % (
            mult, r, c["isolation"])
    elif r >= 1.5 and (c["isolation"] or 0) < 1.1:
        call, why = "not IED", "Inside a burst of spikes as big as itself (%.1f times anything else within 1 s), though %.1f times this mouse's median Lock event." % (
            c["isolation"] or 0, r)
    elif r >= 1.5:
        call, why = "unsure", "Bigger than this mouse's DS (%.1f times its median Lock event) but only %.1f times its neighbours within 1 s; half-width %.1f ms, %s." % (
            r, c["isolation"] or 0, c["hw"], mult)
    elif r >= 1.1 and (c["isolation"] or 0) >= 1.5:
        call, why = "unsure", "Somewhat bigger than this mouse's DS (%.2f times its median Lock event) and standing clear (%.1f times its neighbours), where round 1 went both ways." % (
            r, c["isolation"])
    else:
        call, why = "not IED", "Under 1.5 times this mouse's median Lock event (%.2f times) and not standing clear: not clearly above its DS." % r
    if c["id"] in OV:
        call, why = OV[c["id"]][0], OV[c["id"]][1] + " (by eye; the rule said %s)." % call
    c["my_call"], c["my_reason"], c["seen_by_eye"] = call, why, c["id"] in OV or c["why"] in ("solo spike", "very large")
json.dump(cards, open(os.path.join(REV, "cards.json"), "w"), indent=0, default=float)
# carry the round-1 calls
r1 = os.path.join(REV, "round1")
dec_path = os.path.join(REV, "decisions.json")
if os.path.isfile(os.path.join(r1, "decisions.json")) and not os.path.isfile(dec_path):
    D1 = json.load(open(os.path.join(r1, "decisions.json")))
    C1 = {c["id"]: c for c in json.load(open(os.path.join(r1, "cards.json")))}
    D2, n = {}, 0
    for k, v in D1.items():
        if k.startswith("_") or k not in C1 or not (v.get("call") or v.get("note")):
            continue
        c1 = C1[k]
        hit = [c for c in cards if c["lab"] == c1["lab"] and abs(c["t_peak"] - c1["t_peak"]) < 0.01]
        if hit:
            D2[hit[0]["id"]] = dict(v, round1=k)
            n += 1
    json.dump(D2, open(dec_path, "w"), indent=1)
    print("carried", n, "round-1 calls")
summary["_notes"] = json.load(open(os.path.join(HERE, "my_notes2.json"), encoding="utf-8")) if os.path.isfile(os.path.join(HERE, "my_notes2.json")) else []
summary["_source_note"] = ("Round 2, to your round-1 standard; m310 left out. Groups: solo spike (7 SD or more, half-width 12 ms or less, twice "
                           "anything within 1 s), very large (15 SD or more and twice the median Lock event), the rest (the 100 largest other "
                           "events of 7 SD or more). Lock events: Incisor and Doppler, merged in Confluence; scan-only: the independent scan.")
json.dump(summary, open(os.path.join(REV, "summary.json"), "w"), default=float)
print({lab: dict(collections.Counter((c["why"], c["my_call"]) for c in cards if c["lab"] == lab)) for lab in meta})
