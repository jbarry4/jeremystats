"""Fresh IBL sessions with fewer than ten HPF sites on every probe.
Inference-only. No pilot or final case from this population teaches a model.
"""
from collections import Counter
import argparse
import hashlib
import os
import re
import signal
import time
import traceback

import numpy as np
from scipy.signal import resample_poly

from cohort import ROOT,SRC
from features import SAMPLES,GROUP,block_features
from field import MAP
from io4 import code,digest,read,write,atomic,quota
from policy import PIN,catalog,frozen,legacy
from rangeio import ibl_read,Absent
from spectra import contrast

PIN_OFFSITE="259f93a8a232bccc5ade349b7fcf3c515fbbdb23c7141d5e26e71de715d56b56"
LEDGER=ROOT/"offsite.json"
OUT=ROOT/"offsite"
STOP=False


def allowed():
    if digest(ROOT/"offsite_map.json")!=PIN_OFFSITE or digest(ROOT/"mappings.json")!=MAP:
        raise RuntimeError("Study changed")
    study=read(ROOT/"offsite_map.json")
    inv=read(ROOT/"inventory.json")
    if inv["rows"]!=catalog(SRC)[0] or study["policy"]!=PIN or inv["policy"]!=PIN:
        raise RuntimeError("Admission changed")
    test,sealed,ban=frozen()
    denied={s.split("/")[-1] for s in test if s.startswith("ibl/")}
    earlier=[r for r in read(ROOT/"mappings.json")["plans"] if r["source"]=="ibl"]
    sessions={p["session"] for p in earlier}
    seen={p["uid"] for p in earlier}|{r["unit"] for r in inv["rows"]}
    people={r["subject"]:r["fold"] for r in inv["rows"] if r["source"] in ("ibl","ibl_agg")}
    eligible={}
    for p in study["plans"]:
        uid=p["uid"]
        s=p["subject"]
        if (s in test or s.split("/")[-1] in denied or len(s.split("/"))!=3 or not s.startswith("ibl/")
                or uid in sealed or ("ibl",uid) in ban or (SRC/"quarantine"/"ibl"/uid).exists()
                or uid in seen or uid in eligible or p["session"] in sessions or p["source"]!="ibl"
                or p["existing"] or not 0<=p["n_hpf"]<10 or p["qc"] not in ("PASS","WARNING")
                or not re.fullmatch(r"_iblrig_tasks_ephysChoiceWorld[.0-9]*",p["task"])
                or p["project"]!="ibl_neuropixel_brainwide_01" or not re.fullmatch(r"[a-f0-9-]{36}",uid)
                or not np.array_equal(np.sort(np.ravel(p["cols"])),np.arange(384))
                or not np.all(np.diff(p["axial"])==-20) or len(p["y"])!=192):
            raise RuntimeError("Ineligible session")
        legacy.check_allowed("ibl",uid,"train")
        eligible[uid]=dict(p,new_mouse=s not in people,fold=people.get(s,legacy.mouse_fold(s)))
    return eligible


def summarize(p,uv):
    # Compute the fully blind view first, with no access to the supplied brain mask.
    if uv.shape!=(192,2*GROUP*SAMPLES) or not np.isfinite(uv).all():
        raise ValueError("Unexpected voltage block")
    x=resample_poly(uv,1,2,axis=1)
    scale=x.std(1)
    if not .1<np.median(scale)<5000:
        raise ValueError("Scale")
    bad=(scale<.1)|(scale>10*np.median(scale))|(np.abs(x).max(1)>50000)
    d=np.arange(192,dtype="f")*20
    windows=x.reshape(192,GROUP,SAMPLES).transpose(1,0,2)
    def features(j):
        block=windows[:,j]
        depth=d[j]-d[j[0]]
        y=block_features(block,depth,bad[j],625)
        z=contrast(block,depth,bad[j],625)
        return np.column_stack([y,z]).astype("e")
    all_sites=features(np.arange(192))
    # Save only per-contact statistics for analyzing the surface transition.
    diff=np.std(np.diff(x,axis=0),axis=1)
    temporal=np.std(np.diff(x,axis=1),axis=1)
    inside=np.flatnonzero(np.asarray(p["y"])>=0)
    if (~bad[inside]).sum()<6:
        raise Absent("Too few valid contacts")
    envelope=features(inside) if np.diff(d[inside]).max()<=240 else None
    return dict(whole=all_sites,mask=inside,bad=bad,voltage_rms=scale,adjacent_rms=diff,
                temporal_rms=temporal,**({"inside":envelope} if envelope is not None else {}))


