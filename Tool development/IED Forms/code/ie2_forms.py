"""IED FORMS 2 (12-17). Are there kinds of IED? A common anatomical depth axis, then PCA and clustering on what
each IED's current source density looks like across the layers.

  python ie2_forms.py      -> data/ie2_forms.npz, data/ie2_forms.json

The depth axis. Every contact carries StrataScope's label for that recording, so each one can be placed on an axis
that means the same thing in every mouse: CA1 stratum oriens 0, pyramidale 1, radiatum 2, lacunosum-moleculare 3,
then the dentate's upper blade outward-in - outer molecular 4, middle molecular 5, granule layer 6 - the hilus 7,
and the lower blade back out - granule layer 8, middle molecular 9, outer molecular 10. Inside a label's run of
contacts the position is spread evenly, so a mouse with six granule-layer contacts and one with three both span one
unit. Profiles are read onto a common 0.05-unit grid; a region a recording does not label is left to the
interpolation between its neighbours.

Per event: the CSD (second difference across contacts, bad contacts filled first) averaged over +-3 ms of the event's
own peak. Shapes are compared after dividing by each event's own largest |CSD|, so the question is where the sinks
and sources are, not how big the event is.

Named measures, so a cluster can be described and not only numbered:
  up_sink, lo_sink   the deepest sink in each blade's molecular layers (upper 3.5-6, lower 8-10.5), as a share of
                     the event's largest |CSD|
  both_blades        both blades' sinks at least BOTH_FRAC of the event's largest - the "DS-like, two-sink" pattern
  ca1_sink           the deepest sink in CA1 (0-3.5), same share
  ca1_led            CA1's deepest sink comes at least LEAD_MS before the dentate's
  ds2_cos            cosine between this event's profile and the same mouse's average sampled DS, on the same grid
  hil_source         the largest source in the hilus (6.5-7.5)
PCA runs on the normalised profiles of the IEDs alone; DSs and borderline transients are projected into the same
space afterwards, so they can be drawn in it without shaping it. Clusters: k-means over the PCs that hold 90% of
the variance, k chosen by the best mean silhouette over k = 2..6.
"""
import json
import os
import sys

import numpy as np
from scipy import stats as st
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ied_forms")
LABS = ["m13", "m28", "m5", "m34", "m3", "m1", "m26", "m6"]
IED_PLUS = ["m13", "m28", "m5", "m34", "m3"]
ORDER = ["ca1_so", "ca1_sp", "ca1_rad", "ca1_sr", "ca1_slm", "dg_oml1", "dg_mml1", "dg_gcl1", "hil", "dg_gcl2",
         "dg_mml2", "dg_oml2"]
POS = {"ca1_so": 0, "ca1_sp": 1, "ca1_rad": 2, "ca1_sr": 2, "ca1_slm": 3, "dg_oml1": 4, "dg_mml1": 5, "dg_gcl1": 6,
       "hil": 7, "dg_gcl2": 8, "dg_mml2": 9, "dg_oml2": 10}
GRID = np.round(np.arange(0.0, 10.001, 0.05), 3)
# every recording labels CA1 pyramidale down to the lower blade's outer molecular layer; that shared
# stretch is what the shapes are compared on (m6, the one recording that stops short, only has one IED)
ANA = (GRID >= 1.0) & (GRID <= 9.6)
UP = (3.5, 6.0)                      # upper blade's molecular layers
LO = (8.0, 10.5)                     # lower blade's molecular layers
CA1 = (1.0, 3.5)
HIL = (6.5, 7.5)
PRESENT = 0.15                       # a band counts as having a sink at all at this share of the event's largest
TOL = 0.6                            # ... and it is "in the DS's place" within this much of the layer axis
FLOOR = 0.12                         # the smallest spread a mouse's own DSs are credited with (layer units)
BOTH_FRAC = PRESENT                  # kept for the CA1 flag and the older wording
LEAD_MS = 2.0
PEAK_MS = 3.0


