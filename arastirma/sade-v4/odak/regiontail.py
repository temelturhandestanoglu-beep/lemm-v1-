"""Training-only conditional tail of relative target loss. The V3 oracle never enters inference."""
import sys
from pathlib import Path
from types import FunctionType
import numpy as np
import forkedaxis as a
from summary import D,sha,read,write
from sprigjoint import penalty
from boughfit import terms

WIDTH=16
IDS=read('boughfit')['paths']['slope'][WIDTH-1]['active']
MODES={'single':6,'fork':12}
WEIGHTS=(0,.25,1,4)
TOP=24
def risk(f,z):
    # Smooth the positive part, not the images. Differentiate in the threshold as well.
    v=np.r_[z[:-1],1.]
    excess=f@v@v-z[-1]
    norm=np.hypot(excess,1.e-4)
    w=1.+excess/norm
    return z[-1]+.5*(norm+excess).sum()/TOP,np.r_[w@(f@v)[:,:-1]/TOP,1.-.5*w.sum()/TOP]

def metrics(mse,baseline):
    r=(np.asarray(mse)-baseline)/(1.+baseline)
    i,j=np.unravel_index(r.argmax(),r.shape)
    return dict(lost=(r>1.e-10).sum(0).tolist(),tail=float(np.sort(r.ravel())[-TOP:].mean()),
                worst=float(r[i,j]),at=[int(i),int(j)],rms=np.sqrt(np.mean(mse,0)).tolist())

def tile(y,one,three):
    return np.stack([np.mean(((y-ref).reshape(32,-1)*255.)**2,1)for ref in (one,three)],1)

def inputs(folder):
    baseline,grams,rows=[],[],[]
    env=dict(vars(a.sp),stats=lambda v,x,q,one,three:v)
    reference=FunctionType(a.sp.reference.__code__,env)
    for style,(_,r) in zip(a.sp.STYLES,a.data(folder),strict=True):
        x,p,q,one,three=r
        v3=reference(folder,style,r)
        baseline.append(tile(v3,one,three))
        m=a.sf.features(x,p,q)[1][:,IDS].copy()
        z=a.channel(x,p,q)
        z=z-z.mean(1,keepdims=True)
        rows.append((m,z,r))
        for i in range(32):
            s=slice(i*108**2,(i+1)*108**2)
            grams.append(a.block(m[s],z[s],[v[s] for v in r]))
    return np.array(grams),np.concatenate(baseline),rows

def setup(g,ref,d):
    take=[*range(WIDTH+d),-4,-3,-2,-1]
    g=g[:,take][:,:,take]
    b=np.array(read("stylepair")["reference"])
    np.testing.assert_allclose(np.square(b[:,[0,3]]),ref.reshape(3,32,2).mean(1),atol=1.e-10,rtol=0.)
    mat,_=a.sp.setup(g.reshape(3,32,*g.shape[1:]).mean(1),b,'no_loss')
    sub=[]
    for j,col in enumerate((-4,-3)):
        ids=[*range(WIDTH+d),col]
        u=g[:,ids][:,:,ids].copy()
        u[:,-1,:-1]*=-1.
        u[:,:-1,-1]*=-1.
        u[:,-1,-1]-=ref[:,j]
        sub.append(u/(1.+ref[:,j,None,None]))
    return mat,np.stack(sub,1).reshape(-1,*mat.shape[1:]),b

def solve(mat,F,alpha,start):
    T=np.eye(mat.shape[1])
    T[:WIDTH,:WIDTH]=np.linalg.inv(np.linalg.cholesky(mat[0,:WIDTH,:WIDTH]).T)
    m=T.T@mat@T
    f=T.T@F@T
    def value(y):
        v,der=risk(f,y[:-1])
        return y[-1]+alpha*v,np.r_[alpha*der,1.]
    def con(y):
        w=np.r_[y[:-2],1.]
        return y[-1]-m@w@w
    def jac(y):
        w=np.r_[y[:-2],1.]
        return np.column_stack((-2.*(m@w)[:,:-1],np.zeros(len(m)),np.ones(len(m))))
    z=np.linalg.solve(T[:-1,:-1],start)
    v=np.r_[start,1.]
    y0=np.r_[z,np.sort(F@v@v)[-TOP],(mat@v@v).max()]
    bounds=[(None,None)]*WIDTH+[(0.,1.)]*(len(z)-WIDTH)+[(None,None)]*2
    result=a.minimize(value,y0,method='SLSQP',jac=True,bounds=bounds,
                    constraints=dict(type='ineq',fun=con,jac=jac),options=dict(maxiter=300,ftol=1.e-10))
    w=np.rint((T[:-1,:-1]@result.x[:-2])*8192.)/8192.
    return w,dict(ok=bool(result.success),status=int(result.status),value=float(result.fun),steps=int(result.nit))

