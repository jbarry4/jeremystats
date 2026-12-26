"""Sexton v5 on lab recordings, for the lab check decks (2026-12-24). Reading only.

    job5.sh lab5.py --list <recordings.json> --root <Jarvis_temp> --bundle <export folder> --out <folder>

The user asked (2026-12-24) for v5 placements of the PTEN mice of the ICA menus, the PTEN mice not yet processed and
the KCNT1 H3 grid, compared with v3. This is the go-ahead of constitution 2.6 for these recordings: frozen models
read them, nothing trains or tunes on them, and every output records the go-ahead. Nothing read here returns to v5
development (v4/v5 rule: no lab sessions enter the experiment).

Input: the Miss check v2 extracts (whole recording, 1250 Hz, 60 Hz notched, 0.25 uV per count, CSC1 at the top;
<root>/<data_dir>/lfp.npy and info.json) and the Miss check v2 bad contacts (the lab's list plus the neighbour tests;
results/<key>/result.json). The extract applies the same resampling and notch (sexton.prep) as the desktop reader,
so the windows are those `localize.py` would cut from the raw files.

Reading: 144 windows of 2.048 s (12 blocks of 12, v4 block_features) spread evenly from 60 s after the start to 30 s
before the end, H3 geometry (64 contacts, 20 um, contact 1 at the top), the 50 pns fold models (f0-f4, 10 seeds; the
current reference recipe, Steinmetz out, physiological frame), probabilities averaged, then the v5 decoder (decode5,
order mode, gain 0), as the desktop's "Hippocampal window". The same block features are averaged over blocks inside
each model (engine.Model.predict), so more blocks only steady the reading.

--arm (added 2026-12-24, tick 7): the model identity the bundle must hold (default pns, the reading of the first decks).
The second reading uses pspa (span tokens + gain and noise copies), chosen on public data only by a rule written in
v5/STATUS.md before any lab recording was read with it; the lab result does not feed back into the choice.

--state theta (a diagnostic, added 2026-12-24 after lab5diag2): instead of spreading the 144 windows over the
recording, read the non-overlapping windows with the highest theta ratio (--theta-blocks 4: 48 windows, 98 s, the
block count of a desktop reading) (6-10 Hz over 1-4 Hz power after the
common average, mean over good contacts). It changes only which stretch of the recording is read; the models, the
features and the decoder are the standard ones. It is not the standard v5 reading and nothing here was tuned on lab
recordings: the decks show it beside the standard reading, labeled as a diagnostic of brain state.
"""
import argparse
import json
from pathlib import Path
import time

import numpy as np
from scipy.signal import welch

import v5path  # noqa: F401  (puts the v4 code on the path)
from engine import CLASSES, Model
from features import FS, GROUP, SAMPLES, block_features
from io4 import digest, read
from decode5 import decode

N_BLOCKS = 12
SKIP_S, TAIL_S = 60.0, 30.0
PITCH = 20.0
ARM = "pns"


def members(bundle, arm=ARM):
    manifest = read(bundle / "manifest.json")
    models, keys = [], []
    for key in sorted(manifest):
        run = key.split("/")[0]
        split = run.rsplit("_", 1)[0]
        if split not in ("f0", "f1", "f2", "f3", "f4"):
            continue
        file = bundle / key
        if digest(file) != manifest[key]:
            raise RuntimeError("Model checksum mismatch " + key)
        m = Model(file)
        if m.split != split or m.arm != arm:
            raise RuntimeError("Model identity mismatch " + key)
        models.append(m)
        keys.append(key)
    if len(models) != 50:
        raise RuntimeError("Expected 50 fold models, found %d" % len(models))
    return models, keys, digest(bundle / "manifest.json")


def starts_for(n, n_win):
    a, b = int(SKIP_S * FS), n - int(TAIL_S * FS) - SAMPLES
    if b <= a:
        a, b = 0, n - SAMPLES
    if b <= a:
        raise ValueError("Recording too short")
    return np.linspace(a, b, n_win).astype(np.int64)


def theta_ratio(lfp, good, s):
    x = np.asarray(lfp[good, s:s + SAMPLES], "f")
    x = x - x.mean(0, keepdims=True)
    f, p = welch(x, FS, nperseg=1024, axis=-1)
    p = p.mean(0)
    return float(p[(f >= 6) & (f <= 10)].sum() / max(p[(f >= 1) & (f <= 4)].sum(), 1e-12))


