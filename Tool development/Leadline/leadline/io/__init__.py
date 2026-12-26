# -*- coding: utf-8 -*-
"""Open any supported recording: leadline.io.open_recording(path).

Native readers (no extra packages): SpikeGLX, Open Ephys (binary and legacy), Neuralynx .ncs, NWB 2 (h5py),
.npy and raw binary with a sidecar. Through neo (optional): Intan, Blackrock, Plexon, Spike2, TDT, Axon, EDF,
BrainVision, MCS. Through SpikeInterface (optional, Python API): any recording object.
"""
import os

from .base import ArrayRecording, Recording  # noqa: F401

FORMATS = {
    'spikeglx': 'SpikeGLX imec .lf.bin/.ap.bin + .meta (Neuropixels 1.0, 2.0, NHP, UHD)',
    'openephys': 'Open Ephys binary (structure.oebin) and legacy (.continuous)',
    'neuralynx': 'Neuralynx .ncs (one file per channel; a folder reads CSC1..CSCn)',
    'nwb': 'NWB 2 ElectricalSeries (LFP preferred), geometry from rel_x/rel_y',
    'array': '.npy, or .dat/.bin/.raw with a JSON sidecar (fs, n_channels, dtype, layout, scale_uv)',
    'neo': 'via neo: Intan .rhd/.rhs, Blackrock .nsX, Plexon .plx/.pl2, Spike2 .smr/.smrx, TDT, Axon .abf, EDF, '
           'BrainVision .vhdr, MCS .mcd',
    'spikeinterface': 'any SpikeInterface recording object (Python API: leadline.read(recording_object, ...))',
}


def detect(path):
    p = str(path)
    low = p.lower()
    if os.path.isdir(p):
        names = os.listdir(p)
        lows = [n.lower() for n in names]
        if any(n.endswith('.bin') and '.imec' in n for n in lows):
            return 'spikeglx'
        if any(n == 'structure.oebin' for n in lows) or any(n == 'continuous' for n in lows):
            return 'openephys'
        # an Open Ephys session folder: <session>/Record Node <n>/experiment<k>/recording<m>/structure.oebin
        base = p.rstrip('/\\').count(os.sep)
        for root, dirs, files in os.walk(p):
            if 'structure.oebin' in files:
                return 'openephys'
            if root.count(os.sep) - base >= 4:
                dirs[:] = []
        if any(n.endswith('.continuous') for n in lows):
            return 'openephys-legacy'
        if any(n.endswith('.ncs') for n in lows):
            return 'neuralynx'
        if 'lfp.npy' in lows:
            return 'array'
        if any(n.endswith('.tev') or n.endswith('.tsq') for n in lows):
            return 'neo'
        raise ValueError('cannot tell the format of the folder %s; pass --format' % p)
    if low.endswith(('.lf.bin', '.ap.bin', '.meta')) and '.imec' in low:
        return 'spikeglx'
    if low.endswith('.oebin'):
        return 'openephys'
    if low.endswith('.continuous'):
        return 'openephys-legacy'
    if low.endswith('.ncs'):
        return 'neuralynx'
    if low.endswith('.nwb'):
        return 'nwb'
    if low.endswith(('.npy', '.dat', '.bin', '.raw')):
        return 'array'
    ext = os.path.splitext(low)[1]
    from .adapters import NEO_BY_EXT
    if ext in NEO_BY_EXT:
        return 'neo'
    raise ValueError('unknown recording format: %s (formats: %s)' % (p, ', '.join(FORMATS)))


def open_recording(path, fmt=None, stream=None, **kw):
    """A Recording for a file, a folder, a leadline Recording (returned as is) or a SpikeInterface recording."""
    if isinstance(path, Recording):
        return path
    if not isinstance(path, (str, os.PathLike)):
        from .adapters import SIRecording
        return SIRecording(path)
    path = str(path)
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    fmt = fmt or detect(path)
    if fmt == 'spikeglx':
        from .spikeglx import open_spikeglx
        return open_spikeglx(path)
    if fmt == 'openephys':
        from .openephys import open_binary
        return open_binary(path, stream=stream)
    if fmt == 'openephys-legacy':
        from .openephys import open_legacy
        return open_legacy(path if os.path.isdir(path) else os.path.dirname(path))
    if fmt == 'neuralynx':
        from .neuralynx import open_ncs
        return open_ncs(path)
    if fmt == 'nwb':
        from .nwb import open_nwb
        return open_nwb(path, stream=stream)
    if fmt == 'array':
        from .generic import open_array
        if os.path.isdir(path):
            path = os.path.join(path, 'lfp.npy')
        return open_array(path, **{k: v for k, v in kw.items() if k in ('fs', 'n_channels', 'dtype', 'layout',
                                                                       'scale_uv', 'units')})
    if fmt == 'neo':
        from .adapters import NeoRecording
        return NeoRecording(path, stream=stream, rawio=kw.get('neo_rawio'))
    raise ValueError('unknown format ' + fmt)
