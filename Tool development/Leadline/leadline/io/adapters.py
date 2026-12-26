# -*- coding: utf-8 -*-
"""Bridges to other readers, used when they are installed (pip install leadline[formats]):

neo     Intan (.rhd, .rhs), Blackrock (.ns1-.ns6), Plexon (.plx, .pl2), Spike2 (.smr, .smrx), TDT tanks, Axon (.abf),
        EDF, Multi Channel Systems (.mcd/.h5 via MCSRawIO), Neuralynx and Open Ephys as a fallback, and more: any
        neo RawIO that exposes analog signal streams.
SpikeInterface  any recording object (BaseRecording), with its probe when one is attached.
"""
import os

import numpy as np

from .base import Recording
from ..probes.geometry import Probe

NEO_BY_EXT = {'.rhd': 'IntanRawIO', '.rhs': 'IntanRawIO', '.ns1': 'BlackrockRawIO', '.ns2': 'BlackrockRawIO',
              '.ns3': 'BlackrockRawIO', '.ns4': 'BlackrockRawIO', '.ns5': 'BlackrockRawIO', '.ns6': 'BlackrockRawIO',
              '.plx': 'PlexonRawIO', '.pl2': 'Plexon2RawIO', '.smr': 'Spike2RawIO', '.smrx': 'CedRawIO',
              '.abf': 'AxonRawIO', '.edf': 'EDFRawIO', '.mcd': 'MCSRawIO', '.tev': 'TdtRawIO', '.tsq': 'TdtRawIO',
              '.vhdr': 'BrainVisionRawIO', '.mat': None}
_UNITS = {'v': 1.0, 'mv': 1e-3, 'uv': 1e-6, 'µv': 1e-6, 'nv': 1e-9}


class NeoRecording(Recording):
    def __init__(self, path, stream=None, rawio=None):
        try:
            import neo.rawio as nr
        except ImportError as e:
            raise ImportError('this format needs neo: pip install neo (or pip install leadline[formats])') from e
        name = rawio or NEO_BY_EXT.get(os.path.splitext(path)[1].lower())
        if not name:
            raise ValueError('no neo reader known for ' + path + ' (pass --neo-rawio NAME)')
        cls = getattr(nr, name)
        arg = 'dirname' if name in ('TdtRawIO',) else 'filename'
        target = os.path.dirname(path) if arg == 'dirname' else path
        self.r = cls(**{arg: target})
        self.r.parse_header()
        streams = self.r.header['signal_streams']
        chans = self.r.header['signal_channels']
        if len(streams) == 0:
            raise ValueError('no analog stream in ' + path)
        best, best_n = 0, -1
        for i, st in enumerate(streams):
            ids = st['id']
            n = int((chans['stream_id'] == ids).sum())
            if stream and stream.lower() in str(st['name']).lower():
                best, best_n = i, 10 ** 9
            elif n > best_n:
                best, best_n = i, n
        self.si = best
        sid = streams[best]['id']
        mine = chans[chans['stream_id'] == sid]
        self.fs = float(mine['sampling_rate'][0])
        self.n_samples = int(self.r.get_signal_size(block_index=0, seg_index=0, stream_index=self.si))
        self.channel_names = [str(n) for n in mine['name']]
        self.to_v = np.array([_UNITS.get(str(u).strip().lower(), 1e-6) for u in mine['units']])
        self.kind = 'lf' if self.fs <= 5000 else 'wideband'
        self.fmt = 'neo:' + name
        self.path = path
        self.meta = {'stream': str(streams[best]['name']), 'segments': int(self.r.segment_count(0))}

    def read(self, s0, s1, channels=None):
        s0, s1 = self._clip(s0, s1)
        ch = list(range(self.n_channels)) if channels is None else [int(c) for c in channels]
        raw = self.r.get_analogsignal_chunk(block_index=0, seg_index=0, i_start=s0, i_stop=s1,
                                            stream_index=self.si, channel_indexes=ch)
        x = self.r.rescale_signal_raw_to_float(raw, dtype='float64', stream_index=self.si, channel_indexes=ch)
        return (np.asarray(x) * self.to_v[ch][None, :]).T


class SIRecording(Recording):
    """A SpikeInterface recording (scaled traces are in microvolts)."""

    def __init__(self, rec):
        self.rec = rec
        self.fs = float(rec.get_sampling_frequency())
        self.n_samples = int(rec.get_num_samples(segment_index=0))
        self.channel_names = [str(c) for c in rec.get_channel_ids()]
        self.kind = 'lf' if self.fs <= 5000 else 'wideband'
        self.fmt = 'spikeinterface'
        self.path = str(getattr(rec, '_kwargs', {}).get('folder_path', ''))
        self.meta = {}
        try:
            pr = rec.get_probe()
            pos = pr.contact_positions
            sh = pr.shank_ids if pr.shank_ids is not None and len(pr.shank_ids) else ['0'] * len(pos)
            us = sorted(set(sh))
            dev = pr.device_channel_indices
            order = np.argsort(dev) if dev is not None else np.arange(len(pos))
            self.probe = Probe(pos[order, 0], pos[order, 1], [us.index(s) for s in np.asarray(sh)[order]],
                               list(range(len(pos))), name='SpikeInterface probe')
        except Exception:  # noqa: BLE001  (no probe attached)
            self.probe = None

    def read(self, s0, s1, channels=None):
        s0, s1 = self._clip(s0, s1)
        ids = self.rec.get_channel_ids()
        sel = ids if channels is None else [ids[int(c)] for c in channels]
        x = self.rec.get_traces(segment_index=0, start_frame=s0, end_frame=s1, channel_ids=sel, return_scaled=True)
        return np.asarray(x, np.float64).T * 1e-6
