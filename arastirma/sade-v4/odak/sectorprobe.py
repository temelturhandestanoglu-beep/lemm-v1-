"""3,00 ve özgün faz sıfır. Sabit beş yöntemde N3 hata karesi, renk normu ve açı."""
from pathlib import Path
import argparse
import json
import os
import sys

sys.dont_write_bytecode=True
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[k]="1"
import numpy as np
import calibration as c

D=Path(__file__).resolve().parent
OUT=D/"evidence/sectorprobe.json"
PIXELS=32*108*108
MODELS=("sector","ellipse","mica","jasper","larch")
ORDER=("N1","X","Q","N3")
EPS=1.e-9
BANDS=("all","low_x","high_x","low_q","high_q","weak_net","turn_target","exact_q","exact_opp","exact_norm")
PINS={
    "evidence/bandfit.json":"3f7d15bf2a49464a1a0c46d6ef25015c0bbd968d9cb87041654369dd49dd0316",
    "evidence/sensitivity.json":"c3a5f088fdbba4c5cc0d52968471cb3f29c90c1f75b43e78c26f356edb21cc59",
    "evidence/supportfit.json":"a0e731b17d665cbab2928c61a099f525a8b61e7b7a63d3c4d36b7342bb002502",
    "evidence/lockfit.json":"4f9dd5596002058708d7da8a24fb0b37c3c2fcc43bbb2c6f9f317cb789f15538",
    "evidence/sparsegrey.json":"e2409a49cc85f8172ec7a9a3160536105559a7b78ed5914de20f67c77cce414a",
}


def inputs():
    src={**c.sources(),**{k:c.digest(D/k)for k in (
        "sectorprobe.py","test_sectorprobe.py","bandmodel.py","bandplan.py","bandbasis.py",
        "supportmodel.py","supportplan.py","nullplan.py","echomodel.py","rgbprojection.py",
        "lockmodel.py","lockplan.py","lockops.py","grovemodel.py","groveplan.py",
        "evidence/gradweights.json","evidence/weights.json",*PINS)}}
    for p,h in PINS.items():assert src[p]==h,p
    return src


def read(k):
    return json.loads((D/"evidence"/(k+".json")).read_text())


def compare(scores,styles):
    band,null,lock,grove=map(read,("bandfit","sensitivity","lockfit","sparsegrey"))
    assert all(d["phase"]==0 and d["tiles"]==96 for d in (band,null,lock,grove))
    assert all(d["order"]==list(ORDER)for d in (band,null))
    assert lock["columns"]==list(ORDER) and lock["styles"]==list(c.STYLES)
    jobs=dict(sector=band["trials"]["free"]["design"][-1],
              ellipse=band["trials"]["hue"]["design"][-1],
              mica=null["modes"]["mixed"]["fits"]["28"][-1],
              jasper=lock["history"]["relative"]["7.38"][-1],
              larch=grove["methods"]["free/16/7.38"]["attempts"][-1])
    out={}
    for n,r in jobs.items():
        assert r["passed"]
        if "measures" in r:
            rows=r["measures"]["projected"]
            for style,ref in zip(c.STYLES,rows,strict=True):
                np.testing.assert_allclose(styles[style]["rms"][n],ref,atol=1.e-10,rtol=0.)
            target=np.sqrt(np.mean(np.square(rows),axis=0))
        else:target=np.array(r["final"])
        out[n]=(np.array(scores[n])-target).tolist()
        assert max(map(abs,out[n]))<1.e-10,(n,out[n])
    return out


def images(x,p,q):
    import bandmodel,supportmodel,lockmodel,grovemodel
    args=x/255.,p/255.,q/255.
    band=bandmodel.pic(*args)
    yield "sector",band["sector"]*255.
    yield "ellipse",band["ellipse"]*255.
    del band
    for name,module in (("mica",supportmodel),("jasper",lockmodel),("larch",grovemodel)):
        yield name,module.pic(*args)[name]*255.