def theta_starts(lfp, bad, n_win):
    """The n_win non-overlapping windows of highest theta ratio, in time order, and the ratios seen."""
    n = lfp.shape[1]
    a, b = int(SKIP_S * FS), n - int(TAIL_S * FS) - SAMPLES
    if b <= a:
        a, b = 0, n - SAMPLES
    cands = np.arange(a, b + 1, SAMPLES, dtype=np.int64)
    good = np.flatnonzero(~bad)
    ratio = np.array([theta_ratio(lfp, good, s) for s in cands])
    take = min(n_win, (len(cands) // GROUP) * GROUP)
    if take < GROUP:
        raise ValueError("Recording too short")
    pick = np.sort(np.argsort(ratio)[-take:])
    return cands[pick], ratio, ratio[pick]


def read_one(rec, root, models, transition, state="spread", theta_blocks=4):
    d = root / rec["data_dir"]
    info = json.load(open(d / "info.json"))
    if abs(float(info["fs"]) - FS) > 1e-6 or abs(float(info.get("scale_uv", 0.25)) - 0.25) > 1e-9:
        raise ValueError("Unexpected extract rate or scale")
    lfp = np.load(d / "lfp.npy", mmap_mode="r")
    if lfp.shape[0] != 64:
        raise ValueError("Expected 64 contacts")
    res_dir = "dsreview/results" if rec["ds_reading"] == "dsreview" else "labcheck5/results"
    R = json.load(open(root / res_dir / rec["key"] / "result.json"))
    found = [b["csc"] if isinstance(b, dict) else b for b in (R.get("auto_bad") or [])]
    bad_contacts = sorted({int(c) for c in list(R.get("lab_bad") or []) + found if 1 <= int(c) <= 64})
    bad = np.zeros(64, bool)
    bad[[c - 1 for c in bad_contacts]] = True
    depth = np.arange(64, dtype="f") * PITCH
    spread = starts_for(lfp.shape[1], N_BLOCKS * GROUP)
    extra = {}
    if state == "theta":
        starts, ratio_all, ratio_read = theta_starts(lfp, bad, theta_blocks * GROUP)
        good = np.flatnonzero(~bad)
        ratio_spread = np.array([theta_ratio(lfp, good, s) for s in spread])
        extra = dict(state="theta: the %d windows of highest theta ratio (diagnostic, not the standard reading)"
                     % len(starts),
                     theta_ratio_all=dict(median=float(np.median(ratio_all)), p10=float(np.percentile(ratio_all, 10)),
                                          p90=float(np.percentile(ratio_all, 90)), n_windows=int(len(ratio_all))),
                     theta_ratio_read_median=float(np.median(ratio_read)),
                     theta_ratio_standard_median=float(np.median(ratio_spread)))
    else:
        starts = spread
        extra = dict(state="spread: 144 windows spread evenly (the standard v5 reading)")
    nyquist = float(info["fs_raw"]) / 2
    blocks = []
    for g in range(len(starts) // GROUP):
        group = np.stack([np.asarray(lfp[:, s:s + SAMPLES], dtype="f") * 0.25 for s in starts[g * GROUP:(g + 1) * GROUP]])
        group[:, bad] = 0
        b = block_features(group, depth, bad, nyquist)
        blocks.append(b.astype("e").astype("f"))
    blocks = np.stack(blocks)
    ps, paths = [], []
    for m in models:
        p, _ = m.predict(blocks, depth, bad)
        ps.append(p)
        paths.append(decode(p, depth, m.w["transition"], 0., "order"))
    prob = np.mean(ps, 0)
    y = decode(prob, depth, transition, 0., "order")
    conf = prob[np.arange(len(y)), y]
    agree = np.mean(np.stack(paths) == y, 0)
    out = dict(key=rec["key"], layers=[CLASSES[j] for j in y], classes=list(CLASSES),
               probability=np.round(prob, 5).tolist(), confidence=np.round(conf, 4).tolist(),
               agreement=np.round(agree, 4).tolist(), bad_contacts=bad_contacts,
               window_starts_s=np.round(starts / FS, 3).tolist(), seconds_read=float(len(starts) * SAMPLES / FS),
               recording_s=float(lfp.shape[1] / FS), fs_raw=float(info["fs_raw"]), pitch_um=PITCH)
    out.update(extra)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", type=Path, required=True)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--bundle", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--keys", nargs="*", default=None)
    ap.add_argument("--state", choices=("spread", "theta"), default="spread")
    ap.add_argument("--theta-blocks", type=int, default=4)
    ap.add_argument("--arm", default=ARM)
    a = ap.parse_args()
    recs = json.load(open(a.list, encoding="utf-8"))
    if a.keys:
        recs = [r for r in recs if r["key"] in set(a.keys)]
    models, keys, mdig = members(a.bundle, a.arm)
    transition = np.mean([m.w["transition"] for m in models], 0)
    a.out.mkdir(parents=True, exist_ok=True)
    for rec in recs:
        out = a.out / (rec["key"] + ".json")
        if out.exists():
            print("done before", rec["key"], flush=True)
            continue
        t0 = time.time()
        try:
            r = read_one(rec, a.root, models, transition, a.state, a.theta_blocks)
        except (OSError, ValueError, KeyError) as e:
            print("FAILED", rec["key"], type(e).__name__, e, flush=True)
            continue
        r.update(bundle=a.arm, n_models=len(models), model_keys=keys, manifest_sha256=mdig,
                 decoder="decode5 order, gain 0", goahead=rec.get("goahead"),
                 note="Reading only, frozen models; nothing trains on this recording.")
        tmp = out.with_suffix(".tmp")
        tmp.write_text(json.dumps(r), encoding="utf-8")
        tmp.replace(out)
        print("read", rec["key"], "%.1f s" % (time.time() - t0), "".join(l[:2] for l in r["layers"][::4]), flush=True)


if __name__ == "__main__":
    main()
