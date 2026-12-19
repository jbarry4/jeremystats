"""IED FORMS 3 (12-17). The report: what the IEDs of the story menu look like, and whether there is more than one
kind.

  python ie3_pages.py            -> Menus, etc/IED_Forms_121726/pages/*.pdf + .png
  miniconda python ie3_pages.py merge

Pages: 1 what was asked and what came out, 2 the forms side by side (CSD and voltage rasters), 3 the two-sink
question, 4 CA1 and timing, 5 how it was made and what it cannot say.
"""
import json
import os
import sys

OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\IED_Forms_121726"
NAME = "IED_Forms_121726.pdf"
ORDER = ["01_what", "02_forms", "03_two_sinks", "04_ca1", "05_how"]
if len(sys.argv) > 1 and sys.argv[1] == "merge":
    import fitz
    doc = fitz.open()
    for p in ORDER:
        doc.insert_pdf(fitz.open(os.path.join(OUT, "pages", p + ".pdf")))
    doc.save(os.path.join(OUT, NAME))
    print("merged", len(ORDER), "pages")
    sys.exit(0)

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats as st  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F  # noqa: E402

DATA = os.path.join(os.path.dirname(HERE), "data")
PAGES = os.path.join(OUT, "pages")
os.makedirs(PAGES, exist_ok=True)
Z = np.load(os.path.join(DATA, "ie2_forms.npz"))
E = pd.read_pickle(os.path.join(DATA, "ie2_events.pkl"))
J = json.load(open(os.path.join(DATA, "ie2_forms.json")))
GRID, TMS = Z["grid"], Z["t_ms"]
K = J["k"]
IED_PLUS = ["m13", "m28", "m5", "m34", "m3"]
F.FOOTER = ("Interictal discharges of the DS story menu \u00b7 %d IEDs, %d recordings \u00b7 exploratory \u00b7 2026-12-17"
            % (int((E.kind == "IED").sum()), E[E.kind == "IED"].lab.nunique()))
TX, TW = 5.95, 2.05
REG = [(1, "CA1 pyr"), (2, "CA1 rad"), (3, "CA1 l-m"), (4, "OML"), (5, "MML"), (6, "GCL"), (7, "Hilus"),
       (8, "GCL"), (9, "MML"), (10, "OML")]
FORM_COL = ["#1f6f8b", "#b5651d", "#2a8c82", "#7a4fa3", "#a8326e", "#5a6273"]
ANA = (GRID >= 1.0) & (GRID <= 9.6)
# the named forms are about WHERE the sinks are, which is the question: a form is DS-placed when each blade's sink
# sits where that same mouse's dentate spikes put theirs, whatever the waveform looks like.
NAMED = [("DS-placed", "#2a8c82"), ("DS-placed + CA1", "#7a4fa3"), ("both blades, displaced", "#b5651d"),
         ("one blade only", "#1f6f8b")]
NAMED = [(n, c) for n, c in NAMED if ((E.kind == "IED") & (E.named == n)).sum() >= 3]
NCOL = dict(NAMED)


def named_sel(name, kind="IED"):
    return ((E.named == name) & (E.kind == kind)).to_numpy() if kind else (E.named == name).to_numpy()


def text_column(fig, y0, blocks):
    y = y0
    for h, t in blocks:
        F.put(fig, TX, y, h, TW, size=8.2, weight="bold")
        y += 0.2
        y += F.put(fig, TX, y, t, TW, size=6.9, color="#333333", line=1.32) + 0.2
    return y


def save(fig, name):
    F.finish(fig)
    fig.savefig(os.path.join(PAGES, name + ".png"), dpi=300)
    fig.savefig(os.path.join(PAGES, name + ".pdf"), dpi=600)
    plt.close(fig)
    print(name, flush=True)


