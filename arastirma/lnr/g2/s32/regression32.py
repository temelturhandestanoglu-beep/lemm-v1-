"""Read the previously seen ray2-1 set for regression only. No new holdout data."""
import argparse
import gzip
import json
from pathlib import Path
import numpy as np
import torch
import fast
import fit2
import identity
import light32
import measure2
import phase2
import scene2
import spatial

ROOT=identity.ROOT
OLD=ROOT/"evidence/exam"
DRAWS=np.random.default_rng(2027).integers(8,size=(4000,8))
KEYS=("mae texture gradient luma chroma shadow black black_shift clip extra_clip_x "
      "static_mae moving_mae slow_mae fast_mae new_mae contrast_mae "
      "hud_mae hud_masked_mae hud_ring_mae flicker dark_flicker surface_jump23").split()
KEYS += [f"mat{i}_{k}" for i in range(1,7) for k in ("mae","texture","chroma","flicker","gradient")]
for suffix in ("1","2","3_6","7p"):
    KEYS.append("background"+suffix)
    KEYS.extend(key+suffix+tail for key in ("ghost","reverse") for tail in ("","_p95","_area"))


def legacy(folder):
    folder=Path(folder)
    if folder.is_symlink() or (folder/"manifest.json").is_symlink():
        raise ValueError("Unexpected data path")
    if identity.read(folder/"manifest.json")!=identity.read(OLD/"manifest.json"):
        raise ValueError("Only the original ray2-1 manifest is admitted")
    return scene2.verify("exam",folder)


def models(names):
    def infer(m):
        return lambda x:spatial.predict(m,x)
    controls={"X":lambda x:x,"A1":phase2.a1}
    hashes={"A1":phase2.A1_ID}
    for k in ("refit","pixel"):
        m=fit2.make(k)
        src=ROOT/"models"/(k+".npz")
        m.load_state_dict({key:torch.from_numpy(a) for key,a in fit2.npz(src).items()})
        controls[k]=infer(m.eval())
        hashes[k]=identity.sha(src)
    path=ROOT/"models/fast.g2"
    controls["F"]=infer(fast.decode(path.read_bytes()))
    hashes["F"]=identity.sha(path)
    catalog=identity.read(identity.HERE/"models/catalog.json")
    requested=list(catalog) if names is None else list(names)
    for name in dict.fromkeys(["s32"]+requested):
        if name in controls:
            raise ValueError("Control name conflict")
        record,path=identity.candidate(name)
        b=path.read_bytes()
        if identity.digest(b)!=record["sha256"]:
            raise ValueError("Model changed during loading")
        hashes[name]=record["sha256"]
        controls[name]=infer(spatial.decode(b))
    return controls,hashes


def support(row,k):
    stem=k
    if k.startswith("mat") and not k.endswith("_flicker"):
        stem=k[:4]
    elif k.startswith(("ghost","reverse")):
        stem=k.removesuffix("_p95").removesuffix("_area")
    elif k.endswith("_mae") and k not in ("hud_mae","hud_masked_mae"):
        stem=k[:-4]
    n=int(row[stem+"_n"])
    return n//3 if k in ("clip","extra_clip_x") else n


def compare(candidate,reference):
    names=[k for k in reference if candidate[k] is not None and reference[k] is not None]
    if len(names)!=8:
        return dict(families=len(names),ci=None,improved=False,safe=False)
    d=np.array([reference[n]-candidate[n] for n in names])
    ci=np.percentile(d[DRAWS].mean(1),[2.5,97.5]).tolist()
    return dict(families=8,gain=float(d.mean()),ci=ci,worst=names[int(d.argmin())],
                worst_gain=float(d.min()),improved=ci[0]>.0001,safe=bool(d.min()>=-.001))


def summarize(rows,keys):
    out={}
    for name in next(iter(rows.values())):
        stats={}
        for k in keys:
            values={asset:r[name][k] if r[name]["support"][k]>=64 else None for asset,r in rows.items()}
            pairs={a:v for a,v in values.items() if v is not None}
            z=np.array(list(pairs.values()))
            stats[k]=dict(families=len(pairs),n=sum(rows[a][name]["support"][k] for a in pairs),
                          mean=float(z.mean()) if z.size else None,
                          p95=float(np.percentile(z,95)) if z.size else None,
                          worst=max(pairs,key=pairs.get) if pairs else None,
                          ci=np.percentile(z[DRAWS].mean(1),[2.5,97.5]).tolist() if z.size==8 else None)
            if k!="black_shift":
                for ref in ("X","refit","s32"):
                    if name!=ref:
                        stats[k][ref]=compare(values,{a:r[ref][k] if r[ref]["support"][k]>=64 else None
                                                       for a,r in rows.items()})
        out[name]=stats
    return out


def strata(error,visible,masks):
    result={}
    for name,m in masks.items():
        active=visible&m
        a=error[active]
        result[name]=dict(n=int(a.size),mean=float(a.mean()) if a.size else None,
                          p95=float(np.percentile(a,95)) if a.size else None,
                          contribution=float(a.sum()/visible.sum()) if a.size else None)
    return result


