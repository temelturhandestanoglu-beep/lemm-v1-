"""Yalnız faz 0. Stildeki iki NVIDIA uzaklığının ortak iyileşme olurluluğu."""
import sys,os,json
from pathlib import Path
sys.dont_write_bytecode=True
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[k]="1"
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import numpy as np
from scipy.optimize import minimize
from PIL import Image
import calibration as c
import sprigfit as s
import arborfit as a
import stylebound as sb
from summary import D,read,write,sha
from tonalfit import stats,GOAL
import runpy
boost=runpy.run_path(str(D.parent/"koruma/quiet/quiet.py"))["boost"]

STYLES=c.STYLES
COLUMNS=("N1","X","Q","N3")
SCHEMES=("pooled","no_loss","effects","relative","equal")
CASES={"signed":list(range(22)),"soft":[*range(16),22,23,24],"union":list(range(25))}


def reference(folder,style,ref):
    # V3 yalnız ölçüt. X için tek piksellik komşuluk da aynı 120x120 eğitim bölgesinde.
    assert c.SITES==[(i,j)for i in range(8)for j in range(16)if (2*i+j)%4==0]
    x,p,q,n1,n3=ref
    panels=[]
    f=folder/f"witcher3_{style}_1pass.jpg"
    assert sha(f)==json.loads((D.parent/"koruma/pins.json").read_text())[f.name]
    with Image.open(f) as im:
        for i,j in c.SITES:
            l,t=120*j+5,192+120*i+5
            panels.append(np.asarray(im.crop((l,t,l+110,t+110)))/255.)
    xpad=np.stack(panels)
    np.testing.assert_array_equal(xpad[:,1:-1,1:-1].reshape(-1,3),x)
    def extend(z):return np.pad(z.reshape(32,108,108,3),((0,0),(1,1),(1,1),(0,0)),mode="edge")
    d=boost(*(u.reshape(-1,110,3) for u in (xpad,extend(p),extend(q))))
    y=q+d.reshape(32,110,110,3)[:,1:-1,1:-1].reshape(-1,3)
    return stats(y,x,q,n1,n3)


def blocks(folder):
    grams,grey,baseline,rows=[],[],[],[]
    for style,(m,r) in zip(STYLES,a.gf.data(folder),strict=True):
        x,p,q,n1,n3=r
        z=np.concatenate((s.features(x,p,"signed"),a.features(x,p,q,"soft")),axis=-1)
        assert z.shape==(373248,3,9)
        assert abs(z.sum(1)).max()<1.e-14
        grams.append(a.gp.block(m,z,r))
        u=np.column_stack([(v-q).mean(1)*255. for v in (n1,n3,x,p)])
        grey.append(u.T@u/len(u))
        baseline.append(reference(folder,style,r))
        rows.append((m,z,r))
    return np.stack(grams),np.stack(grey),np.stack(baseline),rows


def subsample(grams,ids):
    ix=ids+[-4,-3,-2,-1]
    return grams[:,ix][:,:,ix]


def setup(grams,ref,mode):
    assert mode in SCHEMES
    lim=sb.budgets(np.array(read("stylebound")["blocks"]))
    limits=np.array(ref)
    if mode in ("equal","relative","effects"):
        t=lim["relative" if mode=="effects"else mode]
        if mode!="effects":limits[:,0]=np.minimum(limits[:,0],t[:,0])
        limits[:,1:3]=t[:,1:]
    mats=[]
    labels=[]
    def form(g,col,sign,threshold,tag):
        f=np.zeros((len(g)-3,len(g)-3))
        f[:-1,:-1]=g[:-4,:-4]
        if col is not None:
            f[-1,:-1]=f[:-1,-1]=-g[:-4,col]
            f[-1,-1]=g[col,col]
        f[-1,-1]-=threshold**2
        mats.append(f*sign)
        labels.append(tag)
    for k,g,t in zip(STYLES,grams,limits,strict=True):
        for i in ((0,3) if mode=="pooled" else range(4)):
            form(g,(-4,-2,None,-3)[i],(1.,-1.,-1.,1.)[i],t[i],k+"/"+COLUMNS[i])
    if mode in ("pooled","no_loss","effects"):
        for label,v,col,sign in zip(COLUMNS[:3],GOAL,(-4,-2,None),(1.,-1.,-1.),strict=True):
            if mode!="effects" or label=="N1":form(grams.mean(0),col,sign,v,"pooled/"+label)
    return np.stack(mats),labels


def dual(mats,z):
    m=np.einsum("i,ijk->jk",z,mats)
    h=m[:-1,:-1]
    np.linalg.cholesky(h)
    w=-np.linalg.solve(h,m[:-1,-1])
    x=np.r_[w,1.]
    values=mats@x@x
    return float(x@m@x),values,w


