"""KCNT1 10 mice: the version life of each recording, detection to poster."""
import io
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib import font_manager

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether,
                                PageBreak, PageTemplate, Paragraph, Spacer,
                                Table, TableStyle)

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, "data.json"), encoding="utf-8"))
OUT = sys.argv[1]

# ---- type and color -------------------------------------------------------
F = r"C:\Windows\Fonts"
pdfmetrics.registerFont(TTFont("Cal", os.path.join(F, "calibri.ttf")))
pdfmetrics.registerFont(TTFont("CalB", os.path.join(F, "calibrib.ttf")))
pdfmetrics.registerFont(TTFont("CalI", os.path.join(F, "calibrii.ttf")))
pdfmetrics.registerFont(TTFont("CalBI", os.path.join(F, "calibriz.ttf")))
pdfmetrics.registerFontFamily("Cal", normal="Cal", bold="CalB", italic="CalI", boldItalic="CalBI")
for fn in ("calibri.ttf", "calibrib.ttf"):
    font_manager.fontManager.addfont(os.path.join(F, fn))
plt.rcParams.update({"font.family": "Calibri", "font.size": 8,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.linewidth": 0.6, "axes.edgecolor": "#555555"})

INK = "#1d2327"
MUTED = "#6b7178"
RULE = "#d5d8dc"
GRAY = "#8a9099"       # detection and Junction: context, not a category
AMBER = "#c98a0e"      # Prospector (AI)
GREEN = "#2e7d4f"      # people, in Panning
BLUE = "#2a62a8"       # Lock read the people's version
RED = "#c2452d"        # Lock read the Prospector version
BAND = "#f3f4f6"

S = {
    "h1": ParagraphStyle("h1", fontName="CalB", fontSize=22, leading=26, textColor=INK, spaceAfter=4),
    "sub": ParagraphStyle("sub", fontName="Cal", fontSize=11.5, leading=15, textColor=MUTED, spaceAfter=14),
    "h2": ParagraphStyle("h2", fontName="CalB", fontSize=14, leading=18, textColor=INK, spaceBefore=6, spaceAfter=6),
    "h3": ParagraphStyle("h3", fontName="CalB", fontSize=10.5, leading=13, textColor=INK, spaceBefore=8, spaceAfter=3),
    "body": ParagraphStyle("body", fontName="Cal", fontSize=9.5, leading=12.6, textColor=INK, spaceAfter=6),
    "small": ParagraphStyle("small", fontName="Cal", fontSize=8, leading=10, textColor=MUTED),
    "cell": ParagraphStyle("cell", fontName="Cal", fontSize=8, leading=9.8, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName="CalB", fontSize=8, leading=9.8, textColor=INK),
    "head": ParagraphStyle("head", fontName="CalB", fontSize=7.6, leading=9.4, textColor=MUTED),
}


def P(t, st="body"):
    return Paragraph(t, S[st])


# ---- time -----------------------------------------------------------------
def et(iso):
    """Any stored stamp, shown in Eastern time (EDT before 1 Nov 2026, EST after)."""
    if not iso:
        return None
    s = iso.replace("Z", "+00:00")
    if len(s) > 5 and s[-5] in "+-" and s[-3] != ":":
        s = s[:-2] + ":" + s[-2:]
    d = datetime.fromisoformat(s)
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone(timedelta(hours=-5)))
    u = d.astimezone(timezone.utc)
    off = -4 if u < datetime(2026, 11, 1, 6, tzinfo=timezone.utc) else -5
    return u.astimezone(timezone(timedelta(hours=off))).replace(tzinfo=None)


def fmt(d, time=True):
    if d is None:
        return ""
    s = d.strftime("%a %d %b").replace(" 0", " ")
    return s + (d.strftime(" %H:%M") if time else "")


# ---- what each recording went through ----------------------------------------
SHARED = {  # downstream steps every recording shares, Eastern time
    "prelim_pool": et("2026-11-27T17:14:47-05:00"),
    "prelim_wf": et("2026-11-27T17:15:51-05:00"),
    "ten_pool": et("2026-11-27T23:31:40-05:00"),
    "ten_wf": et("2026-11-27T23:32:20-05:00"),
}
PRELIM = {"m1619", "m526", "m1609", "m576", "m1603", "m306"}


def age(dt):
    """A gap, said the way a person would: days, or hours under a day."""
    h = dt.total_seconds() / 3600
    if h < 24:
        n = max(1, round(h))
        return "%d hour%s" % (n, "" if n == 1 else "s")
    n = round(h / 24)
    return "%d day%s" % (n, "" if n == 1 else "s")


MILESTONES = [
    (datetime(2026, 11, 27, 12), "Prelim menu\n(6 mice)"),
    (datetime(2026, 11, 28, 12), "10-mice menu\n+ prelude"),
    (datetime(2026, 11, 29, 12), "Story menu,\nposter Final. v1"),
    (datetime(2026, 11, 30, 16, 11), "Poster\nFinal. v6"),
    (datetime(2026, 12, 14, 12), "Four Locks\nfound"),
]


def human(v):
    lab = set((v.get("by_label") or {}).keys())
    return (v.get("by") not in (None, "Prospector (AI)") and bool(lab & {"garbage", "spike"})
            and not str(v.get("id", "")).startswith("br-"))


def life(m):
    e = m["entry"]
    vs = e["versions"]
    j = m["junction"]
    st = j.get("stats") or {}
    lock = m["lock"][0]
    by_id = {v["id"]: v for v in vs}
    read = by_id.get(lock["from_version"])
    read_ai = read is not None and read.get("by") == "Prospector (AI)"
    commits = [v for v in vs if str(v["id"]).startswith("br-")]
    commit = commits[-1] if commits else None
    sweeps = [v for v in vs if v.get("by") == "Prospector (AI)"]
    people = [v for v in vs if human(v)]
    kept_v = people[-1] if people else None
    kept = (kept_v["by_label"].get("spike") if kept_v else None)
    junction = min((v for v in vs if v.get("tag") == "junction"), key=lambda v: v["at"], default=vs[0])
    reimports = [v for v in vs if v is not junction and not str(v["id"]).startswith("br-")
                 and v.get("by") != "Prospector (AI)" and not human(v)]
    return dict(m=m, e=e, st=st, lock=lock, read=read, read_ai=read_ai, commit=commit,
                sweeps=sweeps, people=people, kept_v=kept_v, kept=kept, junction=junction,
                reimports=reimports,
                missing=(kept - commit["n"]) if (read_ai and kept and commit) else 0)


L = [life(m) for m in DATA["mice"]]


def labels(v):
    b = v.get("by_label") or {}
    def g(*ks):
        return sum(b.get(k, 0) for k in ks)
    if v.get("by") == "Prospector (AI)":
        return "%d Spike, %d likely spike, %d likely garbage" % (
            g("spike"), g("likely_spike"), g("likely_garbage"))
    if human(v):
        s = "%d spike, %d garbage" % (g("spike"), g("garbage"))
        return s + (", %d flagged" % g("flag") if g("flag") else "")
    return ""


# ---- figures ----------------------------------------------------------------
def img(fig, width):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=220, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    from reportlab.lib.utils import ImageReader
    w, h = ImageReader(buf).getSize()
    buf.seek(0)
    return Image(buf, width=width, height=width * h / w)


def timeline():
    fig, ax = plt.subplots(figsize=(7.6, 4.6))
    rows = list(reversed(L))
    for y, x in enumerate(rows):
        m = x["m"]
        ax.axhline(y, color=RULE, lw=0.6, zorder=0)
        pts = []
        for k in ("incisor", "doppler"):
            if m[k]:
                pts.append((et(m[k]["added"]["at"]), "det"))
        pts.append((et(x["junction"]["at"]), "junction"))
        for v in x["sweeps"]:
            pts.append((et(v["at"]), "ai"))
        if x["kept_v"]:
            pts.append((et(x["kept_v"]["at"]), "people"))
        pts.append((et(x["lock"]["created"]["at"]), "lock_ai" if x["read_ai"] else "lock"))
        if x["commit"]:
            pts.append((et(x["commit"]["at"]), "commit"))
        pts.append((et(m["rc"]["created"]["at"]), "rc"))
        first = min(p[0] for p in pts)
        last = et(m["rc"]["created"]["at"])
        ax.plot([first, last], [y, y], color="#b9bec5", lw=1.4, zorder=1, solid_capstyle="round")
        sty = {"det": dict(marker="o", ms=3.5, color=GRAY),
               "junction": dict(marker="|", ms=9, mew=1.6, color=GRAY),
               "ai": dict(marker="D", ms=5, color=AMBER),
               "people": dict(marker="o", ms=6.2, color=GREEN),
               "lock": dict(marker="s", ms=6, color=BLUE),
               "lock_ai": dict(marker="X", ms=7.5, color=RED),
               "commit": dict(marker="s", ms=4, mfc="white", mec=INK, mew=0.8, color=INK),
               "rc": dict(marker="^", ms=5.5, color=INK)}
        for d, k in pts:
            ax.plot([d], [y], linestyle="none", zorder=3, **sty[k])
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(["%s %s  %s" % (x["m"]["mouse"], x["m"]["session"], x["m"]["genotype"]) for x in rows])
    for t in ax.get_yticklabels():
        if any(x["read_ai"] and t.get_text().startswith(x["m"]["mouse"] + " ") for x in rows):
            t.set_color(RED)
            t.set_fontweight("bold")
    for k, (d, lab) in enumerate(MILESTONES, start=1):
        ax.axvline(d, color="#9aa0a6", lw=0.7, ls=(0, (2, 2)), zorder=0)
        ax.text(d, len(rows) - 0.4, str(k), ha="center", va="bottom", fontsize=7.2, color=INK,
                fontweight="bold", bbox=dict(boxstyle="circle,pad=0.18", fc="white", ec="#9aa0a6", lw=0.6))
    ax.set_xlim(datetime(2026, 9, 29), datetime(2026, 12, 16))
    ax.set_ylim(-0.6, len(rows) + 0.9)
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.tick_params(axis="x", labelsize=7)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    from matplotlib.lines import Line2D
    h = [Line2D([], [], ls="none", marker="o", ms=3.5, color=GRAY, label="Incisor / Doppler banked"),
         Line2D([], [], ls="none", marker="|", ms=9, mew=1.6, color=GRAY, label="Junction pool"),
         Line2D([], [], ls="none", marker="D", ms=5, color=AMBER, label="Prospector sweep"),
         Line2D([], [], ls="none", marker="o", ms=6, color=GREEN, label="People decide in Panning"),
         Line2D([], [], ls="none", marker="s", ms=6, color=BLUE, label="Lock reads the people's version"),
         Line2D([], [], ls="none", marker="X", ms=7.5, color=RED, label="Lock reads Prospector's version"),
         Line2D([], [], ls="none", marker="s", ms=4, mfc="white", mec=INK, label="Lock committed to the bank"),
         Line2D([], [], ls="none", marker="^", ms=5.5, color=INK, label="Root Canal read")]
    ax.legend(handles=h, loc="upper center", bbox_to_anchor=(0.5, -0.09), ncol=4, frameon=False,
              fontsize=7, handletextpad=0.3, columnspacing=1.2)
    return fig


def zoom():
    """The fortnight that matters, 3 to 28 November, one row per mouse."""
    fig, ax = plt.subplots(figsize=(7.6, 2.55))
    rows = list(reversed(L))
    for y, x in enumerate(rows):
        ax.axhline(y, color=RULE, lw=0.6, zorder=0)
        if x["kept_v"]:
            a, b = et(x["kept_v"]["at"]), et(x["lock"]["created"]["at"])
            ax.annotate("", xy=(b, y), xytext=(a, y),
                        arrowprops=dict(arrowstyle="-", color=GREEN, lw=2.2, alpha=0.35))
            if (b - a) >= timedelta(days=2):
                ax.text(a + (b - a) / 2, y + 0.16, age(b - a), ha="center", va="bottom",
                        fontsize=6.4, color=GREEN)
        for v in x["sweeps"]:
            ax.plot([et(v["at"])], [y], "D", ms=5, color=AMBER, zorder=3)
        if x["kept_v"]:
            ax.plot([et(x["kept_v"]["at"])], [y], "o", ms=6.2, color=GREEN, zorder=3)
        ax.plot([et(x["lock"]["created"]["at"])], [y], "X" if x["read_ai"] else "s",
                ms=7.5 if x["read_ai"] else 6, color=RED if x["read_ai"] else BLUE, zorder=4)
        lk = et(x["lock"]["created"]["at"])
        ax.text(lk + timedelta(hours=10), y, ("read Prospector: %d of %d kept" % (x["commit"]["n"], x["kept"]))
                if x["read_ai"] else "read the people's: %d" % x["lock"]["n"],
                va="center", fontsize=6.6, color=RED if x["read_ai"] else MUTED)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(["%s %s" % (x["m"]["mouse"], x["m"]["session"]) for x in rows])
    ax.set_xlim(datetime(2026, 11, 3), datetime(2026, 12, 2))
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=3))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.tick_params(axis="x", labelsize=7)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.axvline(et("2026-11-24T18:29:27-05:00"), color=MUTED, lw=0.6, ls=(0, (2, 2)))
    ax.text(et("2026-11-24T18:29:27-05:00"), len(rows) - 0.2, "all ten Lock runs,\n24 Nov 18:29-18:34",
            ha="right", va="bottom", fontsize=6.6, color=MUTED)
    ax.set_ylim(-0.6, len(rows) + 0.6)
    return fig