def assess(rows,w):
    scores={k:[]for k in a.STAGES}
    local={k:[]for k in ('raw','stored')}
    for m,z,(x,p,q,one,three) in rows:
        correction=(m@w[:WIDTH])[:,None]+z[:,:,:len(w)-WIDTH]@w[WIDTH:]
        series=a.stages(q,correction)
        for k,v in zip(a.STAGES,series,strict=True):
            scores[k].append(a.stats(v,x,q,one,three).tolist())
            if k in local:
                norm=np.hypot(v[:,0]-v[:,1],v[:,2]-v[:,1])*255.
                n0=np.hypot(q[:,0]-q[:,1],q[:,2]-q[:,1])*255.
                drop=int((np.all(q==three,1)&(norm<n0-1.e-9)).sum())
                local[k].append(dict(mse=tile(v,one,three).tolist(),loss=drop))
    return scores,local

def train(g,ref,rows,saved=None):
    trials={}
    control=read('boughfit')['trials']['slope/16'][-1]
    assert control['passed'] and len(control['weights'])==22
    for key,d in MODES.items():
        H,F,b=setup(g,ref,d)
        for alpha in WEIGHTS:
            tag=key+'/'+str(alpha)
            hist=trials[tag]=[]
            adjust=np.zeros(len(H))
            w=np.r_[control['weights'],np.zeros(d-6)]
            for step in range(4):
                m=H.copy()
                m[:,-1,-1]+=adjust
                w,state=solve(m,F,alpha,w)
                v=np.r_[w,1.]
                if saved is None:scores,local=assess(rows,w)
                else:
                    prior=saved[tag][step]
                    scores,local=prior['scores'],prior['local']
                a0=a.errors(scores,b)
                np.testing.assert_allclose(H@v@v,a0[0],rtol=0.,atol=1.e-8)
                measures={}
                for k,stats in local.items():
                    mse=np.concatenate([it['mse']for it in stats])
                    assert mse.shape==(96,2)
                    if k=='raw':np.testing.assert_allclose((F@v@v).reshape(96,2),(mse-ref)/(ref+1.),rtol=0.,atol=1.e-8)
                    np.testing.assert_allclose(np.square(np.array(scores[k])[:,[0,3]]),mse.reshape(3,32,2).mean(1),rtol=0.,atol=1.e-9)
                    measures[k]={**metrics(mse,ref),'colour_loss':sum(it['loss'] for it in stats)}
                record=dict(w=w.tolist(),solver=state,scores=scores,local=local,metrics=measures,miss=int((a0>=0.).sum()),
                      maximum=float(a0.max()),passed=bool(state['ok'] and a0.max()<0.))
                hist.append(record)
                if saved is None:print(tag,step,record['miss'],record['maximum'],measures['stored'],flush=True)
                if record['passed']:break
                adjust=penalty(a0)
    return trials

def pins():
    return {k:sha(D/k)for k in ('regiontail.py','test_regiontail.py','REGIONTAIL-PLAN.md','forkedaxis.py','boughfit.py',
          'stylepair.py','slopefamily.py','gladepair.py','gladefit.py','lockfit.py','sprigjoint.py','tonalfit.py','sprigfit.py',
          'calibration.py','rgbprojection.py','evidence/stylepair.json','evidence/boughfit.json','evidence/slopefamily.json',
          '../koruma/pins.json','../koruma/quiet/quiet.py')}

def verify(doc):
    assert doc['pins']==pins() and doc['phase']==0 and doc['ids']==IDS and doc['terms']==[terms[i]for i in IDS]
    g=np.array(doc['grams'])
    ref=np.array(doc['reference'])
    assert g.shape==(96,32,32) and ref.shape==(96,2)
    assert np.isfinite(g).all() and np.isfinite(ref).all() and ref.min()>=0.
    np.testing.assert_allclose(g,g.transpose(0,2,1),atol=1.e-10,rtol=0.)
    assert train(g,ref,None,doc['trials'])==doc['trials']

def run(folder):
    g,ref,rows=inputs(folder)
    return dict(pins=pins(),phase=0,ids=IDS,terms=[terms[i] for i in IDS],grams=g.tolist(),reference=ref.tolist(),trials=train(g,ref,rows))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)>1:
        data=run(Path(sys.argv[1]))
        verify(data)
        write('regiontail',data)
    else:
        data=read('regiontail')
        verify(data)
    print('verified',len(data['trials']))
