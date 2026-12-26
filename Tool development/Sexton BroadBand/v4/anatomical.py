"""A derived, coordinate-only copy of the Jarvis Allen and Seahorse class volumes.
Class 16 indicates an exterior point. Coordinates are CCF AP, DV, LR in micrometers.
"""
import argparse
import hashlib
import io
from pathlib import Path
import re
import subprocess

import numpy as np

from io4 import atomic,code,digest,read,write,HERE

BREGMA=np.array([5400.,332.,5739.])
ROOT=Path(r"E:\Sexton Data\v4\anatomy")
ATLAS="seahorse_v4.npz"


class Atlas:
    def __init__(self,file):
        with np.load(file,allow_pickle=False) as z:
            self.ccf=z["ccf"]
            self.planes=z["planes"]
            self.origin=z["origin"]
            if not np.array_equal(z["bregma"],BREGMA) or self.ccf.shape!=(528,320,456):
                raise ValueError("Unexpected atlas geometry")

    def classes(self,points):
        xyz=np.asarray(points,dtype="f")
        shape=xyz.shape[:-1]
        xyz=xyz.reshape(-1,3)
        if not np.isfinite(xyz).all():
            raise ValueError("Missing coordinate")
        i=np.rint(xyz/25).astype(np.int32)
        good=((i>=0)&(i<self.ccf.shape)).all(axis=1)
        a=np.full(len(i),16,np.uint8)
        a[good]=self.ccf[tuple(i[good].T)]
        j=np.empty_like(xyz)
        j[:,0]=xyz[:,0]
        j[:,1]=xyz[:,1]
        j[:,2]=np.abs(xyz[:,2]-5700)+5700
        j=np.rint((j-self.origin)/10).astype(np.int32)
        b=((j>=0)&(j<self.planes.shape)).all(axis=1)
        inside=np.flatnonzero(b)
        t=self.planes[tuple(j[inside].T)]
        use=t!=255
        a[inside[use]]=t[use]
        return a.reshape(shape)

    def top(self,ap,lr):
        x,y=round(ap/25),round(lr/25)
        if not (0<=x<528 and 0<=y<456):
            raise ValueError("Outside atlas")
        points=np.flatnonzero(self.ccf[x,:,y]!=16)
        if not len(points):
            raise ValueError("Outside atlas")
        return float(25*points[0])


def build():
    import policy
    from sexton import labels
    policy.frozen()
    model=labels.atlas()
    raw=model.A.ann
    coarse=np.where(model.ann_ids==0,16,model.coarse).astype(np.uint8)
    ccf=np.empty(raw.shape,np.uint8)
    for i in range(len(ccf)):
        ccf[i]=coarse[np.searchsorted(model.ann_ids,raw[i])]
    hi=np.where(model.h_lut>=0,model.h_lut,255).astype(np.uint8)
    planes=hi[model.H]
    data=io.BytesIO()
    np.savez_compressed(data,ccf=ccf,planes=planes,origin=model.h_origin,bregma=BREGMA)
    data.seek(0)
    atlas=Atlas(data)
    xyz=np.random.default_rng(2).uniform([0,0,0],[13175,7975,11375],size=(250000,3)).round(1)
    pred=atlas.classes(xyz)
    truth=model.classes_at(*xyz.astype("f").T)
    declared=model.A.ids_at(*xyz.astype("f").T)!=0
    if not np.array_equal(pred[declared],truth[declared]):
        raise RuntimeError("Class mismatch")
    print("Checked",declared.sum(),"in-brain coordinates")
    dst=ROOT/ATLAS
    with atomic(dst) as f:
        f.write(data.getvalue())
    write(HERE/"results"/"anatomy.json",dict(name=ATLAS,sha256=digest(dst),bytes=dst.stat().st_size,
            tested=int(declared.sum()),bregma=BREGMA.tolist(),build=digest(Path(__file__))))
    print(digest(dst),dst.stat().st_size)


def send(host,jarvis):
    if (not re.fullmatch(r"/[a-zA-Z0-9/_-]+/Jarvis_temp",jarvis)
            or not re.fullmatch(r"[a-zA-Z0-9_.]+@login\.vacc\.uvm\.edu",host)):
        raise ValueError("Expected VACC scratch")
    dst=ROOT/ATLAS
    sha=digest(dst)
    if read(HERE/"results"/"anatomy.json")["sha256"]!=sha:
        raise RuntimeError("Atlas changed")
    cmd=("set -eu; umask 077; cd "+jarvis+"/sexton_v4/store; "
         "used=$(mmlsquota -g pi-jbarry4 --block-size 1G gpfs3tmp | awk '/^gpfs3tmp /{print $3}'); "
         'test "$used" -lt 895; f=$(mktemp .ccf.XXXXXX); cat > "$f"; '
         'test $(sha256sum "$f" | cut -c1-64) = '+sha+'; mv -n "$f" '+ATLAS+'; '
         'test $(sha256sum '+ATLAS+' | cut -c1-64) = '+sha)
    with dst.open("rb") as stream:
        subprocess.run(["ssh","-o","BatchMode=yes","-o","IdentitiesOnly=yes","-i",
                         str(Path.home()/".ssh/id_ed25519"),host,cmd],stdin=stream,check=True)
    print("Atlas verified on VACC")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--host")
    p.add_argument("--jarvis")
    p.add_argument("--build",action="store_true")
    a=p.parse_args()
    if a.build:
        build()
    if a.host:
        send(a.host,a.jarvis)
