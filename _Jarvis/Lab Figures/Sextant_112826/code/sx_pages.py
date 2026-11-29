"""Sextant's PDFs (2026-11-28): one page a recording, in sections.

    py sx_pages.py <placements dir> <cohort_vacc.json> <status dir> <out dir>

PTEN: hits by group (CTL, PTEN, DKO), then Miss.
KCNT1: 1 the recordings whose DS went through Lock, 2 Miss, 3 the rest.
A recording is a Miss when Sextant cannot put any of the hippocampus's own
layers on the shank (see MISS_RULE), or when the best probe has fewer than
MIN_HPC contacts in the hippocampal laminae.
"""
import json
import os
import sys
import textwrap

import numpy as np

ROOT = "/gpfs2/scratch/sakhava1/sextant_112826"
sys.path.insert(0, os.path.join(ROOT, "app"))

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402

from backend.sextant import atlas as A  # noqa: E402

# Seahorse's lamina colours (web/seahorse/kb.json lamina_colors, the poster plate)
LAM = {"oml1": "#b65a63", "mml1": "#d3737a", "iml1": "#e8959a", "gcl1": "#f5c0c0", "hil": "#f2c45a",
       "gcl2": "#f8c8da", "iml2": "#eba3bf", "mml2": "#d885a8", "oml2": "#ba6a8e", "ca1so": "#dcefc6",
       "ca1sp": "#9fd062", "ca1sr": "#c4e3a0", "ca1slm": "#a9c491", "ca2so": "#d3ecdf", "ca2sp": "#6fbf9a",
       "ca2sr": "#b0dcc6", "ca2slm": "#97bdab", "ca3so": "#c9e9e5", "ca3sp": "#4db3aa", "ca3slu": "#8fd0c8",
       "ca3sr": "#a9dcd6", "ca3slm": "#8bb6b1", "sub": "#d4b36f", "pros": "#c7a566", "fc": "#a9c0cf",
       "ig": "#a9c0cf", "alv": "#e6e0d3", "fi": "#ddd5c4",
       "ctx": "#ebe7df", "wm": "#f4f1ea", "vent": "#d7e6ef", "th": "#d9d3c8", "hy": "#d9d3c8", "mb": "#cfc9bd",
       "cnu": "#ddd6ca", "hpf": "#d6ddd0", "brain": "#e2ddd3", "none": "#ffffff", "out": "#ffffff"}
INK, MUTED, RULE = "#222222", "#6b6b6b", "#d0d0d0"
HPC_CODES = set(range(1, 23))            # DG laminae and CA1-CA3 strata
HPC_LM = {"sp", "sp_above", "spw_rev", "sr_sink", "slm_src", "fissure", "ml_a", "ml_b", "gc_a", "gc_b",
          "dg_core", "dg_end", "hil_gam"}
MIN_HPC = 6
MISS_RULE = ("Miss: the recording shows none of the hippocampus's own layers (no CA1 cell layer, sharp wave, "
             "theta fissure or dentate-spike sink was found), or the best probe puts fewer than %d of the 64 "
             "contacts in the hippocampal laminae (CA1-CA3, dentate)." % MIN_HPC)
LM_NAME = {"sp": "CA1 cell layer", "sp_above": "above CA1 sp", "spw_rev": "sharp-wave reversal", "sr_sink": "radiatum sink",
           "slm_src": "l-m source", "fissure": "fissure (theta max)", "ml_a": "upper DS sink", "ml_b": "lower DS sink",
           "gc_a": "upper granule layer", "gc_b": "lower granule layer", "dg_core": "DS source (hilus)",
           "dg_end": "end of dentate", "hil_gam": "gamma max (hilus)", "th_top": "top of thalamus"}
LM_COL = {"sp": "#4f8a2b", "spw_rev": "#4f8a2b", "sr_sink": "#7fae55", "slm_src": "#6f8f5f", "sp_above": "#4f8a2b",
          "fissure": "#7a4fa0", "ml_a": "#c0485a", "ml_b": "#c0485a", "gc_a": "#d98aa0", "gc_b": "#d98aa0",
          "dg_core": "#d29a1e", "hil_gam": "#d29a1e", "dg_end": "#8a8a8a", "th_top": "#555555"}
GROUP_NAME = {"CTL": "control", "PTEN": "PTEN", "DKO": "PTEN DKO", "WT": "WT", "Het": "Het", "Hom": "Hom"}


