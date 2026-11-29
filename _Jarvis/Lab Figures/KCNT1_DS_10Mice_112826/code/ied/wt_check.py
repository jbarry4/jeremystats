"""Are the WT events the new KCNT1 IED border puts in the IED class artifacts? One WT recording per run, on a VACC compute node.

Reads all 64 contacts, the whole recording, 1-300 Hz at 2 kHz, exactly as ied_cands3.py does for the Hom mice, and measures
every Lock event the same way (amplitude, fast power, half-width, reach, after-wave, isolation, spikes in the complex). For
the events to check, ten ordinary DS (the mouse's median Lock event) and the mouse's five largest Lock events the border
leaves out of the IED class, it also keeps:
  windows      64 contacts -300 to +300 ms, the measured contact's 240-420 Hz power, 3 s of context (as on the review cards)
  clipping     per contact, the largest raw |sample| within +-100 ms over the amplifier's rail (32767 ADC steps), and the
               share of samples within 1% of it
  encoder      Encoder-Voltage.ncs -3 to +3 s (the wheel), if the recording has it
  video        the tracker's position -3 to +3 s (VT1.nvt), as speed in pixels per second
  marks        Cheetah's own event marks (Events.nev) within 10 s

  python wt_check.py <wt.json> <lab> <out folder>
"""
import json
import os
import sys
import time

import numpy as np
from scipy import signal

APP = os.environ.get("JAPP", "/gpfs2/scratch/sakhava1/kcnt1_n10/app")
sys.path.insert(0, APP)
from backend import csc, nlx  # noqa: E402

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
RAIL = 32767.0 * float(S["adbitvolts"]) * 1e6
CH = {int(c["number"]): c for c in S["channels"] if 1 <= int(c["number"]) <= 64}
Q = int(round(FS / 2000.0))
F2 = FS / Q
N2 = int(DUR * F2)
SOS_LFP = signal.butter(3, [1.0, 300.0], btype="band", fs=FS, output="sos")
SOS_HF = signal.butter(3, [240.0, 420.0], btype="band", fs=FS, output="sos")
SOS_DS = signal.butter(3, [10.0, 150.0], btype="band", fs=F2, output="sos")
BOX = np.ones(int(0.005 * FS)) / int(0.005 * FS)
say(lab, "fs", FS, "duration", round(DUR), "s", "rail uV", round(RAIL))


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
    noise = 1.4826 * np.median(np.abs(D[:, :ms(150)] - np.median(D[:, :ms(150)], axis=1, keepdims=True)), axis=1)
    spread = float(np.mean((pk[lv] >= 0.3 * pk[lv].max()) & (pk[lv] >= 4.0 * noise[lv])))
    y = D[loud - 1]
    sp = y[k0 - ms(3):k0 + ms(3) + 1]
    sp = sp[np.argmax(np.abs(sp))]
    after = float(-np.mean(y[k0 + ms(50):k0 + ms(250)]) / sp) if sp else 0.0
    a1, b1 = max(0, k - ms(1000)), min(N2, k + ms(1000))
    around = np.r_[np.abs(s[a1:k - ms(60)]), np.abs(s[k + ms(60):b1])]
    iso = float(amp / max(1e-9, around.max())) if around.size else np.nan
    seg2 = np.abs(s[k - ms(60):k + ms(60)])
    nsub = int(len(signal.find_peaks(seg2, height=0.5 * amp, distance=ms(5))[0]))
    return {"t_peak": k / F2, "amp": amp, "amp_sd": amp / mad, "hf_db": 10.0 * np.log10(max(p, 1e-12) / hf_ref), "hw": float(wd),
            "sign": int(sg), "spread": spread, "after_wave": after, "isolation": iso, "n_spikes": max(1, nsub)}


lock = []
for e in M["events"]:
    m = measure(e["t"], 20.0)
    if m:
        lock.append(dict(e, **m))
say(len(lock), "lock events measured")
med = np.median([x["amp"] for x in lock])
for x in lock:
    x["x_median"] = x["amp"] / med
