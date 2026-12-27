"""X rengi ve tek bir Q katsayısı. Yalnız faz sıfırda doğrusal sınır ve sabit katsayılarla ölçüm."""
from pathlib import Path
import json
import os
import sys

sys.dont_write_bytecode=True
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[key]="1"

import numpy as np
import calibration as c
import sensitivity
from tonalbound import projection
import rgbprojection as rgb

D=Path(__file__).resolve().parent
OUT=D/"evidence/anchorbound.json"
IDS=list(range(1,44,2))
COLOUR=("h","dh","ch","cdh","k","dk","r","dr","cr","u","v","du","dv","cu","cv")
DIMS=(0,1,3,6,9,15)
MODES=("fixed","free")
LEVELS=(7.46,7.38)
STEPS=("exact","rounded")
LAST=len(IDS)+len(COLOUR)
SIZE=LAST+1
COLUMNS=("N3","N1","X","Q")
PIXELS=32*108*108
EPS=1.e-9


def read(name):
    return json.loads((D/"evidence"/(name+".json")).read_text())


def inputs():
    return {**c.sources(),**{p:c.digest(D/p) for p in (
        "anchorbound.py","test_anchorbound.py","sensitivity.py","bandbasis.py",
        "frontier.py","tonalbound.py","rgbprojection.py",
        "evidence/stylebound.json","evidence/colourfloor.json")}}


def centred(y):
    return y-y.mean(-1,keepdims=True)


def xbasis(x):
    h=centred(x)
    d=(32./255.)/(x.mean(axis=-1,keepdims=True)+32./255.)
    spread=(h*h).sum(axis=-1,keepdims=True)
    c=(18./255.)**2/(spread+(18./255.)**2)
    hh=centred(h*h)
    rot=h[..., [1,2,0]]-h[..., [2,0,1]]
    u=(h[...,0:1]-h[...,1:2])*np.array([1.,-1.,0.])
    v=(h[...,2:3]-h[...,1:2])*np.array([0.,-1.,1.])
    return (h,h*d,h*c, h*c*d,hh,hh*d, rot,rot*d,rot*c, u,v,u*d,v*d,u*c,v*c)


def features(x,p,q):
    a=sensitivity.design(x,p,q)[...,1::2]
    return np.concatenate((a,np.stack((*xbasis(x),centred(q-x)),axis=-1)),axis=-1)


def ids(dim,mode):
    assert dim in DIMS and mode in MODES
    return list(range(len(IDS)+dim))+([LAST] if mode=="free" else [])


def trials():
    for level in LEVELS:
        for mode in MODES:
            for dim in DIMS:
                yield level,mode,dim


def gram(folder):
    pins=json.loads((D.parent/"koruma/pins.json").read_text())
    existing=read("stylebound")
    assert existing["tiles"]==96 and existing["phase"]==0 and existing["styles"]==list(c.STYLES)
    common=IDS+list(range(44,48))
    raw=list(range(len(IDS)))+list(range(SIZE,SIZE+4))
    moments=[]
    batches=[]
    for i,style in enumerate(c.STYLES):
        x,p,q,n1,n3=np.stack(c.read(folder,style,pins))/255.
        assert x.shape==(PIXELS,3)
        if i:
            np.testing.assert_array_equal(x,batches[0][1])
        mat=np.empty((PIXELS,3,SIZE))
        b=np.zeros((SIZE+4,SIZE+4))
        for j in range(0,PIXELS,16384):
            rows=slice(j,j+16384)
            f=mat[rows]=features(x[rows],p[rows],q[rows])
            refs=np.stack([z[rows]-q[rows] for z in (n1,n3,x,p)],axis=-1)
            v=np.concatenate((f,refs),axis=-1).reshape(-1,SIZE+4)
            b+=v.T@v
        b*=255.**2/x.size
        np.testing.assert_allclose(b[np.ix_(raw,raw)],np.array(existing["blocks"][i])[np.ix_(common,common)],
                                   rtol=0.,atol=EPS)
        moments.append(b)
        batches.append((mat.reshape(-1,SIZE),x,q,n1,n3))
    return np.stack(moments),batches


def weights(record,step):
    assert step in STEPS
    w=np.zeros(SIZE)
    w[record["indices"]]=record["weights"]
    return w if step=="exact" else np.rint(8192.*w)/8192.


def distances(block,w):
    # Gram matrisinin son dört sütunu N1-Q, N3-Q, X-Q, P-Q sırasıyla.
    v=np.tile(np.r_[w,np.zeros(4)],(4,1))
    v[0,-3]=v[1,-4]=v[2,-2]=-1.
    return np.sqrt(np.diag(v@block@v.T))


def rms(d):
    return float(np.sqrt(np.mean(d*d))*255.)


def passed(v,level):
    _,n1,x,q=v
    return bool(n1<=level+EPS and x>=14.03-EPS and q>=1.94-EPS)


def metrics(d,x,q,n1,n3):
    out=rgb.protect(q,d)
    y=q+out
    lo,hi=rgb.bounds(q)
    assert np.isfinite(y).all() and (y>=0.).all() and (y<=1.).all()
    assert (out>=lo).all() and (out<=hi).all()
    targets=(n3,n1,x,q)
    return dict(raw=[rms(q+d-z) for z in targets],final=[rms(y-z) for z in targets],
                shifted=int(np.sum(np.max(abs(d-out),axis=1)*255.>EPS)),
                colour_change=rms(centred(d-out)))