def spiral_masks(d,spec):
    # Strata are descriptive. Only the categories inside a given partition are disjoint.
    frame=np.arange(len(d["x"]))[:,None,None]
    time=dict(start=frame<=2,slow=(frame>=3)&(frame<=6),turn=(frame>=7)&(frame<=8),
              stop=(frame>=9)&(frame<=10),returning=(frame>=11)&(frame<=13),
              relight=np.isin(frame,[14,15,16,18]),flash=frame==17,smoke=frame==19,
              explosion=frame==20,injury=frame==21,blur=frame==22,cut=frame==23)
    scene=d["material"]>0
    luma=measure2._luma(d["x"])
    color=np.ptp(d["x"],axis=-1)>.12
    c,s,tx=(d["pose"][:,a,None,None].astype("d") for a in range(3))
    x=c*scene2.U-s*scene2.V+tx
    y=s*scene2.U+c*scene2.V
    shift=np.stack([scene2.wind(k)[m] for k,m in enumerate(d["material"])])
    u=np.clip(((x+24)%16-8-shift)/9.3,-1,1)
    v=((y+24)%24-12)/12
    radius=np.hypot(u,v)
    phase=12*radius+2*np.arctan2(v,u)
    spiral=scene&(radius>.2)&(abs(np.sin(phase))<.25)
    # Test the actual blocker volume against the five ray2 light directions.
    a=4.62+.041*(spec["seed"]%11)+.31*np.where(frame>=14,frame-13,0)
    z=(.8-d["depth"])/.042
    dist=(7-z)/(.84+.16*np.sin(.22*spec["seed"]))
    hit=np.zeros_like(scene)
    for dx,dy in ((0,0),(.19,.19),(-.19,.19),(.19,-.19),(-.19,-.19)):
        hit|=scene2.blocker(x+dist*(np.cos(a)+dx),y+dist*(np.sin(a)+dy),frame,spec)
    return dict(**time,**{f"mat{k}":d["material"]==k for k in range(7)},
           dark=luma<.05,mid=(luma>=.05)&(luma<.2),bright=luma>=.2,
           strong_color=color,weak_color=~color,spiral=spiral,other_relief=scene&~spiral,
           blocked=scene&hit,open=scene&~hit,prop=~scene)


def crop_input(spec,width,kind):
    if spec.get("split")!="dev" or spec not in light32.recipes("dev") or width not in (1920,2560):
        raise ValueError("Only Light32 development crops")
    if kind not in ("face","center"):
        raise ValueError("Unknown crop")
    objects=light32.objects(spec,0)
    cx,cy=objects[np.flatnonzero(objects[:,2]==1)[0],3:5] if kind=="face" else (0.,0.)
    a=light32.trace(spec,0,width=96,height=64,pitch=light32.W/width,cx=cx,cy=cy)
    return a[None,...,:3],a[None,...,3:6]


def native(methods):
    result={}
    for w in (1920,2560):
        rows={}
        for spec in light32.recipes("dev"):
            cases=[crop_input(spec,w,k) for k in ("face","center")]
            x,t=(np.concatenate(group) for group in zip(*cases))
            row={}
            for name,fn in methods.items():
                y=fn(x)
                e=y-t
                luma=measure2._luma(e)
                texture=abs(luma-measure2._box(luma))
                mask=np.zeros(luma.shape,bool)
                mask[:,8:-8,8:-8]=True
                n=int(mask[0].sum())
                row[name]=dict(mae=float(abs(e[mask]).mean()),texture=float(texture[mask].mean()),
                    face=float(abs(e[0][mask[0]]).mean()),center=float(abs(e[1][mask[1]]).mean()),
                    pixels=int(mask.size),support=dict(mae=2*n,texture=2*n,face=n,center=n))
            rows[spec["asset"]]=row
        result[str(w)]=dict(rows=rows,summary=summarize(rows,("mae","texture","face","center")))
    return result


def run(folder,names=None):
    torch.set_num_threads(1)
    paths=legacy(folder)
    methods,hashes=models(names)
    archive=json.loads(gzip.decompress((OLD/"rows.json.gz").read_bytes()))
    spiral={}
    rows={}
    worst_delta=0.
    spec=next(s for s in scene2.recipes("exam") if s["family"]=="spiral")
    for p in paths:
        d=fit2.npz(p)
        case={}
        if p.stem==spec["asset"]:
            masks=spiral_masks(d,spec)
        for name,fn in methods.items():
            y=fn(d["x"])
            score=measure2.score(d,y,fn(d["x0"]))
            if name in ("X","A1","F","refit","pixel","s32"):
                before=archive[p.stem]["raw" if name=="X" else name]
                for key in KEYS:
                    if (score[key] is None)!=(before[key] is None):
                        raise ValueError("Archived coverage mismatch")
                    if score[key] is not None:
                        worst_delta=max(worst_delta,abs(score[key]-before[key]))
                if worst_delta>1e-6:
                    raise ValueError("Mismatch with archived ray2 measurements")
            case[name]={k:score[k] for k in KEYS}
            case[name]["support"]={k:support(score,k) for k in KEYS}
            for key in ("ghost_decay","reverse_decay","ghost_decay_censored","reverse_decay_censored"):
                case[name][key]=score[key]
            case[name]["pixels"]=score["pixels"]
            case[name]["response"]={group:{term:score[group+"_"+term]
                for term in ("gain","energy","cos","orthogonal","effect_n","effect_coverage")}
                for group in ("moving","static","new","mat1","mat2","mat3","mat4","mat5","mat6")}
            if p.stem==spec["asset"]:
                err=abs(y.astype("d")-d["t"]).mean(-1)
                spiral[name]=strata(err,~d["hud"],masks)
        rows[p.stem]=case
    return dict(previously_seen=True,regression_only=True,precision="FP32",models=hashes,
                producer=light32.source(),script=identity.sha(__file__),
                archive_max_difference=worst_delta,legacy_sha=identity.sha(OLD/"manifest.json"),
                rows=rows,summary=summarize(rows,KEYS),spiral=spiral,native_light32_dev=native(methods))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("folder",type=Path)
    ap.add_argument("out",type=Path)
    ap.add_argument("--names",nargs="+")
    args=ap.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    result=run(args.folder,args.names)
    with args.out.open("xb") as f:
        f.write(gzip.compress(json.dumps(result,allow_nan=False).encode(),mtime=0))
