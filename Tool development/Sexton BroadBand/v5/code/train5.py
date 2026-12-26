"""Sexton v5 development training. Same cohort, splits and calibration mice as v4.

Settable: model size, steps, depth-stretch augmentation, feature-statistics mixing (MixStyle),
per-probe normalization, and a source-adversarial head. No scoring or selection happens here.
"""
import argparse
from collections import Counter
import hashlib
import json
import signal
import time
from types import SimpleNamespace

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp
import torch
from torch.nn import functional as F

import v5path
from v5path import OUT, HERE, V4CODE
from cohort import ROOT, load, split, experiment
from engine import interp
from features import BANDS as FBANDS, PER_BAND as FPER, N_FEATURES
from io4 import atomic, digest, quota, read, write
from sexton.decode import transitions
import train as v4
from net5 import Net, VALUES
from pitch5 import grid5, length, pooled, token_labels
from relabel5 import FRAMES, frame

STOP = False
FAMILY = {"ibl": 0, "ibl_agg": 0, "allen_vbn": 1, "allen_vc_raw": 2, "openscope_dandi": 3,
          "shield_001051": 4, "aeryjones2021_000165": 5, "steinmetz": 6, "shuman_000638": 7}


def stop(*_):
    global STOP
    STOP = True


def code():
    files = sorted(list(HERE.glob("*.py")) + list(HERE.glob("*.sh")) + list(V4CODE.glob("*.py")))
    return {f"{p.parent.name}/{p.name}": digest(p) for p in files}


def stretch(x, valid, y, s, amount, jitter, lo=0., p=1.):
    """Resample the depth axis by a random scale and sub-token offset. Labels follow by nearest token.
    The scale is drawn from 1 - amount to 1 + amount; with lo > 0, from 1 - lo to 1 + amount instead (a scale
    below 1 thickens the layers along the shank, as an oblique track does). With p < 1 only that share of the
    probes is resampled; the rest pass through unchanged (scale 1, no offset)."""
    b, n, _ = x.shape
    dev = x.device
    length = valid.sum(1, keepdim=True).float()
    if lo > 0:
        scale = 1 - lo + torch.rand(b, 1, device=dev) * (lo + amount)
    else:
        scale = 1 + (torch.rand(b, 1, device=dev) * 2 - 1) * amount
    off = (torch.rand(b, 1, device=dev) * 2 - 1) * jitter
    if p < 1:
        use = torch.rand(b, 1, device=dev) < p
        scale = torch.where(use, scale, torch.ones_like(scale))
        off = torch.where(use, off, torch.zeros_like(off))
    center = (length - 1) / 2
    k = torch.arange(n, device=dev)[None].float()
    pos = center + (k - center) * scale + off
    inside = (pos >= 0) & (pos <= length - 1)
    pos = pos.clamp(0, n - 1)
    lo = pos.floor().long().clamp(0, n - 1)
    hi = torch.minimum(lo + 1, (length - 1).long().clamp_min(0))
    w = (pos - lo.float()).clamp(0, 1).unsqueeze(-1)

    def take(a, i):
        return a.gather(1, i.unsqueeze(-1).expand(-1, -1, a.shape[-1]))
    x2 = take(x, lo) * (1 - w) + take(x, hi) * w
    near = pos.round().long().clamp(0, n - 1)
    v2 = valid.gather(1, lo) & valid.gather(1, hi) & inside
    return x2, v2, y.gather(1, near).masked_fill(~v2, -1), s.gather(1, near).masked_fill(~v2, -1)


def two_sided(depth, lay, ca1, dg, refs):
    """frames5.moved: labels moved by ca1 um at and above the labeled pyramidale centre and by dg um at and below
    the labeled fissure, linearly between (positive = deeper). One side's value throughout if only it is known."""
    depth = np.asarray(depth, float)
    lay = np.asarray(lay)
    sp, fis = refs.get("sp_center"), refs.get("fissure")
    if sp is not None and fis is not None and fis > sp:
        off = np.interp(depth, [sp, fis], [ca1, dg])
    elif sp is not None:
        off = np.full(len(depth), float(ca1))
    elif fis is not None:
        off = np.full(len(depth), float(dg))
    else:
        return lay.copy()
    src = depth - off
    j = np.clip(np.searchsorted(depth, src), 1, len(depth) - 1)
    j = np.where(np.abs(depth[j - 1] - src) <= np.abs(depth[j] - src), j - 1, j)
    pitch = float(np.median(np.diff(depth))) if len(depth) > 1 else 20.
    out = lay[j].copy()
    out[(src < depth[0] - pitch / 2) | (src > depth[-1] + pitch / 2)] = -1
    return out


def train_shift(rows, specs):
    """Training labels of the named sources moved two-sidedly ("source:ca1:dg", um, positive = deeper), with each
    probe's own labeled pyramidale centre and fissure (frames5.json). Evaluation rows are never moved."""
    table = {}
    for s in specs:
        src, ca1, dg = s.split(":")
        table[src] = (float(ca1), float(dg))
    fr = json.loads((OUT / "frames" / "frames5.json").read_text())
    refs = {(p["source"], p["unit"]): p.get("refs", {}) for p in fr["probes"]}
    out, n = [], 0
    for r in rows:
        if r["source"] in table:
            ca1, dg = table[r["source"]]
            ref = refs.get((r["source"], r["unit"]), {})
            r = dict(r, y=two_sided(r["depth"], r["y"], ca1, dg, ref).astype(np.asarray(r["y"]).dtype),
                     sub=two_sided(r["depth"], r["sub"], ca1, dg, ref).astype(np.asarray(r["sub"]).dtype))
            n += 1
        out.append(r)
    return out, n


