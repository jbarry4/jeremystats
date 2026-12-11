# -*- coding: utf-8 -*-
"""Prospector v2, step 1 report: out/step1_results.json -> PDF.

    python make_report.py   -> Prospector_v2_step1_training_sets.pdf

The words live in TEXT below (written after reading the results); the
numbers and the figure come from the results file.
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
PDF = os.path.join(HERE, "Prospector_v2_step1_training_sets.pdf")
HTML = os.path.join(OUT, "report.html")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

R = json.load(open(os.path.join(OUT, "step1_results.json"), encoding="utf-8"))
F = R["facts"]
SETS = ["A", "B", "C", "D", "E"]
NAME = {"A": "PTEN only (today's Prospector data)",
        "B": "KCNT1 only",
        "C": "KCNT1 + all PTEN",
        "D": "KCNT1 + PTEN garbage only",
        "E": "KCNT1 + all PTEN at half weight"}
SHORT = {"A": "PTEN only", "B": "KCNT1 only", "C": "KCNT1 + all PTEN",
         "D": "KCNT1 + PTEN garbage", "E": "KCNT1 + PTEN, half weight"}
COLOR = {"A": "#2a78d6", "B": "#eb6834", "C": "#1baf7a", "D": "#eda100",
         "E": "#e87ba4"}
INK, INK2, GRID = "#1f1f1e", "#5f5e58", "#e4e3de"

exec(open(os.path.join(HERE, "report_text.py"), encoding="utf-8").read())  # TEXT


def short_session(lbl):
    p = lbl.split()
    return " ".join(p[1:3]) if len(p) >= 3 else lbl


def pct(x):
    return "%.0f%%" % (100 * x)


def fig_sessions(bar="t0.99"):
    """Share of each session's spikes called Spike, per training set."""
    sess = [r["session"] for r in R["sets"]["A"]["sessions"]]
    n = len(sess)
    fig, ax = plt.subplots(figsize=(7.2, 0.27 * n + 1.1), dpi=200)
    off = {s: (i - 2) * 0.14 for i, s in enumerate(SETS)}
    for s in SETS:
        rows = R["sets"][s]["sessions"]
        xs = [100 * r[bar]["recall"] for r in rows]
        ys = [k + off[s] for k in range(n)]
        ax.scatter(xs, ys, s=26, color=COLOR[s], edgecolor="white",
                   linewidth=1.2, zorder=3, label=SHORT[s])
        for x, y, r in zip(xs, ys, rows):
            if r[bar]["garbage_through"]:
                ax.annotate(str(r[bar]["garbage_through"]), (x, y),
                            xytext=(5, -3), textcoords="offset points",
                            fontsize=6.5, color=INK2)
    ax.set_yticks(range(n))
    ax.set_yticklabels([short_session(x) for x in sess], fontsize=8, color=INK)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Spikes called Spike (%)", fontsize=8.5, color=INK)
    ax.tick_params(axis="x", labelsize=8, colors=INK2)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    for k in range(n - 1):
        ax.axhline(k + 0.5, color=GRID, linewidth=0.6)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=5,
              frameon=False, fontsize=7, handletextpad=0.2,
              columnspacing=0.9)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor="white")
    plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def main_table():
    rows = []
    for s in SETS:
        t = R["sets"][s]["total"]
        a, b = t["t1.0"], t["t0.99"]
        rows.append(
            "<tr><td><span class=sw style='background:%s'></span>%s</td>"
            "<td>%.3f</td><td>%.3f</td>"
            "<td>%s</td><td>%d</td><td>%s</td><td>%d</td><td>%s</td></tr>"
            % (COLOR[s], NAME[s], t["auc_pooled"], t["auc_median_session"],
               pct(a["recall"]), a["garbage_through"],
               pct(b["recall"]), b["garbage_through"],
               pct(b["recall_median_session"])))
    return "".join(rows)


def unprimed_table():
    rows = []
    for s in SETS:
        t = R["unprimed"][s]["total"]
        b = t["t0.99"]
        rows.append("<tr><td>%s</td><td>%s</td><td>%.3f</td><td>%s</td><td>%d</td></tr>"
                    % (NAME[s], "{:,}".format(t["n"]), t["auc_pooled"],
                       pct(b["recall"]), b["garbage_through"]))
    return "".join(rows)


def shipped_table():
    sh = R["shipped"]
    called = sum(r["spike_called"] for r in sh)
    caught = sum(r["spikes_caught"] for r in sh)
    thru = sum(r["garbage_through"] for r in sh)
    return called, caught, thru


def data_table():
    rows = []
    for r in R["sets"]["A"]["sessions"]:
        rows.append("<tr><td>%s</td><td>%s</td><td>%s</td></tr>"
                    % (r["session"], "{:,}".format(r["n_spike"]),
                       "{:,}".format(r["n_garbage"])))
    return "".join(rows)


def build():
    called, caught, thru = shipped_table()
    html = TEXT.format(
        fig=fig_sessions(), main=main_table(), unprimed=unprimed_table(),
        data=data_table(), F=F,
        k_events="{:,}".format(F["kcnt1_events"]),
        k_spike="{:,}".format(F["kcnt1_spike"]),
        k_garbage="{:,}".format(F["kcnt1_garbage"]),
        p_events="{:,}".format(F["pten_events"]),
        p_spike="{:,}".format(F["pten_spike"]),
        p_garbage="{:,}".format(F["pten_garbage"]),
        sh_called="{:,}".format(called), sh_caught="{:,}".format(caught),
        sh_thru=thru,
        sh_recall=pct(caught / max(1, F["kcnt1_spike"])),
        shown="{:,}".format(F["shown_spike_call"]),
        shown_g=F["shown_spike_call_then_garbage"],
        left_ai="{:,}".format(F["label_left_as_prospector"]))
    with open(HTML, "w", encoding="utf-8") as fh:
        fh.write(html)
    subprocess.run([EDGE, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    "--print-to-pdf=" + PDF, "file:///" + HTML.replace("\\", "/")],
                   check=True, timeout=120)
    print("wrote", PDF)


if __name__ == "__main__":
    build()
