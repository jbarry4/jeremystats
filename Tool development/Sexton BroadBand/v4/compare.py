"""Unadjusted two-sided sign-flip tests for paired development effects."""
from collections import defaultdict
import numpy as np


def signflip(delta):
    """A mouse is the exchange unit. Exhaustive up to 15 mice."""
    z=np.asarray(delta,dtype=float)
    if z.ndim!=1 or len(z)==0 or not np.isfinite(z).all():
        raise ValueError("Invalid paired differences")
    ref=abs(z.sum())-1.e-12
    if len(z)<=15:
        flips=((np.arange(1<<len(z))[:,None]>>np.arange(len(z)))&1)*2-1
        return float(np.mean(abs(flips@z)>=ref))
    rng=np.random.default_rng(20261222)
    extreme=0
    for _ in range(100):
        flips=rng.integers(0,2,size=(1000,len(z)),dtype=np.int8)*2-1
        extreme+=int((abs(flips@z)>=ref).sum())
    return (extreme+1)/100001


def paired(rows,field):
    diff=defaultdict(float)
    for r in rows:
        if "v3" in r:
            diff[r["mouse"]]+=r["v4"][field]-r["v3"][field]
    return signflip(list(diff.values()))


if __name__=="__main__":
    from cohort import ROOT
    from io4 import code,read,write,digest,quota
    from policy import MAIN
    print(quota())
    base=ROOT/"runs"/"depth1"
    out=dict(code=code(),results={},inputs={})
    for file in ("report_details.json","report_calibrated_details.json"):
        details=read(base/file)
        out["inputs"][file]=digest(base/file)
        groups={name:details[name] for name in ("ibl","allen")}
        folds=sum([details["f"+str(i)] for i in range(5)],[])
        for name,sources in (("full",MAIN[:2]),("lfp",MAIN[2:])):
            groups[name]=[r for r in folds if r["source"] in sources]
        out["results"][file]={name:{k:paired(rows,k) for k in ("within1","cell_recall")}
                              for name,rows in groups.items()}
    print(out["results"])
    write(base/"paired_tests.json",out)
