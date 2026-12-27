"""A local transport model for the next edit. Use phase-zero RGB only."""
from pathlib import Path
import json
import sys

import numpy as np

from tonalfit import GOAL, SIGN, data, stats
from tonaltrain import D,digest
from echomodel import limit,smooth
from frontier import solve,SIGNS


def forward(a,b):
    # Two measured displacements. Estimate the change of the displacement,
    # not the displacement itself. J a = b-a, ridge-stabilised rank-one J.
    dot = lambda u,v:(u*v).sum(axis=-1,keepdims=True)
    curve = b-a
    eps = (2./255.)**2
    axial = dot(a,b)/(dot(a,a)+eps)
    along = dot(a,curve)/(dot(a,a)+eps)
    # Bound the extrapolated change to half the norm of the second observation.
    delta = np.clip(axial,0.,1.5)*curve
    ratio = np.sqrt(dot(b,b)/(dot(delta,delta)+eps))
    return dict(drift=b,transport=b+delta*np.minimum(1.,.5*ratio),
                axial=b*(1.+np.clip(along,-.5,.5)),
                coupled=b+np.clip(axial,0.,1.)*(1./3.)*curve)


def moments(mat,samples):
    x,q,_,_ = samples
    s = (q-x).reshape(-1,3)
    t = mat[:,2].reshape(-1,3)
    b = .5*(s+t)
    a = .5*(s-t)
    l = x.reshape(-1,3)@np.array([.25,.5,.25])
    g = np.repeat(smooth(18./255.,72./255.,l),3)
    return g[:,None]*mat,{n:(1.-g)*v.ravel() for n,v in forward(a,b).items()}


def optimize(mat,gram,samples,base,levels):
    x,q,one,three = samples
    refs = np.stack([three-q-base,one-q-base,x-q-base,-base],axis=-1)
    b = (mat.T@refs)*(255.**2/len(mat))
    c = (refs.T@refs)*(255.**2/len(mat))
    basis = np.linalg.solve(gram,b)
    proj = b.T@basis
    residual = np.diag(c-proj)
    assert residual.min()>=-1e-9
    a = np.eye(4)[:,1:]-np.eye(4)[:,:1]
    g = a.T@proj@a
    attempts = []
    target = levels.copy()
    for _ in range(8):
        try:
            opt = solve(g,target**2-residual[1:],(0,1,2))
        except ValueError as exc:
            if str(exc)!='Alt sınır ile eşleşen uygun nokta bulunamadı':raise
            # Do not call this proof of infeasibility. Also record two sphere certificates.
            radius = float(np.sqrt(max(0.,target[0]**2-residual[1])))
            ceilings = [float(np.sqrt((np.sqrt(max(0.,proj[1,1]+proj[j,j]-2.*proj[1,j]))+radius)**2+residual[j])) for j in (2,3)]
            attempts.append(dict(passed=False,levels=target.tolist(),reason=str(exc),
                                 N1floor=float(np.sqrt(max(0.,residual[1]))),XQceiling=ceilings))
            break
        z = np.array(opt['multipliers'])*SIGNS
        u = np.r_[1.,z]
        w = (basis@u)/u.sum()
        optimum = residual[0]+opt['lower_squared']
        assert abs(w@gram@w-2.*w@b[:,0]+c[0,0]-optimum)<1.e-8
        w = np.rint(w*8192.)/8192.
        d = base+mat@w
        y = q+limit(q,d)
        raw,final = stats(q+d,*samples),stats(y,*samples)
        slack = np.minimum(SIGN*raw[:3],SIGN*final[:3])-SIGN*levels
        passed = bool((slack>=0.).all())
        dark = x.reshape(-1,3)@np.array([.25,.5,.25])<=.105
        def masked(v):
            d = v.reshape(-1,3)[dark]
            return float(255.*np.sqrt(np.mean(d*d)))
        attempts.append(dict(levels=target.tolist(),raw=raw.tolist(),final=final.tolist(),
                             dark_n3=masked(y-three),dark_q=masked(y-q),
                             lower_rms=float(np.sqrt(optimum)),weights=w.tolist(),passed=passed))
        if passed:break
        target += SIGN*np.where(slack<0.,-slack+.002,0.)
        assert (SIGN*(target-GOAL)>=0.).all()
    return attempts


def run(folder):
    mat,samples = data(folder)
    active,base = moments(mat,samples)
    gram = (active.T@active)*(255.**2/len(active))
    assert np.linalg.eigvalsh(gram).min()>1e-9
    trials = {}
    # A separate one-tenth-code N1 safety margin checks sensitivity before holdout.
    for n,d in base.items():
        trials[n] = {}
        for mode,level in [('initial',GOAL),('reserve',GOAL-np.array([.10,0.,0.]))]:
            attempts = trials[n][mode] = optimize(active,gram,samples,d,level)
            last = attempts[-1]
            if 'reason' in last:
                print(n,mode,len(attempts),last,flush=True)
                continue
            print(n,mode,len(attempts),last['passed'],np.round(last['final'],5),
                  round(last['dark_n3'],4),round(last['dark_q'],4),flush=True)
    files = [D/k for k in ('transportfit.py','tonalfit.py','tonaltrain.py','frontier.py','echomodel.py',
                            '../omuz/still.py','../koruma/settled.py','../koruma/pins.json')]
    return dict(phase=0,tiles=96,order=['N1','X','Q','N3'],requirements=GOAL.tolist(),
                inputs={str(p.relative_to(D)):digest(p) for p in files},trials=trials)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    result = run(Path(sys.argv[1]))
    (D/'evidence/transportfit.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
