"""Block-limited I/O on public Allen and IBL endpoints. Never fallback to a full recording."""
import tempfile
import json
import os
from pathlib import Path
import re
import threading
import time
from urllib.parse import urlsplit
import zlib

import numpy as np
import requests

from cohort import ROOT
from sexton.httpfile import HttpFile

HOSTS={"visual-behavior-neuropixels-data.s3.us-west-2.amazonaws.com",
       "allen-brain-observatory.s3.us-west-2.amazonaws.com",
       "ibl.flatironinstitute.org","ibl-brain-wide-map-public.s3.amazonaws.com"}
LOCAL=threading.local()
RATE=threading.Event()


class Absent(Exception):
    pass


def client():
    if not hasattr(LOCAL,"http"):
        LOCAL.http=requests.Session()
        LOCAL.http.headers.update({"User-Agent":"sexton-broadband/0.3","Accept-Encoding":"identity"})
    return LOCAL.http


def limited(url,a=None,b=None):
    """Read [a,b), or a bounded JSON/header object on the side. Reject 200 for any signal."""
    dest=urlsplit(url)
    if dest.scheme!="https" or dest.hostname not in HOSTS or dest.username:
        raise ValueError("Expected a registered public source")
    metadata=a is None and dest.path.endswith((".ch",".meta"))
    if not metadata and (a is None or b is None or not 0<=a<b or b-a>64*2**20):
        raise ValueError("Unbounded range")
    headers={} if metadata else {"Range":f"bytes={a}-{b-1}"}
    for attempt in range(6):
        if RATE.is_set():
            raise RuntimeError("Rate limited. Stop and wait.")
        try:
            with client().get(url,headers=headers,timeout=(10,60),stream=True,allow_redirects=False) as r:
                if r.status_code==429:
                    RATE.set()
                    raise RuntimeError("Rate limited")
                if r.status_code in (404,403):
                    raise Absent("No accessible public file")
                if r.status_code>=500:
                    r.raise_for_status()
                if metadata:
                    size=int(r.headers.get("Content-Length",-1))
                    if r.status_code!=200 or not 0<size<4*2**20:
                        raise ValueError("Unexpected metadata length or status")
                    expected=size
                else:
                    match=re.fullmatch(fr"bytes {a}-{b-1}/(\d+)",r.headers.get("Content-Range",""))
                    if r.status_code!=206 or not match:
                        raise ValueError("Range not honored")
                    size=int(match[1])
                    expected=b-a
                data=r.raw.read(expected)
                if len(data)==expected:
                    return data,size
        except (requests.RequestException,OSError):
            pass
        time.sleep(2**attempt)
    raise IOError("Short range or network timeout")


class Remote(HttpFile):
    def __init__(self,url):
        super().__init__(url,block=2**20,max_blocks=64,session=client())

    def _resolve(self):
        _,self.size=limited(self.url0,0,1)

    def read_range(self,a,b):
        if a>=b:
            return b""
        data,size=limited(self.url,int(a),int(b))
        if size!=self.size:
            raise RuntimeError("Input size changed")
        self.n_requests+=1
        self.n_bytes+=len(data)
        return data


def vb_read(p,start=600,duration=24.576):
    import h5py
    from sexton.sources.allen import _lfp_paths,VB,_fs_t0
    from sexton.nwb import NWB
    probe=p["uid"].split("_")[1]
    url=VB%(p["session"],probe)
    net=Remote(url)
    with h5py.File(net,"r") as f:
        nwb=NWB.__new__(NWB)
        nwb.h=f
        paths=_lfp_paths(nwb)
        if len(paths)!=1:
            raise ValueError("Unexpected number of LFP arrays")
        g=f[paths[0]]
        fs,_=_fs_t0(g)
        if abs(fs-1250)>1:
            raise ValueError("Unexpected VBN rate")
        el=np.array(g["electrodes"][()],int)
        valid=nwb.el_numeric("valid_data")
        ok=np.ones(len(el),bool) if valid is None else np.asarray(valid,bool)[el]
        chn=el
        for key in ("probe_channel_number","local_index","channel"):
            col=nwb.el_numeric(key)
            if col is not None:
                chn=np.asarray(col,int)[el]
                break
        index={int(c):i for i,c in enumerate(chn) if ok[i]}
        if len(index)!=sum(ok):
            raise ValueError("Nonunique channel map")
        cols=[[index[c] for c in row if c in index] for row in p["cols"]]
        j=np.array([i for i,row in enumerate(cols) if row],int)
        raw=g["data"]
        a=round(start*fs)
        b=a+round(duration*1250)
        if b+round(300*fs)>raw.shape[0]:
            raise Absent("Insufficient awake duration")
        factor=float(raw.attrs.get("conversion",1.))
        x=np.asarray(raw[a:b],np.float32)
        scale=1.e6*factor
        uv=np.stack([x[:,cols[i]].mean(axis=1) for i in j])*scale
    return uv,j,net.n_bytes,fs


