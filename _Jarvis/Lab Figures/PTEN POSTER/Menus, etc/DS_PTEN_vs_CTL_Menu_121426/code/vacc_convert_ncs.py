"""Neuralynx CSC1..64.ncs -> CSC_Raw.dat + timestamps.mat, the way the lab's perpl_NLX2Binary.m does it
(Kilosort Data/Kilosort_Methods_Report.md section 4): each channel scaled by its own -ADBitVolts to uV, divided by
0.195, stored int16 (rounded, saturating), only each record's NumberOfValidSamples kept, sample-major and
channel-interleaved; timestamps.mat (HDF5, like MATLAB -v7.3) = every sample's time in seconds on the Neuralynx clock.

  python convert_ncs.py <session folder with CSC*.ncs> <out binary folder>
"""
import os
import re
import sys
import time

import h5py
import numpy as np

SRC, OUT = sys.argv[1], sys.argv[2]
NCH, BITV, HDR = 64, 0.195, 16384
DT = np.dtype([("ts", "<u8"), ("ch", "<u4"), ("fs", "<u4"), ("nv", "<u4"), ("s", "<i2", 512)])
os.makedirs(OUT, exist_ok=True)
t0 = time.time()
recs, scale = [], []
for c in range(1, NCH + 1):
    p = os.path.join(SRC, "CSC%d.ncs" % c)
    h = open(p, "rb").read(HDR).decode("latin-1")
    adbv = float(re.search(r"-ADBitVolts\s+([0-9.eE+-]+)", h).group(1))
    fs = float(re.search(r"-SamplingFrequency\s+([0-9.]+)", h).group(1))
    assert fs == 30000.0, (p, fs)
    recs.append(np.memmap(p, dtype=DT, mode="r", offset=HDR))
    scale.append(adbv * 1e6 / BITV)
nrec = min(r.shape[0] for r in recs)
ref = recs[-1]                                     # the converter takes timestamps from the last channel processed
for c, r in enumerate(recs):
    if r.shape[0] != ref.shape[0] or not np.array_equal(r["ts"][:nrec], ref["ts"][:nrec]):
        print("WARNING channel %d records differ from the last channel" % (c + 1), flush=True)
nv = ref["nv"][:nrec].astype(np.int64)
N = int(nv.sum())
print("records %d, samples %d (%.1f s), short records %d" % (nrec, N, N / 30000.0, int((nv < 512).sum())), flush=True)
out = np.memmap(os.path.join(OUT, "CSC_Raw.dat"), dtype=np.int16, mode="w+", shape=(N, NCH))
starts = np.r_[0, np.cumsum(nv)]
CH = 4000
for a in range(0, nrec, CH):
    b = min(a + CH, nrec)
    k = np.arange(a, b)
    valid = (np.arange(512)[None, :] < nv[k][:, None]).ravel()
    blk = np.empty((int(nv[k].sum()), NCH), np.int16)
    for c in range(NCH):
        x = recs[c]["s"][a:b].reshape(-1).astype(np.float64)[valid] * scale[c]
        blk[:, c] = np.clip(np.round(x), -32768, 32767).astype(np.int16)
    out[starts[a]:starts[b]] = blk
out.flush()
del out
ts = (ref["ts"][:nrec].astype(np.float64) / 1e6)[:, None] + np.arange(512)[None, :] / 30000.0
ts = ts[np.arange(512)[None, :] < nv[:, None]]
with h5py.File(os.path.join(OUT, "timestamps.mat"), "w") as f:
    f.create_dataset("timestamps", data=ts.reshape(1, -1), compression="gzip", shuffle=True, chunks=(1, 1 << 20))
print("wrote %s (%.1f GB) in %.0f s; clock %.3f s" % (OUT, N * NCH * 2 / 1e9, time.time() - t0, ts[-1] - ts[0]), flush=True)
