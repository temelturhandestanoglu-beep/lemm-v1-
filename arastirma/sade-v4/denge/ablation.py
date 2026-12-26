"""Isolate calm's colour gate on the static sat scene. CPU surrogate, full support.
Run after flicker_cpu.py --candidate proxy.py --batch batch --out evidence/flicker.json.
The frozen gate is diagnostic only. No history is added to any implementation.
"""
import argparse,json,sys
from pathlib import Path
from types import SimpleNamespace

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--denge',type=Path,default=Path(__file__).resolve().parent)
    p.add_argument('--out',type=Path,default=Path('evidence/ablation.json'))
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
    first=f.field('sat',0)[0]   # first SCORING frame, not first warmup
    light=lambda x: x@np.array([.25,.5,.25])
    gate=lambda x: m.smooth(3.5/255.,8./255.,np.ptp(x,-1,keepdims=True))
    frozen=gate(first)
    weights=[]
    def batch(t):
        x,A,B,u,slot,other,own,trust,age,mv=t
        np.testing.assert_allclose(light(x),light(first),rtol=0,atol=1e-14)
        assert np.all(trust==1.) and np.all(mv==0.)
        p,q=(other,B-A) if slot else (A-x,other)
        a,n,b,z=proxy.mix.parts(p,q)
        k=m.smooth(.12,.24,light(x))[...,None]
        assert np.all(k==0.)
        low=.10*a+.48*b+1.4*(z-b)+.25*(n-a)
        high=-.125*a+.72*b+1.5*(z-b)
        correction=m.clipc(low+k*(high-low))
        gates={'calm':gate(x),'open':np.ones_like(k),'luma_only':np.zeros_like(k),
               'neighbour':gate(.25*sum(m.star(x))),'first_colour':frozen}
        actual={name:k+(1.-k)*g for name,g in gates.items()}
        weights.append(f.track(np.stack(list(actual.values())),0.))
        result={name:np.clip(B+u+w*correction,0.,1.) for name,w in actual.items()}
        np.testing.assert_array_equal(result['calm'],proxy.batch(t)['calm'])
        np.testing.assert_array_equal(result['luma_only'],B+u)
        if len(weights)==1:np.testing.assert_array_equal(result['calm'],result['first_colour'])
        return result
    f.extra=batch
    labels=['V3','weave','calm']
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
                assert v[0]==v[f.names.index('luma_only')]
            cases[key]=row
    assert len(cases)==4
    avg={key:np.mean([r[key] for r in cases.values()],axis=0).tolist() for key in row}
    for metric,v in avg.items():
        prior=baseline['mean']['sat']['three'][metric]
        np.testing.assert_allclose(v[:3],np.array(prior)[idx],rtol=0,atol=1e-12)
    w=np.stack(weights)
    gates={'names':f.names[2:],'mean':f.means(w).tolist(),'mean_abs_step':f.means(abs(np.diff(w,axis=0))).tolist()}
    assert gates['mean_abs_step'][0]>0 and gates['mean_abs_step'][-1]==0.
    res=dict(scene='sat',target='three',warmup=f.WARM,scored=f.N,conditions=len(cases),
             names=f.names,mean=avg,cases=cases,gate=gates,hash=pins)
    a.out.write_text(json.dumps(res,indent=2,allow_nan=False)+'\n')
    print(f.names)
    for key in ['away','level','rounded_away']:print(key,np.round(avg[key],7))
    print(gates)
if __name__=='__main__':main()
