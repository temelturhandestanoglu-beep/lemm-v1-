"""P ve Q için bağımsız iki renk eğrisi. Yalnız faz 0 ve yeni yapay girdiler."""
import os,sys
from pathlib import Path
for var in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[var]="1"
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
sys.dont_write_bytecode=True
import numpy as np
from scipy.optimize import minimize
import stylepair as sp
import slopefamily as sf
import sprigfit
from gladefit import data
from gladepair import block
from lockfit import stages,STAGES,stats
from summary import D,sha,read,write

TERMS=tuple(read("slopefamily")["terms"])
# s=a+b, t=b−a. X'e bağlı sabit çarpanla doğrusal sütunlara yeniden ihtiyaç yok.
KEEP=[i for i,k in enumerate(TERMS) if i<70 or k.split('/')[1] in ('soft','curve','root','clip')]
N=len(KEEP)
assert len(TERMS)==130 and N==94
DIRECTIONS={"P":(1,0),"Q":(0,1),"opposite":(1,-1)}
SEED=2391467
SAMPLES=1024
TEST=4096
EPS=1.e-10
LEVELS=(0,4,40,400)
LAWS=("single","fork")


def channel(x,p,q):
    a=p-x
    v=a+(q-x)
    return np.concatenate((sprigfit.segments(a,"signed"),-sprigfit.segments(v,"signed")),axis=2)


def design(x,p,q):
    terms,m=sf.features(x,p,q)
    assert tuple(terms)==TERMS
    return m[:,KEEP],channel(x,p,q)


def output(m,z,w):
    h=z@w[N:]
    return (m@w[:N])[:,None]+(h-h.mean(1,keepdims=True))


