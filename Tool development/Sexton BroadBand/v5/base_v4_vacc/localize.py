"""Read-only development localizer for one public shard or a new awake control."""
import argparse
import os
from pathlib import Path
import re
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import numpy as np

from engine import Model, grid
from features import FS, SAMPLES, BLOCKS, GROUP, block_features, validate
from physiology import evidence
from io4 import HERE, digest, read, write
from policy import IBL, MAIN, V3, frozen, reject
from reading import summarize
from sexton import prep

LOCALIZER = HERE.parent / "Sexton Localizer"
sys.path.insert(0, str(LOCALIZER / "engine"))
import guard
import readers

DEFAULT = Path(os.environ.get("SEXTON4_MODELS", r"E:\Sexton Data\v4\depth1"))
RESULTS = HERE / "results"


def members(folder, splits, cells, span=False):
    if span and (cells or any(not name.startswith("f") for name in splits)):
        raise ValueError("Full-span models require an external control and standard decisions")
    if span:
        folder = folder.parent/"span"
    manifest = read(RESULTS / ("manifest_span.json" if span else "manifest.json"))
    report = "cross_span.json" if span else "report_calibrated.json" if cells else "report.json"
    if digest(RESULTS/report) != manifest["cross.json" if span else report]:
        raise RuntimeError("Decision report mismatch")
    config = read(RESULTS/report)
    gain = 1. if span else np.mean([config["splits"][k]["decision"]["gain"] for k in splits])
    models, files = [], {}
    for fold in splits:
        for seed in range(3):
            key = f"{fold}_{seed}/model.npz"
            file = folder / key
            if digest(file) != manifest[key]:
                raise RuntimeError("Model checksum mismatch")
            m = Model(file)
            if m.split != fold or int(m.w["seed"]) != seed or m.arm != ("span" if span else "depth1"):
                raise RuntimeError("Model identity mismatch")
            models.append(m)
            files[key] = manifest[key]
    return models, float(gain), files


def shard_windows(path, metadata):
    with np.load(path/"windows.npz", allow_pickle=False) as z:
        starts = z["start_pack"]
    raw = np.load(path/"win_lfp.npy", mmap_mode="r", allow_pickle=False)
    if raw.dtype != np.int16 or raw.shape != (len(starts), metadata["n_rows"], SAMPLES):
        raise ValueError("Incorrect shard layout")
    last = -SAMPLES
    for i in np.argsort(starts):
        if starts[i] >= last + SAMPLES:
            yield raw[i].astype("f") * .25
            last = int(starts[i])


