"""The four-border data, in the shapes the story menu draws from (2026-11-29). Light: numpy on a few MB made on the VACC.

Every event of the pool was read once with contacts 42 and 43 rebuilt; a border only decides what each event is called. The layers
(each blade's granule-layer source and main sink) are set once per recording on the Direct PTEN border's DS and held for every
border, so a border changes which events count, never where the layers are.

  import b4data as BD
  BD.spill("tight")  -> {lab: {...}}, v grid       (spill_stats.table's shape)
  BD.rc("tight")     -> {lab, kind, amp, hf, hw}  (every event; kind DS / BT / IED / outside under that border)
  BD.evar("tight")   -> {"<lab>|<band>_<window>": DS values}
  BD.depth("tight")  -> {(band, depth): {lab: median over the border's DS}}
  BD.tf()            -> the Tight border's time-frequency file (tf_reduce_mask.py)
"""
import json
import os
import sys
import types as _types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "story"))
sys.path.insert(0, os.path.join(HERE, "..", "battery"))
import dsdata  # noqa: E402
import spill_stats as SS  # noqa: E402

DATA = os.environ.get("KB4_DATA", os.path.join(HERE, "..", "..", "story", "data", "b4"))
KEYS = {"pten": "1_direct_pten", "curated": "2_curated", "tight": "3_tight", "optimized": "4_optimized"}
NAMES = {"pten": "Direct PTEN border", "curated": "Curated KCNT1 border", "tight": "Tight KCNT1 border",
         "optimized": "Optimized search border"}
KIND = {"ds": "DS", "halo_ds": "DS", "both": "BT", "halo_amb": "BT", "pspike": "IED", "halo_pspike": "IED", "neither": "outside",
        "none": "outside"}
VG = np.linspace(-0.6, 2.4, 61)
I14 = int(np.argmin(np.abs(VG - 1.4)))
_C = {}


def match(tp, to, tol=0.005):
    if to.size == 0:
        return np.full(tp.size, -1)
    o = np.argsort(to)
    ts = to[o]
    j = np.clip(np.searchsorted(ts, tp), 1, max(1, ts.size - 1))
    j0, j1 = np.clip(j - 1, 0, ts.size - 1), np.clip(j, 0, ts.size - 1)
    jj = np.where(np.abs(ts[j0] - tp) <= np.abs(ts[j1] - tp), j0, j1)
    return np.where(np.abs(ts[jj] - tp) <= tol, o[jj], -1)


def borders():
    if "B" not in _C:
        _C["B"] = json.load(open(os.path.join(DATA, "borders4.json")))
    return _C["B"]


def events():
    if "E" not in _C:
        E = borders()["events"]
        _C["E"] = {"lab": np.array(E["lab"]), "t": np.array(E["t"], float), "amp": np.array(E["amp"], float),
                   "hf": np.array(E["hf"], float), "hw": np.array(E["hw"], float), "wt_dist": np.array(E["wt_dist"], float)}
    return _C["E"]


def classes(b):
    return np.array(borders()["borders"][KEYS[b]]["cls"])


def kind(b):
    return np.array([KIND.get(c, "outside") for c in classes(b)])


def ds_mask(b):
    return kind(b) == "DS"


def rc(b):
    E = events()
    return {"lab": E["lab"], "kind": kind(b), "amp": E["amp"], "hf": E["hf"], "hw": E["hw"]}


