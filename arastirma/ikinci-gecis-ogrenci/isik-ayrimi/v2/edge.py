"""After-test diagnostic. Is tapering the V2 residual sufficient to protect thin structures?
No motion changes, no threshold search, no new test claim.
"""
import numpy as np,cv2
from pathlib import Path
import evaluate as e
from motion import robust
from balanced import refine
from gate import track,local_style
def taper(sade,v2,age):
    out=sade.copy()
    for t in range(1,len(out)):
        mask=((age[t]>0)&(age[t]<=2)).astype('f')
        # A false activation on an isolated pixel cannot justify style transfer.
        # Use the separable [1,2,1]/4 neighbourhood, zero adjustment outside.
        diff=v2[t]-sade[t]
        avg=cv2.GaussianBlur(diff,(3,3),0,borderType=cv2.BORDER_CONSTANT)
        support=cv2.GaussianBlur(mask,(3,3),0,borderType=cv2.BORDER_CONSTANT)
        # A one-pixel stripe has support 0.5. Keep the base at such positions.
        w=np.clip(2*support-1,0,1)*mask
        out[t]=(sade[t]+avg*w[...,None]).clip(0,1).astype('f2').astype('f')
    return out
def alternative(k,mode,case,c):
    if k>=60:
        with np.load(e.cache(k,mode,case)) as z:s=z['sade'].astype('f')
    else:
        folder=Path('lab/cache' if k>=40 else 'bol/live')
        with np.load(folder/f'{mode}{k}.npz') as z:s=z['frames'][:,1,:10].astype('f')
    x=c['x'];m=e.vector(c,k,case)
    hit,clean=robust(x,m);age=track(hit,clean)
    result=[]
    for base in s:
        local=local_style(x,clean,base,age)
        v2=refine(x,clean,base,age,local)
        new=taper(base,v2,age)
        assert not np.any(((age==0)|(age>2))&np.any(new!=base,axis=-1))
        result.append(dict(Sade=base,Edge=new))
    return result
def main(shard):
    e.inputs=alternative
    cases=[(k,'exact')for k in [*e.KEYS,*e.DEV]]+[(60,'noise'),(61,'noise'),(64,'half'),(65,'half')]
    for k,case in cases[shard::3]:
        print(k,case,flush=True)
        e.write(Path(f'v2/rows/edge{case}{k}.csv'),e.compute(k,case))
if __name__=='__main__':main(int(e.sys.argv[1]))
