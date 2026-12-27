"""Sabit 32.768 merkezde güven, faz ve tek gözlem tanısı. İşlemci, 3,00."""
import nullprobe as old
import gapmodel as model
import gaptrace
from summary import D,read,sha,write
import numpy as np

bank=old.bank
LEVELS=(100,75,50,25,0)
PARENTS=("helium","horizon")
NAMES=(*PARENTS,"zircon","opal","galena","umber")
PINS={"evidence/nullprobe.json":"5da3a507d50e2c2e25eae6c1ffc086da6d69fd9b1269a7c77f677ed8a62e078d",
      "evidence/gaptrace.json":"a054ba1c744e0b640b297536e3f466aafd643867233f584b437b76a02f2a553b"}


def sources():
    files=["gapprobe.py","gapmodel.py","gapplan.py","gapfit.py","evidence/gapfit.json",
           *old.sources(),*PINS]
    hashes={f:sha(D/f)for f in files}
    assert all(hashes[f]==h for f,h in PINS.items())
    assert old.sources()==read("nullprobe")["inputs"]
    return hashes


def trace():
    data=read("gaptrace")
    delta=gaptrace.verify(data)
    out={}
    n=data["pixels"]*len(data["cases"])
    for j in range(6):
        row=out[str(j+1)]={}
        for key,i in (("scene",0),("wall",3)):
            full,zero,valid=[sum(v["flags"][j][k]for v in data["cases"].values())for k in range(i,i+3)]
            row[key]=dict(gap1=full,gap0=zero,partial=n-full-zero,valid=valid)
            if j in (1,2):
                assert zero==valid==n and full==0
        for key in ("helium","no_light","double_f","no_delta"):
            a=np.asarray([v[key][j]for v in data["cases"].values()])
            row[key]=dict(mean=float(a[:,0].sum()/(3*n)),peak=int(a[:,3].max()),
                          scene_delta=int(a[:,1].sum()),wall_delta=int(a[:,2].sum()),
                          improved=int(sum(v[key][j][0]<v["helium"][j][0]for v in data["cases"].values())),
                          worse=int(sum(v[key][j][0]>v["helium"][j][0]for v in data["cases"].values())))
            if j in (1,2) and key in ("no_light","double_f"):
                assert not a[:,1:3].any()
    return dict(local_ci_max=delta,per_age=n,ages=out)


def single(patches,slot,move=None):
    # Tek gözlenen katkıyı ve varsa bir kodluk değişimi önce uygula.
    # İki geçişin ara görüntüleri ayrı ayrı sınırlanır.
    x,p,q=patches[:,:,1,1].transpose(1,0,2)
    f=(q-p if slot else p-x)
    if move is not None:
        f=f+move/255.
    y=np.clip(x+(0.6 if slot else 1.)*f,0.,1.)
    z=np.clip(y+(1. if slot else 0.6)*f,0.,1.)
    np.testing.assert_allclose(z,np.clip(x+1.6*f,0.,1.),atol=1.e-15,rtol=0.)
    out=patches.copy()
    out[:,1,1,1]=y
    out[:,2,1,1]=z
    return out


def evaluate(patches,past,slot,level):
    x,p,q=patches[:,:,1,1].transpose(1,0,2)
    # V3 çağrısı, adaylar çıktı ürettikten sonra ayrı yapılır.
    opts=dict(slot=slot,past=past[slot],age=0.,gap=1.-level/100.,
              usable=level==100,change=0. if level==100 else -1.)
    new=model.pic(x,p,q,**opts)
    prior=old.nullmodel.pic(x,p,q,**opts)
    assert tuple(new)==NAMES[2:]
    for name,(parent,_)in model.PLAN.items():
        if level==100:
            np.testing.assert_array_equal(new[name],prior[parent])
    for i in (0,1):
        np.testing.assert_array_equal(new[NAMES[2+i]],new[NAMES[4+i]])
    z=np.stack([prior[p]for p in PARENTS]+list(new.values()),axis=1)
    assert z.dtype==np.float64 and np.isfinite(z).all() and z.min()>=0. and z.max()<=1.
    return z


