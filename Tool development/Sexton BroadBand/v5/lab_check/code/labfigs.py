"""Lab check pictures and verdicts (2026-12-24): one picture per recording for the v5 lab-check decks. Reading only.

The user asked (2026-12-24) for decks that show, for the PTEN mice of the ICA menus, the PTEN mice not yet processed
and the KCNT1 H3 grid, the final DS profile and where Sexton v5 places the probe, compared with v3, to make sure each
recording is a hit. Nothing here trains, tunes or feeds back into v5 development.

Each picture, left to right, contacts down the probe (contact 1 at the top):
  1. the DS CSD (blue = sink): for the ICA-menu mice, the step-3 DS2 mean of the ICA menus; for the rest, the mean of
     every clean DS of the Miss check v2 DS reading (the DS review of 12-18, or the same steps run on 12-24);
  2. the DS profile at the peak (ICA-menu mice: DS1 and DS2 of step 3; the rest: all DSs, and DS2 when split);
  3. Sexton v5 (the standard reading: 144 windows spread over the recording, 50 pns fold models);
  4. Sexton v3 (the Lab-S-4fold Localizer, the member that never saw the mouse);
  5. the lab's Sextant placement when it is of the same session (shown for comparison, never a label;
     constitution 2.4).
The v5 reading on the 48 windows of highest theta (lab5.py --state theta, a diagnostic of brain state) is kept in
summary.json for the deck's "where v5 fails" slide, not drawn.
Dashed lines carry the DS sinks (navy) and source (dark red) across the columns.

    python labfigs.py [keys]
Writes <BASE>/figs/<key>.png and <BASE>/summary.json.

Second reading (2026-12-24, /loop tick 7): environment settings pick another v5 reading and keep the first one's
pictures and summary untouched. LAB_V5 = the folder of the v5 reading (default v5, the first reading with pns),
LAB_TAG = a suffix for the pictures folder and the summary (figs<TAG>, summary<TAG>.json), LAB_V5_TITLE = the v5
column's title. When LAB_V5 is not v5, each recording also keeps the first reading's placement (v5first) and how much
the two readings agree (v5_vs_v5first), for the deck's before-and-after slides.
    LAB_V5=v5pspa LAB_TAG=_v2 LAB_V5_TITLE="Sexton v5\n(span-trained)" python labfigs.py
"""
import os
import json
from pathlib import Path
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parents[1]
BASE = Path(r"E:\Sexton Data\v5\lab_check")
SEXTANT = Path(__file__).resolve().parents[5] / "_Jarvis" / "app" / "web" / "seahorse" / "sextant"
V5DIR = os.environ.get("LAB_V5", "v5")
TAG = os.environ.get("LAB_TAG", "")
V5TITLE = os.environ.get("LAB_V5_TITLE", "Sexton v5").replace("\\n", "\n")
FIGS = BASE / ("figs" + TAG)
SUMMARY = BASE / ("summary" + TAG + ".json")

COL = {"ca1so": "#c7d7ea", "ca1sp": "#2f5d8a", "ca1sr": "#9fc0de", "ca1slm": "#6f9cc6", "ml_up": "#f2c58a",
       "gcl": "#b5442f", "hil": "#e98c62", "ml_lo": "#f2c58a", "ca3": "#8a6bb8", "ca2": "#a58fcc", "wm": "#bbbbbb",
       "alv": "#d0d0d0", "sub": "#7fa37f", "th": "#9b9b6b", "ctx": "#d9d9d9", "other": "#eeeeee"}
SHORT = {"ca1so": "so", "ca1sp": "sp", "ca1sr": "sr", "ca1slm": "slm", "ml_up": "ml", "gcl": "granule",
         "hil": "hilus", "ml_lo": "ml", "ca3": "CA3", "ca2": "CA2", "wm": "white m.", "alv": "alveus",
         "sub": "subiculum", "th": "thalamus", "ctx": "cortex", "other": "other"}
