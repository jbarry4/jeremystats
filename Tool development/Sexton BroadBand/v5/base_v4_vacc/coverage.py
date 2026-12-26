"""How quickly do calls settle and which mistakes do the visible review flags catch?"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from cohort import ROOT, load, split
from engine import Model, path
from features import FS, GROUP, SAMPLES
from io4 import quota, code, read, write, digest
from score import metrics, hit, per_probe

BASE = ROOT/"runs"/"depth1"


def evaluate(r, models):
    d, y = r["depth"], r["y"]
    steps = []
    for b in range(len(r["x"])):
        answers = [m.predict(r["x"][:b+1], d, r["bad"]) for m in models]
        p = np.mean([a[0] for a in answers], 0)
        labels = path(p, d, models[0].w["transition"])
        mass = p[np.arange(len(y)), labels]
        agree = np.mean([a[1] == labels for a in answers], 0)
        keep = (y>=0) & (mass >= .5) & (agree >= 2/3) & ~r["bad"]
        right = hit(labels,y,1)
        cell = np.isin(y, (4,8))
        steps.append((metrics(labels,y,d),
                      np.array([(y>=0).sum(), keep.sum(), (right & keep).sum(),
                                (right & (y>=0)).sum(), cell.sum(), (cell & keep).sum()])))
    return steps


def main():
    print("Quota", quota())
    rows = load()
    report = read(BASE/"report.json")
    out = dict(code=code(), report=digest(BASE/"report.json"), groups={})
    for name in ("ibl", "allen"):
        _, _, dev = split(rows, name)
        models = []
        for seed in range(3):
            folder = BASE/f"{name}_{seed}"
            if (digest(folder/"done.json")!=report["inputs"][folder.name]
                    or digest(folder/"model.npz")!=read(folder/"done.json")["artifacts"]["model.npz"]["sha256"]):
                raise ValueError("Model changed")
            models.append(Model(folder/"model.npz"))
        with ThreadPoolExecutor(2) as pool:
            table = list(pool.map(lambda r: evaluate(r, models), dev))
        times = []
        for i, batch in enumerate(zip(*table)):
            m = per_probe([a[0] for a in batch])
            total, keep, right, all_right, cell, cell_keep = np.stack([a[1] for a in batch]).sum(0).astype(float)
            times.append(dict(seconds=(i+1)*GROUP*SAMPLES/FS, probes=len(dev), scores=m,
                              contacts=int(total), unflagged=int(keep), covered=keep/total,
                              within1_kept=right/keep, within1_flagged=(all_right-right)/(total-keep),
                              cell_covered=cell_keep/cell, caught=1-(keep-right)/(total-all_right)))
        if abs(times[-1]["scores"]["within1"]-report["groups"][name+"_all"]["v4"]["within1"])>.001:
            raise RuntimeError("Replay and stored predictions differ")
        print(name, [(r["seconds"],r["scores"]["within1"],r["covered"],r["within1_kept"]) for r in times])
        out["groups"][name] = times
    write(BASE/"coverage.json",out)


if __name__ == "__main__":
    main()