def _profiles():
    """Every event's CSD at the DS peak on each blade's folded axis v, with the layers held (set on the Direct PTEN DS)."""
    if "P" in _C:
        return _C["P"]
    E = events()
    Z = np.load(os.path.join(DATA, "csd_all.npz"))
    ds1 = ds_mask("pten")
    U = np.full((E["t"].size, VG.size), np.nan)
    L = np.full((E["t"].size, VG.size), np.nan)
    layers = {}
    for l in sorted(set(E["lab"])):
        if l + "|csd_peak" not in Z.files:
            continue
        X = np.asarray(Z[l + "|csd_peak"], float)
        idx = match(E["t"][E["lab"] == l], Z[l + "|t"])
        cut = int(Z[l + "|cut"][0])
        ns = _types.SimpleNamespace(band=tuple(int(x) for x in Z[l + "|band"]), hump_cut_row=None if cut < 0 else cut)
        rows_ds = idx[ds1[E["lab"] == l] & (idx >= 0)]
        mean = dsdata.fill_bad(np.nanmean(X[rows_ds], axis=0), Z[l + "|bad_rows"].tolist())
        k = dsdata.Rec._landmarks(ns, mean)
        if k is None:
            continue
        layers[l] = k
        rows = np.arange(X.shape[1])
        where = np.where(E["lab"] == l)[0]
        for blade, src, snk, ref, OUTP in (("upper", k["GU"], k["U"], -float(mean[k["rowU"]]), U),
                                           ("lower", k["GL"], k["L"], -float(mean[k["rowL"]]), L)):
            v = (rows - src) / (snk - src)
            o = np.argsort(v)
            for wi, xi in zip(where, idx):
                if xi < 0:
                    continue
                y = X[xi, o]
                ok = np.isfinite(y)
                if ok.sum() > 5:
                    OUTP[wi] = np.interp(VG, v[o][ok], y[ok] / max(ref, 1e-12), left=np.nan, right=np.nan)
    _C["P"] = (U, L, layers)
    return _C["P"]


def types_tight():
    """DS1 = 1, DS2 = 2, DS3 = 3 (0 = none) for every event, from the time-frequency file of the Tight border's DS (ev_tf.py
    carries the every-event dataset's winning classifier's types)."""
    E = events()
    out = np.zeros(E["t"].size, int)
    z = tf()
    for l in sorted(set(E["lab"])):
        if l + "|t" not in z.files:
            continue
        m = np.where(E["lab"] == l)[0]
        j = match(E["t"][m], z[l + "|t"])
        out[m[j >= 0]] = z[l + "|types"][j[j >= 0]]
    return out


def spill(b):
    """spill_stats.table's dict per mouse, on border b's DS."""
    if ("spill", b) in _C:
        return _C[("spill", b)]
    U, L, _k = _profiles()
    E = events()
    ds = ds_mask(b)
    ty = types_tight() if b == "tight" else np.zeros(E["t"].size, int)
    T = {}
    for lab in SS.ORDER + ["m531"]:
        m = ds & (E["lab"] == lab)
        if not m.any():
            continue
        Uu, Ll = U[m], L[m]
        ru, rl = SS.reach(Uu, VG), SS.reach(Ll, VG)
        with np.errstate(all="ignore"):
            both = np.nanmean(np.vstack([ru, rl]), axis=0)
            at14 = np.nanmean(np.vstack([Uu[:, I14], Ll[:, I14]]), axis=0)
            T[lab] = {"n": int(m.sum()), "reach_med": float(np.nanmedian(both)), "reach_upper": float(np.nanmedian(ru)),
                      "reach_lower": float(np.nanmedian(rl)), "share_sink_at_1.4": float(np.nanmean(at14[np.isfinite(at14)] < 0)),
                      "mean_profile": np.nanmean(np.vstack([Uu, Ll]), axis=0), "reach_all": both, "at14": at14, "types": ty[m],
                      "reach_upper_all": ru, "reach_lower_all": rl,
                      "upper_profile": np.nanmean(Uu, axis=0), "lower_profile": np.nanmean(Ll, axis=0)}
    _C[("spill", b)] = (T, VG)
    return T, VG


def evar(b):
    """ev_around.py's per-event after / before values, border b's DS only, under ev_around's own keys."""
    if ("evar", b) in _C:
        return _C[("evar", b)]
    E = events()
    Z = np.load(os.path.join(DATA, "evar_all.npz"))
    ds = ds_mask(b)
    out = {}
    for l in sorted(set(E["lab"])):
        if l + "|t" not in Z.files:
            continue
        m = np.where(ds & (E["lab"] == l))[0]
        j = match(E["t"][m], Z[l + "|t"])
        j = j[j >= 0]
        for k in Z.files:
            if k.startswith(l + "|") and k != l + "|t":
                out[k] = Z[k][j]
        out[l + "|t"] = Z[l + "|t"][j]
    _C[("evar", b)] = out
    return out


