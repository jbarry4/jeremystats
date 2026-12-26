# -*- coding: utf-8 -*-
"""What a dropped path is, and a reader that hands its signals to the Sexton shard builder.

Formats:
  neuralynx   a folder of CSCn.ncs (Cheetah; our rigs). Contacts in CSC order, CSC1 at the top of the shank unless the
              probe settings say otherwise (the lab's H3 convention, as StrataScope and Sexton read it).
  snapshot    a Lucidify "Save last 60 s" file (.npz: lfp_uv at 1250 Hz, channels, bad, pitch_um)
  shard       a Sexton shard folder that is already built (meta.json, win_lfp.npy, ...): read as it is
  binary      a flat int16 file (.dat / .bin: Open Ephys, Kilosort input) with the channel count, rate and scale given
              in the probe settings

A reader for the shard builder (sexton/shard.py) has: fs, n_samples, rows (top to bottom: axial_um decreasing,
bad), awake [(s0, s1)], read(s0, s1) -> rows x samples volts, has_fast / fast_fs / read_fast(t0, t1) seconds, info,
close().
"""
import glob
import json
import os
import re
import sys

import numpy as np

_NLX = None
_CSC_RE = re.compile(r'^CSC(\d+)(?:_(\d+))?\.ncs$', re.I)


def nlx():
    """The Neuralynx reader the lab's software uses (Jarvis backend/nlx.py, true polarity); the vendored copy in the
    Sexton package when Jarvis is not beside it."""
    global _NLX
    if _NLX is None:
        here = os.path.dirname(os.path.abspath(__file__))
        jarvis = os.path.normpath(os.path.join(here, '..', '..', '..', '..', '_Jarvis', 'app', 'backend'))
        if os.path.exists(os.path.join(jarvis, 'nlx.py')):
            if jarvis not in sys.path:
                sys.path.insert(0, jarvis)
            import nlx as m  # noqa: E402
        else:
            from sexton.vendor import nlx as m  # noqa: E402
        _NLX = m
    return _NLX


def csc_files(folder):
    out = {}
    try:
        names = os.listdir(folder)
    except OSError:
        return out
    for n in names:
        m = _CSC_RE.match(n)
        if m and not m.group(2):  # the first part of a split recording is the channel
            out[int(m.group(1))] = os.path.join(folder, n)
    return dict(sorted(out.items()))


