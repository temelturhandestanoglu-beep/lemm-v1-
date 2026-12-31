"""One-pass calibration screening on the open development sets, not a blind decision."""
import torch,numpy as np
from pathlib import Path
import train,fit2,measure2,radiance as r
from distribution import features
from photometry import tensor_grid
from field import probe,audit,stage

@torch.no_grad()
def rank(paths):
    nets={p.stem:r.load(p) for p in paths}
    results={k:{} for k in nets}
    for key,root in [('ray',train.RAY),('light',train.LIGHT)]:
        for p in sorted((root/'dev').glob('*.npz')):
            print(key,p.stem,flush=True)
            d=fit2.npz(p)
            x,t=d['x'],d['t']
            links=measure2._timeline(d)
            ages,old=measure2._carry(d,links,True)
            f,fb=[features(d[k]) for k in ('x','x0')]
            for name,m in nets.items():
                def one(f,x):
                    g=m.weight(r.tensor(x))[:,None,None,:]
                    a=m.direct.predict(f)[-1]
                    b=m.film.predict(f)[-1]
                    return (x+(b+(a-b)*g).numpy()).clip(0,1),g.numpy()
                y,g=one(f,x)
                y0,g0=one(fb,d['x0'])
                z={}
                measure2._traces(z,d,y,y0,ages,old)
                e=np.abs(y-t)
                z.update(mae=float(e[~d['hud']].mean()),gate=float(g.mean()),switch=float(abs(g-g0).mean()))
                for k in range(1,7):
                    mask=(d['material']==k)&~d['hud']
                    z['mat'+str(k)]=float(e[mask].mean()) if mask.any() else None
                results[name].setdefault(key,{})[p.stem]=z
    for name,d in results.items():
        d['averages']={k:{metric:np.mean([z[metric] for z in rows.values() if z[metric] is not None])
                       for metric in ['mae','gate','switch','ghost1','reverse1','ghost2','reverse2','mat1','mat2','mat3','mat4','mat5','mat6']} for k,rows in d.items()}
        print(name,d['averages'],flush=True)
    return results
if __name__=='__main__':
    import sys
    paths=list(map(Path,sys.argv[2:]))
    train.record(Path(sys.argv[1]),rank(paths))
