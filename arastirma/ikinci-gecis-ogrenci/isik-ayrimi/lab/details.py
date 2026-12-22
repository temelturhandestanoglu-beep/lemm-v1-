"""Post-registration diagnostics. Never used for gating, selection or acceptance."""
import sys,time
from pathlib import Path
import numpy as np
from measure import CACHE, KEYS, MODES, sources, stable, control, fast, shift, targets, write
from bol.score import lab,avg

def detail(k,ph):
    c,e,m=sources(k)
    same=stable(c)
    r1,r2=targets(k,False)
    fun=control if ph<0 else fast
    ob,mate=[fun(k,mode,src,*(() if ph<0 else (ph,))) for mode,src in (('obj',c),('twin',m))]
    path=c['path'][:,0]
    def world(frame,t):
        return shift(frame,*(path[3]-path[t]))[same]
    axis=world(lab(c['x'][2]),2)-world(lab(c['x'][3]),3)
    axis/=np.maximum(np.linalg.norm(axis,axis=1,keepdims=True),1e-6)
    rows=[]
    for name,a in ob.items():
        b=mate[name]
        for t in (3,4):
            delta=world(lab(a[t])-lab(b[t]),t)
            part=(axis*delta).sum(1)
            err=world((a[t]-r1[t])*(a[t]-r2[t]),t)*255**2
            style=world((a[t]-c['x'][t])*255,t)
            # The adjacent pixel difference on the same newly visible surface.
            region=shift(same,*(path[t]-path[3]))
            sel=region[:,1:] & region[:,:-1]
            gradients=[]
            for r in (r1,r2):
                v=(a[t]-r[t])*255
                gradients.append((v[:,1:]-v[:,:-1])[sel])
            assert sel.any()
            rows.append(dict(scene=k,phase=ph,method=name,age=t-2,n=len(part),
                direct=100*avg(part>=2.3),inverse=100*avg(part<=-2.3),
                norm=100*avg(np.linalg.norm(delta,axis=1)>=2.3),axis=avg(part),
                local_err=avg(err),gain=avg(abs(style)),edges=avg(gradients[0]*gradients[1])))
    return rows

def main():
    mode=sys.argv[1]
    assert mode in ('fast','zero')
    for k in KEYS:
        dest=Path('lab/rows')/f'detail_{mode}{k}.csv'
        if dest.exists():continue
        print(time.strftime('%T'),k,mode,flush=True)
        while not (Path('lab/rows')/f'{mode}{k}.csv').exists():time.sleep(4)
        write(dest,[q for ph in ((-1,) if mode=='zero' else (0,1)) for q in detail(k,ph)])
if __name__=='__main__':main()
