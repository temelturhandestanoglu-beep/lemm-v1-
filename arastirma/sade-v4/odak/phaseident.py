"""Temiz bir geçiş ve komşu renk farklarıyla afin yörüngenin tanımlanabilirliği."""
from itertools import combinations,product
from pathlib import Path
import hashlib
import json
import os
import sys
for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[key]="1"
import numpy as np

ROOT=Path(__file__).resolve().parent
OUT=ROOT/"evidence/phaseident.json"
PLAN="aa0839aa7823c0636b4f290e53bea72c0746ecadf54b4724bb53d3dcc1d24686"
I=np.eye(3)
RED,GREEN,BLUE=I
X=np.full(3,128.)
L=.75
EPS=1.e-10
CORNERS=np.array(list(product((0.,255.),repeat=3))).T
norm=np.linalg.norm

def pins():
    files=("phaseident.py","test_phaseident.py","PHASEIDENT-PLAN.md")
    p={s:hashlib.sha256((ROOT/s).read_bytes()).hexdigest() for s in files}
    assert p["PHASEIDENT-PLAN.md"]==PLAN
    return p

def cols(*u):
    return np.column_stack(u) if u else np.empty((3,0))

def geometry(U,V):
    assert U.shape==V.shape and U.shape[0]==3
    inv=np.linalg.pinv(U,rcond=1.e-13)
    B=V@inv
    M=I-U@inv
    rank=int(np.linalg.matrix_rank(U,tol=1.e-10))
    return B,M,rank,float(norm(V-B@U))

def orbit(A,a):
    p=X+a
    def T(y):return p+A@(y-X)
    q=T(p)
    r=T(q)
    b=q-p
    c=r-q
    np.testing.assert_allclose(b,A@a,atol=EPS,rtol=0.)
    np.testing.assert_allclose(c,A@b,atol=EPS,rtol=0.)
    return dict(b=b,c=c,Q=q,R=r)

def gap(u,v):
    return {k:float(norm(u[k]-v[k])) for k in u}

def witness(A,a):
    # Uç noktalar yeterli. Bu tanıklar için dönüşüm tüm RGB küpünü kendi içine götürür.
    images=X[:,None]+a[:,None]+A@(CORNERS-X[:,None])
    assert images.min()>=0. and images.max()<=255. and norm(A,2)<=L+EPS
    return dict(A=A.tolist(),cube=[float(images.min()),float(images.max())],
                **{k:v.tolist() for k,v in orbit(A,a).items()})

def radius(U,V,target,limit=L):
    B,M,rank,residual=geometry(U,V)
    if residual>EPS or norm(B,2)>limit+EPS:raise ValueError("Tutarsız kirişler veya norm sınırı")
    distance=norm(M@target)
    if distance<EPS:return 0.,B,B
    assert rank<3
    y=np.linalg.svd(B)[0][:,-1]
    E=limit*np.outer(y,(M@target)/distance)
    for A in (B-E,B+E):
        assert norm(A,2)<=limit+EPS
        np.testing.assert_allclose(A@U,V,atol=EPS,rtol=0.)
    np.testing.assert_allclose(norm(2.*E@target),2.*limit*distance,atol=EPS,rtol=0.)
    return float(limit*distance),B-E,B+E

def identity(U,A,a):
    V=A@U
    B,M,rank,residual=geometry(U,V)
    assert residual<EPS
    determined=norm(M@a)<EPS
    third=bool(determined and norm(M@(B@a))<EPS)
    if third:
        for k in ("b","c","Q","R"):
            np.testing.assert_allclose(orbit(A,a)[k],orbit(B,a)[k],atol=EPS,rtol=0.)
    return dict(U=U.tolist(),V=V.tolist(),a=a.tolist(),rank=rank,known_b=bool(determined),
                known_c=third,known_R=third,b_radius=radius(U,V,a)[0],
                c_radius=radius(U,V,B@a)[0] if determined else None)

def clean_cases():
    # A kırmızıdan yeşile, yeşilden maviye, maviden kırmızıya götürür.
    A=.5*cols(GREEN,BLUE,RED)
    a=8.*RED
    u,v,w=16.*I
    layouts={"centre":cols(),"one":cols(u),"two":cols(u,v),"three":cols(u,v,w),
             "four":cols(u,v,w,u+v+w),"line4":cols(u,-u,u*.5,-u*.5),
             "off_plane":cols(v,w),"one_aligned":cols(u),"flat4":np.zeros((3,4))}
    # Sağ, sol, üst, alt. Farklar iki doğrultu, tek ortalama bir doğrultu taşır.
    spatial=cols(u+w*.5,-u+w*.5,v,-v)
    layouts["cross4"]=spatial
    layouts["gradient2"]=.5*cols(spatial[:,0]-spatial[:,1],spatial[:,2]-spatial[:,3])
    layouts["mean1"]=spatial.mean(1,keepdims=True)
    layouts["gradient_mean"]=np.column_stack((layouts["gradient2"],layouts["mean1"]))
    answer={}
    for key,U in layouts.items():
        T=.5*I if key=="one_aligned" else A
        answer[key]=identity(U,T,a)
    answer["gradient_off"]=identity(layouts["gradient2"],A,8.*BLUE)
    return answer

