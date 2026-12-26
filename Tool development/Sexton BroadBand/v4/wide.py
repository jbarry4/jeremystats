"""One contiguous, awake Allen Visual Coding interval per eligible development probe.
Only store compact features and evaluation labels. No raw signal file or HTTP disk cache.
"""
import re
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen

import numpy as np
from scipy.signal import resample_poly

from cohort import ROOT, SRC
from features import block_features, GROUP, SAMPLES
from io4 import atomic, code, digest, quota, read, write
from policy import PIN, catalog, reject, frozen

N = GROUP*SAMPLES*2
URL = ("https://allen-brain-observatory.s3.us-west-2.amazonaws.com/"
       "visual-coding-neuropixels/raw-data/{}/{}/lfp_band.dat")
OFFSET = 600*2500
PIN_FULL = "4f081696d1b17b21955adb4fa1c42948fd180c23e0a378b44547a89022c5ffed"


def verified():
    inv, files = read(ROOT/"inventory.json"),read(ROOT/"full.json")
    if (inv["policy"]!=PIN or inv["rows"]!=catalog(SRC)[0] or files["policy"]!=PIN
            or digest(ROOT/"full.json")!=PIN_FULL):
        raise ValueError("Admission or full-shank mappings changed")
    approved = {r["unit"]:r for r in inv["rows"] if r["source"]=="allen_vc_raw"}
    rules = frozen()
    plans = {}
    for uid, p in files["plans"].items():
        file = SRC/"shards"/"allen_vc_raw"/uid/"meta.json"
        m = read(file)
        if (p["meta"]!=approved[uid]["meta"] or digest(file)!=p["meta"]
                or reject("allen_vc_raw",uid,m,rules) or not re.fullmatch(r"\d+_\d+",uid)):
            raise ValueError("Unapproved recording")
        url = URL.format(*uid.split("_"))
        if m["provenance"].get("lfp_url")!=url or m.get("nyquist_hz")!=1250:
            continue
        legacy = {s["axial_um"]:s["cols"] for s in m["spec"]["rows"]}
        overlap = [i for i,a in enumerate(p["axial"]) if a in legacy]
        if len(overlap)<6 or any(not set(p["cols"][i]).issubset(legacy[p["axial"][i]]) for i in overlap):
            raise ValueError("Incompatible channels")
        plans[uid] = dict(p, overlap=overlap, url=url, mouse=approved[uid]["mouse"],fold=approved[uid]["fold"])
    return plans


def take(url):
    start, end = 768*OFFSET, 768*(OFFSET+N)-1
    req = Request(url,headers={"Range":f"bytes={start}-{end}","Accept-Encoding":"identity"})
    with urlopen(req, timeout=45) as resp:
        cr = re.fullmatch(fr"bytes {start}-{end}/(\d+)",resp.headers.get("Content-Range",""))
        if resp.status!=206 or not cr or int(cr[1])<end+1+300*2500*768 or resp.url!=url:
            raise ValueError("Unverified range or wrong session duration")
        b = resp.read(end-start+1)
        if len(b)!=end-start+1:
            raise ValueError("Truncated range")
        return np.frombuffer(b,"<i2").reshape(-1,384)


def process(pair):
    uid,p = pair
    out = ROOT/"wide"/(uid+".npz")
    try:
        cols = np.array([[c[0],c[-1]] for c in p["cols"]])
        if cols.min()<0 or cols.max()>=384 or max(map(len,p["cols"]))>2:
            raise ValueError("Unexpected layout")
        for i in range(3):
            try:
                x = take(p["url"])
                break
            except OSError:
                if i==2:
                    raise
                time.sleep(2+i)
        uv = (x.T[cols[:,0]].astype("f")+x.T[cols[:,1]])*.0975
        uv = resample_poly(uv,1,2,axis=1).reshape(len(cols),GROUP,SAMPLES).transpose(1,0,2)
        rms = uv.std((0,2))
        bad = (rms<.1) | (rms>10*np.median(rms))
        a = np.asarray(p["axial"],"f")
        d = a[0]-a
        z = block_features(uv,d,bad,625)
        j = np.asarray(p["overlap"])
        crop = block_features(uv[:,j],d[j],bad[j],625)
        with atomic(out) as f:
            np.savez_compressed(f,x=z[None],bad=bad,depth=d,y=p["y"],j=j,crop=crop[None])
        return dict(state="done",sha256=digest(out),rows=len(a),old=len(j),bytes=768*N)
    except Exception as e:
        return dict(state="error",error=repr(e))


def main():
    print(quota())
    plans = verified()
    ledger = ROOT/"wide.json"
    trace = code()
    old = read(ledger) if ledger.exists() else {}
    version = {k:v for k,v in trace.items() if k in ("v4/wide.py","v4/features.py","v4/policy.py")}
    states = old.get("states",{}) if old.get("version")==version else {}
    rec = dict(states=states,version=version,policy=PIN,plan=PIN_FULL,code=trace,offset=OFFSET,complete=False)
    todo = []
    for uid, p in plans.items():
        s = states.get(uid,{})
        f = ROOT/"wide"/(uid+".npz")
        if s.get("state")!="done" or not f.exists() or digest(f)!=s["sha256"]:
            todo.append((uid,p))
    write(ledger,rec)
    print("Plans",len(plans),"pending",len(todo))
    with ThreadPoolExecutor(4) as pool:
        for i in range(0,len(todo),8):
            quota()
            for (uid,p),s in zip(todo[i:i+8],pool.map(process,todo[i:i+8])):
                s["attempts"] = states.get(uid,{}).get("attempts",0)+1
                states[uid]=s
                if s["state"]!="done":
                    print(uid,s)
            write(ledger,rec)
            n = sum(s["state"]=="done" for s in states.values())
            print(i,"done",n)
            if not n:
                raise RuntimeError("No valid responses")
    rec["complete"] = len(plans)>0 and all(states[u]["state"]=="done" for u in plans)
    write(ledger,rec)


if __name__=="__main__":
    main()
