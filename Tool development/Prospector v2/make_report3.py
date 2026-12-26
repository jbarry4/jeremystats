# -*- coding: utf-8 -*-
"""Prospector v2, steps 3-5 report: model types, ensembles, transformers.

    python make_report3.py   -> Prospector_v2_steps3-5_models_ensembles_transformers.pdf

The words live in report3_text.py (written after reading the results); the
numbers and figures come from the results files.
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
PDF = os.path.join(HERE, "Prospector_v2_steps3-5_models_ensembles_transformers.pdf")
HTML = os.path.join(OUT, "report3.html")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def load(name):
    with open(os.path.join(OUT, name), encoding="utf-8") as fh:
        return json.load(fh)


M = {}
for f in ("step3_results.json", "step5_results.json", "step5b_results.json",
          "step5c_results.json", "step5d_results.json"):
    for k, v in load(f)["models"].items():
        M[k] = v
SEEDS = load("step3_seeds.json")
E = load("step4_results.json")["ensembles"]
S2 = load("step2_results.json")["seeds"]["base"]

NAME = {
    "hgb": "Boosted trees (today's Prospector)",
    "blend": "Blend of 5 boosted-tree sets",
    "hgb_all": "Boosted trees + step-2 measurements",
    "forest": "Random forest",
    "extra": "Extremely randomized trees",
    "logistic": "Logistic regression",
    "mlp": "Small neural network",
    "hgb_new": "Boosted trees on step-2 measurements only",
    "tf_pre": "A. Transformer, &plusmn;0.24 s, pretrained",
    "tf_scratch": "B. Transformer, &plusmn;0.24 s, labels only",
    "hgb_emb": "C. Boosted trees + transformer's 256 numbers",
    "hgb_embonly": "D. Boosted trees on transformer's numbers only",
    "tf_ctx": "E. Event-set transformer (31 neighbors)",
    "hgb_ctx": "F. Boosted trees + inputs relative to recording",
    "rec_wide": "G. Transformer, &plusmn;5 s (VACC)",
    "rec_all": "H. Transformer, &plusmn;5 s + rest of recording (VACC)",
    "mean, trees": "Average of the 5 tree models",
    "mean, hgb + forest": "Average: boosted trees + random forest",
    "mean, trees + tf_pre": "Average: 5 tree models + transformer A",
    "mean, hgb + forest + tf_pre": "Average: boosted trees + forest + transformer A",
    "mean, trees + rec_wide": "Average: 5 tree models + transformer G",
    "mean, hgb + forest + rec_wide": "Average: boosted trees + forest + transformer G",
    "mean, trees + rec_all": "Average: 5 tree models + transformer H",
    "mean, hgb + forest + rec_all": "Average: boosted trees + forest + transformer H",
    "mean, all": "Average of all 16 models",
    "mean, mixed": "Average of 4 different kinds",
    "mean, best 3": "Average of the best 3 (chosen per session)",
    "stack": "Learned weighting of all 16 (stacking)",
    "all agree": "Spike only when the best 3 all agree",
}
STEP3 = ["hgb", "blend", "hgb_all", "forest", "extra", "logistic", "mlp", "hgb_new"]
STEP5 = ["tf_pre", "tf_scratch", "hgb_emb", "hgb_embonly", "tf_ctx", "hgb_ctx",
         "rec_wide", "rec_all"]
STEP4 = ["mean, trees", "mean, hgb + forest", "mean, trees + tf_pre",
         "mean, hgb + forest + tf_pre", "mean, trees + rec_all", "mean, trees + rec_wide",
         "mean, hgb + forest + rec_all", "mean, hgb + forest + rec_wide",
         "mean, best 3", "all agree", "mean, all", "stack", "mean, mixed"]
BLUE, ORANGE, GREEN, YELLOW = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"
INK, INK2, GRID = "#1f1f1e", "#5f5e58", "#e4e3de"

exec(open(os.path.join(HERE, "report3_text.py"), encoding="utf-8").read())  # TEXT


def pct(x):
    return "%.0f%%" % (100 * x)


def png(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor="white")
    plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def plain(s):
    return s.replace("&plusmn;", "\u00b1")


def style(ax):
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(axis="y", length=0)
    ax.tick_params(axis="x", labelsize=7.5, colors=INK2)


def row(key, t, u):
    a, b = t["t1.0"], t["t0.99"]
    return ("<tr><td>%s</td><td>%.3f</td><td>%.3f</td><td>%s</td><td>%d</td>"
            "<td>%s</td><td>%d</td><td>%.3f</td></tr>"
            % (NAME[key], t["auc_pooled"], t["auc_median_session"],
               pct(a["recall"]), a["garbage_through"], pct(b["recall"]),
               b["garbage_through"], u["auc_pooled"]))


def table(keys, src):
    out = []
    for k in keys:
        r = src[k]
        out.append(row(k, r["total"], r["unprimed"]))
    return "".join(out)


def fig_strict():
    """Spikes confirmed at the zero-garbage bar, singles and averages."""
    items = [("hgb", M["hgb"]["total"], [t for t in S2[1:]], BLUE),
             ("blend", M["blend"]["total"], [], BLUE),
             ("forest", M["forest"]["total"], [SEEDS["forest_s1"], SEEDS["forest_s2"]], BLUE),
             ("tf_pre", M["tf_pre"]["total"], [], BLUE),
             ("mean, trees", E["mean, trees"]["total"], [], ORANGE),
             ("mean, hgb + forest", E["mean, hgb + forest"]["total"], [], ORANGE),
             ("mean, trees + tf_pre", E["mean, trees + tf_pre"]["total"], [], ORANGE),
             ("mean, hgb + forest + tf_pre", E["mean, hgb + forest + tf_pre"]["total"], [], ORANGE)]
    n = len(items)
    fig, ax = plt.subplots(figsize=(7.2, 0.3 * n + 0.9), dpi=200)
    for k, (key, t, reps, col) in enumerate(items):
        x = 100 * t["t1.0"]["recall"]
        ax.scatter([x], [k], s=36, color=col, edgecolor="white", linewidth=1.2, zorder=3)
        for r in reps:
            ax.scatter([100 * r["t1.0"]["recall"]], [k], s=30, facecolor="white",
                       edgecolor=col, linewidth=1.3, zorder=3)
        g = t["t1.0"]["garbage_through"]
        xr = max([x] + [100 * r["t1.0"]["recall"] for r in reps])
        ax.annotate("%d garbage" % g, (xr, k), xytext=(7, -3), textcoords="offset points",
                    fontsize=6.8, color=INK2)
    ax.set_yticks(range(n))
    ax.set_yticklabels([plain(NAME[i[0]]) for i in items], fontsize=7.8, color=INK)
    ax.invert_yaxis()
    ax.set_xlim(0, 32)
    ax.set_xlabel("Spikes confirmed at the zero-garbage bar (%)", fontsize=8, color=INK)
    style(ax)
    ax.axhline(3.5, color=INK2, linewidth=0.6)
    for k in range(n - 1):
        if k != 3:
            ax.axhline(k + 0.5, color=GRID, linewidth=0.6)
    from matplotlib.lines import Line2D
    h = [Line2D([], [], marker="o", ls="", color=BLUE, label="single model"),
         Line2D([], [], marker="o", ls="", color=ORANGE, label="average of models"),
         Line2D([], [], marker="o", ls="", markerfacecolor="white", markeredgecolor=INK2,
                label="repeat run, different seed")]
    ax.legend(handles=h, loc="upper center", bbox_to_anchor=(0.4, -0.2), ncol=3,
              frameon=False, fontsize=7.2)
    fig.tight_layout()
    return png(fig)


def fig_sessions():
    """Per-session AUC: today's model and the transformers."""
    series = [("hgb", BLUE, "Today's model"), ("tf_pre", ORANGE, "A. \u00b10.24 s"),
              ("rec_wide", GREEN, "G. \u00b15 s"), ("rec_all", YELLOW, "H. \u00b15 s + recording")]
    sess = [r["session"] for r in M["hgb"]["sessions"]]
    n = len(sess)
    fig, ax = plt.subplots(figsize=(7.2, 0.24 * n + 1.0), dpi=200)
    for i, (key, col, lab) in enumerate(series):
        xs = [r["auc"] for r in M[key]["sessions"]]
        ax.scatter(xs, [k + (i - 1.5) * 0.15 for k in range(n)], s=26, color=col,
                   edgecolor="white", linewidth=1.1, zorder=3, label=lab)
    ax.set_yticks(range(n))
    ax.set_yticklabels([" ".join(s.split()[1:3]) for s in sess], fontsize=8, color=INK)
    ax.invert_yaxis()
    ax.set_xlim(0.68, 1.0)
    ax.set_xlabel("AUC within the session", fontsize=8, color=INK)
    style(ax)
    for k in range(n - 1):
        ax.axhline(k + 0.5, color=GRID, linewidth=0.6)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=4, frameon=False,
              fontsize=7.2, handletextpad=0.2, columnspacing=1.0)
    fig.tight_layout()
    return png(fig)


def build():
    f_runs = [M["forest"]["total"], SEEDS["forest_s1"], SEEDS["forest_s2"]]
    h_runs = S2
    html = TEXT.format(
        fig1=fig_strict(), fig2=fig_sessions(),
        t3=table(STEP3, M), t4=table(STEP4, E), t5=table(STEP5, M),
        f_lo=pct(min(t["t1.0"]["recall"] for t in f_runs)),
        f_hi=pct(max(t["t1.0"]["recall"] for t in f_runs)),
        h_lo=pct(min(t["t1.0"]["recall"] for t in h_runs)),
        h_hi=pct(max(t["t1.0"]["recall"] for t in h_runs)))
    with open(HTML, "w", encoding="utf-8") as fh:
        fh.write(html)
    subprocess.run([EDGE, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    "--print-to-pdf=" + PDF, "file:///" + HTML.replace("\\", "/")],
                   check=True, timeout=120)
    print("wrote", PDF)


if __name__ == "__main__":
    build()
