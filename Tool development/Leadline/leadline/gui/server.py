# -*- coding: utf-8 -*-
"""Leadline's local page: `leadline gui` opens http://127.0.0.1:8765 in the browser.

Standard library only. The page sends the form (recording path, probe, plan) to this server, which runs
leadline.read in a background thread on this machine and streams its log back; when the reading is done the page
shows the report. Nothing leaves the machine: the server listens on 127.0.0.1 only.
"""
import json
import os
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
JOBS = {}
LOCK = threading.Lock()


def _num(v):
    if v in (None, ''):
        return None
    return float(v)


def _plan(f):
    if not f.get('ap_mm') and not f.get('ccf_tip_um'):
        return None
    d = {k: f.get(k) for k in ('ap_mm', 'ml_mm', 'depth_mm', 'tip_dv_mm', 'ap_tilt_deg', 'ml_tilt_deg', 'tip_sd_um',
                               'angle_sd_deg', 'ccf_tip_um', 'ccf_entry_um', 'note') if f.get(k) not in (None, '')}
    from ..plan import from_dict
    return from_dict(d)


def _run(job, f, models_dir):
    log = JOBS[job]['log']

    def say(msg):
        with LOCK:
            log.append(str(msg))
    try:
        from ..pipeline import read
        kw = {k: f[k] for k in ('fs', 'n_channels', 'dtype', 'scale_uv') if f.get(k) not in (None, '')}
        for k in ('fs', 'scale_uv'):
            if k in kw:
                kw[k] = float(kw[k])
        if 'n_channels' in kw:
            kw['n_channels'] = int(kw['n_channels'])
        bad = [int(v) for v in (f.get('bad') or '').replace(',', ' ').split()] or None
        res = read(f['recording'], probe=f.get('probe') or None, channel_order=f.get('channel_order') or None,
                   plan=_plan(f), bad=bad, out=f.get('out') or os.path.join(os.path.dirname(f['recording']),
                                                                        'leadline_out'),
                   bundle=models_dir, fmt=f.get('format') or None, hippocampus=f.get('hippocampus') or 'auto',
                   log=say, **kw)
        JOBS[job]['out'] = res.get('out')
        JOBS[job]['state'] = 'done'
    except Exception as e:  # noqa: BLE001  (the page shows the error)
        say('ERROR: %s: %s' % (type(e).__name__, e))
        say(traceback.format_exc())
        JOBS[job]['state'] = 'failed'


def _check(f):
    from ..io import open_recording
    from ..probes import resolve
    kw = {k: f[k] for k in ('fs', 'n_channels', 'dtype', 'scale_uv') if f.get(k) not in (None, '')}
    for k in ('fs', 'scale_uv'):
        if k in kw:
            kw[k] = float(kw[k])
    if 'n_channels' in kw:
        kw['n_channels'] = int(kw['n_channels'])
    rec = open_recording(f['recording'], fmt=f.get('format') or None, **kw)
    p = resolve(f.get('probe') or None, rec, f.get('channel_order') or None)
    plan = _plan(f)
    return {'recording': rec.describe(), 'probe': p.summary(),
            'plan': {k: v for k, v in plan.to_dict().items() if v not in (None, '', [])} if plan else None,
            'probe_xy': {'x': p.x.tolist(), 'y': p.y.tolist(), 'shank': p.shank.tolist()}}


class H(BaseHTTPRequestHandler):
    models_dir = None

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype='application/json'):
        b = body if isinstance(body, bytes) else body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(b)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ('/', '/index.html'):
            return self._send(200, open(os.path.join(HERE, 'index.html'), 'rb').read(), 'text/html; charset=utf-8')
        if u.path == '/api/probes':
            from ..probes import catalog
            return self._send(200, json.dumps(catalog.names()))
        if u.path == '/api/job':
            q = parse_qs(u.query)
            j = JOBS.get(q.get('id', [''])[0])
            if not j:
                return self._send(404, '{}')
            n = int(q.get('from', ['0'])[0])
            with LOCK:
                return self._send(200, json.dumps({'state': j['state'], 'log': j['log'][n:], 'n': len(j['log']),
                                                   'out': j.get('out')}))
        if u.path == '/report':
            q = parse_qs(u.query)
            j = JOBS.get(q.get('id', [''])[0])
            if not j or not j.get('out'):
                return self._send(404, 'no report yet', 'text/plain')
            return self._send(200, open(os.path.join(j['out'], 'report.html'), 'rb').read(),
                              'text/html; charset=utf-8')
        return self._send(404, 'not found', 'text/plain')

    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0)
        f = json.loads(self.rfile.read(n) or b'{}')
        if not f.get('recording'):
            return self._send(400, json.dumps({'error': 'give the recording path'}))
        if self.path == '/api/check':
            try:
                return self._send(200, json.dumps(_check(f)))
            except Exception as e:  # noqa: BLE001
                return self._send(200, json.dumps({'error': '%s: %s' % (type(e).__name__, e)}))
        if self.path == '/api/read':
            job = '%d' % (len(JOBS) + 1)
            JOBS[job] = {'state': 'running', 'log': []}
            threading.Thread(target=_run, args=(job, f, self.models_dir), daemon=True).start()
            return self._send(200, json.dumps({'id': job}))
        return self._send(404, '{}')


def serve(port=8765, models_dir=None, open_browser=True):
    H.models_dir = models_dir
    srv = ThreadingHTTPServer(('127.0.0.1', port), H)
    url = 'http://127.0.0.1:%d/' % port
    print('Leadline page at', url, '(Ctrl+C to stop)')
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