pick = [dict(x, why="check") for x in lock if x["check"]]
ref = sorted([x for x in lock if not x["check"]], key=lambda x: abs(x["amp"] - med))[:10]
pick += [dict(x, why="ordinary DS") for x in ref]
big = sorted([x for x in lock if not x["check"] and x["new"] != "IED"], key=lambda x: -x["amp"])[:5]
pick += [dict(x, why="largest left out") for x in big if not any(abs(x["t"] - p["t"]) < 1e-6 for p in pick)]
say(len(pick), "to show", {w: sum(p["why"] == w for p in pick) for w in ("check", "ordinary DS", "largest left out")})

# windows, as on the review cards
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
del LFP

# clipping on the raw samples, every contact
clip_max = np.zeros((len(pick), 64), np.float32)
clip_frac = np.zeros((len(pick), 64), np.float32)
for i, x in enumerate(pick):
    for c in sorted(CH):
        r, _, _ = csc._read_channel_window(S, CH[c], x["t_peak"] - 0.1, x["t_peak"] + 0.1)
        r = np.abs(np.asarray(r, np.float64))
        if r.size:
            clip_max[i, c - 1] = r.max() / RAIL
            clip_frac[i, c - 1] = np.mean(r >= 0.99 * RAIL)
say("clipping done; worst", float(clip_max.max()))

# the wheel, the video, Cheetah's marks
folder = M["path"]
t0us = nlx.recording_start_us(folder)
enc = np.full((len(pick), 600), np.nan, np.float32)
encp = os.path.join(folder, "Encoder-Voltage.ncs")
if os.path.exists(encp):
    for i, x in enumerate(pick):
        r, a0, fs_e = nlx.read_ncs_range(encp, max(0.0, x["t_peak"] - 3), x["t_peak"] + 3, invert=False)
        r = np.asarray(r, np.float64)
        if r.size:
            tt = a0 + np.arange(r.size) / fs_e - x["t_peak"]
            enc[i] = np.interp(np.linspace(-3, 3, 600), tt, r, left=np.nan, right=np.nan)
vid = np.full((len(pick), 180), np.nan, np.float32)
vmeta = {}
vtp = os.path.join(folder, "VT1.nvt")
if os.path.exists(vtp):
    recs = None
    tv, xv, yv, _, vm = nlx.read_nvt(vtp)
    tv = tv + (vm["t_start_us"] - t0us) / 1e6 if t0us else tv
    sp_ = np.r_[np.nan, np.hypot(np.diff(xv), np.diff(yv)) / np.maximum(np.diff(tv), 1e-3)]
    vmeta = {"fps": vm["fps"], "lost_frac": vm["lost_frac"], "median_speed": float(np.nanmedian(sp_))}
    for i, x in enumerate(pick):
        g = np.linspace(-3, 3, 180) + x["t_peak"]
        ok = np.isfinite(sp_)
        if ok.sum() > 10:
            vid[i] = np.interp(g, tv[ok], sp_[ok], left=np.nan, right=np.nan)
marks = []
nevp = os.path.join(folder, "Events.nev")
if os.path.exists(nevp):
    evs, em = nlx.nev_events(nevp, t0us)
    marks = [{"t": e["start"], "label": e["label"]} for e in evs]
say("encoder", os.path.exists(encp), "video", vmeta, "marks", len(marks))
for x in pick:
    x["marks_near"] = [m for m in marks if abs(m["t"] - x["t_peak"]) <= 10]
keep = ("t", "t_peak", "check", "old", "new", "rc_amp", "rc_hf", "rc_hw", "amp", "amp_sd", "x_median", "hf_db", "hw", "spread",
        "after_wave", "isolation", "n_spikes", "sign")
meta = {"lab": lab, "gid": M["gid"], "name": M["name"], "fs": FS, "fs_out": F2, "window_s": 0.3, "loud": loud, "band": band,
        "bad": sorted(bad), "robust_sd_uv": mad, "duration_s": DUR, "rail_uv": RAIL, "median_lock_uv": med, "video": vmeta,
        "marks_all": marks[:200], "n_marks": len(marks), "pick": pick, "all": [{k: x.get(k) for k in keep} for x in lock]}
np.savez_compressed(os.path.join(OUT, "%s.npz" % lab), lfp=lfp, hf=hft, ctx=ctx, clip_max=clip_max, clip_frac=clip_frac, enc=enc,
                    vid=vid)
json.dump(meta, open(os.path.join(OUT, "%s.json" % lab), "w"), default=float)
say("DONE", lab)
