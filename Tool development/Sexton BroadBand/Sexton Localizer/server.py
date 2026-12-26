# -*- coding: utf-8 -*-
"""Sexton Localizer: a small local web app that says where a probe sits in the hippocampus, and why.

    python server.py            (or double-click "Start Sexton Localizer.bat"); then http://127.0.0.1:8771

Standard library HTTP server + the Sexton code (numpy, scipy, torch on the CPU). It binds to 127.0.0.1 only.
Pages: Recordings (the library, and "Localize a recording"), one page per localization (calls and evidence), Live
(stream mode: replay a recording as if it were arriving, or connect to the rig through the Lucidify bridge).
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from engine import core  # noqa: E402

MIME = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
        '.json': 'application/json', '.png': 'image/png', '.svg': 'image/svg+xml', '.csv': 'text/csv; charset=utf-8',
        '.ico': 'image/x-icon', '.woff2': 'font/woff2'}
VERSION = '0.1 (2026-12-15)'


class App:
    def __init__(self):
        self.cfg = core.load_config()
        self.env = core.setup(self.cfg)
        for k in ('localizations', 'models'):
            os.makedirs(self.cfg[k], exist_ok=True)
        self.jobs = {}
        self.lock = threading.Lock()
        self.stream = None

    def job_running(self):
        return any(not j.state()['done'] for j in self.jobs.values())


APP = None


def pick_dialog(kind, start):
    """A native Windows folder or file chooser, run in its own process so the server never waits on a GUI loop."""
    code = ("import tkinter as tk, sys\nfrom tkinter import filedialog\nr = tk.Tk(); r.withdraw(); "
            "r.attributes('-topmost', True)\n"
            "p = filedialog.askdirectory(initialdir=sys.argv[2] or None, title='Choose the recording folder') "
            "if sys.argv[1] == 'folder' else filedialog.askopenfilename(initialdir=sys.argv[2] or None, "
            "title='Choose a recording file', filetypes=[('Recordings', '*.ncs *.npz *.dat *.bin'), ('All files', '*.*')])\n"
            "print(p or '')\n")
    try:
        r = subprocess.run([sys.executable, '-c', code, kind, start or ''], capture_output=True, text=True,
                           timeout=600)
        return os.path.normpath(r.stdout.strip()) if r.stdout.strip() else ''
    except Exception:  # noqa: BLE001
        return ''


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype, extra=None):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, allow_nan=False, default=str).encode('utf-8'), 'application/json')

    def _static(self, rel):
        p = os.path.normpath(os.path.join(HERE, 'web', rel))
        if not p.startswith(os.path.join(HERE, 'web')) or not os.path.isfile(p):
            return self._send(404, b'not found', 'text/plain')
        with open(p, 'rb') as f:
            return self._send(200, f.read(), MIME.get(os.path.splitext(p)[1].lower(), 'application/octet-stream'))

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path in ('/', '/index.html'):
                return self._static('index.html')
            if u.path.startswith('/web/'):
                return self._static(u.path[len('/web/'):])
            if u.path == '/api/status':
                from engine import localize
                return self._json({'version': VERSION, 'code': self_where(), 'bundles': [
                    {k: b.get(k) for k in ('name', 'title', 'what', 'members', 'size', 'note')}
                    for b in localize.bundles(APP.cfg['models'])],
                    'default_bundle': APP.cfg['default_bundle'], 'stream_bundle': APP.cfg['stream_bundle'],
                    'probe': APP.cfg['probe'], 'jobs': [j.state() for j in APP.jobs.values() if not j.state()['done']],
                    'stream': APP.stream.summary() if APP.stream else None,
                    'lucidify': lucidify_info()})
            if u.path == '/api/library':
                from engine import jobs
                return self._json(jobs.library(APP.cfg))
            if u.path == '/api/loc':
                p = os.path.join(APP.cfg['localizations'], os.path.basename(q['id']), 'localization.json')
                with open(p, 'rb') as f:
                    return self._send(200, f.read(), 'application/json')
            if u.path == '/api/loc/csv':
                p = os.path.join(APP.cfg['localizations'], os.path.basename(q['id']), 'calls.csv')
                with open(p, 'rb') as f:
                    return self._send(200, f.read(), 'text/csv; charset=utf-8',
                                      {'Content-Disposition': 'attachment; filename="%s_calls.csv"' % os.path.basename(q['id'])})
            if u.path == '/api/atlas':
                return self._json(atlas_view(q['id']))
            if u.path == '/api/job':
                j = APP.jobs.get(q.get('id', ''))
                return self._json(j.state() if j else {'error': 'no such job', 'done': True})
            if u.path.startswith('/api/stream/'):
                from engine import stream
                return self._json(stream.api_get(APP, u.path[len('/api/stream/'):], q))
            if u.path == '/api/stream_view':
                from engine import stream
                head, body = stream.view(APP, q)
                if head is None:
                    return self._send(204, b'', 'application/octet-stream')
                hb = json.dumps(head, allow_nan=False).encode()
                import struct
                return self._send(200, struct.pack('<I', len(hb)) + hb + body, 'application/octet-stream')
            return self._send(404, b'not found', 'text/plain')
        except FileNotFoundError:
            return self._json({'error': 'not found'}, 404)
        except Exception as e:  # noqa: BLE001
            return self._json({'error': '%s: %s' % (type(e).__name__, e)}, 500)

    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0)
        try:
            body = json.loads(self.rfile.read(n) or b'{}')
        except ValueError:
            body = {}
        p = urlparse(self.path).path
        try:
            if p == '/api/pick':
                return self._json({'path': pick_dialog(body.get('kind', 'folder'), body.get('start', ''))})
            if p == '/api/inspect':
                return self._json(inspect(body))
            if p == '/api/locate':
                return self._json(locate(body))
            if p == '/api/localize':
                from engine import jobs
                with APP.lock:
                    if APP.job_running():
                        return self._json({'error': 'A localization is already running; it is in the list above.'}, 409)
                    j = jobs.Job(APP, body)
                    APP.jobs[j.id] = j
                    j.start()
                return self._json({'job': j.id})
            if p == '/api/job/stop':
                j = APP.jobs.get(body.get('id', ''))
                if j:
                    j.stop_flag.set()
                return self._json({'ok': True})
            if p == '/api/loc/reread':  # the same built recording read with another model bundle (no raw reading)
                from engine import jobs
                L = jobs.load(APP.cfg, body['id'])
                with APP.lock:
                    if APP.job_running():
                        return self._json({'error': 'A localization is already running.'}, 409)
                    req = {'path': L['shard'], 'name': '%s (%s)' % (L['name'], body.get('bundle')),
                           'probe': (L.get('probe') or {}).get('settings') or {},
                           'options': {'bundle': body.get('bundle'), 'mode': body.get('mode', 'full')}}
                    j = jobs.Job(APP, req)
                    APP.jobs[j.id] = j
                    j.start()
                return self._json({'job': j.id})
            if p == '/api/loc/review':
                return self._json(save_review(body))
            if p == '/api/loc/rename':
                return self._json(rename(body))
            if p == '/api/loc/remove':
                rid = os.path.basename(body['id'])
                src = os.path.join(APP.cfg['localizations'], rid)
                dst = os.path.join(APP.cfg['localizations'], '_removed', rid)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.move(src, dst)
                return self._json({'ok': True, 'moved_to': dst})
            if p.startswith('/api/stream/'):
                from engine import stream
                return self._json(stream.api_post(APP, p[len('/api/stream/'):], body))
            return self._send(404, b'not found', 'text/plain')
        except PermissionError as e:
            return self._json({'error': str(e), 'refused': True}, 403)
        except Exception as e:  # noqa: BLE001
            import traceback
            return self._json({'error': '%s: %s' % (type(e).__name__, e), 'trace': traceback.format_exc()[-800:]}, 400)


def self_where():
    return {'where': APP.env.get('where'), 'roots': APP.env.get('roots'), 'workspace': APP.cfg['workspace'],
            'localizations': APP.cfg['localizations'], 'models': APP.cfg['models']}


def lucidify_info():
    p = APP.cfg['lucidify_config']
    try:
        with open(p, encoding='utf-8') as f:
            c = json.load(f)
        return {'found': True, 'path': p, 'rig': '%s:%s' % (c.get('rig_host'), c.get('rig_port')),
                'replay_folder': c.get('replay_folder'), 'bad_channels': c.get('bad_channels'),
                'pitch_um': c.get('pitch_um'), 'has_token': bool(c.get('token'))}
    except (OSError, ValueError):
        return {'found': False, 'path': p}


def inspect(body):
    from engine import guard, readers
    det = readers.detect(body.get('path', ''))
    out = {'detected': det}
    if det['kind'] in ('missing', 'unknown', 'folder'):
        return out
    out['guard'] = guard.check(det['path'], APP.cfg['exclusions_csv'])
    probe = dict(APP.cfg['probe'])
    probe.update(body.get('probe') or {})
    if det['kind'] == 'neuralynx' and det.get('n_channels') != probe.get('n_channels'):
        probe['n_channels'] = det['n_channels']
    out['probe'] = probe
    if det['kind'] in ('neuralynx', 'binary', 'snapshot') and body.get('suggest_bad', True):
        try:
            r = readers.make_reader(det, dict(probe, bad_channels=[]))
            out['bad_suggestions'] = readers.suggest_bad(r)
        except Exception as e:  # noqa: BLE001
            out['bad_suggestions_error'] = '%s: %s' % (type(e).__name__, e)
    return out


SKIP = {'$recycle.bin', 'windows', 'program files', 'program files (x86)', 'programdata', 'appdata', 'node_modules',
        '.git', '__pycache__', 'system volume information', 'msocache', 'recovery'}


def locate(body):
    """A browser never says where a dropped folder lives, only its name and its files. Find a folder of that name
    holding files of the same names and sizes under the usual data roots (localizer.json search_roots), for at most
    about 10 s; remember what was found."""
    name = str(body.get('name') or '').strip()
    files = {f['name']: int(f['size']) for f in (body.get('files') or []) if f and f.get('name')}
    if not name:
        return {'error': 'nothing was dropped'}
    cache_p = os.path.join(APP.cfg['workspace'], 'locate_cache.json')
    try:
        cache = json.load(open(cache_p, encoding='utf-8'))
    except (OSError, ValueError):
        cache = {}

    def fits(d):
        if not files:
            return True
        hit = 0
        for fn, sz in list(files.items())[:8]:
            try:
                if os.path.getsize(os.path.join(d, fn)) == sz:
                    hit += 1
            except OSError:
                pass
        return hit >= min(3, len(files))
    for d in cache.get(name, []):
        if os.path.isdir(d) and fits(d):
            return {'path': os.path.normpath(d), 'how': 'remembered'}
    home = os.path.expanduser('~')
    roots = APP.cfg.get('search_roots') or ['D:/', 'E:/', os.path.join(home, 'Desktop'), os.path.join(home, 'Documents'),
                                             os.path.join(home, 'Downloads')]
    t0 = time.time()
    found = None
    queue = [(r, 0) for r in roots if os.path.isdir(r)]
    while queue and time.time() - t0 < 10.0 and not found:
        d, depth = queue.pop(0)
        try:
            with os.scandir(d) as it:
                for e in it:
                    if not e.is_dir(follow_symlinks=False) or e.name.lower() in SKIP or e.name.startswith('.'):
                        continue
                    if e.name == name and fits(e.path):
                        found = e.path
                        break
                    if depth < 7:
                        queue.append((e.path, depth + 1))
        except OSError:
            continue
    if found:
        cache.setdefault(name, [])
        if found not in cache[name]:
            cache[name].insert(0, found)
        try:
            json.dump(cache, open(cache_p, 'w', encoding='utf-8'), indent=1)
        except OSError:
            pass
        return {'path': os.path.normpath(found), 'how': 'searched %.1f s' % (time.time() - t0)}
    return {'error': 'A folder named "%s" with those files was not found under %s within 10 s.' % (name, ', '.join(roots))}


COLORS = {'ctx': '#B8B8B8', 'wm': '#9A9A9A', 'alv': '#7E7E7E', 'ca1so': '#9ECAE1', 'ca1sp': '#2171B5',
          'ca1sr': '#6BAED6', 'ca1slm': '#41B6C4', 'ml_up': '#A1D99B', 'gcl': '#D94801', 'hil': '#FDD049',
          'ml_lo': '#74C476', 'ca3': '#9E9AC8', 'ca2': '#BCBDDC', 'sub': '#DADAEB', 'th': '#A6761D', 'other': '#5A5A5A'}
_ATLAS_LOCK = threading.Lock()


def atlas_view(rid):
    """The localization matched to the atlas (engine/atlas_match.py), computed once and kept beside it."""
    from engine import atlas_match, jobs
    d = os.path.join(APP.cfg['localizations'], os.path.basename(rid))
    cache = os.path.join(d, 'atlas.json')
    if os.path.exists(cache):
        with open(cache, encoding='utf-8') as f:
            got = json.load(f)
        if 'tracks' in (got.get('match') or {}) or 'error' in got:  # older caches lack the haze's tracks: redo them
            return got
    L = jobs.load(APP.cfg, rid)
    res = L['result']
    rows = L['probe']['rows']
    with _ATLAS_LOCK:
        m = atlas_match.match(res['P'], [r['depth_um'] for r in rows], [r['bad'] for r in rows], res['classes'])
        if m is None:
            return {'error': 'no atlas track fits this probe'}
        img, ext = atlas_match.coronal_png(m['ap_mm'], COLORS, ml_range=(0.0, 3.0), dv_range=(400.0, 3400.0))
    out = {'match': m, 'image': img, 'extent': ext, 'colors': COLORS}
    with open(cache, 'w', encoding='utf-8') as f:
        json.dump(jobs.clean(out), f)
    return out


def save_review(body):
    """An expert's check of a localization (agree / move a border / note), saved beside it with the time. These are
    kept as review notes; whether they may ever train anything is the lab's decision (the PTEN baselines never)."""
    from engine import jobs
    L = jobs.load(APP.cfg, body['id'])
    rv = L.get('review') or {'history': []}
    entry = {'when': time.strftime('%Y-%m-%d %H:%M:%S'), 'verdict': body.get('verdict'), 'note': body.get('note', ''),
             'borders_um': body.get('borders_um') or {}, 'who': body.get('who', '')}
    rv['history'].append(entry)
    rv['last'] = entry
    L['review'] = rv
    jobs.save(APP.cfg, L)
    return {'ok': True, 'review': rv}


def rename(body):
    from engine import jobs
    L = jobs.load(APP.cfg, body['id'])
    L['name'] = str(body.get('name') or L['name'])[:200]
    jobs.save(APP.cfg, L)
    return {'ok': True}


def main():
    global APP
    APP = App()
    port = int(APP.cfg.get('http_port', 8771))

    class Server(ThreadingHTTPServer):
        allow_reuse_address = False
        daemon_threads = True
    try:
        srv = Server(('127.0.0.1', port), Handler)
    except OSError:
        sys.exit('port %d is in use: the localizer is probably running already (or set http_port in localizer.json)' % port)
    print('Sexton Localizer %s on http://127.0.0.1:%d   (code: %s; Ctrl+C to quit)' % (VERSION, port, APP.env['where']),
          flush=True)
    if '--open' in sys.argv:
        import webbrowser
        threading.Timer(1.0, lambda: webbrowser.open('http://127.0.0.1:%d/' % port)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    if APP.stream:
        APP.stream.stop()


if __name__ == '__main__':
    main()