def axis_of(labels):
    """each contact -> its anatomical coordinate; a contact whose label is not in the list gets nan."""
    runs, items = [], sorted((int(k), v) for k, v in labels.items())
    nums = [n for n, _ in items]
    labs = [v for _, v in items]
    i = 0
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
        p = POS[name]
        n = b - a + 1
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
        lo = good[good < b]
        hi = good[good > b]
        if lo.size and hi.size:
            a, c = lo[-1], hi[0]
            w = (b - a) / (c - a)
            V[:, b] = (1 - w) * V[:, a] + w * V[:, c]
        elif lo.size:
            V[:, b] = V[:, lo[-1]]
        elif hi.size:
            V[:, b] = V[:, hi[0]]
    return V


def to_grid(prof, xs):
    """one profile (per contact) onto the common axis."""
    m = np.isfinite(xs) & np.isfinite(prof)
    if m.sum() < 5:
        return np.full(GRID.size, np.nan)
    o = np.argsort(xs[m])
    return np.interp(GRID, xs[m][o], prof[m][o], left=np.nan, right=np.nan)


def band_stat(p, lo_hi, want="sink"):
    s = (GRID >= lo_hi[0]) & (GRID <= lo_hi[1])
    q = p[s]
    q = q[np.isfinite(q)]
    if not q.size:
        return np.nan, np.nan
    i = int(np.argmin(q)) if want == "sink" else int(np.argmax(q))
    return float(q[i]), float(GRID[s][np.isfinite(p[s])][i])


