"""Three styles, one model. Fit on 96 phase-zero tiles with identical raw and final floors."""
import json,sys
from pathlib import Path
import numpy as np
import calibration
import spectrumbasis as basis
import stylebound as sb
import stylejoint as joint
from tonalfit import GOAL, SIGN, stats
from echomodel import limit
from summary import D,sha,read,write

DIM=(32,44)
LEVELS=(7.46,7.34)
TOL=1.e-8

def inputs():
    return {**sb.inputs(),**joint.inputs(),
        **{k:sha(D/k) for k in ('spectrumbasis.py','spectrumfit.py','evidence/stylejoint.json')}}

def bank(folder):
    pins=json.loads((D.parent/'koruma/pins.json').read_text())
    mats=[]
    blocks=[]
    samples=[]
    for k in sb.STYLES:
        x,p,q,n1,n3=np.stack(calibration.read(folder,k,pins))/255.
        assert x.shape==(32*108*108,3)
        mat=np.empty((x.size,44))
        for i in range(0,len(x),16384):
            a=slice(i,i+16384)
            mat[3*i:3*(i+16384)]=basis.matrix(x[a],p[a],q[a]).reshape(-1,44)
        z=np.column_stack([mat,*[(y-q).ravel() for y in (n1,n3,x,p)]])
        blocks.append(z.T@z*(255.**2/len(z)))
        mats.append(mat)
        samples.append(np.stack([v.ravel()for v in (x,q,n1,n3)]))
    return np.array(blocks),mats,samples

def start(n):
    parent='common' if n==44 else 'total'
    return np.array(read('stylejoint')['results'][parent]['relative']['multipliers'])

def budget(blocks,n1):
    levels=sb.budgets(blocks)['relative']
    levels[:,0]*=n1/GOAL[0]
    return levels

def slacks(a,b,target):
    return np.minimum(a[:,:3]*SIGN,b[:,:3]*SIGN)-SIGN*target

def advance(level,slack):
    return level+SIGN*np.where(slack<0.,-slack+.002,0.)

def trial(blocks,mats,samples,n,n1):
    goal=budget(blocks,n1)
    levels=goal.copy()
    history=[]
    guess=start(n)
    for i in range(10):
        item=dict(levels=levels.tolist(),passed=False)
        history.append(item)
        forms=joint.forms(blocks,list(range(n)),levels)
        try:
            result=joint.optimize(forms,guess)
        except (np.linalg.LinAlgError,ValueError) as e:
            item['reason']=str(e)
            break
        item['solve']=result
        if not result['certified']:break
        guess=np.array(result['multipliers'])
        w=np.rint(np.array(result['weights'])*8192.)/8192.
        raw,final,clipped=[],[],[]
        for mat,obs in zip(mats,samples,strict=True):
            d=mat[:,:n]@w
            q=obs[1]
            y=limit(q,d)
            raw.append(stats(q+d,*obs))
            final.append(stats(q+y,*obs))
            clipped.append(int(np.count_nonzero(y!=d)))
        a,b=np.array(raw),np.array(final)
        slack=slacks(a,b,goal)
        good=bool(slack.min()>=0.)
        item.update(weights=w.tolist(),raw=a.tolist(),final=b.tolist(),clipped=clipped,
                    slack=slack.tolist(),passed=good)
        print(n,n1,i+1,good,'%+.6f'%slack.min(),np.round(np.sqrt((b*b).mean(0)),6),flush=True)
        if good:break
        levels=advance(levels,slack)
    return history

def run(folder):
    blocks,mats,samples=bank(folder)
    hist={str(n):{str(a):trial(blocks,mats,samples,n,a)for a in LEVELS}for n in DIM}
    chosen={}
    for n,r in hist.items():
        opts=[k for k,v in r.items() if v[-1]['passed']]
        chosen[n]=opts[-1] if opts else None
    return dict(phase=0,tiles=96,styles=list(sb.STYLES),inputs=inputs(),goals=GOAL.tolist(),
                columns=['N1','X','Q','N3'],blocks=blocks.tolist(),history=hist,chosen=chosen)

def verify(r):
    assert r['phase']==0 and r['tiles']==96 and r['styles']==list(sb.STYLES)
    assert r['inputs']==inputs() and r['goals']==GOAL.tolist() and r['columns']==['N1','X','Q','N3']
    b=np.array(r['blocks'])
    parent=np.asarray(read('stylebound')['blocks'])
    same=[2*i+j for i in basis.CORE for j in (0,1)]+[2*i+1 for i in basis.SHARED]+list(range(44,48))
    ids=list(range(20))+list(range(32,48))
    assert b.shape==(3,48,48)
    np.testing.assert_allclose(b[:,ids][:,:,ids],parent[:,same][:,:,same],rtol=0.,atol=1.e-9)
    assert list(r['history'])==list(r['chosen'])==list(map(str,DIM))
    for key,runs in r['history'].items():
        n=int(key)
        assert list(runs)==list(map(str,LEVELS))
        chosen=None
        for k,steps in runs.items():
            goal=budget(b,float(k))
            levels=goal.copy()
            assert 0<len(steps)<=10
            for j,item in enumerate(steps):
                np.testing.assert_allclose(item['levels'],levels,rtol=0.,atol=1.e-12)
                assert np.all((levels-goal)*SIGN>=0.)
                if not item.get('solve',{}).get('certified'):
                    assert j==len(steps)-1 and not item['passed']
                    assert 'reason' in item or 'solve' in item
                    break
                s=item['solve']
                z=np.array(s['multipliers'])
                assert z.shape==(9,) and np.all(z>=0.)
                forms=joint.forms(b,list(range(n)),levels)
                value,grad,_,w=joint.eval_dual(forms,z)
                prim=np.r_[w,1.]
                assert abs(value-prim@forms[0]@prim)<TOL and grad.max()<=TOL
                assert abs(value-s['lower_squared'])<TOL
                np.testing.assert_allclose(w,s['weights'],rtol=0.,atol=1.e-8)
                weight=np.rint(w*8192.)/8192.
                np.testing.assert_array_equal(weight,item['weights'])
                full=np.pad(weight,(0,44-n))
                raw=np.array([sb.measures(m,full) for m in b])
                np.testing.assert_allclose(item['raw'],raw,rtol=0.,atol=1.e-9)
                a,c=np.array(item['raw']),np.array(item['final'])
                assert a.shape==c.shape==(3,4) and np.isfinite(c).all() and c.min()>0
                slack=slacks(a,c,goal)
                np.testing.assert_allclose(item['slack'],slack,rtol=0.,atol=1.e-12)
                assert item['passed']==bool(slack.min()>=0.)
                if item['passed']:
                    assert j==len(steps)-1
                    for values in (a,c):
                        assert (SIGN*(np.sqrt((values**2).mean(0))[:3]-GOAL)>=0.).all()
                    chosen=k
                levels=advance(levels,slack)
            print('fit',key,k,len(steps),steps[-1]['passed'])
        assert r['chosen'][key]==chosen
    print('chosen',r['chosen'])

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)>1:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write('spectrumfit',doc)
    else:verify(read('spectrumfit'))
