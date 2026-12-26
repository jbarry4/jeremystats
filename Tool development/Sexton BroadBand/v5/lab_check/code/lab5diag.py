"""Why does one lab reading look wrong? Block by block v5 calls for one recording (lab check, 2026-12-24). Reading only.

    job5.sh lab5diag.py --list <recordings.json> --root <Jarvis_temp> --bundle <export> --key <key>
"""
import argparse
import json
from pathlib import Path

import numpy as np

import lab5 as L
from features import FS, GROUP, SAMPLES, block_features
from decode5 import decode
from engine import CLASSES

AB = {"ctx": "cx", "wm": "wm", "alv": "al", "ca1so": "so", "ca1sp": "SP", "ca1sr": "sr", "ca1slm": "lm", "ml_up": "mu",
      "gcl": "GC", "hil": "HI", "ml_lo": "ml", "ca3": "c3", "ca2": "c2", "sub": "su", "th": "th", "other": "ot"}


def calls(models, transition, blocks, depth, bad):
    prob = np.mean([m.predict(blocks, depth, bad)[0] for m in models], 0)
    y = decode(prob, depth, transition, 0., "order")
    return " ".join(AB[CLASSES[j]] for j in y)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", type=Path, required=True)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--bundle", type=Path, required=True)
    ap.add_argument("--key", required=True)
    a = ap.parse_args()
    rec = [r for r in json.load(open(a.list, encoding="utf-8")) if r["key"] == a.key][0]
    models, _, _ = L.members(a.bundle)
    transition = np.mean([m.w["transition"] for m in models], 0)
    d = a.root / rec["data_dir"]
    info = json.load(open(d / "info.json"))
    lfp = np.load(d / "lfp.npy", mmap_mode="r")
    R = json.load(open(a.root / "dsreview/results" / rec["key"] / "result.json"))
    found = [b["csc"] if isinstance(b, dict) else b for b in (R.get("auto_bad") or [])]
    badc = sorted({int(c) for c in list(R.get("lab_bad") or []) + found})
    bad = np.zeros(64, bool)
    bad[[c - 1 for c in badc]] = True
    depth = np.arange(64, dtype="f") * 20.
    nyq = float(info["fs_raw"]) / 2
    n = lfp.shape[1]
    print(a.key, "seconds", n / FS, "bad", badc, "gaps", info.get("segments", {}).get("n_segments") if isinstance(info.get("segments"), dict) else info.get("segments"))
    rms = np.sqrt(np.mean(np.asarray(lfp[:, n // 2:n // 2 + 12500], "f") ** 2, 1)) * 0.25
    print("rms uV per contact (10 s mid):", " ".join("%d" % v for v in rms))

    def block_at(s0):
        g = np.stack([np.asarray(lfp[:, s:s + SAMPLES], "f") * 0.25 for s in s0 + np.arange(GROUP) * SAMPLES])
        g[:, bad] = 0
        return block_features(g, depth, bad, nyq).astype("e").astype("f")

    # desktop default: 4 contiguous blocks from 0 s, and from 60 s
    for start_s in (0, 60, n / FS / 2):
        s = int(start_s * FS)
        blocks = np.stack([block_at(s + k * GROUP * SAMPLES) for k in range(4)])
        print("4 blocks from %5.0f s:" % start_s, calls(models, transition, blocks, depth, bad))
    starts = L.starts_for(n, 12 * GROUP)
    for g in range(12):
        ss = starts[g * GROUP:(g + 1) * GROUP]
        grp = np.stack([np.asarray(lfp[:, s:s + SAMPLES], "f") * 0.25 for s in ss])
        grp[:, bad] = 0
        b = block_features(grp, depth, bad, nyq).astype("e").astype("f")[None]
        print("spread block %2d at %5.0f s:" % (g, ss[0] / FS), calls(models, transition, b, depth, bad))


if __name__ == "__main__":
    main()