LAYERS = json.load(open(os.path.join(DATA, "layers.json")))
rows, prof_all, raster_all, volt_all = [], [], [], []
for lab in LABS:
    f = os.path.join(READS, "%s.npz" % lab)
    if not os.path.isfile(f):
        print("no reads for", lab)
        continue
    z = np.load(f, allow_pickle=True)                                  # the class column can hold None
    nums = list(z["nums"])
    xs = axis_of(LAYERS[lab]["labels"])
    xcon = np.array([xs.get(int(n), np.nan) for n in nums], float)
    bad = [nums.index(int(b)) for b in z["bad"] if int(b) in nums]
    V = fill_bad(z["band"], bad)
    C = csd(V)
    fs = float(z["fs"])
    t_ms = (np.arange(V.shape[2]) - V.shape[2] // 2) / fs * 1000.0
    pk = np.abs(t_ms) <= PEAK_MS
    at0 = C[:, :, pk].mean(axis=2)
    kinds = z["kind"].astype(str)
    # the mouse's own average sampled DS, for the cosine
    ds_prof = to_grid(np.nanmean(at0[kinds == "DS"], axis=0), xcon) if (kinds == "DS").any() else None
    for e in range(V.shape[0]):
        p = to_grid(at0[e], xcon)
        big = np.nanmax(np.abs(p))
        if not np.isfinite(big) or big <= 0:
            continue
        pn = p / big
        up_s, up_at = band_stat(pn, UP)
        lo_s, lo_at = band_stat(pn, LO)
        c1_s, c1_at = band_stat(pn, CA1)
        hil_v, _ = band_stat(pn, HIL, "source")
        # when each region's sink happens, on the event's own clock
        def when(lo_hi):
            s = (xcon >= lo_hi[0]) & (xcon <= lo_hi[1]) & np.isfinite(xcon)
            if s.sum() < 2:
                return np.nan
            q = C[e][s]
            k = np.unravel_index(np.nanargmin(q), q.shape)
            return float(t_ms[k[1]])
        cos = np.nan
        if ds_prof is not None:
            m = np.isfinite(pn) & np.isfinite(ds_prof) & ANA
            if m.sum() > 20:
                a, b = pn[m], ds_prof[m] / max(np.nanmax(np.abs(ds_prof)), 1e-9)
                cos = float(a @ b / max(np.linalg.norm(a) * np.linalg.norm(b), 1e-9))
        rows.append(dict(lab=lab, kind=kinds[e], cls=str(z["cls"][e]), t=float(z["stamp_s"][e]),
                         amp=float(z["amp"][e]), hf=float(z["hf"][e]), hw=float(z["hw"][e]),
                         offset_ms=float(z["offset_ms"][e]), big=float(big),
                         up_sink=-up_s, lo_sink=-lo_s, ca1_sink=-c1_s, hil_source=hil_v, up_at=up_at, lo_at=lo_at,
                         ca1_at=c1_at, ds2_cos=cos, t_up=when(UP), t_lo=when(LO), t_ca1=when(CA1)))
        prof_all.append(pn)
        raster_all.append((C[e] / big).astype(np.float32))
        volt_all.append((V[e] / max(np.nanmax(np.abs(V[e])), 1e-9)).astype(np.float32))
    print("%-4s %3d events (%s)" % (lab, (kinds.size), dict(zip(*np.unique(kinds, return_counts=True)))), flush=True)

import pandas as pd  # noqa: E402
E = pd.DataFrame(rows)
P = np.array(prof_all, float)

# ---------------------------------------------------------------- WHERE the sinks are (12-17, the lab's framing)
# "the question is not how much sink but where: if the sinks are in a similar place then we can classify it as
# DS-like, as in it came from the same place a DS would, even if the waveform does not match."
# A band counts as having a sink at all at PRESENT of the event's own largest current - a low bar on purpose, since
# size is not the question - and the sink's PLACE is then compared with where that same mouse's dentate spikes put
# theirs, in units of the layer axis (1.0 = one named layer).
E["has_up"] = E.up_sink >= PRESENT
E["has_lo"] = E.lo_sink >= PRESENT
E["has_ca1"] = E.ca1_sink >= PRESENT
ref = {}
for lab in E.lab.unique():
    d = E[(E.lab == lab) & (E.kind == "DS")]
    ref[lab] = (float(np.nanmedian(d.up_at)) if len(d) else np.nan,
                float(np.nanmedian(d.lo_at)) if len(d) else np.nan)
E["ds_up_at"] = E.lab.map(lambda l: ref[l][0])
E["ds_lo_at"] = E.lab.map(lambda l: ref[l][1])
E["d_up"] = E.up_at - E.ds_up_at
E["d_lo"] = E.lo_at - E.ds_lo_at
E.loc[~E.has_up, "d_up"] = np.nan
E.loc[~E.has_lo, "d_lo"] = np.nan
# how tight "the same place" is comes from the mouse's own dentate spikes: three times the spread of where ITS DSs
# put that blade's sink (robust spread, with a floor of FLOOR layer units so a mouse whose DSs all land on one grid
# point does not get an impossible bar), capped at TOL so no mouse can be given a licence to call anything DS-placed.
def _spread(v):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    if v.size < 5:
        return TOL / 3.0
    return float(max(1.4826 * np.median(np.abs(v - np.median(v))), FLOOR))


E["sd_up"] = E.lab.map({l: _spread(E[(E.lab == l) & (E.kind == "DS")].d_up) for l in E.lab.unique()})
E["sd_lo"] = E.lab.map({l: _spread(E[(E.lab == l) & (E.kind == "DS")].d_lo) for l in E.lab.unique()})
E["z_up"] = E.d_up / E.sd_up
E["z_lo"] = E.d_lo / E.sd_lo
E["place_up"] = E.has_up & (E.z_up.abs() <= 3.0) & (E.d_up.abs() <= TOL)
E["place_lo"] = E.has_lo & (E.z_lo.abs() <= 3.0) & (E.d_lo.abs() <= TOL)
E["ds_placed"] = E.place_up & E.place_lo


def pattern(r):
    """where this event's sinks are, in words: the only description the lab asked for."""
    bits = []
    if r.has_ca1:
        bits.append("CA1")
    if r.has_up:
        bits.append("upper" + ("" if r.place_up else "*"))
    if r.has_lo:
        bits.append("lower" + ("" if r.place_lo else "*"))
    return " + ".join(bits) if bits else "neither blade"


def form_of(r):
    if r.ds_placed:
        return "DS-placed + CA1" if r.has_ca1 else "DS-placed"
    if r.has_up and r.has_lo:
        return "both blades, displaced"
    if r.has_up or r.has_lo:
        return "one blade only"
    return "neither blade"


E["pattern"] = E.apply(pattern, axis=1)
E["named"] = E.apply(form_of, axis=1)
E["both_blades"] = E.has_up & E.has_lo
E["ca1_involved"] = E.has_ca1
E["ca1_leads"] = E.t_ca1 <= E[["t_up", "t_lo"]].min(axis=1) - LEAD_MS
print("\n%d events on the grid: %s" % (len(E), dict(E.kind.value_counts())))

# ---------------------------------------------------------------- PCA on the IEDs, everything else projected in
ok = np.isfinite(P[:, ANA]).all(axis=1)
ied = ok & (E.kind == "IED").to_numpy()
X = P[np.ix_(ied, ANA)]
mu = X.mean(axis=0)
pca = PCA(n_components=min(10, X.shape[0] - 1)).fit(X - mu)
S_ied = pca.transform(X - mu)
S_all = np.full((len(E), S_ied.shape[1]), np.nan)
S_all[ok] = pca.transform(P[np.ix_(ok, ANA)] - mu)
keep = int(np.searchsorted(np.cumsum(pca.explained_variance_ratio_), 0.90) + 1)
best = None
for k in range(2, 7):
    if X.shape[0] <= k + 1:
        break
    km = KMeans(k, n_init=50, random_state=0).fit(S_ied[:, :keep])
    sc = silhouette_score(S_ied[:, :keep], km.labels_)
    print("k = %d  silhouette %.3f  sizes %s" % (k, sc, np.bincount(km.labels_).tolist()))
    if best is None or sc > best[0]:
        best = (sc, k, km)
sil, K, km = best
lab_ied = km.labels_
# order the clusters by how often their events sit in the DS's own places, so form 1 is always the most DS-placed
plc = [np.nanmean(E.ds_placed.to_numpy()[ied][lab_ied == c]) for c in range(K)]
order = np.argsort(plc)[::-1]
remap = {int(c): int(i) for i, c in enumerate(order)}
E["form"] = -1
E.loc[np.flatnonzero(ied), "form"] = [remap[int(c)] for c in lab_ied]
print("\nbest k = %d (silhouette %.3f); forms, most DS-placed first: %s" % (K, sil, np.bincount(E.form[E.form >= 0])))

# ---------------------------------------------------------------- where the sinks are: the named answer
I = E[E.kind == "IED"]
print("\nWHERE the sinks sit (the question the lab asked), IEDs:")
print("  in the DS's own places, both blades : %3d of %3d (%.0f%%)" % (I.ds_placed.sum(), len(I),
                                                                      100 * I.ds_placed.mean()))
print("  a sink in each blade at all        : %3d (%.0f%%)" % (I.both_blades.sum(), 100 * I.both_blades.mean()))
print("  CA1 as well                        : %3d (%.0f%%)" % (I.has_ca1.sum(), 100 * I.has_ca1.mean()))
print("\n  %-24s %5s %5s %5s" % ("named form", "IED", "DS", "BT"))
for nm in ("DS-placed", "DS-placed + CA1", "both blades, displaced", "one blade only", "neither blade"):
    print("  %-24s %5d %5d %5d" % (nm, (I.named == nm).sum(), (E[E.kind == "DS"].named == nm).sum(),
                                   (E[E.kind == "BT"].named == nm).sum()))
print("\n  where each blade's sink sits against that mouse's own DS (layer units, + is outward):")
for nm, col in (("upper blade", "d_up"), ("lower blade", "d_lo")):
    q = I[col].dropna()
    r = E[E.kind == "DS"][col].dropna()
    print("    %-12s IED median %+.2f (IQR %+.2f to %+.2f, n %d) | DS median %+.2f (IQR %+.2f to %+.2f)" % (
        nm, q.median(), q.quantile(.25), q.quantile(.75), len(q), r.median(), r.quantile(.25), r.quantile(.75)))
print("\n  the patterns seen, IEDs:")
for pat, n in I.pattern.value_counts().items():
    mice = ", ".join("%s %d" % (k, v) for k, v in I[I.pattern == pat].lab.value_counts().items())
    print("    %-28s %3d  (%s)" % (pat, n, mice))
print("  (* marks a sink that is in that band but not where this mouse's DSs put theirs)")
print("\n  where the sinks actually sit on the layer axis (median, 4 = outer molecular, 5 = middle, 6 = granule):")
for k_ in ("DS", "BT", "IED"):
    q = E[E.kind == k_]
    print("    %-4s upper %.2f (spread %.2f) | lower %.2f (spread %.2f)" % (
        k_, q.up_at.median(), q.up_at.std(), q.lo_at.median(), q.lo_at.std()))

np.savez_compressed(os.path.join(DATA, "ie2_forms.npz"), grid=GRID, prof=P.astype(np.float32),
                    raster=np.array(raster_all, np.float32), volt=np.array(volt_all, np.float32),
                    scores=S_all.astype(np.float32), comps=pca.components_.astype(np.float32),
                    evr=pca.explained_variance_ratio_, mean=mu.astype(np.float32),
                    t_ms=(np.arange(raster_all[0].shape[1]) - raster_all[0].shape[1] // 2) / 2000.0 * 1000.0)
E.to_pickle(os.path.join(DATA, "ie2_events.pkl"))
js = dict(k=int(K), silhouette=float(sil), keep=int(keep), evr=pca.explained_variance_ratio_.tolist(),
          present=PRESENT, tol=TOL, both_frac=BOTH_FRAC, lead_ms=LEAD_MS, labs=LABS,
          named={nm: dict(IED=int(((E.kind == "IED") & (E.named == nm)).sum()),
                          DS=int(((E.kind == "DS") & (E.named == nm)).sum()),
                          BT=int(((E.kind == "BT") & (E.named == nm)).sum()))
                 for nm in E.named.unique()},
          patterns={str(k_): int(v_) for k_, v_ in E[E.kind == "IED"].pattern.value_counts().items()},
          ds_placed={k_: float(v_) for k_, v_ in E.groupby("kind").ds_placed.mean().items()},
          forms={int(c): dict(n=int((E.form == c).sum()),
                              mice={k: int(v) for k, v in E[E.form == c].lab.value_counts().items()},
                              both_blades=float(E[E.form == c].both_blades.mean()),
                              ca1_involved=float(E[E.form == c].ca1_involved.mean()),
                              ca1_leads=float(E[E.form == c].ca1_leads.mean()),
                              ds2_cos=float(E[E.form == c].ds2_cos.mean()),
                              ds_placed=float(E[E.form == c].ds_placed.mean()),
                              d_up=float(E[E.form == c].d_up.median()),
                              d_lo=float(E[E.form == c].d_lo.median()),
                              patterns={str(k_): int(v_) for k_, v_ in E[E.form == c].pattern.value_counts().items()},
                              up_sink=float(E[E.form == c].up_sink.mean()),
                              lo_sink=float(E[E.form == c].lo_sink.mean()),
                              ca1_sink=float(E[E.form == c].ca1_sink.mean()),
                              amp=float(E[E.form == c].amp.median()),
                              hf=float(E[E.form == c].hf.median()),
                              hw=float(E[E.form == c].hw.median())) for c in range(K)})
json.dump(js, open(os.path.join(DATA, "ie2_forms.json"), "w"), indent=1)

print("\n%-8s %4s %-24s %9s %7s %7s %7s" % ("k-means", "n", "mice", "DS-placed", "CA1", "CA1 1st", "amp uV"))
for c in range(K):
    d = js["forms"][c]
    print("%-8d %4d %-24s %8.0f%% %6.0f%% %6.0f%% %7.0f" % (
        c + 1, d["n"], ", ".join("%s %d" % (k, v) for k, v in list(d["mice"].items())[:4]),
        100 * d["ds_placed"], 100 * d["ca1_involved"], 100 * d["ca1_leads"], d["amp"]))
for kind in ("DS", "BT"):
    q = E[E.kind == kind]
    print("%-8s %4d %-24s %8.0f%% %6.0f%% %6.0f%% %7.0f" % (
        kind, len(q), "", 100 * q.ds_placed.mean(), 100 * q.ca1_involved.mean(), 100 * q.ca1_leads.mean(),
        q.amp.median()))
print("\nsaved data/ie2_forms.*")
