# -*- coding: utf-8 -*-
"""Render the graphical abstract's 3D brain (Seahorse's stage, from the DS2 talk).

    python render_brain.py               -> ../assets/brain3d.png + brain3d.json
    python render_brain.py --probe-only  print the atlas down the M2 probe's column and stop
    python render_brain.py --try         a contact sheet of camera choices (scratch)

Light work: one page, one frame on the GPU (Playwright's Chromium, as the talk's shoot.py).
The anchors (where M2, the hippocampus, the entorhinal cortex and the probes land on the
picture) go to brain3d.json, so build_ga.py can pin PowerPoint's own labels to them.
"""
import argparse
import base64
import json
import os
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
TALK = os.path.abspath(os.path.join(ROOT, '..', '_DS2 TALK', 'code'))
SEA = os.path.abspath(os.path.join(ROOT, '..', '..', 'app', 'web', 'seahorse'))
ASSETS = os.path.join(ROOT, 'assets')
BUILD = os.path.join(ROOT, 'build')

# The lab's hippocampal probe (the KCNT1 poster's m459 site, as the DS2 talk draws it):
# CCF AP 7200, ML 7100 um, 64 contacts over DV 1400-2800 under the surface.
H_AP, H_ML = 7200, 7100
# M2 (MOs): about AP +1.7 mm, ML 0.7 mm from bregma; CCF bregma is near AP 5400, the midline ML 5700.
M_AP, M_ML = 3700, 6400
M2_COL = '#ffad5a'      # M2 in the abstract's colour (the film's ember)


def bundle():
    exe = os.environ.get('ESBUILD_BIN')
    cmd = ([exe] if exe else ['npx', '--yes', 'esbuild@0.24.2']) + [
        os.path.join(HERE, 'ga_brain.js'), '--bundle', '--format=iife', '--target=es2019', '--legal-comments=none']
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', shell=(os.name == 'nt'))
    if r.returncode:
        sys.exit(r.stderr)
    return r.stdout


def page_html():
    tags = []
    for name in ['mesh_brain', 'mesh_hpf', 'brain50']:
        with open(os.path.join(SEA, name + '.shb.gz'), 'rb') as f:
            tags.append('<script type="application/octet-stream" id="b:%s">%s</script>' % (name, base64.b64encode(f.read()).decode()))
    for name in ['kb', 'rides']:
        with open(os.path.join(SEA, name + '.json'), encoding='utf-8') as f:
            body = json.dumps(json.load(f), separators=(',', ':'), ensure_ascii=False).replace('</', '<\\/')
        tags.append('<script type="application/json" id="j:%s">%s</script>' % (name, body))
    js = bundle().replace('</script', '<\\/script')
    return ('<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:transparent;overflow:hidden}'
            '#host,#ov{position:absolute;left:0;top:0;width:1920px;height:1080px}#ov{pointer-events:none}'
            '#host .veil{display:none}#host canvas{position:absolute;left:0;top:0;width:100%!important;height:100%!important}</style></head><body><div id="host"></div><canvas id="ov"></canvas>'
            + ''.join(tags) + '<script>' + js + '</script></body></html>')