DARK = {"ca1sp", "gcl", "ca3"}
SX = {"wm": "wm", "alv": "alv", "ca1so": "ca1so", "ca1sp": "ca1sp", "ca1sr": "ca1sr", "ca1slm": "ca1slm",
      "oml1": "ml_up", "mml1": "ml_up", "iml1": "ml_up", "gcl1": "gcl", "hil": "hil", "gcl2": "gcl",
      "iml2": "ml_lo", "mml2": "ml_lo", "oml2": "ml_lo", "ca3slu": "ca3", "ca3so": "ca3", "ca3sp": "ca3",
      "ca3sr": "ca3", "ca3slm": "ca3", "ca2sr": "ca2", "sub": "sub", "pros": "sub", "th": "th", "mb": "other",
      "brain": "other", "hpf": "other", "ctx": "ctx"}
SINK, SOURCE = "#1f3a93", "#8b1a1a"
DS1C, DS2C, ALLC = "#2c7fb8", "#e6862e", "#333333"


# ------------------------------------------------------------------ readings
def regions(layers):
    """The coarse regions of a call: CA1, upper blade (ml_up, granule above the hilus or nearer ml_up), hilus,
    lower blade (granule below the hilus or nearer ml_lo, ml_lo), CA3/CA2, cortex, white matter, other."""
    L = list(layers)
    hil = [i for i, x in enumerate(L) if x == "hil"]
    ups = [i for i, x in enumerate(L) if x == "ml_up"]
    los = [i for i, x in enumerate(L) if x == "ml_lo"]
    out = []
    for i, x in enumerate(L):
        if x in ("ca1so", "ca1sp", "ca1sr", "ca1slm"):
            r = "CA1"
        elif x == "ml_up":
            r = "upper"
        elif x == "ml_lo":
            r = "lower"
        elif x == "hil":
            r = "hilus"
        elif x == "gcl":
            if hil:
                r = "upper" if i < hil[0] else ("lower" if i > hil[-1] else "hilus")
            else:
                du = min([abs(i - j) for j in ups], default=999)
                dl = min([abs(i - j) for j in los], default=999)
                r = "upper" if du <= dl else "lower"
        elif x in ("ca3", "ca2"):
            r = "CA3"
        elif x == "ctx":
            r = "cortex"
        elif x in ("wm", "alv"):
            r = "wm"
        else:
            r = "other"
        out.append(r)
    return out


def placement(layers):
    if layers is None:
        return None
    rr = regions(layers)
    reg = {r for r in set(rr) if rr.count(r) >= 2}  # a region counts from 2 contacts (40 um)
    if "upper" in reg and "lower" in reg:
        return "both blades"
    if "upper" in reg:
        return "upper blade only"
    if "lower" in reg:
        return "lower blade only"
    if "hilus" in reg:
        return "hilus, no blades"
    if "CA1" in reg:
        return "CA1, no dentate"
    if "CA3" in reg:
        return "CA3, no dentate"
    return "no hippocampus"


def sink_check(layers, rows):
    """Does the call put each DS sink (within 2 contacts, 40 um) in the matching blade? None when not measurable."""
    if layers is None or not rows:
        return None
    reg = regions(layers)
    out = {}
    for name, want in (("up", "upper"), ("lo", "lower")):
        r = rows.get(name)
        if r is None:
            out[name] = None
            continue
        r = int(round(r))
        out[name] = any(reg[j] == want for j in range(max(0, r - 2), min(64, r + 3)))
    return out


def agree(a, b, bad):
    if a is None or b is None:
        return None
    good = [i for i in range(64) if i not in bad]
    ra, rb = regions(a), regions(b)
    return dict(region=float(np.mean([ra[i] == rb[i] for i in good])),
                layer=float(np.mean([a[i] == b[i] for i in good])))


