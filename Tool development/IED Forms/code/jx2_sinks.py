"""PANEL J REDO, step 2 (12-18): the per-event MML sinks and the per-event deepest dentate sink, from the
re-read 2 kHz windows of jx1_reads.py.

  python jx2_sinks.py   -> %LOCALAPPDATA%/Jarvis/jmenu_reads/sinks.pkl  (+ a check against the frozen run)

Everything here is lifted from the menu's own j2_freq.py, band "notch" (the notched broadband, no further
filtering), with JM_LAYERS=tight -- the layer definition the published panel used:
  rows        the MML / OML contacts of tight_layers.json, good contacts only (never the probe's first or last)
  CSD         1-2-1 smoothing then the second difference at 20 um, sink negative, polarity matched to the room's
              mean DS profile of the same recording (profiles_ds.pkl) through the reader's own 5-100 Hz band
  sink        per event and layer, minus the CSD at the DS peak (+-3 ms), averaged over that layer's contacts
  deep        per event, the deepest dentate sink: -min over the dentate rows (u -0.6 to 1.6, u = 0 at the upper
              blade's main sink and 1 at the lower blade's, from tight_layers.json's landmarks)
j2_freq kept only the per-mouse MEDIAN of each of those. Here every event is kept, with its DS1 / DS2 / DS3 type
from the pipeline's step 3 (bat_events.pkl) joined by time, so the DS pool can be cut and the median retaken.
"""
import json
import os
import pickle
import sys
import warnings

import numpy as np
import pandas as pd
from scipy import signal

warnings.filterwarnings("ignore")
READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "jmenu_reads")
MENU = (r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc"
        r"\Jeremy_Menu_TightLayers_112726\code")
FROZEN_DIR = (r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN_CNO_Menu_112926\data"
              r"\pten_frozen\menu")
BAT = r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\data\bat_events.pkl"

PITCH_MM = 0.020
DG_U = (-0.6, 1.6)
TOL = 0.0005
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
LAYERS = ("MML", "OML")


def fill_rows(x, bad_rows):
    x = np.array(x, float, copy=True)
    if not bad_rows:
        return x
    n = x.shape[-2]
    good = np.array([i for i in range(n) if i not in bad_rows])
    for b in sorted(bad_rows):
        below, above = good[good < b], good[good > b]
        if below.size and above.size:
            g0, g1 = below[-1], above[0]
            w = (b - g0) / float(g1 - g0)
            x[..., b, :] = (1 - w) * x[..., g0, :] + w * x[..., g1, :]
        else:
            x[..., b, :] = x[..., (below[-1] if below.size else above[0]), :]
    return x


def csd_of(x):
    s = x.copy()
    s[..., 1:-1, :] = 0.25 * x[..., :-2, :] + 0.5 * x[..., 1:-1, :] + 0.25 * x[..., 2:, :]
    c = np.full_like(s, np.nan)
    c[..., 1:-1, :] = -(s[..., :-2, :] - 2 * s[..., 1:-1, :] + s[..., 2:, :]) / (PITCH_MM ** 2)
    return c


TL = json.load(open(os.path.join(MENU, "tight_layers.json"), encoding="utf-8"))["mice"]
PROF = pickle.load(open(os.path.join(FROZEN_DIR, "profiles_ds.pkl"), "rb"))
FQ = pickle.load(open(os.path.join(FROZEN_DIR, "jeremy_freq_tight.pkl"), "rb"))
B = pd.read_pickle(BAT)
_bt = {l: (lambda q: (np.sort(q.t.to_numpy(float)),
                      q.type.to_numpy()[np.argsort(q.t.to_numpy(float))]))(B[B.lab == l])
       for l in B.lab.unique()}


def dstype(lab, t):
    """The DS1 / DS2 / DS3 type of the dentate spike at time t, matched to the battery's stamp list."""
    if lab not in _bt:
        return 0
    bt, ty = _bt[lab]
    i = np.searchsorted(bt, t)
    best, bi = 1e9, None
    for j in (i - 1, i):
        if 0 <= j < len(bt) and abs(t - bt[j]) < best:
            best, bi = abs(t - bt[j]), j
    return int(ty[bi]) if bi is not None and best <= TOL else 0


