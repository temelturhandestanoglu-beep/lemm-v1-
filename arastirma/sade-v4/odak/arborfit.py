"""Constrain the one-coordinate response to P before and after colour projection."""
from pathlib import Path
import sys
import numpy as np
from summary import D,read,write,sha
import gladepair as gp
from gladepair import gf,projection,fit,stats,pool
from frontier import solve,SIGNS
from sparsegrey import centre

MODES=('tent','fold','peak','plain','soft')
CAPS=(.375,.125)
LEVELS=(7.46,7.43)
def sources():
    return {**gp.pins(),**{f:sha(D/f) for f in ('arborfit.py','test_arborfit.py','evidence/gladepair.json',
                'gladejac.py','evidence/gladejac.json','frontier.py','tonalbound.py')}}

def features(x,p,q,law):
    s=q-x
    t=(q-p)-(p-x)
    h=abs(s).max(1,keepdims=True)
    g=1.-(6./255.)/np.maximum(6./255.,h)
    if law in ('tent','peak'):
        band=h if law=='peak' else abs(s)
        d=np.sign(t)*np.clip(band-abs(t),0.,abs(t))
    elif law=='fold':
        d=np.sign(s)*np.maximum(abs(s)-abs(t),0.)
    elif law=='plain':d=t
    elif law=='soft':d=t*(h/(h+abs(t)+6./255.))
    else:raise KeyError(law)
    return np.stack((g*centre(s),(g*h/(h+24./255.))*centre(s),g*centre(d)),axis=-1)

def fixed(g,levels,beta):
    # Translate all four targets by the frozen last coefficient. Fit the remaining span.
    n=len(g)-5
    T=np.zeros((len(g),4))
    T[[-3,-4,-2],[0,1,2]]=1.
    T[n]=-beta
    f=g[:n,:n]
    b=g[:n]@T
    t=T.T@g@T
    U=np.linalg.solve(f,b)
    H=b.T@U
    off=np.diag(t-H)
    assert off.min()>-1.e-8
    A=np.eye(4)[:,1:]-np.eye(4)[:,:1]
    optimum=solve(A.T@H@A,levels**2-off[1:],(0,1,2))
    z=np.array(optimum['multipliers'])*SIGNS
    w=U@np.r_[1.,z]/(1.+z.sum())
    e=w@f@w-2.*w@b+np.diag(t)
    assert np.min(SIGNS*(levels**2-e[1:]))>=-1.e-8
    assert abs(off[0]+optimum['lower_squared']-e[0])<1.e-8
    return np.r_[w,beta]

def choose(g,lim,cap):
    sol=projection(g,list(range(len(g)-4)),lim)
    w=np.asarray(sol['weights'])
    if abs(w[-1])>cap:w=fixed(g,lim,np.copysign(cap,w[-1]))
    return np.rint(w*8192.)/8192.

def assess(bank,w):
    ms={k:[] for k in fit.STAGES}
    losses=[]
    for m,z,ref in bank:
        x,p,q,n1,n3=ref
        d=gp.output(m,z,w)
        ys=fit.stages(q,d)
        for k,v in zip(ms,ys,strict=True):ms[k].append(stats(v,x,q,n1,n3).tolist())
        exact=(q==n3).all(1)
        norm=lambda a:np.linalg.norm(gf.opp(a),axis=1)*255.
        losses.append([int(((norm(y)<norm(q)-1.e-9)&exact).sum())for y in (ys[1],ys[5])])
    return ms,losses

def run(folder):
    data=list(gf.data(folder))
    exp={}
    for law in MODES:
        bank=[(m,features(*ref[:3],law),ref)for m,ref in data]
        g=np.mean([gp.block(*b)for b in bank],axis=0)
        trials={}
        for cap in CAPS:
            for level in LEVELS:
                goal=np.array([level,14.03,1.94])
                lim=goal.copy()
                hist=trials[f'{cap}/{level}']=[]
                for j in range(8):
                    try:w=choose(g,lim,cap)
                    except ValueError as err:
                        hist.append(dict(reason=str(err),passed=False))
                        break
                    ms,loss=assess(bank,w)
                    slack=fit.margin(ms,goal[None,:])[0]
                    hist.append(dict(weights=w.tolist(),measures=ms,slack=slack.tolist(),loss=loss,passed=bool(slack.min()>=0.)))
                    if hist[-1]['passed']:break
                    lim=fit.tighten(lim,slack)
                t=hist[-1]
                print(law,cap,level,len(hist),t['passed'],None if 'reason'in t else (pool(ms['projected']).round(5),w[-3:].round(5),np.sum(loss,0)),flush=True)
        exp[law]=dict(gram=g.tolist(),trials=trials)
    return dict(pins=sources(),phase=0,tiles=96,experiments=exp)
def verify(doc):
    assert doc['pins']==sources()and doc['phase']==0 and doc['tiles']==96
    assert tuple(doc['experiments'])==MODES
    for law,row in doc['experiments'].items():
        g=np.asarray(row['gram'])
        assert len(row['trials'])==len(CAPS)*len(LEVELS)
        for tag,hist in row['trials'].items():
            cap,level=map(float,tag.split('/'))
            assert cap in CAPS and level in LEVELS
            goal=np.array([level,14.03,1.94])
            lim=goal.copy()
            for i,t in enumerate(hist):
                if 'reason'in t:
                    with np.testing.assert_raises(ValueError):choose(g,lim,cap)
                    assert not t['passed']and i==len(hist)-1
                    continue
                w=choose(g,lim,cap)
                np.testing.assert_array_equal(w,t['weights'])
                assert abs(w[-1])<=cap and cap*4/np.sqrt(3)<1.
                ms=t['measures']
                for j,f in enumerate((0,2,None,1)):
                    v=np.r_[w,np.zeros(4)if f is None else -np.eye(4)[f]]
                    assert abs(v@g@v-pool(ms['raw'])[j]**2)<1.e-8
                slack=fit.margin(ms,goal[None,:])[0]
                np.testing.assert_allclose(slack,t['slack'],atol=1.e-10,rtol=0.)
                assert t['passed']==bool(slack.min()>=0.) and (not t['passed']or i==len(hist)-1)
                lim=fit.tighten(lim,slack)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    doc=run(Path(sys.argv[1]))if len(sys.argv)>1 else read('arborfit')
    verify(doc)
    if len(sys.argv)>1:write('arborfit',doc)
