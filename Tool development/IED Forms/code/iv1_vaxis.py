"""IED FORMS V 1 (12-18). The same IEDs on a depth axis built from the DENTATE V ITSELF, and PCA on both axes.

  python iv1_vaxis.py      -> data/iv1.npz, data/iv1_events.pkl, data/iv1.json

TWO AXES, THE SAME EVENTS.

  A  ANATOMY     StrataScope's label for each contact, spread evenly inside each label's run: CA1 oriens 0,
                 pyramidale 1, radiatum 2, lacunosum-moleculare 3, then the upper blade outward-in (OML 4, MML 5,
                 GCL 6), the hilus 7, and the lower blade back out (GCL 8, MML 9, OML 10). This is what ie2_forms.py
                 used. It is anatomy as a person labelled it, and it says nothing about where the currents are.

  B  THE V       The recording's OWN dentate spike, used as its ruler. A DS2's current source density is a V: a sink
                 in the upper blade, the granule cells' return source between the blades, a sink in the lower blade.
                 Those three land on sub-contact positions by the lab's own recipe (backend/sextant/evidence.py,
                 `dentate_pattern`: the two largest sinks at least 5 contacts apart with a source between them, each
                 taken as the centroid of its lobe above 40% of its height), and the axis is the piecewise-linear
                 map that puts them at

                     u = 0   upper blade's sink        u = 0.5  the source between the blades
                     u = 1   lower blade's sink

                 and runs on linearly past both ends, so CA1 sits at about u = -1 and the lower blade's outer
                 molecular layer at about u = 1.2. The same u in two mice is the same place in the circuit however
                 the probe went in and however many contacts a layer happens to have.

ONE WARP PER RECORDING, NOT PER EVENT. The landmarks come from the mean of that recording's sampled dentate spikes,
and every event of that recording is warped by it. Warping each event onto its own sinks would be assuming the
answer: a discharge whose sinks are in the wrong place would be stretched until they were not.

Then PCA on each axis -- fitted on the IEDs alone, with dentate spikes and borderline transients projected in
afterwards so they do not shape the space -- and the one measurement that says whether the V axis did its job:
how much of the IED cloud is explained by WHICH MOUSE the event came from (silhouette on the mouse labels, and the
between-mouse share of the variance with a label-shuffling P). An axis that has removed the geometry should score
lower on both.

Every event also carries which detector found it (pv_origins.csv, pv0_origins.py), so nothing downstream has to
join to it again.

Reads %LOCALAPPDATA%/Jarvis/ied_forms/<lab>.npz (ie1_reads.py), data/layers.json, data/pv_origins.csv.
No Jarvis import, no recording is opened.
"""
import json
import os

import numpy as np
import pandas as pd
from scipy import stats as st
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ied_forms")
LABS = ["m13", "m28", "m5", "m34", "m3", "m1", "m26", "m6"]
IED_PLUS = ["m13", "m28", "m5", "m34", "m3"]

# ---- axis A, exactly as ie2_forms.py had it
POS = {"ca1_so": 0, "ca1_sp": 1, "ca1_rad": 2, "ca1_sr": 2, "ca1_slm": 3, "dg_oml1": 4, "dg_mml1": 5,
       "dg_gcl1": 6, "hil": 7, "dg_gcl2": 8, "dg_mml2": 9, "dg_oml2": 10}
AGRID = np.round(np.arange(0.0, 10.001, 0.05), 3)
AANA = (AGRID >= 1.0) & (AGRID <= 9.6)

# ---- axis B
UGRID = np.round(np.arange(-1.60, 1.801, 0.02), 3)
DENTATE_FROM = 3.5                   # the V is looked for BELOW CA1's lacunosum-moleculare, whose run ends at 3.5:
                                     # a dentate spike carries a sink there too (m3's was being taken for a blade)
MIN_DS_V = 10                        # dentate spikes that must show the V before their median sets the ruler
SRC_IN = (0.25, 0.75)                # the source has to be properly between the sinks, or the middle knot is
                                     # dropped and the axis is the two sinks alone. m5's largest source between
                                     # its sinks sits a fifth of the way down, right under the upper blade, which
                                     # is not "the source between the blades" whatever the arithmetic says.
