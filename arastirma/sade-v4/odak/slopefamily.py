"""Limit of non-increasing Q contributions for three increment coordinates.

Only squared upper bounds participate in the nonnegative mixture. The
second-order residual is a weighted sum of squares, even for dependent columns.
"""
import numpy as np
import sys
from pathlib import Path
from summary import D,read,write,sha
import sprigjoint as j
from sprigcarry import sc

def features(x,p,q):
    a=p-x
    b=q-p
    offset=x-x.mean(1,keepdims=True)
    C=(offset*offset).sum(1,keepdims=True)
    chroma=C/(C+(18./255.)**2)
    z={}
    for tag,h in [('a',a),('b',b),('s',q-x),('t',b-a)]:
        terms={'plain':h, 'dark':h/(1.+8.*x),'sat':h*chroma,'soft':h/(1.+16.*abs(h)),
               'curve':h*abs(h)/(1./32.+x+abs(h)),'root':h/np.sqrt(1.+16.*h*h),
               'clip':h.clip(-4./255.,4./255.),'sun':h*x,'bowl':h*(x-.3)**2,'edge':h*abs(offset)}
        if tag=='a':
            terms.update(angle=h*offset/(abs(offset)+.05),absolute=abs(h))
            for k,v in [('max',h.max(1)),('min',h.min(1)),('amin',abs(h).min(1)),('amax',abs(h).max(1))]:
                z[tag+'/'+k]=v
        for lab,v in terms.items():
            for i,k in enumerate('rgb'):z[tag+'/'+lab+'/'+k]=v[:,i]
    return list(z),np.column_stack(list(z.values()))

def inputs():
    return {k:sha(D/k)for k in ('slopefamily.py','test_slopefamily.py','stylepair.py','evidence/stylepair.json',
         'sprigfit.py','gladepair.py','evidence/slopebound.json','gladefit.py','calibration.py','../koruma/pins.json')}

def model(grams):
    prior=read('stylepair')
    A,labels=j.st.setup(grams,np.array(prior['reference']),'no_loss')
    assert A.shape==(15,137,137)
    sel=[*range(40),*range(130,137)]
    simple=A[:,sel][:,:,sel]
    units=j.st.cert(simple)['units']
    assert not any(k and name.split('/')[1] not in ('N1','N3') for name,k in zip(labels,units,strict=True))
    assert min(units)>=0 and sum(units)>0
    weights=np.asarray(units)/sum(units)
    val,err,w=j.st.dual(simple,weights)
    point=np.r_[w[:40],np.zeros(90),w[40:],1.]
    H=np.einsum('i,ijk->jk',weights,A)
    normal=H@point
    assert np.max(np.abs(normal[sel[:-1]]))<1.e-9
    assert normal[40:130].max()<-.06 and val>.27 and abs(val-point@normal)<1.e-10
    return dict(labels=labels,units=units,minimum=val,upper=float(err.max()),coeff=w.tolist(),
                normal=normal[40:130].tolist())

def run(folder):
    blocks=[]
    for _,r in sc.gf.data(folder):
        x,p,q,n1,n3=r
        names,m=features(x,p,q)
        z=sc.s.features(x,p,'signed')
        blocks.append(sc.s.gp.block(m,z,r))
    return dict(pins=inputs(),tiles=96,phase=0,terms=names,grams=np.stack(blocks).tolist(),**model(np.stack(blocks)))

def verify(d):
    assert d['pins']==inputs()and d['tiles']==96 and d['phase']==0
    assert d['terms']==features(*np.ones((3,1,3)))[0]
    gram=np.array(d['grams'])
    assert gram.shape==(3,140,140) and np.isfinite(gram).all()
    assert np.linalg.eigvalsh(gram).min()>-1.e-9
    np.testing.assert_allclose(gram[:,130:,130:],np.array(read('stylepair')['grams'])[:,[*range(16,22),-4,-3,-2,-1]][:,:,[*range(16,22),-4,-3,-2,-1]],atol=1.e-9,rtol=0.)
    for k,v in model(gram).items():
        if k in ('labels','units'):assert d[k]==v
        else:np.testing.assert_allclose(d[k],v,atol=1.e-9,rtol=0.)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    d=run(Path(sys.argv[1]))if len(sys.argv)>1 else read('slopefamily')
    verify(d)
    if len(sys.argv)>1:write('slopefamily',d)
    print(d['minimum'],d['upper'],min(d['normal']),max(d['normal']),d['units'])