def unchanged(x,w):
    # P=Q=X durumunda tüm ortak yönler ve Q-X rengi kendiliğinden sıfır.
    d=np.zeros_like(x)
    for k,v in zip(w[len(IDS):LAST],xbasis(x),strict=True):
        if k:d+=v*k
    z=rgb.protect(x,d)
    channels=np.rint((x+z)*255.)!=np.rint(x*255.)
    return dict(raw=rms(d),final=rms(z),peak=float(np.max(abs(z))*255.),
                changed=int(np.sum(np.max(abs(z),axis=1)*255.>EPS)),
                changed8=int(channels.any(1).sum()))


def pooled(rows,level):
    def avg(k):return np.sqrt(np.mean([np.square(r[k])for r in rows],axis=0))
    raw,final=avg("raw"),avg("final")
    return dict(raw=raw.tolist(),final=final.tolist(),passed=passed(final,level),
                raw_passed=passed(raw,level),shifted=sum(r["shifted"] for r in rows),
                colour_change=float(avg("colour_change")))


def measure(batches,sol,level,step):
    w=weights(sol,step)
    rows={}
    for style,(mat,x,q,n1,n3) in zip(c.STYLES,batches,strict=True):
        d=(mat@w).reshape(x.shape)
        rows[style]=metrics(d,x,q,n1,n3)
    return dict(alpha=float(1.+w[LAST]),styles=rows,pooled=pooled(list(rows.values()),level),
                unchanged=unchanged(batches[0][1],w))


def verify(doc):
    assert doc["inputs"]==inputs() and doc["tiles"]==96 and doc["phase"]==0
    assert doc["styles"]==list(c.STYLES) and doc["pixels_per_style"]==PIXELS
    assert doc["order"]==list(COLUMNS) and doc["common"]==IDS and doc["colour"]==list(COLOUR)
    blocks=np.asarray(doc["blocks"])
    assert blocks.shape==(3,SIZE+4,SIZE+4)
    assert np.isfinite(blocks).all() and np.linalg.eigvalsh(blocks[:,:SIZE,:SIZE]).min()>1.e-9
    np.testing.assert_allclose(blocks,blocks.transpose(0,2,1),atol=EPS,rtol=0.)
    np.testing.assert_allclose(blocks[:,:22,22:SIZE],0.,atol=EPS,rtol=0.)
    orig=np.asarray(read("stylebound")["blocks"])
    r=list(range(22))+list(range(SIZE,SIZE+4))
    k=IDS+list(range(44,48))
    np.testing.assert_allclose(blocks[:,r][:,:,r],orig[:,k][:,:,k],rtol=0.,atol=EPS)
    block=blocks.mean(0)
    floor=read("colourfloor")
    assert floor["tiles"]==96 and floor["phase"]==0
    seen={}
    for (level,mode,n),row in zip(trials(),doc["rows"],strict=True):
        assert (level,mode,n)==(row["level"],row["mode"],row["dimension"])
        sol=projection(block,ids(n,mode),[level,14.03,1.94])
        assert sol==row["solution"]
        optimum=sol["N3"]
        base=floor["levels"][str(level)]["1.0" if mode=="fixed" else "best"]
        assert optimum>=base["rms"][0]-EPS
        if n:assert optimum<=seen[level,mode,DIMS[DIMS.index(n)-1]]+EPS
        if mode=="free":assert optimum<=seen[level,"fixed",n]+EPS
        if level==7.38:assert optimum>=seen[7.46,mode,n]-EPS
        seen[level,mode,n]=optimum
        for step in STEPS:
            obs=row[step]
            w=weights(sol,step)
            assert obs["alpha"]==1.+w[LAST]
            assert tuple(obs["styles"])==c.STYLES
            static=obs["unchanged"]
            assert 0<=static["changed8"]<=static["changed"]<=PIXELS
            assert 0.<=static["final"]<=static["peak"]<=14.+EPS
            if n==0:assert not any(static.values())
            for b,values in zip(blocks,obs["styles"].values(),strict=True):
                np.testing.assert_allclose(values["raw"],distances(b,w),atol=EPS,rtol=0.)
                assert len(values["final"])==4 and all(0.<=t<=255. for t in values["final"])
                assert 0<=values["shifted"]<=PIXELS and values["colour_change"]>=0.
            z=obs["pooled"]
            assert z==pooled(list(obs["styles"].values()),level)
            if step=="exact":
                assert z["raw_passed"]
                np.testing.assert_allclose(z["raw"],sol["rms"],rtol=0.,atol=EPS)


def run(folder):
    pins=inputs()
    blocks,batches=gram(folder)
    block=blocks.mean(0)
    rows=[]
    for level,mode,n in trials():
        sol=projection(block,ids(n,mode),[level,14.03,1.94])
        row=dict(level=level,mode=mode,dimension=n,solution=sol)
        for step in STEPS:
            row[step]=measure(batches,sol,level,step)
        rows.append(row)
        z=row["exact"]
        print(level,mode,n,"alpha",round(z["alpha"],6),"N3",round(sol["N3"],6),
              "final",np.round(z["pooled"]["final"],6),"unchanged",z["unchanged"]["changed8"],flush=True)
    doc=dict(inputs=pins,phase=0,tiles=96,pixels_per_style=PIXELS,styles=list(c.STYLES),
             order=list(COLUMNS),common=IDS,colour=list(COLOUR),blocks=blocks.tolist(),rows=rows)
    verify(doc)
    return doc


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    if len(sys.argv)==2:
        OUT.write_text(json.dumps(run(Path(sys.argv[1])),allow_nan=False,indent=1)+"\n")
    verify(read("anchorbound"))
