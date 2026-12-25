# -*- coding: utf-8 -*-
"""A short rotation of Root Canal's Ambiguous workflow with the Halo, the one the PTEN poster's Halo set comes from:
"Ambiguous Dataset (Optimized Parameters/Snap)" (6fa7fef7b7a3) v5. Every event of the CTL & PTEN baseline pool in
the workflow's own three numbers (max amplitude, HF power, half-width), colored by its call, with the DS border and the
IED border (the 5% grace snaps) drawn as cages.

  python rc3d_rotation.py OUT_DIR

Writes OUT_DIR/RootCanal_Halo_3D_rotation.mp4 (1920 x 1080, 12 s, one full turn, loops), a 960 x 540 GIF of the same
turn, and a still PNG. Reads the workflow version straight from Jarvis's artifact store; changes nothing.
"""
import glob
import json
import os
import subprocess
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from mpl_toolkits.mplot3d import proj3d  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection  # noqa: E402

APP = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\app"
SNAP = os.path.join(APP, "GUI_logs", "artifacts", "snap", "6fa7fef7b7a3", "v5__df3d47cbc136.json")
FFMPEG = "ffmpeg"

# the poster's typeface (Aptos, from Office's cloud fonts), Arial if it is missing
_CLOUD = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "FontCache", "4", "CloudFonts")
for _fam in ("Aptos", "Aptos Display"):
    for _f in glob.glob(os.path.join(_CLOUD, _fam, "*.ttf")):
        try:
            font_manager.fontManager.addfont(_f)
        except Exception:
            pass
FONT = "Aptos" if any(f.name == "Aptos" for f in font_manager.fontManager.ttflist) else "Arial"
plt.rcParams.update({"font.family": FONT, "svg.fonttype": "none"})

INK, SOFT, FAINT = "#1E1E1E", "#5F6B7A", "#A7B0BC"
# Jarvis's light-theme call colors: DS blue, IED (P-spike) red, ambiguous purple; captured by a halo = the side's color paled
DS, IED, BT, BT2 = "#1f6feb", "#c0392b", "#7c3aed", "#b69cf5"


def paler(hexc, f=0.55):
    c = np.array(matplotlib.colors.to_rgb(hexc))
    return tuple(c + (1 - c) * f)


# class id: (legend words, color, alpha, size, draw order)
CLASSES = [
    ("ds", "DS, inside the DS border", DS, 0.40, 7, 0),
    ("halo_ds", "DS, captured by the DS halo", paler(DS), 0.85, 11, 1),
    ("pspike", "IED, inside the IED border", IED, 0.95, 22, 3),
    ("halo_pspike", "IED, captured by the IED halo", paler(IED), 1.0, 22, 3),
    ("both", "BT, inside both borders", BT, 1.0, 26, 4),
    ("halo_amb", "BT, in the extended zone between the halos", BT2, 1.0, 22, 4),
    ("neither", "Outside both halos", "#8a8f98", 0.9, 16, 2),
]


def load():
    p = json.load(open(SNAP, encoding="utf-8"))
    run = p["run"]
    c = run["cols"]
    X = np.array([[np.nan if v is None else v for v in c[k]] for k in ("amp", "hf", "hw")], float).T
    cls = np.array([str(v) for v in c["cls"]], object)
    return run, X, cls


def feature_edges(shape):
    """The hull's real edges: drop the diagonals qhull adds inside flat facets."""
    V = np.asarray(shape["vertices"], float)
    E = np.asarray(shape["eq"], float)[:, :3]
    adj = {}
    for fi, tri in enumerate(shape["faces"]):
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            adj.setdefault((min(a, b), max(a, b)), []).append(fi)
    segs = []
    for (a, b), fs in adj.items():
        if len(fs) == 2 and float(E[fs[0]] @ E[fs[1]]) > 0.9995:
            continue
        segs.append([V[a], V[b]])
    return np.array(segs)


def level(border, grace):
    return next(L for L in border["levels"] if abs(L["grace"] - grace) < 1e-9)


def to_plot(P):
    """(amp, hf, hw) -> the axes' (x = amp, y = hw, z = hf): HF power stands up, as in Root Canal."""
    P = np.asarray(P, float)
    return P[..., [0, 2, 1]]