def sextant_index():
    out = []
    for f in SEXTANT.glob("s*.json"):
        try:
            d = json.load(open(f, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        lay = (d.get("answer") or {}).get("layers")
        if not d.get("mouse") or not lay or len(lay) != 64:
            continue
        m = re.search(r"(\d{4}-\d{2}-\d{2})", d.get("label") or "")
        out.append(dict(mouse=d["mouse"], session=d.get("session"), date=m.group(1) if m else None, gid=d.get("gid"),
                        label=d.get("label"), layers=[SX.get(x, "other") for x in lay]))
    return out


def sextant_for(rec, idx):
    date = rec["vacc_path"].rstrip("/").split("/")[-1][:10]
    m = re.search(r"s(\d+)", rec["session"][len(rec["mouse"]):])
    sess = int(m.group(1)) if m else None
    for s in idx:
        if s["mouse"] != rec["mouse"] or s["date"] != date:
            continue
        if s["session"] is not None and sess is not None and int(s["session"]) != sess:
            continue
        return s
    return None


def load_json(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return None


# ------------------------------------------------------------------ DS
def ds_for(rec, ica, icaZ):
    """The DS picture's arrays, the sink and source rows (0-based), and the DS check's verdict."""
    sub = "dsreview" if rec["ds_reading"] == "dsreview" else "labcheck5"
    sep = load_json(BASE / "ds" / sub / "sep" / rec["key"] / "sep.json")
    res = load_json(BASE / "ds" / sub / "results" / rec["key"] / "result.json")
    d = dict(verdict=None, why=None, n_clean=None, rows={}, kind=None, csd=None, t=None, prof=[], minutes=None)
    if sep:
        d.update(verdict=sep.get("verdict"), why=sep.get("verdict_why"), n_clean=sep.get("n_clean"),
                 minutes=sep.get("minutes"), n_ds1=sep.get("n_ds1"), n_ds2=sep.get("n_ds2"), n_ds3=sep.get("n_ds3"))
    elif res:
        d.update(verdict="Miss" if not res.get("found") else None, why="no DSs found" if not res.get("found") else None,
                 n_clean=res.get("n_clean"))
    lab = rec["mouse"]
    if rec["part"] == "ica" and lab in ica:
        J = ica[lab]
        t = icaZ[lab + "|t_ms"]
        d["kind"] = "ica"
        d["csd"] = icaZ[lab + "|ds2_time"]
        d["t"] = t
        d2 = icaZ[lab + "|ds2_mean"]
        d["prof"] = [("DS2 (n=%d)" % J["n_ds2"], d2, icaZ[lab + "|ds2_se"], DS2C)]
        if J["n_ds1"] and not J.get("ds1_rule"):
            d["prof"].insert(0, ("DS1 (n=%d)" % J["n_ds1"], icaZ[lab + "|ds1_mean"], icaZ[lab + "|ds1_se"], DS1C))
        lm = J.get("landmarks") or {}
        U, L = lm.get("U"), lm.get("L")
        rows = {}
        if U is not None and np.isfinite(U):
            rows["up"] = float(U)
        if L is not None and np.isfinite(L):
            rows["lo"] = float(L)
        if "up" in rows and "lo" in rows:
            a, b = int(np.ceil(rows["up"])), int(np.floor(rows["lo"]))
            if b > a:
                rows["src"] = float(a + int(np.nanargmax(d2[a:b + 1])))
        d["rows"] = rows
        d["ica"] = dict(n_ds1=J["n_ds1"], n_ds2=J["n_ds2"], n_ds3=J["n_ds3"], ds1_rule=bool(J.get("ds1_rule")),
                        note=J.get("rule_note") or "")
        return d
    npz = BASE / "ds" / sub / "sep" / rec["key"] / "sep.npz"
    if sep and npz.exists() and sep.get("found"):
        Z = np.load(npz)
        d["kind"] = "sep"
        d["csd"] = Z["csd_all"]
        d["t"] = Z["t_ms"]
        i0 = int(np.argmin(np.abs(Z["t_ms"])))
        d["prof"] = [("all DSs (n=%d)" % (sep.get("n_clean") or 0), Z["csd_all"][:, i0], None, ALLC)]
        if sep.get("split") and np.isfinite(Z["csd_ds2"]).any():
            d["prof"].append(("DS2 (n=%d)" % (sep.get("n_ds2") or 0), Z["csd_ds2"][:, i0], None, DS2C))
        g = sep.get("geom") or {}
        if g.get("ok"):
            d["rows"] = {k2: float(g[k]) for k, k2 in (("sink_up", "up"), ("source", "src"), ("sink_lo", "lo"))
                         if g.get(k) is not None}
    return d


# ------------------------------------------------------------------ drawing
def column(ax, layers, title, bad, missing):
    ax.set_xlim(0, 1)
    ax.set_ylim(63.5, -0.5)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(title, fontsize=8.5, pad=4)
    if layers is None:
        ax.add_patch(Rectangle((0, -0.5), 1, 64, facecolor="#fafafa", edgecolor="#cccccc", lw=0.8))
        ax.text(0.5, 31.5, missing, ha="center", va="center", fontsize=7.5, color="#666666", rotation=90)
        return
    for i, x in enumerate(layers):
        ax.add_patch(Rectangle((0, i - 0.5), 1, 1, facecolor=COL.get(x, "#eeeeee"), edgecolor="none"))
    s = 0
    for i in range(1, 65):
        if i == 64 or layers[i] != layers[s]:
            n = i - s
            if n >= 2:
                ax.text(0.5, (s + i - 1) / 2, SHORT.get(layers[s], layers[s]), ha="center", va="center",
                        fontsize=7 if n >= 3 else 5.5, color="white" if layers[s] in DARK else "#1f2933")
            s = i
    for b in bad:
        ax.plot([0.04], [b], marker="x", color="#444444", ms=3.5, mew=0.9, clip_on=False)
    ax.add_patch(Rectangle((0, -0.5), 1, 64, facecolor="none", edgecolor="#999999", lw=0.6))


def marks(ax, rows, x0, x1):
    for k, col in (("up", SINK), ("src", SOURCE), ("lo", SINK)):
        if k in rows:
            ax.plot([x0, x1], [rows[k], rows[k]], ls=(0, (3, 2)), color=col, lw=1.0, zorder=5)


def draw(rec, d, cols, out):
    fig = plt.figure(figsize=(8.7, 6.2), dpi=170)
    gs = fig.add_gridspec(1, 6, width_ratios=[2.35, 1.45, 0.05, 0.95, 0.95, 0.95], wspace=0.12,
                          left=0.065, right=0.995, top=0.925, bottom=0.085)
    a0 = fig.add_subplot(gs[0])
    if d["csd"] is not None:
        C = np.asarray(d["csd"], float)
        v = np.nanpercentile(np.abs(C), 99) or 1.0
        t = d["t"]
        a0.imshow(C, aspect="auto", cmap="RdBu_r", vmin=-v, vmax=v, extent=[t[0], t[-1], 63.5, -0.5],
                  interpolation="nearest")
        a0.set_xlabel("ms from the DS peak", fontsize=8)
        ttl = "DS2 CSD, ICA menus (step 3)" if d["kind"] == "ica" else "DS CSD, every clean DS"
        a0.set_title(ttl + "\nblue = sink", fontsize=8.5, pad=4)
        marks(a0, d["rows"], t[0], t[-1])
    else:
        a0.set_xlim(0, 1)
        a0.set_ylim(63.5, -0.5)
        a0.text(0.5, 31.5, "No DSs found\nin this recording" if d["verdict"] == "Miss" else "No DS reading yet",
                ha="center", va="center", fontsize=9, color="#666666")
        a0.set_title("DS CSD", fontsize=8.5, pad=4)
        a0.set_xticks([])
    a0.set_yticks([0, 15, 31, 47, 63])
    a0.set_yticklabels(["1", "16", "32", "48", "64"], fontsize=8)
    a0.set_ylabel("contact (1 = top, 20 um apart)", fontsize=8)
    a0.tick_params(labelsize=7.5)
    a1 = fig.add_subplot(gs[1], sharey=a0)
    y = np.arange(64)
    lo, hi = 0.0, 0.0
    ref = 1.0
    if d["kind"] == "sep" and d["prof"]:
        p0 = np.asarray(d["prof"][0][1], float)
        src = d["rows"].get("src")
        ref = p0[int(round(src))] if src is not None and p0[int(round(src))] > 0 else np.nanmax(np.abs(p0))
        ref = ref or 1.0
    for name, p, se, col in d["prof"]:
        p = np.asarray(p, float) / ref
        if se is not None:
            se = np.asarray(se, float)
            a1.fill_betweenx(y, p - se, p + se, color=col, alpha=0.18, lw=0)
        a1.plot(p, y, color=col, lw=1.4, label=name)
        lo, hi = min(lo, np.nanmin(p)), max(hi, np.nanmax(p))
    if d["prof"]:
        a1.axvline(0, color="#999999", lw=0.6)
        span = max(abs(lo), abs(hi)) * 1.1 or 1.0
        a1.set_xlim(-span, span)
        marks(a1, d["rows"], -span, span)
        a1.legend(fontsize=6.5, loc="lower left", frameon=False, handlelength=1.2)
        a1.set_xlabel("CSD at the peak\n" + ("uA/mm2, sink < 0" if d["kind"] == "ica" else "source = 1, sink < 0"),
                      fontsize=7.5)
    else:
        a1.set_xticks([])
    a1.set_title("DS profile", fontsize=8.5, pad=4)
    a1.tick_params(labelsize=7, labelleft=False)
    names = [("v5", V5TITLE, "not read"), ("v3", "Sexton v3\n(Localizer)", "v3 reading pending"),
             ("sextant", "Sextant\n(lab estimate)", "no Sextant for this session")]
    for j, (k, ttl, miss) in enumerate(names):
        ax = fig.add_subplot(gs[3 + j], sharey=a0)
        c = cols.get(k)
        column(ax, c["layers"] if c else None, ttl, c["bad"] if c else [], miss)
        if c:
            marks(ax, d["rows"], 0, 1)
        ax.tick_params(labelleft=False)
    fig.savefig(out, dpi=170)
    plt.close(fig)


def title_of(rec):
    s = rec["session"][len(rec["mouse"]):]
    s = "" if s in ("nan", "") else " " + s
    if rec["project"] == "KCNT1":
        return "KCNT1 %s %s%s" % (rec["genotype"], rec["mouse"], s)
    return "%s %s%s" % (rec["group"].replace("PTEN PTEN", "PTEN"), rec["mouse"], s)


# ------------------------------------------------------------------ verdict
def sinks_text(sk):
    if not sk or (sk.get("up") is None and sk.get("lo") is None):
        return None
    if sk.get("up") and sk.get("lo"):
        return "both DS sinks fall in the matching blades (within 40 um)"
    if sk.get("up"):
        return "the upper DS sink falls in its blade, the lower one does not"
    if sk.get("lo"):
        return "the lower DS sink falls in its blade, the upper one does not"
    return "neither DS sink falls in a matching blade"


def together(one):
    """Is it a hit? The DS check decides hit or miss (the lab's definition: both blades' sinks); the placements say
    whether the probe's path agrees."""
    ds = (one.get("ds") or {}).get("verdict")
    pl = {k: (one.get(k) or {}).get("placement") for k in ("v5", "v3", "sextant")}
    v5 = pl["v5"]
    say = {"v5": "v5", "v3": "v3", "sextant": "Sextant"}
    both = [k for k in ("v5", "v3", "sextant") if pl[k] == "both blades"]
    others = [say[k] for k in both if k != "v5"]
    sk = sinks_text((one.get("v5") or {}).get("sinks"))
    if ds is None:
        return dict(call="No DS reading", tone="gray", why="No DS reading yet.")
    if ds.startswith("Hit"):
        if v5 == "both blades":
            why = "The DS has both sinks and v5 places both blades"
            why += (" (" + sk + ")") if sk else ""
            why += ("; " + ", ".join(others) + " agree" + ("s" if len(others) == 1 else "")) if others else ""
            return dict(call="Hit, v5 agrees", tone="green", why=why + ".")
        if both:
            return dict(call="Hit, v5 disagrees", tone="amber",
                        why="The DS has both sinks and %s place%s both blades, but v5 says %s." % (
                            " and ".join(others), "s" if len(others) == 1 else "", v5 or "nothing"))
        return dict(call="Hit by the DS only", tone="amber",
                    why="The DS has both sinks, but no placement crosses both blades (v5: %s)." % (v5 or "none"))
    if both:
        names = [say[k] for k in both]
        return dict(call="Unclear", tone="amber",
                    why="The DS check says Miss (%s), but %s place%s both blades: the probe may cross the dentate "
                        "without clean DSs." % (one["ds"].get("why") or "", " and ".join(names),
                                                "s" if len(names) == 1 else ""))
    return dict(call="Miss", tone="red",
                why="The DS check says Miss (%s) and no reader places both blades (v5: %s)." % (
                    one["ds"].get("why") or "", v5 or "none"))


# ------------------------------------------------------------------ main
def main(keys):
    recs = json.load(open(HERE / "data" / "recordings.json", encoding="utf-8"))
    if keys:
        recs = [r for r in recs if r["key"] in set(keys)]
    ica = load_json(BASE / "ica_profiles.json") or {}
    icaZ = np.load(BASE / "ica_profiles.npz")
    v3new = load_json(HERE / "data" / "v3_new.json") or {}
    sx = sextant_index()
    FIGS.mkdir(parents=True, exist_ok=True)
    summ = load_json(SUMMARY) or {}
    for rec in recs:
        k = rec["key"]
        v5 = load_json(BASE / V5DIR / (k + ".json"))
        first = load_json(BASE / "v5" / (k + ".json")) if V5DIR != "v5" else None
        v5t = load_json(BASE / "v5theta48" / (k + ".json"))
        bad = sorted(c - 1 for c in (v5 or v5t or {}).get("bad_contacts", []))
        v3 = rec.get("v3_call") or (v3new.get(k) or {}).get("call")
        s = sextant_for(rec, sx)
        cols = {"v5": dict(layers=v5["layers"], bad=bad) if v5 else None,
                "v5theta": dict(layers=v5t["layers"], bad=bad) if v5t else None,
                "v3": dict(layers=v3, bad=bad) if v3 else None,
                "sextant": dict(layers=s["layers"], bad=[]) if s else None}
        d = ds_for(rec, ica, icaZ)
        draw(rec, d, cols, FIGS / (k + ".png"))
        one = dict(key=k, title=title_of(rec), part=rec["part"], deck=rec["deck"], order=rec["order"],
                   group=rec["group"], genotype=rec["genotype"], mouse=rec["mouse"], session=rec["session"],
                   date=rec["vacc_path"].rstrip("/").split("/")[-1][:10], sheet=rec.get("sheet"),
                   listing=rec.get("listing"), grid_status=rec.get("grid_status"), age_wk=rec.get("age_wk"),
                   ica_group=rec.get("ica_group"), bad_contacts=[b + 1 for b in bad],
                   ds=dict(verdict=d["verdict"], why=d["why"], n_clean=d["n_clean"], kind=d["kind"],
                           rows={a: (None if b is None else round(b + 1, 1)) for a, b in d["rows"].items()},
                           ica=d.get("ica"), n_ds1=d.get("n_ds1"), n_ds2=d.get("n_ds2"), n_ds3=d.get("n_ds3"),
                           minutes=d.get("minutes")),
                   sextant_info=dict(gid=s["gid"], label=s["label"]) if s else None,
                   v3_source=rec.get("v3_source") if rec.get("v3_call") else ((v3new.get(k) or {}).get("source")),
                   png=str(FIGS / (k + ".png")))
        for name, c in cols.items():
            lay = c["layers"] if c else None
            one[name] = dict(placement=placement(lay), sinks=sink_check(lay, d["rows"]),
                             regions=sorted(set(regions(lay))) if lay else None) if lay else None
        if v5:
            one["v5"]["confidence"] = float(np.mean([v5["confidence"][i] for i in range(64) if i not in bad]))
            one["v5"]["agreement"] = float(np.mean([v5["agreement"][i] for i in range(64) if i not in bad]))
        if first:
            fl = first["layers"]
            one["v5first"] = dict(placement=placement(fl), sinks=sink_check(fl, d["rows"]),
                                  regions=sorted(set(regions(fl))), bundle=first.get("bundle"))
            one["v5_vs_v5first"] = agree(fl, v5["layers"] if v5 else None, bad)
            one["v5"]["bundle"] = v5.get("bundle") if v5 else None
        if v5t:
            one["v5theta"]["theta"] = dict(all=v5t.get("theta_ratio_all"), read=v5t.get("theta_ratio_read_median"),
                                           standard=v5t.get("theta_ratio_standard_median"))
        one["v3_vs_v5"] = agree(v3, v5["layers"] if v5 else None, bad)
        one["v5_vs_v5theta"] = agree(v5t["layers"] if v5t else None, v5["layers"] if v5 else None, bad)
        one["sextant_vs_v5"] = agree(s["layers"] if s else None, v5["layers"] if v5 else None, bad)
        one["sextant_vs_v3"] = agree(s["layers"] if s else None, v3, bad)
        one["together"] = together(one)
        summ[k] = one
        print("%-22s DS %-5s v5 %-17s v5theta %-17s v3 %-17s sextant %s" % (
            k, d["verdict"], (one["v5"] or {}).get("placement"), (one["v5theta"] or {}).get("placement"),
            (one["v3"] or {}).get("placement"), (one["sextant"] or {}).get("placement")), flush=True)
    tmp = SUMMARY.with_suffix(".tmp")
    tmp.write_text(json.dumps(summ, indent=1, default=float), encoding="utf-8")
    tmp.replace(SUMMARY)


if __name__ == "__main__":
    main(sys.argv[1:])
