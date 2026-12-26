"""Cross-check the independent conversion against released target coordinates.
Reads only eligible target columns. The table never supplies a coordinate to trajectory.py.
"""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pyarrow.parquet as pq

from anatomical import ATLAS,Atlas,BREGMA,ROOT
from io4 import HERE,read,digest,code,write
from policy import frozen,sha
from trajectory import geometry,PLAN,VOXELS


def main():
    _,denied,banned=frozen()
    raw=sys.stdin.buffer.read()
    if sha(raw)!=PLAN or digest(ROOT/ATLAS)!=VOXELS:
        raise ValueError("Unverified coordinate inputs")
    meta=json.loads(raw)["rows"]
    usable={uid:q[0] for uid,items in meta.items() if uid not in denied and ("ibl",uid) not in banned
            and len(q:=[m for m in items if m["provenance"]=="Micro-manipulator"])==1
            and 0<q[0]["depth"]<15000 and 0<=q[0]["theta"]<90}
    path=Path(r"E:\Sexton Data\raw\ibl\ephys_atlas_2026_W50\channels.pqt")
    g=pq.read_table(path,columns=["pid","channel","axial_um","x_target","y_target","z_target"],
                    filters=[("pid","in",list(usable))]).to_pandas().reset_index()
    atlas=Atlas(ROOT/ATLAS)
    values=[]
    for uid,chunk in g.groupby("pid"):
        try:
            pred=geometry(atlas,usable[uid],chunk.axial_um.to_numpy())
        except ValueError:
            continue
        ref=BREGMA+chunk[["y_target","z_target","x_target"]].to_numpy()*[-1.e6,-1.e6,1.e6]
        if not np.isfinite(ref).all():
            continue
        values.append(np.abs(pred-ref))
    delta=np.stack(values)
    extent=delta.max(axis=(1,2))
    out=dict(code=code(),metadata=PLAN,atlas=VOXELS,probes=len(values),
             max_um=np.quantile(extent,[0,.25,.50,.75,.9,.95,1]).tolist(),
             median_per_axis_um=np.median(delta,axis=(0,1)).tolist(),
             counts_below_um={str(k):int((extent<k).sum()) for k in (1,10,26,51,101,251)})
    print({k:v for k,v in out.items() if k not in ("metadata","code","atlas")})
    write(HERE/"results"/"frame_check.json",out)


if __name__=="__main__":
    main()
