"""Repeatability, coverage, lighting separation and development controls."""
from pathlib import Path
import gzip,hashlib,json,sys
import numpy as np
from . import probe,stage,audit,detail


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def signature(d):
    h=hashlib.sha256()
    for key,v in sorted(d.items()):
        h.update(key.encode())
        h.update(v.dtype.str.encode())
        h.update(str(v.shape).encode())
        h.update(v.tobytes())
    return h.hexdigest()


def probes(split):
    if split not in ("train","dev"):
        raise ValueError("development diagnostics only")
    rows={}
    for i in range(8):
        spec=probe.recipe(split,i)
        r={"recipe":spec}
        for k in probe.KINDS:
            d=probe.pair(split,i,k)
            digest=signature(d)
            if digest!=signature(probe.pair(split,i,k)):
                raise ValueError("unstable pair")
            x,t=d["x"],d["t"]
            valid=d["mask"]
            dt=abs(t[0]-t[1])
            threshold=np.linalg.norm(dt,axis=-1)>=.01
            groups={}
            for j,material in enumerate(probe.MATERIALS,1):
                m=valid&(d["mat"][0]==j)
                groups[material]=dict(n=int(m.sum()),strong=int((m&threshold).sum()),
                                      delta=float(dt[m].mean()),gaps=int((m&d["gap"]).sum()))
            if not np.array_equal(x[0,30:58,30:58],x[1,30:58,30:58]):
                raise ValueError("local input changed")
            if (np.array_equal(*x)!=(k=="hidden") or np.array_equal(*t[:,valid])!=(k=="decoy")
                    or min(a["n"] for a in groups.values())<64):
                raise ValueError("control or coverage")
            r[k]=dict(sha=digest,repeat_max=0.,material=groups,
                      center_delta=float(dt[valid].mean()),n=int(valid.sum()))
        rows[spec["family"]]=r
    return rows


def intervention(index):
    baseline=stage.frame("dev",index,0)
    out={}
    for name in stage.SWITCHES:
        d=stage.frame("dev",index,0,set(stage.SWITCHES)-{name})
        if not np.array_equal(baseline["x"],d["x"]):
            raise ValueError("intervention changed primary input")
        delta=abs(baseline["t"]-d["t"])
        out[name]=dict(mae=float(delta.mean()),active=int((delta.max(-1)>1e-6).sum()))
    return out


def episode(index):
    import measure2
    d=stage.sequence("dev",index)
    src=signature(d)
    if src!=signature(stage.sequence("dev",index)):
        raise ValueError("unstable motion")
    score=measure2.score(d,d["x"],d["x0"])
    metrics=("mae","texture","shadow","dark_flicker","surface_jump23","ghost1","reverse1",
             "ghost2","ghost3_6","ghost7p","flicker","moving_mae","static_mae","slow_mae","fast_mae")
    by_motion={}
    for k in metrics:
        prefix=k.removesuffix("_mae")
        by_motion[k]=dict(value=score[k],n=score[prefix+"_n"])
    channels={}
    groups={"metal_sphere":d["metal"],"contact":d["contact"],"gap":d["gap"]}
    for j,material in enumerate(probe.MATERIALS,1):
        groups[material]=d["material"]==j
    for name,mask in groups.items():
        e=d["x"]-d["t"]
        channels[name]=dict(n=int(mask.sum()),mae=float(abs(e[mask]).mean()),
                            texture=float(abs(measure2._luma(e)-measure2._box(measure2._luma(e)))[mask].mean()))
    mean=float(np.mean([channels[k]["mae"] for k in probe.MATERIALS]))
    return dict(sha=src,repeat_max=0.,metrics=by_motion,groups=channels,balanced=mean,
                interventions=intervention(index),detail=detail.score(d,d["x"],"dev",index))


def controls():
    import spatial,torch
    torch.set_num_threads(1)
    root=Path(spatial.__file__).parent
    paths={"s32":root/"models/s32.g2","g32":root/"s32/models/g32.g2"}
    methods={"X":audit.evaluate(lambda x:x)}
    for name,path in paths.items():
        net=spatial.decode(path.read_bytes())
        methods[name]=audit.evaluate(lambda x:spatial.predict(net,x))
        methods[name]["sha"]=sha(path)
    return methods


def run(path):
    if path.exists():
        raise FileExistsError(path)
    sources={Path(m).name:sha(m) for m in (__file__,probe.__file__,stage.__file__,audit.__file__,detail.__file__)}
    result=dict(sources=sources,grid={s:probes(s) for s in ("train","dev")})
    result["motion"]={name:episode(i) for i,name in enumerate(probe.FAMILIES["dev"])}
    result["controls"]=controls()
    with path.open("xb") as f:
        f.write(gzip.compress(json.dumps(result,allow_nan=False,separators=(",",":")).encode(),mtime=0))


if __name__=="__main__":
    run(Path(sys.argv[1]))
