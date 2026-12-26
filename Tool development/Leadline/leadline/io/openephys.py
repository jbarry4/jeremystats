# -*- coding: utf-8 -*-
"""Open Ephys: the binary format (structure.oebin + continuous/<stream>/continuous.dat, GUI 0.5 and later) and
the legacy format (one <node>_CH<n>.continuous file per channel).

Binary: every continuous stream is listed in structure.oebin with its rate and, per channel, bit_volts and units.
Channels whose names do not look like electrodes (ADC, AUX, sync) are dropped. For Neuropixels the LFP stream is the
main stream and the AP stream the fast one; geometry comes from the NP_PROBE electrode positions in settings.xml.
Legacy: 1,024-byte text header (sampleRate, bitVolts), then records of int64 timestamp, uint16 count (1,024),
uint16 recording number, 1,024 big-endian int16 samples and a 10-byte marker.
"""
import glob
import json
import os
import re
import xml.etree.ElementTree as ET

import numpy as np

from .base import ArrayRecording, Recording
from ..probes.geometry import Probe

_ELECTRODE = re.compile(r'^(CH|AP|LFP|LF|A|B|C|D)?\d+$', re.I)


def _units_to_volts(u):
    u = (u or 'uV').strip().lower()
    return {'uv': 1e-6, 'µv': 1e-6, 'mv': 1e-3, 'v': 1.0}.get(u, 1e-6)


def _settings_probe(folder):
    """Neuropixels electrode positions from a settings.xml file, or the nearest settings.xml above a folder
    (Open Ephys 0.6+ NP_PROBE elements)."""
    d = folder
    for _ in range(6):
        p = d if os.path.isfile(d) else os.path.join(d, 'settings.xml')
        if os.path.exists(p):
            try:
                root = ET.parse(p).getroot()
            except ET.ParseError:
                return None
            for np_ in root.iter('NP_PROBE'):
                xs = np_.find('ELECTRODE_XPOS')
                ys = np_.find('ELECTRODE_YPOS')
                if xs is None or ys is None:
                    continue
                keys = sorted(xs.attrib, key=lambda k: int(re.sub(r'\D', '', k) or 0))
                x = [float(xs.attrib[k]) for k in keys]
                y = [float(ys.attrib[k]) for k in keys]
                sh = [0] * len(x)
                shk = np_.find('CHANNELS')
                if shk is not None:
                    vals = [shk.attrib[k] for k in keys if k in shk.attrib]
                    if len(vals) == len(x) and all(':' in v for v in vals):
                        sh = [int(v.split(':')[1]) for v in vals]
                return Probe(x, y, sh, list(range(len(x))),
                             name='Open Ephys %s' % np_.attrib.get('probe_name', np_.attrib.get('headstage_part_number', 'NP')))
            return None
        d = os.path.dirname(d)
    return None


def _open_stream(rec_dir, st):
    folder = os.path.join(rec_dir, 'continuous', st['folder_name'].strip('/'))
    dat = os.path.join(folder, 'continuous.dat')
    nch = int(st['num_channels'])
    n = os.path.getsize(dat) // (2 * nch)
    X = np.memmap(dat, dtype='<i2', mode='r', shape=(n, nch))
    chans = st['channels']
    keep = [i for i, c in enumerate(chans) if _ELECTRODE.match(c.get('channel_name', '').replace('_', ''))]
    if not keep:
        keep = list(range(nch))
    scale = np.array([float(chans[i].get('bit_volts', 0.195)) * _units_to_volts(chans[i].get('units'))
                      for i in keep])
    fs = float(st['sample_rate'])
    name = st.get('stream_name') or st['folder_name']
    kind = 'lf' if ('LFP' in name.upper() or fs <= 5000) else ('ap' if '-AP' in name.upper() else 'wideband')
    rec = ArrayRecording(_Columns(X, keep), fs, scale, [chans[i]['channel_name'] for i in keep], kind=kind,
                         fmt='openephys-binary', path=dat, time_major=True, meta={'stream': name})
    return rec


