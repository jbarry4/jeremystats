"""IED candidates for one KCNT1 Hom recording, second pass: shape measured on EVERY event, on a VACC compute node.

All 64 contacts are read once, the whole recording, 1-300 Hz at 2 kHz (Jarvis's own CSC reader, the read-only copy on
scratch). Events from two sources, kept apart:
  lock   every event of the recording's Lock set (Incisor and Doppler detections, merged in Confluence)
  scan   an independent scan: peaks of the 10-150 Hz signal on the DS band's loudest contact above 6 robust SD, 300 ms apart
         (the ones more than 50 ms from any Lock event are the events neither detector found)
Every event gets: amplitude (largest |10-150 Hz| within 16.5 ms, uV and robust SD), fast power (240-420 Hz over 75 ms, dB
over the recording's median), half-width (ms), and two shape numbers:
  spread      share of the live contacts whose deflection at the peak (+-2 ms) is at least 30% of the largest
  after_wave  the measured contact's mean +50 to +250 ms against -300 to -150 ms, in units of the spike, positive when the
              slow wave runs opposite to the spike (spike and wave)
IED score (against the mouse's own Lock events, robust z): z(spread) + z(after_wave) + 0.5 z(log amplitude) + 0.5 z(fast
power). Review set: the 70 highest IED scores (any source), every Root Canal IED-class event, 10 from just below the top 70
(the border), and 8 ordinary DS (Lock events at the median score) for reference.

  python ied_cands2.py <hom.json> <lab> <out folder>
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
T0 = time.time()


def say(*a):
    print("%6.0f s" % (time.time() - T0), *a, flush=True)


S = csc.open_session(M["path"], invert=True)
assert S.get("ok"), S
FS, DUR = float(S["fs"]), float(S["duration_s"])
CH = {int(c["number"]): c for c in S["channels"] if 1 <= int(c["number"]) <= 64}
Q = int(round(FS / 2000.0))
F2 = FS / Q
N2 = int(DUR * F2)
SOS_LFP = signal.butter(3, [1.0, 300.0], btype="band", fs=FS, output="sos")
SOS_HF = signal.butter(3, [240.0, 420.0], btype="band", fs=FS, output="sos")
SOS_DS = signal.butter(3, [10.0, 150.0], btype="band", fs=F2, output="sos")
BOX = np.ones(int(0.005 * FS)) / int(0.005 * FS)
say(lab, "fs", FS, "duration", round(DUR), "s")


def whole(num, hf=False):
    lf, pw = np.zeros(N2, np.float32), (np.zeros(N2, np.float32) if hf else None)
    step, pad, t = 60.0, 1.0, 0.0
    while t < DUR:
        x, a0, _ = csc._read_channel_window(S, CH[num], max(0.0, t - pad), min(DUR, t + step + pad))
        x = np.asarray(x, np.float64)
        i0 = int(round((t - a0) * FS))
        n = int(round(min(step, DUR - t) * FS))
        j0 = int(round(t * F2))
        y = signal.sosfiltfilt(SOS_LFP, x)[i0:i0 + n][::Q]
        m = min(len(y), N2 - j0)
        lf[j0:j0 + m] = y[:m]
        if hf:
            p = np.convolve(signal.sosfiltfilt(SOS_HF, x) ** 2, BOX, mode="same")[i0:i0 + n][::Q]
            pw[j0:j0 + m] = p[:m]
        t += step
    return lf, pw


bad = set(M["bad"])
LFP = np.zeros((64, N2), np.float32)
for c in sorted(CH):
    if c in bad:
        continue
    LFP[c - 1], _ = whole(c)
    if c % 16 == 0:
        say("read contact", c)
# fill bad contacts from their neighbours (as Jarvis does for a marked contact)
live = [c for c in range(1, 65) if c not in bad and np.any(LFP[c - 1])]
for b in bad:
    lo = max([c for c in live if c < b], default=None)
    hi = min([c for c in live if c > b], default=None)
    if lo and hi:
        LFP[b - 1] = LFP[lo - 1] + (LFP[hi - 1] - LFP[lo - 1]) * (b - lo) / (hi - lo)
band = [c for c in M["band"] if c in CH and c not in bad]
lock_t = np.array([e["t"] for e in M["events"]], float)
idx = np.clip(np.round(lock_t * F2).astype(int), 0, N2 - 1)
DSB = {c: signal.sosfiltfilt(SOS_DS, LFP[c - 1].astype(np.float64)) for c in band}
loud = max(band, key=lambda c: np.median(np.abs(DSB[c][idx])))
s = DSB[loud]
_, HFP = whole(loud, hf=True)
HFP = HFP.astype(np.float64)
mad = 1.4826 * np.median(np.abs(s - np.median(s)))
w75 = int(0.0375 * F2)
hf_ref = np.median(np.convolve(HFP, np.ones(2 * w75) / (2 * w75), mode="same"))
ms = lambda v: int(round(v / 1000.0 * F2))
say("measurement contact", loud, "robust SD", round(mad, 1))


def measure(t, search_ms):
    i = int(round(t * F2))
    a, b = max(ms(300), i - ms(search_ms)), min(N2 - ms(300), i + ms(search_ms) + 1)
    if b <= a:
        return None
    k = a + int(np.argmax(np.abs(s[a:b])))
    amp = float(abs(s[k]))
    sg = 1.0 if s[k] >= 0 else -1.0
    try:
        wd = signal.peak_widths(sg * s[k - 400:k + 400], [400], rel_height=0.5)[0][0] / F2 * 1000.0
    except Exception:                                                # noqa: BLE001
        wd = np.nan
    p = float(np.mean(HFP[k - w75:k + w75]))
    seg = LFP[:, k - ms(300):k + ms(300)].astype(np.float64)
    base = np.median(seg[:, :ms(150)], axis=1, keepdims=True)
    D = seg - base
    k0 = ms(300)
    pk = np.abs(D[:, k0 - ms(2):k0 + ms(2) + 1]).max(1)
    lv = np.array([c in live for c in range(1, 65)])
    # a contact counts only if its deflection is both 30% of the largest and 4x its own baseline noise (-300 to -150 ms):
    # without the second test a small event "reaches" the whole shank through background alone
    noise = 1.4826 * np.median(np.abs(D[:, :ms(150)] - np.median(D[:, :ms(150)], axis=1, keepdims=True)), axis=1)
    spread = float(np.mean((pk[lv] >= 0.3 * pk[lv].max()) & (pk[lv] >= 4.0 * noise[lv])))
    y = D[loud - 1]
    sp = y[k0 - ms(3):k0 + ms(3) + 1]
    sp = sp[np.argmax(np.abs(sp))]
    after = float(-np.mean(y[k0 + ms(50):k0 + ms(250)]) / sp) if sp else 0.0
    # isolation: the spike over the largest |10-150 Hz| within 1 s around it, outside its own +-60 ms (2 = twice anything near it)
    a1, b1 = max(0, k - ms(1000)), min(N2, k + ms(1000))
    around = np.r_[np.abs(s[a1:k - ms(60)]), np.abs(s[k + ms(60):b1])]
    iso = float(amp / max(1e-9, around.max())) if around.size else np.nan
    # spikes in the complex: peaks of at least half its size within +-60 ms (1 = a single spike, 2 = double, 3 = triple)
    seg2 = np.abs(s[k - ms(60):k + ms(60)])
    nsub = int(len(signal.find_peaks(seg2, height=0.5 * amp, distance=ms(5))[0]))
    return {"t_peak": k / F2, "amp": amp, "amp_sd": amp / mad, "hf_db": 10.0 * np.log10(max(p, 1e-12) / hf_ref), "hw": float(wd),
            "sign": int(sg), "spread": spread, "after_wave": after, "isolation": iso, "n_spikes": max(1, nsub)}


lock = []
for e in M["events"]:
    m = measure(e["t"], 20.0)
    if m:
        lock.append(dict(e, source="lock", **m))
lt = np.array([x["t_peak"] for x in lock])
pk, _ = signal.find_peaks(np.abs(s), height=6.0 * mad, distance=ms(300))
scan = []
for k in pk:
    m = measure(k / F2, 1.0)
    if m:
        near = float(np.min(np.abs(lt - m["t_peak"]))) * 1000.0 if len(lt) else 9e9
        scan.append(dict(m, t=k / F2, source="scan", origin="scan", near_lock_ms=near, rc_class=None, rc_amp=None, rc_hf=None, rc_hw=None))
scan_new = [x for x in scan if x["near_lock_ms"] > 50]
say(len(lock), "lock events;", len(scan), "scan peaks;", len(scan_new), "not near a Lock event")


def robust(v):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    med = np.median(v)
    return med, (1.4826 * np.median(np.abs(v - med))) or 1.0


R = {k: robust([np.log10(x["amp"]) if k == "amp" else x[k] for x in lock]) for k in ("amp", "hf_db", "spread", "after_wave")}
for x in lock + scan_new:
    z = {k: ((np.log10(x["amp"]) if k == "amp" else x[k]) - R[k][0]) / R[k][1] for k in R}
    x.update({"z_" + k: float(v) for k, v in z.items()})
    x["score"] = float(z["spread"] + z["after_wave"] + z["amp"] + 0.5 * z["hf_db"])
# the third pass (the user's standard, 2026-11-28): a clean sharp spike clearly bigger than the mouse's ordinary DS, single or
# a double / triple complex. Three groups, every event in the first two:
#   solo spike   at least 7 robust SD, half-width 12 ms or less, and at least twice anything else within 1 s
#   very large   at least 15 robust SD and at least twice the mouse's median Lock event
#   the rest     every other event of 7 robust SD or more, for narrowing down (the 100 largest)
big_amp = max(15.0 * mad, 2.0 * np.median([x["amp"] for x in lock]))
allx = sorted(lock + scan_new, key=lambda x: -x["amp"])
pick, seen = [], []


def add(x, why):
    if any(abs(x["t_peak"] - y) < 0.06 for y in seen):        # a double or triple spike is one event: its largest peak
        return False
    pick.append(dict(x, why=why))
    seen.append(x["t_peak"])
    return True


for x in allx:
    if x["amp_sd"] >= 7 and np.isfinite(x["hw"]) and x["hw"] <= 12 and x["isolation"] >= 2:
        add(x, "solo spike")
for x in allx:
    if x["amp"] >= big_amp:
        add(x, "very large")
n = 0
for x in allx:
    if n >= 100 or x["amp_sd"] < 7:
        break
    n += add(x, "the rest")
say({w: sum(p["why"] == w for p in pick) for w in ("solo spike", "very large", "the rest")}, "big_amp", round(big_amp))
med = np.median([x["score"] for x in lock])
n = 0
for x in sorted(lock, key=lambda x: abs(x["score"] - med)):
    if n >= 8:
        break
    n += add(x, "reference DS")
say(len(pick), "to review")
nW = 2 * ms(300)
lfp = np.zeros((len(pick), 64, nW), np.float16)
hft = np.zeros((len(pick), nW), np.float32)
ctx = np.zeros((len(pick), 3000), np.float32)
for i, x in enumerate(pick):
    k = int(round(x["t_peak"] * F2))
    lfp[i] = LFP[:, k - ms(300):k + ms(300)]
    hft[i] = HFP[k - ms(300):k + ms(300)]
    c2 = LFP[loud - 1, max(0, k - 3000):k + 3000][::2]
    ctx[i, :len(c2)] = c2[:3000]
keep = ("t_peak", "source", "origin", "rc_class", "amp", "amp_sd", "hf_db", "hw", "spread", "after_wave", "score", "isolation", "n_spikes")
meta = {"lab": lab, "gid": M["gid"], "name": M["name"], "fs": FS, "fs_out": F2, "window_s": 0.3, "loud": loud, "band": band,
        "bad": sorted(bad), "robust_sd_uv": mad, "duration_s": DUR, "n_lock": len(lock), "n_scan": len(scan), "n_scan_new": len(scan_new),
        "pick": pick, "all": [{k: x.get(k) for k in keep} for x in lock + scan_new]}
np.savez_compressed(os.path.join(OUT, "%s.npz" % lab), lfp=lfp, hf=hft, ctx=ctx)
json.dump(meta, open(os.path.join(OUT, "%s.json" % lab), "w"), default=float)
say("DONE", lab)
