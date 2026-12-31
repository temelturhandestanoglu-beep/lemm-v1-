"""Full field development evaluation. A candidate can be scored without repeating controls."""
from pathlib import Path
import argparse,gzip,json
import numpy as np

from field import probe,stage
from . import train
import measure2 as m
import radiance
from identity import sha,encode
from game.proof import codes,floats

SEED=2027
DRAWS=np.random.default_rng(SEED).integers(8,size=(4000,8))


def convert(a,domain):
    if domain=="fp32":return a
    if domain=="srgb8":return floats(codes(a))
    raise ValueError("unknown signal format")


class Scene:
    """Reuse identical geometric warps, masks and surface ages for all models."""
    def __init__(self,d):
        self.d=d
        self.links=m._timeline(d)
        self.age,self.old=m._carry(d,self.links,True)
        if not np.array_equal(self.age,d["age"]):
            raise ValueError("age mismatch")
        lum=m._luma(d["t"])
        same=self.links[0]
        speed=np.linalg.norm(d["mv"],axis=-1)
        self.groups=dict(static=same&(speed<=.05),moving=same&(speed>.05),
              slow=same&(speed>.05)&(speed<=1),fast=same&(speed>1),
              new=(self.age==1)|(self.age==2),shadow=lum<.2,black=lum<.05,
              physical_shadow=d["shadow"],contact=d["contact"],
              bright=lum>.75,object=d["obj"],non_object=~d["obj"])
        self.groups.update({f"mat{i}":d["material"]==i for i in range(1,7)})
        if d["hud"].any():
            raise ValueError("field stage must be measured before HUD")

    def score(self,fn,domain):
        d=self.d
        x,x0=(convert(d[k],domain) for k in ("x","x0"))
        y,y0=(convert(fn(v),domain) for v in (x,x0))
        for z in (y,y0):
            if z.shape!=d["x"].shape or not np.isfinite(z).all() or z.max()>1 or z.min()<0:
                raise ValueError("invalid output")
        err=y-d["t"]
        lum=m._luma(err)
        lum_abs=abs(lum)
        mae=abs(err).mean(-1,dtype=float)
        texture=abs(lum-m._box(lum))
        chroma=abs(err-lum[...,None]).mean(-1,dtype=float)
        gradient=m._gradient(lum)
        clip=(y==0)|(y==1)
        metrics=dict(mae=mae,texture=texture,chroma=chroma,gradient=gradient,
                     effect=abs(y-x).mean(-1,dtype=float),
                     extra_clip_x=(clip&(x>0)&(x<1)).mean(-1),
                     clip=(clip&(d["t"]>0)&(d["t"]<1)).mean(-1))
        row={k:float(a.mean(dtype=float)) for k,a in metrics.items()}
        support={k:int(mae.size) for k in metrics}
        traces={}
        flick=m._temporal(traces,d,err,self.links,self.age)
        m._traces(traces,d,y,y0,self.age,self.old)
        for k in ("flicker","dark_flicker","surface_jump23"):
            row[k]=traces[k]
            support[k]=traces[k+"_n"]
        for a in ("1","2","3_6","7p"):
            for key in ("background","ghost","reverse"):
                stem=key+a
                for ext in (("",) if key=="background" else ("","_area","_p95")):
                    row[stem+ext]=traces[stem+ext]
                    support[stem+ext]=traces[stem+"_n"]
        for name,mask in self.groups.items():
            is_luma=name in ("shadow","black")
            key=name if is_luma else name+"_mae"
            row[key]=m._mean((lum_abs if is_luma else mae)[mask])
            support[key]=int(mask.sum())
            if name.startswith("mat"):
                for z,q in (("texture",texture),("chroma",chroma),("gradient",gradient),("flicker",flick)):
                    valid=mask&self.links[0] if z=="flicker" else mask
                    row[name+"_"+z]=m._mean(q[valid])
                    support[name+"_"+z]=int(valid.sum())
        row["balanced"]=float(np.mean([row[f"mat{i}_mae"] for i in range(1,7)]))
        support["balanced"]=min(support[f"mat{i}_mae"] for i in range(1,7))
        return dict(values=row,n=support)


def summary(rows):
    out={}
    for name in next(iter(rows.values())):
        report={}
        for k in next(iter(rows.values()))[name]["values"]:
            group={family:r[name]["values"][k] for family,r in rows.items()
                   if r[name]["n"][k]>=64 and r[name]["values"][k] is not None}
            v=np.array(list(group.values()))
            report[k]=dict(families=len(v),mean=float(v.mean()) if len(v) else None,
                           worst=max(group,key=group.get) if group else None,
                           p95=float(np.percentile(v,95)) if len(v) else None,
                           ci=np.percentile(v[DRAWS].mean(1),[2.5,97.5]).tolist() if len(v)==8 else None)
        out[name]=report
    return out


def evaluate(methods,ids,cache=None):
    train.setup()
    cfg=dict(methods=ids,stage=sha(stage.__file__),probe=sha(probe.__file__),
             script=sha(__file__),measurement=sha(m.__file__),training=sha(train.__file__),
             domain="field-dev",geometry=list(probe.FAMILIES["dev"]))
    scores={k:{} for k in ("fp32","srgb8")}
    for i,family in enumerate(probe.FAMILIES["dev"]):
        dest=cache/(family+".json.gz") if cache else None
        if dest and dest.exists():
            data=json.loads(gzip.decompress(dest.read_bytes()))
            if data["cfg"]!=cfg:
                raise ValueError("changed source, model or data")
            for k in scores:
                scores[k][family]=data[k]
            continue
        scene=Scene(stage.sequence("dev",i))
        data=dict(cfg=cfg)
        for k in scores:
            values={name:scene.score(fn,k) for name,fn in methods.items()}
            if "zero" in values and values["X"]!=values["zero"]:
                raise ValueError("zero net differs from input")
            data[k]=scores[k][family]=values
            print(family,k,flush=True)
        if dest:
            dest.parent.mkdir(parents=True,exist_ok=True)
            tmp=dest.with_suffix(".part")
            tmp.write_bytes(gzip.compress(encode(data),mtime=0))
            tmp.replace(dest)
    return dict(config=cfg,rows=scores,summary={k:summary(v) for k,v in scores.items()})


def evaluate_candidate(path):
    model=radiance.load(path)
    return evaluate({"candidate":lambda x:radiance.infer(model,x)},{"candidate":sha(path)})


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("out",type=Path)
    ap.add_argument("--cache",type=Path)
    ap.add_argument("--candidate",type=Path)
    args=ap.parse_args()
    if args.out.exists():raise FileExistsError(args.out)
    result=evaluate_candidate(args.candidate) if args.candidate else evaluate(*train.methods(),cache=args.cache)
    with args.out.open("xb") as f:
        f.write(gzip.compress(encode(result),mtime=0))
