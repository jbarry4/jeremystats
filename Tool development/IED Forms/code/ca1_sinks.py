"""CA1 SINKS (12-18). Did current reach CA1? Filters open, every event, every CA1 sublayer.

  python ca1_sinks.py   -> data/ca1_sinks.csv  and  Menus, etc/CA1_Sinks_121826/{CA1_sinks.pdf,.png}

THE CORRECTION. An earlier pass asked only whether an event carried a 130-250 Hz RIPPLE in CA1 and reported that
only m34 had one. That was too narrow a question: a ripple is one way current shows up in CA1 and not the
interesting one here. This pass asks the question that was meant -- did current reach CA1 at all -- with the
filters open and nothing about frequency in the criterion.

NO FILTER CHOICE IS ALLOWED TO HIDE ANYTHING. Every measure is computed twice, on the 5-100 Hz band and on the
notched broadband, and both are written out. Nothing is required to happen at the event's own peak either: each
sublayer's deepest sink is taken at the peak (+-3 ms) AND anywhere in +-25 ms, with the latency, so current that
reaches CA1 early or late still counts.

WHERE IT LANDS IS THE WHOLE POINT, so CA1 is split rather than pooled:
  oriens / pyramidale   perisomatic -- CA1's own cells
  radiatum              the Schaffer collaterals, so CA3 drove it
  lacunosum-moleculare  the perforant path -- the SAME input that drives the dentate, so an l-m sink is expected
                        on essentially every dentate event and is not evidence that CA1 was engaged on its own

Normalised two ways, both unitless so a recording's gain cancels: by the event's own largest current anywhere on
the probe, and by its dentate sink. Coverage is reported per recording, because a recording whose probe stops
above the dentate cannot be compared with one that spans CA1.

Reads %LOCALAPPDATA%/Jarvis/ied_forms/<lab>.npz (ie1_reads.py) and data/layers.json. No Jarvis import.
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                            # noqa: BLE001
    pass
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F  # noqa: E402

DATA = os.path.join(os.path.dirname(HERE), "data")
READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ied_forms")
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\CA1_Sinks_121826"
os.makedirs(OUT, exist_ok=True)
LABS = ["m13", "m28", "m5", "m34", "m3", "m1", "m26", "m6"]
POS = {"ca1_so": 0, "ca1_sp": 1, "ca1_rad": 2, "ca1_sr": 2, "ca1_slm": 3, "dg_oml1": 4, "dg_mml1": 5,
       "dg_gcl1": 6, "hil": 7, "dg_gcl2": 8, "dg_mml2": 9, "dg_oml2": 10}
SUB = {"so_pyr": (-0.6, 1.5), "rad": (1.5, 2.5), "slm": (2.5, 3.5)}
DG = (3.5, 10.6)
BAR = 0.20                       # a sublayer "has current" at this share of the event's own largest
MCOL = {"m13": "#1f6f8b", "m28": "#b5651d", "m5": "#2a8c82", "m34": "#7a4fa3", "m3": "#a8326e",
        "m1": "#6b7280", "m26": "#9aa1ad", "m6": "#c3c8d0"}
KCOL = {"DS": F.C_DS, "BT": F.C_PDS, "IED": F.C_IED}
REG = [(0, "CA1 or"), (1, "CA1 pyr"), (2, "CA1 rad"), (3, "CA1 l-m"), (4, "OML"), (5, "MML"), (6, "GCL"),
       (7, "Hilus"), (8, "GCL"), (9, "MML"), (10, "OML")]


def axis_of(labels):
    items = sorted((int(k), v) for k, v in labels.items())
    nums = [n for n, _ in items]
    labs = [v for _, v in items]
    runs, i = [], 0
    while i < len(items):
        j = i
        while j + 1 < len(items) and labs[j + 1] == labs[i]:
            j += 1
        runs.append((i, j, labs[i]))
        i = j + 1
    x = {}
    for a, b, name in runs:
        if name not in POS:
            continue
        p, n = POS[name], b - a + 1
        for k in range(a, b + 1):
            x[nums[k]] = p + (k - a + 0.5) / n - 0.5
    return x


def csd(V):
    C = np.full_like(V, np.nan)
    C[:, 1:-1] = -(V[:, :-2] - 2.0 * V[:, 1:-1] + V[:, 2:])
    C[:, 0], C[:, -1] = C[:, 1], C[:, -2]
    return C


def fill_bad(V, bad_idx):
    V = np.array(V, float)
    if not len(bad_idx):
        return V
    good = np.array([i for i in range(V.shape[1]) if i not in set(bad_idx)])
    for b in bad_idx:
        lo, hi = good[good < b], good[good > b]
        if lo.size and hi.size:
            a, c = lo[-1], hi[0]
            w = (b - a) / (c - a)
            V[:, b] = (1 - w) * V[:, a] + w * V[:, c]
        elif lo.size:
            V[:, b] = V[:, lo[-1]]
        else:
            V[:, b] = V[:, hi[0]]
    return V


LAYERS = json.load(open(os.path.join(DATA, "layers.json")))
rows, cover, PROF = [], [], {}
for lab in LABS:
    f = os.path.join(READS, "%s.npz" % lab)
    if not os.path.isfile(f):
        continue
    z = np.load(f, allow_pickle=True)
    nums = list(z["nums"])
    xs = axis_of(LAYERS[lab]["labels"])
    xcon = np.array([xs.get(int(n), np.nan) for n in nums], float)
    bad = set(int(b) for b in z["bad"])
    bidx = [nums.index(b) for b in bad if b in nums]
    fs = float(z["fs"])
    t = (np.arange(z["band"].shape[2]) - z["band"].shape[2] // 2) / fs * 1000.0
    pk, wide = np.abs(t) <= 3.0, np.abs(t) <= 25.0
    sel = {k: (xcon >= lo) & (xcon < hi) & np.isfinite(xcon) for k, (lo, hi) in SUB.items()}
    sel["dg"] = (xcon >= DG[0]) & (xcon < DG[1]) & np.isfinite(xcon)
    cover.append(dict(lab=lab, top_anat=float(np.nanmin(xcon)),
                      **{k: int(v.sum()) for k, v in sel.items()},
                      bad_in_ca1=int(sum(1 for i in bidx if np.isfinite(xcon[i]) and xcon[i] < 3.5))))
    kinds = z["kind"].astype(str)
    C = {"band": csd(fill_bad(z["band"], bidx)), "broad": csd(fill_bad(z["notch"], bidx))}
    PROF[lab] = (C["band"], xcon, t, kinds, np.array([float(v) for v in z["stamp_s"]]))
    for e in range(C["band"].shape[0]):
        r = {"lab": lab, "i": e, "kind": kinds[e], "t_s": float(z["stamp_s"][e]),
             "amp": float(z["amp"][e]), "hf": float(z["hf"][e]), "hw": float(z["hw"][e])}
        for fl in ("band", "broad"):
            A = C[fl]
            big = np.nanmax(np.abs(A[e][np.isfinite(xcon)][:, pk]))
            dg = -np.nanmin(A[e][sel["dg"]][:, pk])
            r["%s_big" % fl] = float(big)
            r["%s_dg_sink" % fl] = float(dg)
            for k in SUB:
                if not sel[k].any():
                    r["%s_%s" % (fl, k)] = np.nan
                    continue
                seg = A[e][sel[k]]
                r["%s_%s" % (fl, k)] = float(-np.nanmin(seg[:, pk]) / max(big, 1e-9))
                r["%s_%s_any" % (fl, k)] = float(-np.nanmin(seg[:, wide]) / max(big, 1e-9))
                j = int(np.unravel_index(np.nanargmin(seg[:, wide]), seg[:, wide].shape)[1])
                r["%s_%s_t" % (fl, k)] = float(t[wide][j])
                r["%s_%s_overdg" % (fl, k)] = float(-np.nanmin(seg[:, pk]) / max(dg, 1e-9))
        rows.append(r)
    print("%-4s %3d events | top anatomy %5.2f | contacts so/pyr %2d rad %2d l-m %2d dentate %2d | bad in CA1 %d"
          % (lab, C["band"].shape[0], np.nanmin(xcon), sel["so_pyr"].sum(), sel["rad"].sum(),
             sel["slm"].sum(), sel["dg"].sum(), cover[-1]["bad_in_ca1"]), flush=True)

E = pd.DataFrame(rows)
COV = pd.DataFrame(cover)
E.to_csv(os.path.join(DATA, "ca1_sinks.csv"), index=False)
E["ca1_any"] = E[["band_so_pyr", "band_rad"]].max(axis=1)        # CA1 proper, l-m left out
E["reached"] = E.ca1_any >= BAR

print("\nDID CURRENT REACH CA1 (oriens/pyramidale or radiatum, >= %.2f of the event's own largest)?" % BAR)
tab = E.pivot_table(index="lab", columns="kind", values="reached", aggfunc="mean").mul(100).round(0)
cnt = E.pivot_table(index="lab", columns="kind", values="reached", aggfunc="sum")
n = E.pivot_table(index="lab", columns="kind", values="reached", aggfunc="size")
print("\n  share of events, %:")
print(tab.to_string())
print("\n  counts:")
print((cnt.astype("Int64").astype(str) + " / " + n.astype("Int64").astype(str)).to_string())
print("\nby sublayer, share of events over BAR (band-pass), all recordings pooled:")
for k, w in (("so_pyr", "oriens/pyramidale (CA1's own cells)"), ("rad", "radiatum (CA3 drove it)"),
             ("slm", "l-m (perforant path, shared with the dentate)")):
    s = E.groupby("kind")["band_" + k].apply(lambda v: "%.0f%%" % (100 * (v >= BAR).mean()))
    print("  %-22s %s   <- %s" % (k, dict(s), w))
print("\nsame on the BROADBAND (no 5-100 Hz band) -- does the filter change the answer?")
for k in SUB:
    a = (E["band_" + k] >= BAR).mean()
    b = (E["broad_" + k] >= BAR).mean()
    print("  %-8s band %.0f%%  broadband %.0f%%   (rho %.2f)"
          % (k, 100 * a, 100 * b, E[["band_" + k, "broad_" + k]].corr(method="spearman").iloc[0, 1]))
print("\nthreshold sensitivity, share of events reaching CA1 proper:")
for b in (0.10, 0.15, 0.20, 0.30, 0.40):
    s = E.groupby("lab").ca1_any.apply(lambda v: (v >= b).mean())
    print("  >= %.2f : overall %4.0f%% | per recording %s"
          % (b, 100 * (E.ca1_any >= b).mean(), {k: "%.0f" % (100 * v) for k, v in s.items()}))
print("\ncoverage:")
print(COV.to_string(index=False))