def one(p):
    t=time.time()
    try:
        # Verified eid/probe from the released BWM metadata, checked again by the public client.
        from sexton.sources import ibl
        from sexton import cfg
        cfg.TMP=str(ROOT/"ibl_metadata")
        eid,probe=ibl.one().pid2eid(p["uid"])
        if not eid or not probe:
            raise Absent("Public insertion unavailable")
        if str(eid)!=p["session"] or probe!=p["probe"]:
            raise ValueError("Session mismatch")
        # Use the already-verified session. The metadata query above serves as provenance.
        ref=dict(provenance=dict(eid=str(eid),probe=probe,pid=p["uid"]))
        uv,j,size,fs=ibl_read(dict(p,existing=True),ref,start=600)
        if not np.array_equal(j,np.arange(192)):
            raise RuntimeError("Columns changed")
        values=summarize(p,uv)
        dst=OUT/(p["uid"]+".npz")
        with atomic(dst) as stream:
            np.savez_compressed(stream,**values)
        return dict(state="done",sha256=digest(dst),bytes=dst.stat().st_size,streamed=size,
                    inside=len(values["mask"]),seconds=time.time()-t,fs=fs)
    except Absent as e:
        return dict(state="absent",reason=str(e))
    except Exception as e:
        k=traceback.extract_tb(e.__traceback__)[-1]
        return dict(state="error",reason=type(e).__name__,site=os.path.basename(k.filename)+":"+str(k.lineno),
               limited="rate limit" in str(e).lower() or getattr(getattr(e,"response",None),"status_code",None)==429)


def stop(*_):
    global STOP
    STOP=True


def main():
    print(quota())
    signal.signal(signal.SIGUSR1,stop)
    signal.signal(signal.SIGTERM,stop)
    cases=allowed()
    print("Candidate probes",len(cases),"new mice",len({r["subject"] for r in cases.values() if r["new_mouse"]}))
    trace=code()
    version={k:v for k,v in trace.items() if k in ("v4/"+name+".py" for name in
                       ("policy","offsite","spectra","features","rangeio","offsite_map"))}
    old=read(LEDGER) if LEDGER.exists() else {}
    if old and (old["version"]!=version or old["map"]!=PIN_OFFSITE):
        raise ValueError("Study inputs changed")
    states=old.get("states",{})
    doc=dict(code=trace,version=version,map=PIN_OFFSITE,states=states,complete=False)
    consecutive=0
    for k in sorted(cases,key=lambda k:hashlib.sha256(k.encode()).digest()):
        if STOP:
            raise SystemExit(75)
        state=states.get(k,{})
        file=OUT/(k+".npz")
        if state.get("state")=="absent" or (state.get("state")=="done" and file.is_file() and digest(file)==state["sha256"]):
            continue
        if len(states)%8==0:
            print(len(states),Counter(r["state"] for r in states.values()),"usage",quota())
        a=one(cases[k])
        states[k]=dict(a,attempts=state.get("attempts",0)+1)
        write(LEDGER,doc)
        if a["state"]=="error":
            print(k[:8],a)
            consecutive+=1
        else:
            consecutive=0
        if a.get("limited") or consecutive>=3:
            raise RuntimeError("Stopped for host limits or repeated failures")
        time.sleep(.6)
    doc["complete"]=len(cases)==len(states) and not any(v["state"]=="error" for v in states.values())
    write(LEDGER,doc)
    print("Done",Counter(v["state"] for v in states.values()))


if __name__=="__main__":
    main()
