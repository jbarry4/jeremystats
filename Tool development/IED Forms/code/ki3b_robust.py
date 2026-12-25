"""WHAT SETS UP AN IED (12-18), step 3b: the state measures in subsets -> IED Forms/data/ki_robust.csv
How many of the five IED+ mice show each measure higher before discharges than before matched DS2s (same mouse,
closest two sinks), in: all events, isolated events (nothing in the 2.5 s before), IED only, BT only, and events whose
current is below the mouse's median DS2."""
import os
import warnings

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
I = E[E.grp == "ied"].copy()
I["iso"] = 10 ** I.since_any > 2.5
med = I[I.dis == 0].groupby("lab").input.median()
KEYS = {"S1 interneurons": "S1", "S2 bursts": "S2", "S3 fast 100 ms": "S3", "S4 firing": "S4", "state index": "state"}


def count(sub):
    up = {k: 0 for k in KEYS}
    n = 0
    for lab in IEDP:
        q = sub[sub.lab == lab]
        A, B = q[q.dis == 1], q[q.dis == 0]
        if len(A) < 3 or len(B) < 3:
            continue
        r, c = linear_sum_assignment(((A[["up_in", "lo_in"]].to_numpy()[:, None] -
                                       B[["up_in", "lo_in"]].to_numpy()[None]) ** 2).sum(-1))
        n += 1
        for k, col in KEYS.items():
            d = A[col].to_numpy()[r] - B[col].to_numpy()[c]
            up[k] += int(np.nanmean(d) > 0)
    return {k: "%d/%d" % (v, n) for k, v in up.items()}


rows = []
for nm, sub in (("all events", I), ("isolated (nothing 2.5 s before)", I[I.iso]),
                ("IED only (vs DS2)", I[I.kind != "BT"]), ("BT only (vs DS2)", I[I.kind != "IED"]),
                ("current below the DS2 median", I[I.input < I.lab.map(med)])):
    rows.append({"subset": nm, **count(sub)})
R = pd.DataFrame(rows)
R.to_csv(os.path.join(DATA, "ki_robust.csv"), index=False)
print(R.to_string(index=False))