def ibl_urls(p,m):
    # ONE is the project's existing public metadata client. No raw-data loader is used.
    from sexton.sources import ibl
    from sexton import cfg
    cfg.TMP=str(ROOT/"ibl_metadata")
    if p["existing"]:
        eid=m["provenance"]["eid"]
        probe=m["provenance"]["probe"]
        if m["provenance"]["pid"]!=p["uid"]:
            raise ValueError("Inconsistent insertion")
    else:
        eid,probe=ibl.one().pid2eid(p["uid"])
    if str(eid)!=p["session"] or not probe:
        raise ValueError("Wrong IBL session")
    urls=ibl._urls(str(eid),probe)
    keys={}
    for suffix in ("ch","meta","cbin"):
        vals=[v for k,v in urls.items() if ".lf." in k and k.endswith("."+suffix)]
        if len(vals)!=1:
            raise Absent("No unique LF metadata or signal")
        keys[suffix]=vals[0]
        if "/"+probe+"/" not in keys[suffix]:
            raise ValueError("Probe mismatch")
    return keys


def ibl_read(p,m,start=600,duration=24.576):
    from spikeglx import read_meta_data,_conversion_sample2v_from_meta
    urls=ibl_urls(p,m)
    meta=limited(urls["meta"])[0]
    ch=json.loads(limited(urls["ch"])[0])
    # Linux anonymous memory file lets the project SpikeGLX parser read headers without a disk file.
    with tempfile.TemporaryFile(dir="/dev/shm") as header_buffer:
        header_buffer.write(meta)
        header_buffer.flush()
        header=read_meta_data(Path("/proc/self/fd")/str(header_buffer.fileno()))
    gains=_conversion_sample2v_from_meta(header)
    conv=np.asarray(gains.get("lf",gains.get("ap")),dtype=np.float32)*1.e6
    fs=float(ch["sample_rate"])
    if not 2499<fs<2501 or int(ch["n_channels"]) not in (384,385) or not 384<=len(conv)<=385:
        raise ValueError("Unsupported LF layout")
    if ch["algorithm"]!="zlib" or np.dtype(ch["dtype"])!=np.dtype("<i2"):
        raise ValueError("Unsupported compression")
    bounds=np.array(ch["chunk_bounds"],dtype=int)
    offsets=np.array(ch["chunk_offsets"],dtype=int)
    a=round(start*fs)
    b=a+round(duration*2500)
    if bounds[-1]<b+round(300*fs):
        raise Absent("Insufficient awake duration")
    lo=bounds.searchsorted(a,side="right")-1
    hi=bounds.searchsorted(b,side="left")
    buf=limited(urls["cbin"],int(offsets[lo]),int(offsets[hi]))[0]
    pieces=[]
    for i in range(lo,hi):
        block=buf[offsets[i]-offsets[lo]:offsets[i+1]-offsets[lo]]
        z=np.frombuffer(zlib.decompress(block),dtype="<i2")
        shape=(bounds[i+1]-bounds[i],ch["n_channels"])
        y=z.reshape(shape,order=ch["chunk_order"])
        if ch["do_spatial_diff"]:
            y=np.cumsum(y,axis=1,dtype="int16")
        if ch["do_time_diff"]:
            y=np.cumsum(y,axis=0,dtype="int16")
        pieces.append(y)
    raw=np.concatenate(pieces)[a-bounds[lo]:b-bounds[lo]]
    cols=np.array([[c[0],c[-1]] for c in p["cols"]])
    left,right=cols.T
    uv=(raw.T[left]*conv[left,None]+raw.T[right]*conv[right,None])*.5
    return uv,np.arange(len(cols)),len(buf),fs