def synthetic(seed,count):
    r=np.random.default_rng(seed)
    x=r.uniform(0.,1.,(count,3))
    x[:count//2]*=.22
    amplitude=r.uniform(3.,64.,(count,1))/255.
    def random():return r.uniform(-1.,1.,(count,3))*amplitude
    p=np.clip(x+random(),1./255.,254./255.)
    q=np.clip(p+random(),1./255.,254./255.)
    return x,p,q


def plane(a,h,dq):
    # Tek değişen kanal ve birbirinin aynı kalan öteki iki kanalın RGB farkları.
    return np.stack((np.column_stack((a,2.*h/3.,np.full(len(a),dq))),
                     np.column_stack((a,-h/3.,np.zeros(len(a))))),axis=1)


def differences(rgb):
    x,p,q=rgb
    m,z=design(x,p,q)
    rows=[]
    for dp,dq in DIRECTIONS.values():
        for i,v in enumerate(np.eye(3)/255.):
            a,b=design(x,p+dp*v,q+dq*v)
            delta=(b-z)*255.
            assert not np.delete(delta,i,axis=1).any()
            rows.append(plane((a-m)*255.,delta[:,i],dq))
    return np.concatenate(rows).reshape(3,-1,2,N+13)


def grams(folder):
    prior=read("slopefamily")
    assert prior["phase"]==0 and prior["tiles"]==96
    assert sp.c.SITES==[(i,j)for i in range(8)for j in range(16)if (2*i+j)%4==0]
    out=[]
    rows=[]
    for i,(_,r) in enumerate(data(folder)):
        m,z=design(*r[:3])
        assert m.shape==(32*108**2,N)
        z=z-z.mean(1,keepdims=True)
        g=block(m,z,r)
        out.append(g)
        rows.append((m,z,r))
    return np.stack(out),rows


def errors(scores,base):
    assert tuple(scores)==STAGES
    return np.array([sp.targets(s,base,"no_loss")for s in scores.values()])


def initial():
    prior=read("boughfit")
    assert prior["phase"]==0 and prior["tiles"]==96
    old=prior["trials"]["slope/12"][-1]
    assert old["passed"]
    ref=np.array(read("stylepair")["reference"])
    err=errors(old["scores"],ref)
    return ref,err.max(0)-err[0]


def assess(rows,w):
    z={k:[]for k in STAGES}
    for m,c,r in rows:
        x,p,q,n1,n3=r
        raw=(m@w[:N])[:,None]+c@w[N:]
        for k,y in zip(STAGES,stages(q,raw),strict=True):
            z[k].append(stats(y,x,q,n1,n3).tolist())
    return z


def legal(w):
    return (w.shape==(N+12,) and np.isfinite(w).all() and np.array_equal(w*8192.,np.rint(w*8192.))
            and min(w[N:])>=0. and max(w[N:])<=1.)


def hinge(raw):
    d=raw-np.clip(raw,-1.,1.)
    return float(np.mean(d*d)),2.*d/len(d)


def solve(mats,shift,steps,w0,law,alpha):
    size=N+(6 if law=="single" else 12)
    ids=[*range(size),-1]
    M=mats[:,ids][:,:,ids]
    M[:,-1,-1]+=shift
    U=np.eye(size+1)
    U[:N,:N]=np.linalg.inv(np.linalg.cholesky(mats[0,:N,:N]).T)
    H=U.T@M@U
    d=steps.reshape(-1,N+13)[:,ids]@U
    a=np.ascontiguousarray(d[:,:-1])
    b=d[:,-1].copy()
    def objective(x):
        if alpha==0:return x[-1],np.eye(1,len(x),len(x)-1)[0]
        val,der=hinge(a@x[:-1]+b)
        return x[-1]+alpha*val,np.r_[alpha*(der@a),1.]
    def limit(x):
        u=np.r_[x[:-1],1.]
        return x[-1]-H@u@u
    def grad(x):
        v=H@np.r_[x[:-1],1.]
        return np.column_stack((-2.*v[:,:-1],np.ones(len(H))))
    start=np.r_[np.linalg.solve(U[:-1,:-1],w0[:size]),1.]
    result=minimize(objective,start,method="SLSQP",jac=True,
        bounds=[(None,None)]*N+[(0.,1.)]*(size-N)+[(None,None)],
        constraints=dict(type="ineq",fun=limit,jac=grad),options=dict(ftol=1.e-10,maxiter=220))
    raw=U[:-1,:-1]@result.x[:-1]
    w=np.zeros(N+12)
    w[:size]=np.rint(raw*8192.)/8192.
    assert legal(w)
    return w,dict(success=bool(result.success),status=int(result.status),objective=float(result.fun),
                  iterations=int(result.nit),gap=float(limit(result.x).min()))


def summary(raw):
    return dict(n=len(raw),over=int((raw>1.+EPS).sum()),peak=float(raw.max()),
                excess_rms=float(np.sqrt(np.mean(np.maximum(raw-1.,0.)**2))),
                p99=float(np.quantile(raw,.99)))


def training_steps(steps,w):
    vals=abs(steps@np.r_[w,1.]).max(2)
    return {label:summary(row) for label,row in zip(DIRECTIONS,vals,strict=True)}


def train(folder):
    g,rows=grams(folder)
    base,margin=initial()
    mats,labels=sp.setup(g,base,"no_loss")
    steps=differences(synthetic(SEED,SAMPLES))
    experiments={}
    for law in LAWS:
        prior=np.zeros(N+12)
        for alpha in LEVELS:
            key=f"{law}/{alpha}"
            shift=margin.copy()
            history=experiments[key]=[]
            for i in range(4):
                w,res=solve(mats,shift,steps,prior,law,alpha)
                ms=assess(rows,w)
                err=errors(ms,base)
                obs=training_steps(steps,w)
                good=bool(err.max()<0. and res["success"])
                history.append(dict(weights=w.tolist(),measures=ms,solve=res,shift=shift.tolist(),
                    violations=err.tolist(),passed=good,training=obs))
                print(key,i,good,res["iterations"],round(float(err.max()),6),
                      [r["over"]for r in obs.values()],np.round(w[-6:],4),flush=True)
                prior=w
                if good:break
                shift=err.max(0)-err[0]
    return dict(phase=0,tiles=96,styles=list(sp.STYLES),terms=[TERMS[k]for k in KEEP],indices=KEEP,
                labels=labels,seed=SEED,samples=SAMPLES,synthetic_test=TEST,grams=g.tolist(),trials=experiments)


def diagnostic(d):
    # Bu yeni tohum seçimden ve tüm yinelemelerden ayrı.
    from rgbprojection import protect
    rgb=synthetic(SEED+1,TEST)
    x,p,q=rgb
    names=list(d["trials"])
    weights=np.array([d["trials"][k][-1]["weights"]for k in names])
    def forward(r,s):
        m,z=design(x,r,s)
        h=(z@weights[:,N:].T).transpose(0,2,1)
        g=m@weights[:,:N].T
        v=g[...,None]+(h-h.mean(-1,keepdims=True))
        y=s[:,None]+protect(s[:,None],v)
        half=y.astype(np.float16).astype(float)*255.
        return h*255.,g*255.,dict(raw=255.*(s[:,None]+v),box=255.*y,half=half,stored=np.rint(half))
    h,g,base=forward(p,q)
    results={}
    for label,(dp,dq) in DIRECTIONS.items():
        parts={stage:[]for stage in base}
        facts=[]
        for axis,step in enumerate(np.eye(3)/255.):
            t,u,other=forward(p+dp*step,q+dq*step)
            dh=t-h
            assert not np.delete(dh,axis,axis=-1).any()
            da=dh[...,axis]
            du=u-g
            assert np.max(abs(da))<=1.+EPS and np.max(abs(da+dq))<=1.+EPS
            if dq==1:assert da.max()<=EPS
            if dq==-1:assert da.min()>=-EPS
            facts.append(np.stack([abs(da),abs(da+dq),du],axis=-1))
            for stage in base:
                diff=other[stage]-base[stage]
                if stage=="raw":
                    expected=np.repeat((du-da/3.)[...,None],3,axis=-1)
                    expected[...,axis]+=da+dq
                    np.testing.assert_allclose(diff,expected,atol=EPS,rtol=0.)
                # Kaç kanalın değiştiğini değil, tek hareketin en büyük adımını say.
                parts[stage].append(np.stack((abs(diff).max(-1),np.ptp(diff,axis=-1)),axis=-1))
        facts=np.concatenate(facts)
        ref=results[label]={}
        for i,key in enumerate(names):
            r=ref[key]=dict(H=summary(facts[:,i,0]),QH=summary(facts[:,i,1]),
                             positive_g=int((facts[:,i,2]>EPS).sum()),negative_g=int((facts[:,i,2]<-EPS).sum()))
            for stage,rows in parts.items():
                values=np.concatenate(rows)[:,i]
                r[stage]=dict(rgb=summary(values[:,0]),contrast=summary(values[:,1]))
            assert r["raw"]["contrast"]["over"]==0
    return results


def pins():
    files=("forkedaxis.py","test_forkedaxis.py","evidence/slopefamily.json","evidence/boughfit.json",
           "boughfit.py","gladepair.py","lockfit.py","lockops.py","rgbprojection.py","tonalfit.py")
    return {**sf.inputs(),**{k:sha(D/k)for k in files}}


def verify(d,replay=False):
    assert d["phase"]==0 and d["tiles"]==96 and d["styles"]==list(sp.STYLES)
    assert (d["seed"],d["samples"],d["synthetic_test"])==(SEED,SAMPLES,TEST)
    assert d["indices"]==KEEP and d["terms"]==[TERMS[i]for i in KEEP] and d["pins"]==pins()
    g=np.array(d["grams"])
    assert g.shape==(3,N+16,N+16) and np.isfinite(g).all()
    old=read("slopefamily")
    assert old["pins"]==sf.inputs() and old["phase"]==0 and old["tiles"]==96
    np.testing.assert_allclose(sp.subsample(g,list(range(N+6))),
        sp.subsample(np.array(old["grams"]),KEEP+list(range(130,136))),atol=1.e-9,rtol=0.)
    base,margin=initial()
    mats,labels=sp.setup(g,base,"no_loss")
    assert d["labels"]==labels and len(labels)==15
    steps=differences(synthetic(SEED,SAMPLES))
    assert list(d["trials"])==[f"{k}/{l}"for k in LAWS for l in LEVELS]
    for law in LAWS:
        prior=np.zeros(N+12)
        for level in LEVELS:
            key=f"{law}/{level}"
            shift=margin.copy()
            hist=d["trials"][key]
            assert 1<=len(hist)<=4
            for index,r in enumerate(hist):
                w=np.array(r["weights"])
                assert legal(w) and (law!="single" or not w[-6:].any())
                assert r["shift"]==shift.tolist()
                if replay:
                    z,record=solve(mats,shift,steps,prior,law,level)
                    np.testing.assert_array_equal(z,w)
                    assert record==r["solve"]
                assert r["training"]==training_steps(steps,w)
                prior=w
                err=errors(r["measures"],base)
                assert err.shape==(7,15) and err.tolist()==r["violations"]
                assert r["passed"]==bool(err.max()<0. and r["solve"]["success"])
                assert not r["passed"] or index==len(hist)-1
                u=np.r_[w,1.]
                np.testing.assert_allclose(mats@u@u,err[0],atol=1.e-8,rtol=0.)
                shift=err.max(0)-err[0]
    assert d["independent"]==diagnostic(d)


def run(folder):
    d=train(folder)
    d["independent"]=diagnostic(d)
    d["pins"]=pins()
    verify(d)
    return d


if __name__=="__main__":
    import argparse
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train",type=Path)
    parser.add_argument("--write",action="store_true")
    parser.add_argument("--replay",action="store_true")
    args=parser.parse_args()
    if args.train:
        record=run(args.train)
        if args.write:write("forkedaxis",record)
        else:assert record==read("forkedaxis")
    else:
        if args.write:parser.error("--write için --train gerekli")
        record=read("forkedaxis")
        verify(record,args.replay)
    for key,h in record["trials"].items():
        print(key,h[-1]["passed"],*[v[key]["raw"]["rgb"]["over"]for v in record["independent"].values()])
