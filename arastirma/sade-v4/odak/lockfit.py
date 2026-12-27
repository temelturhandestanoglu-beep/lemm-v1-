"""One coefficient vector per budget. Tighten using every output stage, training phase zero only."""
import sys,json
from pathlib import Path
import numpy as np
import calibration,stylebound as sb,stylejoint as joint,sensitivity
from tonalfit import GOAL,SIGN,stats
from tonalbound import projection
from summary import sha,D,read,write
from lockops import safety
import rgbprojection as rgb
STAGES=('raw','projected','guarded','half','half_guarded','stored','stored_guarded')
IDS=sb.BASES['common']
MODES=('pooled','relative')
TARGETS=(7.46,7.38)
def pins():
    return {**sb.inputs(),**joint.inputs(),**{k:sha(D/k)for k in (
        'lockfit.py','lockops.py','rgbprojection.py','LOCK-PLAN.md','evidence/stylejoint.json')}}

def bank(folder):
    paths=json.loads((D.parent/'koruma/pins.json').read_text())
    rows=[]
    for i,name in enumerate(calibration.STYLES):
        x,p,q,n1,n3=np.stack(calibration.read(folder,name,paths))/255.
        assert x.shape==(32*108*108,3)
        mat=np.empty((x.size,len(IDS)))
        for j in range(0,len(x),32768):
            s=slice(j,j+32768)
            mat[3*j:3*(j+32768)]=sensitivity.design(x[s],p[s],q[s]).reshape(-1,44)[:,IDS]
        block=np.asarray(read('stylebound')['blocks'][i])
        z=np.column_stack((mat,*[(v-q).ravel()for v in (n1,n3,x,p)]))
        ids=IDS+list(range(44,48))
        np.testing.assert_allclose(z.T@z*(255.**2/x.size),block[np.ix_(ids,ids)],atol=1.e-9,rtol=0.)
        rows.append((mat,q,[t.ravel() for t in (x,q,n1,n3)]))
    return rows

def stages(q,d):
    v=rgb.protect(q,d)
    h=safety(q,v)
    for t in (v,h):assert ((q+t>=0.)&(q+t<=1.)).all()
    a,b=((q+t).astype(np.float16).astype(float)for t in (v,h))
    return q+d,q+v,q+h,a,b,np.rint(a*255.)/255.,np.rint(b*255.)/255.

def measure(rows,w):
    score={k:[]for k in STAGES}
    for m,q,refs in rows:
        d=(m@w).reshape(q.shape)
        for k,z in zip(STAGES,stages(q,d),strict=True):
            score[k].append(stats(z.ravel(),*refs).tolist())
    return score

def budget(blocks,mode,target):
    levels=sb.budgets(blocks)[mode] if mode=='relative' else GOAL[None,:].copy()
    levels[:,0]*=target/GOAL[0]
    return levels

def margin(score,goal):
    assert tuple(score)==STAGES
    z=np.array([score[k]for k in STAGES])
    assert z.shape==(7,3,4) and np.isfinite(z).all() and z.min()>=0.
    if len(goal)==1:z=np.sqrt((z*z).mean(1,keepdims=True))
    return np.min(SIGN*(z[...,:3]-goal),axis=0)

def tighten(levels,slack):
    return levels+SIGN*np.where(slack<0.,-slack+.002,0.)

def trial(b,mode,target,rows):
    goal=budget(b,mode,target)
    levels=goal.copy()
    initial=np.array(read('stylejoint')['results']['common']['relative']['multipliers'])
    attempts=[]
    for j in range(12):
        rec=dict(levels=levels.tolist(),passed=False)
        attempts.append(rec)
        try:
            if mode=='pooled':
                sol=projection(b.mean(0),IDS,levels[0])
            else:
                sol=joint.optimize(joint.forms(b,IDS,levels),initial)
                if not sol['certified']:
                    rec['failure']=sol
                    break
                initial=np.array(sol['multipliers'])
        except (ValueError,np.linalg.LinAlgError)as exc:
            rec['reason']=str(exc)
            break
        w=np.rint(8192.*np.array(sol['weights']))/8192.
        score=measure(rows,w)
        slack=margin(score,goal)
        ok=bool(slack.min()>=0.)
        rec.update(weights=w.tolist(),solve=sol,measures=score,slack=slack.tolist(),passed=ok)
        print(mode,target,j,ok,'margin',round(float(slack.min()),6),
              'stored',np.sqrt((np.array(score['stored'])**2).mean(0)).round(6),flush=True)
        if ok:break
        levels=tighten(levels,slack)
    return attempts

def select(attempts):
    return {k:next((str(t)for t in reversed(TARGETS)if a[str(t)][-1]['passed']),None)for k,a in attempts.items()}

def run(folder):
    rows=bank(folder)
    b=np.array(read('stylebound')['blocks'])
    attempts={m:{str(t):trial(b,m,t,rows)for t in TARGETS}for m in MODES}
    return dict(tiles=96,phase=0,inputs=pins(),styles=list(sb.STYLES),ids=IDS,
        stages=list(STAGES),columns=['N1','X','Q','N3'],history=attempts,chosen=select(attempts))

def verify(doc):
    assert doc['inputs']==pins() and doc['tiles']==96 and doc['phase']==0
    assert doc['styles']==list(sb.STYLES) and tuple(doc['stages'])==STAGES and doc['ids']==IDS
    assert doc['columns']==['N1','X','Q','N3'] and tuple(doc['history'])==MODES
    b=np.array(read('stylebound')['blocks'])
    assert select(doc['history'])==doc['chosen']
    for mode,experiments in doc['history'].items():
        assert list(experiments)==list(map(str,TARGETS))
        for t,attempts in experiments.items():
            goal=budget(b,mode,float(t))
            levels=goal.copy()
            assert 1<=len(attempts)<=12
            for j,r in enumerate(attempts):
                np.testing.assert_allclose(r['levels'],levels,rtol=0.,atol=1.e-12)
                assert (SIGN*(levels-goal)>=0.).all()
                if 'solve' not in r:
                    assert not r['passed'] and j==len(attempts)-1
                    assert 'reason'in r or not r['failure']['certified']
                    break
                s=r['solve']
                if mode=='pooled':
                    w=projection(b.mean(0),IDS,levels[0])['weights']
                else:
                    forms=joint.forms(b,IDS,levels)
                    z=np.asarray(s['multipliers'])
                    value,g,_,w=joint.eval_dual(forms,z)
                    assert s['certified'] and z.min()>=0 and g.max()<=1.e-8
                    assert abs(value-np.r_[w,1.]@forms[0]@np.r_[w,1.])<1.e-8
                np.testing.assert_allclose(s['weights'],w,rtol=0.,atol=1.e-8)
                np.testing.assert_array_equal(r['weights'],np.rint(np.array(w)*8192.)/8192.)
                v=np.zeros(44)
                v[IDS]=r['weights']
                raw=[sb.measures(x,v) for x in b]
                np.testing.assert_allclose(raw,r['measures']['raw'],rtol=0.,atol=1.e-9)
                slack=margin(r['measures'],goal)
                np.testing.assert_allclose(slack,r['slack'],rtol=0.,atol=1.e-12)
                assert r['passed']==bool(slack.min()>=0.)
                if r['passed']:
                    assert j==len(attempts)-1
                    assert margin(r['measures'],GOAL[None,:]).min()>=0.
                levels=tighten(levels,slack)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write('lockfit',doc)
    doc=read('lockfit')
    verify(doc)
    print(doc['chosen'])
