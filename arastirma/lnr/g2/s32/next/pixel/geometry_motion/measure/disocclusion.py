"""Public development only. Sweep visible surface support without label feedback."""
import argparse
from pathlib import Path
import numpy as np
import gmnet, gmbank, visibility
from identity import sha
from benefit import base
from scenarios import studio
from .inputs import previous


EPS=(.0075,.015,.03,.05,.08,.10,.125,.15,.175,.20,.25,.30)
VOTES=(.35,.50,.65)


def relative_motion(depth,v):
    """Orthographic dev control, no surface labels. Fit camera on distant rays."""
    n,h,w=depth.shape
    yy,xx=np.indices((h,w),dtype="d")
    flow=np.full_like(depth,np.nan)
    for k in range(n):
        valid=np.isfinite(v[k]).all(-1)&np.isfinite(depth[k])&(depth[k]>0)
        if valid.sum()<64:
            continue
        d=depth[k][valid]
        p=np.stack([xx[valid]/w,yy[valid]/h,d/d.mean()-1,np.ones_like(d)],axis=-1)
        target=v[k][valid]
        # Trim nearer rays once. IRLS then limits influence from dynamic parts.
        weight=(d>=np.quantile(d,.20)).astype("d")
        for _ in range(3):
            coeff=np.linalg.lstsq(p*weight[:,None],target*weight[:,None],rcond=.004)[0]
            err=np.linalg.norm(p@coeff-target,axis=-1)
            weight=(1.+np.square(err/.25))**(-.5)
        flow[k][valid]=err
    return flow


def hypothesis(geom):
    """Predict opening from expected Z, same-frame flow and previous D alone."""
    depth,v,prev,z=geom
    anchor=np.isfinite(z)&(z>0)&np.isfinite(v).all(-1)
    n,h,w=z.shape
    taps=[]
    support=0.
    for r,c,_,weight,blocked in gmnet.footprint(v,prev,z):
        old=prev[np.arange(n)[:,None,None],r,c]
        taps.append((weight,old,blocked))
        support=support+weight
    seen=anchor&(support>.5)
    slope=0.
    for i,j in ((1,0),(0,1)):
        # Use the smaller one-sided derivative to avoid flattening a silhouette.
        slope=slope+np.minimum(abs(gmnet.shift(z,i,j)-z),abs(gmnet.shift(z,-i,-j)-z))
    slope=np.nan_to_num(slope,nan=0.).clip(0,.025*np.nan_to_num(z))
    excess=relative_motion(depth,v)
    old=previous(excess)
    old[0]=np.nan
    frame=np.arange(n)[:,None,None]
    project=[]
    for r,c,same,w,_ in gmnet.footprint(v,prev,z):
        project.append((r,c,same))
    for speed in (.5,1.5):
        # Project the current independent motion support to the previous raster.
        # A vacated sample can be outside the current view, so prior motion of
        # the front surface is a separate control, not assumed available.
        occupancy=np.zeros_like(depth)
        for r,c,same in project:
            mask=(excess>speed)&(same>0)
            k,j,i=np.where(mask)
            np.add.at(occupancy,(k,r[mask],c[mask]),same[mask])
        score=temporal=0.
        for (r,c,_),(w,old_d,_) in zip(project,taps,strict=True):
            front=w*(old_d<z-(1.e-5+.03*z+slope))
            score=score+front*(occupancy[frame,r,c]>.10)
            temporal=temporal+front*((old[frame,r,c]>speed)|(occupancy[frame,r,c]>.10))
        for vote in (.35,.50):
            yield f"scatter-{speed:g}-{vote:g}",score>vote,seen
            yield f"scatter_prior-{speed:g}-{vote:g}",temporal>vote,seen
    for eps in EPS:
        tol=1.e-5+eps*z
        for comp in (False,True):
            threshold=z-(tol+slope if comp else tol)
            weight=sum(w*(old<threshold) for w,old,_ in taps)
            if not comp and eps==EPS[0] and not np.array_equal(weight,sum(b for _,_,b in taps)):
                raise ValueError("baseline inconsistency")
            for vote in VOTES:
                yield f"{eps:g}-{int(comp)}-{vote:g}",weight>vote,seen


