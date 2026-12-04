"""PTEN CNO supplement, step 1b (VACC): the CSD sink of every stamp in a duplicate run, exactly as the PTEN dedupe of
2026-11-19 measured it (Beyond Lock Steps/code/pipeline_scratch/dedupe.py, `sinks`): each event's deepest CSD sink within
+-2 ms of its stamp, from the Root Canal read's 2 kHz whole-probe snippet (Root Canal's DS filter, bad contacts repaired,
Jarvis's CSD). The reads are the shelf copies (/gpfs2/scratch/sakhava1/Jarvis Data/_answers/rootcanal/<gid>__<read>.npz.gz).
Also checks that every Spike stamp of the set is in its read (so the read is of the set's newest version).

  ./py c1_sinks.py dedupe_pairs.json dedupe_sinks.json
"""
import gzip
import io
import json
import os
import sys

import numpy as np

APP = os.environ.get("JAPP", "/gpfs2/scratch/sakhava1/pten_cno/app")
sys.path.insert(0, APP)
from backend import braces, dspca, rootcanal  # noqa: E402

SHELF = "/gpfs2/scratch/sakhava1/Jarvis Data/_answers/rootcanal/"
src, dst = sys.argv[1], sys.argv[2]
pairs = json.load(open(src))


def load(gid, rh):
    with gzip.open(SHELF + "%s__%s.npz.gz" % (gid, rh), "rb") as fh:
        buf = io.BytesIO(fh.read())
    return np.load(buf, allow_pickle=True)


def sink_of(z, meta, j):
    nums, fs = meta["nums"], float(meta["snip_fs"])
    run = (meta.get("runs") or [{"rows": list(range(len(nums)))}])[0]
    rows = list(run["rows"])
    bad = {str(k) for k in (meta.get("bad") or {})}
    chans = [{"number": nums[k]} for k in rows]
    dp = dspca.Params(probe=meta.get("probe"))
    x = z["snip"][j]
    half = x.shape[1] // 2
    w = int(round(0.002 * fs))
    lfp = rootcanal._ds_filter(np.nan_to_num(x[rows].astype(float)), fs)
    lfp = braces.repair(lfp, chans, {nums[k]: "bad" for k in rows if str(nums[k]) in bad})
    csd = dspca.toothy_csd(lfp, float(meta.get("spacing_um") or 50.0), dp)[1]
    return float(np.min(csd[:, half - w:half + w + 1]))


out = []
for s in pairs:
    r = s["read"]
    z = load(r["gid"], r["rh"])
    meta = json.loads(str(z["meta"]))
    zt = np.asarray(z["t"], float)
    st = np.asarray(s["spike_times"], float)
    # every Spike stamp in the read (within 0.1 ms)
    j = np.clip(np.searchsorted(np.sort(zt), st), 1, max(zt.size - 1, 1))
    zs = np.sort(zt)
    d = np.minimum(np.abs(zs[j - 1] - st), np.abs(zs[np.minimum(j, zs.size - 1)] - st))
    covered = int((d < 1e-4).sum())
    runs = []
    for times in s["run_times"]:
        sk = []
        for t in times:
            jj = int(np.argmin(np.abs(zt - t)))
            assert abs(zt[jj] - t) < 1e-4, (s["lab"], t, zt[jj])
            sk.append(sink_of(z, meta, jj))
        keep = int(np.argmin(sk))          # deepest sink stays; on a tie, the earlier stamp (argmin takes the first)
        runs.append({"times": times, "sink": sk, "keep": keep, "tie": len(set(np.round(sk, 6))) < len(sk)})
    out.append({"lab": s["lab"], "entry": s["entry"], "n_spike": s["n_spike"], "read_n": int(zt.size),
                "covered": covered, "runs": runs, "spacing_um": meta.get("spacing_um"), "snip_fs": meta.get("snip_fs")})
    print("%-7s read %s n %4d  spikes %4d covered %4d  runs %3d  ties %d" % (
        s["lab"], r["rh"], zt.size, s["n_spike"], covered, len(runs), sum(x["tie"] for x in runs)), flush=True)
    del z
json.dump(out, open(dst, "w"), indent=1)
print("saved", dst)