def funnel(x):
    m = x["m"]
    st = x["st"]
    steps = [("Incisor", st.get("n_ds")), ("Doppler", st.get("n_ied")),
             ("Junction pool", st.get("n") or x["junction"]["n"]),
             ("Prospector Spike", (x["sweeps"][-1]["by_label"] or {}).get("spike") if x["sweeps"] else None),
             ("People kept", x["kept"]),
             ("Lock run", x["lock"]["n"]),
             ("Lock", x["commit"]["n"] if x["commit"] else None),
             ("Root Canal", m["rc"]["n"])]
    cols = [GRAY, GRAY, GRAY, AMBER, GREEN, RED if x["read_ai"] else BLUE, RED if x["read_ai"] else BLUE, INK]
    fig, ax = plt.subplots(figsize=(3.0, 2.1))
    ys = list(range(len(steps)))[::-1]
    top = max(v or 0 for _, v in steps)
    for y, (lab, v), c in zip(ys, steps, cols):
        if v is None:
            continue
        ax.barh(y, v, color=c, height=0.62, alpha=0.92 if c != GRAY else 0.55)
        ax.text(v + top * 0.02, y, "{:,}".format(v), va="center", fontsize=7, color=INK)
    ax.set_yticks(ys)
    ax.set_yticklabels([s[0] for s in steps], fontsize=7)
    ax.set_xlim(0, top * 1.22)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    return fig