def optimum(mats):
    n=len(mats[0])-1
    pos=np.flatnonzero(mats[:,0,0]>0.)
    avg=mats[pos,:n,:n].mean(0)
    u=np.eye(n+1)
    u[:n,:n]=np.linalg.inv(np.linalg.cholesky(avg).T)
    norm=u.T@mats@u
    start=np.zeros(len(mats))
    start[pos]=1./len(pos)
    def f(z):
        try:
            val,g,w=dual(norm,z)
            return -val,-g
        except np.linalg.LinAlgError:
            h=np.einsum("i,ijk->jk",z,norm)[:n,:n]
            d,v=np.linalg.eigh(h)
            return 1.e5*(1.-d[0]),-1.e5*(norm[:,:n,:n]@v[:,0]@v[:,0])
    result=minimize(f,start,jac=True,method="SLSQP",bounds=[(0.,1.)]*len(start),
            constraints=dict(type="eq",fun=lambda z:z.sum()-1.,jac=lambda z:np.ones_like(z)),
            options=dict(maxiter=500,ftol=1.e-12))
    z=np.maximum(0.,result.x)
    z/=z.sum()
    return z



def ideal(grams,grey,free_colour=False):
    # Üç ayrı skaler hedefi ve bunlara dik herhangi bir skaler kalıntıyı serbest bırak.
    size=16 if free_colour else len(grams[0])-20
    result=[]
    for j,b in enumerate(grams):
        h=np.zeros((size+16,size+16))
        columns=slice(0,16)if free_colour else slice(16,-4)
        h[:size,:size]=b[columns,columns]
        h[:size,-4:]=b[columns,-4:]
        h[-4:,:size]=b[-4:,columns]
        h[-4:,-4:]=b[-4:,-4:]
        t=slice(size+4*j,size+4*j+3)
        weak=b[-4:,-4:]-grey[j]if free_colour else grey[j]
        h[t,t]=weak[:3,:3]
        h[t,-4:]=weak[:3]
        h[-4:,t]=weak[:,:3]
        h[size+4*j+3,size+4*j+3]=1.
        result.append(h)
    return np.stack(result)


def targets(ms,b,mode):
    scores=np.square(np.array(ms))
    pooled=scores.mean(0)
    refs=np.square(b)
    assert mode in ("pooled","no_loss")
    a0=(scores-refs)[...,[0,3]].reshape(-1) if mode=="pooled" else ((scores-refs)*[1.,-1.,-1.,1.]).reshape(-1)
    return np.r_[a0,(pooled[:3]-GOAL**2)*np.array([1.,-1.,-1.])]


def weights(mats,limits,start):
    n=len(start)
    size=16
    # Normalize the largest brightness correlations while keeping the box on chroma.
    base=mats[0,:size,:size]
    u=np.eye(n+1)
    u[:size,:size]=np.linalg.inv(np.linalg.cholesky(base).T)
    norm=u.T@mats@u
    def phi(x):
        a=np.r_[x[:-1],1.]
        return x[-1]-(norm@a@a)
    def jac(x):
        g=norm@np.r_[x[:-1],1.]
        return np.column_stack((-2.*g[:,:-1],np.ones(len(norm))))
    initial=np.r_[np.linalg.solve(u[:-1,:-1],start),1.]
    result=minimize(lambda x:x[-1],initial,jac=lambda x:np.eye(1,len(x),len(x)-1)[0],
        method="SLSQP",bounds=[(None,None)]*size+limits+[(None,None)],
        constraints=dict(type="ineq",fun=phi,jac=jac),options=dict(ftol=1.e-11,maxiter=500))
    w=u[:-1,:-1]@result.x[:-1]
    return w



# Bütün doğrusal sertifikalarda renk katsayıları serbest. Gerçek tanıkta
# Signed dilimleri [0,1], Soft son terimi seçilen mutlak sınır içinde.
TRIALS={"signed":("signed",None),"soft":("soft",.125),"soft375":("soft",.375),"union":("union",.125)}
GRID=10**7
UNITS=100000


def valid(w,tag,cap):
    if len(w)!=len(CASES[tag])or not np.isfinite(w).all() or not np.array_equal(w*8192.,np.rint(w*8192.)):
        return False
    if tag!="soft" and not np.logical_and(w[16:22]>=0.,w[16:22]<=1.).all():return False
    return tag=="signed" or abs(w[-1])<=cap


