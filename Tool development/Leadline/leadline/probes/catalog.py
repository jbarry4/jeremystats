# -*- coding: utf-8 -*-
"""Built-in probe layouts. Neuropixels layouts give channel i = electrode i (bank 0, the default map). Passive
probes (Cambridge NeuroTech, NeuroNexus, generic linear) are listed contact by contact from the top of each shank;
which recording channel feeds which contact depends on the headstage adapter, so these need channel_order:
'top-first' (channel 0 = top contact of shank 0, then down, then the next shank), 'tip-first', or an explicit list
(contact index, top-first, for each recording channel). For any probe not listed, give a probeinterface JSON, a
Kilosort chanMap.mat, a CSV (channel,x,y[,shank]) or 'pi:<manufacturer>/<model>' (probeinterface's library).

Only the contact heights reach the models; x positions here are nominal.
"""
import re

import numpy as np

from .geometry import Probe


def _np1():
    e = np.arange(384)
    return Probe([[43.0, 11.0, 59.0, 27.0][i % 4] for i in e], 20.0 * (e // 2), [0] * 384, e,
                 'Neuropixels 1.0 (bank 0)')


def _np2_1s():
    e = np.arange(384)
    return Probe(np.where(e % 2 == 0, 27.0, 59.0), 15.0 * (e // 2), [0] * 384, e, 'Neuropixels 2.0 single shank (bank 0)')


def _np2_4s():
    x, y, sh = [], [], []
    for s in range(4):
        for e in range(96):
            x.append(s * 250.0 + (27.0 if e % 2 == 0 else 59.0))
            y.append(15.0 * (e // 2))
            sh.append(s)
    return Probe(x, y, sh, range(384), 'Neuropixels 2.0 four shanks (96 channels at the bottom of each shank)')


def linear(n, pitch, shanks=1, spacing=200.0, name=None, stagger=0.0):
    """n contacts per shank, top-first contact order; contact 0 of each shank is its top contact."""
    x, y, sh = [], [], []
    for s in range(shanks):
        for i in range(n):
            x.append(s * spacing + (stagger if i % 2 else 0.0))
            y.append(pitch * (n - 1 - i))
            sh.append(s)
    return Probe(x, y, sh, range(n * shanks), name or 'linear %d x %d um, %d shank(s)' % (n, pitch, shanks))


PASSIVE = {
    # the lab's probe: Cambridge NeuroTech H3, 64 contacts, 20 um, single shank
    'cambridge-h3': lambda: linear(64, 20.0, name='Cambridge NeuroTech H3 (64 x 20 um)'),
    'neuronexus-a1x16-50': lambda: linear(16, 50.0, name='NeuroNexus A1x16 50 um'),
    'neuronexus-a1x16-100': lambda: linear(16, 100.0, name='NeuroNexus A1x16 100 um'),
    'neuronexus-a1x32-25': lambda: linear(32, 25.0, name='NeuroNexus A1x32 25 um'),
    'neuronexus-a1x32-50': lambda: linear(32, 50.0, name='NeuroNexus A1x32 50 um'),
    'neuronexus-a1x32-100': lambda: linear(32, 100.0, name='NeuroNexus A1x32 100 um'),
    'neuronexus-a4x8-200-400': lambda: linear(8, 200.0, shanks=4, spacing=400.0, name='NeuroNexus A4x8 200 um, 400 um shanks'),
    'neuronexus-a4x16-50-200': lambda: linear(16, 50.0, shanks=4, spacing=200.0, name='NeuroNexus A4x16 50 um, 200 um shanks'),
    'neuronexus-buzsaki32': lambda: linear(8, 20.0, shanks=4, spacing=200.0, stagger=16.0,
                                           name='NeuroNexus Buzsaki32 (4 shanks x 8, 20 um steps)'),
    'neuronexus-buzsaki64': lambda: linear(8, 20.0, shanks=8, spacing=200.0, stagger=16.0,
                                           name='NeuroNexus Buzsaki64 (8 shanks x 8, 20 um steps)'),
}
ACTIVE = {'neuropixels-1.0': _np1, 'neuropixels-2.0-1shank': _np2_1s, 'neuropixels-2.0-4shank': _np2_4s}
ALIASES = {'np1': 'neuropixels-1.0', 'np1.0': 'neuropixels-1.0', 'neuropixels1': 'neuropixels-1.0',
           'np2': 'neuropixels-2.0-1shank', 'np2.0': 'neuropixels-2.0-1shank', 'np2-1s': 'neuropixels-2.0-1shank',
           'np2-4s': 'neuropixels-2.0-4shank', 'h3': 'cambridge-h3', 'a1x32': 'neuronexus-a1x32-50',
           'a1x16': 'neuronexus-a1x16-100', 'buzsaki32': 'neuronexus-buzsaki32', 'buzsaki64': 'neuronexus-buzsaki64'}


def names():
    return sorted(ACTIVE) + sorted(PASSIVE) + ['linear:N:PITCH[:SHANKS:SPACING]']


def is_passive(name):
    name = ALIASES.get(name.lower(), name.lower())
    return name in PASSIVE or name.startswith('linear:')


def make(name, channel_order=None):
    key = ALIASES.get(name.lower(), name.lower())
    if key in ACTIVE:
        return ACTIVE[key]()
    m = re.match(r'^linear:(\d+):([\d.]+)(?::(\d+):([\d.]+))?$', key)
    if m:
        p = linear(int(m.group(1)), float(m.group(2)), int(m.group(3) or 1), float(m.group(4) or 200.0))
    elif key in PASSIVE:
        p = PASSIVE[key]()
    else:
        raise ValueError('unknown probe %r; built in: %s' % (name, ', '.join(names())))
    return wire(p, channel_order)


def wire(p, channel_order):
    """Set which recording channel feeds each contact of a passive probe (contacts are listed top-first)."""
    n = len(p)
    if channel_order is None:
        raise ValueError('%s: say which recording channel feeds which contact (--channel-order top-first, '
                         'tip-first, or a file listing the contact for each channel)' % p.name)
    if isinstance(channel_order, str) and channel_order in ('top-first', 'tip-first'):
        if channel_order == 'top-first':
            ch = np.arange(n)
        else:
            # channel 0 = deepest contact of the first shank, upward, then the next shank
            ch = np.empty(n, int)
            c = 0
            for s in sorted(set(p.shank.tolist())):
                k = np.flatnonzero(p.shank == s)
                for i in k[::-1]:
                    ch[i] = c
                    c += 1
        return Probe(p.x, p.y, p.shank, ch, p.name + ', ' + channel_order)
    order = np.asarray(channel_order, int)          # order[channel] = contact index (top-first listing)
    if sorted(order.tolist()) != list(range(n)):
        raise ValueError('channel order must list each of the %d contacts once' % n)
    ch = np.empty(n, int)
    ch[order] = np.arange(n)
    return Probe(p.x, p.y, p.shank, ch, p.name + ', custom channel map')
