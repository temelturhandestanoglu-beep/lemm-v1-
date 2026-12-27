"""Ayrı ve dondurulmuş temiz çiftler. Sadece ileri hesap ve ölçüm."""
import os
import sys
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[key]="1"

import numpy as np
import fieldscore as f
from summary import D,sha,read,write

PRIOR={
    "HELDFIELD-PLAN.md":"3866d85ebcc35d053716a1b07a3a396fbd163d15a42fb825dfbca5aa32e20ad7",
    "evidence/orbitfit.json":"55bf9c41d6565b432c423ab5a0b7e33e9f1216f965a414ec730e3d7e8e648882",
    "evidence/orbitguard.json":"24320968d4b87184f276a9b655575d9abc7448468b8b514cb68b51bdf20a4aad",
    "fieldscore.py":"72064c24eb5ed8eea1614396894b8fd28e21f73899915a389279402eff5b3eb0",
}
FAMILIES=dict(ambient=34021000,focus=50813000,flare=63127000,bounce=77291000)
PATTERNS=("dark","edges","dots")
NAMES=("Q","V3","shield","aspen","olive","plum","fixed/0.25","turn/0.25","turn/1","guard.turn")
CODES=("continuous","fp16","stored")
N=64
Y,X=(np.indices((N,N),dtype=float)+.5)/N
LIGHT=np.array([.2126,.7152,.0722])

def specs():
    for family,base in FAMILIES.items():
        for i in range(6):
            for j,pattern in enumerate(PATTERNS):
                yield dict(key=f"{family}/{i}/{pattern}",family=family,pattern=pattern,
                           transform=base+i,image=base+100+8*i+j)

def rng(seed):
    return np.random.Generator(np.random.PCG64(seed))

def image(pattern,seed):
    g=rng(seed)
    if pattern=="dark":
        d=np.full((N,N,3),.012)
        for _ in range(5):
            a,b=g.uniform(.08,.92,2)
            r=g.uniform(.08,.27)
            d+=np.exp(-((X-a)**2+(Y-b)**2)/(2.*r*r))[...,None]*g.uniform(.013,.048,3)
        return d
    if pattern=="edges":
        a=g.uniform(-np.pi,np.pi)
        signed=np.cos(a)*(X-.5)+np.sin(a)*(Y-.5)
        r=g.uniform(.17,.83,(5,3))
        j=np.searchsorted(np.sort(g.uniform(-.4,.4,4)),signed)
        return r[j]
    assert pattern=="dots"
    period=g.integers(3,9)
    a,b=g.uniform(0.,period,2)
    dx,dy=((v*N+z)%period-period/2. for v,z in ((X,a),(Y,b)))
    dots=(dx*dx+dy*dy<(.26*period)**2)
    return np.where(dots[...,None],g.uniform(.7,.82,3),g.uniform(.87,.988,3))

def blur(x):
    a=np.pad(x,((1,1),(1,1),(0,0)),mode="reflect")
    rows=(a[:-2]+2.*a[1:-1]+a[2:])*.25
    return (rows[:,:-2]+2.*rows[:,1:-1]+rows[:,2:])*.25

def transform(family,seed):
    g=rng(seed)
    if family=="ambient":
        theta=g.uniform(0.,2.*np.pi)
        slope=np.cos(theta)*(X-.5)+np.sin(theta)*(Y-.5)
        exposure=np.exp(g.uniform(-.24,.24,3)+.38*slope[...,None])
        gamma=g.uniform(.83,1.18,3)
        def ambient(x):
            z=x**gamma
            return exposure*z/((1.-z)+exposure*z)
        return ambient
    if family=="focus":
        strength=g.uniform(.13,.50)
        return lambda x:x+strength*x*(1.-x)*np.tanh(8.*(x-blur(x)))
    if family=="flare":
        a,b=g.uniform(.09,.91,2)
        radius=g.uniform(.10,.36)
        halo=1./(1.+((X-a)**2+(Y-b)**2)/(radius*radius))
        tint=g.uniform(.025,.155,3)*halo[...,None]
        gain=g.uniform(.14,.45)
        def flare(x):
            contrast=(x-blur(x))@LIGHT
            base=x+gain*x*(1.-x)*np.tanh(10.*contrast[...,None])
            return base+(1.-base)*tint
        return flare
    if family!="bounce":raise KeyError(family)
    mix=g.uniform(.2,1.,(3,3))
    mix[np.diag_indices(3)]*=.05
    mix/=mix.sum(1,keepdims=True)
    gain=g.uniform(.14,.48,3)
    def bounce(x):
        reflected=x@mix.T
        t=gain*(.2+.8*(1.-x)*reflected)
        return (1.-t)*x+t*reflected
    return bounce

def make(spec):
    op=transform(spec["family"],spec["transform"])
    src=image(spec["pattern"],spec["image"])
    frames=[src]
    src.flags.writeable=False
    for _ in range(3):
        a=op(frames[-1])
        assert a.shape==(N,N,3) and a.dtype==np.float64
        assert np.all((a>=0.)&(a<=1.))
        a.flags.writeable=False
        frames.append(a)
    return tuple(frames)

def sources():
    assert all(sha(D/k)==v for k,v in PRIOR.items())
    files=("heldfield.py","test_heldfield.py","prismfield.py","orbitfit.py","orbitguard.py",
           "rgbprojection.py","regiontail.py","forkedaxis.py","slopefamily.py","stylepair.py")
    return {**PRIOR,**f.l.sources(),**{k:sha(D/k) for k in files}}

