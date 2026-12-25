# -*- coding: utf-8 -*-
"""Screenshots of the built talk, for checking it (and for the PDF of stills).

    python shoot.py 1.1 2.3 5            slide.beat (beat 1 if left out), played forward from the beat before
    python shoot.py all                  the last build of every slide
    python shoot.py every                every build of every slide
    python shoot.py --size 1280x720 ...  another window size (the talk scales)
    python shoot.py --out DIR ...

Each shot lands as DIR/sNN_bMM.png. The page's errors are printed. Uses
Playwright's Chromium on the GPU (as the Seahorse film does).
"""
import argparse
import os
import sys
import time

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
DEFAULT_OUT = os.path.join(os.environ.get('TEMP', HERE), 'ds2_shots')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('shots', nargs='*')
    ap.add_argument('--file', default=os.path.join(ROOT, 'DS2_Talk_Farrell2024.html'))
    ap.add_argument('--size', default='1920x1080')
    ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--wait', type=float, default=3.2, help='seconds after a beat starts')
    ap.add_argument('--full', action='store_true', help='wait for the whole atlas first')
    ap.add_argument('--headed', action='store_true')
    ap.add_argument('--from', dest='frm', type=int, default=1, help='with all/every: start at this slide')
    ap.add_argument('--stills', action='store_true', help='render every build of every 3D scene to ../assets/stills (for lite mode)')
    a = ap.parse_args()
    w, h = [int(x) for x in a.size.split('x')]
    os.makedirs(a.out, exist_ok=True)
    url = 'file:///' + a.file.replace('\\', '/').replace(' ', '%20')
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=not a.headed, args=['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization',
                                                             '--force-color-profile=srgb', '--hide-scrollbars', '--autoplay-policy=no-user-gesture-required'])
        ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=1)
        page = ctx.new_page()
        errs = []
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:500]))
        page.on('console', lambda m: errs.append('console.' + m.type + ': ' + m.text[:500]) if m.type in ('error', 'warning') else None)
        t0 = time.time()
        page.goto(url)
        page.wait_for_function('window.DECK && document.getElementById("boot") === null || (document.getElementById("boot") && document.getElementById("boot").classList.contains("done"))', timeout=180000)
        print('booted in %.1f s' % (time.time() - t0))
        page.evaluate("window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Shift' }))")     # the start hint goes
        if a.full or any(s in ('all', 'every') for s in a.shots):
            page.wait_for_function('window.DECK && (window.DECK.S3.full || window.DECK.S3.nogl || window.DECK.S3.err)', timeout=300000)
            print('atlas ready in %.1f s' % (time.time() - t0))
        if a.stills:
            out = os.path.join(ROOT, 'assets', 'stills')
            os.makedirs(out, exist_ok=True)
            for f in os.listdir(out):
                if f.endswith('.jpg'):
                    os.remove(os.path.join(out, f))
            page.wait_for_function('window.DECK && window.DECK.S3.full', timeout=300000)
            info = page.evaluate('DECK.D.scenes.map((s, i) => [i, s.id, s.beats, !!s.uses3d])')
            for i, sid, nb, u3 in info:
                if not u3:
                    continue
                for b in range(nb):
                    # arrive as the speaker does: the build before, then a click
                    if b > 0:
                        page.evaluate('DECK.go(%d, %d)' % (i, b - 1))
                        time.sleep(0.3)
                        page.evaluate('DECK.next()')
                    elif i > 0:
                        page.evaluate('DECK.go(%d, %d)' % (i - 1, info[i - 1][2] - 1))
                        time.sleep(0.3)
                        page.evaluate('DECK.next()')
                    else:
                        page.evaluate('DECK.go(1, 0)')
                        time.sleep(0.3)
                        page.evaluate('DECK.go(0, 0)')
                    when = page.evaluate('(() => { const s = DECK.D.scenes[%d]; return s.stillAt ? s.stillAt(%d) : 4.5; })()' % (i, b))
                    t_end = time.time() + when
                    while time.time() < t_end:
                        page.evaluate('new Promise(r => requestAnimationFrame(() => r()))')
                        time.sleep(0.02)
                    page.evaluate("document.body.classList.add('stillshot')")
                    page.evaluate('new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))')
                    p = os.path.join(out, '%s.%d.jpg' % (sid, b))
                    page.screenshot(path=p, type='jpeg', quality=80)
                    page.evaluate("document.body.classList.remove('stillshot')")
                    print('still', p, os.path.getsize(p) // 1024, 'KB')
            for e in errs[:20]:
                print(e)
            br.close()
            return
        n = page.evaluate('DECK.D.scenes.length')
        beats = page.evaluate('DECK.D.scenes.map(s => s.beats)')
        todo = []
        for s in a.shots:
            if s == 'all':
                todo += [(i, beats[i] - 1) for i in range(a.frm - 1, n)]
            elif s == 'every':
                todo += [(i, b) for i in range(a.frm - 1, n) for b in range(beats[i])]
            else:
                p = s.split('.')
                i = int(p[0]) - 1
                b = int(p[1]) - 1 if len(p) > 1 else 0
                todo.append((i, b))
        for i, b in todo:
            if i >= n:
                print('no slide', i + 1)
                continue
            b = min(b, beats[i] - 1)
            # arrive as a speaker would: the beat before, then forward
            if b > 0:
                page.evaluate('DECK.go(%d, %d)' % (i, b - 1))
                time.sleep(0.4)
                page.evaluate('DECK.next()')
            elif i > 0:
                page.evaluate('DECK.go(%d, %d)' % (i - 1, beats[i - 1] - 1))
                time.sleep(0.4)
                page.evaluate('DECK.next()')
            else:
                page.evaluate('DECK.go(0, 0)')
            # headless Chromium draws only when asked: step a few frames in real time, so the
            # scene's clock and the stage's drawing catch up with each other before the picture
            t_end = time.time() + a.wait
            while time.time() < t_end:
                page.evaluate('new Promise(r => requestAnimationFrame(() => r()))')
                time.sleep(0.03)
            page.evaluate('new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(r))))')
            p = os.path.join(a.out, 's%02d_b%02d.png' % (i + 1, b + 1))
            page.screenshot(path=p, timeout=90000)
            print('shot', p)
        for e in errs[:40]:
            print(e)
        br.close()


if __name__ == '__main__':
    main()