# ---- per-mouse table ------------------------------------------------------------
def mouse_rows(x):
    m = x["m"]
    rows = []

    def add(stage, when, who, ver, n, what, color=None):
        rows.append((stage, when, who, ver, n, what, color))

    for k, tool in (("incisor", "Incisor"), ("doppler", "Doppler")):
        d = m[k]
        if not d:
            continue
        vs = d["versions"]
        a = d["added"]
        used = m["junction"]["ds_version" if k == "incisor" else "ied_version"]
        note = "%s candidates, detector's own list" % "{:,}".format(vs[0]["n"])
        cur = [v for v in vs if (v.get("by_label") or {}).get("spike") or (v.get("by_label") or {}).get("Dentate Spike")]
        if k == "incisor" and cur:
            note += "; curated DS set by %s, %s (%s DS)" % (cur[-1]["by"], fmt(et(cur[-1]["at"]), False),
                                                            "{:,}".format(cur[-1]["n"]))
        add(tool + " detection", fmt(et(a["at"])), "%s · %s" % (a["by"], a.get("machine") or ""),
            "v%s used" % used, vs[0]["n"], note, GRAY)
    j = x["junction"]
    st = x["st"]
    add("Junction pool", fmt(et(j["at"])), "%s · %s" % (j["by"], j.get("machine") or ""), "v%s" % j["v"],
        j["n"], "%s Incisor only, %s Doppler only, %s merged within 20 ms" % (
            st.get("incisor_only"), st.get("doppler_only"), st.get("merged")), GRAY)
    for v in x["sweeps"]:
        add("Prospector sweep", fmt(et(v["at"])), "Prospector (AI)", "v%s · %s" % (v["v"], v["id"]),
            v["n"], labels(v) + (" (candidates rebuilt first)" if v is not x["sweeps"][0] else ""), AMBER)
    for v in x["people"]:
        add("Panning (people)", fmt(et(v["at"])), "%s · %s" % (v["by"], v.get("machine") or ""),
            "v%s · %s" % (v["v"], v["id"]), v["n"], labels(v), GREEN)
    lk = x["lock"]
    r = x["read"]
    add("Lock alignment", fmt(et(lk["created"]["at"])), "%s · %s" % (lk["created"]["by"], lk["created"]["machine"]),
        lk["set_id"], lk["n"],
        ("<b>read Prospector's v%s</b> (%s), only its Spike calls" % (r["v"], r["id"])) if x["read_ai"]
        else "read the people's v%s (%s)" % (r["v"], r["id"]), RED if x["read_ai"] else BLUE)
    c = x["commit"]
    if c:
        add("Lock committed", fmt(et(c["at"])), "%s · %s" % (c["by"], c.get("machine") or ""),
            "v%s · %s" % (c["v"], c["id"]), c["n"], "the bank's newest version; what everything after reads",
            RED if x["read_ai"] else BLUE)
    rc = m["rc"]
    add("Root Canal read", fmt(et(rc["created"]["at"])), "%s · %s" % (rc["created"]["user"], rc["created"]["machine"]),
        "", rc["n"], "read on the VACC (Root Canal batch), PTEN's Optimized parameters", INK)
    mm = m["mouse"]
    if mm in PRELIM:
        add("Prelim pool + sets", fmt(SHARED["prelim_pool"]), "Shahriar Tafti · Homebarry", "39840b662391", None,
            "KCNT1 prelim pools, WT DS borders, Halo 3b70472fd070, Strict 702bfb1e0a44", MUTED)
        add("Prelim menu", "Fri 27 Nov", "", "", None, "KCNT1_DS_Prelim_112726 (6 mice; \"no result here is a finding\")", MUTED)
    add("10-mice pool + sets", fmt(SHARED["ten_pool"]), "Shahriar Tafti · Homebarry", "de9c0c173b91", None,
        "KCNT1 10 mice pools, WT DS borders, Halo dc508a37b24a, Strict 5296fb36b6d1", MUTED)
    add("10-mice menu", "Sat 28 Nov", "", "", None,
        "KCNT1_DS_10Mice_112826 and _IED_112826 (menu, prelude)" +
        ("; m531 in every count, out of every test" if mm == "m531" else ""), MUTED)
    add("Story menu", "Sun 29 Nov", "", "", None,
        "Tight story menu, round 3 (nine mice in the tests)" if mm == "m531" else "Tight story menu, round 3", MUTED)
    add("Poster", "29-30 Nov", "", "", None, "Finalizing v1 (29 Nov) to v6 (30 Nov): dentate spike stories and Figure 7 (BTs)", MUTED)
    return rows


