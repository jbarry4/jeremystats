# -*- coding: utf-8 -*-
"""Prospector v2, step 2 report: out/step2_results.json -> PDF.

    python make_report2.py   -> Prospector_v2_step2_new_inputs.pdf

The words live in report2_text.py (written after reading the results); the
numbers and the figures come from the results file.
"""
import base64
import io
import json
import os
import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
PDF = os.path.join(HERE, "Prospector_v2_step2_new_inputs.pdf")
HTML = os.path.join(OUT, "report2.html")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

R = json.load(open(os.path.join(OUT, "step2_results.json"), encoding="utf-8"))
V = R["variants"]
ORDER = ["base", "+entropy", "+pac", "+bandpower", "+all", "new only"]
NAME = {"base": "Today's inputs",
        "+entropy": "Today's + entropy",
        "+pac": "Today's + PAC",
        "+bandpower": "Today's + band power",
        "+all": "Today's + all three",
        "new only": "The three new families only"}
BLUE, ORANGE = "#2a78d6", "#eb6834"
INK, INK2, GRID = "#1f1f1e", "#5f5e58", "#e4e3de"

exec(open(os.path.join(HERE, "report2_text.py"), encoding="utf-8").read())  # TEXT

BAND = {"broad": "broadband", "theta": "theta", "beta": "beta",
        "lowgamma": "low gamma", "highgamma": "high gamma"}
WHERE = {"peak": "event channel", "med": "median channel",
         "max": "highest channel", "min": "lowest channel"}


def plain(name):
    """A measurement's code name in words."""
    p = name.split("_")
    if p[0] == "pe" and p[1] == "vs":
        return "Permutation entropy, event minus surround, %s" % BAND[p[3]]
    if p[0] == "pe":
        return "Permutation entropy, %s, %s" % (BAND[p[1]], WHERE[p[2]])
    if p[0] == "specent":
        return "Spectral entropy, %s" % WHERE[p[1]]
    if p[0] == "hjorth":
        return "Hjorth %s, %s" % ("mobility" if p[1] == "mob" else "complexity",
                                 WHERE[p[2]])
    if p[0] in ("sampen", "apen"):
        what = "Sample entropy" if p[0] == "sampen" else "Approximate entropy"
        return "%s, %s, event channel" % (what, BAND[p[1]])
    if p[0] == "higuchi":
        return "Fractal dimension (Higuchi), event channel"
    if p[0] == "pac":
        return "PAC, theta with %s, %s" % (BAND[p[2]], WHERE[p[3]])
    if p[0] == "relpow":
        return "Share of power in %s, %s" % (BAND[p[1]], WHERE[p[2]])
    return name


def pct(x):
    return "%.0f%%" % (100 * x)


def png(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor="white")
    plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def style(ax):
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(axis="y", length=0)
    ax.tick_params(axis="x", labelsize=7.5, colors=INK2)


def fig_variants():
    """AUC and zero-garbage recall per input set; repeat runs as hollow dots."""
    rows = ORDER[:-1]                  # "new only" is far off; in the table
    n = len(rows)
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 0.26 * n + 0.85), dpi=200,
                             sharey=True)
    for ax, (key, title, scale) in zip(axes, (
            ("auc", "AUC, all events", 1),
            ("rec", "Spikes confirmed at the zero-garbage bar (%)", 100))):
        for k, v in enumerate(rows):
            first = V[v]["total"]
            runs = R["seeds"].get(v, [first])

            def val(t):
                return t["auc_pooled"] if key == "auc" else t["t1.0"]["recall"]
            ax.scatter([scale * val(first)], [k], s=34, color=BLUE,
                       edgecolor="white", linewidth=1.2, zorder=3,
                       label="first run" if k == 0 else None)
            if len(runs) > 1:
                ax.scatter([scale * val(t) for t in runs[1:]], [k] * (len(runs) - 1),
                           s=30, facecolor="white", edgecolor=BLUE, linewidth=1.3,
                           zorder=3, label="repeat runs" if k == 0 else None)
        ax.set_title(title, fontsize=8.5, color=INK, loc="left")
        style(ax)
        for k in range(n - 1):
            ax.axhline(k + 0.5, color=GRID, linewidth=0.6)
    axes[0].set_xlim(0.880, 0.892)
    axes[1].set_xlim(10, 15)
    axes[0].set_yticks(range(n))
    axes[0].set_yticklabels([NAME[v] for v in rows], fontsize=8, color=INK)
    axes[0].invert_yaxis()
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=2, frameon=False, fontsize=7.5,
               bbox_to_anchor=(0.6, -0.01))
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    return png(fig)


