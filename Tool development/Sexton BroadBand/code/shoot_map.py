# -*- coding: utf-8 -*-
"""Open the coverage map in headless Edge over DevTools, run steps, take shots.

    python -I shoot_map.py <html> <outdir> [--size 1600x1000] [--gpu]

Reuses the hand-rolled CDP client in _Jarvis/app/tools/ui_shots.py. Prints
console errors and how long the first smoothing took, so a broken page reads
as broken rather than as a blank picture.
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
TOOLS = os.path.normpath(os.path.join(HERE, '..', '..', '..', '_Jarvis', 'app', 'tools'))
sys.path.insert(0, TOOLS)
from ui_shots import CDP, EDGE, free_port  # noqa: E402

STEPS = [
    ('00_dark', "document.querySelector('.theme [data-theme=dark]').click()"),
    ('01_hpf_tracks', "document.querySelector('.theme [data-theme=light]').click()"),
    ('02_hpf_ctx', "document.querySelector('#segMeasure [data-v=ctx]').click()"),
    ('03_hpf_sites_fold', "document.querySelector('#segMeasure [data-v=sites]').click();"
                          "document.querySelector('#segFold [data-v=fold]').click()"),
    ('04_brain', "document.querySelector('#segMeasure [data-v=tracks]').click();"
                 "document.querySelector('#segFold [data-v=as]').click();"
                 "document.querySelector('#segGrid [data-v=brain]').click()"),
    ('09_model_set', "document.querySelector('#segGrid [data-v=hpf]').click();"
                     "document.querySelector('.theme [data-theme=dark]').click();"
                     "document.querySelector('#segPreset button').click()"),
    ('07_about_only',"document.querySelector('.theme [data-theme=dark]').click();"
                      "document.querySelector('#segPrec [data-t=Absolute]').click();"
                      "document.querySelector('#segPrec [data-t=Accurate]').click()"),
    ('08_absolute_only', "document.querySelector('#segPrec [data-t=Absolute]').click();"
                         "document.querySelector('#segPrec [data-t=About]').click()"),
    ('06_held_dark',"document.querySelector('.theme [data-theme=dark]').click();"
                     "document.querySelector('#segHeld [data-v=held]').click()"),
    ('05_dark_ctx_sagittal', "document.querySelector('#segGrid [data-v=hpf]').click();"
                             "document.querySelector('.theme [data-theme=dark]').click();"
                             "document.querySelector('#segMeasure [data-v=ctx]').click();"
                             "document.querySelector('#segPlane [data-v=sagittal]').click()"),
]
_DONE = ";document.getElementById('busy').dataset.ms='stage'"  # a stage change does not re-smooth
STEPS += [
    ('11_stage_training', "document.querySelector('.theme [data-theme=light]').click();"
                          "document.querySelector('#segPlane [data-v=coronal]').click();"
                          "document.querySelector('#segStage [data-v=training]').click()" + _DONE),
    ('12_stage_refined', "document.querySelector('#segStage [data-v=refined]').click()" + _DONE),
    ('13_stage_heldout', "document.querySelector('#segStage [data-v=heldout]').click()" + _DONE),
    ('14_stage_pten', "document.querySelector('#segStage [data-v=pten]').click()" + _DONE),
    ('15_stage_pten_dark', "document.querySelector('.theme [data-theme=dark]').click()" + _DONE),
    ('16_pten_table', "document.querySelector('.theme [data-theme=light]').click();"
                      "document.getElementById('ptenCard').scrollIntoView()" + _DONE),
    ('17_card_heldout', "document.querySelector('#segStage [data-v=heldout]').click();"
                        "document.getElementById('modelCard').scrollIntoView()" + _DONE),
    ('18_card_pten', "document.querySelector('#segStage [data-v=pten]').click();"
                     "document.getElementById('modelCard').scrollIntoView()" + _DONE),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('html')
    ap.add_argument('out')
    ap.add_argument('--size', default='1600x1000')
    ap.add_argument('--gpu', action='store_true')
    ap.add_argument('--only', default='')
    a = ap.parse_args()
    w, h = (int(x) for x in a.size.split('x'))
    os.makedirs(a.out, exist_ok=True)
    dbg = free_port()
    profile = tempfile.mkdtemp(prefix='sexton-shots-')
    edge = subprocess.Popen([EDGE, '--headless=new'] +
                            (['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader']
                             if a.gpu else ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']) +
                            ['--no-first-run', '--no-default-browser-check', '--hide-scrollbars',
                             '--allow-file-access-from-files', '--remote-allow-origins=*',
                             '--remote-debugging-port=%d' % dbg, '--user-data-dir=' + profile,
                             '--window-size=%d,%d' % (w, h), 'about:blank'],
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
        cdp = CDP(ws, timeout=120)
        cdp.call('Page.enable')
        cdp.call('Runtime.enable')
        cdp.call('Emulation.setDeviceMetricsOverride', {'width': w, 'height': h, 'deviceScaleFactor': 1,
                                                        'mobile': False})
        # collect console errors
        cdp.js("window.__errs=[];window.addEventListener('error',e=>__errs.push(String(e.message)));"
               "window.addEventListener('unhandledrejection',e=>__errs.push('rej '+String(e.reason)));")
        url = 'file:///' + os.path.abspath(a.html).replace('\\', '/')
        cdp.call('Page.navigate', {'url': url})
        cdp.pump(2)
        cdp.js("window.__errs=window.__errs||[];window.addEventListener('error',e=>__errs.push(String(e.message)));"
               "window.addEventListener('unhandledrejection',e=>__errs.push('rej '+String(e.reason)));")
        ok = cdp.until("document.getElementById('summary').textContent.indexOf('recording sites')>=0 && "
                       "document.getElementById('busy').style.display==='none' && !!document.getElementById('busy').dataset.ms",
                       limit=180)
        print('ready', ok, 'first smoothing ms', cdp.js("document.getElementById('busy').dataset.ms"))
        for name, js in STEPS:
            if a.only and a.only not in name:
                continue
            cdp.js("document.getElementById('busy').dataset.ms='';" + js)
            cdp.until("document.getElementById('busy').style.display==='none' && !!document.getElementById('busy').dataset.ms",
                      limit=180)
            cdp.pump(2.5)
            print(name, 'ms', cdp.js("document.getElementById('busy').dataset.ms"))
            cdp.shot(os.path.join(a.out, name + '.png'))
        print('errors', cdp.js('JSON.stringify(window.__errs||[])'))
        print('scrollWidth', cdp.js('document.documentElement.scrollWidth'), 'clientWidth',
              cdp.js('document.documentElement.clientWidth'))
    finally:
        edge.kill()


if __name__ == '__main__':
    main()
