"""PIPE 3. Numbers for the deck: %LOCALAPPDATA%/Jarvis/deckbuild/facts.json (from pipe1_run.py and pipe2_figures.py)."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
PJ = json.load(open(os.path.join(D, "pipe.json")))
DJ = json.load(open(os.path.join(D, "drift1.json")))
SE = json.load(open(os.path.join(D, "pipe_seps.json")))
E4 = json.load(open(os.path.join(D, "pipe_ev4_ks_m26+m61_s30.json")))
TR = json.load(open(os.path.join(D, "trim_m22.json")))
LABS = ["m26", "m61", "m60", "m21", "m59", "m22", "m2", "m6"]
mice = {}
for lab in LABS:
    o = PJ["mice"][lab]
    mice[lab] = dict(drift=round(DJ[lab]["max_abs_um"], 1), src=DJ[lab]["src"],
                     sep=[None if s is None else round(s, 2) for s in SE[lab]], ica=o["ica"], both=o["both"],
                     ds3=o["ds3"], dsx=o["dsx"], dsx_ds1=o["dsx_ds1"], dsx_ds2=o["dsx_ds2"],
                     dsx_sinks=o["dsx_by_sinks"], dsx_cells=o["dsx_by_cells"], final=o["final"],
                     final_ds1=o["final_ds1"], kept=E4[lab]["kept"], n=sum(o["both"]))
# the unsorted mice's drift bound: each DS2's CSD at the peak slid (+-80 um) to best match the DS2s' mean, median per
# fifth of the session; the range of those five medians (raw CSD, before any correction)
import sys  # noqa: E402
import numpy as np  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402
from drift1_estimate import SHIFTS  # noqa: E402
E4N = np.load(os.path.join(D, "pipe_ev4_ks_m26+m61_s30.npz"))
ds2_shift = {}
for lab in LABS:
    if DJ[lab]["src"] == "Kilosort":
        continue
    r = C.R[lab]
    X = C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows))
    m = np.asarray(E4N["tB|" + lab]) == 2
    ref, rows = X[m].mean(0), np.arange(64)
    sh = np.array([SHIFTS[np.argmax([np.corrcoef(np.interp(rows + s / C.PITCH, rows, X[e]), ref)[0, 1] for s in SHIFTS])]
                   for e in np.where(m)[0]])
    sh = sh[np.argsort(np.asarray(r.times_s)[m])]
    med = [float(np.median(x)) for x in np.array_split(sh, 5)]
    ds2_shift[lab] = dict(fifths=med, range=max(med) - min(med))
out = dict(labs=LABS, mice=mice, ds2_shift=ds2_shift,
           ds2_shift_max=round(max(v["range"] for v in ds2_shift.values()), 1), floor={k: round(v, 2) for k, v in PJ["floor"].items()},
           cells={k: round(v, 1) for k, v in PJ["cells"].items()},
           trim={k: dict(start=round(v["start_sep"], 2), dropped=v["dropped"], ds1=v["ds1_kept"]) for k, v in TR.items()})
p = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "deckbuild", "facts.json")
json.dump(out, open(p, "w"), indent=1)
print(json.dumps(out, indent=1))
