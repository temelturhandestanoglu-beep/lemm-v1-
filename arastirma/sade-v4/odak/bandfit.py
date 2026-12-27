"""Train on phase 0 only. Keep all attempts, including projection failures."""
from pathlib import Path
import sys,json
import numpy as np
import bandbasis
from transportfit import optimize
from tonalfit import data,GOAL
from tonaltrain import digest,D

def run(folder):
    mat,samples=data(folder)
    x,q,_,_=samples
    s=(q-x).reshape(-1,3)
    t=mat[:,2].reshape(-1,3).copy()
    del mat
    rgb=x.reshape(-1,3)
    z=np.stack([v.ravel() for v in bandbasis.features(rgb,s,t)],axis=1)
    trials={}
    for name,(w,base) in bandbasis.anchors(rgb,s,t).items():
        weight=np.broadcast_to(w,s.shape)
        active=(1.-weight.ravel()[:,None])*z
        grams=active.T@active*(255.**2/len(active))
        print(name,np.linalg.eigvalsh(grams)[:3],flush=True)
        assert np.linalg.eigvalsh(grams).min()>1.e-10
        trials[name]={}
        for tag,bound in [('design',7.46),('buffer',7.4),('dual',7.36)]:
            level=GOAL.copy()
            level[0]=bound
            rows=optimize(active,grams,samples,(weight*base).ravel(),level)
            trials[name][tag]=rows
            r=rows[-1]
            print(tag,len(rows),r['passed'],np.round(r.get('final',[]),6),r.get('dark_n3'),r.get('XQceiling'),flush=True)
    files=['bandfit.py','bandbasis.py','transportfit.py','tonalfit.py','tonaltrain.py','frontier.py',
           'echomodel.py','../omuz/still.py','../koruma/settled.py','../koruma/pins.json']
    return dict(phase=0,tiles=96,order=['N1','X','Q','N3'],requirements=GOAL.tolist(),
                inputs={f:digest(D/f)for f in files},trials=trials)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    result=run(Path(sys.argv[1]))
    (D/'evidence/bandfit.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
