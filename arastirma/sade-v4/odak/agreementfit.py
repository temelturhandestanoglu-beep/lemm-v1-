"""Transport only supported by coherent displacements. No frame or style identifiers."""
import json
from pathlib import Path
import sys
import numpy as np

from transportfit import forward,optimize
from echomodel import smooth
from tonalfit import data,GOAL
from tonaltrain import D,digest


def coordinates(x,a,b):
    lum = (x@np.array([.25,.5,.25],dtype=x.dtype))[...,None]
    day = smooth(18./255.,72./255.,lum)
    norm = lambda z:(z*z).sum(-1,keepdims=True)
    corr = 1.-np.minimum(1.,norm(b-a)/(norm(a)+norm(b)+(1./255.)**2))
    energy = np.sqrt(.5*(norm(a)+norm(b)))
    support = 1.-day
    linear = support*(1.-smooth(3./255.,14./255.,energy))
    return dict(aligned=corr*support,matched=corr*corr*support,local=linear,meet=corr*linear)


def shapes(mat,samples):
    x,q,_,_ = samples
    s = (q-x).reshape(-1,3)
    t = mat[:,2].reshape(-1,3)
    a,b = .5*(s-t),.5*(s+t)
    return coordinates(x.reshape(-1,3),a,b),forward(a,b)


def study(mat,samples):
    masks,bases = shapes(mat,samples)
    trials = {}
    for key,weight in masks.items():
        w = np.repeat(weight.ravel(),3)
        active = (1.-w[:,None])*mat
        gram = (active.T@active)*(255.**2/len(active))
        assert np.linalg.eigvalsh(gram).min()>1.e-9
        methods = trials[key] = {}
        for n,d in bases.items():
            modes = methods[n] = {}
            for mode,level in [('initial',GOAL),('reserve',GOAL-np.array([.10,0.,0.]))]:
                attempts = modes[mode] = optimize(active,gram,samples,w*d.ravel(),level)
                r = attempts[-1]
                if r['passed']:
                    print(key,n,mode,len(attempts),np.round(r['final'],5),round(r['dark_n3'],4),round(r['dark_q'],4),flush=True)
                else:print(key,n,mode,len(attempts),'rejected',r.get('XQceiling'),flush=True)
    return trials


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    result = study(*data(Path(sys.argv[1])))
    files = [D/k for k in ('agreementfit.py','transportfit.py','tonalfit.py','tonaltrain.py','frontier.py','echomodel.py',
                            '../omuz/still.py','../koruma/settled.py','../koruma/pins.json')]
    record = dict(phase=0,tiles=96,order=['N1','X','Q','N3'],requirements=GOAL.tolist(),
                  inputs={str(p.relative_to(D)):digest(p) for p in files},trials=result)
    (D/'evidence/agreementfit.json').write_text(json.dumps(record,allow_nan=False,indent=1)+'\n')