def raw_windows(reader, start, live=None, limit=BLOCKS, span=False, pairs=False):
    """Bounded reads. Never read the whole recording or bridge gaps silently."""
    fs = reader.fs
    if not 625 <= fs <= 60000 or abs(fs*SAMPLES/FS-round(fs*SAMPLES/FS)) > 1.e-5:
        raise ValueError("Need a sampling rate with an integral 2.048 second window")
    n = round(fs*SAMPLES/FS)
    a = round(start * fs)
    if live:
        a = live.edge(reader)
        live.origin = a
    contiguous = []
    for j in range(2**32 if live else limit*GROUP):
        if live:
            if not live.ready(reader, a, n):
                return
            x = live.read(reader, a, n)
        else:
            if a+n > reader.n_samples:
                return
            x = reader.read(a, a+n)
        a += n
        if x.shape != (len(reader.rows), n) or not np.isfinite(x).all():
            raise ValueError("Short read, gap or nonfinite samples")
        bad = np.array([r["bad"] for r in reader.rows], bool)
        if bad.any():
            x = x.copy()
            x[bad]=0
        if np.max(abs(x)) > .05:
            raise ValueError("Signal above 50 mV. Check scale and artifacts")
        if pairs:
            weights = (~bad).reshape(-1,2).sum(1).clip(min=1).astype("f")
            x = (x[::2]+x[1::2])/weights[:,None]
        if span:
            # The continuous Allen evaluation resamples 2.5 kHz across a whole block.
            # For higher-rate files decimate shorter chunks to bound memory.
            if fs == 2500:
                contiguous.append(x)
                if len(contiguous)<GROUP:
                    continue
                x = np.concatenate(contiguous,axis=1)
                contiguous.clear()
            z = prep.to_fs(x*1.e6,fs,FS)
            for window in np.split(z,z.shape[1]//SAMPLES,axis=1):
                yield window
            continue
        y = prep.notch_mains(prep.to_fs(x, fs, FS), FS)
        yield np.clip(np.rint(y/0.25e-6), -32767, 32767) * .25


def analyze(a, update=None, live=None):
    span = getattr(a,"span",False)
    pairs = getattr(a,"pairs",False)
    limit = getattr(a,"blocks",BLOCKS)
    if limit not in (1,2,4,8,12,24):
        raise ValueError("Select 1, 2, 4, 8, 12 or 24 blocks")
    rules = frozen()
    source = a.input.resolve(strict=True)
    verdict = guard.resolve(source, str(V3/"EXCLUDED_MUTANTS.csv"))
    if verdict["status"] != "unlisted" or verdict.get("row"):
        raise ValueError("Listed or unverified recording. This development CLI does not process lab sessions.")
    det = readers.detect(source)
    reader = None
    shard = det["kind"] == "shard"
    if shard:
        if span or pairs or limit!=BLOCKS:
            raise ValueError("Shards use the original four-block benchmark and stored geometry")
        if live:
            raise ValueError("A stored shard cannot be followed live")
        m = read(source/"meta.json")
        src = source.parent.name
        if src not in MAIN or reject(src, source.name, m, rules):
            raise ValueError("Expected an eligible public development shard")
        if any((source/f).is_symlink() for f in ("win_lfp.npy", "rows.npz", "windows.npz")):
            raise ValueError("Linked shard")
        with np.load(source/"rows.npz", allow_pickle=False) as z:
            depth, bad = z["depth_um"].astype("f"), z["bad"].astype(bool)
        splits = ["ibl" if src in IBL else "allen"]
        nyquist, channels = m["nyquist_hz"], None
        windows = shard_windows(source, m)
    else:
        if not a.new_awake_control or det["kind"] not in ("binary", "neuralynx"):
            raise ValueError("Use an eligible public shard or a new awake control in Neuralynx or flat binary format")
        if any(re.search(r"(?:pten|kcnt1|cno|mutant|(?:^|[^a-z0-9])m0*6(?![0-9]))", part, re.I)
               for part in source.parts):
            raise ValueError("This development CLI excludes existing lab cohorts")
        if a.pitch is None or not 10 <= a.pitch <= 55 or not np.isfinite(a.start) or a.start < 0:
            raise ValueError("Specify a linear row pitch in [10,55] um and nonnegative start seconds")
        probe = dict(pitch_um=a.pitch, bad_channels=a.bad, csc1_at_top=not a.reverse)
        if det["kind"] == "binary":
            if not a.channels or not 6 <= a.channels <= 384 or not a.fs or not a.scale or not 0 < a.scale < 1000:
                raise ValueError("Binary files need --channels, --fs, --scale (microvolts per count)")
            if not live and det["size"] % (2*a.channels):
                raise ValueError("Incomplete binary frame")
            probe.update(n_channels=a.channels, fs=a.fs, uv_per_count=a.scale)
        elif det["split"] or np.any(np.diff(det["channels"]) != 1):
            raise ValueError("Split files and missing CSC numbers require explicit alignment")
        reader = live.open_binary(det, probe) if live and det["kind"] == "binary" else readers.make_reader(det, probe)
        channels = [r["channel"] for r in reader.rows]
        if not set(a.bad).issubset(channels) or (pairs and len(channels)%2):
            reader.close()
            raise ValueError("Check bad contact numbers and the number of channels per depth")
        bad = np.array([r["bad"] for r in reader.rows])
        if pairs:
            channels = [f"{u}+{v}" for u,v in zip(channels[::2],channels[1::2])]
            bad = bad[::2]&bad[1::2]
        depth = np.arange(len(channels), dtype="f") * a.pitch
        nyquist = reader.fs/2
        splits = [f"f{i}" for i in range(5)]
        windows = raw_windows(reader, a.start, live, limit, span, pairs)
        src = det["kind"]
    try:
        validate(depth, bad)
        grid(depth)
        models, gain, files = members(a.models, splits, a.cells, span)
        blocks, steps, aux, counts = [], [], [], []
        group = np.empty((GROUP, len(depth), SAMPLES), "f")
        result = dict(unit=source.name, source=src, steps=steps, split="+".join(splits),
                      models=files, gain=gain, experimental=True, new_control=not shard,
                      start_seconds=0 if shard else a.start, live=bool(live), pairs=pairs,
                      arm="span" if span else "depth1",block_limit=limit)
        for index, window in enumerate(windows):
            if update and update(None, index+1) is False:
                return result
            group[index % GROUP] = window
            if (index+1) % GROUP:
                continue
            b = block_features(group, depth, bad, nyquist)
            extra, events = evidence(group, depth, bad, nyquist)
            blocks.append(b if span else b.astype("e").astype("f"))
            aux.append(extra)
            counts.append(events)
            blocks, aux, counts = blocks[-limit:], aux[-limit:], counts[-limit:]
            step = summarize(np.stack(blocks), depth, bad, models, gain, channels)
            from reading import profiles
            step.update(profiles(np.stack(aux), counts))
            step["elapsed"] = (index+1)*SAMPLES/FS
            steps.append(step)
            if live:
                del steps[:-4]
            if update:
                update(result, index+1)
            print(f"{step['seconds']:.3f} s | {sum(step['review'])}/{len(depth)} contacts flagged for review")
            if not live and len(steps) == limit:
                break
        if not steps and not live:
            raise ValueError("Need at least 24.576 seconds of awake signal")
        return result
    finally:
        if reader is not None:
            reader.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--models", type=Path, default=DEFAULT)
    p.add_argument("--cells", action="store_true", help="Use the experimental cell-sensitive decision rule")
    p.add_argument("--span", action="store_true", help="Use the models trained with cortex-to-thalamus views")
    p.add_argument("--pairs", action="store_true", help="Consecutive channel pairs share each depth row")
    p.add_argument("--blocks", type=int, choices=(1,2,4,8,12,24), default=BLOCKS,
                   help="Number of consecutive 24.576 s blocks to average per placement")
    p.add_argument("--new-awake-control", action="store_true",
                   help="Confirm a new awake mouse control outside all study and lab cohorts")
    p.add_argument("--pitch", type=float, help="Adjacent depth spacing, um")
    p.add_argument("--fs", type=float, help="Sampling rate, Hz")
    p.add_argument("--channels", type=int)
    p.add_argument("--scale", type=float, help="Microvolts per count")
    p.add_argument("--reverse", action="store_true")
    p.add_argument("--bad", type=int, nargs="+", default=[])
    p.add_argument("--start", type=float, default=0.)
    a = p.parse_args()
    if a.out.suffix.lower() != ".json" or a.out.exists() or a.out.with_suffix(".html").exists():
        p.error("Choose a fresh .json output filename")
    result = analyze(a)
    from render import render
    write(a.out, result)
    render(a.out.with_suffix(".html"), [result])
    print(a.out.resolve(), a.out.with_suffix(".html").resolve(), sep="\n")


if __name__ == "__main__":
    main()
