"""Synthetic flat grey at a colour boundary. The centre and all its own contributions stay grey."""
import itertools,json
from pathlib import Path
from axis import np,pic,L
D=Path(__file__).resolve().parent
def evaluate():
    # Width of a foreground stripe in the four-neighbour cross, and two arrangements of X vs A.
    directions=np.array([v for v in itertools.product([-1,0,1],repeat=3) if min(v)<max(v)])
    levels=[3,8,12,16,20,26,32,40,48,64,90,128,192,228,248,252]
    a=np.array(list(itertools.product(levels,[-2,0,2],[-2,0,2],[1,2,3],[2,6,12,24],range(len(directions)))))
    l,h,j,num,size,dr=[t[:,None]for t in a.T]
    x=np.repeat(l/255.,3,axis=1)
    p=np.clip(x+h/255.,0.,1.);q=np.clip(p+j/255.,0.,1.)
    v=directions[dr[:,0]]
    mean=lambda center,other:center+(num*.25)*(other-center)
    stats={}
    for key in ('uniform','X','A','both'):
        near=np.clip(x+(32/255.*v if key in ('X','both') else 0.),2/255.,253/255.)
        inc=(p-x)+(size/255.*v if key in ('A','both') else 0.)
        # Keep the RGB of every neighbour physically representable.
        inc=np.clip(near+inc,0.,1.)-near
        if key=='X':inc=np.broadcast_to(p-x,near.shape)
        n=mean(p-x,inc);m=mean(x,near)
        rows=stats[key]={}
        for method,y in pic(x,p,q,n,m,second=abs((near-x)@L)[:,None]*(num>=3)).items():
            assert np.isfinite(y).all() and y.min()>=0 and y.max()<=1.
            raw=np.ptp(y*255.,axis=-1)
            rounded=np.ptp(np.rint(y*255.),axis=-1)
            assert raw.max()<1e-10 or key!='uniform'
            rows[method]=dict(n=len(y),mean=float(raw.mean()),peak=float(raw.max()),p99=float(np.percentile(raw,99)),
                tint=int(np.sum(rounded>0)),above1=int(np.sum(rounded>1)),peak8=int(rounded.max()))
    return stats
if __name__=='__main__':
    result=evaluate()
    for k,v in result['both'].items():print(k,v['n'],v['peak8'],v['above1'])
    (D/'evidence/boundary.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
