# -*- coding: utf-8 -*-
"""Build the talk: one self-contained HTML file that runs offline anywhere.

    python build.py                 -> ../DS2_Talk_Farrell2024.html
    python build.py --out X.html    another name
    python build.py --dev           unminified JS (for debugging)

What goes in:
  src/*.js          bundled by esbuild into one classic script (no modules, so
                    it runs from file://, where browsers refuse module imports)
  src/deck.css      and the fonts (Inter, JetBrains Mono; OFL) as data URLs
  ../assets/figs    the talk's pictures (extract_figs.py made them from the .pptx)
  Seahorse          the atlas and the cells, as Seahorse ships them
                    (_Jarvis/app/web/seahorse/*.shb.gz, kb.json, rides.json),
                    plus ../assets/aac1.shb.gz (place_chandelier.py)

Each data file is a <script type="application/octet-stream"> (base64) that the
browser never executes; data.js decodes them. Needs Node (npx fetches
esbuild 0.24.2 the first time). The house limit is 50 MB a file; this lands
near 30.
"""
import argparse
import base64
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
APP = os.path.abspath(os.path.join(ROOT, '..', '..', 'app'))
SEA = os.path.join(APP, 'web', 'seahorse')
SRC = os.path.join(HERE, 'src')
ASSETS = os.path.join(ROOT, 'assets')
ESBUILD = 'esbuild@0.24.2'

BLOBS = ['mesh_brain', 'mesh_hpf', 'mesh_lamina', 'cells', 'brain50', 'hip20', 'fine10']


def bundle(dev):
    entry = os.path.join(SRC, 'main.js')
    cmd = ['npx', '--yes', ESBUILD, entry, '--bundle', '--format=iife', '--target=es2019', '--legal-comments=none',
           '--charset=utf8', '--log-level=warning']
    if not dev:
        cmd.append('--minify')
    local = os.environ.get('ESBUILD_BIN')
    if local:
        cmd = [local] + cmd[3:]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', shell=(os.name == 'nt' and not local))
    if r.returncode != 0:
        print(r.stderr)
        sys.exit('esbuild failed')
    if r.stderr.strip():
        print(r.stderr)
    return r.stdout


def b64(path):
    with open(path, 'rb') as f:
        return base64.b64encode(f.read()).decode('ascii')


def font_css():
    f = os.path.join(ASSETS, 'fonts')
    out = []
    for fam, fn, style in [('InterDeck', 'inter-var-latin.woff2', 'normal'), ('InterDeck', 'inter-var-latin-italic.woff2', 'italic'),
                           ('MonoDeck', 'jbmono-latin.woff2', 'normal')]:
        p = os.path.join(f, fn)
        if not os.path.exists(p):
            continue
        out.append("@font-face{font-family:'%s';font-style:%s;font-weight:100 900;font-display:block;src:url(data:font/woff2;base64,%s) format('woff2');}"
                   % (fam, style, b64(p)))
    return '\n'.join(out)


def script_tag(kind, id_, body, extra=''):
    return '<script type="%s" id="%s"%s>%s</script>\n' % (kind, id_, extra, body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(ROOT, 'DS2_Talk_Farrell2024.html'))
    ap.add_argument('--dev', action='store_true')
    a = ap.parse_args()

    js = bundle(a.dev)
    css = open(os.path.join(SRC, 'deck.css'), encoding='utf-8').read()
    html = open(os.path.join(SRC, 'index.html'), encoding='utf-8').read()

    data = []
    sizes = {}
    for name in BLOBS:
        p = os.path.join(SEA, name + '.shb.gz')
        data.append(script_tag('application/octet-stream', 'b:' + name, b64(p)))
        sizes[name] = os.path.getsize(p)
    aac = os.path.join(ASSETS, 'aac1.shb.gz')
    if os.path.exists(aac):
        data.append(script_tag('application/octet-stream', 'b:aac1', b64(aac)))
        sizes['aac1'] = os.path.getsize(aac)
    for name in ['kb', 'rides']:
        with open(os.path.join(SEA, name + '.json'), encoding='utf-8') as f:
            body = json.dumps(json.load(f), separators=(',', ':'), ensure_ascii=False).replace('</', '<\\/')
        data.append(script_tag('application/json', 'j:' + name, body))
    figdir = os.path.join(ASSETS, 'figs')
    man = json.load(open(os.path.join(figdir, 'manifest.json')))
    for name in man:
        p = os.path.join(figdir, name + '.webp')
        data.append(script_tag('text/plain', 'f:' + name, b64(p), ' data-type="image/webp"'))
        sizes['fig:' + name] = os.path.getsize(p)
    data.append(script_tag('application/json', 'j:figs', json.dumps({k: {'w': v['w'], 'h': v['h']} for k, v in man.items()})))
    # the 3D scenes as still pictures, for lite mode and for a browser without WebGL 2 (shoot.py --stills)
    sdir = os.path.join(ASSETS, 'stills')
    if os.path.isdir(sdir):
        for f in sorted(os.listdir(sdir)):
            if f.endswith('.jpg'):
                p = os.path.join(sdir, f)
                data.append(script_tag('text/plain', 's:' + f[:-4], b64(p)))
                sizes['still:' + f] = os.path.getsize(p)

    out = (html.replace('/*FONTS*/', font_css())
               .replace('/*CSS*/', css)
               .replace('<!--DATA-->', ''.join(data))
               .replace('/*JS*/', js.replace('</script', '<\\/script')))
    with open(a.out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(out)
    mb = os.path.getsize(a.out) / 1e6
    print('wrote %s  %.1f MB  (js %.0f KB, 3D data %.1f MB, pictures %.1f MB, 3D stills %.1f MB)'
          % (a.out, mb, len(js) / 1024, sum(v for k, v in sizes.items() if ':' not in k or k == 'aac1') / 1e6,
             sum(v for k, v in sizes.items() if k.startswith('fig:')) / 1e6,
             sum(v for k, v in sizes.items() if k.startswith('still:')) / 1e6))
    if mb > 48:
        print('WARNING: over the 50 MB house limit soon')


if __name__ == '__main__':
    main()
