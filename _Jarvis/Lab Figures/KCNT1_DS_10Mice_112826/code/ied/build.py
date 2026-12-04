"""The review page's data: cards.json (every candidate with my call and why) and summary.json (every event per mouse for the
scatters, the counts, and my notes).

My call, first by a rule set against each mouse's own ordinary DS, then by eye (OVERRIDE, from the contact sheets):
  IED      the spike reaches far along the shank (at least 65% of the contacts, and 20 points past the mouse's ordinary DS)
           AND a slow wave follows it, opposite in sign, at least 0.12 of the spike (spike and wave), AND it is at least 6
           robust SD on the measured contact
  unsure   one of the two shape criteria holds, not both
  not IED  neither: a dentate spike, however large

  python build.py <data folder> <review folder>
"""
import json
import os
import sys

import numpy as np

SRC, REV = sys.argv[1], sys.argv[2]
cards = json.load(open(os.path.join(REV, "cards_raw.json")))
OV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "my_overrides.json")
OVERRIDE = json.load(open(OV_PATH)) if os.path.isfile(OV_PATH) else {}
FL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "flags.json")
FLAGS = json.load(open(FL_PATH)) if os.path.isfile(FL_PATH) else {}
for c in cards:
    c.update(FLAGS.get(c["id"], {"clipped": False, "train": False}))
    c["seen_by_eye"] = c["id"] in OVERRIDE and "not seen by eye" not in OVERRIDE[c["id"]][1]
summary = {}
for f in sorted(os.listdir(SRC)):
    if not f.endswith(".json"):
        continue
    m = json.load(open(os.path.join(SRC, f)))
    lab = m["lab"]
    pts = lambda xs: [[round(x["amp"], 1), round(x["hf_db"], 2), round(x["spread"], 3), round(x["after_wave"], 3)] for x in xs
                      if x["amp"] and np.isfinite(x["after_wave"])]
    summary[lab] = {"session": m["name"].split(" 20")[0].replace("KCNT1 " + lab + " ", ""), "duration_s": m["duration_s"],
                    "n_lock": m["n_lock"], "n_scan": m["n_scan"], "n_scan_new": m["n_scan_new"], "loud": m["loud"],
                    "lock": pts([x for x in m["all"] if x["source"] == "lock"]), "scan": pts([x for x in m["all"] if x["source"] == "scan"])}
    ref = [c["spread"] for c in cards if c["lab"] == lab and c["why"] == "reference DS"]
    summary[lab]["ref_spread"] = float(np.median(ref)) if ref else 0.45
for c in cards:
    rs = summary[c["lab"]]["ref_spread"]
    need = max(0.65, rs + 0.2)
    far, wave, big = c["spread"] >= need, c["after_wave"] >= 0.12, c["amp_sd"] >= 6
    reach = "reaches %d%% of the shank (this mouse's ordinary DS: %d%%)" % (round(100 * c["spread"]), round(100 * rs))
    aw = "after-wave %.2f of the spike" % c["after_wave"]
    if far and wave and c["amp_sd"] >= 15:
        call, why = "IED", "Spike and wave: %s, %s." % (reach, aw)
    elif far and wave and big:
        call, why = "unsure", "Both IED signs but small (%.0f SD; every IED I saw by eye was 20 SD or more): %s, %s." % (c["amp_sd"], reach, aw)
    elif far or wave:
        call, why = "unsure", "Only one IED sign: %s; %s%s." % (reach, aw, "" if big else "; under 6 SD")
    else:
        call, why = "not IED", "Dentate spike shape: %s, no slow after-wave (%s)." % (reach, aw.split(" of")[0].replace("after-wave", "after-wave"))
    if c["id"] in OVERRIDE:
        o = OVERRIDE[c["id"]]
        call, why = o[0], o[1] + (" (by eye; the rule said %s)." % call if c["seen_by_eye"] else ".")
    elif not c["seen_by_eye"]:
        why += " (by the rule only; not seen by eye)"
    c["my_call"], c["my_reason"] = call, why
json.dump(cards, open(os.path.join(REV, "cards.json"), "w"), indent=0, default=float)
notes = os.path.join(os.path.dirname(os.path.abspath(__file__)), "my_notes.json")
summary["_notes"] = json.load(open(notes, encoding="utf-8")) if os.path.isfile(notes) else []
summary["_source_note"] = ("Lock events: every event of the Lock set (Incisor and Doppler, merged in Confluence). Scan-only peaks: an "
                           "independent scan of the whole recording (10-150 Hz above 6 robust SD on the DS band's loudest contact), "
                           "more than 50 ms from any Lock event: events neither detector found.")
json.dump(summary, open(os.path.join(REV, "summary.json"), "w"), default=float)
import collections  # noqa: E402
print({lab: dict(collections.Counter(c["my_call"] for c in cards if c["lab"] == lab)) for lab in summary if not lab.startswith("_")})
