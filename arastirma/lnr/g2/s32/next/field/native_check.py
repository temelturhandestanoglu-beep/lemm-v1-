"""Stream native development frames. No image or cache files."""
from pathlib import Path
import hashlib
import json
import sys
import numpy as np
from . import stage,probe


def full(index,width,rows=16):
    hashes={key:hashlib.sha256() for key in ("x","t","x0","t0","id")}
    sums=np.zeros(7)
    counts=np.zeros(7,dtype=int)
    n=0
    for j,d in stage.native("dev",index,width,rows=rows):
        if j*width!=n:
            raise ValueError("dropped rows")
        for key,h in hashes.items():
            a=d[key]
            if key!="id" and (not np.isfinite(a).all() or a.min()<0 or a.max()>1):
                raise ValueError("invalid native output")
            h.update(a.tobytes())
        err=abs(d["x"]-d["t"]).mean(-1,dtype=float)
        mat=d["material"].ravel()
        counts+=np.bincount(mat,minlength=7)
        sums+=np.bincount(mat,weights=err.ravel(),minlength=7)
        n+=err.size
    if counts.min()<64 or n!=width*width*9//16:
        raise ValueError("missing coverage")
    return dict(width=width,height=width*9//16,n=n,counts=counts.tolist(),all=float(sums.sum()/n),
                material=(sums/counts).tolist(),balanced=float((sums/counts)[1:].mean()),
                sha={k:h.hexdigest() for k,h in hashes.items()})


def verify(index,width):
    a=full(index,width)
    b=full(index,width,rows=13)
    if a["sha"]!=b["sha"]:
        raise ValueError("native strip replay changed rendered bytes")
    a["repeat_max"]=0.
    return a


def run(folder,indices):
    folder.mkdir(exist_ok=True)
    code={Path(m.__file__).name:hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest() for m in (probe,stage)}
    for i in indices:
        spec=probe.recipe("dev",i)
        for w in (1920,2560):
            dest=folder/f"native-{i}-{w}.json"
            if dest.exists():
                rec=json.loads(dest.read_bytes())
                if rec["code"]!=code or rec["spec"]!=spec or rec["result"]["width"]!=w:
                    raise ValueError("stale native record")
                continue
            result=verify(i,w)
            tmp=dest.with_suffix(".part")
            tmp.write_text(json.dumps(dict(code=code,spec=spec,result=result),allow_nan=False)+"\n")
            tmp.replace(dest)
            print(i,w,result["all"],result["balanced"],flush=True)


if __name__=="__main__":
    run(Path(sys.argv[1]),[int(v) for v in sys.argv[2:]] or list(range(8)))
