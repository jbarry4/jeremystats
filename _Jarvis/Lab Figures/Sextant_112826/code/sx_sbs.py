"""The wide Sextant run in the side-by-side format of Sextant_probe_vs_DS1_DS2.pdf
(tools/sextant/ds_side_by_side.py): one page a recording, the DS1/DS2 report's final
optimized separation on the left, Seahorse's section at "The layers on each contact" on
the right, the numbers below.

    py sx_sbs.py   -> out/Sextant_PTEN_112826.pdf, out/Sextant_KCNT1_112826.pdf

Left panel: the PTEN pilot's quality-check page (round 11) or the KCNT1 10-mouse
run's Halo page; a recording whose dentate spikes were never classified shows what
the recording shows down the shank instead (Sextant's evidence), and says so.
"""
import glob
import io
import json
import os
import sys
import textwrap

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = "/gpfs2/scratch/sakhava1/sextant_112826"
sys.path.insert(0, ROOT)
import sx_pages as SP  # noqa: E402  (the verdict, the Miss rule, the unplaced stand-in)
from backend.sextant import atlas as A  # noqa: E402

PL = os.path.join(ROOT, "app", "web", "seahorse", "sextant")
SHOTS = os.path.join(ROOT, "shots")
QC_P = os.path.join(ROOT, "qc", "Archive", "2026-11-23_DS_PTEN_112326", "round11", "quality_check")
QC_K = os.path.join(ROOT, "qc", "KCNT1_DS_10Mice_112826", "prelude_pages", "recording_pages")
OUT = os.path.join(ROOT, "out")
ROWS = [(650, 1240), (1240, 1830), (1830, 2420)]
GREEN = ((0, 70), (110, 160), (50, 110))
FONTS = ["/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"]
FONTS_B = ["/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"]


def font(size, bold=False):
    import matplotlib
    cands = (FONTS_B if bold else FONTS) + [os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf",
                                                         "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")]
    for p in cands:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


F_T, F_S, F_C, F_H = font(32, True), font(21), font(19), font(54, True)
INK, MUTED, RED, AMBER = (20, 20, 20), (70, 70, 70), (155, 35, 53), (138, 90, 0)


def best_row(img):
    a = np.asarray(img.convert("RGB")).astype(int)
    g = ((a[:, :, 0] >= GREEN[0][0]) & (a[:, :, 0] < GREEN[0][1]) & (a[:, :, 1] >= GREEN[1][0]) &
         (a[:, :, 1] < GREEN[1][1]) & (a[:, :, 2] >= GREEN[2][0]) & (a[:, :, 2] < GREEN[2][1]))
    for i, (y0, y1) in enumerate(ROWS):
        if g[y0:y0 + 60, 1000:].sum() > 400:
            return i, img.crop((0, y0, img.width, y1 - 6)), True
    t = np.asarray(img.convert("L"))[ROWS[2][0]:ROWS[2][1], :].mean()
    if t < 250:
        y0, y1 = ROWS[2]
        return 2, img.crop((0, y0, img.width, y1 - 6)), False
    return None, img.crop((0, 0, img.width, 650)), False


def qc_page(rec):
    m = rec["mouse"]
    if rec["project"] == "PTEN":
        c = [p for p in glob.glob(os.path.join(QC_P, "*_%s_*.png" % m)) if os.path.basename(p).split("_")[1] == m]
    else:
        c = [p for p in glob.glob(os.path.join(QC_K, "Halo_*_%s_*.png" % m)) if os.path.basename(p).split("_")[2] == m]
    return c[0] if c else None