def opp(y):
    return y[:,[0,2]]-y[:,1:2]


def length(v):
    return np.sqrt((v*v).sum(1))


def degrees(a,b):
    cross=a[:,0]*b[:,1]-a[:,1]*b[:,0]
    return np.degrees(np.arctan2(abs(cross),(a*b).sum(1)))


def parts(y,t):
    diff=y-t
    light=diff.mean(1)**2
    rgb=np.mean(diff**2,axis=1)
    cy=y-y.mean(1,keepdims=True)
    ct=t-t.mean(1,keepdims=True)
    colour=np.mean((cy-ct)**2,axis=1)
    radial=(length(cy)-length(ct))**2/3.
    turn=colour-radial
    np.testing.assert_allclose(rgb,light+colour,rtol=1.e-12,atol=1.e-10)
    assert np.min(turn)>-1.e-9
    return dict(rgb=rgb,light=light,colour=colour,radial=radial,turn=np.maximum(turn,0.))


def groups(x,q,t):
    a,b,h=map(opp,(x,q,t))
    u,v,z=map(length,(a,b,h))
    return dict(all=np.ones(len(x),bool),low_x=u<=4.,high_x=u>=64.,low_q=v<=4.,high_q=v>=64.,
                weak_net=np.max(abs(q-x),axis=1)<=2.,
                turn_target=(v>EPS)&(z>EPS)&(degrees(b,h)>5.),
                exact_q=np.all(q==t,axis=1),exact_opp=np.all(b==h,axis=1),exact_norm=v==z)


def describe(y,q,t,masks,sector):
    a,b,h=map(opp,(y,q,t))
    u,v,z=map(length,(a,b,h))
    shrink=v-u>EPS
    norm_delta=abs(u-z)-abs(v-z)
    valid=(u>EPS)&(v>EPS)&(z>EPS)
    angle_y,angle_q=degrees(a,h),degrees(b,h)
    delta=angle_y-angle_q
    moved=(degrees(a,b)>1.)&valid
    metrics=parts(y,t)
    metrics.update(opp_sq=(u-z)**2,opp_l1=abs(u-z),shift=u-v)
    flags=dict(reduced=shrink,reduced1=v-u>1.+EPS,raised=u-v>EPS,
               helpful=shrink&(norm_delta < -EPS),harmful=shrink&(norm_delta>EPS),
               below=z-u>EPS,above=u-z>EPS,zeroed=(u<=EPS)&(v>EPS),created=(u>EPS)&(v<=EPS),
               vs_sector=metrics["rgb"]>sector+EPS,sector_worse=metrics["rgb"]<sector-EPS)
    out={}
    for key,mask in masks.items():
        ok=valid&mask
        change=mask&moved
        out[key]=dict(count=int(mask.sum()),sums={k:float(v[mask].sum())for k,v in metrics.items()},
                    counts={k:int(np.count_nonzero(v&mask))for k,v in flags.items()},
                    angles=dict(valid=int(ok.sum()),moved=int(change.sum()),
                        q=float(angle_q[ok].sum()),y=float(angle_y[ok].sum()),
                        better=int(np.count_nonzero(ok&(delta< -EPS))),
                        worse=int(np.count_nonzero(ok&(delta>EPS))),
                        moved_better=int(np.count_nonzero(change&(delta< -EPS))),
                        moved_worse=int(np.count_nonzero(change&(delta>EPS)))))
    return out


def pool(records):
    n=sum(r["count"]for r in records)
    if not n:return dict(count=0)
    def total(k):return {key:sum(r[k][key]for r in records)for key in records[0][k]}
    angles=total("angles")
    count=angles["valid"]
    for k in ("q","y"):angles[k]=angles[k]/count if count else None
    return dict(count=n,means={k:v/n for k,v in total("sums").items()},counts=total("counts"),angles=angles)


