"""Sextant's placement for m6 (12-14: the user put m6 back among the controls for the final DS pipeline).

  python sext_m6.py      -> data/sextant/s9eb56573e0b4.json

The same steps as the app's tools/sextant/run.py one() for a control (evidence, detectors, both methods, one size
factor), but the placement is written here, not into Seahorse's folder: Seahorse's cohort, index and normal range are
left as they are. sigcommon.layers_of reads this file when Seahorse has no placement for a recording.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
APP = r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\app"
LOGS = os.path.join(APP, "GUI_logs")
CACHE = os.path.join(LOGS, ".cache", "sextant")
OUT = os.path.join(ROOT, "data", "sextant")
GID = "s9eb56573e0b4"

coh = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "sextant_m6_cohort.json")
os.makedirs(os.path.dirname(coh), exist_ok=True)
json.dump({"recordings": [{"mouse": "m6", "group": "CTL", "gid": GID}]}, open(coh, "w"))
os.environ["SEXTANT_COHORT"] = coh
os.chdir(APP)
sys.path.insert(0, APP)
import numpy as np  # noqa: E402
from backend import stratasteps as st  # noqa: E402
from backend.sextant import atlas as A  # noqa: E402
from backend.sextant import cohort, detectors, evidence, report, solve  # noqa: E402


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


st.configure(LOGS)
rec = cohort.recordings(LOGS, only={"m6"})[0]
log("m6", rec["path"], rec["hemisphere"], "bad", rec["bad"], "channels", len(rec["channels"]))
t0 = time.time()
p = os.path.join(CACHE, GID, "evidence.npz")
if not os.path.exists(p):
    ev = evidence.gather(LOGS, rec, log=log)
    ev["mouse"] = rec["mouse"]
    evidence.save(p, ev)
ev = evidence.load(p)
lms, notes = detectors.detect(ev)
bad = np.asarray(ev["is_bad"], bool) | detectors.noisy(ev)
atl = A.load()
out = solve.place(atl, ev, lms, bad, log=lambda *a: log("m6", *a), stretch=False)
rep = report.build(atl, rec, ev, lms, notes, out, bad)
os.makedirs(OUT, exist_ok=True)
tmp = os.path.join(OUT, GID + ".json.tmp")
with open(tmp, "w", encoding="utf-8") as f:
    json.dump(rep, f, separators=(",", ":"), default=float)
os.replace(tmp, os.path.join(OUT, GID + ".json"))
a = rep["answer"]
log("m6 placed: entry AP %.2f ML %.2f, size %.2f, %.0f s" % (a["entry"]["ap"], a["entry"]["ml"], a["scale"], time.time() - t0))
L = a["layers"]
runs, s = [], 0
for i in range(1, len(L) + 1):
    if i == len(L) or L[i] != L[s]:
        runs.append("%s %d-%d" % (L[s], s + 1, i)); s = i
log("layers:", " | ".join(runs))