DEPTHS = [("shank", "Whole shank"), ("u-1.5_-1.0", "u −1.5 to −1"), ("u-1.0_-0.5", "u −1 to −0.5"), ("u-0.5_+0.0", "u −0.5 to 0"),
          ("u+0.0_+0.5", "u 0 to 0.5"), ("u+0.5_+1.0", "u 0.5 to 1"), ("u+1.0_+1.5", "u 1 to 1.5")]
BANDS7 = ["d14", "th", "b15", "g30", "g60", "rip", "mua"]


def depth(b):
    """{(band, depth): {lab: median over border b's DS of log2(after / before)}} at each depth bin (ev_depth.py)."""
    if ("depth", b) in _C:
        return _C[("depth", b)]
    E = events()
    Z = np.load(os.path.join(DATA, "depth_all.npz"))
    ds = ds_mask(b)
    out = {}
    for l in sorted(set(E["lab"])):
        if l + "|t" not in Z.files:
            continue
        m = np.where(ds & (E["lab"] == l))[0]
        j = match(E["t"][m], Z[l + "|t"])
        j = j[j >= 0]
        for bn in BANDS7:
            for dk, _w in DEPTHS:
                k2 = "%s|%s|%s" % (l, bn, dk)                # ev_depth.py's names: 'shank', 'u-1.5_-1.0', ..., 'u+1.0_+1.5'
                if k2 in Z.files and j.size:
                    out.setdefault((bn, dk), {})[l] = float(np.nanmedian(Z[k2][j]))
    _C[("depth", b)] = out
    return out


REGIONS = [("shank", "Whole shank"), ("beyond_upper", "Beyond the upper blade's sink"),
           ("upper_ml", "Upper blade: sink to granule layer"), ("hilus", "Hilus, between the granule layers"),
           ("lower_ml", "Lower blade: granule layer to sink"), ("beyond_lower", "Beyond the lower blade's sink")]


def depth2(b):
    """{(band, region): {lab: median over border b's DS of log2(after / before)}} in anatomical depth bands (ev_depth2.py)."""
    if ("depth2", b) in _C:
        return _C[("depth2", b)]
    E = events()
    Z = np.load(os.path.join(DATA, "depth2_all.npz"))
    ds = ds_mask(b)
    out = {}
    for l in sorted(set(E["lab"])):
        if l + "|t" not in Z.files:
            continue
        m = np.where(ds & (E["lab"] == l))[0]
        j = match(E["t"][m], Z[l + "|t"])
        j = j[j >= 0]
        for bn in BANDS7:
            for rk, _w in REGIONS:
                k2 = "%s|%s|%s" % (l, bn, rk)
                if k2 in Z.files and j.size:
                    out.setdefault((bn, rk), {})[l] = float(np.nanmedian(Z[k2][j]))
    _C[("depth2", b)] = out
    return out


def um_per_unit():
    """The granule-layer-to-main-sink distance (one unit of the blade depth) in microns, each blade of each tested recording,
    from the held layers: (median, min, max)."""
    sp = float(getattr(dsdata, "SPACING_UM", 20.0))
    _U, _L, layers = _profiles()
    d = []
    for l, k in layers.items():
        if l == "m531":
            continue
        d += [(k["GU"] - k["U"]) * sp, (k["L"] - k["GL"]) * sp]
    d = np.array(d)
    return float(np.median(d)), float(d.min()), float(d.max())


def tf():
    if "tf" not in _C:
        _C["tf"] = np.load(os.path.join(DATA, "tf_tight.npz"))
    return _C["tf"]


def sweep_tight_rule():
    """The Tight rule at every border size: the hand-sorted IEDs ranked by distance from the WT DS, the border drawn from the k
    farthest; rows {k, WT/Het/Hom: (BT %, IED %)} from the search's record."""
    rows = []
    for r in borders()["search"]["wt_distance"]:
        parts = r["line"].split("|")
        d = {}
        for p in parts:
            w = p.split()
            d[w[0]] = (float(w[2].rstrip("%")), float(w[4].rstrip("%")))
        rows.append({"k": r["k"], **d})
    return rows


def results():
    if "R" not in _C:
        _C["R"] = json.load(open(os.path.join(DATA, "b4_results.json")))
    return _C["R"]