def measure(folder):
    pins=json.loads((D.parent/"koruma/pins.json").read_text())
    styles={}
    for style in c.STYLES:
        x,p,q,n1,t=c.read(folder,style,pins)
        assert x.shape==(PIXELS,3)
        s=styles[style]=dict(rms={},groups={},tiles={})
        masks=groups(x,q,t)
        for n,y in images(x,p,q):
            assert y.shape==x.shape and np.isfinite(y).all() and y.min()>=0. and y.max()<=255.
            if n=="sector":sector=np.mean((y-t)**2,axis=1)
            s["rms"][n]=[float(np.sqrt(np.mean((y-k)**2)))for k in (n1,x,q,t)]
            s["groups"][n]=describe(y,q,t,masks,sector)
            s["tiles"][n]=np.mean(((y-t)**2).reshape(32,-1),1).tolist()
        print(style,"32",flush=True)
    return styles


def report(styles):
    rms={}
    groups={}
    paired={}
    def values(n):return np.array([s["tiles"][n]for s in styles.values()]).ravel()
    for n in MODELS:
        rms[n]=np.sqrt(np.mean(np.square([s["rms"][n]for s in styles.values()]),0)).tolist()
        groups[n]={k:pool([s["groups"][n][k]for s in styles.values()])for k in BANDS}
        delta=values("sector")-values(n)
        paired[n]=dict(sector_worse=int((delta>EPS).sum()),sector_better=int((delta< -EPS).sum()))
    return dict(rms=rms,groups=groups,paired=paired,reference_delta=compare(rms,styles))


def verify(doc,folder=None):
    assert doc["inputs"]==inputs() and doc["phase"]==0 and doc["tiles"]==96
    assert doc["order"]==list(ORDER) and doc["strength"]==3. and doc["pixels"]==3*PIXELS
    styles=doc["styles"]
    assert tuple(styles)==c.STYLES
    for s in styles.values():
        assert tuple(s["groups"])==MODELS
        for n,rows in s["groups"].items():
            assert tuple(rows)==BANDS and rows["all"]["count"]==PIXELS
            assert len(s["tiles"][n])==32
            assert abs(s["rms"][n][3]**2-np.mean(s["tiles"][n]))<EPS
            assert abs(s["rms"][n][3]**2-rows["all"]["sums"]["rgb"]/PIXELS)<EPS
            for k,r in rows.items():
                size=r["count"]
                assert size==s["groups"]["sector"][k]["count"] and 0<=size<=PIXELS
                m,rates,a=r["sums"],r["counts"],r["angles"]
                assert abs(m["rgb"]-m["light"]-m["colour"])<EPS*max(1,size)
                assert abs(m["colour"]-m["radial"]-m["turn"])<EPS*max(1,size)
                assert rates["helpful"]+rates["harmful"]<=rates["reduced"]<=size
                assert rates["reduced"]+rates["raised"]<=size and rates["above"]+rates["below"]<=size
                if k.startswith("exact_"):
                    assert rates["helpful"]==0 and rates["reduced"]==rates["harmful"]
                assert a["moved_better"]+a["moved_worse"]<=a["moved"]<=a["valid"]<=size
                assert a["better"]+a["worse"]<=a["valid"]
    assert doc["all"]==report(styles)
    if folder is not None:assert styles==measure(folder)


def run(folder):
    pins=inputs()
    rows=measure(folder)
    data=dict(inputs=pins,phase=0,tiles=96,pixels=3*PIXELS,order=list(ORDER),strength=3.,
              styles=rows,all=report(rows))
    verify(data)
    return data


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("data",nargs="?",type=Path)
    mode.add_argument("--check",type=Path,metavar="DATA")
    args=parser.parse_args()
    if args.data:OUT.write_text(json.dumps(run(args.data),indent=1,allow_nan=False)+"\n")
    d=read("sectorprobe")
    verify(d,args.check)
    for n,r in d["all"]["groups"].items():
        z=r["all"]
        print(n,d["all"]["rms"][n],z["means"]["light"],z["means"]["colour"],z["counts"]["reduced"])