def fig_single(top=12):
    """The best single new measurements: AUC on KCNT1 and on PTEN."""
    rows = R["single"][:top]
    n = len(rows)
    fig, ax = plt.subplots(figsize=(7.2, 0.24 * n + 0.9), dpi=200)
    for k, r in enumerate(rows):
        a, b = r["auc_kcnt1"], r["auc_pten"]
        ax.plot([min(a, b), max(a, b)], [k, k], color=GRID, linewidth=2, zorder=1)
        ax.scatter([a], [k], s=30, color=ORANGE, edgecolor="white", linewidth=1.2,
                   zorder=3, label="KCNT1" if k == 0 else None)
        ax.scatter([b], [k], s=30, color=BLUE, edgecolor="white", linewidth=1.2,
                   zorder=3, label="PTEN" if k == 0 else None)
    ax.set_yticks(range(n))
    ax.set_yticklabels([plain(r["name"]) for r in rows], fontsize=7.5, color=INK)
    ax.invert_yaxis()
    ax.set_xlim(0.5, 0.8)
    ax.set_xlabel("AUC of the measurement on its own (0.5 = chance)",
                  fontsize=8, color=INK)
    style(ax)
    ax.legend(loc="lower right", frameon=False, fontsize=7.5)
    fig.tight_layout()
    return png(fig)


def main_table():
    out = []
    for v in ORDER:
        t = V[v]["total"]
        a, b = t["t1.0"], t["t0.99"]
        out.append("<tr><td>%s</td><td>%d</td><td>%.3f</td><td>%.3f</td>"
                   "<td>%s</td><td>%d</td><td>%s</td><td>%d</td></tr>"
                   % (NAME[v], t["n_inputs"], t["auc_pooled"], t["auc_median_session"],
                      pct(a["recall"]), a["garbage_through"],
                      pct(b["recall"]), b["garbage_through"]))
    return "".join(out)


def seeds_table():
    out = []
    for v, runs in R["seeds"].items():
        auc = [t["auc_pooled"] for t in runs]
        z = [t["t1.0"]["recall"] for t in runs]
        g = [t["t0.99"]["garbage_through"] for t in runs]
        out.append("<tr><td>%s</td><td>%.3f to %.3f</td><td>%s to %s</td>"
                   "<td>%d to %d</td></tr>"
                   % (NAME[v], min(auc), max(auc), pct(min(z)), pct(max(z)),
                      min(g), max(g)))
    return "".join(out)


def build():
    s = R["single"]
    fam_best = {f: max(r["auc_kcnt1"] for r in s if r["family"] == f)
                for f in ("entropy", "pac", "bandpower")}
    html = TEXT.format(
        fig1=fig_variants(), fig2=fig_single(), main=main_table(),
        seeds=seeds_table(),
        n_single=len(s),
        n_kcnt1_better=sum(1 for r in s if r["auc_kcnt1"] > r["auc_pten"]),
        best_ent="%.2f" % fam_best["entropy"], best_pac="%.2f" % fam_best["pac"],
        best_bp="%.2f" % fam_best["bandpower"],
        hours="%.1f" % (R["minutes"] / 60))
    with open(HTML, "w", encoding="utf-8") as fh:
        fh.write(html)
    subprocess.run([EDGE, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    "--print-to-pdf=" + PDF, "file:///" + HTML.replace("\\", "/")],
                   check=True, timeout=120)
    print("wrote", PDF)


if __name__ == "__main__":
    build()