rows_out = []
per_mouse = {}
labs = sys.argv[1:] or (CTL + IEDP)
for lab in labs:
    path = os.path.join(READS, "%s.npz" % lab)
    if not os.path.exists(path):
        print("%-4s NO READ" % lab, flush=True)
        continue
    z = np.load(path, allow_pickle=True)
    fs = float(z["fs"])
    kind = z["kind"].astype(str)
    keep = np.isin(kind, ["DS", "BT", "IED"])
    kind = kind[keep]
    ev_t = z["ev_t"][keep].astype(float)
    bad_rows = [int(b) - 1 for b in z["bad"]]
    notch = fill_rows(z["notch"][keep].astype(float), bad_rows)
    band_reader = fill_rows(z["band"][keep].astype(float), bad_rows)
    T = notch.shape[-1]
    t_ms = (np.arange(T) - T // 2) / fs * 1000.0
    n = notch.shape[1]
    rows = np.arange(n)
    good = np.array([i not in bad_rows for i in rows])
    good[[0, n - 1]] = False
    lay_rows = {(b, nm): np.array([i for i in TL[lab]["rows"][b][nm] if good[i]], int)
                for b in ("upper", "lower") for nm in LAYERS}
    lm = TL[lab]["landmarks"]
    ru = (rows - lm["U"]) / (lm["L"] - lm["U"])
    dg = good & (ru >= DG_U[0]) & (ru <= DG_U[1])
    # polarity, exactly as j2_freq: the reader's 5-100 Hz CSD of the DS against the room's mean DS profile
    pk_w = np.abs(t_ms) <= 3
    cb = csd_of(band_reader)
    mine = np.nanmean(cb[kind == "DS"][:, :, pk_w].mean(axis=-1), axis=0)
    ref = PROF[("v6", lab)]["peak"]
    ok = np.isfinite(ref) & np.isfinite(mine) & good
    sign = 1.0 if np.corrcoef(ref[ok], mine[ok])[0, 1] >= 0 else -1.0
    del cb, band_reader

    c = csd_of(notch) * sign
    pk = c[:, :, pk_w].mean(axis=-1)                                        # events x contacts
    deep_ev = -np.nanmin(np.where(dg[None, :], pk, np.nan), axis=1)
    sinks = {}
    for key, rr in lay_rows.items():
        sinks[key] = (-c[:, rr, :].mean(axis=1)[:, pk_w].mean(axis=-1) if rr.size
                      else np.full(len(kind), np.nan))
    del c, notch

    ty = np.array([dstype(lab, float(t)) if k == "DS" else 0 for t, k in zip(ev_t, kind)], int)
    for i in range(len(kind)):
        rows_out.append({"lab": lab, "t": float(ev_t[i]), "kind": str(kind[i]), "dstype": int(ty[i]),
                         "deep": float(deep_ev[i]),
                         "up_MML": float(sinks[("upper", "MML")][i]),
                         "lo_MML": float(sinks[("lower", "MML")][i]),
                         "up_OML": float(sinks[("upper", "OML")][i]),
                         "lo_OML": float(sinks[("lower", "OML")][i])})
    per_mouse[lab] = {"sign": sign, "bad": bad_rows, "n_contacts": int(n),
                      "lay_rows": {str(k): v.tolist() for k, v in lay_rows.items()},
                      "dg_rows": rows[dg].tolist(), "n": {k: int((kind == k).sum())
                                                          for k in ("DS", "BT", "IED")}}
    # --- check against the published run: EVERY per-mouse median j2_freq kept (deepest sink and each layer sink,
    # every class it had), on the whole class as it had it. A median that cannot be formed counts as a failure.
    fz = FQ["mice"][lab]["bands"]["notch"]
    gaps = []
    for cls, menu in (("DS", "DS"), ("BT", "TZ"), ("IED", "IED")):
        if menu in fz["deep"]:
            gaps.append(float(np.nanmedian(deep_ev[kind == cls])) / float(fz["deep"][menu]) - 1)
        for b in ("upper", "lower"):
            for nm in LAYERS:
                key = (menu, b, nm)
                if key in fz["sink"]:
                    gaps.append(float(np.nanmedian(sinks[(b, nm)][kind == cls])) / float(fz["sink"][key]) - 1)
    gaps = 100 * np.abs(np.array(gaps, float))
    worst = float(np.max(np.where(np.isfinite(gaps), gaps, np.inf))) if gaps.size else np.inf
    lay_ok = per_mouse[lab]["lay_rows"] == FQ["mice"][lab]["lay_rows"]
    n_ok = all(per_mouse[lab]["n"][k] == FQ["mice"][lab]["n"][m]
               for k, m in (("DS", "DS"), ("BT", "TZ"), ("IED", "IED")))
    per_mouse[lab].update({"worst_pct_vs_frozen": worst, "n_checked": int(gaps.size),
                           "check_passed": bool(worst < 1e-6 and lay_ok and n_ok)})
    print("%-4s n=%s sign%+d | worst gap against the published run %.6f%% over %d medians | layer rows match %s "
          "| event counts match %s" % (lab, per_mouse[lab]["n"], sign, worst, gaps.size, lay_ok, n_ok), flush=True)

E = pd.DataFrame(rows_out)
with open(os.path.join(READS, "sinks.pkl"), "wb") as fh:
    pickle.dump({"events": E, "mice": per_mouse}, fh, protocol=4)
print("\n%d events -> %s" % (len(E), os.path.join(READS, "sinks.pkl")))
bad = [l for l, v in per_mouse.items() if not v["check_passed"]]
print("reproduction check: %d medians over %d mice, %s" % (
    sum(v["n_checked"] for v in per_mouse.values()), len(per_mouse),
    "ALL REPRODUCED EXACTLY" if not bad else "FAILED for %s" % ", ".join(bad)))