def mouse_table(x):
    hdr = [P(h, "head") for h in ("STAGE", "WHEN (ET)", "WHO · MACHINE", "VERSION", "EVENTS", "WHAT IT HELD")]
    data = [hdr]
    styles = [("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor(INK)),
              ("VALIGN", (0, 0), (-1, -1), "TOP"),
              ("TOPPADDING", (0, 0), (-1, -1), 2.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
              ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]
    for i, (stage, when, who, ver, n, what, c) in enumerate(mouse_rows(x), start=1):
        data.append([P('<font color="%s">\u25a0</font> %s' % (c or MUTED, stage), "cellb"), P(when, "cell"),
                     P(who, "cell"), P('<font size="7" color="%s">%s</font>' % (MUTED, ver), "cell"),
                     P("{:,}".format(n) if isinstance(n, int) else "", "cell"), P(what, "cell")])
        styles.append(("LINEBELOW", (0, i), (-1, i), 0.3, colors.HexColor(RULE)))
        if c in (RED,):
            styles.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#fbeeea")))
    t = Table(data, colWidths=[1.12 * inch, 0.88 * inch, 1.28 * inch, 1.0 * inch, 0.5 * inch, 2.72 * inch],
              repeatRows=1)
    t.setStyle(TableStyle(styles))
    return t


# ---- summary table -----------------------------------------------------------
def summary_table():
    hdr = ["Mouse", "Geno", "Junction\npool", "Prospector\nSpike", "People kept\n(Panning)", "Lock read",
           "Lock", "Root Canal", "Kept spikes\nnot in Lock"]
    data = [[P(h.replace("\n", "<br/>"), "head") for h in hdr]]
    st = [("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor(INK)),
          ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("ALIGN", (2, 1), (4, -1), "RIGHT"), ("ALIGN", (6, 1), (-1, -1), "RIGHT"),
          ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    tot = 0
    for i, x in enumerate(L, start=1):
        m = x["m"]
        kv = x["kept_v"]
        who = (kv["by"].split()[0] + ", " + fmt(et(kv["at"]), False)) if kv else ""
        read = ('<font color="%s"><b>Prospector</b></font>' % RED) if x["read_ai"] else ('<font color="%s">people</font>' % BLUE)
        miss = x["missing"]
        tot += miss
        data.append([P("<b>%s %s</b>" % (m["mouse"], m["session"]), "cell"), P(m["genotype"], "cell"),
                     P("{:,}".format(x["junction"]["n"] if x["junction"]["n"] else 0), "cell"),
                     P("{:,}".format(x["sweeps"][-1]["by_label"].get("spike", 0)), "cell"),
                     P("%s <font size='6.8' color='%s'>%s</font>" % ("{:,}".format(x["kept"]), MUTED, who), "cell"),
                     P(read, "cell"), P("{:,}".format(x["commit"]["n"]), "cell"),
                     P("{:,}".format(m["rc"]["n"]), "cell"),
                     P(('<font color="%s"><b>%s</b></font>' % (RED, "{:,}".format(miss))) if miss else "0", "cell")])
        st.append(("LINEBELOW", (0, i), (-1, i), 0.3, colors.HexColor(RULE)))
        if x["read_ai"]:
            st.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#fbeeea")))
    data.append([P("<b>Total</b>", "cell"), "", "", "", "", "", "", "",
                 P('<font color="%s"><b>%s</b></font>' % (RED, "{:,}".format(tot)), "cell")])
    st.append(("LINEABOVE", (0, len(data) - 1), (-1, len(data) - 1), 0.6, colors.HexColor(INK)))
    t = Table(data, colWidths=[0.78 * inch, 0.42 * inch, 0.66 * inch, 0.7 * inch, 1.45 * inch,
                               0.82 * inch, 0.55 * inch, 0.72 * inch, 0.9 * inch])
    t.setStyle(TableStyle(st))
    return t


# ---- page furniture -------------------------------------------------------------
def on_page(c, doc):
    c.saveState()
    c.setFont("Cal", 7.5)
    c.setFillColor(colors.HexColor(MUTED))
    c.drawString(0.6 * inch, 0.45 * inch, "KCNT1 10 mice · version life, detection to poster · from the Jarvis bank, 14 Dec 2026")
    c.drawRightString(letter[0] - 0.6 * inch, 0.45 * inch, str(doc.page))
    c.restoreState()


doc = BaseDocTemplate(OUT, pagesize=letter, leftMargin=0.6 * inch, rightMargin=0.6 * inch,
                      topMargin=0.6 * inch, bottomMargin=0.7 * inch,
                      title="KCNT1 10 mice: version life", author="Barry Lab")
frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=on_page)])
W = doc.width

story = []
story.append(P("The life of each KCNT1 recording", "h1"))
story.append(P("Ten awake baseline recordings, from the first detection to the AES poster: who touched each one, "
               "when, and which version every later step read.", "sub"))
n_ai = sum(1 for x in L if x["read_ai"])
story.append(P(
    "<b>Every recording followed the same path.</b> Incisor and Doppler found candidates, and Junction pooled them. "
    "Prospector, the AI, swept all ten pools in one run on 4 November. People then decided every event in Panning. "
    "Rain ran Lock on all ten recordings as one VACC batch on 24 November, filed between 18:29 and 18:34. Accepting "
    "each run committed it to the bank as a new version, and everything after it (Root Canal, the menus, the poster) read that Lock."))
story.append(P(
    "<b>For %d of the ten, Lock read Prospector's sweep instead of the people's decisions</b>, even though "
    "the Panning version had been in the bank for 4 to 14 days. Those Locks hold only the events Prospector "
    "called Spike at its strict bar. Two of the three WT mice are among them. In total, %s spikes that people kept "
    "never reached Root Canal, the menus or the poster. The bank does not record why that version was chosen." % (
        n_ai, "{:,}".format(sum(x["missing"] for x in L)))))
story.append(Spacer(1, 4))
story.append(summary_table())
story.append(Spacer(1, 4))
story.append(P("Counts are events. \"People kept\" is the spike count in the last Panning version before the Lock. "
               "\"Lock read\" names the version the alignment started from. Rows shaded red read Prospector's version.",
               "small"))
story.append(Spacer(1, 10))
story.append(P("The two weeks that decided it", "h3"))
story.append(img(zoom(), W))
story.append(P("Green: Panning finished. The square or cross: the Lock run, blue when it read the people's version and "
               "red when it read Prospector's. The pale green bar is how long the people's version had been waiting.",
               "small"))
story.append(PageBreak())

story.append(P("All ten, start to finish", "h2"))
story.append(P("One row per recording, from the first banked detection to the Root Canal read. Mouse names in red are "
               "the four that read Prospector. The numbered lines are the steps every recording shares after that: "
               "<b>1</b> prelim menu (27 Nov), <b>2</b> 10-mice menu and prelude (28 Nov), <b>3</b> story menu and "
               "poster Finalizing v1 (29 Nov), <b>4</b> poster Finalizing v6 (30 Nov), <b>5</b> the four Locks "
               "found (14 Dec).", "body"))
story.append(img(timeline(), W))
story.append(Spacer(1, 8))
story.append(P("What came after the Root Canal reads", "h3"))
down = [
    ["Fri 27 Nov 17:03-17:08", "Root Canal reads, six recordings", "Shahriar · Homebarry (reads on the VACC)"],
    ["Fri 27 Nov 17:14-17:15", "KCNT1 prelim pools, WT DS borders (5%, 10%), Halo and Strict sets", "Shahriar · Homebarry"],
    ["Fri 27 Nov", "Prelim menu, KCNT1_DS_Prelim_112726 (2 WT, 2 Het, 2 Hom)", "a pipeline test"],
    ["Fri 27 Nov 23:25-23:29", "Root Canal reads, four more recordings (m531, m1606, m530, m1604)", "Shahriar · Homebarry"],
    ["Fri 27 Nov 23:31-23:32", "KCNT1 10 mice pools, WT DS borders, Halo dc508a37b24a, Strict 5296fb36b6d1", "Shahriar · Homebarry"],
    ["Sat 28 Nov", "10-mice menu and prelude; the IED variant; Hom IED review site", "KCNT1_DS_10Mice_112826, _IED_112826"],
    ["Sun 29 Nov", "Story menu, round 3 (Tight borders, bars fixed)", "KCNT1_DS_10Mice_IED_112826/story"],
    ["Sun 29 Nov", "Poster Finalizing v1 to v3: the three DS stories, then Figure 7 (BTs)", "_KCNT1 POSTER"],
    ["Mon 30 Nov 16:11", "Poster Finalizing v6, the current version", "committed by Rain"],
    ["Mon 14 Dec", "Prospector v2 step 6a finds the four Locks built on Prospector's calls", ""],
]
t = Table([[P(a, "cell"), P(b, "cell"), P(c, "small")] for a, b, c in down],
          colWidths=[1.45 * inch, 3.9 * inch, W - 5.35 * inch])
t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                       ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor(RULE)),
                       ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]))
