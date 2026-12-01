"""IED candidates for one KCNT1 Hom recording, on a VACC compute node (reads the read-only copy on scratch with Jarvis's own
CSC reader). Two sources, kept apart:

  lock   every event of the recording's Lock set (Incisor and Doppler detections, merged in Confluence)
  scan   an independent scan of the whole recording, so events neither detector found can be reviewed too: on the DS band's
         loudest contact, peaks of the 10-150 Hz signal (order 3, zero phase, 2 kHz) above 6 robust SD, 300 ms apart

Every event gets the same three numbers, measured the same way (close to Root Canal's, not identical): amplitude (largest
|10-150 Hz| within 16.5 ms), fast power (240-420 Hz power over 75 ms, dB above the recording's median), half-width (ms).
The review set per mouse: the most IED-like events by a score made of those three numbers against the mouse's own Lock
events, from both sources, plus every BT and IED-class event Root Canal found, plus 8 ordinary DS for reference.
For each one: all 64 contacts, 1-300 Hz at 2 kHz, -300 to +300 ms; the loudest contact's fast-power trace; and 3 s of context.

  python ied_cands.py <hom.json> <lab> <out folder>
"""
import json
import os
import sys
import time

import numpy as np
from scipy import signal

APP = os.environ.get("JAPP", "/gpfs2/scratch/sakhava1/kcnt1_n10/app")
sys.path.insert(0, APP)
from backend import csc  # noqa: E402

cfg = json.load(open(sys.argv[1]))
lab = sys.argv[2]
OUT = sys.argv[3]
os.makedirs(OUT, exist_ok=True)
M = next(m for m in cfg["mice"] if m["lab"] == lab)
t_start = time.time()


def say(*a):
    print("%6.0f s" % (time.time() - t_start), *a, flush=True)


S = csc.open_session(M["path"], invert=True)
assert S.get("ok"), S
FS = float(S["fs"])
DUR = float(S["duration_s"])
CH = {int(c["number"]): c for c in S["channels"]}
NUMS = sorted(CH)
say(lab, "fs", FS, "duration", round(DUR), "s,", len(NUMS), "CSC channels", NUMS[:3], NUMS[-3:])
Q = int(round(FS / 2000.0))
F2 = FS / Q
SOS_LFP = signal.butter(3, [1.0, 300.0], btype="band", fs=FS, output="sos")
SOS_HF = signal.butter(3, [240.0, 420.0], btype="band", fs=FS, output="sos")
SOS_DS = signal.butter(3, [10.0, 150.0], btype="band", fs=F2, output="sos")
BOX = np.ones(int(0.005 * FS)) / int(0.005 * FS)


def read(num, t0, t1):
    x, a0, fs = csc._read_channel_window(S, CH[num], max(0.0, t0), min(DUR, t1))
    return np.asarray(x, np.float64), a0


def whole(num):
    """The whole recording on one contact: 1-300 Hz at 2 kHz, and 240-420 Hz power (5 ms smoothed) at 2 kHz."""
    lf, hf = [], []
    step, pad = 60.0, 1.0
    t = 0.0
    while t < DUR:
        x, a0 = read(num, t - pad, t + step + pad)
        i0 = int(round((t - a0) * FS))
        n = int(round(min(step, DUR - t) * FS))
        y = signal.sosfiltfilt(SOS_LFP, x)[i0:i0 + n]
        p = np.convolve(signal.sosfiltfilt(SOS_HF, x) ** 2, BOX, mode="same")[i0:i0 + n]
        lf.append(y[::Q])
        hf.append(p[::Q])
        t += step
    return np.concatenate(lf).astype(np.float32), np.concatenate(hf).astype(np.float32)


# --- the DS band's contacts, whole recording; the loudest one at the Lock events carries the detection and the numbers
band = [c for c in M["band"] if c in CH and c not in M["bad"]]
lock_t = np.array([e["t"] for e in M["events"]], float)
LF, HF = {}, {}
for c in band:
    LF[c], HF[c] = whole(c)
say("band read", band)
ds_band = {c: signal.sosfiltfilt(SOS_DS, LF[c].astype(np.float64)) for c in band}
idx = np.clip(np.round(lock_t * F2).astype(int), 0, len(LF[band[0]]) - 1)
loud = max(band, key=lambda c: np.median(np.abs(ds_band[c][idx])))
s = ds_band[loud]
hfp = HF[loud].astype(np.float64)
mad = 1.4826 * np.median(np.abs(s - np.median(s)))
w75 = int(0.0375 * F2)
hf_ref = np.median(np.convolve(hfp, np.ones(2 * w75) / (2 * w75), mode="same"))
say("measurement contact", loud, "robust SD", round(mad, 1), "uV")


def measure(t, search_ms=20.0):
    i = int(round(t * F2))
    a, b = max(0, i - int(search_ms / 1000 * F2)), min(len(s), i + int(search_ms / 1000 * F2) + 1)
    if b <= a:
        return None
    j = a + int(np.argmax(np.abs(s[a:b])))
    w = int(0.0165 * F2)
    seg = s[max(0, j - w):j + w + 1]
    k = max(0, j - w) + int(np.argmax(np.abs(seg)))
    amp = float(abs(s[k]))
    sg = np.sign(s[k]) or 1.0
    try:
        wd = signal.peak_widths(sg * s[max(0, k - 400):k + 400], [min(400, k)], rel_height=0.5)[0][0] / F2 * 1000.0
    except Exception:                                               # noqa: BLE001
        wd = np.nan
    p = float(np.mean(hfp[max(0, k - w75):k + w75]))
    return {"t_peak": k / F2, "amp": amp, "amp_sd": amp / mad, "hf_db": 10.0 * np.log10(max(p, 1e-12) / hf_ref), "hw": float(wd),
            "sign": int(sg)}


