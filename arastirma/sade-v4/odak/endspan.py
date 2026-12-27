"""3,00. X ve P sabitken Q'nun tek kanalında uçlar arasındaki aşımı ölç."""
from pathlib import Path
import hashlib
import json
import os
import runpy
import sys
for var in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[var]="1"
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
sys.dont_write_bytecode=True
import numpy as np

D=Path(__file__).resolve().parent
OUT=D/"evidence/endspan.json"
PLAN="a7a873176829e71c4aec1aaef71fe7c267d0c650765da4fba5aeb6a39e4be099"
X={"dark":[(8,8,8),(6,15,24),(26,12,5),(18,28,10)],
   "bright":[(247,247,247),(229,241,250),(250,231,213),(224,248,211)]}
DIRECTIONS=[((1,1,1),(1,1,1)),((-1,-1,-1),(-1,-1,-1)),((1,-1,0),(-1,0,1)),((0,1,-1),(1,-1,0))]
SCALES=(2,12,26)
NAMES=("V3","shield","hazel","aspen","olive","plum")
EPS=1.e-10
CAPS=("anchor","max_deviation","span","peak","rgb_peak","stable_peak","stable_rgb_peak")


def pins():
    files=("ENDSPAN-PLAN.md","endspan.py","test_endspan.py","../koruma/quiet/quiet.py",
           "../eksen/axis.py","../omuz/candidates.py","../eksen/evidence/fit.json","../eksen/evidence/joint.json",
           "boughmodel.py","boughplan.py","orchardmodel.py","orchardplan.py","rgbprojection.py",
           "evidence/boughfit.json","evidence/branchfit.json","evidence/regiontail.json","supportmodel.py",
           "supportplan.py","evidence/supportfit.json","bandbasis.py","nullplan.py","evidence/sensitivity.json",
           "echomodel.py","evidence/gradweights.json","evidence/weights.json")
    result={f:hashlib.sha256((D/f).read_bytes()).hexdigest()for f in files}
    assert result["ENDSPAN-PLAN.md"]==PLAN
    return result


def paths():
    rows=[]
    for group,points in X.items():
        for x in points:
            for scale in SCALES:
                for i,(a,b) in enumerate(DIRECTIONS):
                    p=np.clip(x+scale*np.array(a),0,255)
                    q=np.clip(p+scale*np.array(b),0,255)
                    for channel in range(3):
                        rows.append(dict(group=group,x=list(x),p=p.tolist(),q=q.tolist(),scale=scale,
                                         pattern=i,axis=channel,anchor=int(q[channel])))
    assert len(rows)==288
    x,p,q=[np.repeat(np.array([r[k]for r in rows])[:,None,:],256,axis=1)for k in ("x","p","q")]
    for index,r in enumerate(rows):q[index,:,r["axis"]]=np.arange(256)
    return rows,tuple(t/255. for t in (x,p,q))


def candidate_outputs(x,p,q):
    # Düz komşuluk. Eksen'deki destek ve komşu ortalamaları doğrudan hesaplanabilir.
    axis=runpy.run_path(str(D.parent/"eksen/axis.py"))
    y=axis["pic"](x,p,q,p-x,x,second=np.zeros_like(x[...,:1]))["shield"]
    outputs={"shield":y}
    for module,names in (("bough",("hazel","aspen")),("orchard",("olive","plum"))):
        pic=runpy.run_path(str(D/(module+"model.py")))["pic"]
        batch=pic(x,p,q,slot=0,past=None,age=0.,gap=0.,usable=True)
        outputs.update({n:batch[n]for n in names})
    return outputs


def separate_v3(x,p,q):
    # Yalnız orta satırı tutarak farklı yolların X komşuluklarını yalıt.
    boost=runpy.run_path(str(D.parent/"koruma/quiet/quiet.py"))["boost"]
    return q+boost(*(np.repeat(z,3,axis=0)for z in (x,p,q)))[1::3]


def stored(y):
    return np.rint(y.astype(np.float16).astype(float)*255.).astype(np.int32)


def run_bounds(h,mask):
    assert h.ndim==2 and mask.shape==(len(h),h.shape[1]-1) and mask.dtype==bool
    transition=np.diff(np.pad(mask.astype(np.int8),((0,0),(1,1))),axis=1)
    p,i=np.where(transition==1)
    q,j=np.where(transition==-1)
    np.testing.assert_array_equal(p,q)
    assert np.all(j>i) and (j-i).sum()==mask.sum()
    lower=np.maximum(abs(h[p,j]-h[p,i])-(j-i),0.)
    return np.bincount(p,weights=lower,minlength=len(h)),np.bincount(p,minlength=len(h))


