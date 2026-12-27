"""Verify projected solutions on clipped, byte-domain RGB, with fixed phase-zero targets."""
import json
import sys
from pathlib import Path
import numpy as np
from tonaltrain import D, STYLES, GROUPS, features, digest
from tonalbound import projection
from echomodel import limit

GOAL = np.array([7.46,14.03,1.94])
SIGN = np.array([-1.,1.,1.])


def data(folder):
    sys.path[:0] = [str(D.parent/'omuz'),str(D.parent/'koruma')]
    from still import st, sub
    xmat,outputs = [],[]
    for style in STYLES:
        x,p,q,n1,n3 = [sub(a,0) for a in st.read(folder,style)]
        assert x.shape==(32,108,108,3)
        xmat.append(np.stack([s.ravel() for s in features(x,p,q)],axis=1))
        outputs.append(np.stack([s.ravel() for s in (x,q,n1,n3)]))
    return np.concatenate(xmat),np.concatenate(outputs,axis=1)


def stats(v,x,q,one,three):
    def rms(s):return np.sqrt(np.mean((s*255.)**2))
    return np.array([rms(v-one),rms(v-x),rms(v-q),rms(v-three)])


def fit(block,idx,mat,samples):
    x,q,one,three = samples
    levels = GOAL.copy()
    attempts = []
    for iteration in range(6):
        result = projection(block,idx,levels)
        w = np.zeros(2*len(GROUPS))
        w[idx] = np.rint(8192.*np.array(result['weights']))/8192.
        d = mat@w
        y = q+limit(q,d)
        raw = stats(q+d,*samples)
        final = stats(y,*samples)
        assert np.all((0.<=y)&(y<=1.))
        slack = SIGN*(np.minimum(SIGN*raw[:3],SIGN*final[:3])*SIGN-GOAL)
        ok = bool((slack>=0.).all())
        attempts.append(dict(levels=levels.tolist(),raw=raw.tolist(),final=final.tolist(),passed=ok,
            clipped=int(np.count_nonzero(limit(q,d)!=d)),max=float(np.max(abs(d))*255.),
            weights=w.tolist(),changed=float(np.max(abs(y-(q+d)))*255.)))
        if ok:break
        # Increase the internal safety margin only. Both raw and final must pass.
        levels += SIGN*np.where(slack<0.,-slack+.002,0.)
        assert (SIGN*(levels-GOAL)>=0.).all()
    return attempts


def run(folder):
    src = D/'evidence/tonalmoments.json'
    rec = json.loads(src.read_text())
    assert rec['phase']==0 and rec['tiles']==96 and rec['groups']==list(GROUPS)
    block = np.array(rec['matrices'])[:,0].mean(0)
    mat,samples = data(folder)
    assert mat.shape==(96*108*108*3,32)
    np.testing.assert_allclose(mat.T@mat*(255.**2/len(mat)),block[:-4,:-4],rtol=0.,atol=1e-9)
    out = {}
    for name,group in [('expanded',range(16)),('compact',[0,1,2,3,4,5,6,8,9,10,12,13,15]),
                       ('no_phase',[0,2,4,6,7,8,9,10,11,12,13,14]),('signed',[0,1,4,5,6,8,9,10,11,12,13])]:
        idx = [i*2+j for i in group for j in (0,1)]
        out[name] = fit(block,idx,mat,samples)
        last = out[name][-1]
        print(name,len(out[name]),last['passed'],np.round(last['final'],6),last['clipped'],flush=True)
    files = [src,D/'tonaltrain.py',D/'tonalbound.py',D/'frontier.py',D/'echomodel.py',Path(__file__).resolve()]
    return dict(phase=0,tiles=96,order=['N1','X','Q','N3'],requirements=GOAL.tolist(),
                inputs={str(p.relative_to(D)):digest(p) for p in files},runs=out)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    results = run(Path(sys.argv[1]))
    (D/'evidence/tonalfit.json').write_text(json.dumps(results,allow_nan=False,indent=1)+'\n')
