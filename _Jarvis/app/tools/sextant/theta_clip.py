"""A few seconds of strong theta from each placed recording, for Seahorse to play.

    python tools/sextant/theta_clip.py            # every recording in the cohort
    python tools/sextant/theta_clip.py m22 m60

After Sextant has placed the probe, the reveal plays this clip's current
source density down the shank next to the atlas's layers, so the user can
judge the placement by eye (asked 2026-11-28: "a theta CSD raster play out
from a high theta region into the layers and probe so we can tell for
ourselves"). Nothing here is used by the fit.

The clip: the 4 s of Theta Walk with the most theta power (6-10 Hz, the
contact where walking theta is largest), every contact read at 1250 Hz with
1 s either side for the filter, band-passed 4-12 Hz, decimated to 250 Hz.
Its CSD is the same operator Sextant uses (bad and noisy contacts filled by
straight lines, 1-2-1 smoothed, second difference; sink negative). Both the
CSD and the filtered potentials go out as int8 with one scale each.

Written to web/seahorse/sextant/theta/<gid>.json.
"""
import base64
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, APP)

LOGS = os.path.join(APP, "GUI_logs")
CACHE = os.path.join(LOGS, ".cache", "sextant")
OUT = os.path.join(APP, "web", "seahorse", "sextant", "theta")
CLIP_S, PAD_S, FS_OUT = 4.0, 1.0, 250.0


def q8(a):
    a = np.nan_to_num(np.asarray(a, float))
    sc = float(np.percentile(np.abs(a), 99.5)) or 1.0
    v = np.clip(np.round(a / sc * 127), -127, 127).astype(np.int8)
    return base64.b64encode(v.tobytes()).decode("ascii"), sc


def one(rec):
    from scipy import signal
    from backend import stratasteps as st
    from backend.sextant import detectors, evidence as E
    gid = rec["gid"]
    b = st.load(gid)
    rows = E._rows(b)
    ev = E.load(os.path.join(CACHE, gid, "evidence.npz"))
    bad = np.asarray(ev["is_bad"], bool) | detectors.noisy(ev)
    states, how = E._states(LOGS, gid, b, sorted({k + 1 for k in range(E.N) if bad[k]}))
    mk = st.masks(b, states, {})
    th = np.where(bad, np.nan, ev["c_theta"])
    k_th = int(np.nanargmax(th))
    r_th = rows[k_th]
    P = np.asarray(b.power[r_th, :, st.BAND_INDEX["theta"]], float)
    D = np.asarray(b.power[r_th, :, st.BAND_INDEX["delta"]], float)
    ok = mk["walk"] & b.valid & np.isfinite(P)
    n = int(CLIP_S / st.BIN_S)
    score = np.full(P.size, -np.inf)
    for i in range(P.size - n):
        w = slice(i, i + n)
        if ok[w].all():
            score[i] = np.log(P[w].mean()) + 0.5 * np.log(P[w].mean() / max(D[w].mean(), 1e-12))
    i0 = int(np.argmax(score))
    if not np.isfinite(score[i0]):
        raise RuntimeError("no 4 s of valid Theta Walk")
    lfs = float(b.meta["lfp_fs"])
    t0 = float(b.bin_t[i0])
    s0 = int(round((t0 - PAD_S) * lfs))
    s1 = int(round((t0 + CLIP_S + PAD_S) * lfs))
    s0 = max(0, s0)
    read = [rows[k] for k in range(E.N) if rows[k] >= 0]
    x = b.lfp_rows(read, s0, s1).astype(np.float64)
    sos = signal.butter(3, [4.0 / (lfs / 2), 12.0 / (lfs / 2)], btype="band", output="sos")
    y = signal.sosfiltfilt(sos, x, axis=1)
    dec = int(round(lfs / FS_OUT))
    y = y[:, ::dec]
    pad = int(round(PAD_S * FS_OUT))
    y = y[:, pad:pad + int(CLIP_S * FS_OUT)]
    full = np.full((E.N, y.shape[1]), np.nan)
    j = 0
    for k in range(E.N):
        if rows[k] >= 0:
            full[k] = y[j]
            j += 1
    lfp = full.copy()
    for k in np.flatnonzero(bad):
        lfp[k] = np.nan
    c = E.csd(full, bad)
    c[0] = c[1]
    c[-1] = c[-2]
    csd_b64, csd_sc = q8(c)
    lfp_b64, lfp_sc = q8(np.where(np.isfinite(lfp), lfp, 0.0))
    out = {"gid": gid, "mouse": rec["mouse"], "fs": FS_OUT, "n": int(y.shape[1]), "t0_s": round(t0, 2),
           "band_hz": [4, 12], "theta_contact": k_th + 1, "states": how,
           "bad": [int(k) + 1 for k in np.flatnonzero(bad)],
           "csd": csd_b64, "csd_scale": csd_sc, "lfp": lfp_b64, "lfp_scale_uv": lfp_sc,
           "order": "contact-major: 64 rows of n samples, contact 1 first; int8, value/127*scale; CSD sink negative",
           "what": "the 4 s of Theta Walk with the most theta, 4-12 Hz, 250 Hz"}
    os.makedirs(OUT, exist_ok=True)
    tmp = os.path.join(OUT, gid + ".json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    os.replace(tmp, os.path.join(OUT, gid + ".json"))
    return "%s %s: %.1f-%.1f s, theta contact %d (%s)" % (rec["mouse"], gid, t0, t0 + CLIP_S, k_th + 1, how)


def main(argv):
    from backend import stratasteps as st
    from backend.sextant import cohort
    st.configure(LOGS)
    mice = [a for a in argv if a.startswith("m")]
    recs = cohort.recordings(LOGS, only=set(mice) if mice else None)
    for rec in recs:
        try:
            print(one(rec), flush=True)
        except Exception as e:                       # noqa: BLE001
            print("%s: no clip (%s)" % (rec["mouse"], e), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