def depth_axis(ax, labels=True):
    ax.set_ylim(9.8, 0.8)
    for p, _ in REG:
        ax.axhline(p, color="#dfe2e8", lw=0.4, zorder=0)
    ax.axhline(7, color="#b9bfca", lw=0.6, zorder=0)
    if labels:
        ax.set_yticks([p for p, _ in REG])
        ax.set_yticklabels([n for _, n in REG], fontsize=5.4)
    else:
        ax.set_yticks([p for p, _ in REG])
        ax.set_yticklabels([])


def raster(ax, M, vmax=None, cmap="RdBu_r", labels=True):
    """depth x time, sinks blue."""
    vmax = vmax or np.nanpercentile(np.abs(M), 99)
    im = ax.imshow(M, aspect="auto", origin="upper", cmap=cmap, vmin=-vmax, vmax=vmax,
                   extent=[TMS[0], TMS[-1], GRID[-1], GRID[0]], interpolation="bilinear")
    depth_axis(ax, labels)
    ax.axvline(0, color="#333333", lw=0.5, ls=(0, (2, 1.5)))
    ax.set_xlim(-60, 60)
    ax.set_xlabel("time from the event (ms)")
    return im


def mean_raster(sel, what="raster"):
    R = Z[what][sel]
    return np.nanmean(R, axis=0)


def prof_of(sel):
    return np.nanmean(Z["prof"][sel], axis=0)


def form_sel(c):
    return (E.form == c).to_numpy()


def kind_sel(k):
    return (E.kind == k).to_numpy()


def pstr(p):
    return F.pstr(p)


def perm_p(a, b, n=20000, seed=0):
    a, b = np.asarray(a, float), np.asarray(b, float)
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if a.size < 3 or b.size < 3:
        return np.nan
    d0 = abs(a.mean() - b.mean())
    x = np.r_[a, b]
    rng = np.random.default_rng(seed)
    hits = 0
    for _ in range(n):
        rng.shuffle(x)
        hits += abs(x[:a.size].mean() - x[a.size:].mean()) >= d0 - 1e-12
    return (hits + 1) / (n + 1)