story.append(t)
story.append(PageBreak())

for x in L:
    m = x["m"]
    verdict = ('<font color="%s"><b>Lock read Prospector\'s sweep</b></font>: %s of %s kept spikes reached the poster' % (
        RED, "{:,}".format(x["commit"]["n"]), "{:,}".format(x["kept"]))) if x["read_ai"] else (
        '<font color="%s"><b>Lock read the people\'s decisions</b></font>' % BLUE)
    story.append(P("%s %s <font color='%s' size='11'>%s · bank entry %s</font>" % (
        m["mouse"], m["session"], MUTED, m["genotype"], x["e"]["id"]), "h2"))
    top = Table([[img(funnel(x), 2.9 * inch),
                  [P(verdict, "body"),
                   P("Recorded %s. Pooled entry made %s by %s." % (
                       x["e"]["name"].split()[3] if len(x["e"]["name"].split()) > 3 else "",
                       fmt(et(x["e"]["added"]["at"]), False), x["e"]["added"]["by"]), "body"),
                   P(("The people's version (%s, %s) had been in the bank %s when Lock ran." % (
                       x["kept_v"]["by"], fmt(et(x["kept_v"]["at"])),
                       age(et(x["lock"]["created"]["at"]) - et(x["kept_v"]["at"]))))
                     if x["kept_v"] else "", "body"),
                   P((("One more version in the bank is the same pool imported again on another machine; "
                       "it changes nothing and is left out below.") if len(x["reimports"]) == 1 else
                      ("%d more versions in the bank are the same pool imported again on other machines; "
                       "they change nothing and are left out below." % len(x["reimports"])))
                     if x["reimports"] else "", "small")]]],
                colWidths=[3.0 * inch, W - 3.0 * inch])
    top.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story.append(top)
    story.append(Spacer(1, 4))
    story.append(mouse_table(x))
    story.append(PageBreak())

