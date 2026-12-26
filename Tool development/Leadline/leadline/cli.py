# -*- coding: utf-8 -*-
"""leadline command line.

  leadline read REC [--probe P] [--channel-order top-first|tip-first|FILE] [plan options] [--out DIR]
  leadline batch LIST.csv [--index N] [--out DIR]     one row per recording (columns: recording, probe,
                                                      channel_order, plan fields, out); --index for job arrays
  leadline check REC [--probe P]                      inputs only: format, rate, length, probe, shanks, plan
  leadline probes [NAME]                              the built-in probe layouts, or one of them
  leadline formats                                    the recording formats
  leadline models [--fetch URL [--sha256 HEX]] [--verify]
  leadline gui [--port 8765]                          a local page to run readings without typing commands
"""
import argparse
import csv
import json
import os
import sys

from . import __version__


def _plan_args(ap):
    g = ap.add_argument_group('plan (craniotomy and insertion; all optional)')
    g.add_argument('--plan', help='a plan file (.json or .csv with a recording column)')
    g.add_argument('--ap', type=float, dest='ap_mm', help='AP of the craniotomy from bregma, mm (+ anterior)')
    g.add_argument('--ml', type=float, dest='ml_mm', help='ML from bregma, mm (+ right, - left)')
    g.add_argument('--depth', type=float, dest='depth_mm', help='tip depth below the brain surface along the track, mm')
    g.add_argument('--tip-dv', type=float, dest='tip_dv_mm', help='or the tip depth below bregma, mm')
    g.add_argument('--ap-tilt', type=float, dest='ap_tilt_deg', default=0.0, help='degrees, + = tip points posterior')
    g.add_argument('--ml-tilt', type=float, dest='ml_tilt_deg', default=0.0, help='degrees, + = tip points lateral')
    g.add_argument('--ccf-tip', dest='ccf_tip_um', help='tip in Allen CCF um: AP,DV,LR')
    g.add_argument('--ccf-entry', dest='ccf_entry_um', help='entry point in Allen CCF um: AP,DV,LR')
    g.add_argument('--plan-sd', type=float, dest='tip_sd_um', default=500.0, help='plan uncertainty, um (500)')
    g.add_argument('--plan-sd-deg', type=float, dest='angle_sd_deg', default=5.0, help='angle uncertainty (5)')


def _plan_from(a, key=None):
    from .plan import from_dict, load
    if a.plan:
        return load(a.plan, key)
    d = {k: getattr(a, k) for k in ('ap_mm', 'ml_mm', 'depth_mm', 'tip_dv_mm', 'ap_tilt_deg', 'ml_tilt_deg',
                                    'ccf_tip_um', 'ccf_entry_um', 'tip_sd_um', 'angle_sd_deg')}
    if d['ap_mm'] is None and d['ccf_tip_um'] is None:
        return None
    return from_dict(d)


def _rec_args(ap):
    ap.add_argument('recording', help='file or folder (SpikeGLX, Open Ephys, Neuralynx, NWB, .npy/.dat, neo formats)')
    ap.add_argument('--format', dest='fmt', help='force a reader: spikeglx, openephys, openephys-legacy, neuralynx, '
                                                 'nwb, array, neo')
    ap.add_argument('--stream', help='stream or series name to read (Open Ephys, NWB, neo)')
    ap.add_argument('--probe', help='catalog name, probe file (.json/.mat/.csv/.meta/settings.xml) or '
                                    'pi:<manufacturer>/<model>; default: the geometry in the file')
    ap.add_argument('--channel-order', help='for passive probes: top-first, tip-first, or a file/list giving the '
                                            'contact (top-first) of each channel')
    ap.add_argument('--fs', type=float, help='raw binary: sampling rate')
    ap.add_argument('--n-channels', type=int, help='raw binary: channel count')
    ap.add_argument('--dtype', help='raw binary: sample type (int16)')
    ap.add_argument('--scale-uv', type=float, help='raw binary: microvolts per count')
    ap.add_argument('--neo-rawio', help='neo RawIO class name, when the extension is ambiguous')


def _kw(a):
    return {k: v for k, v in (('fs', a.fs), ('n_channels', a.n_channels), ('dtype', a.dtype),
                              ('scale_uv', a.scale_uv), ('neo_rawio', a.neo_rawio)) if v is not None}


def cmd_read(a):
    from .pipeline import read
    bad = [int(v) for v in a.bad.replace(',', ' ').split()] if a.bad else None
    res = read(a.recording, probe=a.probe, plan=_plan_from(a, a.recording), models=a.models.split(','),
               bundle=a.models_dir, bad=bad, auto_bad=not a.no_auto_bad, channel_order=a.channel_order,
               out=a.out, device=a.device, fmt=a.fmt, stream=a.stream, hippocampus=a.hippocampus,
               notch={'auto': 'auto', 'on': True, 'off': False}[a.notch], tracks=a.tracks, **_kw(a))
    print('wrote', res.get('out'))
    for w in res['warnings']:
        print('warning:', w)


