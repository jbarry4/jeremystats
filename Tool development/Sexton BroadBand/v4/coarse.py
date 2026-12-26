"""Independent hypothesis review for probes with only a known broad region.
No generated contact is admitted to a training label file or used as anatomical truth.
"""
from collections import Counter,defaultdict
from pathlib import Path

import numpy as np
import torch

from cohort import ROOT,SRC,load,experiment
from forecast import load_models,cache
from io4 import digest,read,write,code,quota
from policy import IBL,ALLEN


def layouts(seq):
    counts=Counter()
    for r in seq:
        d=r["depth"]
        m=read(SRC/"shards"/r["source"]/r["unit"]/"meta.json")["spec"]
        counts[(r["source"],m["dandiset"],m.get("geometry","unspecified"),
                len(d),round(np.median(np.diff(d)),2),int(d[-1]-d[0]))]+=1
    return counts


def main():
    print(quota())
    torch.set_num_threads(2)
    base=load()
    weak=[r for r in experiment(base,"weak") if r["tier"]=="D"]
    if {r["mouse"] for r in weak}&{r["mouse"] for r in base}:
        raise RuntimeError("Mouse overlap")
    print("Eligible",len(weak),"mice",len({r["mouse"] for r in weak}))
    print("Layouts",layouts(weak).most_common(25))
    for arm in ("terrain","depth1"):
        # Each new mouse is assigned consistently to the same fold. Neither model trained on tier D.
        for fold in range(5):
            name="f"+str(fold)
            seq=[r for r in weak if r["fold"]==fold]
            models,ids=load_models(arm,name)
            values=cache(arm,name,seq,models,ids,"coarse")
            print(arm,name,len(values))


if __name__=="__main__":
    main()