class _Columns:
    """A memory map seen through a column selection (keeps memmap laziness)."""

    def __init__(self, X, cols):
        self.X, self.cols = X, np.asarray(cols)
        self.shape = (X.shape[0], len(cols))

    def __getitem__(self, idx):
        rows, cols = idx
        return np.asarray(self.X[rows][:, self.cols[cols]])


def open_binary(path, stream=None):
    oebin = path if path.endswith('.oebin') else None
    if oebin is None:
        hits = glob.glob(os.path.join(path, '**', 'structure.oebin'), recursive=True)
        if not hits:
            raise FileNotFoundError('no structure.oebin under ' + path)
        if len(hits) > 1:
            raise ValueError('several recordings under %s: pass one structure.oebin:\n  %s' % (path, '\n  '.join(hits)))
        oebin = hits[0]
    rec_dir = os.path.dirname(oebin)
    info = json.load(open(oebin, encoding='utf-8'))
    streams = info.get('continuous', [])
    if not streams:
        raise ValueError('no continuous stream in ' + oebin)
    names = [s.get('stream_name') or s['folder_name'] for s in streams]
    if stream:
        pick = [s for s, n in zip(streams, names) if stream.lower() in n.lower()]
        if not pick:
            raise ValueError('no stream matching %r; streams: %s' % (stream, ', '.join(names)))
        main = pick[0]
    else:
        lfp = [s for s, n in zip(streams, names) if 'LFP' in n.upper()]
        main = lfp[0] if lfp else max(streams, key=lambda s: int(s['num_channels']))
    rec = _open_stream(rec_dir, main)
    probe = _settings_probe(rec_dir)
    if probe is not None and len(probe.channel) >= rec.n_channels:
        rec.probe = probe.subset(range(rec.n_channels))
    mname = main.get('stream_name') or main['folder_name']
    if 'LFP' in mname.upper():
        ap = [s for s in streams if (s.get('stream_name') or s['folder_name']).upper() ==
              mname.upper().replace('LFP', 'AP')]
        if ap:
            rec.fast = _open_stream(rec_dir, ap[0])
    rec.meta['streams'] = names
    return rec


# ------------------------------------------------------------------ legacy .continuous
_REC = np.dtype([('ts', '<i8'), ('n', '<u2'), ('rec', '<u2'), ('x', '>i2', 1024), ('m', 'u1', 10)])


def _header(p):
    with open(p, 'rb') as f:
        h = f.read(1024).decode('latin-1')
    fs = float(re.search(r'sampleRate\s*=\s*([\d.]+)', h).group(1))
    bv = float(re.search(r'bitVolts\s*=\s*([\d.eE+-]+)', h).group(1))
    return fs, bv


class LegacyRecording(Recording):
    def __init__(self, files):
        self.files = files
        self.fs, bv = _header(files[0])
        self.maps = [np.memmap(p, dtype=_REC, mode='r', offset=1024) for p in files]
        n_rec = min(len(m) for m in self.maps)
        self.n_samples = n_rec * 1024
        self.scale = np.array([_header(p)[1] for p in files]) * 1e-6   # bitVolts is in microvolts
        self.channel_names = [os.path.basename(p).rsplit('.', 1)[0] for p in files]
        self.kind = 'lf' if self.fs <= 5000 else 'wideband'
        self.fmt = 'openephys-legacy'
        self.path = os.path.dirname(files[0])
        self.meta = {}

    def read(self, s0, s1, channels=None):
        s0, s1 = self._clip(s0, s1)
        ch = range(len(self.files)) if channels is None else channels
        r0, r1 = s0 // 1024, (s1 - 1) // 1024 + 1 if s1 > s0 else s0 // 1024
        out = []
        for c in ch:
            x = np.asarray(self.maps[c]['x'][r0:r1], np.float64).ravel()
            out.append(x[s0 - r0 * 1024:s1 - r0 * 1024] * self.scale[c])
        return np.stack(out) if out else np.zeros((0, s1 - s0))


def open_legacy(path):
    files = glob.glob(os.path.join(path, '*.continuous'))
    files = [f for f in files if re.search(r'CH\d+', os.path.basename(f))] or files
    if not files:
        raise FileNotFoundError('no .continuous files in ' + path)
    files.sort(key=lambda f: [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', os.path.basename(f))])
    return LegacyRecording(files)