story.append(P("Where this comes from", "h2"))
for t_ in [
    "<b>Bank history.</b> Each recording's pooled entry, its Incisor and Doppler entries, and every version of each, "
    "merged across every machine's shard in GUI_logs/event_bank and de-duplicated by version id.",
    "<b>Lock runs.</b> Lock is Braces' aligner set up for pooled sets, so its runs are filed with Braces' (GUI_logs/braces, "
    "ids beginning br). All ten are kind 'pooled', which only Lock opens, and came from one VACC array job (6700734, Rain's "
    "netid ryounger; its eleventh task was m310 s2, later left out). Each records the bank version it started "
    "from (from_version), who ran it and on which machine. All ten were run by Rain on Rainberry (DESKTOP-AH45FAE).",
    "<b>Lock.</b> The bank version whose id begins br-, committed when the run was accepted. Its note says which version it read. "
    "The Lock can hold a few events fewer than the run (m306 538 to 534, m1604 900 to 897, m1606 189 to 145).",
    "<b>Root Canal.</b> GUI_logs/rootcanal/results for each read, and the pool and workflow artifacts in GUI_logs/artifacts. "
    "The read's event count is the Lock's count in all ten recordings.",
    "<b>Menus and poster.</b> The folder READMEs under Lab Figures (KCNT1_DS_Prelim_112726, KCNT1_DS_10Mice_112826, "
    "KCNT1_DS_10Mice_IED_112826/story, _KCNT1 POSTER) and git history for the poster commit.",
    "<b>Times</b> are shown in Eastern time. Some versions were stamped on a laptop set to Central time (-06:00); "
    "they are converted, so 19:23 there is 20:23 here.",
    "<b>Version numbers</b> can repeat (two v0s, two v1s) where a pool was imported again from The Confluence on "
    "another machine. Ids are unique; numbers are per machine.",
    "<b>What is not recorded:</b> why Lock started from Prospector's version for four recordings. The people's "
    "version was in the bank in each case, and the same batch read the people's version for the other six.",
]:
    story.append(P(t_, "body"))

doc.build(story)
print("wrote", OUT)