def page_what():
    fig, y = F.page("Is there more than one kind of IED?", "Every IED the story menu classed, on one depth axis",
                    "01_what")
    ied = kind_sel("IED")
    S = Z["scores"]
    a = F.axes_in(fig, 0.8, y + 0.2, 2.5, 2.5)
    for k, col, s in (("DS", "#c9ced6", 5), ("BT", "#a7b0bd", 6)):
        m = kind_sel(k) & np.isfinite(S[:, 0])
        a.scatter(S[m, 0], S[m, 1], s=s, color=col, lw=0, alpha=0.75, zorder=2)
    for c in range(K):
        m = form_sel(c)
        a.scatter(S[m, 0], S[m, 1], s=16, color=FORM_COL[c], lw=0.3, edgecolor="white", zorder=4,
                  label="form %d (%d)" % (c + 1, m.sum()))
    a.set_xlabel("PC1 (%.0f%% of the IEDs' variance)" % (100 * J["evr"][0]))
    a.set_ylabel("PC2 (%.0f%%)" % (100 * J["evr"][1]))
    a.legend(fontsize=5.6, loc="best")
    F.letter(fig, 0.5, y + 0.1, "a", "the IEDs in their own shape space; DSs and borderline transients projected in")

    b = F.axes_in(fig, 3.7, y + 0.2, 1.5, 2.5)
    for j in range(min(3, Z["comps"].shape[0])):
        v = np.full(GRID.size, np.nan)
        v[ANA] = Z["comps"][j]
        b.plot(v / np.nanmax(np.abs(v)) + j * 2.2, GRID, color=["#1d2433", "#7a4fa3", "#2a8c82"][j], lw=0.9)
        b.text(j * 2.2, 0.72, "PC%d\n%.0f%%" % (j + 1, 100 * J["evr"][j]), fontsize=5.4, ha="center",
               color=["#1d2433", "#7a4fa3", "#2a8c82"][j])
    depth_axis(b)
    b.set_xticks([])
    b.set_xlim(-1.4, 2 * 2.2 + 1.4)
    F.letter(fig, 3.4, y + 0.1, "b", "what each component is")

    c = F.axes_in(fig, 0.8, y + 3.4, 1.9, 2.3)
    for k, col, lw in (("DS", "#8c8c8c", 1.0), ("BT", "#b9a3c9", 0.9)):
        c.plot(prof_of(kind_sel(k)), GRID, color=col, lw=lw, label="%s (%d)" % (k, kind_sel(k).sum()))
    c.plot(prof_of(ied), GRID, color="#a8326e", lw=1.3, label="IED (%d)" % ied.sum())
    c.axvline(0, color="#b9bfca", lw=0.5)
    depth_axis(c)
    c.set_xlabel("CSD at the peak")
    c.legend(fontsize=5.6, loc="lower right")
    F.letter(fig, 0.5, y + 3.3, "c", "the average event of each class")

    # every IED on its own, sorted by form: the honest look at whether the groups are really there
    idx = np.flatnonzero(ied)
    idx = idx[np.lexsort((E.lab.to_numpy()[idx], E.form.to_numpy()[idx]))]
    d = F.axes_in(fig, 3.35, y + 3.75, 1.95, 1.9)
    M = Z["prof"][idx].T
    v = np.nanpercentile(np.abs(M), 99)
    d.imshow(M, aspect="auto", origin="upper", cmap="RdBu_r", vmin=-v, vmax=v,
             extent=[0, len(idx), GRID[-1], GRID[0]], interpolation="nearest")
    depth_axis(d)
    d.set_xlabel("every IED, sorted by form then mouse")
    strip = F.axes_in(fig, 3.35, y + 3.55, 1.95, 0.14)
    for k, i in enumerate(idx):
        strip.add_patch(plt.Rectangle((k, 0), 1, 1, color=FORM_COL[int(E.form.iloc[i])], lw=0))
    strip.set_xlim(0, len(idx))
    strip.set_ylim(0, 1)
    strip.axis("off")
    for c_ in range(K):
        q = np.flatnonzero(E.form.to_numpy()[idx] == c_)
        if q.size:
            strip.text(q.mean(), 1.5, "form %d" % (c_ + 1), fontsize=5.2, ha="center", color=FORM_COL[c_])
    F.letter(fig, 3.05, y + 3.3, "d", "every IED's own profile")

    sh = {c: J["forms"][str(c)] if str(c) in J["forms"] else J["forms"][c] for c in range(K)}
    lines = []
    for c in range(K):
        q = sh[c]
        lines.append("Form %d (%d events, %s): two blades in %.0f%%, CA1 in %.0f%%, likeness to that mouse's own DS "
                     "%.2f." % (c + 1, q["n"], ", ".join("%s %d" % (k, v) for k, v in q["mice"].items()),
                                100 * q["both_blades"], 100 * q["ca1_involved"], q["ds2_cos"]))
    text_column(fig, y + 0.1, [
        ("What was asked",
         "Whether the IEDs come in kinds: one with the dentate spike's own synaptic pattern - a sink in each blade's "
         "molecular layer - and others, perhaps with CA1 drawn in, perhaps something nobody has named."),
        ("How it was done",
         "Every IED the story menu classed (Root Canal Halo run, the pspike classes) read back out of the recordings "
         "through the same pipeline as the dentate spikes, then placed on a depth axis that means the same thing in "
         "every mouse: StrataScope's layers, from CA1 pyramidale down to the lower blade's outer molecular layer. "
         "Each event's current source density at its own peak is divided by its own largest value, so the question "
         "is where the sinks sit, not how big the event is. PCA on the IEDs alone; k-means over the components that "
         "hold 90%% of the variance, with k = %d chosen by silhouette." % K),
        ("What came out", "\n".join(lines)),
    ])
    save(fig, "01_what")


