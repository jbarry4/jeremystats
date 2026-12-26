"""MUA 3. Does the DS1 silence hold beyond m26? The unit signature tested on every control, by type.

  python mua3_test.py      -> data/mua3.json, prints the table

Per recording, residual recruitment (mua2; and Kilosort's from ks6 where there is a sort) in z units of the recording's
own DS2s (median / MAD), compared DS1 against DS2 for: the old types (battery classifier) and ICA's types (sig8, raw).
Mann-Whitney, raw P (exploratory); AUC = P(a DS1 fires less than a DS2, beyond its size).
Also, event by event: the events ICA moved (old type != ICA type), with their z on both unit measures.
"""
import json
import os
import sys

import numpy as np
from scipy.stats import mannwhitneyu

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = np.load(os.path.join(ROOT, "data", "sig8.npz"))
MU = np.load(os.path.join(ROOT, "data", "mua2.npz"))
K6 = np.load(os.path.join(ROOT, "data", "ks6.npz"))
ALL = ("m26", "m61", "m60", "m59", "m22", "m2", "m21")


def zs(res, ref):
    med = np.median(res[ref]); sd = 1.4826 * np.median(np.abs(res[ref] - med))
    return (res - med) / sd


def test(z, t):
    a, b = z[t == 1], z[t == 2]
    if a.size < 2:
        return dict(n1=int(a.size), z1=[float(v) for v in a])
    u = mannwhitneyu(a, b, alternative="two-sided")
    return dict(n1=int(a.size), n2=int(b.size), med1=float(np.median(a)), med2=float(np.median(b)),
                auc=float(1 - u.statistic / (a.size * b.size)), p=float(u.pvalue),
                silent=float((a < -1.0).mean()), silent2=float((b < -1.0).mean()))


out = {}
for lab in ALL:
    r = C.R[lab]
    t_old = np.asarray(C.old_types(r), int)
    t_ica = np.asarray(Z["types|raw|%s" % lab], int)
    o = {}
    srcs = [("MUA", MU["res|" + lab])]
    if "res|" + lab in K6.files:
        srcs.append(("Kilosort", K6["res|" + lab]))
    for nm, res in srcs:
        for tn, t in (("old", t_old), ("ICA", t_ica)):
            z = zs(res, t == 2)
            o["%s|%s" % (nm, tn)] = test(z, t)
        z = zs(res, t_ica == 2)
        moved = np.where(t_old != t_ica)[0]
        o["%s|moved" % nm] = [dict(e=int(e), old=int(t_old[e]), ica=int(t_ica[e]), z=round(float(z[e]), 2)) for e in moved]
    out[lab] = o
    print("==", lab, "old DS1/DS2/DS3", [int((t_old == q).sum()) for q in (1, 2, 3)],
          "ICA", [int((t_ica == q).sum()) for q in (1, 2, 3)])
    for k, v in o.items():
        if k.endswith("moved"):
            mv = [m for m in v if m["ica"] == 1 or m["old"] == 1]
            print("   %-13s to/from DS1: %s" % (k, " ".join("e%d %d>%d z%+.1f" % (m["e"], m["old"], m["ica"], m["z"]) for m in mv)))
        elif "auc" in v:
            print("   %-13s DS1 n=%d median z %+.2f vs DS2 %+.2f  AUC %.2f  P %.1e  silent (z<-1) DS1 %.0f%% DS2 %.0f%%" % (
                k, v["n1"], v["med1"], v["med2"], v["auc"], v["p"], 100 * v["silent"], 100 * v["silent2"]))
        else:
            print("   %-13s DS1 n=%d z %s" % (k, v["n1"], v.get("z1")))
json.dump(out, open(os.path.join(ROOT, "data", "mua3.json"), "w"), indent=1)