def frames(page, n=6):
    for _ in range(n):
        page.evaluate('new Promise(r => requestAnimationFrame(() => r()))')
        page.wait_for_timeout(60)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--probe-only', action='store_true')
    ap.add_argument('--try', dest='trial', action='store_true')
    ap.add_argument('--probes3d', action='store_true', help='also draw the stage probes (thin)')
    ap.add_argument('--cfg', help='JSON overrides for the camera: {"dir":[..],"dist":..,"target":[..]}')
    a = ap.parse_args()
    os.makedirs(BUILD, exist_ok=True)
    os.makedirs(ASSETS, exist_ok=True)
    html = os.path.join(BUILD, 'brain_page.html')
    with open(html, 'w', encoding='utf-8') as f:
        f.write(page_html())

    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True, args=['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'])
        ctx = br.new_context(viewport={'width': 1920, 'height': 1080}, device_scale_factor=2)
        page = ctx.new_page()
        errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: m.type == 'error' and errs.append(m.text))
        page.goto('file:///' + html.replace(os.sep, '/'))
        page.wait_for_function('window.GA_READY || window.GA_ERR', timeout=60000)
        if page.evaluate('window.GA_ERR || ""'):
            sys.exit(page.evaluate('window.GA_ERR'))

        # the M2 probe: from the brain's surface down through MOs, on its column
        col = page.evaluate('GA.column(%d, %d)' % (M_AP, M_ML))
        hcol = page.evaluate('GA.column(%d, %d)' % (H_AP, H_ML))
        surf = next(dv for dv, s in col if s and s != 'outside')
        mos = [dv for dv in range(surf, surf + 3000, 25) if page.evaluate('GA.inId(%d,%d,%d,993)' % (M_AP, dv, M_ML))]
        m_bot = max(mos) if mos else surf + 1200
        hsurf = next(dv for dv, s in hcol if s and s != 'outside')
        if a.probe_only:
            print('M2 column (AP %d, ML %d):' % (M_AP, M_ML), col[:14])
            print('  surface DV %d, MOs to DV %d (%d um deep)' % (surf, m_bot, m_bot - surf))
            print('hippocampal column (AP %d, ML %d):' % (H_AP, H_ML), hcol[:24])
            return
        m_tip = m_bot - 75
        # the hippocampal probe as the talk draws it: tip 2840 um under its own reference (DV0 of the talk), 64 contacts
        pitch = (2800 - 1400) / 63
        hprobe = {'tip': [H_AP, 2840, H_ML], 'dir': [0, 1, 0], 'contacts': 64, 'pitch': pitch, 'first': 40, 'length': 2840 + 1700}
        m2probe = {'tip': [M_AP, m_tip, M_ML], 'dir': [0, 1, 0], 'contacts': 32, 'pitch': (m_tip - surf - 100) / 31.0,
                   'first': 40, 'length': m_tip + 1700 - 0}
        W = lambda ap_, dv, ml: page.evaluate('GA.W3(%f,%f,%f)' % (ap_, dv, ml))
        # where PowerPoint's labels and probes go: world points, projected by the page
        anchors = {
            'm2': page.evaluate("GA.regionCentre('mos')"),
            'm2_top': W(M_AP, surf - 1400, M_ML), 'm2_surf': W(M_AP, surf, M_ML),
            'm2_c0': W(M_AP, surf + 100, M_ML), 'm2_tip': W(M_AP, m_tip, M_ML),
            'h_top': W(H_AP, hsurf - 1400, H_ML), 'h_surf': W(H_AP, hsurf, H_ML),
            'h_c0': W(H_AP, 1400, H_ML), 'h_tip': W(H_AP, 2840, H_ML),
            'ca1': page.evaluate("GA.hpfW('CA1')"), 'dg': page.evaluate("GA.hpfW('DG')"),
            'ec': page.evaluate("GA.regionCentre('ent')"), 'sub': page.evaluate("GA.hpfW('SUB')"),
        }
        base = {'target': [0.0, 0.45, 0.55], 'dir': [0.95, 0.45, -0.12], 'dist': 15.5, 'sr': 0, 'su': 0}
        if a.cfg:
            base.update(json.loads(a.cfg))
        regions = [
            {'key': 'mos', 'col': M2_COL, 'a': 1, 'fill': 0.30, 'lw': 2.6},
            {'key': 'ent', 'col': '#86a8ea', 'a': 0.9, 'fill': 0.06, 'lw': 2.0},
        ]
        probes = {'hprobe': hprobe, 'm2probe': m2probe} if a.probes3d else {}
        cfg = dict(base, regions=regions, anchors=anchors, **probes)

        def render(c, out):
            page.evaluate('cfg => GA.shot(cfg)', c)
            frames(page)
            at = page.evaluate('cfg => GA.shot(cfg)', c)   # the overlay again, on the settled camera
            frames(page, 3)
            page.screenshot(path=out, timeout=90000, omit_background=True)
            return at

        if a.trial:
            sheet = []
            for i, d in enumerate([[0.95, 0.42, -0.12], [0.8, 0.55, 0.25], [0.7, 0.62, -0.35], [1.0, 0.25, 0.1]]):
                p = os.path.join(BUILD, 'try_%d.png' % i)
                render(dict(cfg, dir=d), p)
                sheet.append(Image.open(p).resize((960, 540)))
            S = Image.new('RGB', (1920, 1080))
            for i, im in enumerate(sheet):
                S.paste(im, ((i % 2) * 960, (i // 2) * 540))
            S.save(os.path.join(BUILD, 'try_sheet.png'))
            print(os.path.join(BUILD, 'try_sheet.png'))
        else:
            full = os.path.join(BUILD, 'brain_full.png')
            at = render(cfg, full)
            im = Image.open(full).convert('RGBA')
            sx = im.width / 1920.0
            # the picture cropped to the brain (alpha), with room for the probes above it
            bb = im.getchannel('A').point(lambda v: 255 if v > 6 else 0).getbbox()
            tops = [at[k][1] for k in ('m2_top', 'h_top')]
            x0, y0, x1, y1 = bb[0] / sx - 24, min(bb[1] / sx, min(tops)) - 12, bb[2] / sx + 24, bb[3] / sx + 20
            crop = im.crop((int(x0 * sx), int(y0 * sx), int(x1 * sx), int(y1 * sx)))
            crop.save(os.path.join(ASSETS, 'brain3d.png'), optimize=True)
            rel = {k: [(v[0] - x0) / (x1 - x0), (v[1] - y0) / (y1 - y0)] for k, v in at.items()}
            json.dump({'anchors': rel, 'aspect': (x1 - x0) / (y1 - y0), 'px': list(crop.size), 'cfg': base,
                       'm2_probe_ccf': {'ap': M_AP, 'ml': M_ML, 'surface_dv': surf, 'tip_dv': m_tip, 'mos_to_dv': m_bot},
                       'h_probe_ccf': {'ap': H_AP, 'ml': H_ML, 'surface_dv': hsurf, 'contacts_dv': [1400, 2800]}},
                      open(os.path.join(ASSETS, 'brain3d.json'), 'w'), indent=1)
            print('brain3d.png', crop.size, 'aspect %.3f' % ((x1 - x0) / (y1 - y0)))
        if errs:
            print('page errors:', errs[:5])
        br.close()


if __name__ == '__main__':
    main()
