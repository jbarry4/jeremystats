# -*- coding: utf-8 -*-
"""Look at the DS review page the way a person would: headless Edge over the DevTools protocol (the CDP class of
_Jarvis/app/tools/ui_shots.py), the file opened from disk, a few steps, a screenshot after each, and every script
error the page threw. Run from PowerShell (Edge launched from the bash sandbox writes nothing).

    python -I page_shots.py <page.html> <out_dir> [--size 1600x2600] [--steps '[["js", settle_s, "name"], ...]']
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(HERE, '..', '..', '..', '..', '..', '_Jarvis', 'app', 'tools'))
sys.path.insert(0, TOOLS)
from ui_shots import CDP, EDGE, free_port  # noqa: E402

CATCH = ("window.__errs=[];window.addEventListener('error',e=>window.__errs.push(String(e.message)+' @'+e.lineno));"
         "window.addEventListener('unhandledrejection',e=>window.__errs.push('promise: '+String(e.reason&&e.reason.stack||e.reason)));")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('page')
    ap.add_argument('out')
    ap.add_argument('--size', default='1600x2600')
    ap.add_argument('--steps', default='')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    w, h = (int(x) for x in a.size.split('x'))
    dbg = free_port()
    profile = tempfile.mkdtemp(prefix='dsreview-shots-')
    edge = subprocess.Popen([EDGE, '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
                             '--hide-scrollbars', '--remote-allow-origins=*', '--remote-debugging-port=%d' % dbg,
                             '--user-data-dir=' + profile, '--window-size=%d,%d' % (w, h), 'about:blank'],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ws = None
        end = time.time() + 30
        while time.time() < end and not ws:
            try:
                with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % dbg, timeout=2) as r:
                    for t in json.loads(r.read().decode()):
                        if t.get('type') == 'page':
                            ws = t.get('webSocketDebuggerUrl')
                            break
            except Exception:  # noqa: BLE001
                time.sleep(0.3)
        c = CDP(ws, timeout=120)
        c.call('Page.enable')
        c.call('Page.addScriptToEvaluateOnNewDocument', {'source': CATCH})
        url = 'file:///' + os.path.abspath(a.page).replace('\\', '/')
        c.call('Page.navigate', {'url': url})
        c.until("document.querySelector('#cor') && document.readyState==='complete'", 60)
        time.sleep(3)
        if a.steps and os.path.exists(a.steps):
            steps = json.load(open(a.steps, encoding='utf-8'))
        else:
            steps = json.loads(a.steps) if a.steps else [['1', 0.5, 'start']]
        for js, settle, name in steps:
            try:
                v = c.js(js, timeout=60)
            except RuntimeError as e:
                v = 'ERROR %s' % e
            time.sleep(float(settle))
            c.shot(os.path.join(a.out, name + '.png'))
            print(name, '->', str(v)[:300])
        print('errors:', c.js('JSON.stringify(window.__errs)'))
    finally:
        edge.kill()


if __name__ == '__main__':
    main()