lock = []
for e in M["events"]:
    m = measure(e["t"])
    if m:
        lock.append(dict(e, source="lock", **m))
pk, _ = signal.find_peaks(np.abs(s), height=6.0 * mad, distance=int(0.3 * F2))
scan = []
lt = np.array([e["t_peak"] for e in lock])
for k in pk:
    m = measure(k / F2, search_ms=1.0)
    if not m:
        continue
    near = float(np.min(np.abs(lt - m["t_peak"]))) if len(lt) else 9e9
    scan.append(dict(m, t=k / F2, source="scan", origin="scan", near_lock_ms=near * 1000.0, rc_class=None, rc_amp=None, rc_hf=None,
                     rc_hw=None))
say(len(lock), "lock events measured;", len(scan), "scan peaks above 6 SD;", sum(x["near_lock_ms"] > 50 for x in scan), "not a Lock event")


# --- the score: how far past the mouse's own Lock events an event sits (larger, more fast power, narrower)
def robust(v):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    med = np.median(v)
    return med, 1.4826 * np.median(np.abs(v - med)) or 1.0


la = robust(np.log10([x["amp"] for x in lock]))
lh = robust([x["hf_db"] for x in lock])
lw = robust([x["hw"] for x in lock])
for x in lock + scan:
    x["z_amp"] = (np.log10(x["amp"]) - la[0]) / la[1]
    x["z_hf"] = (x["hf_db"] - lh[0]) / lh[1]
    x["z_hw"] = (x["hw"] - lw[0]) / lw[1] if np.isfinite(x["hw"]) else 0.0
    x["score"] = float(x["z_amp"] + x["z_hf"] - 0.5 * x["z_hw"])

# --- the review set
pick, seen = [], []


def add(x, why):
    if any(abs(x["t_peak"] - y) < 0.05 for y in seen):
        return False
    x = dict(x, why=why)
    pick.append(x)
    seen.append(x["t_peak"])
    return True


for x in lock:
    if x.get("rc_class") in ("IED class", "BT"):
        add(x, "Root Canal " + x["rc_class"])
scan_new = sorted([x for x in scan if x["near_lock_ms"] > 50], key=lambda x: -x["score"])
n_scan = 0
for x in scan_new:
    if n_scan >= 25:
        break
    n_scan += add(x, "scan, top score")
for x in sorted(lock + scan_new, key=lambda x: -x["score"]):
    if len(pick) >= 110:
        break
    add(x, "top score")
ref = sorted(lock, key=lambda x: abs(x["score"] - np.median([y["score"] for y in lock])))
n_ref = 0
for x in ref:
    if n_ref >= 8:
        break
    n_ref += add(x, "reference DS")
say(len(pick), "in the review set:", {w: sum(p["why"] == w for p in pick) for w in set(p["why"] for p in pick)})

# --- every contact around each one
W = 0.3
nW = int(round(2 * W * F2))
lfp = np.zeros((len(pick), 64, nW), np.float16)
hft = np.zeros((len(pick), nW), np.float32)
ctx = np.zeros((len(pick), 3000), np.float32)
for i, x in enumerate(pick):
    t0 = x["t_peak"] - W
    for c in NUMS:
        if c > 64:
            continue
        y, a0 = read(c, t0 - 0.2, t0 + 2 * W + 0.2)
        if len(y) < 10:
            continue
        z = signal.sosfiltfilt(SOS_LFP, y)
        i0 = int(round((t0 - a0) * FS))
        seg = z[i0:i0 + nW * Q:Q]
        lfp[i, c - 1, :len(seg)] = seg[:nW]
    k = int(round(x["t_peak"] * F2))
    seg = hfp[max(0, k - nW // 2):k + nW // 2]
    hft[i, :len(seg)] = seg
    c2 = LF[loud][max(0, k - 3000):k + 3000][::2]
    ctx[i, :len(c2)] = c2[:3000]
    if i % 20 == 0:
        say("snippets", i, "of", len(pick))
meta = {"lab": lab, "gid": M["gid"], "name": M["name"], "fs": FS, "fs_out": F2, "window_s": W, "loud": loud, "band": band, "bad": M["bad"],
        "robust_sd_uv": mad, "hf_ref": hf_ref, "duration_s": DUR, "n_lock": len(lock), "n_scan": len(scan),
        "n_scan_new": len(scan_new), "pick": pick,
        "lock_all": [{k: x[k] for k in ("t", "t_peak", "origin", "rc_class", "amp", "hf_db", "hw", "score")} for x in lock],
        "scan_all": [{k: x[k] for k in ("t_peak", "near_lock_ms", "amp", "hf_db", "hw", "score")} for x in scan]}
np.savez_compressed(os.path.join(OUT, "%s.npz" % lab), lfp=lfp, hf=hft, ctx=ctx)
json.dump(meta, open(os.path.join(OUT, "%s.json" % lab), "w"), default=float)
say("DONE", lab)
