"""PTEN CNO supplement, step 4 (VACC): the Jeremy menu's 2 kHz reads, for every CNO event.

Exactly the settings of the menu's m2_extract.py / m10_reads_all.py (Jarvis's X-ray reader, 2 kHz, +-100 ms, the
5-100 Hz band and the notched broadband, each window centred on the event's DS-band |CSD| peak within +-20 ms of the
stamp, 20 um per contact), so the CNO and baseline frequency measures come out of one pipeline. Every Root Canal event of
the CNO Halo run is read (DS, BT, IED class and outside both), for every mouse.

  ./py c4_reads.py <lab> [<lab> ...]

Writes /gpfs2/scratch/sakhava1/pten_cno/menu/reads/<lab>.npz. Nothing is written inside Jarvis.
"""
import os
import sys
import time

import cpatch as V

A = V.A
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from backend import dspca  # noqa: E402

W = "/gpfs2/scratch/sakhava1/pten_cno"
OUT = os.path.join(W, "menu", "reads")
os.makedirs(OUT, exist_ok=True)
KIND = {"ds": "DS", "halo_ds": "DS", "both": "TZ", "halo_amb": "TZ", "pspike": "IED", "halo_pspike": "IED", "neither": "far"}
ENTRY = {m["lab"]: m["entry"] for m in V.CM}
rc = pd.read_pickle(os.path.join(W, "data", "rc_cno_events.pkl"))
rc = rc[rc.wf == "halo"].copy()
rc["kind"] = rc["cls"].map(KIND).fillna("none")

for lab in sys.argv[1:]:
    t0 = time.time()
    ev = rc[rc.lab == lab].copy()
    ev = ev[np.isfinite(ev.t.astype(float))]
    if ev.empty:
        print(lab, "nothing to read", flush=True)
        continue
    rec = A.BANK.get(ENTRY[lab])
    sess, _row = A._braces_session(rec)
    chans = A._braces_channels(sess)
    p = A._dspca_params({"lfp_fs": 2000, "surround_ms": 100, "window_ms": 20, "refine": "nearest"}, sess)
    p.spacing = 20.0
    stamps = [{"t": float(t)} for t in ev.t]
    marked = {int(c["number"]): "marked bad on this recording" for c in chans if c.get("bad")}
    bad = dict(marked)
    try:
        bad.update(A.bracesmod.screen(sess, chans, p.spec(), [s["t"] for s in stamps]))
    except Exception as exc:  # noqa: BLE001
        print(lab, "screen failed:", exc, flush=True)
    got = dspca.read(sess, chans, stamps, p, bad)
    rows = got["rows"]
    keep = np.array([r["i"] for r in rows], int)
    sub = ev.iloc[keep]
    np.savez_compressed(
        os.path.join(OUT, "%s.npz" % lab),
        band=got["sur"]["band"].astype(np.float32), notch=got["sur"]["notch"].astype(np.float32),
        refined_s=np.array([r["refined_s"] for r in rows]), offset_ms=np.array([r["offset_ms"] for r in rows]),
        stamp_s=np.array([r["stamp_s"] for r in rows]), rc_i=sub["i"].to_numpy(), kind=sub["kind"].to_numpy().astype(str),
        cls=sub["cls"].astype(str).to_numpy(), amp=sub["amp"].to_numpy(float), hf=sub["hf"].to_numpy(float),
        hw=sub["hw"].to_numpy(float), ga=sub["ga"].to_numpy(float), gb=sub["gb"].to_numpy(float),
        nums=np.array(got["nums"]), fs=got["fs"], bad=np.array(sorted(int(k) for k in (got["bad"] or {}))),
        marked=np.array(sorted(marked)), missed=np.array(got["missed"]), mains_uv=got.get("mains_uv"),
        wideband_uv=got.get("wideband_uv"))
    print("%s read %d of %d (%s) in %.0f s; marked %s; bad %s" % (
        lab, len(rows), len(stamps), dict(sub.kind.value_counts()), time.time() - t0, sorted(marked),
        sorted(int(k) for k in (got["bad"] or {}))), flush=True)
print("C4 DONE")