def evidence_panel(rep, w=1585, h=584):
    """What the recording shows down the shank, drawn across (depth left to right)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(w / 100, h / 100), dpi=100)
    ax = fig.add_axes([0.06, 0.16, 0.78, 0.6])
    cur = rep["evidence"]["curves"]
    x = np.arange(1, 65)
    show = [("mua", "multiunit", "#555555"), ("ripple_theta", "ripple / theta", "#4f8a2b"),
            ("theta", "theta amplitude", "#7a4fa0"), ("fast_gamma", "fast gamma", "#d29a1e"),
            ("spw", "sharp wave", "#2f6fb3"), ("ds", "DS (LFP)", "#c0485a")]
    for i, (k, name, col) in enumerate(show):
        if k not in cur:
            continue
        v = np.array([np.nan if q is None else q for q in cur[k]], float)
        if k in ("spw", "ds"):
            v = 0.5 + 0.5 * v
        ax.plot(x, v - 1.15 * i, color=col, lw=1.6)
        ax.text(65.5, 0.5 - 1.15 * i, name, color=col, fontsize=10, va="center")
    for l in rep["landmarks"]:
        k = l["key"].replace("ps_", "").replace("bt_", "")
        col = SP.LM_COL.get(k, "#999999")
        ax.axvline(l["x"] + 1, color=col, lw=0.9, ls=(0, (4, 2)))
        ax.text(l["x"] + 1, 1.25, SP.LM_NAME.get(l["key"], l["key"]), rotation=60, fontsize=8, color=col, ha="left", va="bottom")
    for b in rep.get("bad") or []:
        ax.axvspan(b - 0.5, b + 0.5, color="#eeeeee", zorder=-1, lw=0)
    ax.set_xlim(0.5, 64.5)
    ax.set_yticks([])
    ax.set_xlabel("contact (1 = top, 20 um apart)", fontsize=10)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    fig.text(0.06, 0.96, "What the recording shows down the shank (each curve scaled to its own range; dashed: the layers Sextant found)",
             fontsize=11, color="#222222")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100, facecolor="white")
    plt.close(fig)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def runs(layers):
    out = []
    for k in layers:
        if out and out[-1][0] == k:
            out[-1][1] += 1
        else:
            out.append([k, 1])
    return out


def wrap_text(g, page, x, y, text, fnt, fill, width):
    words, cur = text.split(" "), ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if g.textlength(t, font=fnt) > width:
            g.text((x, y), cur, font=fnt, fill=fill)
            y += 28
            cur = wd
        else:
            cur = t
    g.text((x, y), cur, font=fnt, fill=fill)
    return y + 34


def recording_page(rec, rep, v):
    group = SP.GROUP_NAME.get(rec["group"], rec["group"])
    qc = qc_page(rec)
    if qc:
        ri, left, marked = best_row(Image.open(qc).convert("RGB"))
        ds_line = (("DS1/DS2: the final optimized separation (row %d of the quality check)" % (ri + 1)) if ri is not None and marked
                   else ("DS1/DS2: row 3, optimized for the separation index (no row marked final)" if ri is not None
                         else "DS1/DS2: too few dentate spikes to classify (the mean DS shown)"))
    else:
        left = evidence_panel(rep)
        n = rep["evidence"]["counts"]["ds"]
        ds_line = ("DS1/DS2: no DS1/DS2 report for this recording (%s); shown: what the recording shows"
                   % ("%d Lock DS, never classified" % n if n else "no dentate spikes curated"))
    h = left.height
    shot = glob.glob(os.path.join(SHOTS, "slice_%s_%s@*.png" % (rec["mouse"], rec["gid"])))
    if shot and rep.get("answer"):
        sl = Image.open(shot[0]).convert("RGB")
        k = sl.width / 1600.0
        right = sl.crop((int(190 * k), int(110 * k), int(1170 * k), int(690 * k)))
        right = right.resize((int(right.width * h / right.height), h), Image.LANCZOS)
    else:
        right = Image.new("RGB", (int(980 * h / 580), h), (245, 243, 240))
        gg = ImageDraw.Draw(right)
        gg.text((40, h // 2 - 40), "Sextant could not place this probe:", font=F_S, fill=RED)
        gg.text((40, h // 2), v[1], font=F_S, fill=MUTED)
    pad, top, bottom = 40, 120, 190
    page = Image.new("RGB", (pad + left.width + 30 + right.width + pad, top + h + bottom), "white")
    page.paste(left, (pad, top))
    page.paste(right, (pad + left.width + 30, top))
    g = ImageDraw.Draw(page)
    side = {"L": "left", "R": "right"}.get(rec.get("hemisphere") or rep.get("side"), "side unknown")
    title = "%s  %s  %s hemisphere" % (rec["mouse"], group if rec["project"] == "PTEN" else "KCNT1 " + group, side)
    g.text((pad, 26), title, font=F_T, fill=INK)
    tw = g.textlength(title, font=F_T)
    tag = {"miss": ("MISS", RED), "weak": ("PLACED, ONE LAYER", AMBER)}.get(v[0])
    if tag:
        g.text((pad + tw + 30, 36), tag[0] + "  (" + v[1] + ")", font=F_S, fill=tag[1])
    g.text((pad, 78), ds_line, font=F_S, fill=MUTED)
    g.text((pad + left.width + 30, 78), "Sextant: the probe on its section (Seahorse), the atlas layer under each contact",
           font=F_S, fill=MUTED)
    y = top + h + 22
    a = rep.get("answer")
    if a:
        lm = {l["key"]: l for l in rep["landmarks"]}
        st = a.get("stretch") or {}
        hil = sum(1 for x in a["layers"] if x == "hil")
        gc = ""
        if "gc_a" in lm and "gc_b" in lm:
            gc = ("; the DS current returns in one band (no hilus resolved)" if lm["gc_a"].get("one") else
                  "; DS current returns in two bands %d um apart (granule layers, hilus between)"
                  % round(20 * (lm["gc_b"]["x"] - lm["gc_a"]["x"])))
        lines = [
            "Entry AP %.2f mm, ML %.2f mm from bregma; contact 1 %.2f mm deep; tilt %.1f deg side, %.1f deg front-back; size %.2f%s."
            % (a["entry"]["ap"], abs(a["entry"]["ml"]), a["depth_um"]["contact1"] / 1000.0, a["tilt_ml"], a["tilt_ap"], a["scale"],
               ("; dentate x%.2f (%s)" % (st["k"], "outside the controls' range" if st.get("outside") else "within the controls' range"))
               if st.get("k") and "outside" in st else ""),
            "Hilus under %d contact%s%s. Layers down the shank: %s" % (
                hil, "" if hil == 1 else "s", gc,
                ", ".join("%s %d" % ((k or "outside").upper(), c) for k, c in runs(a["layers"]))),
        ]
    else:
        lines = ["Not placed: " + v[1] + ". Found: " + (", ".join(SP.LM_NAME.get(l["key"], l["key"]) for l in rep["landmarks"]) or "nothing") + "."]
    ev = rep["evidence"]
    lines.append("%s. Probe: H3 (%s). Dentate events: %d DS, %d P-spikes, %d BTs (%s)." % (
        rep.get("label") or rec["gid"], rec.get("probe_why") or "", ev["counts"]["ds"], ev["counts"]["ps"], ev["counts"]["bt"],
        ev.get("events_source") or "none"))
    for ln in lines:
        y = wrap_text(g, page, pad, y, ln, F_C, (40, 40, 40), page.width - 2 * pad)
    if y > page.height - 10:
        big = Image.new("RGB", (page.width, y + 20), "white")
        big.paste(page, (0, 0))
        page = big
    return page


def divider(title, sub, rows, width=3000):
    hdr = ["mouse", "group", "recording", "side", "verdict", "entry AP / ML (mm)", "contact 1", "hpc contacts", "DS"]
    xs = [0, 150, 330, 1000, 1090, 1400, 1750, 1950, 2200]
    rh = 34
    H = 330 + rh * (len(rows) + 1) + 80
    page = Image.new("RGB", (width, max(H, 1000)), "white")
    g = ImageDraw.Draw(page)
    g.text((60, 60), title, font=F_H, fill=INK)
    y = 150
    for part in textwrap.wrap(sub, 190):
        g.text((60, y), part, font=F_S, fill=MUTED)
        y += 30
    y += 30
    for x, c in zip(xs, hdr):
        g.text((60 + x, y), c, font=font(21, True), fill=INK)
    y += rh + 6
    for r in rows:
        for x, c in zip(xs, r):
            g.text((60 + x, y), c, font=F_C, fill=RED if c == "MISS" else (AMBER if c == "one layer" else (50, 50, 50)))
        y += rh
    return page


def widen(pages):
    W = max(p.width for p in pages)
    out = []
    for p in pages:
        if p.width != W:
            q = Image.new("RGB", (W, p.height), "white")
            q.paste(p, (0, 0))
            p = q
        out.append(p)
    return out


def main():
    atl = A.load()
    recs = json.load(open(os.path.join(ROOT, "cohort_vacc.json"), encoding="utf-8"))["recordings"]
    have = []
    for rec in recs:
        p = os.path.join(PL, rec["gid"] + ".json")
        sp = os.path.join(ROOT, "status", "%s_%s.json" % (rec["project"], rec["mouse"]))
        status = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
        if os.path.exists(p):
            rep = json.load(open(p, encoding="utf-8"))
            have.append((rec, rep, SP.verdict(rep, atl)))
        else:
            rep = SP.unplaced(rec, status)
            if rep:
                have.append((rec, rep, ("miss", "fewer than two layers found: nothing to place", 0)))
    num = lambda m: int(m[1:]) if m[1:].isdigit() else 0
    row = SP.row
    # ---- PTEN
    P = sorted([x for x in have if x[0]["project"] == "PTEN"], key=lambda x: ({"CTL": 0, "PTEN": 1, "DKO": 2}.get(x[0]["group"], 9), num(x[0]["mouse"])))
    hits = [x for x in P if x[2][0] != "miss"]
    miss = [x for x in P if x[2][0] == "miss"]
    pages = [divider("Sextant: every PTEN mouse",
                     "Where Sextant puts each mouse's H3 probe, from the recording alone. One recording a mouse: the feeder sheet's baseline. "
                     "%d placed, %d Miss; m6 left out (standing rule). Each page: the DS1/DS2 report's final separation (left; where the "
                     "recording's dentate spikes were classified) and the probe on its Seahorse section (right). " % (len(hits), len(miss)) + SP.MISS_RULE,
                     [row(rep, rec, v) for rec, rep, v in P])]
    for g_, name in (("CTL", "Controls"), ("PTEN", "PTEN"), ("DKO", "PTEN DKO")):
        gx = [x for x in hits if x[0]["group"] == g_]
        if gx:
            pages.append(divider(name, "%d recordings." % len(gx), [row(rep, rec, v) for rec, rep, v in gx]))
            pages += [recording_page(rec, rep, v) for rec, rep, v in gx]
    pages.append(divider("Miss", SP.MISS_RULE + " %d recording%s." % (len(miss), "" if len(miss) == 1 else "s"),
                         [row(rep, rec, v) for rec, rep, v in miss]))
    pages += [recording_page(rec, rep, v) for rec, rep, v in miss]
    save(pages, os.path.join(OUT, "Sextant_PTEN_112826.pdf"))
    # ---- KCNT1
    K = sorted([x for x in have if x[0]["project"] == "KCNT1"], key=lambda x: ({"WT": 0, "Het": 1, "Hom": 2}.get(x[0]["group"], 9), num(x[0]["mouse"])))
    lock = [x for x in K if x[0]["section"] == "lock"]
    kmiss = [x for x in K if x[0]["section"] != "lock" and x[2][0] == "miss"]
    rest = [x for x in K if x[0]["section"] != "lock" and x[2][0] != "miss"]
    pages = [divider("Sextant: every KCNT1 mouse with an H3 probe",
                     "Non-urethane KCNT1 recordings made with an H3 (Jarvis's records, checked against the lab's KCNT1 sheet; H10 sessions left out). "
                     "One recording a mouse. 1: the %d recordings whose dentate spikes went through Lock. 2: Miss (%d). 3: the rest (%d)."
                     % (len(lock), len(kmiss), len(rest)), [row(rep, rec, v) for rec, rep, v in lock + kmiss + rest])]
    pages.append(divider("1  DS analysed through Lock",
                         "The ten mice of the 10-mouse DS run (left: their Halo-set report page) and m310 s2 (Lock done, left out of that run; no DS1/DS2 report).",
                         [row(rep, rec, v) for rec, rep, v in lock]))
    pages += [recording_page(rec, rep, v) for rec, rep, v in lock]
    pages.append(divider("2  Miss", SP.MISS_RULE + " Recordings outside Lock.", [row(rep, rec, v) for rec, rep, v in kmiss]))
    pages += [recording_page(rec, rep, v) for rec, rep, v in kmiss]
    pages.append(divider("3  The rest", "Every other KCNT1 H3 mouse: the longest H3 recording of each. No dentate spikes have been curated for "
                         "these, so the left panel shows what the recording shows instead of a DS1/DS2 report.",
                         [row(rep, rec, v) for rec, rep, v in rest]))
    pages += [recording_page(rec, rep, v) for rec, rep, v in rest]
    save(pages, os.path.join(OUT, "Sextant_KCNT1_112826.pdf"))


def save(pages, path):
    pages = widen(pages)
    pages[0].save(path, "PDF", resolution=150.0, save_all=True, append_images=pages[1:])
    print("wrote", path, os.path.getsize(path), "bytes,", len(pages), "pages")


if __name__ == "__main__":
    main()
