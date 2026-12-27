"""3,00 eğitiminde yalnız X ve P'den öğrenilen sekiz renk kuralının sınırları."""
import sys,os,json
from pathlib import Path
sys.dont_write_bytecode=True
for k in ("OPENBLAS_NUM_THREADS","BLIS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[k]="1"
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import numpy as np
from scipy.optimize import minimize
import slopefamily as sf
import stylepair as sp
from summary import D,sha,read,write

COUNT=40
KEYS=("base","split","dark","x","sat","splitdark","splitx","splitsat")
# Geçici kayıt dışındaki çalıştırmalarda da aynı başlangıç gözlemi korunur.
LOG=(.2711037916655544,.2201696692398738,.2022852577009353,.1783813189988686,
     .23834662540167378,.17903979424795372,.15952692934107734,.17572608989846158)
HISTORY={"channel22.py":"8277829af7eb11bb5fcae4f8cc40c7b7c219fff549c69b6ed08be44cfd0fbc0b",
         "channel22log":"425e7601c46249efe2b918c60d4b9a2e873ef16dda652b07b58260d52bba1784"}


def sources():
    return {k:sha(D/k)for k in ("pigment.py","test_pigment.py","slopefamily.py","stylepair.py",
              "sprigfit.py","gladepair.py","gladefit.py","calibration.py","../koruma/pins.json",
              "evidence/slopefamily.json","evidence/stylepair.json","stylebound.py","evidence/stylebound.json")}


def light(x,p):
    # İlk kırk sütun yalnız a=P-X kullanır. Q bu arayüzden geçmez.
    labels,m=sf.features(x,p,x)
    assert all(k.startswith("a/")for k in labels[:COUNT])and labels[COUNT].startswith("b/")
    return labels[:COUNT],m[:,:COUNT].copy()


def colour(x,p,key):
    if key not in KEYS:raise ValueError(key)
    z=sp.s.segments(p-x,"signed")
    if key.startswith("split"):
        z=(z[:,:,None,:]*np.eye(3)[None,:,:,None]).reshape(len(x),3,-1)
    if key.endswith("x"):u=x
    elif key.endswith("dark"):u=1./(1.+8.*x)
    elif key.endswith("sat"):
        offset=x-x.mean(1,keepdims=True)
        a=(offset*offset).sum(1,keepdims=True)
        u=a/(a+(18./255.)**2)
    else:u=None
    if u is not None:z=np.concatenate((z*(1.-u[:,:,None]),z*u[:,:,None]),axis=-1)
    return z-z.mean(1,keepdims=True)


def collect(folder):
    assert sp.c.SITES==[(i,j)for i in range(8)for j in range(16)if (2*i+j)%4==0]
    pins=json.loads((D.parent/"koruma/pins.json").read_text())
    for style in sp.STYLES:
        ref=tuple(np.stack(sp.c.read(folder,style,pins))/255.)
        assert ref[0].shape==(32*108**2,3)
        _,m=light(*ref[:2])
        yield m,ref


def bounded(mats):
    # channel22 ile aynı amaç, sıfır başlangıç, SLSQP ayarları ve 40 sütun dönüşümü.
    u=np.eye(mats.shape[1])
    u[:COUNT,:COUNT]=np.linalg.inv(np.linalg.cholesky(mats[0,:COUNT,:COUNT]).T)
    m=u.T@mats@u
    init=np.zeros(m.shape[1])
    init[-1]=1.
    def value(z):
        v=np.r_[z[:-1],1.]
        return z[-1]-m@v@v
    def slope(z):return np.column_stack((-2.*(m@np.r_[z[:-1],1.])[:,:-1],np.ones(len(m))))
    limits=[(None,None)]*COUNT+[(0.,1.)]*(len(init)-COUNT-1)+[(None,None)]
    fit=minimize(lambda z:z[-1],init,jac=lambda z:np.eye(1,len(z),len(z)-1)[0],
      method="SLSQP",bounds=limits,constraints=dict(type="ineq",fun=value,jac=slope),
      options=dict(ftol=1.e-10,maxiter=500))
    w=u[:-1,:-1]@fit.x[:-1]
    w[COUNT:]=np.clip(w[COUNT:],0.,1.)
    return w,fit


def combine(mats,z,lo,hi):
    # α_j(−c_j) ve β_j(c_j−1) kutu içinde pozitif olamaz.
    a=np.einsum("i,ijk->jk",z,mats)
    a[COUNT:-1,-1]+=.5*(hi-lo)
    a[-1,COUNT:-1]=a[COUNT:-1,-1]
    a[-1,-1]-=hi.sum()
    return a


def minimum(a):
    h=a[:-1,:-1]
    np.linalg.cholesky(h)
    v=np.r_[-np.linalg.solve(h,a[:-1,-1]),1.]
    return float(v@a@v)


def fit_box(mats):
    w,fit=bounded(mats)
    v=np.r_[w,1.]
    cost=mats@v@v
    z=np.maximum(0.,fit.multipliers)
    z=z/z.sum()
    grad=2.*(np.einsum("i,ijk->jk",z,mats)@v)[COUNT:-1]
    lo=np.where(w[COUNT:]<1.e-7,np.maximum(0.,grad),0.)
    hi=np.where(w[COUNT:]>1.-1.e-7,np.maximum(0.,-grad),0.)
    val=minimum(combine(mats,z,lo,hi))
    return dict(success=bool(fit.success),status=int(fit.status),message=fit.message,objective=float(fit.fun),
                weights=w.tolist(),violations=cost.tolist(),upper=float(cost.max()),lower=val,
                mixture=z.tolist(),lo=lo.tolist(),hi=hi.tolist())


def records(g,ref):
    mats,labels=sp.setup(g,ref,"no_loss")
    return dict(labels=labels,free=sp.cert(mats),box=fit_box(mats))


def show(key,r):
    a,b=r["free"],r["box"]
    print(key,a["lower"],a["upper"],b["lower"],b["upper"],b["status"],flush=True)


def run(folder):
    src=sources()
    prior=read("stylepair")
    assert prior["phase"]==0 and prior["tiles"]==96
    ref=np.array(prior["reference"])
    rows=list(collect(folder))
    labels=light(*[t[:1]for t in rows[0][1][:2]])[0]
    result={}
    for key,original in zip(KEYS,LOG,strict=True):
        g=np.stack([sp.a.gp.block(m,colour(*r[:2],key),r)for m,r in rows])
        item=result[key]=dict(grams=g.tolist(),original=original,**records(g,ref))
        show(key,item)
    assert sources()==src
    return dict(phase=0,tiles=96,styles=list(sp.STYLES),columns=list(sp.COLUMNS),mode="no_loss",
                pins=src,origin=HISTORY,light=labels,reference=ref.tolist(),experiments=result)


def check_free(mats,r):
    units=np.array(r["units"])
    assert units.shape==(15,) and units.dtype.kind=="i" and min(units)>=0 and units.sum()>0
    z=units/units.sum()
    lower,err,w=sp.dual(mats,z)
    np.testing.assert_allclose(r["weights"],w,atol=1.e-9,rtol=0.)
    assert 0.<lower and abs(r["lower"]-lower)<1.e-10 and abs(r["upper"]-max(err))<1.e-9
    assert -1.e-10<=r["upper"]-lower<.0001
    assert int(np.floor((lower-1.e-7)*sp.UNITS))==r["bound"]
    a=np.einsum("i,ijk->jk",z,mats)
    a[-1,-1]-=r["bound"]/sp.UNITS
    np.linalg.cholesky(a)


def check_box(mats,r):
    w,z,lo,hi=[np.asarray(r[k])for k in ("weights","mixture","lo","hi")]
    assert w.shape==(mats.shape[1]-1,) and z.shape==(15,)
    assert lo.shape==hi.shape==w[COUNT:].shape and np.isfinite(w).all()
    assert min(w[COUNT:])>=0. and max(w[COUNT:])<=1.
    assert all(np.isfinite(k).all() and min(k)>=0. for k in (z,lo,hi))
    assert abs(z.sum()-1.)<1.e-12
    v=np.r_[w,1.]
    cost=mats@v@v
    np.testing.assert_allclose(r["violations"],cost,atol=1.e-10,rtol=0.)
    assert abs(max(cost)-r["upper"])<1.e-10
    lower=minimum(combine(mats,z,lo,hi))
    assert 0.<lower and abs(lower-r["lower"])<1.e-10
    assert -1.e-10<=r["upper"]-lower<1.e-6


def verify(doc):
    assert doc["phase"]==0 and doc["tiles"]==96 and doc["pins"]==sources()
    assert doc["styles"]==list(sp.STYLES) and doc["columns"]==list(sp.COLUMNS)
    assert doc["mode"]=="no_loss" and doc["origin"]==HISTORY
    assert tuple(doc["experiments"])==KEYS
    source=read("slopefamily")
    prior=read("stylepair")
    assert all(x["phase"]==0 and x["tiles"]==96 for x in (source,prior))
    assert doc["light"]==source["terms"][:COUNT]
    assert doc["reference"]==prior["reference"]
    ref=np.asarray(doc["reference"])
    baseline=np.array(source["grams"])
    for index,key in enumerate(KEYS):
        item=doc["experiments"][key]
        g=np.asarray(item["grams"])
        n=6*(3 if key.startswith("split")else 1)*(1 if key in ("base","split")else 2)
        assert g.shape==(3,COUNT+n+4,COUNT+n+4)
        assert np.isfinite(g).all() and np.array_equal(g,g.transpose(0,2,1))
        assert np.linalg.eigvalsh(g).min()>-1.e-8
        assert np.count_nonzero(g[:,:COUNT,COUNT:-4])==0
        ids=[*range(COUNT),-4,-3,-2,-1]
        np.testing.assert_allclose(g[:,ids][:,:,ids],baseline[:,ids][:,:,ids],atol=1.e-9,rtol=0.)
        # Her genişleme, aynı eğimleri tekrarlayarak temel altı renk sütununu yeniden üretir.
        p=np.zeros((len(g[0]),COUNT+10))
        p[:COUNT,:COUNT]=np.eye(COUNT)
        p[-4:,-4:]=np.eye(4)
        p[COUNT:-4,COUNT:-4]=np.tile(np.eye(6),(n//6,1))
        ids=[*range(COUNT),*range(130,140)]
        np.testing.assert_allclose(p.T@g@p,baseline[:,ids][:,:,ids],atol=1.e-9,rtol=0.)
        mats,labels=sp.setup(g,ref,"no_loss")
        assert labels==item["labels"] and len(labels)==15
        check_free(mats,item["free"])
        check_box(mats,item["box"])
        box=item["box"]
        assert item["free"]["lower"]<=box["upper"]+1.e-10
        assert bool(box["success"])==(index!=0) and box["status"]==(0 if index else 8)
        assert item["original"]==LOG[index] and abs(box["objective"]-item["original"])<1.e-8
        assert abs(box["upper"]-item["original"])<1.e-8


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write("pigment",doc)
    else:
        doc=read("pigment")
        verify(doc)
        for k,item in doc["experiments"].items():show(k,item)
