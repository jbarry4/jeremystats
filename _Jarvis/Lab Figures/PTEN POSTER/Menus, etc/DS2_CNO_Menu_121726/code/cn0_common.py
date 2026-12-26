"""CNO 0 (12-17). The pieces the CNO round shares: the CNO recordings of the same mice as the final report, their
battery records, the dentate band carried over from each mouse's baseline, and Root Canal's fast power per event.

Nothing here writes. Import it, do not run it.

    import cn0_common as N
    N.R["m26"]            # the CNO recording's battery record (dsdata.Rec), as sigcommon.R is for the baseline
    N.BASE["m26"]         # the same mouse's baseline record (the final report's recording)
    N.rows(N.R["m26"])    # its dentate band: the baseline's Sextant rows carried over (see below)
    N.hf("m26")           # Root Canal fast power (dB) per CNO event, matched to the battery's events by time

The CNO battery (the PTEN CNO supplement, 2026-11-29) is the Halo set of the 13 Locked CNO recordings, built on the
VACC and kept out of git in %LOCALAPPDATA%/Jarvis/cno_battery (ds_v6.pkl, meta.json). The two recordings that are not
part of any test are dropped here as they are there: m59's second CNO session (m59s11) and m6 (excluded by the lab).

Dentate band. The CNO recordings have no Sextant placement (Seahorse holds one for each baseline recording only), and
Sextant's rows set where the ICA looks. Each CNO recording therefore uses the battery's own analysed band for that
recording, padded by 6 contacts the way sigcommon.dentate_rows pads Sextant's layers; rows() says what that costs.

In CNO, High KO = IED+ and Low KO = IED- (the same mice): m1, m3 and m7, the three PTEN mice with no Locked CNO
recording, are the only ones that would have split those groups.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sigcommon as C  # noqa: E402

CNOD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "cno_battery")
MENU = r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN_CNO_Menu_112926"
CTL = ["m26", "m61", "m60", "m59", "m22", "m21", "m2"]
PTEN = ["m8", "m33", "m13", "m28", "m5", "m34"]                 # m1, m3, m7: no Locked CNO recording
LABS = CTL + PTEN
NO_CNO = ["m1", "m3", "m7"]
DROP = ("m59s11", "m6")

_sv = C.dsdata.DATA
C.dsdata.DATA = CNOD
R = {k: v for k, v in C.dsdata.by_lab(C.dsdata.load("v6")).items() if k not in DROP}
C.dsdata.DATA = _sv


def _one_source(r):
    """The battery's own landmark recipe with one change, for a recording it returns nothing for: when the two source
    peaks between the blades give centroids less than half a contact apart, they are one source (the recipe's own
    words: GU and GL are "equal when there is one source between the blades"), so their order is not a reason to give
    up. m61's CNO recording is the only one here: its two peaks land 0.05 contact (1 um) the wrong way round, and
    without this it has no landmarks at all although its mean CSD shows both blades plainly (sinks at rows 32 and 45,
    one source at 38, as in its baseline recording)."""
    m = r.mean_csd_peak
    a, b = r.band
    cut = r.hump_cut_row
    s1 = a + int(np.argmin(m[a:cut]))
    s2 = cut + int(np.argmin(m[cut:b + 1]))
    seg = m[s1:s2 + 1]
    top = float(seg.max())
    pk = [i for i in range(1, seg.size - 1) if seg[i] >= seg[i - 1] and seg[i] >= seg[i + 1] and seg[i] >= 0.25 * top]
    gu, gl = s1 + pk[0], s1 + pk[-1]
    GU, GL = C.dsdata._centroid(m, gu, 0.7), C.dsdata._centroid(m, gl, 0.7)
    assert GU > GL and GU - GL < 0.5, (r.lab, GU, GL)
    GU = GL = (GU + GL) / 2.0
    U, L = C.dsdata._centroid(-m, s1), C.dsdata._centroid(-m, s2)
    zu = next((i for i in range(s1 + 1, s2) if m[i] >= 0), None)
    zl = next((i for i in range(s2 - 1, s1, -1) if m[i] >= 0), None)
    P = C.dsdata.SPACING_UM
    return {"src_rows": list(range(zu, zl + 1)) if zu is not None and zl is not None and zl >= zu else [],
            "U": U, "L": L, "GU": GU, "GL": GL, "rowU": s1, "rowL": s2, "rowGU": gu, "rowGL": gl,
            "sinkU": float(-m[s1]), "sinkL": float(-m[s2]), "source": top, "blade_um": (L - U) * P,
            "gcl_to_sink_upper_um": (GU - U) * P, "gcl_to_sink_lower_um": (L - GL) * P, "source_gap_um": 0.0}


PATCHED = [l for l, r in R.items() if r.landmarks is None]
for _l in PATCHED:
    R[_l].landmarks = _one_source(R[_l])
BASE = C.R
CM = {m["lab"]: m for m in json.load(open(os.path.join(MENU, "code", "cmice.json"), encoding="utf-8"))["mice"]}
META = {m["lab"]: m for m in json.load(open(os.path.join(MENU, "data", "pten_frozen", "battery", "meta.json")))}
KO = {l: float(META[l]["ko"]) for l in LABS}
SUB = {l: META[l]["subgroup"] for l in LABS}


def gap_days(lab):
    """Days between the mouse's baseline recording and its CNO one. 0 = the same day, so the probe never moved; on a
    later day it was pulled and put back, and the two recordings' sink sizes are not the same measurement twice. The
    balance (the upper blade's share) cancels that; the sinks' size does not."""
    import datetime as _dt
    f = "%Y-%m-%d"
    a = _dt.datetime.strptime(CM[lab]["base_key"].split("_")[2], f)
    b = _dt.datetime.strptime(CM[lab]["cno_key"].split("_")[2], f)
    return (b - a).days


GAP = {l: gap_days(l) for l in LABS}


def u_axis(r):
    """Each row's depth on the recording's own axis: 0 = upper blade's mean DS sink, 1 = lower blade's."""
    L = r.landmarks
    return (np.arange(64) - L["U"]) / float(L["L"] - L["U"])


def rows(r, pad=6):
    """The CNO recording's dentate band: the battery's own analysed band for that recording, padded by 6 contacts, as
    sigcommon.dentate_rows pads Sextant's dentate layers. On the 13 baseline recordings, where Sextant's placement
    exists, this stand-in lands 2.5 contacts from it at the top and 0.5 at the bottom on average (carrying the
    baseline's Sextant band over in u was tried first and is much worse: m2 and m8 stretch to nearly the whole
    probe)."""
    lo, hi = r.band
    return np.arange(max(1, lo - pad), min(62, hi + pad) + 1)


_HF = {}


def hf(lab):
    """Root Canal's fast power (240-420 Hz, dB) for every event of the CNO battery record, matched by time (5 ms).
    From the CNO supplement's own Halo run, which holds all 13 mice (its menu battery file does not)."""
    if not _HF:
        sys.path.insert(0, os.path.join(MENU, "code"))
        import cno_lib as L                                       # noqa: E402  (reads the run summaries only)
        L.SNAP = r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\app\GUI_logs\artifacts\snap"   # that laptop's path
        e = L.events("cno", "halo")
        for l in np.unique(e["lab"]):
            m = e["lab"] == l
            _HF[str(l)] = (np.asarray(e["t"], float)[m], np.asarray(e["hf"], float)[m])
    t, v = _HF.get(lab, (np.zeros(0), np.zeros(0)))
    T = np.asarray(R[lab].times_s, float)
    out = np.full(T.size, np.nan)
    if t.size:
        o = np.argsort(t)
        ts, vs = t[o], v[o]
        j = np.clip(np.searchsorted(ts, T), 1, ts.size - 1)
        j = np.where(np.abs(ts[j - 1] - T) <= np.abs(ts[j] - T), j - 1, j)
        ok = np.abs(ts[j] - T) <= 0.005
        out[ok] = vs[j[ok]]
    return out


if __name__ == "__main__":
    print("%-5s %-4s %5s %6s %7s %-11s %-11s %s" % ("lab", "sub", "KO", "DSs", "min", "base rows", "CNO rows", "fast power"))
    for l in LABS:
        r, b = R[l], BASE[l]
        sx, cn = C.dentate_rows(b), rows(r)
        h = hf(l)
        print("%-5s %-4s %4.0f%% %6d %7.1f %3d-%-7d %3d-%-7d %d of %d events" % (
            l, SUB[l], KO[l], r.n, r.dur_min, sx[0], sx[-1], cn[0], cn[-1], np.isfinite(h).sum(), r.n))