def cmap(atl):
    c = np.ones((256, 3))
    for code, key in atl.key.items():
        col = LAM.get(key)
        if col:
            c[code] = matplotlib.colors.to_rgb(col)
    return ListedColormap(c)


def verdict(rep, atl):
    found = {l["key"] for l in rep["landmarks"]}
    hl = sorted((found & HPC_LM) - {"hil_gam"})
    n_hpc = sum(1 for k in rep["answer"]["layers"] if atl.code.get(k, 0) in HPC_CODES)
    if not hl:
        return "miss", "no hippocampal layer found in the recording", n_hpc
    if n_hpc < MIN_HPC:
        return "miss", "the best probe has only %d contacts in the hippocampus" % n_hpc, n_hpc
    if len(hl) < 2:
        return "weak", "one hippocampal layer found (%s); %d contacts in the hippocampus" % (LM_NAME.get(hl[0], hl[0]), n_hpc), n_hpc
    return "hit", "%d hippocampal landmarks; %d contacts in the hippocampus" % (len(hl), n_hpc), n_hpc


def runs(layers):
    out = []
    for k in layers:
        if out and out[-1][0] == k:
            out[-1][1] += 1
        else:
            out.append([k, 1])
    return out


def page(pdf, atl, cm, rep, rec, st, v):
    fig = plt.figure(figsize=(16, 9.6))
    fig.patch.set_facecolor("white")
    kind, why, n_hpc = v
    side = {"L": "left", "R": "right"}.get(rep.get("side"), "side unknown")
    title = "%s  %s%s" % (rep["mouse"], GROUP_NAME.get(rep["group"], rep["group"]),
                          ("  (%s)" % rec.get("subgroup")) if rec.get("subgroup") and rec["subgroup"] != rep["group"] else "")
    fig.text(0.03, 0.955, title, fontsize=19, weight="bold", color=INK)
    fig.text(0.03, 0.925, "%s  |  %s hemisphere  |  %s" % (rep.get("label") or "", side, rep["gid"]), fontsize=11, color=MUTED)
    chip = {"hit": ("#e8f1dc", "#3d6b1f", "PLACED"), "weak": ("#fbf0d6", "#8a5a00", "PLACED, ONE LAYER"),
            "miss": ("#f6dfe2", "#9b2335", "MISS")}[kind]
    fig.text(0.97, 0.952, " %s " % chip[2], fontsize=14, weight="bold", color=chip[1], ha="right",
             bbox=dict(boxstyle="round,pad=0.35", fc=chip[0], ec=chip[1], lw=1))
    fig.text(0.97, 0.922, why, fontsize=10, color=MUTED, ha="right")

    gs = fig.add_gridspec(1, 3, left=0.04, right=0.98, top=0.86, bottom=0.31, width_ratios=[1.45, 0.42, 1.55], wspace=0.22)
    # A: the evidence down the shank
    ax = fig.add_subplot(gs[0])
    cur = rep["evidence"]["curves"]
    y = np.arange(1, 65)
    show = [("mua", "multiunit", "#555555", "n"), ("ripple_theta", "ripple / theta", "#4f8a2b", "n"),
            ("theta", "theta amplitude", "#7a4fa0", "n"), ("fast_gamma", "fast gamma", "#d29a1e", "n"),
            ("spw", "sharp wave", "#4f8a2b", "s"), ("ds", "DS (LFP)", "#c0485a", "s"), ("ds_csd", "DS current", "#2f6fb3", "c")]
    xo = 0.0
    for key, name, col, how in show:
        if key not in cur:
            continue
        vv = np.array([np.nan if x is None else x for x in cur[key]], float)
        if how == "n":
            ax.plot(vv + xo, y, color=col, lw=1.5)
        elif how == "s":
            ax.axvline(xo + 0.5, color=RULE, lw=0.6, zorder=0)
            ax.plot(0.5 * vv + xo + 0.5, y, color=col, lw=1.5)
        else:
            ax.axvline(xo + 0.5, color=RULE, lw=0.6, zorder=0)
            # sinks blue to the left, sources red to the right (the poster's convention)
            ax.fill_betweenx(y, xo + 0.5, xo + 0.5 + 0.5 * np.nan_to_num(vv), where=np.nan_to_num(vv) < 0, color="#2f6fb3", alpha=0.6, lw=0)
            ax.fill_betweenx(y, xo + 0.5, xo + 0.5 + 0.5 * np.nan_to_num(vv), where=np.nan_to_num(vv) >= 0, color="#c0392b", alpha=0.5, lw=0)
        ax.text(xo + 0.5, 66.4 + 2.2 * (len([1 for k_, *_r in show[:show.index((key, name, col, how))] if k_ in cur]) % 2),
                name, ha="center", va="top", fontsize=8.5, color=col)
        xo += 1.18
    for b in rep.get("bad") or []:
        ax.axhspan(b - 0.5, b + 0.5, color="#eeeeee", zorder=-1, lw=0)
    for l in rep["landmarks"]:
        k = l["key"].replace("ps_", "").replace("bt_", "")
        c = LM_COL.get(k, "#999999")
        ax.plot([-0.15, xo], [l["x"] + 1] * 2, color=c, lw=0.9, ls=(0, (4, 2)), alpha=0.9)
        ax.text(xo + 0.05, l["x"] + 1, LM_NAME.get(l["key"], l["key"]), fontsize=7.5, color=c, va="center")
    ax.set_ylim(65, 0)
    ax.set_xlim(-0.25, xo + 1.6)
    ax.set_xticks([])
    ax.set_ylabel("contact (1 = top, 20 um apart)", fontsize=9)
    for s in ("top", "right", "bottom"):
        ax.spines[s].set_visible(False)
    ax.set_title("What the recording shows (each curve scaled to its own range)", fontsize=11, loc="left", color=INK)

    # B: the atlas layer under each contact
    ax2 = fig.add_subplot(gs[1])
    lay = rep["answer"]["layers"]
    codes = np.array([atl.code.get(k, 0) for k in lay])[:, None]
    ax2.imshow(codes, cmap=cm, vmin=0, vmax=255, aspect="auto", extent=(0, 1, 64.5, 0.5), interpolation="nearest")
    k0 = 0
    for key, n in runs(lay):
        if n >= 2:
            ax2.text(1.06, k0 + n / 2 + 0.5, (atl.label.get(atl.code.get(key, 0)) or key or "outside"), fontsize=7.5, va="center", color=INK)
        ax2.plot([0, 1], [k0 + 0.5] * 2, color="white", lw=0.6)
        k0 += n
    for l in rep["landmarks"]:
        k = l["key"].replace("ps_", "").replace("bt_", "")
        ax2.plot([0.5], [l["x"] + 1], "o", ms=4.5, color=LM_COL.get(k, "#999"), mec="white", mew=0.6)
    ax2.set_ylim(64.5, 0.5)
    ax2.set_xlim(0, 1.9)
    ax2.set_xticks([])
    ax2.set_yticks([1, 16, 32, 48, 64])
    for s in ("top", "right", "bottom"):
        ax2.spines[s].set_visible(False)
    ax2.set_title("Atlas layer under\neach contact (dot = found)", fontsize=10, loc="left", color=INK)

    # C: the coronal section through the probe's middle
    ax3 = fig.add_subplot(gs[2])
    c1, c64 = np.array(rep["answer"]["line"][0]), np.array(rep["answer"]["line"][1])
    mid = (c1 + c64) / 2
    i_ap = int(np.clip((mid[0] - atl.origin[0]) // atl.um, 0, atl.shape[0] - 1))
    sl = atl.L[i_ap]
    x0 = atl.origin[2]
    x1 = x0 + sl.shape[1] * atl.um
    y0 = atl.origin[1]
    ax3.imshow(sl, cmap=cm, vmin=0, vmax=255, extent=(x0, x1, y0 + sl.shape[0] * atl.um, y0), interpolation="nearest")
    for cl in rep.get("cloud") or []:
        p, q = np.array(cl[0]), np.array(cl[1])
        ax3.plot([p[2], q[2]], [p[1], q[1]], color="#222222", alpha=0.07, lw=1)
    ax3.plot([c1[2], c64[2]], [c1[1], c64[1]], color="#111111", lw=2.6, solid_capstyle="round")
    ax3.plot([c1[2]], [c1[1]], "o", color="#111111", ms=4)
    ax3.set_xlim(5700, 8700)
    ax3.set_ylim(3800, 300)
    ax3.set_aspect("equal")
    ax3.set_xticks([5700, 6700, 7700, 8700])
    ax3.set_xticklabels(["0", "1", "2", "3"])
    ax3.set_yticks([])
    ax3.set_xlabel("mm from the midline (drawn on the right hemisphere)", fontsize=9)
    for s in ("top", "right", "left"):
        ax3.spines[s].set_visible(False)
    a = rep["answer"]
    ax3.set_title(("Coronal section %.2f mm behind bregma" + chr(10) + "best probe (solid) and the cloud of probes the evidence allows (faint)")
                  % ((mid[0] - A.BREGMA["ap"]) / 1000.0), fontsize=10, loc="left", color=INK)

    # the words
    st_ = a.get("stretch") or {}
    r = a["ranges"]
    w = a["words"]
    ev = rep["evidence"]
    cnt = ev["counts"]
    lines = [
        "Entry AP %.2f mm, ML %.2f mm from bregma (%s / %s); contact 1 %.2f mm deep, contact 64 %.2f mm (%s); tilt %.1f deg sideways, %.1f deg front-back (%s); size %.2f%s."
        % (a["entry"]["ap"], abs(a["entry"]["ml"]), w["ap"], w["ml"], a["depth_um"]["contact1"] / 1000.0, a["depth_um"]["contact64"] / 1000.0,
           w["depth"], a["tilt_ml"], a["tilt_ap"], w["tilt"], a["scale"],
           ("; dentate x%.2f%s" % (st_["k"], (" (outside the controls' range)" if st_.get("outside") else " (within the controls' range)") if "outside" in st_ else "")) if st_.get("k") else ""),
        "95%% ranges: entry AP %.2f to %.2f, ML %.2f to %.2f; depth of contact 1 %.0f to %.0f um."
        % (r["entry_ap"]["lo"], r["entry_ap"]["hi"], r["entry_ml"]["lo"], r["entry_ml"]["hi"], r["depth1"]["lo"], r["depth1"]["hi"]),
        "Layers down the shank: " + ", ".join("%s %d" % ((atl.label.get(atl.code.get(k, 0)) or k or "outside"), n) for k, n in runs(lay)) + ".",
        "Evidence: %d ripples, %d theta troughs, walking %ds, still %ds; dentate events %d DS, %d P-spikes, %d BTs from %s."
        % (cnt["ripples"], cnt["troughs"], ev["walk_s"], ev["still_s"], cnt["ds"], cnt["ps"], cnt["bt"], ev.get("events_source") or "none"),
        "Probe: H3 (%s)." % (rec.get("probe_why") or "") + ("  Bad contacts: %s." % ", ".join(str(b) for b in rep["bad"]) if rep.get("bad") else ""),
    ]
    nf = [n for n in (rep.get("notes") or []) if isinstance(n, str)]
    if nf:
        lines.append("Not found: " + "; ".join(n.rstrip(".") for n in nf[:6]) + ".")
    yy = 0.215
    for ln in lines:
        for part in textwrap.wrap(ln, 205):
            fig.text(0.03, yy, part, fontsize=9.6, color=INK if ln is lines[0] else "#333333")
            yy -= 0.024
    pdf.savefig(fig)
    plt.close(fig)


def divider(pdf, title, sub, rows):
    fig = plt.figure(figsize=(16, 9.6))
    fig.text(0.05, 0.86, title, fontsize=28, weight="bold", color=INK)
    y = 0.80
    for part in textwrap.wrap(sub, 150):
        fig.text(0.05, y, part, fontsize=12, color=MUTED)
        y -= 0.032
    y -= 0.02
    if rows:
        cols = ["mouse", "group", "recording", "side", "verdict", "entry AP / ML (mm)", "contact 1 depth", "hpc contacts", "DS events"]
        xs = [0.05, 0.11, 0.18, 0.43, 0.48, 0.56, 0.69, 0.78, 0.86]
        for x, c in zip(xs, cols):
            fig.text(x, y, c, fontsize=10, weight="bold", color=INK)
        y -= 0.028
        step = min(0.024, (y - 0.02) / max(len(rows), 1))
        fs = 9.5 if step >= 0.022 else max(6.5, 9.5 * step / 0.022)
        for r in rows:
            for x, c in zip(xs, r):
                fig.text(x, y, c, fontsize=fs, color="#9b2335" if c == "MISS" else ("#8a5a00" if c == "one layer" else "#333333"))
            y -= step
    pdf.savefig(fig)
    plt.close(fig)


def draw(pdf, atl, cm, rep, rec, v):
    if rep.get("answer") is None:
        page_unplaced(pdf, rep, rec)
    else:
        page(pdf, atl, cm, rep, rec, None, v)


def row(rep, rec, v):
    a = rep["answer"]
    if a is None:
        return [rep["mouse"], GROUP_NAME.get(rep["group"], rep["group"]), (rep.get("label") or "")[:34],
                rep.get("side") or "?", "MISS", "not placed", "-", "0", str(rep["evidence"]["counts"]["ds"])]
    return [rep["mouse"], GROUP_NAME.get(rep["group"], rep["group"]), (rep.get("label") or "")[:34],
            rep.get("side") or "?", {"miss": "MISS", "weak": "one layer"}.get(v[0], "placed"),
            "%.2f / %.2f" % (a["entry"]["ap"], abs(a["entry"]["ml"])), "%.2f mm" % (a["depth_um"]["contact1"] / 1000.0),
            str(v[2]), str(rep["evidence"]["counts"]["ds"])]


def unplaced(rec, status):
    """A recording Sextant could not place at all (fewer than two landmarks):
    a stand-in report with the evidence and what was found, no probe."""
    from backend.sextant import detectors, evidence, report
    p = os.path.join(ROOT, "app", "GUI_logs", ".cache", "sextant", rec["gid"], "evidence.npz")
    if not os.path.exists(p):
        return None
    ev = evidence.load(p)
    lms, notes = detectors.detect(ev)
    bad = np.asarray(ev["is_bad"], bool) | detectors.noisy(ev)
    return {"mouse": rec["mouse"], "group": rec["group"], "gid": rec["gid"], "label": rec.get("label"),
            "side": rec.get("hemisphere"), "bad": [int(k) + 1 for k in np.flatnonzero(bad)],
            "evidence": {"curves": report.curves(ev, bad),
                         "counts": {k: int(ev.get("n_" + k, 0)) for k in ("ripples", "troughs", "ds", "ps", "bt")},
                         "walk_s": round(float(ev.get("walk_s", 0))), "still_s": round(float(ev.get("still_s", 0))),
                         "events_source": ev.get("events_source")},
            "landmarks": [{k: v for k, v in l.items() if k in ("key", "x", "sigma", "why")} for l in lms],
            "notes": notes, "answer": None, "error": (status or {}).get("error", "")[-300:]}


def page_unplaced(pdf, rep, rec):
    fig = plt.figure(figsize=(16, 9.6))
    side = {"L": "left", "R": "right"}.get(rep.get("side"), "side unknown")
    fig.text(0.03, 0.955, "%s  %s" % (rep["mouse"], GROUP_NAME.get(rep["group"], rep["group"])),
             fontsize=19, weight="bold", color=INK)
    fig.text(0.03, 0.925, "%s  |  %s hemisphere  |  %s" % (rep.get("label") or "", side, rep["gid"]), fontsize=11, color=MUTED)
    fig.text(0.97, 0.952, " MISS ", fontsize=14, weight="bold", color="#9b2335", ha="right",
             bbox=dict(boxstyle="round,pad=0.35", fc="#f6dfe2", ec="#9b2335", lw=1))
    fig.text(0.97, 0.922, "fewer than two layers found: nothing to place", fontsize=10, color=MUTED, ha="right")
    ax = fig.add_axes([0.05, 0.31, 0.5, 0.57])
    cur = rep["evidence"]["curves"]
    y = np.arange(1, 65)
    xo = 0.0
    for key, name, col in (("mua", "multiunit", "#555555"), ("ripple_theta", "ripple / theta", "#4f8a2b"),
                           ("theta", "theta amplitude", "#7a4fa0"), ("fast_gamma", "fast gamma", "#d29a1e")):
        if key in cur:
            vv = np.array([np.nan if x is None else x for x in cur[key]], float)
            ax.plot(vv + xo, y, color=col, lw=1.5)
            ax.text(xo + 0.5, 67.6, name, ha="center", va="top", fontsize=8.5, color=col)
            xo += 1.18
    for l in rep["landmarks"]:
        c = LM_COL.get(l["key"], "#999999")
        ax.plot([-0.15, xo], [l["x"] + 1] * 2, color=c, lw=0.9, ls=(0, (4, 2)))
        ax.text(xo + 0.05, l["x"] + 1, LM_NAME.get(l["key"], l["key"]), fontsize=7.5, color=c, va="center")
    ax.set_ylim(65, 0)
    ax.set_xlim(-0.25, xo + 1.6)
    ax.set_xticks([])
    ax.set_ylabel("contact (1 = top, 20 um apart)", fontsize=9)
    for s in ("top", "right", "bottom"):
        ax.spines[s].set_visible(False)
    ax.set_title("What the recording shows (each curve scaled to its own range)", fontsize=11, loc="left")
    cnt = rep["evidence"]["counts"]
    lines = ["Sextant found %s, so there is no pose to fit; the recording is counted as a Miss."
             % (("only " + ", ".join(LM_NAME.get(l["key"], l["key"]) for l in rep["landmarks"])) if rep["landmarks"] else "no landmark"),
             "Evidence: %d ripples, %d theta troughs, walking %ds, still %ds; dentate events %d DS from %s."
             % (cnt["ripples"], cnt["troughs"], rep["evidence"]["walk_s"], rep["evidence"]["still_s"], cnt["ds"],
                rep["evidence"].get("events_source") or "none"),
             "Probe: H3 (%s)." % (rec.get("probe_why") or "")]
    nf = [n for n in (rep.get("notes") or []) if isinstance(n, str)]
    if nf:
        lines.append("Not found: " + "; ".join(n.rstrip(".") for n in nf[:8]) + ".")
    yy = 0.205
    for ln in lines:
        for part in textwrap.wrap(ln, 205):
            fig.text(0.03, yy, part, fontsize=9.6, color="#333333")
            yy -= 0.024
    pdf.savefig(fig)
    plt.close(fig)


def main(pl_dir, cohort_path, status_dir, out_dir):
    atl = A.load()
    cm = cmap(atl)
    recs = json.load(open(cohort_path, encoding="utf-8"))["recordings"]
    have, failed = [], []
    for rec in recs:
        p = os.path.join(pl_dir, rec["gid"] + ".json")
        sp = os.path.join(status_dir, "%s_%s.json" % (rec["project"], rec["mouse"]))
        status = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
        if not os.path.exists(p):
            rep = unplaced(rec, status) if "Fewer than two landmarks" in (status.get("error") or "") else None
            if rep:
                have.append((rec, rep, ("miss", "fewer than two layers found: nothing to place", 0)))
            else:
                failed.append(rec)
            continue
        rep = json.load(open(p, encoding="utf-8"))
        have.append((rec, rep, verdict(rep, atl)))
    os.makedirs(out_dir, exist_ok=True)
    summary = []
    num = lambda m: int(m[1:]) if m[1:].isdigit() else 0
    # ---- PTEN
    P = [x for x in have if x[0]["project"] == "PTEN"]
    order = {"CTL": 0, "PTEN": 1, "DKO": 2}
    P.sort(key=lambda x: (order.get(x[0]["group"], 9), num(x[0]["mouse"])))
    hits = [x for x in P if x[2][0] != "miss"]
    miss = [x for x in P if x[2][0] == "miss"]
    out = os.path.join(out_dir, "Sextant_PTEN_112826.pdf")
    with PdfPages(out) as pdf:
        divider(pdf, "Sextant: every PTEN mouse", "Where Sextant puts each mouse's H3 probe, from the recording alone (the lab's layer labels are never read). "
                "One recording a mouse: the feeder sheet's baseline. %d placed, %d Miss; m6 left out (standing rule)." % (len(hits), len(miss))
                + (" Not run: %s." % ", ".join(r["mouse"] for r in failed if r["project"] == "PTEN") if any(r["project"] == "PTEN" for r in failed) else "")
                + " " + MISS_RULE, [row(rep, rec, v) for rec, rep, v in P])
        for g in ("CTL", "PTEN", "DKO"):
            gx = [x for x in hits if x[0]["group"] == g]
            if not gx:
                continue
            divider(pdf, {"CTL": "Controls", "PTEN": "PTEN", "DKO": "PTEN DKO"}[g], "%d recordings." % len(gx), [row(rep, rec, v) for rec, rep, v in gx])
            for rec, rep, v in gx:
                draw(pdf, atl, cm, rep, rec, v)
        divider(pdf, "Miss", MISS_RULE + " %d recordings." % len(miss), [row(rep, rec, v) for rec, rep, v in miss])
        for rec, rep, v in miss:
            draw(pdf, atl, cm, rep, rec, v)
    summary.append(out)
    # ---- KCNT1
    K = [x for x in have if x[0]["project"] == "KCNT1"]
    gord = {"WT": 0, "Het": 1, "Hom": 2}
    K.sort(key=lambda x: (gord.get(x[0]["group"], 9), num(x[0]["mouse"])))
    lock = [x for x in K if x[0]["section"] == "lock"]
    kmiss = [x for x in K if x[0]["section"] != "lock" and x[2][0] == "miss"]
    rest = [x for x in K if x[0]["section"] != "lock" and x[2][0] != "miss"]
    out = os.path.join(out_dir, "Sextant_KCNT1_112826.pdf")
    with PdfPages(out) as pdf:
        divider(pdf, "Sextant: every KCNT1 mouse with an H3 probe",
                "Non-urethane KCNT1 recordings made with an H3 (Jarvis's records, checked against the lab's KCNT1 sheet; H10 sessions left out). "
                "One recording a mouse. Section 1: the %d recordings whose dentate spikes went through Lock. Section 2: Miss (%d). Section 3: the rest (%d)."
                % (len(lock), len(kmiss), len(rest))
                + (" Not run: %s." % ", ".join(r["mouse"] for r in failed if r["project"] == "KCNT1") if any(r["project"] == "KCNT1" for r in failed) else ""),
                [row(rep, rec, v) for rec, rep, v in lock + kmiss + rest])
        divider(pdf, "1  DS analysed through Lock", "The ten mice of the 10-mouse DS run (dentate events from its Root Canal Halo run) and m310 s2 "
                "(Lock done, left out of that run; its Lock stamps read as DS). A Lock recording Sextant calls a Miss stays here, marked.",
                [row(rep, rec, v) for rec, rep, v in lock])
        for rec, rep, v in lock:
            draw(pdf, atl, cm, rep, rec, v)
        divider(pdf, "2  Miss", MISS_RULE + " Recordings outside Lock.", [row(rep, rec, v) for rec, rep, v in kmiss])
        for rec, rep, v in kmiss:
            draw(pdf, atl, cm, rep, rec, v)
        divider(pdf, "3  The rest", "Every other KCNT1 H3 mouse: the longest H3 recording of each. No dentate events have been curated for these, "
                "so they are placed from CA1, the sharp wave, theta, gamma and the thalamus only.", [row(rep, rec, v) for rec, rep, v in rest])
        for rec, rep, v in rest:
            draw(pdf, atl, cm, rep, rec, v)
    summary.append(out)
    nil = {"entry": {"ap": None, "ml": None}, "depth_um": {"contact1": None}, "tilt_ml": None, "tilt_ap": None,
           "scale": None, "words": None}
    tab = [{"project": rec["project"], "section": rec["section"], "mouse": rep["mouse"], "group": rep["group"], "gid": rep["gid"],
            "label": rep.get("label"), "side": rep.get("side"), "verdict": v[0], "why": v[1], "hpc_contacts": v[2],
            "entry_ap": (rep["answer"] or nil)["entry"]["ap"], "entry_ml": (rep["answer"] or nil)["entry"]["ml"],
            "depth1_um": (rep["answer"] or nil)["depth_um"]["contact1"], "tilt_ml": (rep["answer"] or nil)["tilt_ml"],
            "tilt_ap": (rep["answer"] or nil)["tilt_ap"], "scale": (rep["answer"] or nil)["scale"], "words": (rep["answer"] or nil)["words"], "landmarks": [l["key"] for l in rep["landmarks"]],
            "ds": rep["evidence"]["counts"]["ds"], "events_source": rep["evidence"].get("events_source")} for rec, rep, v in have]
    json.dump({"placed": tab, "not_run": [{"mouse": r["mouse"], "project": r["project"], "gid": r["gid"]} for r in failed]},
              open(os.path.join(out_dir, "sextant_summary.json"), "w"), indent=1)
    print("\n".join(summary))
    print("placed", len(have), "not run", len(failed), "miss", sum(1 for x in have if x[2][0] == "miss"))


if __name__ == "__main__":
    main(*sys.argv[1:5])
