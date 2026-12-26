"""Shared pieces for the Kilosort side of the DS signature work.

The four controls with a Kilosort sort of the very session the battery holds (same date, same session, durations equal to
the millisecond): m2 (M2_s3), m21 (M21_s2), m22 (M22_s3), m26 (M26_s2). Sorts copied from netfiles
(bigdata_jbarry/Kilosort Data/Control) to %LOCALAPPDATA%/Jarvis/ks_cache/<session> (never into git).

Kilosort 4.0.37, 61 kept channels (dropped 0-indexed 7, 37, 58), channel_positions y = 20 um x physical channel, so a
spike's y / 20 is the battery row (row 0 = contact 1 = the top). Spike times are sample indices at 30 kHz from the start
of CSC_Raw.dat.
"""
import os

import h5py
import numpy as np
import pandas as pd

KS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ks_cache")
SESS = {"m2": "M2_s3", "m21": "M21_s2", "m22": "M22_s3", "m26": "M26_s2", "m6": "M6_s4",          # 12-14: m6 + PTEN (ks9_fetch.py)
        "m8": "M8_s2", "m33": "M33_s4", "m1": "M1_s2", "m13": "M13_s2", "m28": "M28_s2", "m7": "M7_s2", "m3": "M3_s2",
        "m5": "M5_s2", "m34": "M34_s5",
        "m61": "M61_s1", "m60": "M60_s1", "m59": "M59_s4"}      # 12-14: sorted on the VACC (ks11_vacc_fetch.py)
FS = 30000.0


class Sort(object):
    def __init__(self, lab, clock="samples"):
        d = os.path.join(KS, SESS[lab])
        self.lab, self.dir = lab, d
        st = np.load(os.path.join(d, "spike_times.npy")).astype(np.int64).ravel()
        if clock == "samples":
            self.t = st / FS
        else:                                   # the Neuralynx clock, from the start
            with h5py.File(os.path.join(d, "timestamps.mat"), "r") as f:
                tv = f["timestamps"][:].ravel()
            self.t = tv[np.clip(st, 0, tv.size - 1)] - tv[0]
        self.clu = np.load(os.path.join(d, "spike_clusters.npy")).ravel()
        pos = np.load(os.path.join(d, "spike_positions.npy"))
        self.row = pos[:, 1] / 20.0             # battery row (0 = top contact)
        self.amp = np.load(os.path.join(d, "amplitudes.npy")).ravel()
        lab_ = pd.read_csv(os.path.join(d, "cluster_KSLabel.tsv"), sep="\t")
        self.good = set(lab_.cluster_id[lab_.KSLabel == "good"].tolist())
        con = pd.read_csv(os.path.join(d, "cluster_ContamPct.tsv"), sep="\t")
        self.contam = dict(zip(con.cluster_id, con.ContamPct))
        o = np.argsort(self.t, kind="stable")
        self.t, self.clu, self.row, self.amp = self.t[o], self.clu[o], self.row[o], self.amp[o]
        self.units = np.unique(self.clu)
        # each unit's depth: median spike row
        self.unit_row = {u: float(np.median(self.row[self.clu == u])) for u in self.units}
        self.dur = float(self.t[-1])

    def window_idx(self, t0, lo, hi):
        """Index range of spikes with t0 + lo <= t < t0 + hi."""
        return np.searchsorted(self.t, t0 + lo), np.searchsorted(self.t, t0 + hi)


def peri(sort, times, lo=-0.05, hi=0.05, bin_s=0.001, sel=None):
    """Peri-event spike counts, events x time bins (all spikes, or the spikes where sel is True)."""
    edges = np.arange(lo, hi + bin_s / 2, bin_s)
    out = np.zeros((len(times), edges.size - 1))
    for e, t0 in enumerate(times):
        a, b = sort.window_idx(t0, lo, hi)
        dt = sort.t[a:b] - t0
        if sel is not None:
            dt = dt[sel[a:b]]
        out[e] = np.histogram(dt, edges)[0]
    return out, (edges[:-1] + edges[1:]) / 2