SINK_GAP = 5                         # contacts, the recipe's own minimum between the two blades
LOBE = 0.4                           # centroid of each landmark's lobe above this share of its height
PEAK_MS = 3.0
PRESENT = 0.15                       # a band counts as having a sink at all at this share of the event's largest
U_UP = (-0.45, 0.50)                 # where an upper-blade sink may sit, in u
U_LO = (0.50, 1.50)
U_SRC = (0.15, 0.85)
U_CA1 = (-1.60, -0.45)
A_UP = (3.5, 6.0)                    # and the first report's bands on the anatomy axis
A_LO = (8.0, 10.5)
A_CA1 = (1.0, 3.5)


def axis_of(labels):
    """each contact -> its anatomical coordinate; a contact whose label is not in the list gets nan."""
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
    """events x contacts x time -> CSD (sink negative), bad contacts already filled."""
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
        elif hi.size:
            V[:, b] = V[:, hi[0]]
    return V


def _centroid(v, k, frac=LOBE):
    """Centroid of the lobe around k of a positive-going v, above `frac` of its height.
    backend/sextant/evidence.py::_centroid, unchanged."""
    h = v[k] * frac
    lo = hi = k
    while lo - 1 >= 0 and np.isfinite(v[lo - 1]) and v[lo - 1] > h:
        lo -= 1
    while hi + 1 < v.size and np.isfinite(v[hi + 1]) and v[hi + 1] > h:
        hi += 1
    w = np.clip(v[lo:hi + 1] - h, 0, None)
    if w.sum() <= 0:
        return float(k), lo, hi
    return float((w * np.arange(lo, hi + 1)).sum() / w.sum()), lo, hi


def dentate_V(c, floor):
    """(upper sink, source between, lower sink) of one CSD profile over contacts, as sub-contact positions.

    backend/sextant/evidence.py::dentate_pattern's rule, on a profile that is already on contacts with the bad ones
    filled: the two LARGEST sinks below `floor`, at least SINK_GAP contacts apart, the second at least 20% of the
    first (35% when the source between them is weak), with a source between them. Not the first two in order --
    a dentate spike also carries a smaller sink in CA1's lacunosum-moleculare, which would otherwise be taken for
    a blade.
    """
    c = np.asarray(c, float)
    n = c.size
    lo = max(1, int(floor))
    seg = c[lo:]
    if not np.isfinite(seg).any():
        return None
    depth = np.nanmax(np.abs(seg))
    if not np.isfinite(depth) or depth <= 0:
        return None
    mins = [k for k in range(lo, n - 1)
            if np.isfinite(c[k]) and c[k] < -0.2 * depth
            and c[k] <= np.nanmin(c[max(lo, k - 3):k + 4])]
    if not mins:
        return None
    mins.sort(key=lambda k: c[k])
    s1, s2 = mins[0], None
    for k in mins[1:]:
        if abs(k - s1) < SINK_GAP or c[k] > 0.2 * c[s1]:
            continue
        a_, b_ = sorted((s1, k))
        between = np.nanmax(c[a_:b_ + 1])
        weak = c[k] > 0.35 * c[s1]
        if between > (0.3 if weak else 0.05) * abs(c[s1]):
            s2 = k
            break
    if s2 is None:
        return None
    a, b = min(s1, s2), max(s1, s2)
    ax, _l, _h = _centroid(-c, a)
    bx, _l, _h = _centroid(-c, b)
    kq = a + int(np.nanargmax(c[a:b + 1]))
    core = _centroid(c, kq)[0] if c[kq] > 0 else None
    return float(ax), (float(core) if core is not None else None), float(bx)


def u_of(rows, U, S, L):
    """Each contact index on the recording's own V axis: 0 upper sink, 0.5 the source, 1 lower sink, linear on
    past both ends. Two knots when the source could not be placed."""
    rows = np.asarray(rows, float)
    if S is None or not (U < S < L):
        return (rows - U) / float(L - U)
    out = np.where(rows <= S,
                   0.5 * (rows - U) / float(S - U),
                   0.5 + 0.5 * (rows - S) / float(L - S))
    return out


