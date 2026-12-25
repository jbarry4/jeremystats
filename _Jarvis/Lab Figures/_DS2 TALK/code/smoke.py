# -*- coding: utf-8 -*-
"""Smoke test of the built talk: click through every build forward (fast, as a
nervous speaker might), then all the way back, toggle lite mode, jump around,
and report any page error. Also checks the letterboxing at other window sizes.

    python smoke.py [--size 1366x768] [--delay 0.35]
"""
import argparse
import os
import time

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--file', default=os.path.join(ROOT, 'DS2_Talk_Farrell2024.html'))
    ap.add_argument('--size', default='1920x1080')
    ap.add_argument('--delay', type=float, default=0.35)
    ap.add_argument('--out', default=os.path.join(os.environ.get('TEMP', HERE), 'ds2_smoke'))
    a = ap.parse_args()
    w, h = [int(x) for x in a.size.split('x')]
    os.makedirs(a.out, exist_ok=True)
    url = 'file:///' + a.file.replace('\\', '/').replace(' ', '%20')
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True, args=['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'])
        page = br.new_page(viewport={'width': w, 'height': h})
        errs = []
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:300]))
        page.on('console', lambda m: errs.append('console.' + m.type + ': ' + m.text[:300]) if m.type == 'error' else None)
        t0 = time.time()
        page.goto(url)
        page.wait_for_function('window.DECK && document.getElementById("boot") === null', timeout=180000)
        t_boot = time.time() - t0
        page.wait_for_function('window.DECK.S3.full || window.DECK.S3.nogl', timeout=300000)
        t_full = time.time() - t0
        print('boot %.1f s, atlas %.1f s' % (t_boot, t_full))
        total = page.evaluate('DECK.D.scenes.reduce((a, s) => a + s.beats, 0)')
        step = lambda js: (page.evaluate(js), page.evaluate('new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))'))
        # forward, every build
        for k in range(total - 1):
            step('DECK.next()')
            time.sleep(a.delay)
        where = page.evaluate('[DECK.D.i, DECK.D.b, DECK.D.scenes.length]')
        print('forward: ended at slide %d build %d of %d slides' % (where[0] + 1, where[1] + 1, where[2]))
        page.screenshot(path=os.path.join(a.out, 'end.png'))
        # back, every build
        for k in range(total - 1):
            step('DECK.back()')
            time.sleep(a.delay * 0.5)
        where = page.evaluate('[DECK.D.i, DECK.D.b]')
        print('back: ended at slide %d build %d' % (where[0] + 1, where[1] + 1))
        # lite mode on a 3D slide, and back to live
        i3d = page.evaluate("DECK.D.scenes.findIndex(s => s.id === 'where')")
        step('DECK.go(%d, 6)' % i3d)
        time.sleep(1.5)
        page.screenshot(path=os.path.join(a.out, 'live.png'))
        step('DECK.setLite(true)')
        time.sleep(1.0)
        page.screenshot(path=os.path.join(a.out, 'lite.png'))
        step('DECK.next()')
        time.sleep(1.0)
        page.screenshot(path=os.path.join(a.out, 'lite_next.png'))
        step('DECK.setLite(false)')
        time.sleep(2.0)
        page.screenshot(path=os.path.join(a.out, 'live_again.png'))
        # random jumps
        import random
        random.seed(3)
        n = page.evaluate('DECK.D.scenes.length')
        for k in range(25):
            i = random.randrange(n)
            b = random.randrange(page.evaluate('DECK.D.scenes[%d].beats' % i))
            step('DECK.go(%d, %d)' % (i, b))
            time.sleep(0.15)
        page.screenshot(path=os.path.join(a.out, 'jump.png'))
        print('errors:', len(errs))
        for e in errs[:30]:
            print(' ', e)
        br.close()


if __name__ == '__main__':
    main()
