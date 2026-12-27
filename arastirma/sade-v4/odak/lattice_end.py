"""Factor the last stationary image into background and wire changes at fixed geometry."""
from pathlib import Path
import numpy as np
from summary import D,E,sha,read,write
import lattice
from lattice import scene as s


def images():
    old,a,turn,camera=s.geometry(17./24.)
    new,b,angle,pos=s.geometry(1.)
    np.testing.assert_array_equal(a,b)
    assert turn==angle and np.array_equal(camera,pos)
    grain=np.sin((s.X+camera[0])*1.5)*np.cos((s.Y+camera[1])*1.2)
    bases={'old':np.array([19.,16.,22.])+grain[...,None]*np.array([1.7,2.4,1.1]),
           'new':np.array([40.,51.,31.])+grain[...,None]*np.array([6.,2.,5.])}
    colors={'old':np.array([134.,58.,41.]),'new':np.array([37.,103.,187.])}
    out={k+'/'+j:np.rint(w+a[...,None]*(c-w))/255. for k,w in bases.items()for j,c in colors.items()}
    np.testing.assert_array_equal(old,out['old/old'])
    np.testing.assert_array_equal(new,out['new/new'])
    return out,a


def run():
    doc=read('lattice')
    lattice.verify(doc)
    bank,a=images()
    bins={'empty':s.CORE&(a==0.),'edge':s.CORE&(a>0.)&(a<1.),'solid':s.CORE&(a==1.),'all':s.CORE}
    assert sum(v.sum()for v in list(bins.values())[:3])==s.CORE.sum()
    assert all(v.any()for v in bins.values())
    averages={}
    for k,x in bank.items():
        panel=averages[k]={}
        for op in s.PROFILES:
            sequence=[(x,np.zeros((s.H,s.W,2)),None)]*6
            rgb = lattice.sequence(sequence,op,0)
            assert np.max(abs(rgb-rgb[0]))<1.e-12
            for code,y in [('raw',rgb[-1]*255.),('fp16_rgb8',np.rint(rgb[-1].astype(np.float16).astype(float)*255.))]:
                err = abs(y[...,1:,:]-y[...,:1,:])
                table=panel[op+'/'+code]={}
                for name,mask in bins.items():
                    score=err[mask].mean((0,2))
                    table[name]=dict(n=int(mask.sum()),mae=score.tolist(),difference=(score-score[0]).tolist())
                if k=='new/new':
                    for case,record in doc['cases'].items():
                        if case.split('/')[2]!=op:continue
                        v=record[code]['end']
                        assert v['n']==3*s.CORE.sum() and not any(v['dt'])
                        np.testing.assert_allclose(v['mae'],table['all']['mae'],rtol=0.,atol=1e-10)
    for k,v in averages.items():
        for region in ('all','empty','edge','solid'):
            val=np.mean([v[op+'/fp16_rgb8'][region]['mae'] for op in s.PROFILES],0)
            print(k,region,np.round(val[[0,7,8,9,10]],4))
    return dict(sha256={'lattice_end.py':sha(Path(__file__)),'evidence/lattice.json':sha(E/'lattice.json')},
                names=lattice.NAMES,panels=averages,comparisons=72)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    write('lattice_end',run())
