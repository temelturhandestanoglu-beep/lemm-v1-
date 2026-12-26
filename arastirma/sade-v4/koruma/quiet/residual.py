"""Exploratory sensitivity to a same-slot residual. No shader integration."""
from pathlib import Path
import slowpan as sp, quiet as q
import numpy as np, sys, json
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import model
# Preserve exactly aligned cases. Test fixed signs and two magnitudes,
# without retuning against each source or speed.
class C:
    both=staticmethod(model.both)
    raw=staticmethod(model.raw)
    def __init__(self):
        for k in [-.5,-.25,.25,.5]:
            def residual(*a,gain=k):
                x,A,B,u,s,other,old,trust,age,mv=a
                z=B+u
                # Already available fresh vs old, previous slot coords moved to this pixel.
                e=(B-A if s else A-x)-old
                extra=model.pieces(*a)[0]+gain*e
                return q.sat(z+np.clip(extra,-2./255.,2./255.))
            setattr(self,'r'+str(k),residual)
if __name__=='__main__':
    q.CORE=(q.R>=5)&(q.R<q.H-5)&(q.C>=12)&(q.C<q.W-12)
    q.ADJ=q.CORE[:,1:]&q.CORE[:,:-1]
    q.SEAM=q.ADJ & (q.C[:,1:]%16==0)
    sp.METHODS=('v3','raw','both','r-0.5','r-0.25','r0.25','r0.5')
    r={}
    for speed in sp.SPEEDS:
        for op in q.MODELS:
            s=sp.sweep(speed,op,C())
            r[f'{speed}/{op}']=s
    count={}
    for m in sp.METHODS[1:]:
        count[m]={k:sum(t[m][k]>t['v3'][k]+1e-8 for t in r.values())
                for k in ('rgb','temporal','start_stop','phase','color_temporal','edge_X','jump')}
        print(m,count[m],flush=True)
    Path('residual.json').write_text(json.dumps(dict(above_v3=count,results=r),allow_nan=False,indent=2)+'\n')
