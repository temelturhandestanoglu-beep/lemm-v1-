"""Next development intervention. Hold luminance constant while rotating chroma magnitude."""
import numpy as np
from identity import candidate,sha,atomic,EV,read
def run(name,data):
    import score32,learn32,recovery32,fit2
    recovery32.prepare(data)
    fns=score32.functions()
    rows={}
    for path in learn32.paths(data,'dev'):
        d=fit2.npz(path)
        x=d['x'][::4]
        m=~d['hud'][::4]
        l=(x*np.array([.2126,.7152,.0722],'f')).sum(-1,keepdims=True)
        r=rows[path.stem]={}
        for factor in (0.,.25,.5,.75,1.):
            z=(l+factor*(x-l)).clip(0.,1.).astype('f') if factor!=1 else x
            r[str(factor)]={}
            for k in dict.fromkeys(['s32',name,'refit']):
                y=fns[k](z)
                effect=np.abs(y-z).mean(-1)[m]
                r[str(factor)][k]=dict(n=len(effect),mean=float(effect.mean()),p95=float(np.percentile(effect,95)),
                      peak=float(effect.max()),active=float((effect>.001).mean()))
    def avg(k):return float(np.mean([r['1.0'][k]['mean'] for r in rows.values()]))
    return dict(model=candidate(name)[0]['sha256'],manifest=sha(data/'dev/manifest.json'),split='dev',
        test='fixed luminance, response only',fraction=avg(name)/avg('s32') if avg('s32') else None,rows=rows)
