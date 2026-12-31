"""Paired comparisons on the fixed eight development families."""
from pathlib import Path
import gzip,json,sys
import numpy as np
from .score import DRAWS


def paired(rows,other,key):
    if set(rows)!=set(other):
        raise ValueError("unpaired families")
    gain={k:other[k]["values"][key]-rows[k]["values"][key] for k in rows
        if min(rows[k]["n"][key],other[k]["n"][key])>=64 and
        all(v[k]["values"][key] is not None for v in (rows,other))}
    a=np.array(list(gain.values()))
    ci=np.percentile(a[DRAWS].mean(1),[2.5,97.5]).tolist() if len(a)==8 else None
    return dict(n=len(gain),gain=float(a.mean()) if gain else None,ci=ci,
                minimum=min(gain.values()) if gain else None,
                worst=min(gain,key=gain.get) if gain else None)


def compare(candidate,controls):
    for k in ("stage","probe","script","measurement","training","domain","geometry"):
        if candidate["config"][k]!=controls["config"][k]:
            raise ValueError("incompatible evaluations")
    result={}
    for mode in ("fp32","srgb8"):
        rows={f:v["candidate"] for f,v in candidate["rows"][mode].items()}
        scores=controls["rows"][mode]
        keys=next(iter(rows.values()))["values"]
        result[mode]={}
        for name in next(iter(scores.values())):
            ref={f:v[name] for f,v in scores.items()}
            result[mode][name]={k:paired(rows,ref,k) for k in keys}
    return result


if __name__=="__main__":
    a,b,out=map(Path,sys.argv[1:])
    data=compare(*[json.loads(gzip.decompress(p.read_bytes())) for p in (a,b)])
    with out.open("xb") as f:
        f.write(gzip.compress(json.dumps(data,allow_nan=False).encode(),mtime=0))