def bounds(h,anchor,stable):
    # Bütün yolların iki ucunu denetle. Uçlara bir sonuç atama.
    assert h.ndim==2 and np.all(np.isfinite(h)) and len(anchor)==len(h)
    assert np.all(h[:,0]==0.) and np.all(h[:,-1]==h.shape[1]-1)
    k=h-np.arange(h.shape[1])
    step=np.diff(h,axis=1)
    forward=np.maximum(step-1.,0.).sum(1)
    backward=np.maximum(-step-1.,0.).sum(1)
    absolute=np.maximum(abs(step)-1.,0.)
    tv=abs(np.diff(k,axis=1)).sum(1)
    np.testing.assert_allclose(2.*forward,tv,atol=EPS,rtol=0.)
    np.testing.assert_allclose(absolute.sum(1),forward+backward,atol=EPS,rtol=0.)
    mark=abs(k[np.arange(len(k)),anchor])
    span=np.ptp(k,axis=1)
    max_dev=abs(k).max(1)
    assert np.all(max_dev>=mark) and np.all(span>=max_dev) and np.all(forward+EPS>=span)
    stable_floor,runs=run_bounds(h,stable)
    stable_excess=(absolute*stable).sum(1)
    assert np.all(stable_excess+EPS>=stable_floor)
    over=abs(step)>1.+EPS
    assert np.all((mark<=(h.shape[1]-1)*EPS)|over.any(1))
    return dict(paths=np.ones(len(h),int),edges=np.full(len(h),h.shape[1]-1),anchor=mark,
                anchor_changed=(mark>EPS).astype(int),max_deviation=max_dev,span=span,
                forward=forward,backward=backward,excess=absolute.sum(1),peak=abs(step).max(1),
                over=over.sum(1),paths_over=over.any(1).astype(int),stable=stable.sum(1),runs=runs,
                stable_floor=stable_floor,stable_excess=stable_excess,stable_over=(over&stable).sum(1),
                stable_peak=(stable*abs(step)).max(1),stable_paths_over=(over&stable).any(1).astype(int))


def measure(y,axis,anchor,stable):
    assert y.shape==(len(axis),256,3) and y.min()>=0. and y.max()<=255.
    h=y[np.arange(len(axis)),:,axis].astype(float)
    stats=bounds(h,anchor,stable)
    rgb=abs(np.diff(y,axis=1)).max(2)
    hit=rgb>1.+EPS
    stats.update(rgb_over=hit.sum(1),stable_rgb_over=(hit&stable).sum(1),
                 rgb_peak=rgb.max(1),stable_rgb_peak=(rgb*stable).max(1))
    assert np.all(stats["rgb_over"]>=stats["over"])
    assert np.all(stats["stable_rgb_over"]>=stats["stable_over"])
    return stats


def summary(stats,mask):
    total={k:v[mask].sum().item()for k,v in stats.items()}
    total["max"]={k:stats[k][mask].max().item()for k in CAPS}
    for k in ("peak","rgb_peak","stable_peak","stable_rgb_peak"):total.pop(k)
    return total


def run():
    src=pins()
    rows,rgb=paths()
    for z in rgb:z.flags.writeable=False
    predictions=candidate_outputs(*rgb)
    v3=separate_v3(*rgb)
    codes=stored(v3)
    stable=(np.diff(codes,axis=1)==0).all(2)
    axis=np.array([r["axis"] for r in rows])
    anchor=np.array([r["anchor"]for r in rows])
    groups={"all":np.ones(len(rows),bool),**{k:np.array([r["group"]==k for r in rows])for k in X},
            **{k:axis==i for i,k in enumerate("RGB")}}
    results={}
    for name,y in {"V3":v3,**predictions}.items():
        out=results[name]={}
        for label,z in (("box",255.*y),("stored",stored(y))):
            stats=measure(z,axis,anchor,stable)
            if name=="V3" and label=="stored":assert not stats["stable_rgb_over"].any()
            out[label]=dict(groups={k:summary(stats,pick)for k,pick in groups.items()},
                           paths={k:v.tolist()for k,v in stats.items()})
    assert tuple(results)==NAMES and src==pins()
    return dict(pins=src,level=3.,tolerance=EPS,rows=rows,
                stable_edges=[np.flatnonzero(mask).tolist()for mask in stable],results=results)


def verify(d):
    assert d==run()


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    if sys.argv[1:]==["--write"]:
        doc=run()
        OUT.write_text(json.dumps(doc,allow_nan=False,separators=(",",":"))+"\n")
    elif len(sys.argv)==1:
        doc=json.loads(OUT.read_text())
        verify(doc)
    else:raise SystemExit("Kayıt için --write")
    for k,v in doc["results"].items():
        t=v["stored"]["groups"]["all"]
        print(k,*[t[a]for a in ("anchor","span","forward","excess","over","stable","stable_over","stable_rgb_over")])