def sample(domain,d,geom):
    depth,v,prev,z=geom
    if domain=="studio":
        n,h,w=depth.shape
        yy,xx=np.indices((h,w))
        qx,qy=xx+v[...,0],yy+v[...,1]
        ready=(qx>=0)&(qy>=0)&(qx<=w-1)&(qy<=h-1)
        hidden=(d["age"]==1)&ready
        # Geometric edge mask from independent object silhouettes. Does not
        # replace the legacy mixed mask for other domains.
        mixed=d["edge"]&ready
        fg=d["object"]
    else:
        ready=(~d["hud"])&(~d["cut"][:,None,None])&d["valid"]
        hidden=d["occluded"]&ready
        mixed=d["mixed"]&ready
        fg=d["obj"] if domain=="field" else d["id"]==(1 if domain=="light" else 7)
    moving=np.linalg.norm(v if domain=="studio" else d["mv"],axis=-1)>.05
    masks=dict(all=ready,static=ready&~moving,motion=ready&moving,mixed=mixed,interior=ready&~mixed)
    before_fg=np.zeros_like(ready)
    src=previous(fg)
    for j,i,_,w,_ in gmnet.footprint(v,prev,z):
        before_fg|=(w>0)&src[np.arange(len(v))[:,None,None],j,i]
    data={}
    for key,positive,observed in hypothesis(geom):
        meaningful=ready&positive&~hidden
        counts={k:visibility.confusion(mask,hidden,positive,observed) for k,mask in masks.items()}
        data[key]=dict(groups=counts,fp_mixed=int((meaningful&mixed).sum()),
                       fp_no_previous_card=int((meaningful&~before_fg).sum()),
                       fp_on_object=int((meaningful&fg).sum()),
                       fn_missing=int((ready&~positive&hidden&~observed).sum()))
    return data


def development():
    for kind,name,d,read in gmbank.timeline("dev"):
        yield kind,name,sample(kind,d,read())
    for i,name in enumerate(studio.FAMILIES):
        d=studio.scene(i)
        old=previous(d["d"])
        old[0]=np.nan
        yield "studio",name,sample("studio",d,(d["d"],d["v"],old,d["z"]))


def combine(rows,group):
    table=visibility.combine([r["groups"][group] for r in rows])
    rates=visibility.rates(table)
    passed=all(v is not None and (v<=.05 if name.startswith("false") else v>=.95)
               for name,v in rates.items())
    return dict(counts=table,rates=rates,passed=passed)


def summarize(rows):
    output={}
    for domain,family_rows in rows.items():
        case={}
        for key in next(iter(family_rows.values())):
            r=[v[key] for v in family_rows.values()]
            case[key]={k:combine(r,k) for k in r[0]["groups"]}
            case[key]["attribution"]={k:sum(v[k] for v in r)
                                      for k in r[0] if k!="groups"}
            # Variants share a lineage. Give the camera stops/families equal
            # weight after pooling counts from variants of a single lineage.
            unique={}
            for name,v in family_rows.items():
                family=name.rsplit("-",1)[0] if domain in ("light","ray") else name
                unique.setdefault(family,[]).append(v[key])
            family={k:combine(v,"all") for k,v in sorted(unique.items())}
            case[key]["family"]=family
            case[key]["balanced"]={}
            for name in case[key]["all"]["rates"]:
                values=[v["rates"][name] for v in family.values()]
                if None in values:
                    case[key]["balanced"][name]=None
                    continue
                ci=None
                if len(values)>=8:
                    draws=np.random.default_rng(2027).choice(values,(4000,len(values))).mean(1)
                    ci=np.percentile(draws,[2.5,97.5]).tolist()
                case[key]["balanced"][name]=dict(mean=float(np.mean(values)),ci=ci)
        output[domain]=case
    return output


def run():
    rows={}
    for domain,name,v in development():
        rows.setdefault(domain,{})[name]=v
        if len(rows[domain]) in (4,8):
            print(domain,len(rows[domain]),flush=True)
    summary=summarize(rows)
    keys=list(summary["ray"])
    # Exploratory maximin selection on public development groups. No candidate
    # changes here. No acceptance claim from a fitted development threshold.
    def score(domain,key):
        r=summary[domain][key]["balanced"]
        if r["precision"] is None or r["recall"] is None:
            return -1.
        return min(r["precision"]["mean"],r["recall"]["mean"])
    domains=("ray","light","field")
    fixed=[k for k in keys if not k.startswith("scatter")]
    picked=max(fixed,key=lambda k:min(score(d,k) for d in domains))
    spatial=max((k for k in keys if k.startswith("scatter-")),key=lambda k:min(score(d,k) for d in domains))
    stateful=max((k for k in keys if k.startswith("scatter_prior-")),key=lambda k:min(score(d,k) for d in domains))
    for domain in summary:
        best=max(keys,key=lambda k:score(domain,k))
        for key in ("0.0075-0-0.5","0.0075-1-0.5",picked,spatial,stateful,best):
            data=summary[domain][key]
            print(domain,key,{k:(round(v["mean"],6) if v else None) for k,v in data["balanced"].items()},
                  data["attribution"],flush=True)
    return dict(rows=rows,summary=summary,dev_only=True,picked=picked,spatial=spatial,stateful=stateful,
                source={Path(p).name:sha(p) for p in
                        (__file__,gmnet.__file__,gmbank.__file__,visibility.__file__,studio.__file__)})


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    base.save(p.parse_args().out,run())