def onto(grid, x, prof):
    m = np.isfinite(x) & np.isfinite(prof)
    if m.sum() < 5:
        return np.full(grid.size, np.nan)
    o = np.argsort(x[m])
    return np.interp(grid, x[m][o], prof[m][o], left=np.nan, right=np.nan)


def band(p, grid, lo_hi, want="sink"):
    s = (grid >= lo_hi[0]) & (grid <= lo_hi[1]) & np.isfinite(p)
    if not s.any():
        return np.nan, np.nan
    q, g = p[s], grid[s]
    i = int(np.argmin(q)) if want == "sink" else int(np.argmax(q))
    return float(q[i]), float(g[i])


# ------------------------------------------------------------------ read every recording
LAYERS = json.load(open(os.path.join(DATA, "layers.json")))
rows, PA, PU, RAS, VOL = [], [], [], [], []
marks, t_ms = {}, None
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
    V = fill_bad(z["band"], bad)
    C = csd(V)
    fs = float(z["fs"])
    t_ms = (np.arange(V.shape[2]) - V.shape[2] // 2) / fs * 1000.0
    pk = np.abs(t_ms) <= PEAK_MS
    at0 = C[:, :, pk].mean(axis=2)                                  # events x contacts
    kinds = z["kind"].astype(str)

    # THE RECORDING'S RULER, FROM ITS OWN DENTATE SPIKES, ONE AT A TIME.
    # The landmarks are taken on each sampled dentate spike and the ruler is their MEDIAN, not the landmarks of the
    # mean: the sample is DS1s and DS2s together (the two have their sinks in different layers), and a mean over
    # both smears the sinks and drags the source between the blades towards whichever is commoner. A median over
    # the events that actually show the V answers the question the V is being used to ask. The mean is kept only
    # as a fallback for a recording where too few single events resolve.
    if not (kinds == "DS").any():
        print("%-4s no sampled DS, so no V to align to" % lab)
        continue
    mds = np.nanmean(at0[kinds == "DS"], axis=0)
    floor = int(np.argmax(np.nan_to_num(xcon, nan=-1) >= DENTATE_FROM))
    per_ds = [dentate_V(at0[e], floor) for e in np.flatnonzero(kinds == "DS")]
    per_ds = [g for g in per_ds if g is not None and g[1] is not None]
    how = "median of %d dentate spikes" % len(per_ds)
    if len(per_ds) >= MIN_DS_V:
        U = float(np.median([g[0] for g in per_ds]))
        S = float(np.median([g[1] for g in per_ds]))
        L = float(np.median([g[2] for g in per_ds]))
    else:
        got = dentate_V(mds, floor)
        if got is None:
            print("%-4s neither its single dentate spikes nor their mean show the two-sink V" % lab)
            continue
        U, S, L = got
        how = "the mean dentate spike (only %d single events resolved)" % len(per_ds)
    # the middle knot is only used where the source really is between the sinks
    frac = (S - U) / float(L - U) if (S is not None and L > U) else np.nan
    if not (np.isfinite(frac) and SRC_IN[0] <= frac <= SRC_IN[1]):
        print("%-4s source at %.0f%% of the way between the sinks: using the two sinks alone"
              % (lab, 100 * frac if np.isfinite(frac) else float("nan")))
        S = None
    ucon = u_of(np.arange(len(nums)), U, S, L)
    # where the landmarks land on the ANATOMY axis, so the two can be compared
    def ana_at(r):
        k = np.isfinite(xcon)
        return float(np.interp(r, np.arange(len(nums))[k], xcon[k])) if k.sum() > 2 else np.nan
    kfin = np.isfinite(xcon)
    marks[lab] = {"U": U, "S": S, "L": L, "floor": int(floor), "n_ds": int((kinds == "DS").sum()),
                  "n_ds_with_V": len(per_ds), "ruler": how, "src_frac": float(frac) if np.isfinite(frac) else None,
                  "two_knot": S is None or not (U < S < L),
                  "U_ana": ana_at(U), "S_ana": ana_at(S) if S is not None else None, "L_ana": ana_at(L),
                  "blade_contacts": float(L - U), "blade_um": float((L - U) * 20.0),
                  "u_lo": float(np.nanmin(ucon[kfin])), "u_hi": float(np.nanmax(ucon[kfin])),
                  "ana_lo": float(np.nanmin(xcon[kfin])), "ana_hi": float(np.nanmax(xcon[kfin])),
                  "mean_ds_csd": (mds / max(np.nanmax(np.abs(mds)), 1e-9)).tolist(),
                  "u_contacts": ucon.tolist(), "ana_contacts": xcon.tolist()}
    for e in range(V.shape[0]):
        big = np.nanmax(np.abs(at0[e]))
        if not np.isfinite(big) or big <= 0:
            continue
        pn = at0[e] / big
        pa = onto(AGRID, xcon, pn)
        pu = onto(UGRID, ucon, pn)
        s_up, u_up = band(pu, UGRID, U_UP)
        s_lo, u_lo = band(pu, UGRID, U_LO)
        s_c1, u_c1 = band(pu, UGRID, U_CA1)
        s_sr, u_sr = band(pu, UGRID, U_SRC, "source")
        # the same three on the anatomy axis, in the bands the first report used, so the two can be set side by side
        a_s_up, a_up = band(pa, AGRID, A_UP)
        a_s_lo, a_lo = band(pa, AGRID, A_LO)
        a_s_c1, a_c1 = band(pa, AGRID, A_CA1)
        rows.append(dict(lab=lab, kind=kinds[e], cls=str(z["cls"][e]), t=float(z["stamp_s"][e]),
                         amp=float(z["amp"][e]), hf=float(z["hf"][e]), hw=float(z["hw"][e]),
                         big=float(big),
                         u_up=u_up, u_lo=u_lo, u_ca1=u_c1, u_src=u_sr,
                         s_up=-s_up, s_lo=-s_lo, s_ca1=-s_c1, s_src=s_sr,
                         a_up=a_up, a_lo=a_lo, a_ca1=a_c1,
                         as_up=-a_s_up, as_lo=-a_s_lo, as_ca1=-a_s_c1))
        PA.append(pa)
        PU.append(pu)
        RAS.append((C[e] / big).astype(np.float32))
        VOL.append((V[e] / max(np.nanmax(np.abs(V[e])), 1e-9)).astype(np.float32))
    print("%-4s V at contacts U %5.2f  source %6s  L %5.2f  (%4.1f contacts, %3.0f um)  anatomy %4.2f / %4s / %4.2f"
          "  %d of %d DS show the V"
          % (lab, U, ("%.2f" % S) if S is not None else "none", L, L - U, (L - U) * 20.0,
             marks[lab]["U_ana"], ("%.2f" % marks[lab]["S_ana"]) if marks[lab]["S_ana"] is not None else "none",
             marks[lab]["L_ana"], len(per_ds), int((kinds == "DS").sum())), flush=True)

E = pd.DataFrame(rows)
PA, PU = np.array(PA, float), np.array(PU, float)
E["has_up"] = E.s_up >= PRESENT
E["has_lo"] = E.s_lo >= PRESENT
E["has_ca1"] = E.s_ca1 >= PRESENT
E["both_blades"] = E.has_up & E.has_lo
E.loc[~E.has_up, "u_up"] = np.nan
E.loc[~E.has_lo, "u_lo"] = np.nan
E.loc[~E.has_ca1, "u_ca1"] = np.nan

# ------------------------------------------------------------------ which detector found each one
pv = pd.read_csv(os.path.join(DATA, "pv_origins.csv"))
key = {(str(r.lab), round(float(r.t), 4)): (str(r.origin), bool(r.inc), bool(r.dop))
       for r in pv.itertuples()}
got = [key.get((l, round(float(t), 4)), (None, None, None)) for l, t in zip(E.lab, E.t)]
E["origin"] = [g[0] for g in got]
E["inc"] = [g[1] for g in got]
E["dop"] = [g[2] for g in got]
print("\ndetector provenance joined by (mouse, time): %d of %d events placed"
      % (E.origin.notna().sum(), len(E)))
miss = E[E.origin.isna()]
if len(miss):
    print("  not placed:", dict(miss.groupby(["lab", "kind"]).size()))
print("  IEDs:", dict(E[E.kind == "IED"].origin.value_counts(dropna=False)))

# ------------------------------------------------------------------ the shared windows
# THE SAME RULE ON BOTH AXES, or the comparison is not one: a window is the stretch every recording in the set
# actually has contacts on. 1.0-9.6 on the anatomy axis was chosen that way (every recording labels CA1 pyramidale
# down to the lower blade's outer molecular layer) and is kept, because the first report used it; the matched
# window below is the one that holds the same tissue as the V window, and it is what the two PCAs are compared on.
UANA = np.ones(UGRID.size, bool)
for lab, m in marks.items():
    UANA &= (UGRID >= m["u_lo"]) & (UGRID <= m["u_hi"])
UANA5 = np.ones(UGRID.size, bool)
for lab in IED_PLUS:
    if lab in marks:
        UANA5 &= (UGRID >= marks[lab]["u_lo"]) & (UGRID <= marks[lab]["u_hi"])
U_WIN = (float(UGRID[UANA5].min()), float(UGRID[UANA5].max()))

# WHERE THE RECORDING'S OWN DENTATE SPIKE PUTS ITS SINKS, AGAINST WHERE THE LABELS SAY THEY SHOULD BE.
# A DS2's blade sinks belong in the two molecular layers: anatomy 5 (upper MML) and 9 (lower MML). The upper one
# lands there in every recording. The lower one does not: in four of the eight it sits on the granule layer the
# labels call GCL2 (8.1-8.2), nearly a whole layer inward. Nobody has an expert-labelled benchmark for these
# recordings, so this is a disagreement, not a correction -- but it is the disagreement that a pooled
# anatomy-axis median quietly averages over, and it cannot arise on the V axis, where the sink IS the coordinate.
lab_gap = {l: {"upper_vs_MML1": m["U_ana"] - 5.0, "lower_vs_MML2": m["L_ana"] - 9.0} for l, m in marks.items()}
# and where one fixed anatomical place lands on each recording's V: the spread is the V axis's own limit
ca1_u = {}
for l, m in marks.items():
    uc, xc = np.asarray(m["u_contacts"], float), np.asarray(m["ana_contacts"], float)
    k = np.isfinite(uc) & np.isfinite(xc)
    o = np.argsort(xc[k])
    if xc[k].min() <= 1.0 <= xc[k].max():
        ca1_u[l] = float(np.interp(1.0, xc[k][o], uc[k][o]))
print("CA1 pyramidale (anatomy 1.0) lands at u %.2f to %.2f across recordings -- the V axis is a dentate ruler"
      % (min(ca1_u.values()), max(ca1_u.values())))
print("\nthe recording's own DS sinks against the labels (0 = exactly on the molecular layer):")
for l, g in lab_gap.items():
    print("  %-4s upper %+5.2f   lower %+5.2f %s" % (l, g["upper_vs_MML1"], g["lower_vs_MML2"],
                                                     "  <- on the granule layer" if g["lower_vs_MML2"] < -0.6
                                                     else ""))
print("\nu window covered by all %d recordings: %.2f to %.2f" % (len(marks), UGRID[UANA].min(), UGRID[UANA].max()))
print("u window covered by the 5 IED+ recordings: %.2f to %.2f" % U_WIN)

# THE V AXIS IS A DENTATE RULER, AND ONLY THAT. It scales distance by the gap between the blades, which runs from
# 252 um (m26) to 552 um (m5) here, so the same anatomical place is at very different u in two mice as soon as it
# is outside the dentate: CA1 pyramidale is u -0.40 in m3 and about u -1.7 in m26. That is why the shared u window
# stops at -0.40 and cannot reach CA1, and it is a fact about the method, not a shortage of data. CA1 questions
# belong on the anatomy axis; the sinks belong on this one.
amatch_lo, amatch_hi = -np.inf, np.inf
for lab in IED_PLUS:
    m = marks.get(lab)
    if not m:
        continue
    uc, xc = np.asarray(m["u_contacts"], float), np.asarray(m["ana_contacts"], float)
    k = np.isfinite(uc) & np.isfinite(xc)
    o = np.argsort(uc[k])
    lo_, hi_ = np.interp(U_WIN, uc[k][o], xc[k][o])
    amatch_lo, amatch_hi = max(amatch_lo, lo_), min(amatch_hi, hi_)
AMATCH = (AGRID >= amatch_lo) & (AGRID <= amatch_hi)
print("the same tissue on the anatomy axis: %.2f to %.2f (against the first report's 1.00 to 9.60)"
      % (amatch_lo, amatch_hi))


# ------------------------------------------------------------------ PCA on each axis
def run_pca(P, win, name):
    ok = np.isfinite(P[:, win]).all(axis=1)
    sel = ok & (E.kind == "IED").to_numpy()
    X = P[np.ix_(sel, win)]
    mu = X.mean(axis=0)
    p = PCA(n_components=min(10, X.shape[0] - 1)).fit(X - mu)
    S = np.full((len(E), p.n_components_), np.nan)
    S[ok] = p.transform(P[np.ix_(ok, win)] - mu)
    keep = int(np.searchsorted(np.cumsum(p.explained_variance_ratio_), 0.90) + 1)
    print("\n%s: %d of %d IEDs have a complete profile; PC1 %.0f%%, PC2 %.0f%%, PC3 %.0f%%; %d PCs hold 90%%"
          % (name, sel.sum(), (E.kind == "IED").sum(), 100 * p.explained_variance_ratio_[0],
             100 * p.explained_variance_ratio_[1], 100 * p.explained_variance_ratio_[2], keep))
    return {"fit": sel, "ok": ok, "scores": S, "comps": p.components_, "evr": p.explained_variance_ratio_,
            "mean": mu, "keep": keep, "win": win, "name": name}


def mouse_structure(res, n_perm=5000, seed=0):
    """How much of the IED cloud is simply WHICH MOUSE it came from.

    Silhouette on the mouse labels over the PCs that hold 90% of the variance (1 = each mouse its own island,
    0 = no structure), and the between-mouse share of the total sum of squares, with a P from shuffling the mouse
    labels. Only the mice with at least 5 IEDs in the fit, so a single stray cannot be its own cluster.
    """
    sel = res["fit"] & E.lab.isin(IED_PLUS).to_numpy()
    labs = E.lab.to_numpy()[sel]
    keep = [l for l in np.unique(labs) if (labs == l).sum() >= 5]
    m = np.isin(labs, keep)
    X, g = res["scores"][sel][:, :res["keep"]][m], labs[m]
    if len(keep) < 2 or X.shape[0] < 10:
        return None
    sil = float(silhouette_score(X, g))

    def r2(lbl):
        tot = ((X - X.mean(0)) ** 2).sum()
        wit = sum(((X[lbl == l] - X[lbl == l].mean(0)) ** 2).sum() for l in np.unique(lbl))
        return float(1.0 - wit / tot)
    obs = r2(g)
    rng = np.random.default_rng(seed)
    null = np.array([r2(rng.permutation(g)) for _ in range(n_perm)])
    p = float((1 + (null >= obs).sum()) / (n_perm + 1))
    return {"n": int(X.shape[0]), "mice": [str(k) for k in keep], "n_pcs": int(res["keep"]),
            "silhouette": sil, "r2_between_mice": obs, "r2_p": p,
            "r2_null_median": float(np.median(null)),
            "test": "silhouette on mouse labels over the PCs holding 90%% of the variance; "
                    "between-mouse share of the sum of squares with %d label shuffles" % n_perm}


A = run_pca(PA, AANA, "A anatomy, 1.0-9.6 (the first report's window)")
A2 = run_pca(PA, AMATCH, "A* anatomy, the V window's tissue")
B = run_pca(PU, UANA5, "B the V")
MA, MA2, MB = mouse_structure(A), mouse_structure(A2), mouse_structure(B)
print("\nhow much of the IED cloud is WHICH MOUSE (lower is better; A* and B hold the same tissue):")
for nm, M in (("A anatomy", MA), ("A* anatomy", MA2), ("B the V", MB)):
    if M:
        print("  %-11s silhouette %+.3f   between-mouse R2 %.3f (shuffled median %.3f, %s)   n = %d over %d PCs"
              % (nm, M["silhouette"], M["r2_between_mice"], M["r2_null_median"],
                 "P %.4g" % M["r2_p"], M["n"], M["n_pcs"]))

# ------------------------------------------------------------------ what the V axis says about the sinks
I = E[E.kind == "IED"]
D = E[E.kind == "DS"]
print("\nwhere the sinks sit on the V axis (0 = upper blade's DS sink, 1 = lower blade's):")
for nm, q in (("DS", D), ("BT", E[E.kind == "BT"]), ("IED", I)):
    print("  %-4s upper %+.3f [%+.3f, %+.3f] n %3d  |  lower %+.3f [%+.3f, %+.3f] n %3d  |  both blades %3.0f%%"
          % (nm, q.u_up.median(), q.u_up.quantile(.25), q.u_up.quantile(.75), q.u_up.notna().sum(),
             q.u_lo.median(), q.u_lo.quantile(.25), q.u_lo.quantile(.75), q.u_lo.notna().sum(),
             100 * q.both_blades.mean()))

# POOLED OR PER MOUSE -- and the two axes only disagree when it is pooled.
# The IEDs come from five recordings in very unequal numbers (m28 56, m3 7) while the DSs are 80 from each of
# eight, so a pooled median is partly a question about which mice are in it. The first report's pooled anatomy
# numbers (IED lower sink 8.25 against the DS's 8.60) read as a sink a third of a layer inward; on the V axis the
# same events sit on the DS's own sink. Both are computed here, pooled and paired within each recording, so the
# difference between them can be seen rather than argued about.
paired = {}
print("\nIED against that recording's OWN dentate spikes, same mouse, on each axis:")
for axis, col, nm in (("anatomy", "a_up", "upper"), ("anatomy", "a_lo", "lower"),
                      ("V", "u_up", "upper"), ("V", "u_lo", "lower")):
    d, per = [], {}
    for lab in sorted(I.lab.unique()):
        a = I[(I.lab == lab)][col].dropna().to_numpy(float)
        b = D[(D.lab == lab)][col].dropna().to_numpy(float)
        if len(a) >= 3 and len(b) >= 5:
            # Hodges-Lehmann: the median of every IED-minus-DS pair. A median of medians is locked to the grid
            # (0.05 of a layer, 0.02 of a blade) and reads as a flat zero whatever the real shift is.
            hl = float(np.median(a[:, None] - b[None, :]))
            per[lab] = {"n_ied": int(len(a)), "n_ds": int(len(b)), "d": hl}
            d.append(hl)
    d = np.asarray(d, float)
    pooled = float(I[col].median() - D[col].median())
    step = 0.05 if axis == "anatomy" else 0.02
    # Every per-recording shift comes out at zero to the grid's own resolution, so there is nothing for a signed
    # rank test to rank: all five differences are ties. Said as a resolution rather than as a P value.
    nz = int(np.sum(np.abs(d) > step / 2))
    p = float(st.wilcoxon(d).pvalue) if (len(d) >= 5 and nz) else float("nan")
    paired["%s_%s" % (axis, nm)] = {"axis": axis, "blade": nm, "column": col, "pooled_shift": pooled,
                                    "per_mouse": per, "median_shift": float(np.median(d)) if len(d) else float("nan"),
                                    "n_mice": int(len(d)), "n_nonzero": nz, "grid_step": step, "wilcoxon_p": p,
                                    "test": "Hodges-Lehmann shift (median of every IED-minus-DS pair) within each "
                                            "recording; Wilcoxon signed rank over recordings where any is non-zero"}
    print("  %-8s %-6s blade   pooled %+.3f   |   within each recording %+.3f over %d mice, %d of them away from "
          "zero by more than the grid (%.2f)"
          % (axis, nm, pooled, np.median(d) if len(d) else float("nan"), len(d), nz, step))

print("\nand by detector, IEDs only (Incisor found it, or Doppler alone):")
A_i, A_d = I[I.inc == True], I[I.inc == False]                                        # noqa: E712
for nm, q in (("found by Incisor", A_i), ("Doppler only", A_d)):
    print("  %-18s n %3d  upper %+.3f  lower %+.3f  both blades %3.0f%%  CA1 %3.0f%%"
          % (nm, len(q), q.u_up.median(), q.u_lo.median(), 100 * q.both_blades.mean(), 100 * q.has_ca1.mean()))
det = {}
for flag, nm in (("has_ca1", "a sink in CA1 as well"), ("both_blades", "a sink in each blade")):
    tab = [[int(A_i[flag].sum()), int((~A_i[flag]).sum())], [int(A_d[flag].sum()), int((~A_d[flag]).sum())]]
    odds, p = st.fisher_exact(tab)
    det[flag] = {"what": nm, "incisor": tab[0], "doppler_only": tab[1], "odds_ratio": float(odds), "p": float(p),
                 "test": "Fisher exact, IEDs Incisor found against the ones only Doppler found"}
    print("  %-22s Incisor %3d/%3d  vs  Doppler-only %3d/%3d   Fisher P %.3g"
          % (nm, tab[0][0], len(A_i), tab[1][0], len(A_d), p))
# ... and the same split WITHIN the mouse that carries most of the misses, so it is not just which mouse
m28 = I[I.lab == "m28"]
if len(m28) > 10:
    a, b = m28[m28.inc == True], m28[m28.inc == False]                                # noqa: E712
    tab = [[int(a.has_ca1.sum()), int((~a.has_ca1).sum())], [int(b.has_ca1.sum()), int((~b.has_ca1).sum())]]
    odds, p = st.fisher_exact(tab)
    det["has_ca1_m28"] = {"what": "a sink in CA1 as well, within m28 alone", "incisor": tab[0],
                          "doppler_only": tab[1], "odds_ratio": float(odds), "p": float(p),
                          "test": "Fisher exact within m28, which carries 22 of the 34 misses"}
    print("  %-22s within m28 alone: Incisor %d/%d vs Doppler-only %d/%d   Fisher P %.3g"
          % ("", tab[0][0], len(a), tab[1][0], len(b), p))

# ------------------------------------------------------------------ save
np.savez_compressed(
    os.path.join(DATA, "iv1.npz"),
    agrid=AGRID, ugrid=UGRID, aana=AANA, amatch=AMATCH, uana=UANA, uana5=UANA5,
    pa=PA.astype(np.float32), pu=PU.astype(np.float32),
    raster=np.array(RAS, np.float32), volt=np.array(VOL, np.float32), t_ms=t_ms,
    a_scores=A["scores"].astype(np.float32), a_comps=A["comps"].astype(np.float32), a_evr=A["evr"],
    a_mean=A["mean"].astype(np.float32), a_fit=A["fit"],
    a2_scores=A2["scores"].astype(np.float32), a2_comps=A2["comps"].astype(np.float32), a2_evr=A2["evr"],
    a2_mean=A2["mean"].astype(np.float32), a2_fit=A2["fit"],
    b_scores=B["scores"].astype(np.float32), b_comps=B["comps"].astype(np.float32), b_evr=B["evr"],
    b_mean=B["mean"].astype(np.float32), b_fit=B["fit"])
E.to_pickle(os.path.join(DATA, "iv1_events.pkl"))
json.dump({"marks": marks, "labs": LABS, "ied_plus": IED_PLUS,
           "present": PRESENT, "lobe": LOBE, "sink_gap": SINK_GAP, "peak_ms": PEAK_MS,
           "u_window_all": [float(UGRID[UANA].min()), float(UGRID[UANA].max())],
           "u_window_ied_plus": list(U_WIN),
           "anatomy_window_matched": [float(amatch_lo), float(amatch_hi)],
           "anatomy_window_first_report": [1.0, 9.6],
           "paired_shifts": paired, "label_gap": lab_gap, "by_detector": det, "ca1_u": ca1_u,
           "pca": {"A": {"evr": A["evr"].tolist(), "keep": A["keep"], "n_fit": int(A["fit"].sum())},
                   "A2": {"evr": A2["evr"].tolist(), "keep": A2["keep"], "n_fit": int(A2["fit"].sum())},
                   "B": {"evr": B["evr"].tolist(), "keep": B["keep"], "n_fit": int(B["fit"].sum())}},
           "mouse_structure": {"A": MA, "A2": MA2, "B": MB},
           "n": {k: int(v) for k, v in E.kind.value_counts().items()},
           "ied_by_origin": {str(k): int(v) for k, v in E[E.kind == "IED"].origin.value_counts(dropna=False).items()}},
          open(os.path.join(DATA, "iv1.json"), "w"), indent=1, default=str)
print("\nsaved data/iv1.*")
