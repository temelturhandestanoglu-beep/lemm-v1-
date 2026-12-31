"""Pre-candidate grouping and achromatic counterfactuals."""
from pathlib import Path
import gzip,json
import numpy as np
import spatial

def baseline():
    d=json.loads(gzip.decompress(Path('s32/evidence/regression32.json.gz').read_bytes()))
    draws=np.random.default_rng(2027).integers(8,size=(4000,8))
    out={}
    for k in ['mae','static_mae','moving_mae']+[f'mat{i}_mae' for i in range(1,7)]:
        e=np.array([[v[m][k] for m in ['X','s32','g32']] for v in d['rows'].values()])
        b=e[:,0]-e[:,1]
        ci=np.percentile(b[draws].mean(1),[2.5,97.5])
        out[k]=dict(B=b.mean(),ci=ci.tolist(),positive=bool(ci[0]>.0001),
                    line=e[:,0].mean()-.9*b.mean(),G32=(e[:,0]-e[:,2]).mean()/b.mean() if ci[0]>.0001 else None)
    return out

def grey():
    # Lambertian receiver, ambient 80% plus direct 20%. The offset bar blocks the direct ray.
    x=np.full((2,48,48,3),.1,'f')
    x[:,:,24:]=.8
    x[1,10:38,30:33]=.1
    t=x.copy()
    t[1,10:38,24:30]*=.8
    return x,t

def diagnose(m):
    x,t=grey()
    a,b,r=m.layers(spatial.tensor(x))
    z=x+r.detach().numpy().transpose(0,2,3,1)
    u=z[0,24]
    return dict(pair_diff=float(abs(a[:,:16]-a[:,16:]).max().detach()),
                second=float(abs(b).max().detach()),pre24=u[24].tolist(),far=u[32].tolist(),
                white=int((z[0]>=1).all(-1).sum()),identity=float(abs(z[0]-x[0]).max()),
                shadow_target=float(t[1,24,28,0]),shadow=float(z[1,24,28,0]))
if __name__=='__main__':
    print(json.dumps(dict(group=baseline(),**{p.stem:diagnose(spatial.decode(p.read_bytes()))
                         for p in map(Path,['models/s32.g2','s32/models/g32.g2'])}),indent=2))
