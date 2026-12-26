"""Off-target stress test for the v5 decoder. Inference only; nothing is written under the v4 store.

The v4 offsite study: public IBL probes with fewer than ten hippocampal sites, whole 3.84 mm shanks
(store/offsite, store/offsite_map.json). On the probes whose labels hold no hippocampus, count the
probes on which a model calls any hippocampal layer (confidently: probability at least 0.5 on a good
contact) or a cell layer. v4 decoder against the order decoder at gains 0.5, 0.25, 0.1 and 0 (the v5
decoder), for v4 depth1, v5 mix10 and v4 shape.
"""
from collections import defaultdict
import hashlib

import numpy as np

import v5path
from v5path import OUT
from cohort import ROOT
from engine import CLASSES, Model, path
from features import N_FEATURES
from io4 import digest, read, write
from decode5 import decode

ARMS = {"v4 depth1": ROOT / "runs" / "depth1", "v5 mix10": OUT / "export" / "mix10", "v4 shape": ROOT / "runs" / "shape"}
HIP = np.arange(3, 14)
# The v4 decoder, the order decoder at three intermediate gains, and the v5 decoder (order, gain 0).
DECODERS = (("v4 decoder", 1., "scale"), ("order 0.5", .5, "order"), ("order 0.25", .25, "order"),
            ("order 0.1", .1, "order"), ("v5 decoder", 0., "order"))


def fold_of(subject, people):
    if subject in people:
        return people[subject]
    return int(hashlib.sha256(("fold|" + subject).encode()).hexdigest(), 16) % 5


def rows():
    ledger, study = read(ROOT / "offsite.json"), read(ROOT / "offsite_map.json")
    inv = read(ROOT / "inventory.json")
    people = {r["subject"]: r["fold"] for r in inv["rows"] if r["source"] in ("ibl", "ibl_agg")}
    out = []
    for p in study["plans"]:
        st = ledger["states"][p["uid"]]
        if st["state"] != "done":
            continue
        f = ROOT / "offsite" / (p["uid"] + ".npz")
        if f.is_symlink() or digest(f) != st["sha256"]:
            raise RuntimeError("Unverified outside sample")
        with np.load(f, allow_pickle=False) as z:
            x, bad = z["whole"].astype("f"), z["bad"].astype(bool)
        y = np.asarray(p["y"], int)
        if x.shape != (192, 109) or len(y) != 192 or not np.isfinite(x).all():
            raise ValueError("Invalid features")
        out.append(dict(uid=p["uid"], subject=p["subject"], fold=int(p.get("fold", fold_of(p["subject"], people))), x=x, bad=bad,
                        y=y, depth=np.arange(192, dtype="f") * 20))
    return out


class Bundle(Model):
    """engine.Model as the desktop's v4 engine loads it. The VACC mirror of engine.py predates the 24 spectral
    shape columns and refuses 109-feature bundles; the arithmetic of predict is the same for every width."""

    def __init__(self, file):
        with np.load(file, allow_pickle=False) as z:
            self.w = dict(z)
        self.channels = int(self.w["features"])
        self.arm = str(self.w.get("arm", "depth1"))
        if tuple(self.w["classes"]) != CLASSES or self.channels not in (N_FEATURES, N_FEATURES + 11, N_FEATURES + 24):
            raise ValueError("Incompatible bundle")
        self.split = str(self.w["split"])


def members(folder, split):
    runs = sorted(folder.glob(f"{split}_*/model.npz"))
    return [Bundle(f) for f in runs]


def score(r, p, pred):
    ok = r["y"] >= 0
    hip = np.isin(pred, HIP) & ok
    sure = hip & (p[np.arange(len(pred)), pred] >= .5) & ~r["bad"]
    return dict(false_hip=bool(hip.any()), false_confident_hip=bool(sure.any()),
                false_cell=bool((np.isin(pred, (4, 8)) & ok).any()), hip_contacts=int(hip.sum()),
                segments=1 + int((pred[1:] != pred[:-1]).sum()))


def main():
    data = rows()
    negative = [r for r in data if not np.isin(r["y"], HIP).any()]
    print("Probes", len(data), "negative", len(negative), "mice", len({r["subject"] for r in negative}), flush=True)
    result = {}
    for arm, folder in ARMS.items():
        for scheme in ("source", "folds"):
            cache, tally = {}, defaultdict(lambda: defaultdict(float))
            for r in negative:
                split = "ibl" if scheme == "source" else f"f{r['fold']}"
                if split not in cache:
                    cache[split] = members(folder, split)
                models = cache[split]
                if not models:
                    break
                p = np.mean([m.predict(r["x"][None, :, :m.channels], r["depth"], r["bad"])[0] for m in models], 0)
                t = models[0].w["transition"]
                for name, gain, mode in DECODERS:
                    pred = path(p, r["depth"], t) if gain == 1. else decode(p, r["depth"], t, gain, mode)
                    for k, v in score(r, p, pred).items():
                        tally[name][k] += v
            else:
                for name, s in tally.items():
                    s = {k: (int(v) if k != "segments" else round(v / len(negative), 2)) for k, v in s.items()}
                    result[f"{arm}|{scheme}|{name}"] = dict(s, probes=len(negative),
                                                            members=sorted({len(v) for v in cache.values()}))
                    print(f"{arm:10s} {scheme:7s} {name}: {s}", flush=True)
                write(OUT / "bench" / "offsite5.json", result)
                continue
            print(f"{arm:10s} {scheme:7s} no models for {split}", flush=True)
    write(OUT / "bench" / "offsite5.json", result)


if __name__ == "__main__":
    main()
