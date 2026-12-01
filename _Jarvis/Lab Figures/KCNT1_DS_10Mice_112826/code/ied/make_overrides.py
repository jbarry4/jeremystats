"""My calls by eye (from the contact sheets of 2026-11-28), written to my_overrides.json for build.py, plus each candidate's
clipping and train flags (flags.json).

  python make_overrides.py <data folder>
"""
import json
import os
import sys

import numpy as np

SRC = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
IED_SW = "Spike and wave: the sink sweeps down the shank within about 10 ms, layered stripes and a slow wave follow"
DS = "Dentate spike shape: the blades' sinks with the hilar source between them, local to the dentate, no slow wave"
SMALL = "No clear spike: a small, noisy deflection"
TRAIN = ("Inside a train of large rhythmic discharges lasting seconds, often clipped at the amplifier's limit: looks like "
         "seizure activity or artifact, not a single interictal spike; the shape cannot be judged where it is clipped")
ov = {}
# what I looked at: the top 84 of m1604, the top 20 and the 20 largest rule-flagged of m1603 and m306, the top 40 and 60-79 of m310
seen = {"m1604": list(range(0, 84)),
        "m1603": list(range(0, 20)) + [41, 35, 27, 36, 28, 52, 56, 70, 33, 30, 87, 64, 84, 53, 37, 38, 26, 48, 23, 68],
        "m306": list(range(0, 20)) + [35, 57, 28, 61, 58, 52, 75, 21, 40, 26, 34, 59, 32, 74, 73, 69, 36, 37, 67, 65],
        "m310": list(range(0, 40)) + list(range(60, 80))}
eye = {
    "m1604": {"IED": [0, 2, 3, 4, 6, 7, 16, 38],
              "unsure": {1: "A giant sharp spike reaching far along the shank, but its CSD stays mostly dentate-shaped",
                         12: "The sink tilts down the shank, but no slow wave follows",
                         27: "Root Canal's IED class: oscillating dentate sinks with a tilted lower part; no slow wave",
                         31: "A long slow wave follows, but the spike itself is small and dentate-shaped",
                         34: "A giant spike whose sink runs down the shank, but no slow wave follows",
                         54: "A slow wave follows a dentate-shaped spike",
                         76: "The sink tilts down the shank and a late deep source follows; no clear slow wave"},
              "small": [5, 40, 52, 66, 69]},
    "m1603": {"IED": [], "unsure": {}, "small": [0, 11, 26, 48]},
    "m306": {"IED": [], "unsure": {}, "small": [10, 13]},
    "m310": {"IED": [], "unsure": {
        63: "Rhythmic stripes down the whole shank at once, at regular intervals: a discharge train, possibly electrical artifact",
        77: "Rhythmic stripes down the whole shank at once: a discharge train, possibly electrical artifact",
        69: "A small spike with a deep slow wave after it (spike and wave), but local to contacts 25 to 40 and under 1,000 uV",
        72: "A small spike with a deep slow wave after it (spike and wave), but local to contacts 25 to 40 and under 1,000 uV",
        79: "A small spike with a slow wave after it, local to contacts 25 to 40 and under 1,000 uV"},
             "small": [1, 6, 7, 10, 12, 13, 15, 16, 22, 23, 24, 26, 28, 34, 38, 39, 60, 64, 67, 70, 74]},
}
flags = {}
for lab in eye:
    m = json.load(open(os.path.join(SRC, lab + ".json")))
    Z = np.load(os.path.join(SRC, lab + ".npz"))
    ctx = Z["ctx"].astype(np.float64)
    L = Z["lfp"].astype(np.float32)
    for i in range(len(m["pick"])):
        cid = "%s_%03d" % (lab, i)
        # clipped: 10 ms flat at the extreme on 3 or more contacts; train: the 3 s around it spends a fifth of its time past 1,500 uV
        n_clip = 0
        for c in range(64):
            y = L[i, c]
            if not np.any(y):
                continue
            rng = y.max() - y.min() + 1e-9
            for ext in (y.max(), y.min()):
                e = np.diff(np.r_[0, (np.abs(y - ext) <= 0.005 * rng).astype(int), 0])
                runs = np.flatnonzero(e == -1) - np.flatnonzero(e == 1)
                if len(runs) and runs.max() >= 20:
                    n_clip += 1
                    break
        train = bool(np.mean(np.abs(ctx[i] - np.median(ctx[i])) > 1500.0) > 0.2)
        flags[cid] = {"clipped": n_clip >= 3, "train": train}
        if i in seen[lab]:
            e = eye[lab]
            if i in e["IED"]:
                ov[cid] = ["IED", IED_SW]
            elif i in e["unsure"]:
                ov[cid] = ["unsure", e["unsure"][i]]
            elif lab == "m310" and i not in e["small"]:
                ov[cid] = ["unsure", TRAIN]
            elif i in e["small"]:
                ov[cid] = ["not IED", SMALL]
            else:
                ov[cid] = ["not IED", DS]
        elif train:
            ov[cid] = ["unsure", TRAIN + " (flagged by the train test; not seen by eye)"]
json.dump(ov, open(os.path.join(HERE, "my_overrides.json"), "w"), indent=0)
json.dump(flags, open(os.path.join(HERE, "flags.json"), "w"))
print(len(ov), "calls by eye;", sum(f["train"] for f in flags.values()), "in trains;", sum(f["clipped"] for f in flags.values()), "clipped",
      {lab: sum(flags[k]["train"] for k in flags if k.startswith(lab + "_")) for lab in eye})
