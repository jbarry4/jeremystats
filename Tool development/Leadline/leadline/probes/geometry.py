# -*- coding: utf-8 -*-
"""Probe geometry: one entry per recording channel that sits on an electrode.

x, y    contact position in um on the probe face; y is the height along the shank (larger = nearer the brain
        surface, any origin). Only y matters to the models; x separates columns and shanks.
shank   shank index (each shank is read on its own)
channel the recording's channel index (column of the file) wired to that contact
"""
import numpy as np


class Probe:
    def __init__(self, x, y, shank, channel, name='probe'):
        self.x = np.asarray(x, float)
        self.y = np.asarray(y, float)
        self.shank = np.asarray(shank, int)
        self.channel = np.asarray(channel, int)
        self.name = name
        n = len(self.x)
        if not (len(self.y) == len(self.shank) == len(self.channel) == n):
            raise ValueError('probe arrays differ in length')
        if n and len(np.unique(self.channel)) != n:
            raise ValueError('a recording channel is wired to two contacts')
        if n and not np.isfinite(self.y).all():
            raise ValueError('contact heights must be finite')

    def __len__(self):
        return len(self.x)

    def subset(self, idx):
        idx = np.asarray(list(idx), int)
        return Probe(self.x[idx], self.y[idx], self.shank[idx], self.channel[idx], self.name)

    def shanks(self):
        return sorted(int(s) for s in np.unique(self.shank))

    def rows(self, shank, exclude=()):
        """[(height_um, [channels])] of one shank, dorsal (highest y) first; contacts within 1 um share a row."""
        ex = set(int(c) for c in exclude)
        k = np.flatnonzero(self.shank == shank)
        ys = self.y[k]
        order = np.argsort(-ys, kind='stable')
        out = []
        for i in order:
            c = int(self.channel[k[i]])
            if out and abs(out[-1][0] - ys[i]) < 1.0:
                if c not in ex:
                    out[-1][1].append(c)
                continue
            out.append([float(ys[i]), [] if c in ex else [c]])
        return [(h, ch) for h, ch in out]

    def summary(self):
        out = {'name': self.name, 'contacts': int(len(self)), 'shanks': []}
        for s in self.shanks():
            k = self.shank == s
            ys = np.unique(np.round(self.y[k], 1))
            d = np.diff(np.sort(ys))
            out['shanks'].append({'shank': s, 'contacts': int(k.sum()), 'rows': int(len(ys)),
                                  'span_um': float(ys.max() - ys.min()) if len(ys) else 0.0,
                                  'row_pitch_um': float(np.median(d)) if len(d) else None})
        return out

    def to_dict(self):
        return {'name': self.name, 'x': self.x.tolist(), 'y': self.y.tolist(), 'shank': self.shank.tolist(),
                'channel': self.channel.tolist()}

    @classmethod
    def from_dict(cls, d):
        return cls(d['x'], d['y'], d.get('shank', [0] * len(d['x'])), d.get('channel', list(range(len(d['x'])))),
                   d.get('name', 'probe'))
