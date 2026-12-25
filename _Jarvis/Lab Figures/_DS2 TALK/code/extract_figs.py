# -*- coding: utf-8 -*-
"""Pull the pictures out of the original PowerPoint talk and save them, named,
as WebP for the HTML deck.

    python extract_figs.py ["path/to/Lit Presentation Feb 9.pptx"]

Writes ../assets/figs/<name>.webp and ../assets/figs/manifest.json
({name: {w, h, src, bytes}}). The paper's figures keep their full resolution
(lossy WebP at q 92 is visually lossless on these screenshots); photos are q 84.
"""
import io
import json
import os
import sys
import zipfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'assets', 'figs')
DEFAULT = os.path.join(os.path.expanduser('~'), 'Downloads', 'Lit Presentation Feb 9.pptx')

# media file in the .pptx -> (name in the deck, kind)
NAMES = {
    'image1.png': ('mouse_run', 'art'), 'image2.png': ('theta_csd', 'fig'), 'image3.png': ('mouse_rest', 'art'),
    'image4.png': ('swr_csd', 'fig'), 'image5.png': ('mouse_dream', 'art'), 'image6.png': ('mouse_cat', 'art'),
    'image7.png': ('mouse_q', 'art'), 'image8.jpeg': ('spoiler', 'photo'), 'image9.jpeg': ('eminem', 'photo'),
    'image10.png': ('fig1ab', 'fig'), 'image11.jpeg': ('hip_layers', 'fig'), 'image12.png': ('probe_img', 'art'),
    'image13.png': ('circuit_lecmec', 'fig'), 'image14.png': ('fig1b_ds1', 'fig'), 'image15.png': ('fig1cf', 'fig'),
    'image16.png': ('hip_lecmec_color', 'fig'), 'image17.png': ('fig1gk', 'fig'), 'image18.jpeg': ('emoji_suspicious', 'photo'),
    'image19.png': ('ed3', 'fig'), 'image20.png': ('gabor_shoes', 'photo'), 'image21.png': ('gabors', 'fig'),
    'image22.png': ('ed5', 'fig'), 'image23.png': ('aac_schematic', 'fig'), 'image24.png': ('toro_morph', 'fig'),
    'image25.jpeg': ('grays_hip', 'photo'), 'image26.png': ('slice_schematic', 'fig'), 'image27.png': ('slice_schematic_out', 'fig'),
    'image28.png': ('ed6', 'fig'), 'image29.png': ('szabo_title', 'fig'), 'image30.png': ('szabo_authors', 'fig'),
    'image31.png': ('farrell_photo', 'photo'), 'image32.png': ('farrell_banner', 'fig'), 'image33.png': ('toro_circuit', 'fig'),
    'image34.png': ('toro_thetaoff', 'fig'), 'image38.png': ('ed6fg', 'fig'), 'image39.png': ('fig2', 'fig'),
    'image40.png': ('ed7', 'fig'), 'image41.png': ('ed8', 'fig'), 'image43.png': ('ed10', 'fig'), 'image44.png': ('ed11', 'fig'),
    'image45.png': ('fig3', 'fig'), 'image46.png': ('ed12', 'fig'), 'image47.png': ('ed13', 'fig'), 'image53.png': ('ed4', 'fig'),
    'image56.png': ('fig1k', 'fig'), 'image57.png': ('weaknesses', 'fig'), 'image58.png': ('lab_photo1', 'photo'),
    'image59.png': ('lab_photo2', 'photo'), 'image60.png': ('ngp_logo', 'art'), 'image61.png': ('ecd_logo', 'art'),
    'image62.png': ('emoji_think', 'photo'),
}
MAX_W = {'ngp_logo': 1400}
# cartoons on white: the white that touches the border becomes transparent, so they sit on the dark stage
KNOCK = {'mouse_run', 'mouse_rest', 'mouse_dream', 'mouse_cat', 'mouse_q', 'emoji_suspicious', 'spoiler'}


def knockout(im):
    import numpy as np
    from scipy import ndimage
    a = np.array(im.convert('RGBA')).astype(np.float32)
    white = (a[..., 0] > 236) & (a[..., 1] > 236) & (a[..., 2] > 236)
    lab, n = ndimage.label(white)
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    bg = np.isin(lab, list(edge))
    # a soft edge: one pixel of feather where the background meets the drawing
    soft = ndimage.gaussian_filter(bg.astype(np.float32), 0.8)
    alpha = np.clip(1.0 - soft * 1.15, 0, 1) * (~bg)
    a[..., 3] = np.minimum(a[..., 3], alpha * 255)
    return Image.fromarray(a.astype(np.uint8), 'RGBA')


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    os.makedirs(OUT, exist_ok=True)
    z = zipfile.ZipFile(src)
    man = {}
    for media, (name, kind) in NAMES.items():
        try:
            raw = z.read('ppt/media/' + media)
        except KeyError:
            print('missing', media)
            continue
        im = Image.open(io.BytesIO(raw))
        im.load()
        has_alpha = im.mode in ('RGBA', 'LA', 'P') and 'A' in im.convert('RGBA').getbands()
        im = im.convert('RGBA')
        if name == 'ngp_logo':                       # 11814 px wide, mostly white: crop to the ink
            import numpy as np
            a = np.array(im)
            ink = (a[..., 3] > 20) & (a[..., :3].min(axis=2) < 225)
            ys, xs = np.nonzero(ink)
            if len(xs):
                im = im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
        if name in KNOCK:
            im = knockout(im)
        if name in MAX_W and im.width > MAX_W[name]:
            im = im.resize((MAX_W[name], round(im.height * MAX_W[name] / im.width)), Image.LANCZOS)
        # an all-opaque picture loses its alpha channel (smaller files)
        alpha = im.getchannel('A')
        opaque = alpha.getextrema()[0] >= 250
        if opaque:
            im = im.convert('RGB')
        q = 92 if kind == 'fig' else 84 if kind == 'photo' else 90
        buf = io.BytesIO()
        im.save(buf, 'WEBP', quality=q, method=6)
        data = buf.getvalue()
        with open(os.path.join(OUT, name + '.webp'), 'wb') as f:
            f.write(data)
        man[name] = {'w': im.width, 'h': im.height, 'src': media, 'bytes': len(data), 'alpha': not opaque}
        print('%-20s %-14s %5dx%-5d %7d B' % (name, media, im.width, im.height, len(data)))
    with open(os.path.join(OUT, 'manifest.json'), 'w') as f:
        json.dump(man, f, indent=1)
    print('total', sum(v['bytes'] for v in man.values()) // 1024, 'KB in', len(man), 'pictures')


if __name__ == '__main__':
    main()