def check_earlier(stats,prior):
    for g,a in stats.items():
        for k,y in a.items():
            original=prior[g][k]
            assert (original[6:]==y[:2])if isinstance(y,list)else(original==y),(g,k)


def step(a,b):
    raw=old.delta(255.*a,255.*b)
    q=old.delta(old.quant(a),old.quant(b))
    return dict(n=len(a),raw_peak=raw.max(0).tolist(),rounded_peak=q.max(0).tolist(),
                new=(q>1).sum(0).tolist(),raw_over=(raw>1.+1.e-10).sum(0).tolist())


def ordinary(patches):
    prior=read("nullprobe")
    x,p,q=patches[:,:,1,1].transpose(1,0,2)
    past=(p-x,q-p)
    dark=np.tile((x@[.25,.5,.25])<=.105,6)
    base={(s,l):evaluate(patches,past,s,l)for s in (0,1)for l in LEVELS}
    first=old.v3(patches)
    phases={str(l):step(base[0,l],base[1,l])for l in LEVELS}
    ramps={str(s):{str(l):step(base[s,l+25],base[s,l])for l in LEVELS[1:]}for s in (0,1)}
    result={}
    for tag,moves in zip(bank.CASES,bank.MOVES,strict=True):
        chunks={key:[]for key in base}
        for move in moves:
            changed=patches.copy()
            changed[:,1:,1,1]=(patches[:,1:,1,1]*1020.+move)/1020.
            test={key:evaluate(changed,past,*key)for key in base}
            other=old.v3(changed)
            for key,value in test.items():
                chunks[key].append(old.measure(first,other,base[key],value))
        entries=result[tag]={}
        for (s,l),part in chunks.items():
            a=old.tally(part,dark)
            entries.setdefault(str(l),{})[str(s)]=a
            if l in (100,0):
                check_earlier(a,prior["results"][tag][f"trust{l//100}_slot{s}"])
        assert entries["100"]["0"]==entries["100"]["1"]
        print(tag,[(k,[r["all"]["new"] for r in row.values()])for k,row in entries.items()],flush=True)
    return dict(results=result,phases=phases,ramps=ramps)


def missing(patches):
    x,p,q=patches[:,:,1,1].transpose(1,0,2)
    past=(p-x,q-p)
    dark=np.tile((x@[.25,.5,.25])<=.105,6)
    result={}
    phases=[]
    for slot in (0,1):
        sample=single(patches,slot)
        base=evaluate(sample,past,slot,0)
        first=old.v3(sample)
        phases.append((first,base))
        parts=[]
        for move in bank.MOVES[0,:,0]/4.:
            changed=single(patches,slot,move)
            trial=evaluate(changed,past,slot,0)
            parts.append(old.measure(first,old.v3(changed),base,trial))
        result[str(slot)]=old.tally(parts,dark)
        print("single",slot,result[str(slot)]["all"]["new"],flush=True)
    (ref0,y0),(ref1,y1)=phases
    result["phase_change"]=old.tally([old.measure(ref0,ref1,y0,y1)],dark[:bank.N])
    result["phase_all"]=step(y0,y1)
    return result


def run():
    hashes=sources()
    patches=bank.samples()
    assert bank.digest(patches)==bank.PIN==read("nullprobe")["bank_sha256"]
    assert tuple(model.PLAN.values())==(("helium",False),("horizon",False),("helium",True),("horizon",True))
    inputs=patches.astype(float)/1020.
    doc=dict(inputs=hashes,bank_sha256=bank.PIN,names=list(NAMES),trust=list(LEVELS),
             seed=bank.SEED,centres=bank.N,numpy=np.__version__,strength=3.,reference="V3",
             gaptrace=trace(),ordinary=ordinary(inputs),single=missing(inputs))
    assert sources()==hashes
    return doc


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    write("gapprobe",run())