def parity_copies(rows):
    """Training records on 20 um contacts read a second time on the other half of the contacts.

    The 40 um token grid starts at a window's first contact, so on a 20 um probe it reads every second
    contact. A copy with the first contact removed reads the other half (on a Neuropixels checkerboard, the
    other pair of electrode columns). Each original and its copy share the original's sampling mass, so
    every mouse and source keeps the weight v4.pack gave it."""
    fine = [i for i, r in enumerate(rows)
            if len(r["depth"]) > 8 and np.median(np.diff(np.asarray(r["depth"], float))) < 30]
    if not fine:
        return rows, 0
    copies = []
    for i in fine:
        r = rows[i]
        d = np.asarray(r["depth"])
        copies.append(dict(r, depth=(d[1:] - d[1]).astype(d.dtype), x=r["x"][:, 1:], bad=np.asarray(r["bad"])[1:],
                           y=np.asarray(r["y"])[1:], sub=np.asarray(r["sub"])[1:]))
    pm0, ps0 = Counter(r["mouse"] for r in rows), Counter(r["source"] for r in rows)
    aug = list(rows) + copies
    pm1, ps1 = Counter(r["mouse"] for r in aug), Counter(r["source"] for r in aug)

    def kept_mass(r, share):
        w = (pm1[r["mouse"]] / pm0[r["mouse"]]) ** .35 * (ps1[r["source"]] / ps0[r["source"]]) ** .25
        return dict(r, weight=r.get("weight", 1.) * w * share)
    fine_set = set(fine)
    out = [kept_mass(r, .5 if i in fine_set else 1.) for i, r in enumerate(rows)]
    out += [kept_mass(c, .5) for c in copies]
    return out, len(copies)


def feature_columns(bands, feats):
    """Token columns of the named bands (all 12 of each band's features) and of the named per-band feature
    positions (0 power, 1 gradient, 2 CSD, 3 median, 4 variability, 5-8 signed phase to +-240 um, 9-10 one-sided
    differences, 11 band present) in every band. The bad-contact flag (last column) is never touched."""
    cols = set()
    for b in bands:
        cols.update(range(int(b) * FPER, (int(b) + 1) * FPER))
    for j in feats:
        cols.update(int(j) + FPER * b for b in range(len(FBANDS)))
    return sorted(c for c in cols if 0 <= c < FPER * len(FBANDS))


def drop_features(rows, cols):
    """The named token columns set to 0 in every record, for training and evaluation alike (an ablation:
    the network never sees them). Records are copied; the cached cohort rows are not changed."""
    out = []
    for r in rows:
        x = np.array(r["x"], dtype="f", copy=True)
        x[..., cols] = 0.
        out.append(dict(r, x=x))
    return out


def band_dropout(b, p):
    """Training only: each band of each sampled probe is removed (its 12 columns set to 0, so its "band
    present" column reads 0 as for a band above a source's Nyquist) with probability p, after MixStyle."""
    keep = torch.rand(b.shape[0], len(FBANDS), device=b.device) >= p
    keep = keep.repeat_interleave(FPER, 1)
    rest = torch.ones(b.shape[0], b.shape[-1] - keep.shape[1], dtype=torch.bool, device=b.device)
    return b * torch.cat([keep, rest], 1)[:, None, :].to(b.dtype)


def flip_perm(channels):
    """Column order of a token read from the other end of the probe. Per band, the cross-spectra with the
    partner 240 um above (columns 5, 6) and below (7, 8) swap, and so do the one-sided differences with the row
    80 um below (9) and above (10); power, gradient, CSD, median energy, variability, the band flag, the bad
    flag and any extra columns read the same either way (features.block_features)."""
    perm = list(range(channels))
    for b in range(len(FBANDS)):
        o = b * FPER
        for i, j in ((5, 7), (6, 8), (9, 10)):
            perm[o + i], perm[o + j] = o + j, o + i
    return perm


def flip(xb, vb, yb, sb, p, perm):
    """Training only: with probability p a probe is read from its other end (inputs, labels and the
    direction-dependent columns), like a shank that meets the layers from below or leaves the hippocampus
    through CA1 on a long track. Every training window enters the dorsal hippocampus from the cortex, while
    some IBL tracks start inside it or cross it back out (STATUS, tick 5). Windows are prefixes of the token
    grid, and a flipped window stays one."""
    b, n = vb.shape
    dev = vb.device
    pos = torch.arange(n, device=dev)[None, :]
    h = vb.sum(1, keepdim=True)
    use = torch.rand(b, 1, device=dev) < p
    src = torch.where(use & (pos < h), h - 1 - pos, pos)
    xb = torch.gather(xb, 1, src[:, :, None].expand(-1, -1, xb.shape[-1]))
    xb = torch.where(use[:, :, None], xb[:, :, perm], xb)
    return xb, torch.gather(yb, 1, src), torch.gather(sb, 1, src)


def crop(valid, p, most):
    """With probability p, cut a random 0 to `most` tokens off the top and, independently, off the bottom of the
    visible window (at least 8 tokens stay). Every window was cut 500 um around its labeled hippocampus, so its
    edges tell where the labels sit; random cuts take that cue away."""
    b, n = valid.shape
    dev = valid.device
    pos = torch.arange(n, device=dev)[None, :]
    first = torch.where(valid, pos, n).min(1, keepdim=True).values
    last = torch.where(valid, pos, -1).max(1, keepdim=True).values
    use = (torch.rand(b, 1, device=dev) < p).long()
    top = (torch.rand(b, 1, device=dev) * (most + 1)).long() * use
    bottom = (torch.rand(b, 1, device=dev) * (most + 1)).long() * use
    keep = valid & (pos >= first + top) & (pos <= last - bottom)
    return torch.where(keep.sum(1, keepdim=True) >= 8, keep, valid)