def build(out_dir):
    run, X, cls = load()
    ok = np.isfinite(X).all(axis=1)
    n_all, n_ok = len(cls), int(ok.sum())
    cnt = {k: int(((cls == k) & ok).sum()) for k, *_ in CLASSES}
    assert sum(cnt.values()) == n_ok, (cnt, n_ok)
    halo = run["halo"]

    fig = plt.figure(figsize=(16, 9), dpi=120, facecolor="white")
    ax = fig.add_axes([-0.03, 0.07, 0.75, 0.82], projection="3d", computed_zorder=False)
    ax.set_facecolor("white")
    for a in (ax.xaxis, ax.yaxis, ax.zaxis):
        a.set_pane_color((0.965, 0.972, 0.98, 1.0))
        a._axinfo["grid"].update(color="#E3E8EE", linewidth=0.7)
        a.line.set_color(FAINT)

    # one scatter, every point in it, so the points are depth-sorted against each other; the rare calls drawn larger
    order = np.argsort([dict((k, o) for k, *_r, o in CLASSES)[c] if c in cnt else 9 for c in cls], kind="stable")
    order = order[ok[order]]
    look = {k: (col, al, sz) for k, _w, col, al, sz, _o in CLASSES}
    rgba = np.array([(*matplotlib.colors.to_rgb(look[c][0]), look[c][1]) for c in cls[order]])
    size = np.array([look[c][2] for c in cls[order]])
    P = to_plot(X[order])
    ax.scatter(P[:, 0], P[:, 1], P[:, 2], c=rgba, s=size, linewidths=0, depthshade=False)
    # the rare calls again on top, with a white rim, so the DS cloud never buries them
    rare = np.isin(cls[order], ["pspike", "halo_pspike", "both", "halo_amb", "neither"])
    ax.scatter(P[rare, 0], P[rare, 1], P[rare, 2], c=rgba[rare], s=size[rare], linewidths=0.5, edgecolors="white",
               depthshade=False)

    # the two borders at their 5% grace: the snaps (convex hulls) Root Canal draws
    for side, col in (("ds", DS), ("pspike", IED)):
        b = run["borders"][side]
        sh = level(b["border"], b["grace"])["shape"]
        V = to_plot(sh["vertices"])
        ax.add_collection3d(Poly3DCollection([V[f] for f in sh["faces"]], facecolors=[(*matplotlib.colors.to_rgb(col), 0.05)],
                                             edgecolors="none"))
        ax.add_collection3d(Line3DCollection(to_plot(feature_edges(sh)), colors=[col], linewidths=0.6, alpha=0.32))

    lim = {"x": (0, 3300), "y": (0, 48), "z": (-10, 52)}
    ax.set_xlim(*lim["x"]); ax.set_ylim(*lim["y"]); ax.set_zlim(*lim["z"])
    ax.set_box_aspect((1.3, 1.0, 0.95), zoom=1.0)
    ax.set_xticks([0, 1000, 2000, 3000]); ax.set_yticks([0, 10, 20, 30, 40]); ax.set_zticks([-10, 0, 10, 20, 30, 40, 50])
    ax.tick_params(labelsize=12, colors=SOFT, pad=2)
    ax.set_xlabel("Max amplitude (\u00b5V)", fontsize=15, color=INK, labelpad=12)
    ax.set_ylabel("Half-width (ms)", fontsize=15, color=INK, labelpad=10)
    ax.set_zlabel("HF power, 240\u2013420 Hz (dB)", fontsize=15, color=INK, labelpad=8)

    # names on the clouds: a leader from each call's median out to a label at a fixed screen offset, moved every frame
    tags = []

    def tag(mask, words, col, off):
        q = to_plot(np.nanmedian(X[mask & ok], axis=0))
        a = ax.annotate(words, xy=(0, 0), xytext=off, textcoords="offset points", color=col, fontsize=18,
                        fontweight="bold", ha="center", va="center", zorder=30,
                        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=col, lw=1.0, alpha=0.92),
                        arrowprops=dict(arrowstyle="-", color=col, lw=1.3, shrinkA=0, shrinkB=2))
        tags.append((a, q))
    tag(cls == "ds", "DS", DS, (150, -95))
    tag(cls == "pspike", "IED", IED, (120, 85))
    tag(np.isin(cls, ["both", "halo_amb"]), "BTs", BT, (-130, 75))

    def place():
        M = ax.get_proj()
        for a, q in tags:
            x2, y2, _ = proj3d.proj_transform(q[0], q[1], q[2], M)
            a.xy = (x2, y2)

    # the side panel: title, what it is, the legend with counts, how it was made
    fig.text(0.03, 0.955, "Borderline transients sit between the DS and IED clouds", fontsize=25, fontweight="bold",
             color=INK, va="top")
    fig.text(0.03, 0.905, "Root Canal, Ambiguous workflow with the Halo: every event of the CTL and PTEN baseline pool "
             "in Root Canal's three numbers (%s events, %d recordings)" % (format(n_ok, ","), len(run["cols"]["gids"])),
             fontsize=14, color=SOFT, va="top")
    x0, y = 0.715, 0.80
    fig.text(x0, y, "Each event's call", fontsize=16, fontweight="bold", color=INK, va="top")
    y -= 0.05
    for k, words, col, al, sz, _o in CLASSES:
        fig.add_artist(Line2D([x0 + 0.008], [y - 0.012], marker="o", ms=9 if sz < 20 else 11, mfc=col, mec="white",
                              mew=0.6, alpha=max(al, 0.75), ls="", transform=fig.transFigure))
        fig.text(x0 + 0.022, y, words, fontsize=13, color=INK, va="top")
        fig.text(0.985, y, format(cnt[k], ","), fontsize=13, color=INK, va="top", ha="right")
        y -= 0.04
    fig.add_artist(Line2D([x0, 0.985], [y + 0.012, y + 0.012], color=FAINT, lw=0.8, transform=fig.transFigure))
    for col, words in ((DS, "DS border (5% grace, around the CTL baseline DS)"),
                       (IED, "IED border (5% grace, around the 39 hand-sorted IEDs)")):
        fig.add_artist(Line2D([x0, x0 + 0.017], [y - 0.012, y - 0.012], color=col, lw=1.6, alpha=0.7,
                              transform=fig.transFigure))
        fig.text(x0 + 0.022, y, words, fontsize=12, color=INK, va="top")
        y -= 0.035
    y -= 0.02
    notes = ("The Halo set (the DS used downstream) is the DS inside the DS border plus those the DS halo captured: %s events.\n\n"
             "Halo: an event outside both borders goes to a side when it is within %g\u00d7 that border's size and "
             "%g\u00d7 nearer it than the other; within %g\u00d7 of either but near both, it is in the extended zone "
             "between them."
             % (format(cnt["ds"] + cnt["halo_ds"], ","), halo["reach"], halo["margin"], halo["reach"]))
    import textwrap
    for para in notes.split("\n\n"):
        t = textwrap.fill(para, 52)
        fig.text(x0, y, t, fontsize=11.5, color=SOFT, va="top", linespacing=1.35)
        y -= 0.027 * (t.count("\n") + 1) + 0.02
    ms = run["measure"]
    fig.text(0.03, 0.03, "Workflow \u201cAmbiguous Dataset (Optimized Parameters/Snap)\u201d v5 (6fa7fef7b7a3). Measured "
             "with a %g\u2013%g Hz filter, 60 Hz mains out, %g ms amplitude window. %d events without all three numbers "
             "are not drawn." % (ms["lo_hz"], ms["hi_hz"], ms["win_ms"], n_all - n_ok),
             fontsize=10.5, color=SOFT, va="bottom")

    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, "RootCanal_Halo_3D_rotation")
    fps, secs = 30, 12
    nfr = fps * secs
    if os.environ.get("RC3D_STILL"):          # layout check: a few stills, no video
        for j, az in enumerate((-60, 30, 120, 210)):
            ax.view_init(elev=22, azim=az); place()
            fig.savefig(base + "_check%d.png" % j, dpi=60, facecolor="white")
        return
    W, H = fig.canvas.get_width_height()
    ff = subprocess.Popen([FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "%dx%d" % (W, H),
                           "-r", str(fps), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                           "-preset", "slow", "-movflags", "+faststart", base + ".mp4"], stdin=subprocess.PIPE)
    for i in range(nfr):
        t = i / nfr
        ax.view_init(elev=22 + 8 * np.sin(2 * np.pi * t), azim=-60 + 360 * t); place()
        fig.canvas.draw()
        ff.stdin.write(fig.canvas.buffer_rgba().tobytes())
        if i == 0:
            fig.savefig(base + "_still.png", dpi=120, facecolor="white")
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg failed")
    subprocess.check_call([FFMPEG, "-y", "-loglevel", "error", "-i", base + ".mp4", "-vf",
                           "fps=15,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];"
                           "[b][p]paletteuse=dither=sierra2_4a", "-loop", "0", base + ".gif"])
    print("counts", cnt, "drawn", n_ok, "of", n_all)
    for ext in (".mp4", ".gif", "_still.png"):
        print(base + ext, round(os.path.getsize(base + ext) / 1e6, 1), "MB")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"))
