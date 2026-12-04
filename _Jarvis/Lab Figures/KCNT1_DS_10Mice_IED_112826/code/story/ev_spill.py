"""Event by event: how far each DS's sink reaches beyond the main sink, toward the outer molecular layer. Run on the VACC
(reads the battery's ds_v6 / ds_v8 datasets); writes one small file.

For every event of every recording, its CSD at the DS peak (+-3 ms mean, the battery's csd_peak) is put on the folded blade
axis v of that recording (0 at the blade's cell-layer source, 1 at its main sink, above 1 toward the outer molecular layer;
the recording's own landmarks from the mean of all its events, as the battery uses them), each blade on its own and both
averaged. Kept per event: the profile on a v grid, and the type under the recording's winner (DS1 / DS2 / DS3 or 0).

  KBAT=<battery> python ev_spill.py <out.npz> [v6 v8]
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.environ.get("KBAT", "/gpfs2/scratch/sakhava1/kcnt1_n10/iedv/battery"))
import dsdata  # noqa: E402

out = sys.argv[1]
sets = sys.argv[2:] or ["v6", "v8"]
V = np.linspace(-0.6, 2.4, 61)
res = {"v": V}
for es in sets:
    for r in dsdata.load(es):
        if r.landmarks is None or r.n < 5:
            continue
        k = r.landmarks
        X = np.asarray(r.csd_peak, float)                       # events x 64 (bad rows not filled per event)
        X[:, r.bad_rows] = np.nan
        rows = np.arange(X.shape[1])
        refU, refL = -float(r.mean_csd_peak[k["rowU"]]), -float(r.mean_csd_peak[k["rowL"]])
        prof = {}
        for blade, src, snk, ref in (("upper", k["GU"], k["U"], refU), ("lower", k["GL"], k["L"], refL)):
            v = (rows - src) / (snk - src)
            o = np.argsort(v)
            P = np.full((X.shape[0], V.size), np.nan, np.float32)
            for i in range(X.shape[0]):
                y = X[i, o]
                ok = np.isfinite(y)
                if ok.sum() > 5:
                    P[i] = np.interp(V, v[o][ok], y[ok] / max(ref, 1e-12), left=np.nan, right=np.nan)
            prof[blade] = P
        res["%s|%s|upper" % (es, r.lab)] = prof["upper"]
        res["%s|%s|lower" % (es, r.lab)] = prof["lower"]
        types = np.zeros(r.n, int)
        if r.winner:
            t = r.types("winner")
            s = np.asarray((r.ds3w.get("winner") or {}).get("score", np.full(r.n, np.nan)), float)
            d3 = np.isfinite(s) & (np.abs(s) <= 0.5)
            types = np.where(d3, 3, t)
        res["%s|%s|types" % (es, r.lab)] = types
        res["%s|%s|group" % (es, r.lab)] = np.array([r.group])
        print(es, r.lab, r.group, r.n, "winner", r.winner, flush=True)
np.savez_compressed(out, **res)
print("wrote", out)