def equal_worlds():
    U=16.*I[:,:2]
    # Aynı a ve aynı komşular. A'nın mavi sütunu görünmüyor.
    diagonal=np.diag([.5,.5,0.])
    mixed=.5*cols(BLUE,GREEN,0.*RED)
    cases={}
    for name,B,a,y in (("unknown_b",diagonal,8.*BLUE,BLUE),
                       ("known_b",mixed,8.*RED,RED)):
        As=[B+t*np.outer(y,BLUE) for t in (-L,0.,L)]
        V=B@U
        for A in As:np.testing.assert_array_equal(A@U,V)
        table={str(i):witness(A,a) for i,A in enumerate(As)}
        diam={k:max(float(norm(orbit(C,a)[k]-orbit(D,a)[k])) for C,D in combinations(As,2))
              for k in ("b","c","Q","R")}
        cases[name]=dict(**identity(U,B,a),worlds=table,half_diameter={k:v/2. for k,v in diam.items()})
    return cases

def conditioning():
    a=8.*BLUE
    p=X+a
    A=np.diag([.5,.5,.5])
    eps=.25
    rows=[]
    for height in (16.,4.,1.,.25,.0625):
        U=cols(16.*RED,16.*RED+height*GREEN,16.*RED+height*BLUE)
        V=A@U
        s=np.linalg.svd(U,compute_uv=False)
        weights=np.linalg.solve(U,a)
        E=eps*np.outer(BLUE,weights/norm(weights))
        assert abs(norm(E)-eps)<EPS
        estimate=geometry(U,V+E)[0]
        errors=gap(orbit(A,a),orbit(estimate,a))
        np.testing.assert_allclose(errors["b"],eps*norm(weights),atol=EPS,rtol=0.)
        rows.append(dict(height=height,singular=s.tolist(),condition=float(s[0]/s[-1]),
                         exact_gain=float(norm(weights)),error=errors,estimate_norm=float(norm(estimate,2))))
    U=cols(16.*RED,16.*RED+.25*GREEN,16.*RED+.25*BLUE)
    plus,minus=np.diag([.5,.5,L]),np.diag([.5,.5,-L])
    signals=[p[:,None]+A@U for A in (plus,minus)]
    assert not np.array_equal(*signals)
    code=np.rint(signals[0])
    np.testing.assert_array_equal(code,np.rint(signals[1]))
    return dict(epsilon=eps,rows=rows,rounded=dict(U=U.tolist(),a=a.tolist(),P_neighbours=code.tolist(),
                worlds=[witness(A,a) for A in (plus,minus)],
                gap=gap(orbit(plus,a),orbit(minus,a))))

def compatible(U,V):
    fits={}
    keep=U.shape[1]-1
    assert keep>=3
    for drop in range(len(U.T)):
        mask=np.arange(keep+1)!=drop
        A,_,rank,res=geometry(U[:,mask],V[:,mask])
        if rank==3 and res<EPS and norm(A,2)<=L+EPS:
            fits[str(drop)]=A.tolist()
    return fits

def wrong_surface():
    a=8.*BLUE
    good=np.diag([.5,.5,.75])
    other=np.diag([.5,.5,-.5])
    U=16.*cols(RED,GREEN,BLUE,RED+GREEN+BLUE)
    V=good@U
    V[:,3]=other@U[:,3]
    np.testing.assert_array_equal(V[:,:3],good@U[:,:3])
    np.testing.assert_array_equal(V[:,[0,1,3]],other@U[:,[0,1,3]])
    assert all(norm(g,2)<=L for g in (good,other))
    ambiguous=compatible(U,V)
    assert "2" in ambiguous and "3" in ambiguous
    # Aynı düzlemde üç geçerli kiriş. Tek yanlış örnek eksik sütunu doldurabilir.
    W=U.copy()
    W[:,3]=W[:,0]+W[:,1]
    Z=other@W
    assert np.count_nonzero(norm(Z-good@W,axis=0)>EPS)==1
    estimate,_,r,res=geometry(W,Z)
    assert r==3 and res<EPS and norm(estimate-other)<EPS
    # Beşinci kiriş her üçlü tam boyutlu olacak biçimde ekleniyor.
    U5=cols(U,8.*np.array([1.,2.,3.]))
    V5=cols(V,good@U5[:,4])
    ranks=[int(np.linalg.matrix_rank(U5[:,idx])) for idx in combinations(range(5),3)]
    assert min(ranks)==3
    single=compatible(U5,V5)
    assert list(single)==["3"] and norm(np.array(single["3"])-good)<EPS
    return dict(a=a.tolist(),worlds=[witness(A,a) for A in (good,other)],
                gap=gap(orbit(good,a),orbit(other,a)),
                disputed=dict(U=U.tolist(),V=V.tolist(),fits=ambiguous,residual=geometry(U,V)[3]),
                invisible=dict(U=W.tolist(),V=Z.tolist(),residual=res,estimate=estimate.tolist()),
                five=dict(U=U5.tolist(),V=V5.tolist(),ranks=ranks,fits=single))

def run():
    return dict(pins=pins(),numpy=np.__version__,X=X.tolist(),limit=L,clean=clean_cases(),
                equal=equal_worlds(),conditioning=conditioning(),surface=wrong_surface())

def verify(data):
    assert data==run()
    return True

if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    if sys.argv[1:]==["--write"]:
        OUT.write_text(json.dumps(run(),indent=1,ensure_ascii=False,allow_nan=False)+"\n")
    elif sys.argv[1:]:raise SystemExit("İlk üretim için --write")
    assert verify(json.loads(OUT.read_text()))
