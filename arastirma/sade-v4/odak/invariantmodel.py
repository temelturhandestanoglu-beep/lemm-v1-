"""Zero change for arbitrary phase redistribution if the total and input agree."""
from pathlib import Path
import numpy as np
import runpy,json
D=Path(__file__).resolve().parent
basis=runpy.run_path(str(D/'invarianttrain.py'))['basis']
limit=runpy.run_path(str(D/'echomodel.py'))['limit']
W=json.loads((D/'evidence/invariantweights.json').read_text())
def pic(x,p,q,**_):
    q=np.clip(q,0.,1.)
    features=basis(x,q)
    return {name:q+limit(q,sum(f*c for c,f in zip(row,features,strict=True)if c))
            for name,row in W.items()}
def batch(t):return pic(*t[:3])
