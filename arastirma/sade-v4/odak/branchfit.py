"""Faz 0. P artımındaki ham RGB adımı için sürekli ceza. Tanı bankası eğitimden sonra açılır."""
import os,sys
from pathlib import Path
sys.dont_write_bytecode=True
for k in ("OPENBLAS_NUM_THREADS","BLIS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[k]="1"
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import numpy as np
import stylepair as sp
from summary import D,sha,read,write
from scipy.optimize import minimize
from lockfit import stages,STAGES,stats
from groveplan import ACTIVE
from sparsegrey import scalar
from sprigfit import features

COUNT=22
SEED=2241673
N=4096
KNEE=.75
EXTRA=("b_root_residual_r","b_root_residual_g","b_root_residual_b","gated_a_dark_b","gated_t_curve_b","gated_t_sat")
RUNS={"plain":0.,"mild":.5,"strong":3.,"steep":16.,"high":80.,"tight":400.,"firm":2000.,"limit":10000.,"broad":10000.}
EPS=1.e-10


def extra(x,p,q):
    a,b=p-x,q-p
    t=b-a
    u=(t*t).sum(1,keepdims=True)
    gate=u/(u+(30./255.)**2)
    z=x-x.mean(1,keepdims=True)
    v=(z*z).sum(1)
    r=b-b/np.sqrt(1.+16.*b*b)
    h=t[:,2]
    return gate*np.column_stack((r,a[:,2]/(1.+8.*x[:,2]),h*abs(h)/(1./32.+x[:,2]+abs(h)),
                                 t.mean(1)*v/(v+(18./255.)**2)))


def basis(x,p,q):
    raw=scalar(x,p,q)
    m=np.column_stack([raw[k]for k in ACTIVE])
    return np.column_stack((m,extra(x,p,q))),features(x,p,"signed")


def generate(seed=SEED,count=N):
    # İdeal eşleşmeye yakın ve çelişen iki ölçüm. Bankadan hiçbir yama yok.
    rng=np.random.default_rng(seed)
    x=rng.uniform(.01,.92,(count,3))
    x[:count//2]*=.18
    mag=rng.uniform(5.,62.,(count,1))
    p=np.clip(x+rng.normal(size=x.shape)*mag/255.,0.,254./255.)
    q=np.clip(p+rng.normal(size=x.shape)*mag/255.,0.,1.)
    return x,p,q


def secants(x,p,q):
    base,c=basis(x,p,q)
    out=[]
    for i in range(3):
        m,z=basis(x,p+np.eye(3)[i]/255.,q)
        # İki bağımsız satır yeterli. Değişmeyen iki kanalın farklı eşikleri yok.
        a=(m-base)*255.
        d=(z-c)*255.
        np.testing.assert_allclose(d[:,(i+1)%3],d[:,(i+2)%3],atol=1.e-12,rtol=0.)
        out.append(np.stack([np.column_stack((a,d[:,j]))for j in (i,(i+1)%3)],axis=1))
    return np.concatenate(out)


def energy(A,w):
    z=(A@w).reshape(-1,2)
    peak=abs(z).max(1)
    return dict(pairs=len(z),over=int((peak>1.+EPS).sum()),peak=float(peak.max()),
               p99=float(np.quantile(peak,.99)),rms=float(np.sqrt(np.mean(peak**2))),
               penalty=float(np.mean(np.maximum(abs(z)-KNEE,0.)**2)))


def solve(mats,diffs,start,alpha):
    U=np.eye(len(mats[0]))
    U[:COUNT,:COUNT]=np.linalg.inv(np.linalg.cholesky(mats[0,:COUNT,:COUNT]).T)
    norm=U.T@mats@U
    a=diffs@U[:-1,:-1]
    def goal(z):
        raw=a@z[:-1]
        err=raw-np.clip(raw,-KNEE,KNEE)
        return z[-1]+alpha*np.mean(err*err),np.r_[2.*alpha/len(a)*(err@a),1.]
    def limit(z):
        v=np.r_[z[:-1],1.]
        return z[-1]-norm@v@v
    def jac(z):
        return np.column_stack((-2.*(norm@np.r_[z[:-1],1.])[:,:-1],np.ones(len(norm))))
    init=np.r_[np.linalg.solve(U[:-1,:-1],start),1.]
    result=minimize(goal,init,method="SLSQP",jac=True,bounds=[(None,None)]*COUNT+[(0.,1.)]*6+[(None,None)],
           constraints=dict(type="ineq",fun=limit,jac=jac),options=dict(ftol=1.e-10,maxiter=300))
    w=np.rint(8192.*(U[:-1,:-1]@result.x[:-1]))/8192.
    return w,dict(success=bool(result.success),status=int(result.status),target=float(result.fun))


def bank(folder):
    return [(np.column_stack((m,extra(*ref[:3]))),features(*ref[:2],"signed"),ref)for m,ref in sp.a.gf.data(folder)]


def assess(rows,w):
    scores={k:[]for k in STAGES}
    counts=[]
    for m,z,r in rows:
        x,p,q,n1,n3=r
        raw=(m@w[:COUNT])[:,None]+z@w[COUNT:]
        out=stages(q,raw)
        for k,v in zip(STAGES,out,strict=True):
            scores[k].append(stats(v,x,q,n1,n3).tolist())
        exact=np.all(q==n3,axis=1)
        norm=lambda v:np.hypot(v[:,0]-v[:,1],v[:,2]-v[:,1])*255.
        counts.append([int((exact&(norm(out[j])<norm(q)-1.e-9)).sum())for j in (1,5)])
    return scores,counts


def startpoint():
    before=read("stylepair")
    assert before["phase"]==0 and before["tiles"]==96
    old=before["trials"]["signed"]["no_loss"][-1]
    assert old["passed"]
    w=np.asarray(old["weights"])
    return np.r_[w[:16],np.zeros(6),w[16:]],np.array(old["violations"]),np.asarray(before["reference"])


def costs(scores,b):
    return np.array([sp.targets(s,b,"no_loss")for s in scores.values()])


def supplement():
    return secants(*generate(SEED+2,8*N)).reshape(-1,COUNT+6)


def train(folder):
    rows=bank(folder)
    g=np.stack([sp.a.gp.block(*v)for v in rows])
    start,ctrl,ref=startpoint()
    M,labels=sp.setup(g,ref,"no_loss")
    A=secants(*generate()).reshape(-1,COUNT+6)
    baseline=energy(A,start)
    print("signed",baseline,flush=True)
    trials={}
    for k,alpha in RUNS.items():
        if k=="broad":A=np.concatenate((A,supplement()))
        prior=start.copy()
        shift=ctrl.max(0)-ctrl[0]
        hist=trials[k]=[]
        for it in range(4):
            H=M.copy()
            H[:,-1,-1]+=shift
            w,solveinfo=solve(H,A,prior,alpha)
            scores,loss=assess(rows,w)
            err=costs(scores,ref)
            proof=energy(A,w)
            passed=bool(err.max()<0.)
            hist.append(dict(weights=w.tolist(),fit=solveinfo,measures=scores,loss=loss,synthetic=proof,
                passed=passed,correction=shift.tolist(),violations=err.tolist()))
            print(k,it,passed,round(float(err.max()),7),labels[err.max(0).argmax()],proof,flush=True)
            if passed:break
            shift=err.max(0)-err[0]
            prior=w
    return dict(phase=0,tiles=96,seed=SEED,styles=list(sp.STYLES),labels=labels,terms=[*ACTIVE,*EXTRA],
                stages=list(STAGES),knee=KNEE,penalties=RUNS,grams=g.tolist(),baseline=baseline,trials=trials)

def frozen(d):
    # Yalnız yeni sentetik dizinin sayılarıyla sırala. Eski tanı bankası henüz açılmadı.
    data=secants(*generate(SEED+1,4*N)).reshape(-1,COUNT+6)
    scores={"signed":energy(data,startpoint()[0])}
    for name,h in d["trials"].items():scores[name]=energy(data,np.array(h[-1]["weights"]))
    eligible=[k for k,h in d["trials"].items()if h[-1]["passed"]]
    winner=min(eligible,key=lambda k:tuple(scores[k][v]for v in ("over","peak","rms")))
    return dict(validation=scores,selected=winner)


def screen(d):
    # Ağırlıklar ve seçim tamamen sabit. Önceki bankayı yalnız burada kullan.
    assert d["freeze"]==frozen(d)
    import crossstep as old
    from rgbprojection import protect
    bank=old.bank
    prior=read("sprigjoint")
    assert prior["tiles"]==96 and prior["phase"]==0
    control=prior["trials"]["common/16"][-1]
    assert control["passed"]
    names=["common/16","signed",*RUNS]
    w=np.stack([startpoint()[0],*[h[-1]["weights"]for h in d["trials"].values()]])
    def evaluate(raw):
        a=raw/1020.
        x,p,q=a[:,:,1,1].transpose(1,0,2)
        m,z=basis(x,p,q)
        e,v,y=old.leaf.sc.outputs(m[:,:16].copy(),x,p,q,"signed",np.array(control["weights"]))
        base=old.stages(q+v,y,old.carrier.carry(q,e,y,"common"))
        final=[base]
        for coeff in w:
            delta=(m@coeff[:COUNT])[:,None]+z@coeff[COUNT:]
            y=q+protect(q,delta)
            final.append(old.stages(q+delta,y,y))
        return np.stack(final,1),old.cell.encode(old.carrier.v3(a))
    raw=bank.samples()
    assert bank.digest(raw)==bank.PIN
    first,ref=evaluate(raw)
    results={}
    for label,moves in zip(bank.CASES,bank.MOVES,strict=True):
        chunks,reference=[],[]
        for move in moves:
            pts=raw.copy()
            pts[:,1:,1,1]+=move
            y,u=evaluate(pts)
            chunks.append(old.steps(y-first))
            reference.append(old.steps(u-ref))
        rec=results[label]={}
        for k in ("colour","rgb"):
            a=np.concatenate([v[k]for v in chunks])
            u=np.concatenate([v[k]for v in reference])
            rec[k]=dict(all=old.tally(a,np.ones(len(u),bool)),stable=old.tally(a,u==0))
        print(label,"RGB",np.asarray(rec["rgb"]["stable"]["over"])[:,[0,1,4]].T.tolist(),flush=True)
    return dict(results=results,names=names,bank=bank.PIN,stages=list(old.STAGES),centres=bank.N)



def pins():
    files=("branchfit.py","test_branchfit.py","evidence/stylepair.json","sprigjoint.py",
           "evidence/sprigjoint.json","crossstep.py","evidence/crossstep.json","crossleaf.py",
           "sprigcell.py","sprigcarry.py","cell.py","nullprobe.py","test_nullprobe.py")
    return {**sp.pins(),**{k:sha(D/k)for k in files}}


def checkbank(data):
    ref=read("crossstep")
    assert data["bank"]==ref["bank"] and data["centres"]==ref["centres"]
    assert data["names"]==["common/16","signed",*RUNS] and data["stages"]==ref["stages"]
    assert tuple(data["results"])==("P","Q","opposite")
    for tag,row in data["results"].items():
        for key in ("colour","rgb"):
            for subset in ("all","stable"):
                r=row[key][subset]
                old=ref["results"][tag][key][subset]
                assert r.keys()==old.keys() and r["n"]==old["n"]
                for field in r.keys()-{"n"}:
                    np.testing.assert_allclose(r[field][0],old[field][0],atol=EPS,rtol=0.)
                n=np.array(r["over"])
                assert n.shape==(len(data["names"]),5) and np.all((n>=0)&(n<=r["n"]))
                np.testing.assert_array_equal(n>0,np.array(r["peak"])>1.+EPS)
                np.testing.assert_array_equal(np.diff(n,axis=1),np.subtract(r["added"],r["gone"]))
                np.testing.assert_array_equal(n[:,-1],np.sum(r["first_stored"],axis=1))
                # Yeni yöntemlerde taşıma yok.
                for field in ("added","gone"):
                    assert not np.array(r[field])[1:,1].any()
                np.testing.assert_array_equal(np.array(r["peak"])[1:,1],np.array(r["peak"])[1:,2])


def verify(d,replay=False):
    assert d["phase"]==0 and d["tiles"]==96 and d["seed"]==SEED and d["knee"]==KNEE
    assert d["styles"]==list(sp.STYLES) and d["terms"]==[*ACTIVE,*EXTRA] and d["stages"]==list(STAGES)
    assert d["penalties"]==RUNS and tuple(d["trials"])==tuple(RUNS) and d["pins"]==pins()
    assert sp.c.SITES==[(i,j)for i in range(8)for j in range(16)if (2*i+j)%4==0]
    g=np.array(d["grams"])
    assert g.shape==(3,32,32)
    ref=read("stylepair")
    assert ref["pins"]==sp.pins()
    np.testing.assert_allclose(sp.subsample(g,[*range(16),*range(22,28)]),
            sp.subsample(np.array(ref["grams"]),list(range(22))),atol=1.e-9,rtol=0.)
    start,ctrl,base=startpoint()
    mats,labels=sp.setup(g,base,"no_loss")
    assert d["labels"]==labels and len(labels)==15
    a=secants(*generate()).reshape(-1,COUNT+6)
    assert energy(a,start)==d["baseline"]
    for name,hist in d["trials"].items():
        assert 1<=len(hist)<=4
        if name=="broad":a=np.concatenate((a,supplement()))
        shift=ctrl.max(0)-ctrl[0]
        for i,r in enumerate(hist):
            assert r["correction"]==shift.tolist() and tuple(r["measures"])==STAGES
            w=np.asarray(r["weights"])
            assert w.shape==(28,) and np.isfinite(w).all() and np.all((w[22:]>=0.)&(w[22:]<=1.))
            np.testing.assert_array_equal(w*8192.,np.rint(w*8192.))
            assert r["synthetic"]==energy(a,w)
            errors=costs(r["measures"],base)
            assert errors.shape==(7,15) and r["violations"]==errors.tolist()
            u=np.r_[w,1.]
            np.testing.assert_allclose(mats@u@u,errors[0],atol=1.e-9,rtol=0.)
            assert r["passed"]==bool(errors.max()<0.) and (not r["passed"]or i+1==len(hist))
            shift=errors.max(0)-errors[0]
    assert d["freeze"]==frozen(d)
    checkbank(d["bank"])
    if replay:assert d["bank"]==screen(d)


def build(folder):
    data=train(folder)
    data["freeze"]=frozen(data)
    data["bank"]=screen(data)
    data["pins"]=pins()
    verify(data)
    return data


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--train",type=Path)
    p.add_argument("--write",action="store_true")
    p.add_argument("--rerun",action="store_true")
    args=p.parse_args()
    if args.train:
        data=build(args.train)
        if args.write:write("branchfit",data)
        else:assert read("branchfit")==data
    else:
        if args.write:p.error("--write için --train gerekli")
        data=read("branchfit")
        verify(data,args.rerun)
    print("Doğrulandı",data["freeze"]["selected"])
