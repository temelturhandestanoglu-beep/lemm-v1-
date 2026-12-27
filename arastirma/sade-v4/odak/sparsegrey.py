"""Training only. Greedy common brightness features with an independent chroma multiplier."""
from pathlib import Path
import json,sys
import numpy as np
from summary import D,read,sha,write
import calibration,bandbasis,lockfit
from tonalbound import projection
from tonalfit import stats,SIGN
from frontier import SIGNS

WIDTHS=(8,16,24)
LEVELS=(7.46,7.38)

def pins():
    return {**lockfit.pins(),**{p:sha(D/p) for p in ('sparsegrey.py','lockfit.py','test_sparsegrey.py','bandbasis.py','evidence/anchorbound.json')}}

def centre(x):return x-x.mean(-1,keepdims=True)

def scalar(x,p,q):
    s,t=q-x,(q-p)-(p-x)
    terms=bandbasis.signals(x,s,t)
    out={'m'+str(i):a.mean(-1)for i,a in enumerate(terms)}
    for label,z in (('s',s),('t',t),('a',p-x),('b',q-p)):
        # Local, differentiable energy ratios. There is no scene or pixel index.
        for key,v in (('plain',z),('mag',abs(z)),('dark',z/(1.+8.*x)),
                      ('soft',z/(1.+16.*abs(z))),('curve',z*abs(z)/(1./32.+x+abs(z)))):
            for j,k in enumerate('rgb'):out[label+'_'+key+'_'+k]=v[:,j]
        for scale in (4,16,64):
            u=scale*z
            out[label+'_clip'+str(scale)]=np.clip(u,-1.,1.).mean(-1)/scale
            out[label+'_root'+str(scale)]=(z/np.sqrt(1.+u*u)).mean(-1)
        level=abs(z).max(-1)
        out[label+'_max']=level
        out[label+'_min']=abs(z).min(-1)
        out[label+'_spread']=z.max(-1)-z.min(-1)
        out[label+'_angle']=(z*centre(x)).sum(-1)/(1./16.+abs(centre(x)).sum(-1))
        out[label+'_hinge']=np.median(z,axis=1)
    return out

def moment(y):
    x,p,q,n1,n3=y
    a=scalar(x,p,q)
    z=np.column_stack(list(a.values()))
    v=np.stack((centre(q-x),n1-q,n3-q,x-q,p-q),axis=-1)
    m=v.reshape(-1,5)
    t=z.T@v.mean(1)
    block=np.block([[z.T@z,t],[t.T,m.T@m/3.]])
    return list(a),block*(255.**2/len(x))

def predict(x,p,q,names,w):
    a=scalar(x,p,q)
    u=sum(v*a[k]for k,v in zip(names,w[:-1],strict=True))
    return u[:,None]+w[-1]*centre(q-x)

def choose(b,alpha):
    # Start with all channels of s,t. Greedy score = drop in the dual
    # Lagrangian minimum for one extra direction with multipliers held fixed.
    n=len(b)-5
    ids=[0,1]+([n] if alpha else [])
    history=[]
    for count in range(2,max(WIDTHS)+1):
        sol=projection(b,ids,[7.46,14.03,1.94])
        history.append(dict(ids=ids.copy(),N3=sol['N3']))
        if count==max(WIDTHS):break
        f=b[np.ix_(ids,ids)]
        t=b[:n,ids]
        energy=b.diagonal()[:n]-np.einsum('ij,ji->i',t,np.linalg.solve(f,t.T))
        h=SIGNS*np.array(sol['multipliers'])
        v=np.r_[1.,h]/(1.+h.sum())
        residual=b[:n,[-3,-4,-2]]@v[:3]-t@sol['weights']
        ok=energy>1.e-7
        score=np.where(ok,residual**2/np.maximum(energy,1.e-7),-1.)
        assert score.max()>0. and score.argmax() not in ids
        ids.insert(count,int(score.argmax()))
    return history

