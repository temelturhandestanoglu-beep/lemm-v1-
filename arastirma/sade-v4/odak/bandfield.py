"""Fixed OrbitBand comparison on 72 original and 72 separate hybrid clean fields."""
import hashlib
import os
import sys
if __name__=="__main__":
    sys.dont_write_bytecode=True
    for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS"):
        os.environ[key]="1"
from types import FunctionType
import numpy as np
import heldfield as h
import orbitband as b
import rgbprojection as rgb
from summary import D,sha,read,write

PLAN="7dcd50c844ff6f9d800e4c1cbaf6a68c250f6f3d0dd5c4fdf75acb562a241186"
PRIOR={"heldfield.py":"fac421fede3f0aafae9137c4127ed0eb3fb24d5697d36e2aa5fd576d789ed408",
       "orbitband.py":"a22558c8d218b22cbf4f7d2b8335cdff067c83e76ae3df1cf4040ca995aaa25c",
       "evidence/heldfield.json":"7a22685cfb7f75d3434f704fa8297a0304843639d30200514da5b0206a01e231",
       "evidence/orbitband.json":"933de7dfd6ef270664c31943d371a0ce7941700acce1b7da6adad5fe12edacbe"}
FAMILIES=dict(split=112037000,film=126341000,engrave=143819000,scatter=157633000)
PATTERNS=("slate","loom","enamel")
NEW=("zero","low")
NAMES=(*h.NAMES,*NEW)
REFS=("V3","olive","plum","guard.turn","zero")
CODES=h.CODES
N,X,Y=h.N,h.X,h.Y


def specs():
    for family,base in FAMILIES.items():
        for i in range(6):
            for j,pattern in enumerate(PATTERNS):
                yield dict(key=f"{family}/{i}/{pattern}",family=family,pattern=pattern,
                           transform=base+i,image=base+500+5*i+j)


def image(pattern,seed):
    g=h.rng(seed)
    a,b=g.uniform(0.,2.*np.pi,2)
    if pattern=="slate":
        # Slight relief crisscrossed by two nonparallel bent seams.
        x=X+.024*np.sin(13.*Y+a)+.12*Y
        y=Y+.017*np.cos(19.*X+b)-.25*X
        joint=((x*5.+a)%1.<.085)|((y*4.+b)%1.<.06)
        level=.67+.19*np.sin(6.*x+a)+.12*np.cos(7.*y+b)
        tile=level[...,None]*g.uniform(.04,.115,3)
        return np.where(joint[...,None],g.uniform(.008,.03,3),tile)
    if pattern=="loom":
        x=8.*X+.36*np.sin(16.*Y+a)+a
        y=9.*Y+.28*np.cos(21.*X+b)+b
        over=(np.floor(x)+np.floor(y))%2==0.
        warp,weft=(x%1.)<.69,(y%1.)<.66
        colors=g.uniform(.08,.90,(3,3))
        return colors[np.where(warp&(~weft|over),0,np.where(weft,1,2))]
    if pattern!="enamel":
        raise KeyError(pattern)
    dx,dy=X-g.uniform(.4,.6),Y-g.uniform(.4,.6)
    r=np.sqrt(dx*dx+1.25*dy*dy)
    groove=(r*9.+a)%1.<.115
    glint=np.exp(-((dx-.28*dy+.16*np.cos(b))/.035)**2)
    base=g.uniform(.54,.90,3)
    lit=base+(.988-base)*glint[...,None]
    return np.where(groove[...,None],g.uniform(.09,.27,3),lit)


def diagonals(x):
    a=np.pad(x,((1,1),(1,1),(0,0)),mode="reflect")
    return np.stack((a[:-2,:-2],a[:-2,2:],a[2:,:-2],a[2:,2:]),axis=2)


def transform(family,seed):
    g=h.rng(seed)
    if family=="split":
        angle=g.uniform(-np.pi,np.pi)
        t=(X-.5)*np.cos(angle)+(Y-.5)*np.sin(angle)
        mask=np.tanh((t-g.uniform(-.25,.25))*g.uniform(5.,12.))[...,None]
        tone=g.uniform(.16,.62,3)*[1.,.35,-1.]
        gain=g.uniform(.15,.42)
        def split(x):
            strength=np.exp(tone*mask+gain*(.5-(x@h.LIGHT)[...,None]))
            return x*strength/((1.-x)+x*strength)
        return split
    if family=="film":
        tint=g.uniform(.015,.16,3)
        curve=g.uniform(.22,.66,3)
        def film(x):
            other=x[...,(1,2,0)]
            trans=np.exp(-tint*other*other)
            return trans*(1.-(1.-x)**(1.+curve*(other-.35)))
        return film
    if family=="engrave":
        gain=g.uniform(.12,.36,3)
        slope=g.uniform(4.,11.)
        def engrave(x):
            neighbours=diagonals(x)
            mid=(neighbours.min(2)+neighbours.max(2))*.5
            diff=x-mid
            return x+gain*x*(1.-x)*np.tanh(slope*(diff-.35*diff[...,(2,0,1)]))
        return engrave
    if family!="scatter":
        raise KeyError(family)
    tint=g.uniform(.09,.28,3)
    absorption=g.uniform(.01,.085,3)
    def scatter(x):
        c=diagonals(x)
        idx=(c@h.LIGHT).argmax(2)
        high=np.take_along_axis(c,idx[...,None,None],axis=2)[:,:,0]
        base=x*(1.-absorption*(1.-high))
        return base+(1.-base)*tint*high[...,(1,2,0)]**2
    return scatter