def detect(path):
    """{'kind': ..., plus what could be read cheaply}."""
    path = os.path.normpath(str(path).strip().strip('"'))
    if not os.path.exists(path):
        return {'kind': 'missing', 'path': path, 'text': 'Nothing at this path.'}
    if os.path.isdir(path):
        if os.path.exists(os.path.join(path, 'meta.json')) and os.path.exists(os.path.join(path, 'rows.npz')):
            m = json.load(open(os.path.join(path, 'meta.json')))
            return {'kind': 'shard', 'path': path, 'n_channels': int(m.get('n_rows', 0)),
                    'text': 'A Sexton shard, already built (%d rows, %d windows).' % (m.get('n_rows', 0),
                                                                                      m.get('n_windows', 0))}
        cs = csc_files(path)
        if cs:
            first = next(iter(cs.values()))
            h = nlx().read_header(first)
            fs = float(h.get('SamplingFrequency') or h.get('-SamplingFrequency') or 30000.0) if isinstance(h, dict) else 30000.0
            for k in ('SamplingFrequency', '-SamplingFrequency', 'samplingfrequency'):
                if isinstance(h, dict) and k in h:
                    try:
                        fs = float(str(h[k]).split()[0])
                    except ValueError:
                        pass
            size = os.path.getsize(first)
            n_rec = max(0, (size - nlx().HEADER_BYTES) // nlx().RECORD_DTYPE.itemsize)
            dur = n_rec * nlx().SAMPLES_PER_RECORD / fs
            split = any(_CSC_RE.match(n) and _CSC_RE.match(n).group(2) for n in os.listdir(path))
            return {'kind': 'neuralynx', 'path': path, 'n_channels': len(cs), 'channels': list(cs), 'fs': fs,
                    'duration_s': dur, 'split': bool(split),
                    'text': 'Neuralynx: %d CSC channels at %.0f Hz, %.1f minutes.%s' % (
                        len(cs), fs, dur / 60, ' The acquisition was split into parts; the first part is read.'
                        if split else '')}
        npz = sorted(glob.glob(os.path.join(path, '*.npz')))
        if npz:
            return {'kind': 'folder', 'path': path, 'text': 'A folder without CSC files; it holds %d .npz files.' % len(npz)}
        return {'kind': 'unknown', 'path': path, 'text': 'No CSCn.ncs files and no Sexton shard in this folder.'}
    ext = os.path.splitext(path)[1].lower()
    if ext == '.npz':
        try:
            z = np.load(path, allow_pickle=False)
            if 'lfp_uv' in z.files:
                n, t = z['lfp_uv'].shape
                fs = float(z['fs']) if 'fs' in z.files else 1250.0
                return {'kind': 'snapshot', 'path': path, 'n_channels': int(n), 'fs': fs, 'duration_s': t / fs,
                        'text': 'A Lucidify snapshot: %d channels, %.0f s at %.0f Hz (LFP only, no spike band).'
                                % (n, t / fs, fs)}
        except Exception as e:  # noqa: BLE001
            return {'kind': 'unknown', 'path': path, 'text': 'Could not read this .npz: %s' % e}
    if ext in ('.dat', '.bin'):
        return {'kind': 'binary', 'path': path, 'size': os.path.getsize(path),
                'text': 'A flat binary file. Give the channel count, sampling rate and microvolts per count in the '
                        'probe settings.'}
    if ext == '.ncs':
        return detect(os.path.dirname(path))
    return {'kind': 'unknown', 'path': path, 'text': 'Not a format the localizer reads yet.'}


def probe_rows(n, probe, order=None):
    """Rows top to bottom for n contacts: axial height decreasing down the list (the shard builder's convention)."""
    pitch = float(probe.get('pitch_um', 20.0))
    idx = list(order) if order is not None else list(range(1, n + 1))
    if not probe.get('csc1_at_top', True):
        idx = idx[::-1]
    bad = set(int(b) for b in probe.get('bad_channels', []) or [])
    return [{'axial_um': float((n - 1 - i) * pitch), 'ccf': [np.nan] * 3, 'channel': int(c), 'bad': int(c) in bad}
            for i, c in enumerate(idx)]


class NeuralynxReader:
    """CSC files read through the lab's reader (true polarity, microvolts -> volts). The fast band is the same
    wide-band file (the shard builder makes the 300-600 Hz and 600-6,000 Hz envelopes from it)."""

    def __init__(self, folder, probe, awake_margin_s=10.0):
        self.nlx = nlx()
        self.folder = folder
        cs = csc_files(folder)
        self.files = cs
        self.rows = probe_rows(len(cs), probe, order=list(cs))
        self.paths = [cs[r['channel']] for r in self.rows]
        h = self.nlx.read_header(self.paths[0])
        self.fs = 30000.0
        for k in ('SamplingFrequency', '-SamplingFrequency'):
            if isinstance(h, dict) and k in h:
                try:
                    self.fs = float(str(h[k]).split()[0])
                except ValueError:
                    pass
        size = os.path.getsize(self.paths[0])
        n_rec = max(0, (size - self.nlx.HEADER_BYTES) // self.nlx.RECORD_DTYPE.itemsize)
        self.n_samples = int(n_rec * self.nlx.SAMPLES_PER_RECORD)
        e = int(min(awake_margin_s * self.fs, 0.05 * self.n_samples))
        self.awake = [(e, self.n_samples - e)]
        self.has_fast = self.fs >= 12000
        self.fast_fs = self.fs
        self.fast_is_ap = False
        self.bytes_read = 0
        self.info = {'folder': folder, 'reader': 'neuralynx (Jarvis nlx.py, invert=True)'}

    def _read(self, t0, t1):
        out, n = [], None
        for r, p in zip(self.rows, self.paths):
            if r['bad']:
                out.append(None)
                continue
            x, _, _ = self.nlx.read_ncs_range(p, t0, t1, invert=True)
            out.append(x)
            n = len(x) if n is None else min(n, len(x))
        n = n or 0
        X = np.zeros((len(self.rows), n), np.float32)
        for i, x in enumerate(out):
            if x is not None:
                X[i] = x[:n]
        self.bytes_read += X.nbytes // 2
        return X * 1e-6

    def read(self, s0, s1):
        return self._read(s0 / self.fs, s1 / self.fs)

    def read_fast(self, t0, t1):
        # a window that crosses a recording gap (Cheetah's) or runs past the end comes back short: pad it with zeros to
        # the length asked for, so the spike-band envelopes can still be cut (an empty read failed 3 KCNT1 sessions)
        X = self._read(t0, t1)
        n = int(round((t1 - t0) * self.fs))
        if X.shape[1] < n:
            X = np.pad(X, ((0, 0), (0, n - X.shape[1])))
        return X

    def close(self):
        pass


class SnapshotReader:
    """A Lucidify snapshot: already a 1250 Hz LFP copy in microvolts; no spike band."""

    def __init__(self, path, probe):
        z = np.load(path, allow_pickle=False)
        self.X = np.asarray(z['lfp_uv'], np.float32)
        self.fs = float(z['fs']) if 'fs' in z.files else 1250.0
        n = self.X.shape[0]
        pr = dict(probe)
        if 'pitch_um' in z.files:
            pr['pitch_um'] = float(z['pitch_um'])
        if 'bad' in z.files and not pr.get('bad_channels'):
            pr['bad_channels'] = [int(b) for b in np.atleast_1d(z['bad'])]
        self.rows = probe_rows(n, pr)
        order = [r['channel'] - 1 for r in self.rows]
        self.X = self.X[order]
        self.n_samples = self.X.shape[1]
        self.awake = [(0, self.n_samples)]
        self.has_fast = False
        self.info = {'file': path, 'reader': 'Lucidify snapshot'}
        self.bytes_read = 0

    def read(self, s0, s1):
        return self.X[:, int(s0):int(s1)] * 1e-6

    def close(self):
        pass


class BinaryReader:
    """A flat int16 file, channels interleaved (Open Ephys .dat, Kilosort input)."""

    def __init__(self, path, probe):
        n = int(probe.get('n_channels', 64))
        self.fs = float(probe.get('fs', 30000.0))
        self.uv = float(probe.get('uv_per_count', 0.195))
        self.mm = np.memmap(path, dtype=np.int16, mode='r')
        self.mm = self.mm[:(len(self.mm) // n) * n].reshape(-1, n)
        self.rows = probe_rows(n, probe)
        self.cols = [r['channel'] - 1 for r in self.rows]
        self.n_samples = self.mm.shape[0]
        self.awake = [(0, self.n_samples)]
        self.has_fast = self.fs >= 12000
        self.fast_fs = self.fs
        self.fast_is_ap = False
        self.info = {'file': path, 'reader': 'flat int16', 'uv_per_count': self.uv}
        self.bytes_read = 0

    def read(self, s0, s1):
        X = np.asarray(self.mm[int(s0):int(s1)][:, self.cols], np.float32).T * (self.uv * 1e-6)
        for i, r in enumerate(self.rows):
            if r['bad']:
                X[i] = 0
        return X

    def read_fast(self, t0, t1):
        return self.read(t0 * self.fs, t1 * self.fs)

    def close(self):
        pass


def make_reader(det, probe):
    k = det['kind']
    if k == 'neuralynx':
        return NeuralynxReader(det['path'], probe)
    if k == 'snapshot':
        return SnapshotReader(det['path'], probe)
    if k == 'binary':
        return BinaryReader(det['path'], probe)
    raise ValueError('cannot read a %s' % k)


def suggest_bad(reader, seconds=10.0):
    """Contacts that look broken in a short stretch from the middle: flat, far louder than the rest, or unlike both
    neighbours (correlation of the 1-300 Hz signal). Returned as suggestions with the reason; the person decides."""
    from scipy import signal
    fs = reader.fs
    mid = reader.n_samples // 2
    n = int(seconds * fs)
    X = reader.read(max(0, mid - n // 2), min(reader.n_samples, mid + n // 2)).astype(np.float64) * 1e6
    if X.shape[1] < fs:
        return []
    q = max(1, int(fs // 1250))
    if q > 1:
        X = signal.decimate(X, q, axis=-1, zero_phase=True) if q <= 13 else signal.resample_poly(X, 1, q, axis=-1)
    f2 = fs / q
    sos = signal.butter(3, (1.0, min(300.0, 0.45 * f2)), btype='bandpass', fs=f2, output='sos')
    Y = signal.sosfiltfilt(sos, X, axis=-1)
    rms = Y.std(1)
    med = float(np.median(rms[rms > 0])) if (rms > 0).any() else 1.0
    out = []
    R = len(Y)
    C = np.corrcoef(Y) if R > 1 else np.ones((1, 1))
    for i, r in enumerate(reader.rows):
        if r['bad']:
            continue
        why = None
        if rms[i] < 0.2 * med:
            why = 'nearly flat (%.0f%% of the median signal)' % (100 * rms[i] / med)
        elif rms[i] > 4 * med:
            why = '%.1f times louder than the median contact' % (rms[i] / med)
        else:
            nb = [C[i, j] for j in (i - 1, i + 1) if 0 <= j < R and not reader.rows[j]['bad']]
            if nb and max(nb) < 0.5:
                why = 'unlike both neighbours (correlation %.2f)' % max(nb)
        if why:
            out.append({'channel': int(r['channel']), 'row': i, 'why': why})
    return out
