"""Separate Balance's two chroma-dependent weights on the existing sat scene.
Gate freezing is a diagnostic intervention, not a new history buffer.
"""
import argparse,json,sys
from pathlib import Path
from types import SimpleNamespace

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--denge',type=Path,default=Path(__file__).resolve().parent.parent/'denge')
    p.add_argument('--out',type=Path,default=Path('evidence/balance_ablation.json'))
    a=p.parse_args()
    d=a.denge.resolve()
    sys.path.insert(0,str(d))
    import flicker_cpu as f
    import numpy as np
    pins=f.init(SimpleNamespace(lab=d.parent/'isik',candidate=d/'proxy.py',batch='batch',names=None))
    control=d/'evidence/flicker.json'
    baseline=json.loads(control.read_text())
    assert all(baseline['hash'][k]==h for k,h in pins.items())
    pins.update(ablation=f.digest(Path(__file__)),baseline=f.digest(control))
    proxy=sys.modules['flicker_ext']
    m=proxy.m
    first=f.field('sat',0)[0]
    def light(x):return x@np.array([.25,.5,.25])
    def gates(x):
        span=np.ptp(x,-1,keepdims=True)
        return m.smooth(5./255.,14./255.,span),m.smooth(3.001/255.,5./255.,span)
    g0,h0=gates(first)
    weights=[]
    def batch(t):
        x,A,B,u,slot,other,own,trust,age,mv=t
        np.testing.assert_allclose(light(x),light(first),rtol=0,atol=1e-14)
        assert np.all(trust==1.) and np.all(mv==0.)
        p,q=(other,B-A) if slot else (A-x,other)
        a,n,b,z=proxy.mix.parts(p,q)
        assert np.max(light(x))<=.12
        da=n-a
        db=z-b
        g,h=gates(x)
        def display(g,h):
            c=g*(.45*a-.95*b)+h*(.625*da-.25*db)
            d=g*(-.125*a+.95*b)+1.75*h*db+c-np.mean(c,axis=-1,keepdims=True)
            return np.clip(B+u+m.clipc(d),0.,1.)
        weights.append(f.track(np.stack([g,h]),0.))
        pairs={'balance':(g,h),'lock_g':(g0,h),'lock_h':(g,h0),'lock_both':(g0,h0),
               'only_g':(g,0.),'only_h':(0.,h),'open_g':(1.,h),'open_h':(g,1.),'open_both':(1.,1.)}
        result={name:display(*w) for name,w in pairs.items()}
        np.testing.assert_array_equal(result['balance'],proxy.batch(t)['balance'])
        np.testing.assert_array_equal(display(0.,0.),B+u)
        if len(weights)==1:
            for name in ('lock_g','lock_h','lock_both'):
                np.testing.assert_array_equal(result['balance'],result[name])
        return result
    f.extra=batch
    labels=['V3','weave','balance']
    idx=[baseline['names'].index(name) for name in labels]
    cases={}
    for op in f.q.MODELS:
        for phase in (0,1):
            key=f'{op}/{phase}'
            weights.clear()
            row=f.run('sat',op,phase)['three']
            assert len(weights)==24 and f.names[:3]==labels
            for metric,v in row.items():
                prior=baseline['cases']['sat'][key]['three'][metric]
                np.testing.assert_allclose(v[:3],np.array(prior)[idx],rtol=0,atol=1e-12)
            cases[key]=row
    assert len(cases)==4
    avg={key:np.mean([r[key] for r in cases.values()],axis=0).tolist() for key in row}
    for metric,v in avg.items():
        prior=baseline['mean']['sat']['three'][metric]
        np.testing.assert_allclose(v[:3],np.array(prior)[idx],rtol=0,atol=1e-12)
    w=np.stack(weights)
    stats={'names':['g','h'],'mean':f.means(w).tolist(),'mean_abs_step':f.means(abs(np.diff(w,axis=0))).tolist()}
    res=dict(scene='sat',target='three',warmup=f.WARM,scored=f.N,conditions=len(cases),
             names=f.names,mean=avg,cases=cases,gate=stats,hash=pins)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(res,indent=2,allow_nan=False)+'\n')
    print(f.names)
    for key in ['away','level','rounded_away']:print(key,np.round(avg[key],7))
    print(stats)
if __name__=='__main__':main()
