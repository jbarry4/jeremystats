# -*- coding: utf-8 -*-
"""The one interface every Leadline reader gives: a multichannel stream read by sample range, in volts."""
import numpy as np


class Recording:
    """One continuous stream.

    fs          sampling rate (Hz)
    n_samples   samples per channel
    channel_names
    kind        'lf' (local field band, <= 5 kHz), 'ap' (spike band) or 'wideband' (both in one stream)
    probe       a leadline.probes.Probe when the file carries its geometry (SpikeGLX, Open Ephys Neuropixels, NWB)
    fast        an optional companion spike-band Recording (SpikeGLX / Open Ephys Neuropixels AP stream)
    meta        reader-specific facts kept for the provenance record
    """
    fs = 0.0
    n_samples = 0
    channel_names = ()
    kind = 'lf'
    probe = None
    fast = None
    meta = None
    path = ''
    fmt = ''

    @property
    def n_channels(self):
        return len(self.channel_names)

    @property
    def duration_s(self):
        return self.n_samples / self.fs if self.fs else 0.0

    def read(self, s0, s1, channels=None):
        """(channels, samples) float64 volts for samples [s0, s1) (clipped to the recording)."""
        raise NotImplementedError

    def _clip(self, s0, s1):
        s0 = int(max(0, s0))
        s1 = int(min(self.n_samples, s1))
        return s0, max(s0, s1)

    def describe(self):
        return {'format': self.fmt, 'path': str(self.path), 'kind': self.kind, 'fs': float(self.fs),
                'n_channels': int(self.n_channels), 'n_samples': int(self.n_samples),
                'duration_s': round(self.duration_s, 3),
                'fast_stream': None if self.fast is None else {'fs': float(self.fast.fs),
                                                               'n_channels': int(self.fast.n_channels)},
                'probe_from_file': None if self.probe is None else self.probe.name}


class ArrayRecording(Recording):
    """A recording held in memory or memory-mapped: X (channels, samples) times a scale to volts."""

    def __init__(self, X, fs, scale_to_volts, channel_names=None, kind=None, fmt='array', path='', probe=None,
                 time_major=False, meta=None):
        self.X = X
        self.time_major = time_major
        n_ch, n = (X.shape[1], X.shape[0]) if time_major else (X.shape[0], X.shape[1])
        self.fs = float(fs)
        self.n_samples = int(n)
        self.scale = np.asarray(scale_to_volts, np.float64)
        if self.scale.ndim == 0:
            self.scale = np.full(n_ch, float(self.scale))
        self.channel_names = list(channel_names) if channel_names is not None else ['ch%d' % i for i in range(n_ch)]
        self.kind = kind or ('lf' if self.fs <= 5000 else 'wideband')
        self.fmt = fmt
        self.path = path
        self.probe = probe
        self.meta = meta or {}

    def read(self, s0, s1, channels=None):
        s0, s1 = self._clip(s0, s1)
        ch = np.arange(self.n_channels) if channels is None else np.asarray(channels, int)
        if self.time_major:
            if isinstance(self.X, np.ndarray) or hasattr(self.X, 'cols'):
                A = np.asarray(self.X[s0:s1, ch], np.float64).T
            else:   # h5py and other lazy arrays: read the time slice, then pick channels
                A = np.asarray(self.X[s0:s1], np.float64)[:, ch].T
        else:
            A = np.asarray(self.X[ch, s0:s1], np.float64)
        return A * self.scale[ch, None]