def weights():
    old=read("orbitfit")["laws"]
    new=read("orbitguard")["trials"]["turn"][-1]
    values={name:old[law]["trials"][p][-1] for name in NAMES[-4:-1] for law,p in [name.split("/")]}
    values["guard.turn"]=new
    assert [r["miss"] for r in values.values()]==[0,0,22,0]
    assert [r["passed"] for r in values.values()]==[True,True,False,True]
    return {k:{a:v[a] for a in ("w","passed","miss")} for k,v in values.items()}

def predict(x,p,q,m,w):
    laws={k:{"trials":{}} for k in f.o.KEYS}
    for name,d in w.items():
        key,param=("turn","guard") if name=="guard.turn" else name.split("/")
        laws[key]["trials"][param]=[d]
    row=f.show(x,p,q,m,laws)
    row["guard.turn"]=row.pop("turn/guard")
    # Yerel katsayıların aynı sütun sırasına bağlandığını düzleştirilmiş yolda doğrula.
    features=f.o.design(*(v.reshape(-1,3) for v in (x,p,q)),"turn")
    lo,hi=f.rgb.bounds(q)
    for name in ("turn/0.25","turn/1","guard.turn"):
        d=f.o.output(*features,np.asarray(w[name]["w"])).reshape(q.shape)
        np.testing.assert_allclose(row[name],q+f.rgb.protect(q,d),atol=2.e-14,rtol=0.)
    for name in NAMES:
        y=row[name]
        assert y.shape==q.shape and np.all((y>=-1.e-12)&(y<=1.+1.e-12))
        if name in w:assert np.all((y-q>=lo-1.e-12)&(y-q<=hi+1.e-12))
    return {n:row[n] for n in NAMES}

def encode(y,code):
    v=f.centre(y)
    assert v.shape==(56,56,3)
    if code=="continuous":return v
    a=v.astype(np.float16).astype(float)
    if code=="fp16":return a
    assert code=="stored"
    return np.rint(255.*a)/255.

def aggregate(cases):
    out={}
    for name in NAMES:
        rows={k:v[name] for k,v in cases.items()}
        peak=max(rows,key=lambda k:rows[k]["peak"])
        summary=out[name]=dict(n=len(rows),worst=peak,at=rows[peak]["at"],peak=rows[peak]["peak"])
        for t in ("rms","mae","detail"):
            power=1 if t=="mae" else 2
            summary[t]=float(np.mean([r[t]**power for r in rows.values()])**(1./power))
            worst=max(rows,key=lambda k:rows[k][t])
            summary["worst_"+t]=[worst,rows[worst][t]]
        for t in ("defined","zero","silent","reverse"):
            summary[t]=sum(r[t] for r in rows.values())
        total=summary["defined"]
        summary["cos"]=sum(r["cosine_sum"] for r in rows.values())/total if total else None
        summary["worse"]={ref:{t:sum(row[name][t]>row[ref][t]+1.e-10 for row in cases.values())
                                for t in ("rms","mae","detail","reverse")}
                          for ref in ("V3","turn/0.25")}
    return out

def groups(cases):
    return {"all":aggregate(cases),**{g:aggregate({k:v for k,v in cases.items() if g in k.split("/")})
                                     for g in (*FAMILIES,*PATTERNS)}}

def info(spec,frames):
    return dict(**spec,frames={k:f.f.fingerprint(a)["fp64"] for k,a in zip("XPQR",frames,strict=True)})

def run():
    pins=sources()
    w=weights()
    m=f.l.load()
    cases={c:{} for c in CODES}
    inputs=[]
    for spec in specs():
        x,p,q,r=frames=make(spec)
        inputs.append(info(spec,frames))
        row=predict(x,p,q,m,w)
        for code in CODES:
            target,base=encode(r,code),encode(q,code)
            cases[code][spec["key"]]={n:f.measure(encode(v,code),target,base) for n,v in row.items()}
    return dict(pins=pins,inputs=inputs,weights=w,names=list(NAMES),cases=cases,
                groups={c:groups(v) for c,v in cases.items()})

def verify(data):
    assert data["pins"]==sources() and data["weights"]==weights() and data["names"]==list(NAMES)
    assert data["inputs"]==[info(s,make(s)) for s in specs()]
    assert tuple(data["cases"])==tuple(data["groups"])==CODES
    for code,cases in data["cases"].items():
        assert list(cases)==[s["key"] for s in specs()] and len(cases)==72
        assert data["groups"][code]==groups(cases)
        for row in cases.values():
            assert tuple(row)==NAMES and row["Q"]["defined"]==0
            for t in row.values():
                assert t["zero"]==row["Q"]["zero"] and min(t["zero"],t["silent"],t["reverse"])>=0
                assert t["defined"]+t["silent"]+t["zero"]==56**2 and t["reverse"]<=t["defined"]
                assert abs(t["cosine_sum"])<=t["defined"]+1.e-8
                assert 0.<=t["mae"]<=t["rms"]+f.EPS and t["rms"]<=t["peak"]+f.EPS
                assert 0.<=t["peak"]<=255.+f.EPS and 0.<=t["detail"]<=510.+f.EPS
                assert all(0<=i<j for i,j in zip(t["at"],(56,56,3),strict=True))
    return True

if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    if sys.argv[1:]==["--rerun"]:
        result=run()
        assert verify(result)
        write("heldfield",result)
    elif len(sys.argv)>1:raise SystemExit("Yeniden üretmek için --rerun")
    assert verify(read("heldfield"))
