"""A QR code in the poster's look (Finalizing v6, 2026-11-30). The user, on Figure 8: "add a cool stylistically matching QR
code, not just a basic black and white one with square and stuff, to invite people to watch the whole seizure and the
circuitry behind it".

The code is OpenCV's encoder at the highest error correction (H, 30% of the code can be lost), drawn as vector shapes: the
data modules as round dots in the poster's green, the three finder patterns as slightly rounded squares with a gold-ringed eye (rounder ones stop OpenCV finding them), and a
play button over the centre (the modules under it are left out; H correction carries them). `check()` decodes the rendered
figure with OpenCV's own detector, so a code that does not scan never ships.
"""
import cv2
import numpy as np
from matplotlib.patches import Circle, FancyBboxPatch, Polygon

import style as S

GREEN = "#154734"


def matrix(url):
    p = cv2.QRCodeEncoder_Params()
    p.correction_level = cv2.QRCodeEncoder_CORRECT_LEVEL_H
    q = cv2.QRCodeEncoder.create(p).encode(url)
    m = q < 128
    rows, cols = np.where(m)
    return m[rows.min():rows.max() + 1, cols.min():cols.max() + 1]      # the code alone, without its quiet zone


def draw(fig, x, y, size, url, color=GREEN, eye=GREEN, ring=S.GOLD, z=5, dot=0.47, square=0.0, logo=True, fr=(0.5, 0.35, 0.25)):
    """the code at (x, y) inches (top left), `size` inches square, on its own white square with a quiet zone of 2 modules
    around it (included in `size`)."""
    M = matrix(url)
    n = M.shape[0]
    q = 2.0                                             # quiet zone, modules
    ax = S.ax_at(fig, x, y, size, size)
    ax.set_xlim(-q, n + q)
    ax.set_ylim(n + q, -q)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((-q, -q), n + 2 * q, n + 2 * q, boxstyle="round,pad=0,rounding_size=1.6", fc="white", ec="none",
                                zorder=z - 1))
    finders = [(0, 0), (0, n - 7), (n - 7, 0)]
    in_finder = np.zeros_like(M)
    for r0, c0 in finders:
        in_finder[r0:r0 + 7, c0:c0 + 7] = True
    # the centre: a play button, the modules under it left out
    c = (n - 1) / 2.0
    R = 3.6
    yy, xx = np.mgrid[0:n, 0:n]
    under = ((xx - c) ** 2 + (yy - c) ** 2 <= (R + 0.6) ** 2) if logo else np.zeros_like(M)
    rr, cc = np.where(M & ~in_finder & ~under)
    for r_, c_ in zip(rr, cc):
        if square:                                       # a rounded square module (square = its corner radius, modules)
            ax.add_patch(FancyBboxPatch((c_ + 0.04, r_ + 0.04), 0.92, 0.92, boxstyle="round,pad=0,rounding_size=%g" % square,
                                        fc=color, ec="none", zorder=z))
        else:
            ax.add_patch(Circle((c_ + 0.5, r_ + 0.5), dot, fc=color, ec="none", zorder=z))
    for r0, c0 in finders:
        ax.add_patch(FancyBboxPatch((c0, r0), 7, 7, boxstyle="round,pad=0,rounding_size=%g" % fr[0], fc=color, ec="none", zorder=z))
        ax.add_patch(FancyBboxPatch((c0 + 1, r0 + 1), 5, 5, boxstyle="round,pad=0,rounding_size=%g" % fr[1], fc="white", ec="none",
                                    zorder=z))
        ax.add_patch(FancyBboxPatch((c0 + 2, r0 + 2), 3, 3, boxstyle="round,pad=0,rounding_size=%g" % fr[2], fc=eye, ec=ring, lw=1.6,
                                    zorder=z + 0.5))
    if logo:
        ax.add_patch(Circle((c + 0.5, c + 0.5), R, fc=color, ec=ring, lw=2.2, zorder=z + 1))
        tri = np.array([[-0.85, -1.25], [-0.85, 1.25], [1.45, 0.0]]) * (R / 2.6)
        ax.add_patch(Polygon(tri + [c + 0.5 + 0.12, c + 0.5], closed=True, fc="white", ec="none", zorder=z + 2))
    return ax


def check(png, box, url):
    """decode the code in the saved figure (box: x0, y0, x1, y1 in pixels), at full size and at a quarter of it."""
    img = cv2.imread(png)
    x0, y0, x1, y1 = box
    crop = img[y0:y1, x0:x1]
    dets = (cv2.QRCodeDetector(), cv2.QRCodeDetectorAruco())
    out = []
    for f in (1.0, 0.6, 0.4, 0.25):
        im = cv2.resize(crop, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f != 1.0 else crop
        im = cv2.copyMakeBorder(im, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=(255, 255, 255))
        out.append((f, any(d.detectAndDecode(im)[0] == url for d in dets)))
    return out