def partners(b, family, cross, device):
    """A partner per probe. With cross, partners come from another source family where possible."""
    if not cross:
        return torch.randperm(b, device=device)
    order = torch.argsort(family.float() * 1000 + torch.rand(b, device=device))
    perm = torch.empty_like(order)
    perm[order] = order[(torch.arange(b, device=device) + b // 2) % b]
    return perm


def rolled(t, s):
    """Labels moved s tokens deeper (positive s) or shallower; the vacated end is unlabeled."""
    if s == 0:
        return t
    t = torch.roll(t, s, dims=1)
    if s > 0:
        t[:, :s] = -1
    else:
        t[:, s:] = -1
    return t


def stats(v, m):
    n = m.sum(1, keepdim=True).clamp_min(1)
    mu = (v * m).sum(1, keepdim=True) / n
    sd = ((((v - mu) ** 2) * m).sum(1, keepdim=True) / n + 1e-3).sqrt()
    return mu, sd


def mixstyle(x, valid, p, alpha=.1, family=None, cross=False, dsu=0., cols=None):
    """Swap per-probe feature statistics between probes in the batch with probability p (MixStyle).
    dsu: with that probability, instead perturb the statistics by their spread across the batch.
    cols: the value columns (default net5.VALUES; both halves of a state-concatenated token)."""
    cols = VALUES if cols is None else cols
    b = x.shape[0]
    v = x[:, :, cols]
    m = valid.unsqueeze(-1).to(v.dtype)
    mu, sd = stats(v, m)
    out = v
    if p > 0:
        perm = partners(b, family, cross, x.device)
        lam = torch.distributions.Beta(alpha, alpha).sample((b, 1, 1)).to(x.device)
        mu2, sd2 = lam * mu + (1 - lam) * mu[perm], lam * sd + (1 - lam) * sd[perm]
        use = torch.rand(b, 1, 1, device=x.device) < p
        out = torch.where(use, (v - mu) / sd * sd2 + mu2, out)
    if dsu > 0:
        smu, ssd = mu.std(0, keepdim=True), sd.std(0, keepdim=True)
        mu3 = mu + torch.randn_like(mu) * smu
        sd3 = (sd + torch.randn_like(sd) * ssd).clamp_min(1e-2)
        use = torch.rand(b, 1, 1, device=x.device) < dsu
        out = torch.where(use, (v - mu) / sd * sd3 + mu3, out)
    x = x.clone()
    x[:, :, cols] = out * m
    return x


def pack5(rows, device, pitch=40., pool=False):
    """v4.pack at any token pitch, with inputs optionally pooled over neighboring contacts.
    At 40 um without pooling this is v4.pack itself."""
    if pitch == 40. and not pool:
        return v4.pack(rows, device)
    n = length(pitch)
    shape = (len(rows), n)
    x = np.zeros((len(rows), 5, n, rows[0]["x"].shape[-1]), "f")
    y = np.full(shape, -1, "int64")
    s = y.copy()
    valid = np.zeros(shape, bool)
    masses = []
    per_mouse = Counter(r["mouse"] for r in rows)
    per_source = Counter(r["source"] for r in rows)
    for i, r in enumerate(rows):
        d = r["depth"]
        g = grid5(d, pitch)
        h = len(g)
        valid[i, :h] = True
        y[i, :h] = token_labels(g, d, r["y"], pitch)
        s[i, :h] = token_labels(g, d, r["sub"], pitch)
        blocks = pooled(r["x"], d, g, pitch) if pool else interp(r["x"], d, g)
        x[i, 0, :h] = blocks.mean(0)
        x[i, 1:, :h] = blocks[np.arange(4) % len(blocks)]
        # As v4: temper overrepresented repositories and mice with many sessions.
        mass = per_mouse[r["mouse"]] ** -.35 * per_source[r["source"]] ** -.25
        if len(d) <= 8 and r["tier"] != "D":
            mass *= .25
        masses.append(mass * {"A": 1., "B": 1., "C": .55, "D": .50}[r["tier"]] * r.get("weight", 1.))

    def put(a):
        return torch.as_tensor(a, device=device)
    return put(x), put(valid), put(y), put(s), np.array(masses) / sum(masses)


def views5(x, valid, weak=None, pitch=40.):
    """v4.views with the short (H3-length) span kept at 1,280 um at any pitch."""
    if pitch == 40.:
        return v4.views(x, valid, weak)
    b, n, _ = x.shape
    dev = x.device

    def rand(*shape):
        return torch.rand(*shape, device=dev)
    pos = torch.arange(n, device=dev)[None, :]
    width = torch.where(rand(b, 1) < .26, int(round(32 * 40 / pitch)), n)
    if weak is not None:
        width = torch.where(weak[:, None], n, width)
    start = (rand(b, 1) * (valid.sum(1, keepdim=True) - width + 1).clamp(min=0)).long()
    valid = valid & (pos >= start) & (pos < start + width)
    aux = x[:, :, N_FEATURES:]
    x = x[:, :, :N_FEATURES]
    z = x[:, :, :-1].reshape(b, n, len(FBANDS), FPER)
    keep = rand(b, 1, len(FBANDS), 1) > .10
    good = (rand(b, n, 1) > .035) & (x[:, :, -1:] < .8)
    gain = torch.randn(b, n, 1, 1, device=dev) * .12
    noise = torch.randn(b, 1, len(FBANDS), 1, device=dev) * .12
    keep = keep & good.unsqueeze(-1) & (z[:, :, :, -1:] > .5)
    z = torch.cat((z[:, :, :, :4] * (1 + noise) + gain, z[:, :, :, 4:]), dim=-1)
    return torch.cat(((z * keep).flatten(2), (~good).float(), aux * good), dim=-1), valid


CAT_VALUES = VALUES + [FPER * len(FBANDS) + c for c in VALUES]


def views_cat(x, valid, weak=None):
    """v4.views for state-concatenated tokens ([theta 84 | quiet 84 | bad], retoken5.state_cat): one random
    subspan, one set of lost contacts, contact gain errors, band noise and lost bands for both halves (the same
    contact and band in both brain states), applied to each half as v4 applies them to one token."""
    b, n, f = x.shape
    nb = FPER * len(FBANDS)
    if f != 2 * nb + 1:
        raise ValueError("Expected a state-concatenated token")
    dev = x.device

    def rand(*shape):
        return torch.rand(*shape, device=dev)
    pos = torch.arange(n, device=dev)[None, :]
    width = torch.where(rand(b, 1) < .26, 32, n)
    if weak is not None:
        width = torch.where(weak[:, None], n, width)
    start = (rand(b, 1) * (valid.sum(1, keepdim=True) - width + 1).clamp(min=0)).long()
    valid = valid & (pos >= start) & (pos < start + width)
    keepb = rand(b, 1, len(FBANDS), 1) > .10
    good = (rand(b, n, 1) > .035) & (x[:, :, -1:] < .8)
    gain = torch.randn(b, n, 1, 1, device=dev) * .12
    noise = torch.randn(b, 1, len(FBANDS), 1, device=dev) * .12
    halves = []
    for h in (x[:, :, :nb], x[:, :, nb:2 * nb]):
        z = h.reshape(b, n, len(FBANDS), FPER)
        keep = keepb & good.unsqueeze(-1) & (z[:, :, :, -1:] > .5)
        z = torch.cat((z[:, :, :, :4] * (1 + noise) + gain, z[:, :, :, 4:]), dim=-1)
        halves.append((z * keep).flatten(2))
    return torch.cat(halves + [(~good).float()], dim=-1), valid


def fit_temperature5(z, rows, pitch=40.):
    """v4.fit_temperature with the model's grid."""
    if pitch == 40.:
        return v4.fit_temperature(z, rows)
    zs, ys, weights = [], [], []
    for q, r in zip(z, rows):
        ok = r["y"] >= 0
        d = r["depth"]
        g = grid5(d, pitch)
        zs.append(interp(q[:len(g)], g, d)[ok])
        ys.append(r["y"][ok])
        weights.extend([1. / ok.sum()] * int(ok.sum()))
    scores = np.concatenate(zs).astype("d")
    truth = np.concatenate(ys)

    def nll(t):
        a = scores / t
        return np.average(logsumexp(a, 1) - a[np.arange(len(a)), truth], weights=weights)
    t = minimize_scalar(nll, bounds=(.5, 4.), method="bounded")
    if not t.success:
        raise RuntimeError("Temperature fit failed")
    return float(t.x)


@torch.no_grad()
def predict(net, rows, device, tta=False, pitch=40., pool=False):
    net.eval()
    values = []
    for i in range(0, len(rows), 64):
        x, valid, *_ = pack5(rows[i:i + 64], device, pitch, pool)
        views = range(5) if tta else (0,)
        values.append(torch.stack([net(x[:, j], valid)[0].float() for j in views]).mean(0).cpu().numpy())
    return np.concatenate(values)


def settings(a):
    keys = ("steps", "batch", "lr", "width", "heads", "layers", "drop", "pnorm", "stretch", "jitter",
            "mix", "dann", "tta", "wd", "base", "fewshot", "draw", "fewweight", "pseudo", "ptau", "pweight",
            "mixalpha", "mixcross", "dsu", "hmix")
    out = {k: getattr(a, k) for k in keys}
    # Added after sweep 7 and recorded only when set, so earlier runs keep their recorded settings.
    for k, default in (("pitch", 40.), ("pool", False), ("frame", "published"), ("omit", []),
                       ("lshift", 0), ("lpen", .02), ("clean", 0.), ("crop", 0.), ("cropmax", 600.),
                       ("tshift", []), ("repair", False), ("vcfix", False), ("parity", False),
                       ("dropband", []), ("dropfeat", []), ("banddrop", 0.), ("retoken", ""), ("more", False),
                       ("flip", 0.), ("stretchlo", 0.), ("stretchp", 1.), ("geoweight", []), ("units", False),
                       ("unitdrop", .5), ("keepfrac", []), ("augtok", 0), ("augweight", .5), ("spantok", 0),
                       ("spanweight", .25), ("spanstore", "spantok")):
        if getattr(a, k, default) != default:
            out[k] = getattr(a, k)
    return out


GROUPS = {"IBL": ("ibl", "ibl_agg"), "ALLEN": ("allen_vbn", "allen_vc_raw", "openscope_dandi", "shield_001051")}


def keep_fraction(fit, cal, specs):
    """specs like ["IBL:0.7", "allen_vbn:0.5"]: of each named source (or group), keep that share of its training
    mice, the same mice in fit and cal, ranked by sha256("keep5|mouse"). Returns fit, cal and {spec: (kept, of)}."""
    drop, counts = set(), {}
    for spec in specs:
        name, frac = spec.rsplit(":", 1)
        sources = GROUPS.get(name, (name,))
        # a mouse is kept or dropped in every source of the group alike (IBL's two record kinds share mice)
        mice = sorted({str(r["mouse"]) for r in fit + cal if r["source"] in sources})
        order = sorted(mice, key=lambda m: hashlib.sha256(f"keep5|{name}|{m}".encode()).digest())
        n = int(round(float(frac) * len(order)))
        drop |= {(s, m) for s in sources for m in order[n:]}
        counts[spec] = (n, len(order))
    keep = lambda r: (r["source"], str(r["mouse"])) not in drop  # noqa: E731
    return [r for r in fit if keep(r)], [r for r in cal if keep(r)], counts


def landmark_gaps(frame_name):
    """Largest |landmark minus label| per (source, unit) from frames5.py, in the named label frame.
    frames5 measured against the published labels; the physiological frame moved some sources by a
    pre-registered offset (relabel5.py), so that offset is subtracted. Units with no landmark get 0."""
    from relabel5 import offsets
    shift = offsets() if frame_name == "physio" else {}
    fr = json.loads((OUT / "frames" / "frames5.json").read_text())
    out = {}
    for p in fr["probes"]:
        sides = [abs(float(p[k]) - shift.get(p["source"], 0.)) for k in ("ca1", "dg") if p.get(k) is not None]
        out[(p["source"], p["unit"])] = max(sides) if sides else 0.
    return out


def geo_weighted(fit, spec):
    """Training records drawn more often by the shape of their own labeled track (geom5.py, from the record's
    own labels only): spec items "category:multiplier", e.g. "long span:3". Copies, so shared rows stay as
    they are; evaluation rows are never touched."""
    geo = json.loads((OUT / "bench" / "geom5.json").read_text())["records"]
    mult = {}
    for item in spec:
        name, _, m = item.rpartition(":")
        if name not in ("typical", "starts inside", "reversed pass", "long span", "no hippocampus"):
            raise ValueError("unknown geometry category " + repr(name))
        mult[name] = float(m)
    out, moved = [], Counter()
    for r in fit:
        g = geo.get(r["key"])
        if g is None:
            raise RuntimeError("no geometry for training record " + r["key"])
        m = mult.get(g["category"], 1.)
        if m != 1.:
            moved[g["category"]] += 1
            r = dict(r, weight=r.get("weight", 1.) * m)
        out.append(r)
    print("Geometry weights", dict(mult), "records", dict(moved), flush=True)
    return out


def run(rows, fold, seed, a):
    print("Quota", quota(), flush=True)
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if dev.type != "cuda" and not (a.smoke or a.cpu):
        raise RuntimeError("Use a GPU allocation, or pass --cpu")
    cat = getattr(a, "retoken", "").startswith("statecat")
    if cat and (a.pitch != 40. or a.pool or getattr(a, "banddrop", 0.) > 0 or getattr(a, "dropband", [])
                or getattr(a, "dropfeat", [])):
        raise RuntimeError("statecat runs at the 40 um pitch without pooling, band dropout or removed columns")
    fit, cal, test = split(rows, fold)
    if a.omit:
        # Sources left out of training only (decided on the tune half); evaluation rows are untouched.
        fit = [r for r in fit if r["source"] not in a.omit]
        cal = [r for r in cal if r["source"] not in a.omit]
    if getattr(a, "keepfrac", []):
        # Learning curve (2026-12-24): keep a fixed share of the training mice of some sources, the mice drawn by
        # a hash rule (never by score). Evaluation rows are untouched.
        fit, cal, kept_n = keep_fraction(fit, cal, a.keepfrac)
        print("Training mice kept", kept_n, flush=True)
    if getattr(a, "augtok", 0):
        # Robustness (2026-12-24): each training record also enters as augtok changed copies (gain spread and
        # white noise, augtok5.py), weighted augweight each. Calibration and evaluation rows are untouched.
        if not getattr(a, "vcfix", False):
            raise RuntimeError("--augtok copies of Visual Coding raw are read in the right order: use --vcfix")
        from augtok5 import copies_for
        extra = copies_for(fit, a.augtok, a.augweight)
        fit = fit + extra
        print("Augmented training copies", len(extra), flush=True)
    if getattr(a, "spantok", 0):
        # Short spans (2026-12-24): each training record also enters as spantok random shorter spans with the
        # features computed on the span alone (spantok5.py), weighted spanweight each. A lab probe that records
        # only its own span sees such features. Calibration and evaluation rows are untouched.
        if not getattr(a, "vcfix", False):
            raise RuntimeError("--spantok spans of Visual Coding raw are read in the right order: use --vcfix")
        from spantok5 import span_records
        base_fit = [r for r in fit if not r.get("augmented")]
        extra, short = span_records(base_fit, a.spantok, a.spanweight, getattr(a, "spanstore", "spantok"))
        fit = fit + extra
        print("Span training records", len(extra), "records too short for spans (own token repeated)", short,
              flush=True)
    if a.clean:
        # Atlas-labelled training records whose labels sit more than a.clean um from their own recording's
        # landmarks (frames5.py, in the training label frame) are left out of training. Author (tier A) layers
        # are kept: the landmarks are coarser than an expert. Evaluation rows are untouched.
        gaps = landmark_gaps(a.frame)
        n0 = len(fit) + len(cal)
        def kept(r):
            return r["tier"] == "A" or gaps.get((r["source"], r["unit"]), 0.) <= a.clean
        fit = [r for r in fit if kept(r)]
        cal = [r for r in cal if kept(r)]
        print("Clean", a.clean, "kept", len(fit) + len(cal), "of", n0, "training records", flush=True)
    if a.tshift:
        fit, n1 = train_shift(fit, a.tshift)
        cal, n2 = train_shift(cal, a.tshift)
        print("Training labels moved", a.tshift, n1 + n2, "records", flush=True)
    if getattr(a, "parity", False):
        fit, n3 = parity_copies(fit)
        print("Parity copies of 20 um training records", n3, flush=True)
    if getattr(a, "geoweight", []):
        fit = geo_weighted(fit, a.geoweight)
    picked = []
    if a.fewshot:
        # The new lab labels k mice. Drawn by a fixed hash rule, never by score.
        if fold not in ("ibl", "allen"):
            raise ValueError("Few-shot applies to a held-out source")
        held = sorted({r["mouse"] for r in test})
        rank = {}
        for src in sorted({r["source"] for r in test}):
            mice = sorted({r["mouse"] for r in test if r["source"] == src})
            order = sorted(mice, key=lambda m: hashlib.sha256(f"few5|{a.draw}|{m}".encode()).digest())
            picked.extend(order[:a.fewshot])
        picked = sorted(set(picked))
        group = {r["source"] for r in test} | ({"ibl_agg"} if fold == "ibl" else set())
        extra = [dict(r, weight=a.fewweight) for r in rows if r["source"] in group and r["mouse"] in picked]
        fit = fit + extra
        test = [r for r in test if r["mouse"] not in picked]
        print("Few-shot mice", len(picked), "records", len(extra), "of", len(held), "held mice", flush=True)
    pseudo = {}
    if a.pseudo:
        # Transductive self-training: the earlier arm's own calls on the held-out inputs, kept where
        # its seed-averaged probability is at least ptau. The held-out labels are never read here.
        import bench5
        from engine import path
        p, trans, n = bench5.probs(a.pseudo.split("+"), fold, test)
        extra = []
        for r in test:
            call = path(p[r["key"]], r["depth"], trans)
            conf = p[r["key"]][np.arange(len(call)), call]
            y_hat = np.where(conf >= a.ptau, call, -1)
            pseudo[r["key"]] = float((y_hat >= 0).mean())
            extra.append(dict(r, y=y_hat, sub=np.full_like(r["sub"], -1), weight=a.pweight))
        fit = fit + extra
        print("Pseudo-labeled records", len(extra), "from", n, "members, kept",
              round(float(np.mean(list(pseudo.values()))), 3), flush=True)
    cfg = dict(split=fold, seed=seed, settings=settings(a), code=code(), fewshot_mice=picked,
               v4_ledger=digest(ROOT / "ledger.json"),
               units={k: hashlib.sha256("|".join(r["key"] for r in part).encode()).hexdigest()
                      for k, part in zip(("train", "cal", "dev"), (fit, cal, test))},
               torch=str(torch.__version__), device=dev.type)
    out = OUT / ("smoke" if a.smoke else "runs") / a.name / f"{fold}_{seed}"
    if (out / "done.json").exists():
        done = read(out / "done.json")
        if done["settings"] != cfg["settings"] or done["units"] != cfg["units"]:
            raise RuntimeError("Do not mix configurations. Set a fresh --name")
        print("Already complete", out)
        return
    print("Starting", fold, seed, [len(p) for p in (fit, cal, test)], dev, flush=True)
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    channels = fit[0]["x"].shape[-1]
    net = Net(channels, a.width, a.heads, a.layers, a.drop, a.pnorm, 8 if a.dann else 0, a.pitch).to(dev)
    optim = torch.optim.AdamW(net.parameters(), lr=a.lr, weight_decay=a.wd, fused=dev.type == "cuda")
    sched = torch.optim.lr_scheduler.OneCycleLR(optim, a.lr, total_steps=a.steps, pct_start=.08)
    x, valid, y, sub, prob = pack5(fit, dev, a.pitch, a.pool)
    family = torch.tensor([FAMILY[r["source"]] for r in fit], device=dev)
    claims = torch.tensor([r.get("claim", -1) for r in fit], device=dev)
    weights = torch.ones(16, device=dev)
    weights[4] = weights[8] = 1.4
    idx = torch.as_tensor(rng.choice(len(fit), (a.steps, a.batch), p=prob), device=dev)
    chan = torch.randint(0, 8, idx.shape, device=dev).clamp_max(4)
    chan = torch.where(chan == 4, 0, chan)
    chan = torch.where(torch.rand_like(chan, dtype=torch.float) < .1, 4, chan)
    if getattr(a, "flip", 0.) > 0:
        if cat or a.pitch != 40. or a.pool:
            raise RuntimeError("--flip is defined for 85-column tokens at the 40 um pitch")
        perm = torch.as_tensor(flip_perm(x.shape[-1]), device=dev)
    t0 = time.monotonic()
    print("Parameters", sum(p.numel() for p in net.parameters()), flush=True)
    net.train()
    for step in range(a.steps):
        if STOP:
            raise SystemExit(75)
        i = idx[step]
        xb, vb, yb, sb = x[i, chan[step]], valid[i], y[i], sub[i]
        if getattr(a, "flip", 0.) > 0:
            # before stretch: flip needs the window as a prefix of the grid, and stretch can make it a middle part
            xb, yb, sb = flip(xb, vb, yb, sb, a.flip, perm)
        if a.stretch > 0 or a.jitter > 0:
            xb, vb, yb, sb = stretch(xb, vb, yb, sb, a.stretch, a.jitter, getattr(a, "stretchlo", 0.),
                                     getattr(a, "stretchp", 1.))
        if cat:
            b, mask = views_cat(xb, vb, claims[i] >= 0)
        else:
            b, mask = views5(xb, vb, claims[i] >= 0, a.pitch)
        if a.crop > 0:
            mask = crop(mask, a.crop, int(round(a.cropmax / a.pitch)))
        if getattr(a, "units", False) and a.unitdrop > 0:
            # a new lab may bring no spike sort: hide the unit columns (the last five) on a share of probes
            hide = torch.rand(b.shape[0], 1, 1, device=dev) < a.unitdrop
            b = torch.cat((b[:, :, :-5], b[:, :, -5:].masked_fill(hide, 0.)), -1)
        if a.mix > 0 or a.dsu > 0:
            b = mixstyle(b, mask, a.mix, a.mixalpha, family[i], a.mixcross, a.dsu, CAT_VALUES if cat else None)
        if getattr(a, "banddrop", 0.) > 0:
            b = band_dropout(b, a.banddrop)
        label = yb.masked_fill(~mask, -1)
        subfield = sb.masked_fill(~mask, -1)
        reverse = a.dann * (2 / (1 + np.exp(-10 * step / a.steps)) - 1) if a.dann else 0.
        optim.zero_grad(set_to_none=True)
        with torch.autocast(device_type=dev.type, dtype=torch.bfloat16, enabled=dev.type == "cuda"):
            out_y, out_s, out_src = net(b, mask, reverse, a.hmix, a.mixalpha)
            if a.lshift:
                # Per-probe latent label shift: each probe's labels may sit up to lshift tokens off its own
                # signals (registration error). The loss takes the best shift per probe, at a cost of lpen per
                # token, so the consensus frame stays at zero shift.
                per = []
                for s_ in range(-a.lshift, a.lshift + 1):
                    ys = rolled(yb, s_).masked_fill(~mask, -1)
                    ss = rolled(sb, s_).masked_fill(~mask, -1)
                    ly = F.cross_entropy(out_y.transpose(1, 2), ys, weight=weights, ignore_index=-1,
                                         reduction="none", label_smoothing=.015)
                    ls = F.cross_entropy(out_s.transpose(1, 2), ss, ignore_index=-1, reduction="none")
                    per.append((ly + .25 * ls).sum(1) / (ys >= 0).sum(1).clamp_min(4) + a.lpen * abs(s_))
                loss = torch.stack(per, 1).min(1).values.mean()
            else:
                ly = F.cross_entropy(out_y.transpose(1, 2), label, weight=weights, ignore_index=-1,
                                     reduction="none", label_smoothing=.015)
                ls = F.cross_entropy(out_s.transpose(1, 2), subfield, ignore_index=-1, reduction="none")
                loss = ((ly + .25 * ls).sum(1) / (label >= 0).sum(1).clamp_min(4)).mean()
            if out_src is not None:
                target = family[i][:, None].expand(-1, mask.shape[1]).masked_fill(~mask, -1)
                loss = loss + F.cross_entropy(out_src.transpose(1, 2), target, ignore_index=-1)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.)
        optim.step()
        sched.step()
        if step % 1000 == 0 or step + 1 == a.steps:
            print(f"{fold}/{seed} step {step+1}, loss {loss.item():.4f}, {time.monotonic()-t0:.1f}s", flush=True)
            if not torch.isfinite(loss).item():
                raise RuntimeError("Nonfinite loss")
    z = predict(net, cal, dev, a.tta, a.pitch, a.pool)
    t = fit_temperature5(z, cal, a.pitch)
    transition = transitions([SimpleNamespace(rec=r, layer=r["y"], depth=r["depth"]) for r in fit], 16)
    with atomic(out / "net.pt") as f:
        torch.save({k: v.cpu() for k, v in net.state_dict().items()}, f)
    with atomic(out / "model.npz") as f:
        np.savez_compressed(f, transition=transition, temperature=t, features=channels, split=fold, seed=seed,
                            pitch=a.pitch, pool=a.pool)
    with atomic(out / "predictions.npz") as f:
        np.savez_compressed(f, z=predict(net, test, dev, a.tta, a.pitch, a.pool), ids=[r["key"] for r in test])
    files = ["net.pt", "model.npz", "predictions.npz"]
    if getattr(a, "units", False):
        # the same network on the same probes with their unit columns hidden: a new lab without a spike sort
        hidden = [dict(r, x=np.concatenate([np.asarray(r["x"])[..., :-5], np.zeros_like(np.asarray(r["x"])[..., -5:])], -1))
                  for r in test]
        with atomic(out / "predictions_nosort.npz") as f:
            np.savez_compressed(f, z=predict(net, hidden, dev, a.tta, a.pitch, a.pool), ids=[r["key"] for r in test])
        files.append("predictions_nosort.npz")
    cfg.update(state="complete", temperature=t, seconds=time.monotonic() - t0,
               artifacts={k: dict(sha256=digest(out / k), bytes=(out / k).stat().st_size) for k in files})
    write(out / "done.json", cfg)
    print("Done", fold, seed, "temperature", round(t, 3), "seconds", round(time.monotonic() - t0, 1), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--splits", nargs="+", default=[])
    p.add_argument("--seeds", nargs="+", type=int, default=[0, 1, 2])
    p.add_argument("--name", default="")
    p.add_argument("--base", default="depth1", help="v4 cohort arm whose rows are used")
    p.add_argument("--steps", type=int, default=1800)
    p.add_argument("--lr", type=float, default=.0012)
    p.add_argument("--batch", type=int, default=32)
    p.add_argument("--wd", type=float, default=.035)
    p.add_argument("--width", type=int, default=96)
    p.add_argument("--heads", type=int, default=4)
    p.add_argument("--layers", type=int, default=3)
    p.add_argument("--drop", type=float, default=.12)
    p.add_argument("--pnorm", choices=("none", "cat", "only"), default="none")
    p.add_argument("--stretch", type=float, default=0.)
    p.add_argument("--jitter", type=float, default=0.)
    p.add_argument("--stretchlo", type=float, default=0.,
                   help="with --stretch: scale drawn from 1 - stretchlo to 1 + stretch (oblique tracks thicken layers)")
    p.add_argument("--stretchp", type=float, default=1.,
                   help="with --stretch: share of training probes resampled; the rest keep scale 1")
    p.add_argument("--units", action="store_true",
                   help="spike-sorted units per row from the sources' published sorts (units5.py) as 5 extra columns")
    p.add_argument("--unitdrop", type=float, default=.5,
                   help="with --units: share of training probes shown without their unit columns")
    p.add_argument("--geoweight", nargs="+", default=[],
                   help='training records drawn more often by their labeled track shape (geom5.py), e.g. "long span:3"')
    p.add_argument("--mix", type=float, default=0.)
    p.add_argument("--dann", type=float, default=0.)
    p.add_argument("--mixalpha", type=float, default=.1)
    p.add_argument("--mixcross", action="store_true")
    p.add_argument("--dsu", type=float, default=0.)
    p.add_argument("--hmix", type=float, default=0., help="MixStyle on hidden tokens after the stem")
    p.add_argument("--tta", action="store_true")
    p.add_argument("--pitch", type=float, choices=(40., 20.), default=40., help="token pitch in um")
    p.add_argument("--pool", action="store_true", help="triangle-pool contacts within one pitch of a token")
    p.add_argument("--frame", choices=FRAMES, default="published", help="label frame (relabel5.py)")
    p.add_argument("--omit", nargs="*", default=[], help="sources left out of training (not of evaluation)")
    p.add_argument("--keepfrac", nargs="*", default=[],
                   help="learning curve: source:share (or IBL:share, ALLEN:share) of training mice kept, by hash")
    p.add_argument("--augtok", type=int, default=0,
                   help="training only: this many gain-and-noise changed copies of every record (augtok5.py)")
    p.add_argument("--augweight", type=float, default=.5, help="sampling weight of each augmented copy")
    p.add_argument("--spantok", type=int, default=0,
                   help="training only: this many random shorter spans of every record, features on the span alone")
    p.add_argument("--spanweight", type=float, default=.25, help="sampling weight of each span record")
    p.add_argument("--spanstore", default="spantok",
                   help="span store folder under SEXTON5_ROOT, built by spantok5.py --name (2026-12-24, s37)")
    p.add_argument("--clean", type=float, default=0.,
                   help="leave out training records whose labels sit more than this many um from their landmarks")
    p.add_argument("--tshift", nargs="*", default=[],
                   help="training labels of a source moved two-sidedly, source:ca1_um:dg_um (evaluation untouched)")
    p.add_argument("--flip", type=float, default=0.,
                   help="training only: probability that a probe is read from its other end (flip, flip_perm)")
    p.add_argument("--crop", type=float, default=0., help="probability of a random cut at each window edge")
    p.add_argument("--cropmax", type=float, default=600., help="largest cut at each edge, in um")
    p.add_argument("--repair", action="store_true",
                   help="replace dead rows (repair5.py) in every probe, for training and evaluation")
    p.add_argument("--vcfix", action="store_true",
                   help="Visual Coding raw records read in the right channel order (vcfix5.py), training and evaluation")
    p.add_argument("--parity", action="store_true",
                   help="20 um training records also read on the other half of their contacts (parity_copies)")
    p.add_argument("--dropband", nargs="*", type=int, default=[],
                   help="bands (0 delta ... 6 240-300 Hz) removed from every record, training and evaluation")
    p.add_argument("--dropfeat", nargs="*", type=int, default=[],
                   help="per-band feature positions (0-11) removed in every band, training and evaluation")
    p.add_argument("--banddrop", type=float, default=0.,
                   help="training only: probability that a sampled probe loses each band")
    p.add_argument("--retoken", default="",
                   choices=("", "state", "statecat", "state72", "statecat72", "statetheta72", "statequiet72"),
                   help="state: tokens of 24 high and 24 low theta/delta windows per record (retoken5.py); "
                        "statecat: the same windows with theta and quiet blocks as separate columns; "
                        "state72: 72 of each, the states alternating block by block; statetheta72, "
                        "statequiet72: only the 72 theta or only the 72 quiet windows of the state72 build")
    p.add_argument("--more", action="store_true",
                   help="the next 96 windows of each record (retoken5.py --mode next) added to its token")
    p.add_argument("--lshift", type=int, default=0, help="per-probe latent label shift, in tokens either way")
    p.add_argument("--lpen", type=float, default=.02, help="loss cost per token of latent shift")
    p.add_argument("--fewshot", type=int, default=0, help="labeled mice per held-out source")
    p.add_argument("--draw", type=int, default=0)
    p.add_argument("--fewweight", type=float, default=3.)
    p.add_argument("--pseudo", default="", help="arm(s) whose calls on the held-out inputs become labels")
    p.add_argument("--ptau", type=float, default=.7)
    p.add_argument("--pweight", type=float, default=1.)
    p.add_argument("--smoke", action="store_true")
    p.add_argument("--cpu", action="store_true", help="allow CPU training (fp32)")
    p.add_argument("--plan", default="", help="JSON list of {name, overrides}; rows load once")
    a = p.parse_args()
    signal.signal(signal.SIGUSR1, stop)
    signal.signal(signal.SIGTERM, stop)
    print("Device", torch.cuda.get_device_name() if torch.cuda.is_available() else "cpu")
    plan = json.loads(open(a.plan).read()) if a.plan else [dict(name=a.name)]
    cache = {}
    for item in plan:
        b = argparse.Namespace(**{**vars(a), **item})
        if not b.name.isalnum():
            p.error("Use an alphanumeric experiment name")
        if b.base not in cache:
            cache.clear()
            cache[b.base] = experiment(load(), b.base)
        print("Variant", b.name, settings(b), flush=True)
        base_rows = cache[b.base]
        if getattr(b, "vcfix", False):
            if (b.base, "vcfix") not in cache:
                from vcfix5 import apply_fix
                cache[(b.base, "vcfix")], nfix = apply_fix(cache[b.base])
                print("Visual Coding raw records re-read in channel order", nfix, flush=True)
            base_rows = cache[(b.base, "vcfix")]
        rt = getattr(b, "retoken", "")
        for mode in ([rt] if rt.startswith("state") else []) + (["next"] if getattr(b, "more", False) else []):
            ck = (b.base, bool(getattr(b, "vcfix", False)), getattr(b, "retoken", ""), mode)
            if ck not in cache:
                from retoken5 import apply_retoken
                cache[ck], counts = apply_retoken(base_rows, mode)
                print("Re-tokened", mode, counts, flush=True)
            base_rows = cache[ck]
        if getattr(b, "units", False):
            if rt.startswith("statecat"):
                p.error("--units does not combine with statecat tokens")
            ck = (b.base, bool(getattr(b, "vcfix", False)), rt, bool(getattr(b, "more", False)), "units")
            if ck not in cache:
                from units5 import apply_units
                cache[ck], counts = apply_units(base_rows)
                print("Unit columns added", counts, flush=True)
            base_rows = cache[ck]
        rows = frame(base_rows, b.frame)
        cols = feature_columns(getattr(b, "dropband", []), getattr(b, "dropfeat", []))
        if cols:
            rows = drop_features(rows, cols)
            print("Token columns removed", len(cols), cols, flush=True)
        if b.repair:
            from repair5 import repair_all
            rows, dead = repair_all(rows)
            print("Dead rows repaired", dict(dead), flush=True)
        for seed in b.seeds:
            for fold in b.splits:
                run(rows, fold, seed, b)
