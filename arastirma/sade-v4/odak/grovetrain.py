"""Re-evaluate only the training pixels, using the exact selected CPU expression order."""
from pathlib import Path
import json,sys
import numpy as np
import calibration as c,grovemodel as m,lockfit as fit
from summary import D

def run(folder):
    peaks={}
    paths=json.loads((D.parent/'koruma/pins.json').read_text())
    for j,style in enumerate(c.STYLES):
        x,p,q,n1,n3=np.stack(c.read(folder,style,paths))/255.
        assert x.shape==(373248,3)
        u=m.centres(x,p,q)
        out=m.pic(x,p,q)
        for width,z in u.items():
            prev=m.plan['fit']['methods'][f'free/{width}/7.38']['attempts'][-1]['measures']
            states=fit.stages(q,z)
            for key,t in zip(fit.STAGES,states,strict=True):
                a=fit.stats(t,x,q,n1,n3)
                b=prev[key][j]
                np.testing.assert_allclose(a,b,rtol=0.,atol=1.e-10)
                peaks[key]=max(peaks.get(key,0.),float(abs(a-b).max()))
            for name,(w,_) in m.PLAN.items():
                if width==w:np.testing.assert_array_equal(out[name],states[1])
    return peaks

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    print(run(Path(sys.argv[1])))
