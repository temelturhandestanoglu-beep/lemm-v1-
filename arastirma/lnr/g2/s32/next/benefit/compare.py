"""Compare an independent LNG3 candidate to fixed and development-matched S32."""
from pathlib import Path
import argparse
import numpy as np
import torch

import fit2,identity,phase2,radiance,scene2
from identity import sha,digest,encode
from . import base,measure as m


def _gain(x,t,y):
    b=t-x
    return m.direction(y-x,b,(b*b).sum(-1)>=.01**2)["gain"]


def _dev(yfn,alpha=None):
    control=base.net("s32")
    results={}
    for path in scene2.verify("dev",base.RAY/"dev"):
        d=fit2.npz(path)
        mask=~d["hud"]
        for mode in m.MODES:
            x=m.code(d["x"],mode)
            s=control(x)
            y=m.code(yfn(x),mode)
            group=dict(S32=m.code(s,mode),Y=y)
            if alpha is not None:
                group["matched"]=base.mix(x,s,alpha,mode)
            results.setdefault(mode,{})[path.stem]={
                k:_gain(x[mask],d["t"][mask],v[mask]) for k,v in group.items()}
    return results


def _avg(rows,key):
    families={}
    for asset,d in rows.items():
        families.setdefault(asset.rsplit("-",1)[0],[]).append(d[key])
    return float(np.mean([np.mean(v) for v in families.values()]))


def align(s,y):
    if not np.isfinite([s,y]).all() or s==0:
        return None
    return float(np.clip(y/s,0,1))


def choose(fn):
    a=_dev(fn)
    alpha=align(_avg(a["fp32"],"S32"),_avg(a["fp32"],"Y"))
    if alpha is None:
        raise ValueError("undefined dev alpha")
    b=_dev(fn,alpha)
    result=dict(alpha=alpha,manifest=sha(base.RAY/"dev/manifest.json"),source="ray2-dev-fp32")
    for mode,rows in b.items():
        repeat=max(abs(_avg(rows,k)-_avg(a[mode],k)) for k in ("S32","Y"))
        tol=repeat+1e-6
        gains={k:_avg(rows,k) for k in ("S32","Y","matched")}
        result[mode]=dict(rows=rows,repeat=repeat,tolerance=tol,gains=gains,
                          equal=abs(gains["Y"]-gains["matched"])<=tol)
    return result


def halo(fn,alpha,mode):
    names,x,d=phase2._cases(36)
    # Same phase-zero probe as phase2.sweep. This probe omits its other 18 translations.
    x=m.code(np.pad(x,((0,0),(0,4),(0,4),(0,0)),mode="edge"),mode)
    s=base.net("s32")(x)
    output={k:base.mix(x,s,v,mode) for k,v in {**base.channels(),"matched":alpha}.items()}
    output.update(G32=m.code(base.net("g32")(x),mode),Y=m.code(fn(x),mode))
    records={}
    for k,z in output.items():
        rows=phase2._halos(z[:,6:30,6:30],x[:,6:30,6:30],d[:,6:30,6:30])
        records[k]=dict(rows=rows,bright=max(a[0] for a in rows),dark=max(a[1] for a in rows))
    return dict(cases=names,columns=phase2.ROW,models=records)


def pair_delta(rows,first,ref,key):
    a,b=(m.series(rows,name,key) for name in (first,ref))
    names=sorted(set(a)&set(b))
    diff=[a[f]-b[f] for f in names]
    res=m.stats(diff)
    res["worst"]=names[int(np.argmax(diff))] if diff else None
    return res


def evaluate(controls,fn,mode,alignment):
    alpha=alignment["alpha"]
    rows={}
    for name,(path,stored) in controls["files"].items():
        d=m.Scene(fit2.npz(path),mode)
        sy=fit2.npz(stored)
        match=d.score(base.mix(d.x,sy["y"],alpha,mode),base.mix(d.x0,sy["y0"],alpha,mode))
        pred=d.score(m.code(fn(d.x),mode),m.code(fn(d.x0),mode))
        rows[name]=dict(controls["rows"][name],matched=match,Y=pred)
    info=m.summary(rows)
    frozen=controls["frozen"]
    paired={name:{k:m.paired(rows,frozen,name,k) for k in frozen}
            for name in ("G32","Y","matched","alpha05","alpha25","alpha50","alpha75")}
    def equal(a,b):
        return a["n"]==8 and b["n"]==8 and abs(a["mean"]-b["mean"])<=alignment[mode]["tolerance"]
    g=lambda name:info[name]["direction"]["all"]["gain"]
    contrast={ref:{k:pair_delta(rows,"Y",ref,k) for k in frozen}
              for ref in ("X","S32","G32","matched")}
    return dict(rows=rows,summary=info,paired=paired,contrast=contrast,baseline=frozen,
           same_power=equal(g("Y"),g("matched")),repeat=controls["noise"])


def brief(data):
    if isinstance(data,(str,Path)):
        data=base.load(Path(data))
    result=dict(candidate=data["model"],alpha=data["alignment"]["alpha"])
    for key,v in data["sets"].items():
        y=v["summary"]["Y"]
        pair=v["paired"]["Y"]["all"]
        result[key]=dict(mae=y["values"]["all"]["mean"],K=pair["K"],
                margin90=pair["margin90"],loss=pair["loss"],gain=y["direction"]["all"]["gain"]["mean"],
                equivalent=v["same_power"],ghost1=y["values"]["ghost1"]["mean"],
                reverse1=y["values"]["reverse1"]["mean"])
    return result


def run(path):
    torch.set_num_threads(1)
    fixed=base.prepare()
    # Freeze the B groups before loading or scoring a candidate.
    model=radiance.load(path)
    fn=lambda x:radiance.infer(model,x)
    alignment=choose(fn)
    print("alpha",alignment["alpha"],flush=True)
    sets={}
    for key,controls in fixed.items():
        sets[key]=evaluate(controls,fn,key.rsplit("_",1)[1],alignment)
        print(key,sets[key]["paired"]["Y"]["all"]["K"],flush=True)
    return dict(model=sha(path),sources=dict(**base.model_id(),candidate_engine=sha(radiance.__file__),
             comparison=sha(__file__),halo=sha(phase2.__file__)),regression_only=True,alignment=alignment,
             halo={k:halo(fn,alignment["alpha"],k) for k in m.MODES},sets=sets)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("model",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    if args.out.exists():raise FileExistsError(args.out)
    result=run(args.model)
    base.save(args.out,result)
