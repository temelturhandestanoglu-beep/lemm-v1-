"""Fit common-mode shifts in a basis that encodes the available RGB headroom. Training only."""
from pathlib import Path
import sys,json
import numpy as np
import sparsegrey as sg,lockfit as fit,rgbprojection
from summary import D,read,write,sha
from tonalfit import stats

SCALES=(1.,4.,16.)
WIDTHS=(8,24)

def pins():
    return {**sg.pins(),**{p:sha(D/p)for p in ('roomfit.py','test_roomfit.py','evidence/sparsegrey.json')}}

def capacity(q,scale):
    a,b=rgbprojection.bounds(q)
    room=np.minimum(-a,b).min(-1)*255.
    return room/(room+scale)

def gram(m,refs):
    x,q,u,v=refs
    # The fourth target is a dummy variable here. Its column is never selected.
    z=np.stack((u-q,v-q,x-q,-q),-1)
    flat=z.reshape(-1,4)
    cross=m.T@z.mean(1)
    return np.block([[m.T@m,cross],[cross.T,flat.T@flat/3.]])*(255.**2/len(q))

def trial(b,batch,level):
    ids=list(range(len(b)-4))
    goal=np.array([level,14.03,1.94])
    budget=goal.copy()
    history=[]
    for j in range(12):
        try:s=sg.projection(b,ids,budget)
        except ValueError as exc:
            history.append(dict(error=str(exc),levels=budget.tolist(),passed=False))
            break
        w=np.rint(np.array(s['weights'])*8192.)/8192.
        ms={k:[]for k in fit.STAGES}
        clipped=0
        for m,refs in batch:
            q=refs[1]
            # One signed scalar, the same in every channel, including before clipping.
            g=m@w
            lo,hi=rgbprojection.bounds(q)
            y=np.clip(g,lo.max(1),hi.min(1))
            clipped+=int((y!=g).sum())
            for k,t in zip(ms,fit.stages(q,g[:,None]),strict=True):
                if k=='projected':np.testing.assert_allclose(t,q+y[:,None],rtol=0.,atol=1.e-13)
                ms[k].append(stats(t,*refs).tolist())
        slack=fit.margin(ms,goal[None,:])[0]
        ok=bool(slack.min()>=0.)
        history.append(dict(solve=s,weights=w.tolist(),clipped=clipped,measures=ms,slack=slack.tolist(),passed=ok))
        if ok:break
        budget=fit.tighten(budget,slack)
    return history

def sourcekeys():
    d=read('sparsegrey')
    return {str(width):d['methods'][f'unit/{width}/7.46']['attempts'][0]['active']for width in WIDTHS}

def run(folder):
    source=pins()
    paths=json.loads((D.parent/'koruma/pins.json').read_text())
    keys=sourcekeys()
    arr=[]
    for style in sg.calibration.STYLES:
        x,p,q,n1,n3=np.stack(sg.calibration.read(folder,style,paths))/255.
        assert len(x)==373248
        features=sg.scalar(x,p,q)
        arr.append((np.column_stack([features[k]for k in keys[str(max(WIDTHS))]]),(x,q,n1,n3)))
        del features
    report={}
    for width in WIDTHS:
        for v in SCALES:
            batch=[(m[:,:width]*capacity(refs[1],v)[:,None],refs)for m,refs in arr]
            b=np.mean([gram(m,refs) for m,refs in batch],axis=0)
            rr=report[f'{width}/{v}']=dict(gram=b.tolist(),levels={})
            for level in sg.LEVELS:
                h=rr['levels'][str(level)]=trial(b,batch,level)
                a=h[-1]
                print(width,v,level,len(h),a['passed'],a.get('error',''),np.round(h[0].get('slack',[]),5),
                      np.round(np.sqrt(np.mean(np.square(a['measures']['stored']),axis=0)),5) if 'measures'in a else None,flush=True)
    return dict(phase=0,tiles=96,inputs=source,keys=keys,report=report)

def verify(doc):
    assert doc['phase']==0 and doc['tiles']==96 and doc['inputs']==pins()
    assert doc['keys']==sourcekeys() and doc['keys']['8']==doc['keys']['24'][:8]
    assert len(doc['report'])==len(WIDTHS)*len(SCALES)
    for width in WIDTHS:
        ids=list(range(width))
        for v in SCALES:
            rec=doc['report'][f'{width}/{v}']
            b=np.array(rec['gram'])
            assert b.shape==(width+4,width+4) and np.isfinite(b).all()
            for level in sg.LEVELS:
                goal=np.array([level,14.03,1.94])
                lim=goal.copy()
                h=rec['levels'][str(level)]
                assert 1<=len(h)<=12
                for i,r in enumerate(h):
                    try:sol=sg.projection(b,ids,lim)
                    except ValueError as exc:
                        assert r==dict(error=str(exc),levels=lim.tolist(),passed=False) and i+1==len(h)
                        break
                    assert sol==r['solve'] and 0<=r['clipped']<=1119744
                    w=np.rint(np.array(sol['weights'])*8192.)/8192.
                    np.testing.assert_array_equal(w,r['weights'])
                    slack=fit.margin(r['measures'],goal[None,:])[0]
                    assert r['slack']==slack.tolist() and bool(slack.min()>=0)==r['passed']
                    assert not r['passed'] or i+1==len(h)
                    lim=fit.tighten(lim,slack)
                assert h[-1]['passed'] or 'error' in h[-1] or len(h)==12

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write('roomfit',doc)
    else:verify(read('roomfit'))
