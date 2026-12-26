"""Under a fixed change of weighted brightness vary the chromatic component only."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import json,sys
import numpy as np
from candidates import batch
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'bagimsiz'))
import directional as d
def model(x,op):
    edge=np.pad(x,((1,1),(1,1),(0,0)),mode='edge')
    ring=.25*(edge[:-2,1:-1]+edge[2:,1:-1]+edge[1:-1,2:]+edge[1:-1,:-2])
    diff=np.clip(x-ring,-.14,.14)
    if op=='base': edit=x*(1.-x)*([.22,.12,-.16]+.42*(x[...,[1,2,0]]-.50))+.24*diff
    else:
        assert op=='alt'
        edit=x*(1.-x)*([-.31,.29,.17]+.58*(x[...,[2,0,1]]-.48))-.19*diff
    return np.clip(x+edit,0.,1.).astype(np.float16).astype(float)
def run():
    d.q=d.load(D.parent/'koruma/quiet/quiet.py','proxy_quiet')
    d.q.model=model
    d.batch=batch
    dirs=[(8,-4,0),(-8,4,0),(0,-4,8),(0,4,-8),(8,0,-8),(-8,0,8)]
    assert all(r+2*g+b==0 for r,g,b in dirs)
    changes={f'{lev}-{j}':tuple(u+lev for u in hue) for lev in (0,28,84) for j,hue in enumerate(dirs+([(0,0,0)]if lev else []))}
    assert len(set(changes.values()))==20 and not set(changes.values())&set(d.DELTAS.values())
    d.DELTAS=changes
    samples={}
    keys=('old','overshoot','rms','away','color','peak')
    for op in ('base','alt'):
        for p in (0,1):
            for dx in (0.,-.25):
                values=d.pulse(op,p,dx)
                samples[f'{op}/{p}/{dx}']={k:{mode:{c:v[c] for c in keys}for mode,v in a.items()}for k,a in values.items()}
                print(op,p,dx,flush=True)
    flat=[row for g in samples.values()for row in g.values()]
    def score(rows):
        z=d.combine(rows)
        bad={mode:{key:np.sum((a:=np.array([r[mode][key] for r in rows]))>a[:,:1]+1.e-10,axis=0).tolist()for key in keys}for mode in z}
        return dict(n=len(rows),mean=z,worse=bad)
    groups={f'hue{level}':score([v for g in samples.values()for k,v in g.items() if k.startswith(str(level)+'-') and not k.endswith('-6')])for level in (0,28,84)}
    groups['grey']=score([v for g in samples.values()for k,v in g.items()if k.endswith('-6')])
    assert [g['n']for g in groups.values()]==[48,48,48,16]
    result=dict(names=d.NAMES,deltas=changes,groups=groups,**score(flat),samples=samples)
    (D/'evidence/spectrum.json').write_text(json.dumps(result,allow_nan=False)+'\n')
if __name__=='__main__':run()
