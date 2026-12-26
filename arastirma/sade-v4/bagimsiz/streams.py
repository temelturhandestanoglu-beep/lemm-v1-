"""Replay the original stimuli. Candidates only see unboosted inputs. V3 is scored separately."""
from pathlib import Path
import sys,json,os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
import numpy as np
from candidates import batch
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'denge'))
import flicker_cpu as f
def collect(t,names):
    base=t[2]
    new=batch((*t[:3],None,*t[4:]))
    labels=['V3',*new]
    if not names:names.extend(labels)
    assert names==labels and len(set(names))==len(names)
    test=np.stack(list(new.values()))
    assert np.isfinite(test).all() and test.min()>=0. and test.max()<=1.
    assert abs(test-base).max()<=14/255.+1.e-10
    return np.stack([base+t[3],*new.values()])
def render(t):
    return collect(t,f.names)
f.render=render
def init():
    from types import SimpleNamespace
    f.init(SimpleNamespace(lab=D.parent/'isik',candidate=D/'candidates.py',batch='batch'))
    f.selfcheck()
if __name__=='__main__':
    sys.argv=[sys.argv[0],'--candidate',str(D/'candidates.py'),'--batch','batch','--out',str(D/'evidence/flicker.json')]
    f.main()
