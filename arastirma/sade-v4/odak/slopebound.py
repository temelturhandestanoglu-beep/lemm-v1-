"""A short certificate for the training Gram model and two one-code Q moves.

The certificate covers the unprojected response. No test images are needed.
"""
from fractions import Fraction
from pathlib import Path
import sys
import numpy as np
from summary import D,read,sha,write
import sprigjoint as fit
from sprigcarry import matrix,sc

# Index in the 32 training regions after removing the original six-pixel margin.
CASES=(('cinematic',343027,1,[[172,102,0],[161,114,34],[153,115,66]]),
       ('standard',341757,0,[[117,52,0],[131,44,16],[125,54,26]]))
# Non-negative multipliers. In order: three styles, pooled N1/X/Q, then the two cuts.
UNITS=[0,0,0,821137,0,0,0,126468,143324,0,0,1153181,1356843,233466,2296578,2241785,1627218]

def free(x,p,q,w):
    e=sc.s.segments(p-x,'signed')@w[16:]
    return q+(matrix(x,p,q)@w[:16])[:,None]+(e-e.mean(1,keepdims=True))

def line(x,p,q,c):
    assert (q[:,c]*255.>=1.).all()
    a=matrix(x,p,q)
    b=matrix(x,p,q-np.eye(3)[c]/255.)
    return np.column_stack(((a-b)*255.,np.zeros((len(a),6))))

def forms():
    mats,names=fit.system(read('stylepair'))
    assert mats.shape==(15,23,23)
    B=np.zeros((2,23,23))
    labels=list(names)
    for i,(style,pos,c,rgb) in enumerate(CASES):
        x,p,q=np.array(rgb)[:,None,:]/255.
        B[i,:-1,-1]=.5*line(x,p,q,c)[0]
        labels.append(f'{style}/{pos}/{"rgb"[c]}')
    return np.concatenate((mats,B+B.transpose(0,2,1))),labels

def pivots(a):
    A=[[Fraction(v)for v in row]for row in a]
    assert all(len(r)==len(A)for r in A) and A==[list(v)for v in zip(*A)]
    diag=[]
    while A:
        first=A[0]
        assert first[0]>0
        diag.append(first[0])
        A=[[v-row[0]*h/first[0] for v,h in zip(row[1:],first[1:],strict=True)]for row in A[1:]]
    return diag

def exact(mats,units,num,den):
    assert len(mats)==len(units) and den>0 and all(type(t)==int and t>=0 for t in units)
    assert np.isfinite(mats).all() and np.array_equal(mats,mats.transpose(0,2,1))
    # Rational reconstruction of the stored binary64 numbers, no floating summation.
    def entry(i,j):
        return sum(u*Fraction(float(m[i,j]))for u,m in zip(units,mats,strict=True) if u)
    n=mats.shape[1]
    z=[[entry(i,j)for j in range(n)]for i in range(n)]
    mass=sum(units[-2:])
    assert mass>0
    z[-1][-1]-=mass*Fraction(num,den)
    diag=pivots(z)
    return len(diag),float(Fraction(num,den)+diag[-1]/mass)

def derive():
    A,labels=forms()
    n,limit=exact(A,UNITS,1,10)
    w=np.array(read('sprigjoint')['trials']['common/16'][-1]['weights'])
    cases=[]
    for style,pos,c,rgb in CASES:
        x,p,q=np.array(rgb)[:,None,:]/255.
        def path(q):
            e,z,y=sc.outputs(matrix(x,p,q),x,p,q,'signed',w)
            t=fit.sc.carry(q,e,y,'common')
            return np.stack((q+z,y,t,sc.cell.encode(t)/255.))[:,0,:]
        delta=255.*(path(q)-path(q-np.eye(3)[c]/255.))
        r=line(x,p,q,c)@w
        np.testing.assert_allclose(delta[0],np.eye(3)[c]+r[0],rtol=0.,atol=1.e-10)
        cases.append(dict(style=style,idx=pos,channel=int(c),values=rgb,raw=float(delta[0,c]),change=delta.tolist()))
    keys=('slopebound.py','test_slopebound.py','evidence/stylepair.json','evidence/sprigjoint.json',
          'sparsegrey.py','sprigjoint.py','sprigcarry.py','stylepair.py','arborstep.py',
          'calibration.py','../koruma/pins.json','bandbasis.py','groveplan.py')
    return dict(pins={p:sha(D/p)for p in keys},phase=0,tiles=96,cases=cases,labels=labels,units=UNITS,
                count=n,bound=limit,certified=[1,10])

def source(folder):
    import json,calibration
    pins=json.loads((D.parent/'koruma/pins.json').read_text())
    for style,pos,c,rgb in CASES:
        a=calibration.read(folder,style,pins)
        np.testing.assert_array_equal(np.array([v[pos]for v in a[:3]]),rgb)
        assert pos%127==0
    # The first two maximally violated cuts were found with a cutting-plane search.
    # Re-discover them without using the image test partition or the movement bank.
    rows=list(sc.gf.data(folder))
    x,p,q=[np.concatenate([r[i][::127]for _,r in rows]) for i in range(3)]
    m=matrix(x,p,q)
    parts=[]
    for c in range(3):
        for sign in (-1.,1.):
            v=q+sign*np.eye(3)[c]/255.
            valid=(v.min(1)>=0.)&(v.max(1)<=1.)
            diff=sign*255.*(matrix(x,p,v)-m)[valid]
            z=np.column_stack((diff,np.zeros((len(diff),7))))
            parts.extend([z,-z-np.eye(23)[-1]])
    H=np.vstack(parts)
    assert H.shape==(104446,23)
    A,_=forms()
    w=np.array(read('sprigjoint')['trials']['common/16'][-1]['weights'])
    first=int(np.argmax(H@np.r_[w,1.]))
    assert first==43803
    u=fit.st.cert(A[:-1])['weights']
    second=int(np.argmax(H@np.r_[u,1.]))
    assert second==2691
    np.testing.assert_allclose(H[[first,second],:-1],2.*A[-2:,:-1,-1],atol=1.e-11,rtol=0.)
    weights=fit.st.cert(A)['units']
    assert exact(A,weights,1,10)[1]>.1

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    d=derive()
    if len(sys.argv)>1:
        source(Path(sys.argv[1]))
        write('slopebound',d)
    else:assert d==read('slopebound')
    print(d['count'],d['bound'],[(a['style'],np.array(a['change'])[:,a['channel']])for a in d['cases']])
