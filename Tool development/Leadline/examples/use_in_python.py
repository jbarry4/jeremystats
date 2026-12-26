"""Leadline from Python: a file on disk, or a recording you already hold in memory or in SpikeInterface."""
import numpy as np

import leadline
from leadline.io import ArrayRecording
from leadline.probes import catalog

# 1. a file on disk (format and probe geometry read from the file)
res = leadline.read('run_g0_t0.imec0.lf.bin', plan={'ap_mm': -2.0, 'ml_mm': 1.6, 'depth_mm': 3.8}, out='results/m1')
for ch in res['shanks'][0]['channels'][:5]:
    print(ch['channel'], ch.get('region'), ch.get('hpc_layer'))

# 2. an array you already have: (channels, samples) in microvolts at 1,250 Hz from a 64-contact H3 probe
X = np.load('lfp_uv.npy', mmap_mode='r')
rec = ArrayRecording(X, fs=1250.0, scale_to_volts=1e-6)
res = leadline.read(rec, probe=catalog.make('cambridge-h3', 'top-first'), plan={'ap_mm': -2.2, 'ml_mm': 1.4})

# 3. a SpikeInterface recording (any format SpikeInterface reads); its probe comes along
# import spikeinterface.extractors as se
# rec = se.read_openephys('/data/session')
# res = leadline.read(rec, plan={'ap_mm': -2.0, 'ml_mm': 1.5, 'depth_mm': 3.0})