def page_forms():
    fig, y = F.page("The forms, side by side", "Grouped by where their sinks are, not by how big they are",
                    "02_forms")
    cols = [(n, named_sel(n), c) for n, c in NAMED]
    cols += [("Dentate spikes", kind_sel("DS"), "#8c8c8c"), ("Borderline", kind_sel("BT"), "#b9a3c9")]
    n = len(cols)
    w = 5.0 / n
    vmax = max(np.nanpercentile(np.abs(mean_raster(s)), 99.5) for _, s, _ in cols)
    vmaxv = max(np.nanpercentile(np.abs(mean_raster(s, "volt")), 99.5) for _, s, _ in cols)
    for k, (name, sel, col) in enumerate(cols):
        x = 0.8 + k * w
        a = F.axes_in(fig, x, y + 0.35, w - 0.22, 2.1)
        raster(a, mean_raster(sel), vmax, labels=(k == 0))
        a.set_title("%s\n%d events" % (name, sel.sum()), fontsize=6, color=col, pad=3)
        a.set_xlabel("")
        b = F.axes_in(fig, x, y + 2.75, w - 0.22, 2.1)
        raster(b, mean_raster(sel, "volt"), vmaxv, cmap="PuOr_r", labels=(k == 0))
        b.set_xlabel("time from the event (ms)" if k == n // 2 else "")
        c = F.axes_in(fig, x, y + 5.25, w - 0.22, 1.9)
        c.plot(prof_of(kind_sel("DS")), GRID, color="#c9ced6", lw=0.8)
        c.plot(prof_of(sel), GRID, color=col, lw=1.3)
        c.axvline(0, color="#b9bfca", lw=0.5)
        depth_axis(c, labels=(k == 0))
        c.set_xlim(-1.05, 0.75)
        c.set_xlabel("CSD at the peak" if k == n // 2 else "")
    F.letter(fig, 0.5, y + 0.2, "a", "current source density (blue, sink; red, source)")
    F.letter(fig, 0.5, y + 2.6, "b", "voltage")
    F.letter(fig, 0.5, y + 5.1, "c", "the peak profile against the average DS (gray)")
    rows = []
    for name, _ in NAMED:
        q = E[named_sel(name)]
        rows.append("%s: %d events, %s. Amplitude %.0f uV, fast power %.1f dB, half-width %.1f ms." % (
            name, len(q), ", ".join("%s %d" % (k, v) for k, v in q.lab.value_counts().items()),
            q.amp.median(), q.hf.median(), q.hw.median()))
    text_column(fig, y + 0.1, [
        ("How to read it",
         "Each column is the average of one kind of event, on the shared depth axis. Top, current source density: "
         "blue is a sink (current into the cells, where a synapse is pulling), red a source. Middle, the voltage "
         "the electrode actually recorded. Bottom, the current at the event's own peak, with the average dentate "
         "spike behind it in gray.\n\nEvery event is scaled to its own largest current before averaging, so a form "
         "is not just the loudest events."),
        ("The numbers", "\n".join(rows)),
    ])
    save(fig, "02_forms")


def page_two_sinks():
    fig, y = F.page("The two-sink question", "Does a kind of IED carry the dentate spike's own synaptic pattern?",
                    "03_two_sinks")
    a = F.axes_in(fig, 0.9, y + 0.3, 2.4, 2.4)
    tol = J.get("tol", 0.6)
    a.add_patch(plt.Rectangle((-tol, -tol), 2 * tol, 2 * tol, fc="#f1f6f4", ec="#9ec9bd", lw=0.6, zorder=0))
    m = kind_sel("DS")
    a.scatter(E.d_up[m], E.d_lo[m], s=5, color="#c9ced6", lw=0, zorder=2, label="DS (%d)" % m.sum())
    for name, col in NAMED:
        s = named_sel(name)
        a.scatter(E.d_up[s], E.d_lo[s], s=17, color=col, lw=0.3, edgecolor="white", zorder=4, label=name)
    a.axvline(0, color=F.FAINT, lw=0.5)
    a.axhline(0, color=F.FAINT, lw=0.5)
    a.set_xlabel("upper blade: this event's sink minus that mouse's DS sink (layers)")
    a.set_ylabel("lower blade (layers)")
    a.set_xlim(-2.2, 2.2)
    a.set_ylim(-2.2, 2.2)
    a.legend(fontsize=5.0, loc="lower left", labelspacing=0.25, handletextpad=0.3)
    F.letter(fig, 0.5, y + 0.2, "a", "sink places against that mouse's own DSs")

    b = F.axes_in(fig, 3.8, y + 0.3, 1.5, 2.4)
    groups = [(n, named_sel(n), c) for n, c in NAMED]
    groups += [("DS", kind_sel("DS"), "#8c8c8c"), ("BT", kind_sel("BT"), "#b9a3c9")]
    for k, (name, sel, col) in enumerate(groups):
        v = E.ds_placed[sel].to_numpy(bool)
        p = v.mean()
        lo, hi = st.beta.ppf([0.025, 0.975], v.sum() + 0.5, (~v).sum() + 0.5)
        b.bar(k, 100 * p, 0.6, color=col, lw=0)
        b.plot([k, k], [100 * lo, 100 * hi], color="#333333", lw=0.8)
    b.set_xticks(range(len(groups)))
    b.set_xticklabels([g[0] for g in groups], fontsize=5.4, rotation=35, ha="right")
    b.tick_params(axis="x", length=0)
    b.set_ylabel("events whose sinks sit in the DS's places (%)")
    F.letter(fig, 3.5, y + 0.2, "b", "how often, with 95% intervals")

    c = F.axes_in(fig, 0.9, y + 3.4, 2.4, 2.0)
    mice = [l for l in IED_PLUS if ((E.kind == "IED") & (E.lab == l)).any()]
    bot = np.zeros(len(mice))
    for name, col in NAMED:
        v = np.array([((E.lab == l) & (E.named == name) & (E.kind == "IED")).sum() for l in mice], float)
        tot = np.array([((E.lab == l) & (E.kind == "IED")).sum() for l in mice], float)
        c.bar(range(len(mice)), 100 * v / np.maximum(tot, 1), 0.62, bottom=bot, color=col, lw=0, label=name)
        bot += 100 * v / np.maximum(tot, 1)
    c.set_xticks(range(len(mice)))
    c.set_xticklabels(["%s\n(%d)" % (l, ((E.lab == l) & (E.kind == "IED")).sum()) for l in mice], fontsize=5.6)
    c.tick_params(axis="x", length=0)
    c.set_ylabel("share of that mouse's IEDs (%)")
    c.legend(fontsize=5.2, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.12), frameon=False)
    F.letter(fig, 0.5, y + 3.3, "c", "do the forms belong to particular mice?")

    ied = E[E.kind == "IED"]
    tab = pd.crosstab(ied.lab, ied.named)
    pchi = st.chi2_contingency(tab.to_numpy())[1] if min(tab.shape) > 1 else np.nan

    d = F.axes_in(fig, 3.8, y + 3.4, 1.5, 2.0)
    for k, (nm, col, want) in enumerate((("DS", "#8c8c8c", "DS"), ("BT", "#b9a3c9", "BT"),
                                         ("IED", "#a8326e", "IED"))):
        for j, which in enumerate(("up_at", "lo_at")):
            v = E[which][kind_sel(want)].to_numpy(float)
            v = v[np.isfinite(v)]
            x = k + (j - 0.5) * 0.42
            d.scatter(x + (np.random.RandomState(3).rand(v.size) - 0.5) * 0.22, v, s=4, color=col, lw=0, alpha=0.6)
            d.plot([x - 0.17, x + 0.17], [np.median(v)] * 2, color="#333333", lw=1.0, solid_capstyle="butt")
    for p, _ in REG:
        d.axhline(p, color="#dfe2e8", lw=0.4, zorder=0)
    d.set_ylim(9.8, 3.4)
    d.set_yticks([4, 5, 6, 7, 8, 9])
    d.set_yticklabels(["OML", "MML", "GCL", "Hil", "GCL", "MML"], fontsize=5.4)
    d.set_xticks(range(3))
    d.set_xticklabels(["DS", "BT", "IED"], fontsize=5.6)
    d.tick_params(axis="x", length=0)
    d.set_ylabel("where the sink sits (upper left, lower right)")
    F.letter(fig, 3.5, y + 3.3, "d", "the places themselves")

    p_up = perm_p(E.up_at[kind_sel("IED")], E.up_at[kind_sel("DS")])
    p_lo = perm_p(E.lo_at[kind_sel("IED")], E.lo_at[kind_sel("DS")])
    text_column(fig, y + 0.1, [
        ("The question, as the lab put it",
         "Not how much sink, but where. A dentate spike is two sinks at once, one in each blade's molecular layer, "
         "because the entorhinal input lands on both blades' dendrites together. If an IED's sinks sit in those same "
         "places, it came from the same input, whatever the rest of the waveform does."),
        ("How 'the same place' is set",
         "Each blade's sink is compared with where that same mouse's own dentate spikes put theirs, in layer units "
         "(1.0 = one named layer). An event is DS-placed when both blades' sinks fall within three times the spread "
         "of that mouse's own DSs, and inside %.1f of a layer either way. Panel a: the green box." % tol),
        ("The answer",
         "%.0f%% of the IEDs are DS-placed (%d of %d). A sink in each blade at all: %.0f%%. Only %d IEDs have "
         "sinks in a blade where that mouse's DSs do not put them, and %d have one blade only.\n\nThe places "
         "themselves (panel d): the IEDs' upper sink sits at %.2f against the DSs' %.2f (%s), the lower at %.2f "
         "against %.2f (%s)." % (
             100 * ied.ds_placed.mean(), int(ied.ds_placed.sum()), len(ied), 100 * ied.both_blades.mean(),
             int((ied.named == "both blades, displaced").sum()), int((ied.named == "one blade only").sum()),
             ied.up_at.median(), E[E.kind == "DS"].up_at.median(), pstr(p_up),
             ied.lo_at.median(), E[E.kind == "DS"].lo_at.median(), pstr(p_lo))),
        ("Is a form just one mouse?",
         "Panel c. Across the mice the forms are spread %s (chi-square %s). A form that lives in one mouse is a "
         "fact about that mouse, not about IEDs." % (
             "unevenly" if np.isfinite(pchi) and pchi < 0.05 else "about as evenly as the counts allow",
             pstr(pchi))),
    ])
    save(fig, "03_two_sinks")


def page_ca1():
    fig, y = F.page("CA1, and what comes first", "Is the hippocampus proper drawn into the discharge?", "04_ca1")
    groups = [(n, named_sel(n), c) for n, c in NAMED]
    groups += [("DS", kind_sel("DS"), "#8c8c8c"), ("BT", kind_sel("BT"), "#b9a3c9")]
    a = F.axes_in(fig, 0.9, y + 0.3, 2.3, 2.2)
    for k, (name, sel, col) in enumerate(groups):
        v = E.ca1_sink[sel].to_numpy(float)
        v = v[np.isfinite(v)]
        xs = k + (np.random.RandomState(5).rand(v.size) - 0.5) * 0.3
        a.scatter(xs, v, s=5, color=col, lw=0, alpha=0.8)
        if v.size:
            a.plot([k - 0.28, k + 0.28], [np.median(v)] * 2, color="#333333", lw=1.0, solid_capstyle="butt")
    a.axhline(J["both_frac"], color=F.FAINT, lw=0.5, ls=(0, (3, 2)))
    a.set_xticks(range(len(groups)))
    a.set_xticklabels([g[0] for g in groups], fontsize=5.4, rotation=35, ha="right")
    a.tick_params(axis="x", length=0)
    a.set_ylabel("CA1 sink (share of the event's largest)")
    F.letter(fig, 0.5, y + 0.2, "a", "how much current CA1 takes")

    b = F.axes_in(fig, 3.7, y + 0.3, 1.6, 2.2)
    dt = (E.t_ca1 - E[["t_up", "t_lo"]].min(axis=1))
    for k, (name, sel, col) in enumerate(groups[:len(NAMED)]):
        v = dt[sel].to_numpy(float)
        v = v[np.isfinite(v)]
        if v.size:
            b.scatter(k + (np.random.RandomState(7).rand(v.size) - 0.5) * 0.3, v, s=6, color=col, lw=0, alpha=0.85)
            b.plot([k - 0.28, k + 0.28], [np.median(v)] * 2, color="#333333", lw=1.0, solid_capstyle="butt")
    b.axhline(0, color="#333333", lw=0.5)
    b.set_xticks(range(len(NAMED)))
    b.set_xticklabels([g[0] for g in groups[:len(NAMED)]], fontsize=5.4, rotation=35, ha="right")
    b.tick_params(axis="x", length=0)
    b.set_ylabel("CA1 sink minus dentate sink (ms)")
    F.letter(fig, 3.4, y + 0.2, "b", "which sinks first (below zero, CA1 leads)")

    ca1 = (E.ca1_involved & (E.kind == "IED")).to_numpy()
    den = ((~E.ca1_involved) & (E.kind == "IED")).to_numpy()
    for k, (name, sel) in enumerate((("with CA1", ca1), ("dentate only", den))):
        ax = F.axes_in(fig, 0.9 + k * 2.6, y + 3.4, 2.2, 2.3)
        if sel.sum():
            raster(ax, mean_raster(sel), labels=(k == 0))
            ax.set_title("%s (%d IEDs)" % (name, sel.sum()), fontsize=6, pad=3)
    F.letter(fig, 0.5, y + 3.3, "c", "the two averaged apart")
    text_column(fig, y + 0.1, [
        ("What CA1 involvement means here",
         "A sink in CA1's radiatum or lacunosum-moleculare at least %.0f%% as deep as the event's own largest "
         "current. The probe passes through CA1 on its way to the dentate, so a discharge that pulls on CA1's "
         "dendrites shows there too." % (100 * J["both_frac"])),
        ("What the events show",
         "CA1 takes part in %.0f%% of the IEDs, against %.0f%% of ordinary dentate spikes. The gap between the CA1 "
         "sink and the earliest dentate sink has a median of %.1f ms across the IEDs, and %.0f%% of them have CA1 "
         "leading by at least %.0f ms." % (
             100 * E[E.kind == "IED"].ca1_involved.mean(), 100 * E[E.kind == "DS"].ca1_involved.mean(),
             float(np.nanmedian(dt[E.kind == "IED"])), 100 * E[E.kind == "IED"].ca1_leads.mean(), J["lead_ms"])),
        ("A caution",
         "Timing is read from each region's own current trough, on events that were already aligned on the "
         "dentate-band peak. A lead of a millisecond or two is near the limit of what that alignment can carry; "
         "the clear cases are the ones several milliseconds apart."),
    ])
    save(fig, "04_ca1")


def page_how():
    fig, y = F.page("How it was made", "And what it cannot say", "05_how")
    n_ied = int((E.kind == "IED").sum())
    n_core = int(((E.kind == "IED") & E.lab.isin(IED_PLUS)).sum())
    blocks = [
        ("The events",
         "Every event the DS story menu classed as an IED in the Root Canal Halo run (6fa7fef7b7a3 v5): the pspike "
         "and halo-pspike classes, %d events in %d recordings. The five IED+ mice carry %d of them; the strays "
         "(m1, m26, m6) are read as well and kept apart, because one event in a control mouse is more likely a "
         "misclass than a finding." % (n_ied, E[E.kind == "IED"].lab.nunique(), n_core)),
        ("Reading them back",
         "Jarvis's own X-ray reader, with the settings the story menu used for every class: 2 kHz, plus and minus "
         "100 ms, every contact, a 5-100 Hz band and a notched broadband copy, each window centred on the event's "
         "dentate-band current peak within 20 ms of the stamp. Bad contacts are filled from their neighbours before "
         "the current source density is taken (second difference across contacts, 20 um apart)."),
        ("The depth axis",
         "StrataScope's layer labels place every contact of every recording on one axis: CA1 pyramidale 1, radiatum "
         "2, lacunosum-moleculare 3, then the upper blade's outer molecular 4, middle molecular 5 and granule layer "
         "6, the hilus 7, and the lower blade's granule 8, middle molecular 9 and outer molecular 10. Inside each "
         "label's run of contacts the positions spread evenly, so mice with different numbers of contacts per layer "
         "line up. Shapes are compared between 1.0 and 9.6, the stretch every recording labels."),
        ("Finding the forms",
         "Each event's current at its own peak, divided by its own largest value, so the question is where the "
         "sinks sit and not how big the event is. PCA on the IEDs alone - the DSs and borderline transients are "
         "projected in afterwards and take no part in shaping the space - then k-means over the components holding "
         "90%% of the variance, with k = %d chosen by the best mean silhouette over k = 2 to 6 (silhouette %.2f). "
         "Forms are numbered by how DS-like they are." % (K, J["silhouette"])),
        ("What this cannot say",
         "There are %d IEDs from five mice and two mice carry most of them, so a form may be one mouse's habit "
         "rather than a kind of discharge; panel c of page 3 is the honest check. Nothing here is a within-animal "
         "replication - one baseline session per mouse - and the clusters describe this set rather than classify "
         "new events: k-means returns k groups whether or not the data have them, which is why the silhouette and "
         "the mouse composition are reported next to them." % n_ied),
        ("The files",
         "ie0_events.py pulls the run and the layers out of Jarvis; ie1_reads.py reads the windows (they live in "
         "LOCALAPPDATA/Jarvis/ied_forms, never in git); ie2_forms.py builds the axis, the measures, the PCA and the "
         "clusters; ie3_pages.py draws these pages. Every event with its measures and its form is in "
         "tables/ied_events.csv."),
    ]
    yy = y + 0.1
    for k, (h, t) in enumerate(blocks):
        x = 0.78 if k < 3 else 4.1
        if k == 3:
            yy = y + 0.1
        F.put(fig, x, yy, h, 2.9, size=8.6, weight="bold")
        yy += 0.22
        yy += F.put(fig, x, yy, t, 2.9, size=7.0, color="#333333", line=1.35) + 0.3
    save(fig, "05_how")


if __name__ == "__main__":
    want = sys.argv[1:] or ORDER
    if "01_what" in want:
        page_what()
    if "02_forms" in want:
        page_forms()
    if "03_two_sinks" in want:
        page_two_sinks()
    if "04_ca1" in want:
        page_ca1()
    if "05_how" in want:
        page_how()
    if not sys.argv[1:]:
        import shutil
        os.makedirs(os.path.join(OUT, "code"), exist_ok=True)
        os.makedirs(os.path.join(OUT, "tables"), exist_ok=True)
        for f_ in ("ie0_events.py", "ie1_reads.py", "ie2_forms.py", "ie3_pages.py"):
            shutil.copy2(os.path.join(HERE, f_), os.path.join(OUT, "code"))
        E.to_csv(os.path.join(OUT, "tables", "ied_events.csv"), index=False)
        shutil.copy2(os.path.join(DATA, "ie2_forms.json"), os.path.join(OUT, "tables"))
        print("code and tables copied to", OUT)