def cmd_batch(a):
    with open(a.list, encoding='utf-8-sig') as fh:
        rows = list(csv.DictReader(fh))
    if a.index is not None:
        rows = [rows[a.index]]
    from .pipeline import read
    from .plan import from_dict
    for r in rows:
        out = r.get('out') or os.path.join(a.out, os.path.splitext(os.path.basename(r['recording'].rstrip('/\\')))[0])
        if os.path.exists(os.path.join(out, 'leadline_result.json')) and not a.redo:
            print('done before', r['recording'])
            continue
        plan_d = {k: v for k, v in r.items() if k not in ('recording', 'probe', 'channel_order', 'out', 'bad')}
        plan = from_dict(plan_d) if any(plan_d.get(k) for k in ('ap_mm', 'ccf_tip_um')) else None
        bad = [int(v) for v in (r.get('bad') or '').replace(',', ' ').split()] or None
        try:
            read(r['recording'], probe=r.get('probe') or None, channel_order=r.get('channel_order') or None,
                 plan=plan, bad=bad, out=out, bundle=a.models_dir, device=a.device)
        except Exception as e:  # noqa: BLE001  (one failure must not stop an array job's other rows)
            print('FAILED', r['recording'], type(e).__name__, e, flush=True)
            if a.index is not None:
                sys.exit(1)


def cmd_check(a):
    from .io import open_recording
    from .probes import resolve
    rec = open_recording(a.recording, fmt=a.fmt, stream=a.stream, **_kw(a))
    print(json.dumps(rec.describe(), indent=1))
    p = resolve(a.probe, rec, a.channel_order)
    print(json.dumps(p.summary(), indent=1))
    plan = _plan_from(a, a.recording)
    if plan:
        print('plan:', json.dumps({k: v for k, v in plan.to_dict().items() if v not in (None, '', [])}))
    notes = []
    if rec.duration_s < 180:
        notes.append('shorter than 3 minutes')
    for s in p.summary()['shanks']:
        if s['row_pitch_um'] and s['row_pitch_um'] > 40:
            notes.append('shank %d: rows %.0f um apart; Leadline bins are 40 um, so some bins will be empty'
                         % (s['shank'], s['row_pitch_um']))
    print('ok' if not notes else 'notes: ' + '; '.join(notes))


def cmd_probes(a):
    from .probes import catalog
    if a.name:
        p = catalog.make(a.name, 'top-first') if catalog.is_passive(a.name) else catalog.make(a.name)
        print(json.dumps(p.summary(), indent=1))
    else:
        for n in catalog.names():
            print(n)


def cmd_formats(_):
    from .io import FORMATS
    for k, v in FORMATS.items():
        print('%-15s %s' % (k, v))


def cmd_models(a):
    from . import bundle as B
    if a.fetch:
        man = B.fetch(a.fetch, a.models_dir or B.DEFAULT, a.sha256)
        print('installed', man.get('version'))
    p = B.locate(a.models_dir)
    man = B.verify(p, full=a.verify)
    print(p, man.get('version'), len(man.get('files', {})), 'files', 'verified' if a.verify else '')


def cmd_gui(a):
    from .gui.server import serve
    serve(a.port, a.models_dir)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='leadline', description='Where is my probe? (Leadline %s)' % __version__)
    ap.add_argument('--version', action='version', version=__version__)
    sub = ap.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('read', help='read one recording')
    _rec_args(r)
    _plan_args(r)
    r.add_argument('--out', default='leadline_out')
    r.add_argument('--models', default='brain,hippocampus', help='brain, hippocampus or both')
    r.add_argument('--models-dir', help='model bundle folder (default $LEADLINE_MODELS or ~/.leadline/models)')
    r.add_argument('--bad', help='bad channels (recording channel indices), comma separated')
    r.add_argument('--no-auto-bad', action='store_true', help='skip the bad-contact screen')
    r.add_argument('--hippocampus', default='auto', choices=['auto', 'always', 'never'])
    r.add_argument('--notch', default='auto', choices=['auto', 'on', 'off'], help='50/60 Hz notch for Hippocampus')
    r.add_argument('--tracks', type=int, default=3, help='tracks to report (0 = no track search)')
    r.add_argument('--device', default='cpu', help='cpu or cuda')
    r.set_defaults(func=cmd_read)
    b = sub.add_parser('batch', help='read every recording of a CSV list (HPC job arrays: --index)')
    b.add_argument('list')
    b.add_argument('--index', type=int)
    b.add_argument('--out', default='leadline_out')
    b.add_argument('--models-dir')
    b.add_argument('--device', default='cpu')
    b.add_argument('--redo', action='store_true')
    b.set_defaults(func=cmd_batch)
    c = sub.add_parser('check', help='check the inputs without running the models')
    _rec_args(c)
    _plan_args(c)
    c.set_defaults(func=cmd_check)
    p = sub.add_parser('probes', help='list the built-in probes, or show one')
    p.add_argument('name', nargs='?')
    p.set_defaults(func=cmd_probes)
    f = sub.add_parser('formats', help='list the recording formats')
    f.set_defaults(func=cmd_formats)
    m = sub.add_parser('models', help='install or check the model bundle')
    m.add_argument('--fetch')
    m.add_argument('--sha256')
    m.add_argument('--verify', action='store_true')
    m.add_argument('--models-dir')
    m.set_defaults(func=cmd_models)
    g = sub.add_parser('gui', help='open the local page')
    g.add_argument('--port', type=int, default=8765)
    g.add_argument('--models-dir')
    g.set_defaults(func=cmd_gui)
    a = ap.parse_args(argv)
    a.func(a)


if __name__ == '__main__':
    main()