def train(rows,block,names,ids,target):
    active=[names[j]for j in ids if j<len(names)]
    desired=np.array([target,14.03,1.94])
    levels=desired.copy()
    series=[]
    for step in range(12):
        try:sol=projection(block,ids,levels)
        except ValueError as ex:
            series.append(dict(error=str(ex),passed=False,levels=levels.tolist()))
            break
        w=np.rint(8192.*np.array(sol['weights']))/8192.
        if len(active)==len(ids):w=np.r_[w,0.]
        ms={key:[] for key in lockfit.STAGES}
        for z,c,x,q,n1,n3 in rows:
            v=(z[:,ids[:len(active)]]@w[:-1])[:,None]+w[-1]*c
            for key,val in zip(ms,lockfit.stages(q,v),strict=True):
                ms[key].append(stats(val,x,q,n1,n3).tolist())
        slack=lockfit.margin(ms,desired[None,:])[0]
        ok=bool(slack.min()>=0.)
        series.append(dict(solve=sol,weights=w.tolist(),active=active,measures=ms,slack=slack.tolist(),passed=ok))
        if ok:break
        levels=lockfit.tighten(levels,slack)
    return series

def run(folder):
    source=pins()
    paths=json.loads((D.parent/'koruma/pins.json').read_text())
    rows=[]
    total=[]
    for style in calibration.STYLES:
        data=np.stack(calibration.read(folder,style,paths))/255.
        assert data.shape==(5,373248,3)
        x,p,q,n1,n3=data
        b=[]
        for i in range(0,len(x),32768):
            y=data[:,i:i+32768]
            names,m=moment(y)
            b.append(m*len(y[0]))
        total.append(sum(b)/len(x))
        z=scalar(x,p,q)
        assert list(z)==names
        rows.append((np.column_stack(list(z.values())),centre(q-x),x,q,n1,n3))
        del z
    block=np.mean(total,axis=0)
    methods={}
    for mode in ('unit','free'):
        history=choose(block,mode=='free')
        for width in WIDTHS:
            ids=history[width-2]['ids']
            for level in LEVELS:
                key=f'{mode}/{width}/{level}'
                rr=train(rows,block,names,ids,level)
                methods[key]=dict(path=history[:width-1],attempts=rr)
                r=rr[-1]
                print(key,len(rr),r['passed'],r.get('error',''),np.round(r.get('slack',[]),6),
                      np.round(np.sqrt(np.mean(np.square(r['measures']['stored']),axis=0)),5)if 'measures' in r else None,flush=True)
    return dict(phase=0,tiles=96,source=source,features=names,block=block.tolist(),methods=methods)

def verify(doc):
    assert doc['source']==pins() and doc['phase']==0 and doc['tiles']==96
    b=np.array(doc['block'])
    names=doc['features']
    assert b.shape==(len(names)+5,)*2
    a=np.mean(read('stylebound')['blocks'],axis=0)
    ids=list(range(1,44,2))+list(range(44,48))
    pos=list(range(22))+list(range(-4,0))
    np.testing.assert_allclose(b[np.ix_(pos,pos)],a[np.ix_(ids,ids)],atol=1.e-9,rtol=0.)
    assert len(doc['methods'])==12
    for mode in ('unit','free'):
        history=choose(b,mode=='free')
        for width in WIDTHS:
            for level in LEVELS:
                row=doc['methods'][f'{mode}/{width}/{level}']
                assert row['path']==history[:width-1]
                ids=row['path'][-1]['ids']
                goal=np.array([level,14.03,1.94])
                lim=goal.copy()
                tries=row['attempts']
                assert 1<=len(tries)<=12
                for j,r in enumerate(tries):
                    if 'error' in r:
                        assert j+1==len(tries) and not r['passed']
                        try:projection(b,ids,lim)
                        except ValueError as exc:assert str(exc)==r['error']
                        else:raise AssertionError('Expected failed projection')
                        break
                    assert projection(b,ids,lim)==r['solve']
                    w=np.rint(8192.*np.array(r['solve']['weights']))/8192.
                    if mode=='unit':w=np.r_[w,0.]
                    np.testing.assert_array_equal(r['weights'],w)
                    assert r['active']==[names[i]for i in ids[:width]]
                    slack=lockfit.margin(r['measures'],goal[None,:])[0]
                    assert slack.tolist()==r['slack'] and bool(slack.min()>=0.)==r['passed']
                    assert not r['passed'] or j+1==len(tries)
                    lim=lockfit.tighten(lim,slack)
                assert tries[-1]['passed'] or 'error'in tries[-1] or len(tries)==12

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write('sparsegrey',doc)
    else:verify(read('sparsegrey'))
