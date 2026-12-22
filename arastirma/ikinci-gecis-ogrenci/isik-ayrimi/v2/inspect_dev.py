"""Development-only diagnostics of residuals on the first two frames."""
from measure import sources,stable,shift,_flow,fast
import numpy as np
from gate import detect,track
for k in [26,27,43,45,47,44,20]:
    c,e,m=sources(k); mask=stable(c)
    def get(x,t):
        return shift(x,*(c['path'][3,0]-c['path'][t,0]))[mask]
    old=get(c['x'][2],2)
    mv=_flow(c)
    print('Scene',k,len(old),'RGB',np.round(c['x'][3][mask].mean(0)*255),'old',np.round(old.mean(0)*255),'recall',round(detect(c['x'],mv)[3][mask].mean(),3),flush=True)
    for ph in [0,1]:
        main=fast(k,'obj',c,ph);mate=fast(k,'twin',m,ph)
        for t in [3,4]:
            x=get(c['x'][t],t)
            a,b,z=[(get(y[t],t)-x)*255 for y in [main['Sade'],main['Komsu'],mate['Sade']]]
            d=old-x;d/=np.maximum(np.linalg.norm(d,axis=1,keepdims=True),1e-8)
            projection=lambda y:(d*y).sum(1)
            print(ph,t,'S K twin',*[np.round(r.mean(0),1)for r in [a,b,z]],'dist',*[round(float(np.mean(abs(y-z))),2)for y in (a,b)],'dot',*[round(float(projection(y).mean()),2)for y in (a,b,z)],flush=True)