def make(spec):
    t=transform(spec["family"],spec["transform"])
    frames=[image(spec["pattern"],spec["image"])]
    for i in range(4):
        a=frames[i]
        assert a.shape==(N,N,3) and a.dtype==np.float64 and np.all((0.<=a)&(a<=1.))
        a.flags.writeable=False
        if i<3:
            frames.append(t(a))
    return tuple(frames)


def sources():
    assert all(sha(D/p)==v for p,v in PRIOR.items())
    plan=(D/"BANDFIELD.md").read_text().split("\n## Ölçümler",1)[0].rstrip()+"\n"
    assert hashlib.sha256(plan.encode()).hexdigest()==PLAN
    return {**h.sources(),**PRIOR,**{k:sha(D/k) for k in ("bandfield.py","test_bandfield.py")}}


def weights():
    trials=read("orbitband")["trials"]
    values={k:trials[k][-1]["w"] for k in NEW}
    assert all(b.valid(w) for w in values.values())
    assert values["zero"][-1]==0. and values["low"][-1]==1./32.
    return values


def predict(x,p,q,w):
    m,z=b.design(*(v.reshape(-1,3) for v in (x,p,q)))
    lo,hi=rgb.bounds(q)
    out={}
    for key in NEW:
        d=b.output(m,z,np.array(w[key])).reshape(q.shape)
        diff=rgb.protect(q,d)
        y=q+diff
        assert np.all((lo<=diff)&(diff<=hi)) and np.all((-1.e-12<=y)&(y<=1.+1.e-12))
        out[key]=y
    return out


summarize=FunctionType(h.aggregate.__code__,dict(h.aggregate.__globals__,NAMES=NAMES))


def aggregate(cases):
    out=summarize(cases)
    for name,row in out.items():
        for ref in REFS:
            row["worse"][ref]={f:sum(r[name][f]>r[ref][f]+1.e-10 for r in cases.values())
                               for f in ("rms","mae","detail","reverse")}
    return out


def groups(cases,old):
    labels=(*h.FAMILIES,*h.PATTERNS) if old else (*FAMILIES,*PATTERNS)
    return {"all":aggregate(cases),**{g:aggregate({k:r for k,r in cases.items() if g in k.split("/")})
                                     for g in labels}}


def collect(old,models,controls,w):
    cases={c:{} for c in CODES}
    inputs=[]
    for spec in (h.specs() if old else specs()):
        x,p,q,r=frames=(h.make if old else make)(spec)
        inputs.append(h.info(spec,frames))
        new=predict(x,p,q,w)
        outputs={**h.predict(x,p,q,models,controls),**new}
        for code in CODES:
            target,base=h.encode(r,code),h.encode(q,code)
            cases[code][spec["key"]]={name:h.f.measure(h.encode(y,code),target,base)
                                      for name,y in outputs.items()}
    return dict(inputs=inputs,cases=cases,groups={k:groups(v,old) for k,v in cases.items()})


def run():
    pins=sources()
    w,controls,models=weights(),h.weights(),h.f.l.load()
    result=dict(pins=pins,plan=PLAN,weights=w,controls=controls,names=list(NAMES),phase=0,trust=1.)
    for k in ("heldfield","hybrid"):
        result[k]=collect(k=="heldfield",models,controls,w)
        print(k,"complete",flush=True)
    assert pins==sources()
    return result


def verify(data):
    assert data["pins"]==sources() and data["plan"]==PLAN and data["weights"]==weights()
    assert data["controls"]==h.weights() and data["names"]==list(NAMES)
    assert data["phase"]==0 and data["trust"]==1.
    prior=read("heldfield")
    assert prior["names"]==list(h.NAMES) and prior["pins"]==h.sources() and prior["weights"]==data["controls"]
    assert prior["inputs"]==data["heldfield"]["inputs"]
    hashes=set()
    for k in ("heldfield","hybrid"):
        old=k=="heldfield"
        part=data[k]
        items=list(h.specs() if old else specs())
        assert part["inputs"]==[h.info(s,(h.make if old else make)(s)) for s in items]
        assert tuple(part["cases"])==tuple(part["groups"])==CODES
        x={v["frames"]["X"] for v in part["inputs"]}
        assert len(x)==72 and not x&hashes
        hashes.update(x)
        for code,cases in part["cases"].items():
            assert list(cases)==[s["key"] for s in items] and len(cases)==72
            assert groups(cases,old)==part["groups"][code]
            for key,r in cases.items():
                assert tuple(r)==NAMES and r["Q"]["defined"]==0
                if old:
                    assert {n:r[n] for n in h.NAMES}==prior["cases"][code][key],(code,key)
                for a in r.values():
                    assert a["zero"]==r["Q"]["zero"]
                    assert a["zero"]+a["defined"]+a["silent"]==56**2
                    assert 0<=a["reverse"]<=a["defined"] and abs(a["cosine_sum"])<=a["defined"]+1.e-8
                    assert 0.<=a["mae"]<=a["rms"]+h.f.EPS and a["rms"]<=a["peak"]+h.f.EPS
                    assert a["peak"]<=255.+h.f.EPS and 0.<=a["detail"]<=510.+h.f.EPS
                    assert all(0<=i<n for i,n in zip(a["at"],(56,56,3),strict=True))
            if old:
                for group,rows in prior["groups"][code].items():
                    for method,r in rows.items():
                        fresh=part["groups"][code][group][method]
                        assert {**fresh,"worse":{a:fresh["worse"][a] for a in r["worse"]}}==r
    return True


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    if sys.argv[1:]==["--rerun"]:
        result=run()
        assert verify(result)
        write("bandfield",result)
    elif sys.argv[1:]==["--check"]:
        result=run()
        assert verify(result) and result==read("bandfield")
    elif len(sys.argv)>1:
        raise SystemExit("--rerun ile üretin veya --check ile birebir karşılaştırın")
    assert verify(read("bandfield"))
