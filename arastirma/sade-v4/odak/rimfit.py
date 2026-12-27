"""Learn a scalar response to saturation residuals, using only training crops."""
import sys,json
from pathlib import Path
import numpy as np
import roomfit as rf,sparsegrey as sg,lockfit as fit,rgbprojection
from summary import D,read,write,sha

DEPTH=4
def pins():
    return {**rf.pins(),**{k:sha(D/k)for k in ('roomfit.py','rimfit.py','test_rimfit.py','evidence/roomfit.json')}}

def residual(q,y):
    lo,hi=rgbprojection.bounds(q)
    return np.clip(y,lo.max(-1),hi.min(-1))-y

def run(folder):
    before=pins()
    keys=rf.sourcekeys()
    paths=json.loads((D.parent/'koruma/pins.json').read_text())
    bank=[]
    for style in sg.calibration.STYLES:
        x,p,q,n1,n3=np.stack(sg.calibration.read(folder,style,paths))/255.
        assert len(x)==373248
        feats=sg.scalar(x,p,q)
        bank.append((np.column_stack([feats[k]for k in keys['24']]),(x,q,n1,n3)))
        del feats
    report={}
    for width in rf.WIDTHS:
        for level in sg.LEVELS:
            k=f'{width}/{level}'
            attempts=report[k]=[]
            batch=[(m[:,:width],refs)for m,refs in bank]
            # The first hidden column is built from the original sparse primary fit.
            start=read('sparsegrey')['methods']['unit/'+k]['attempts'][0]
            assert start['active']==keys[str(width)]
            w=start['weights'][:-1]
            for depth in range(1,DEPTH+1):
                batch=[(np.column_stack((m,residual(refs[1],m@w))),refs) for m,refs in batch]
                b=np.mean([rf.gram(m,refs)for m,refs in batch],axis=0)
                eig=float(np.linalg.eigvalsh(b[:-4,:-4]).min())
                if eig<=1.e-9:
                    attempts.append(dict(hidden=w,gram=b.tolist(),trials=[dict(error='dependent',minimum=eig,passed=False)]))
                    print(k,depth,'dependent',eig,flush=True)
                    break
                trials=rf.trial(b,batch,level)
                last=trials[-1]
                attempts.append(dict(hidden=w,gram=b.tolist(),trials=trials))
                print(k,depth,len(trials),last['passed'],np.round(trials[0].get('slack',[]),6),
                      np.round(np.sqrt(np.mean(np.square(last['measures']['stored']),axis=0)),6)
                      if last['passed']else last.get('error',''),flush=True)
                if last['passed'] or 'error'in trials[0]:break
                w=trials[0]['weights']
    return dict(phase=0,tiles=96,pins=before,report=report)

def verify(doc):
    assert doc['pins']==pins() and doc['phase']==0 and doc['tiles']==96
    earlier=read('sparsegrey')
    assert len(doc['report'])==4
    for width in rf.WIDTHS:
        for level in sg.LEVELS:
            k=f'{width}/{level}'
            old=earlier['methods']['unit/'+k]['attempts'][0]
            w=old['weights'][:-1]
            path=doc['report'][k]
            base=np.asarray(earlier['block'])
            ids=old['solve']['indices']+[-4,-3,-2]
            sub=base[np.ix_(ids,ids)]
            assert 1<=len(path)<=DEPTH
            for d,row in enumerate(path,1):
                n=width+d
                assert row['hidden']==w and len(w)==n-1
                b=np.array(row['gram'])
                assert b.shape==(n+4,n+4)
                ids=list(range(n-1))+[-4,-3,-2]
                np.testing.assert_allclose(b[np.ix_(ids,ids)],sub,rtol=0.,atol=1.e-8)
                sub=b[:-1,:-1]
                goal=np.array([level,14.03,1.94])
                limits=goal.copy()
                trials=row['trials']
                eig=float(np.linalg.eigvalsh(b[:-4,:-4]).min())
                if eig<=1.e-9:
                    assert trials==[dict(error='dependent',minimum=eig,passed=False)] and d==len(path)
                    break
                assert 1<=len(trials)<=12
                for i,t in enumerate(trials):
                    try:s=sg.projection(b,list(range(n)),limits)
                    except ValueError as exc:
                        assert t==dict(error=str(exc),levels=limits.tolist(),passed=False) and i+1==len(trials)
                        break
                    assert s==t['solve']
                    v=np.rint(np.array(s['weights'])*8192.)/8192.
                    np.testing.assert_array_equal(v,t['weights'])
                    slack=fit.margin(t['measures'],goal[None,:])[0]
                    assert t['slack']==slack.tolist() and t['passed']==bool(slack.min()>=0.)
                    assert not t['passed'] or (i+1==len(trials) and d==len(path))
                    limits=fit.tighten(limits,slack)
                assert trials[-1]['passed'] or 'error'in trials[-1] or len(trials)==12
                if 'error'in trials[0]:assert d==len(path)
                else:w=trials[0]['weights']
            assert path[-1]['trials'][-1]['passed'] or 'error'in path[-1]['trials'][0] or len(path)==DEPTH

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write('rimfit',doc)
    else:verify(read('rimfit'))
