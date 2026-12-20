"""CA1 SCAN (12-18). Every event of every read recording: does it punch CA1? And what else goes with it?

  python ca1_scan.py   -> data/ca1_scan.csv  (one row per event, every measure)

WHAT "PUNCHES CA1" MEANS HERE. From the m34 dive: the thing that is actually there is a sharp-wave ripple -- a
130-250 Hz oscillation on the pyramidal layer -- not a slow sink, which is why the old `has_ca1` sink detector
found nothing. So an event punches CA1 when BOTH hold:

  RIPPLE   the 130-250 Hz envelope on CA1 pyramidale reaches RIPPLE_X times its own pre-event baseline
  LAYER    and that fast activity is at least RATIO_X times larger on CA1 pyramidale than in the dentate

The second is the control that matters and it is not optional: a 2,000 uV dentate transient pushed through a
130-250 Hz filter makes a convincing fake ripple, and in m34 four events failed exactly this test. Both measures
are ratios, so neither depends on the recording's gain.

THE HUNCH TO TEST. "A relatively larger sink in the DG compared to the mouse's own sink." That is `dg_rel`
below: the event's own dentate sink divided by the median dentate sink of that recording's dentate spikes. Every
predictor is computed BOTH raw and as a within-recording rank, because with eight recordings the easiest way to
look predictive is to be a proxy for which mouse the event came from.

Reads %LOCALAPPDATA%/Jarvis/ied_forms/<lab>.npz (ie1_reads.py) and data/layers.json. No Jarvis import.
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ied_forms")
LABS = ["m13", "m28", "m5", "m34", "m3", "m1", "m26", "m6"]
POS = {"ca1_so": 0, "ca1_sp": 1, "ca1_rad": 2, "ca1_sr": 2, "ca1_slm": 3, "dg_oml1": 4, "dg_mml1": 5,
       "dg_gcl1": 6, "hil": 7, "dg_gcl2": 8, "dg_mml2": 9, "dg_oml2": 10}
BANDS = {"pyr": (-0.5, 1.5), "rad": (1.5, 2.5), "slm": (2.5, 3.5), "dg": (3.5, 10.5)}
RIP = (130.0, 250.0)
RIPPLE_X = 10.0          # the pyramidal ripple must reach this multiple of its own baseline
RATIO_X = 2.0            # and be this much larger on CA1 pyramidale than in the dentate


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
rows = []
for lab in LABS:
    f = os.path.join(READS, "%s.npz" % lab)
    if not os.path.isfile(f):
        print("no reads for", lab)
        continue
    z = np.load(f, allow_pickle=True)
    nums = list(z["nums"])
    xs = axis_of(LAYERS[lab]["labels"])
    xcon = np.array([xs.get(int(n), np.nan) for n in nums], float)
    bad = [nums.index(int(b)) for b in z["bad"] if int(b) in nums]
    fs = float(z["fs"])
    Vb, Vn = fill_bad(z["band"], bad), fill_bad(z["notch"], bad)
    Cb = csd(Vb)
    t = (np.arange(Vb.shape[2]) - Vb.shape[2] // 2) / fs * 1000.0
    kinds = z["kind"].astype(str)
    sel = {k: (xcon >= lo) & (xcon < hi) & np.isfinite(xcon) for k, (lo, hi) in BANDS.items()}
    if not sel["pyr"].any():
        print("%-4s no CA1 pyramidale contacts -- cannot be scanned" % lab)
        continue
    bb, aa = signal.butter(4, [RIP[0] / (fs / 2), RIP[1] / (fs / 2)], btype="band")
    # ripple envelope for every event and contact at once
    Y = signal.filtfilt(bb, aa, np.nan_to_num(Vn), axis=-1)
    ENV = np.abs(signal.hilbert(Y, axis=-1))
    win = np.abs(t) <= 25
    base = (t >= -100) & (t <= -50)
    pk = np.abs(t) <= 3.0
    for e in range(Vb.shape[0]):
        dgc = Cb[e][sel["dg"]][:, pk]
        dg_sink = float(-np.nanmin(dgc))
        big = max(dg_sink, 1e-9)
        # PER CONTACT, NOT AVERAGED ACROSS THE LAYER. A ripple sits on one or two contacts; averaging over a
        # layer dilutes it, and these recordings carry 4 to 17 CA1 contacts, so an average would make the
        # detector several times more sensitive in some recordings than others. Each contact is scored against
        # its OWN baseline, which is also what makes the measure independent of the recording's gain, and the
        # best CA1 contact wins. CA1 means everything above the dentate, so a layer label off by one still
        # catches it.
        ca1 = sel["pyr"] | sel["rad"] | sel["slm"]
        pe = ENV[e][ca1][:, win].max(axis=1)
        pb = ENV[e][ca1][:, base].mean(axis=1)
        over = pe / np.maximum(pb, 1e-9)
        c_best = int(np.argmax(over))
        de = ENV[e][sel["dg"]][:, win].max(axis=1)
        db = ENV[e][sel["dg"]][:, base].mean(axis=1)
        r = {
            "lab": lab, "i": e, "kind": kinds[e], "t_s": float(z["stamp_s"][e]),
            "amp": float(z["amp"][e]), "hf": float(z["hf"][e]), "hw": float(z["hw"][e]),
            "dg_sink": dg_sink,
            "ca1_contact": int(np.array(nums)[ca1][c_best]),
            "ca1_anat": float(xcon[ca1][c_best]),
            "ripple_pyr_uV": float(pe[c_best]),
            "ripple_dg_uV": float(de.max()),
            "ripple_over_base": float(over[c_best]),
            "ripple_dg_over_base": float((de / np.maximum(db, 1e-9)).max()),
            "ripple_t_ms": float(t[win][int(np.argmax(ENV[e][ca1][c_best][win]))]),
            "rad_sink": float(-np.nanmin(Cb[e][sel["rad"]][:, pk]) / big),
            "pyr_source": float(np.nanmax(Cb[e][sel["pyr"]][:, pk]) / big),
            "ca1_sink_t0": float(-np.nanmin(Cb[e][sel["pyr"] | sel["rad"]][:, pk]) / big),
            "slm_sink": float(-np.nanmin(Cb[e][sel["slm"]][:, pk]) / big),
        }
        up = Cb[e][sel["dg"] & (xcon < 7.0)][:, pk]
        lo_ = Cb[e][sel["dg"] & (xcon >= 7.0)][:, pk]
        r["up_sink"] = float(-np.nanmin(up) / big) if up.size else np.nan
        r["lo_sink"] = float(-np.nanmin(lo_) / big) if lo_.size else np.nan
        r["balance"] = (r["up_sink"] / max(r["up_sink"] + r["lo_sink"], 1e-9)
                        if np.isfinite(r["up_sink"]) and np.isfinite(r["lo_sink"]) else np.nan)
        rows.append(r)
    print("%-4s %3d events scanned (%d CA1 pyr contacts, %d dentate)"
          % (lab, Vb.shape[0], sel["pyr"].sum(), sel["dg"].sum()), flush=True)

E = pd.DataFrame(rows)
E["ripple_ratio"] = E.ripple_pyr_uV / E.ripple_dg_uV.clip(lower=1e-9)
# the hunch, and the other size measures, each against the recording's OWN dentate spikes
med = E[E.kind == "DS"].groupby("lab")[["dg_sink", "amp", "hf"]].median()
for c in ("dg_sink", "amp", "hf"):
    E[c + "_rel"] = E[c] / E.lab.map(med[c])
E["punch"] = (E.ripple_over_base >= RIPPLE_X) & (E.ripple_ratio >= RATIO_X)
E.to_csv(os.path.join(DATA, "ca1_scan.csv"), index=False)

print("\n%d events over %d recordings" % (len(E), E.lab.nunique()))
print("\nthe two measures, so the bar can be set from the data rather than guessed:")
print("  ripple over its own baseline, per class: %s"
      % {k: "median %.1f, 90th %.1f, 99th %.1f, max %.1f"
         % (v.median(), v.quantile(.90), v.quantile(.99), v.max())
         for k, v in E.groupby("kind").ripple_over_base})
print("  per recording (90th / max): %s"
      % {k: "%.1f / %.1f" % (v.quantile(.90), v.max()) for k, v in E.groupby("lab").ripple_over_base})
print("  CA1-over-dentate ratio, per class: %s"
      % {k: "median %.2f, 90th %.2f, max %.2f" % (v.median(), v.quantile(.90), v.max())
         for k, v in E.groupby("kind").ripple_ratio})
for xx in (3, 5, 8, 10, 15, 20):
    s = (E.ripple_over_base >= xx) & (E.ripple_ratio >= RATIO_X)
    print("  bar %4.0fx -> %3d events over %d recordings, by class %s"
          % (xx, s.sum(), E[s].lab.nunique(), dict(E[s].kind.value_counts())))
print("\nPUNCHES CA1 (ripple >= %gx its own baseline AND >= %gx larger on CA1 pyr than in the dentate):"
      % (RIPPLE_X, RATIO_X))
print("  %d of %d events (%.1f%%)" % (E.punch.sum(), len(E), 100 * E.punch.mean()))
print("\n  by class:")
print(pd.crosstab(E.kind, E.punch).to_string())
print("\n  by recording:")
print(pd.crosstab(E.lab, E.punch).to_string())
print("\n  rate within class, per recording (%):")
print((100 * E.pivot_table(index="lab", columns="kind", values="punch", aggfunc="mean")).round(1).to_string())
print("\nthe events that punch:")
P = E[E.punch].sort_values(["lab", "t_s"])
print(P[["lab", "kind", "t_s", "amp", "hf", "dg_sink_rel", "ripple_pyr_uV", "ripple_over_base",
         "ripple_ratio", "rad_sink", "pyr_source", "ca1_sink_t0"]].round(2).to_string(index=False))
print("\nhow many would the old sink flag have caught? ca1_sink_t0 >= 0.15: %d of %d"
      % ((P.ca1_sink_t0 >= 0.15).sum(), len(P)))
print("saved data/ca1_scan.csv")