def choose(modified,initial,tag,cap):
    bounds=([(0.,1.)]*6 if tag!="soft"else [])+([(None,None)]*2+[(-cap,cap)]if tag!="signed"else [])
    return np.rint(8192.*weights(modified,bounds,initial))/8192.


def trial(g,b,rows,tag,cap,mode,cache):
    ids=CASES[tag]
    block=subsample(g,ids)
    mats,keys=setup(block,b,mode)
    bank=[(m,z[:,:,[i-16 for i in ids[16:]]],ref)for m,z,ref in rows]
    initial=dual(mats,optimum(mats))[2]
    correction=np.zeros(len(mats))
    hist=[]
    for j in range(4):
        modified=mats.copy()
        modified[:,-1,-1]+=correction
        w=choose(modified,initial,tag,cap)
        assert valid(w,tag,cap)
        key=(tag,tuple(w))
        if key not in cache:cache[key]=a.assess(bank,w)
        ms,loss=cache[key]
        cost=np.array([targets(v,b,mode)for v in ms.values()])
        slack=cost.max(0)
        ok=bool(slack.max()<0.)
        print(tag,cap,mode,j,round(float(slack.max()),8),keys[slack.argmax()],ok,flush=True)
        hist.append(dict(weights=w.tolist(),correction=correction.tolist(),measures=ms,loss=loss,passed=ok,
                         violations=cost.tolist(),labels=keys))
        if ok:break
        correction=slack-cost[0]
        initial=w
    return hist


def cert(mats):
    # Tamsayı ağırlıkları önce yuvarla, sonra alt sınırı yeniden hesapla.
    u=np.rint(optimum(mats)*GRID).astype(int)
    z=u/u.sum()
    minimum,grad,w=dual(mats,z)
    return dict(units=u.tolist(),bound=int(np.floor((minimum-1.e-7)*UNITS)),
                lower=minimum,weights=w.tolist(),upper=float(grad.max()))


def relaxed(blocks,b,mode):
    mats,labels=setup(blocks,b,mode)
    start=dual(mats,optimum(mats))[2]
    base=mats[mats[:,0,0]>0].mean(0)
    u=np.eye(len(base))
    u[:-1,:-1]=np.linalg.inv(np.linalg.cholesky(base[:-1,:-1]).T)
    norm=u.T@mats@u
    def f(z):
        x=np.r_[z,1.]
        y=norm@x
        r=np.maximum(y@x+.01,0.)
        return r@r,4.*r@y[:,:-1]
    res=minimize(f,np.linalg.solve(u[:-1,:-1],start),jac=True,method="L-BFGS-B",
                 options=dict(maxiter=1000,ftol=1.e-14))
    x=np.r_[u[:-1,:-1]@res.x,1.]
    margin=mats@x@x
    assert max(margin)<0.
    return dict(coords=x[:-1].tolist(),labels=labels,violation=margin.tolist())


def pins():
    files=("stylepair.py","test_stylepair.py","stylebound.py","stylejoint.py",
           "evidence/stylebound.json","evidence/stylejoint.json","sprigfit.py","arborfit.py",
           "gladepair.py","gladefit.py","groveplan.py","sparsegrey.py","tonalfit.py","lockfit.py",
           "lockops.py","rgbprojection.py","../koruma/quiet/quiet.py","evidence/sprigfit.json","evidence/arborfit.json")
    return {**c.sources(),**{k:sha(D/k)for k in files}}


def run(folder):
    src=pins()
    g,h,b,rows=blocks(folder)
    certificate={}
    for tag,ids in CASES.items():
        table=certificate[tag]={}
        for mode in SCHEMES:
            mats,keys=setup(subsample(g,ids),b,mode)
            table[mode]=dict(labels=keys,**cert(mats))
    ideal_cases={label:{mode:relaxed(ideal(g,h,free),b,mode)for mode in SCHEMES}
                     for label,free in (("free_light",False),("free_colour",True))}
    trials={}
    for key,(tag,cap) in TRIALS.items():
        cache={}
        trials[key]={mode:trial(g,b,rows,tag,cap,mode,cache)for mode in ("pooled","no_loss")}
    assert pins()==src
    return dict(phase=0,tiles=96,pins=src,styles=list(STYLES),columns=list(COLUMNS),stages=list(a.fit.STAGES),
                goal=GOAL.tolist(),grams=g.tolist(),grey=h.tolist(),reference=b.tolist(),units=UNITS,
                certificates=certificate,relaxed=ideal_cases,trials=trials)


