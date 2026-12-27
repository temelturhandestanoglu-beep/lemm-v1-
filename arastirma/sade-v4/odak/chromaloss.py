"""Counterfactual input-colour test. All models and all comparisons use phase zero only."""
import json,sys
from pathlib import Path
import numpy as np
import chromagate as c,cell
from summary import read,write,D,sha

EPS=1.e-9

def pins():
    return {**c.pins(),**{k:sha(D/k)for k in ('chromaloss.py','test_chromaloss.py','cell.py','evidence/chromagate.json')}}

def norm(y):
    return np.linalg.norm(cell.opp(y)*255.,axis=1)

def compare(y,base,target):
    a,b,t=map(norm,(y,base,target))
    reduced=b-a>EPS
    diff=abs(a-t)-abs(b-t)
    def count(x):return int(x.sum())
    i=int((b-a).argmax())
    return dict(pixels=len(y),means=[float(v.mean())for v in (a,b,t)],
                reduced=count(reduced),over1=count(b-a>1.+EPS),increased=count(a-b>EPS),
                improved=count(reduced&(diff < -EPS)),worsened=count(reduced&(diff>EPS)),
                lost_on_target=count(reduced&(abs(b-t)<EPS)),
                below=count(a<t-EPS),below1=count(a<t-1.-EPS),
                loss=float(np.maximum(t-a,0.).mean()),excess=float(np.maximum(a-t,0.).mean()),
                rms=float(np.sqrt(np.mean((t-a)**2))),shift=float((a-b).mean()),
                worst=dict(index=i,before=float(b[i]),after=float(a[i]),target=float(t[i])))

def run(folder):
    source=pins()
    paths=json.loads((D.parent/'koruma/pins.json').read_text())
    d=read('chromagate')
    report={}
    for i,style in enumerate(c.sg.calibration.STYLES):
        x,p,q,n1,n3=np.stack(c.sg.calibration.read(folder,style,paths))/255.
        assert x.shape==(373248,3)
        m,a=c.inputs(x,p,q)
        rows=report[style]={}
        for k,b in d['experiments'].items():
            r=b['history'][-1]
            assert r['passed']
            w=np.asarray(r['weights'])
            g=(m@w[:16])[:,None]
            if k.startswith('free/'):g=g+w[-2]*a['s']
            z=g+w[-1]*a[b['selected']]
            y=q+c.fit.rgb.protect(q,z)
            no=q+c.fit.rgb.protect(q,g)
            out=rows[k]={}
            for stage,u,v in (('projected',y,no),('stored',cell.encode(y)/255.,cell.encode(no)/255.)):
                np.testing.assert_allclose(c.stats(u,x,q,n1,n3),r['measures'][stage][i],rtol=0.,atol=1.e-10)
                out[stage]=dict(no_x=compare(u,v,n3),Q=compare(u,q,n3),X=compare(u,x,n3))
    return dict(inputs=source,phase=0,tiles=96,styles=report)

def verify(doc):
    assert doc['inputs']==pins() and doc['phase']==0 and doc['tiles']==96
    assert tuple(doc['styles'])==tuple(c.sg.calibration.STYLES)
    for rows in doc['styles'].values():
        assert rows.keys()==read('chromagate')['experiments'].keys()
        for k,m in rows.items():
            assert set(m)=={'projected','stored'}
            for stage,z in m.items():
                assert set(z)=={'no_x','Q','X'}
                for v in z.values():
                    assert 0<=v['lost_on_target']<=v['worsened']
                    assert v['improved']+v['worsened']<=v['reduced']
                    assert 0<=v['over1']<=v['reduced']<=v['pixels']-v['increased']<=373248
                    assert 0<=v['below1']<=v['below']<=v['pixels']==373248
                    a,b,t=v['means']
                    assert abs(a-b-v['shift'])<1.e-9 and abs(a-t-v['excess']+v['loss'])<1.e-9
                    assert v['loss']+v['excess']<=v['rms']+1.e-9
                    for field in ('loss','excess','rms','below','below1'):assert v[field]==z['Q'][field]
                if stage=='projected' and k.startswith('unit/'):
                    assert abs(z['no_x']['means'][1]-z['Q']['means'][1])<1.e-9

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write('chromaloss',doc)
    doc=read('chromaloss')
    verify(doc)
    for k in read('chromagate')['experiments']:
        a=[s[k]['projected']['no_x']for s in doc['styles'].values()]
        print(k,*(sum(v[t] for v in a)for t in ('reduced','improved','worsened','lost_on_target')),
              np.round(np.mean([v['means']for v in a],axis=0),6))
