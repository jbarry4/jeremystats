# -*- coding: utf-8 -*-
"""A plain backup of the talk: one picture per build, as a PDF and as a
PowerPoint (click to advance, no animations), from screenshots of the built
HTML. For the day the venue's computer has no usable browser.

    python make_backup.py                 every build -> ../backup/
    python make_backup.py --last          the last build of each slide only

Takes the screenshots itself (shoot.py every|all) into a temporary folder.
Needs Pillow; the PowerPoint needs python-pptx.
"""
import argparse
import os
import subprocess
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--last', action='store_true')
    ap.add_argument('--shots', help='use these screenshots instead of taking new ones')
    a = ap.parse_args()
    shots = a.shots
    if not shots:
        shots = tempfile.mkdtemp(prefix='ds2_backup_')
        subprocess.run([sys.executable, os.path.join(HERE, 'shoot.py'), 'all' if a.last else 'every', '--wait', '3.4', '--out', shots], check=True)
    files = sorted(f for f in os.listdir(shots) if f.endswith('.png') and f.startswith('s'))
    out = os.path.join(ROOT, 'backup')
    os.makedirs(out, exist_ok=True)
    name = 'DS2_Talk_backup' + ('_last_builds' if a.last else '')
    # the PDF: JPEG pages
    ims = [Image.open(os.path.join(shots, f)).convert('RGB') for f in files]
    pdf = os.path.join(out, name + '.pdf')
    ims[0].save(pdf, 'PDF', save_all=True, append_images=ims[1:], resolution=144, quality=82)
    print('wrote', pdf, os.path.getsize(pdf) // 1024, 'KB,', len(ims), 'pages')
    # the PowerPoint: one full-bleed picture a slide
    try:
        from pptx import Presentation
        from pptx.util import Emu
    except ImportError:
        print('python-pptx missing: no .pptx')
        return
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)
    blank = prs.slide_layouts[6]
    tmp = tempfile.mkdtemp(prefix='ds2_jpg_')
    for f, im in zip(files, ims):
        j = os.path.join(tmp, f[:-4] + '.jpg')
        im.save(j, 'JPEG', quality=84)
        s = prs.slides.add_slide(blank)
        s.shapes.add_picture(j, 0, 0, prs.slide_width, prs.slide_height)
    pp = os.path.join(out, name + '.pptx')
    prs.save(pp)
    print('wrote', pp, os.path.getsize(pp) // 1024, 'KB')


if __name__ == '__main__':
    main()
