"""Kilosort 4.0.37 on one session with the lab's Config B settings, copied from the ops block of the lab's own PTEN sorts
(e.g. M28_s2's kilosort4.log): 64 channels, batch 90000, nblocks 0 (no drift correction), Th 7/6, do_CAR, invert_sign
False, 300 Hz high-pass; H3 geometry x 5.5 um, y = 20 um x channel; channels 7, 37, 58 (0-indexed) dropped as in
those sorts. Results go to <binary>/kilosort_tl6_tu7_fs30000.0, the lab's folder name.

  python run_ks.py <binary folder holding CSC_Raw.dat>
"""
import sys
from pathlib import Path

import numpy as np
import torch
from kilosort import run_kilosort

B = Path(sys.argv[1])
settings = {
    "n_chan_bin": 64, "fs": 30000.0, "batch_size": 90000, "nblocks": 0, "Th_universal": 7.0, "Th_learned": 6.0,
    "tmin": 0.0, "tmax": np.inf, "nt": 61, "shift": None, "scale": None, "artifact_threshold": np.inf, "nskip": 25,
    "whitening_range": 32, "highpass_cutoff": 300, "binning_depth": 5, "sig_interp": 20,
    "drift_smoothing": [0.5, 0.5, 0.5], "nt0min": 20, "dmin": None, "dminx": 32, "min_template_size": 10,
    "template_sizes": 5, "nearest_chans": 10, "nearest_templates": 100, "max_channel_distance": 32, "max_peels": 100,
    "templates_from_data": True, "n_templates": 6, "n_pcs": 6, "Th_single_ch": 6, "acg_threshold": 0.2,
    "ccg_threshold": 0.25, "cluster_neighbors": 10, "cluster_downsampling": 20, "max_cluster_subset": None,
    "x_centers": None, "duplicate_spike_ms": 0.25, "position_limit": 100,
}
probe = {"chanMap": np.arange(64), "xc": np.full(64, 5.5, np.float32), "yc": (np.arange(64) * 20.0).astype(np.float32),
         "kcoords": np.zeros(64, np.float32), "n_chan": 64}
res = B / "kilosort_tl6_tu7_fs30000.0"
print("CUDA:", torch.cuda.get_device_name(0), flush=True)
run_kilosort(settings=settings, probe=probe, filename=B / "CSC_Raw.dat", results_dir=res, data_dtype="int16",
             do_CAR=True, invert_sign=False, device=torch.device("cuda"), save_preprocessed_copy=False,
             bad_channels=[7, 37, 58], verbose_log=True)
print("done", res, flush=True)
