"""Read-only diagnostic for the final stationary surface. No coefficient search."""
from pathlib import Path
import numpy as np
from summary import read,write,sha,D,E
import lattice_end as le
import flowmodel as flow


def measure():
    doc=read('lattice_end')
    images,a=le.images()
    names=list(flow.groups)
    masks={'all':le.s.CORE,'edge':le.s.CORE&(a>0)&(a<1),'empty':le.s.CORE&(a==0)}
    rows={}
    for key,x in images.items():
        group=rows[key]={}
        for profile in le.s.PROFILES:
            block=group[profile]={}
            transform=lambda z:le.s.transfer(z,profile)
            p=transform(x)
            q=transform(p)
            reference=transform(q)
            g,local=flow.predict(x,p-x,q-p)
            actual=flow.pic(x,p,q)
            f=list(flow.terms(x,p,q))
            for n in names:
                w=flow.plans[n]['weights']
                learned=sum(k*v for k,v in zip(w,f,strict=True) if k)
                terms={'tone':learned,'forward':local[n],'both':(1.-g)*learned+g*local[n]}
                panel=block[n]={}
                for mode,d in terms.items():
                    y=q+flow.limit(q,d)
                    if mode=='both':np.testing.assert_array_equal(y,actual[n])
                    score=panel[mode]={}
                    for code,encode in [('raw',lambda t:t*255.),('fp16_rgb8',lambda t:np.rint(t.astype(np.float16).astype(float)*255.))]:
                        err=abs(encode(y)-encode(reference))
                        for region,mask in masks.items():
                            v=float(err[mask].mean())
                            score[region+'/'+code]=v
                            if mode=='both':
                                old=doc['panels'][key][profile+'/'+code][region]['mae'][doc['names'].index(n)]
                                assert abs(v-old)<1.e-10
                panel['support']={region:float(g[mask].mean())for region,mask in masks.items()}
    return dict(inputs={'lattice_terms.py':sha(Path(__file__)),'evidence/lattice_end.json':sha(E/'lattice_end.json'),
                        'flowmodel.py':sha(D/'flowmodel.py')},names=names,rows=rows)


def summary(doc):
    for k,group in doc['rows'].items():
        for region in ('empty','edge'):
            for n in doc['names']:
                values=[v[n]for v in group.values()]
                def avg(mode):return np.mean([r[mode][region+'/fp16_rgb8']for r in values])
                print(k,region,n,round(float(np.mean([v['support'][region] for v in values])),4),
                      *[round(avg(mode),4) for mode in ('tone','forward','both')])


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    data=measure()
    write('lattice_terms',data)
    summary(data)
