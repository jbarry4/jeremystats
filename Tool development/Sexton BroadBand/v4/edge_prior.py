"""Check whether a fixed shank index explains the apparent hit rate on paper landmarks."""
from collections import Counter,defaultdict
import numpy as np

from audit import bootstrap
from cohort import ROOT,load,experiment
from forecast import DEST
from io4 import code,digest,quota,write


def main():
    print(quota())
    records=[r for r in experiment(load(),"weak") if r["tier"]=="D" and 9 in r["y"]]
    bymouse=defaultdict(list)
    widths=Counter()
    refs=Counter()
    for r in records:
        n=len(r["y"])
        centers=np.flatnonzero(r["y"]==9)
        widths[n]+=1
        refs[(n,tuple((centers+1).tolist()))]+=1
        bymouse[r["mouse"]].append(np.array([np.min(abs(centers-k)) for k in [0,1,(n-1)//2,n-2,n-1]]))
    out=dict(code=code(),data=digest(ROOT/"aux.json"),count=len(records),mice=len(bymouse),
             widths=dict(widths),references={str(k):int(v) for k,v in refs.items()},fixed={})
    for j,name in enumerate(("first","second","middle","penultimate","last")):
        m=np.array([(np.stack(rows)[:,j]<=1).mean() for rows in bymouse.values()])
        a=np.array([v[j] for seq in bymouse.values() for v in seq])
        out["fixed"][name]=dict(within1=float(np.mean(a<=1)),exact=float(np.mean(a==0)),
                              mouse_rate=float(m.mean()),interval=bootstrap(m),median_rows=float(np.median(a)))
    print(out["fixed"])
    write(DEST/"edge_prior.json",out)


if __name__=="__main__":
    main()