def verify(d):
    assert d["phase"]==0 and d["tiles"]==96 and d["pins"]==pins()
    assert d["styles"]==list(STYLES) and d["columns"]==list(COLUMNS) and d["stages"]==list(a.fit.STAGES)
    assert d["goal"]==GOAL.tolist() and d["units"]==UNITS
    g,h,b=[np.asarray(d[k])for k in ("grams","grey","reference")]
    assert g.shape==(3,29,29) and h.shape==(3,4,4) and b.shape==(3,4)
    assert np.array_equal(g,g.transpose(0,2,1)) and np.isfinite(b).all() and b.min()>0.
    source=read("stylebound")
    assert source["phase"]==0 and source["tiles"]==96
    np.testing.assert_allclose(g[:,-4:,-4:],np.array(source["blocks"])[:,-4:,-4:],atol=1.e-9,rtol=0.)
    for tag,prior in (("signed","sprigfit"),("soft","arborfit")):
        prev=read(prior)
        assert prev["phase"]==0 and prev["tiles"]==96
        np.testing.assert_allclose(subsample(g,CASES[tag]).mean(0),
                            prev["experiments"][tag]["gram"],atol=1.e-9,rtol=0.)
    assert tuple(d["certificates"])==tuple(CASES)
    for tag,ids in CASES.items():
        assert tuple(d["certificates"][tag])==SCHEMES
        for mode in SCHEMES:
            rec=d["certificates"][tag][mode]
            mats,keys=setup(subsample(g,ids),b,mode)
            assert keys==rec["labels"]
            u=np.array(rec["units"])
            assert u.shape==(len(mats),) and u.dtype.kind=="i" and min(u)>=0 and u.sum()>0
            val,t,w=dual(mats,u/u.sum())
            assert abs(val-rec["lower"])<1.e-10 and abs(t.max()-rec["upper"])<1.e-10
            np.testing.assert_allclose(w,rec["weights"],atol=1.e-10,rtol=0.)
            assert rec["bound"]==int(np.floor((val-1.e-7)*UNITS))
            m=np.einsum("i,ijk->jk",u/u.sum(),mats)
            m[-1,-1]-=rec["bound"]/UNITS
            np.linalg.cholesky(m)
            assert val<=max(t)+1.e-9 and max(t)-val<.001
            print(tag,mode,rec["bound"]/UNITS,round(float(t.max()),7))
    assert tuple(d["relaxed"])==("free_light","free_colour")
    for key,records in d["relaxed"].items():
        assert tuple(records)==SCHEMES
        z=ideal(g,h,key=="free_colour")
        assert np.linalg.eigvalsh(z).min()>-1.e-8
        for mode,r in records.items():
            mats,labels=setup(z,b,mode)
            x=np.r_[r["coords"],1.]
            assert labels==r["labels"] and (mats@x@x).max()<0.
            np.testing.assert_allclose(mats@x@x,r["violation"],atol=1.e-9,rtol=0.)
    assert tuple(d["trials"])==tuple(TRIALS)
    for name,(tag,cap)in TRIALS.items():
        assert tuple(d["trials"][name])==("pooled","no_loss")
        for mode,hist in d["trials"][name].items():
            mats,labels=setup(subsample(g,CASES[tag]),b,mode)
            correction=np.zeros(len(mats))
            assert 1<=len(hist)<=4
            for i,r in enumerate(hist):
                assert r["labels"]==labels and tuple(r["measures"])==tuple(a.fit.STAGES)
                w=np.array(r["weights"])
                assert valid(w,tag,cap)
                np.testing.assert_allclose(correction,r["correction"],atol=1.e-10,rtol=0.)
                score=np.array(list(r["measures"].values()))
                assert score.shape==(7,3,4) and np.isfinite(score).all() and score.min()>=0
                sub=subsample(g,CASES[tag])
                gram_test=np.tile(np.r_[w,np.zeros(4)],(4,1))
                gram_test[0,-4]=gram_test[1,-2]=gram_test[3,-3]=-1.
                direct=np.array([np.diag(gram_test@q@gram_test.T)for q in sub])
                np.testing.assert_allclose(score[0]**2,direct,atol=1.e-9,rtol=0.)
                cost=np.array([targets(v,b,mode)for v in score])
                np.testing.assert_allclose(cost,r["violations"],atol=1.e-10,rtol=0.)
                x=np.r_[w,1.]
                np.testing.assert_allclose(mats@x@x,cost[0],atol=1.e-9,rtol=0.)
                assert r["passed"]==bool(cost.max()<0.) and (not r["passed"] or i==len(hist)-1)
                assert len(r["loss"])==3 and all(len(z)==2 and min(z)>=0 and max(z)<=373248 for z in r["loss"])
                correction=cost.max(0)-cost[0]


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write("stylepair",doc)
    else:verify(read("stylepair"))
