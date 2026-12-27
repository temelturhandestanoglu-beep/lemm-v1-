"""Offline diagnostic only. Test whether one fixed per-pixel parity bias is predictive."""
from pathlib import Path
import argparse,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
import matched as m
from matched import g
import overview

def group(z):
    g.require(z.ndim==3 and z.shape[0]==8 and z.shape[1]>0 and z.shape[2] in (2,3),'expected 8 frames of RGB or opponent codes')
    d=np.diff(z.astype(np.int32),axis=0)
    energy=lambda v:int(np.square(v,dtype=np.int64).sum())
    step=energy(d)
    projected=energy(d[1::2].sum(0)-d[::2].sum(0))
    numerator=7*step-projected
    g.require(numerator>=0,'invalid projection')
    test=d[[3,5]]
    residual=test-d[1]
    change=np.sum(residual**2-test**2,axis=-1)
    return dict(step_sq=step,alternating_fraction=projected/(7*step) if step else None,
                step_rms=float(np.sqrt(step/d.size)),floor_rms=float(np.sqrt(numerator/(7*d.size))),
                step_codes=d.size,forward_pairs=change.size,forward_sq=energy(test),
                forward_corrected_sq=energy(residual),forward_worse=int((change>0).sum()),
                forward_better=int((change<0).sum()))

def run(lab,model,power,keys):
    _,stripe=m.pattern()
    visible=~stripe.any(axis=0)
    rows={}
    for key in keys:
        a,records=m.read(lab,model,power,key)
        overview.check_runs(records,model,int(power),key,'stripe')
        output={}
        for name,b in [('rgb',a[:,visible]),('colour',m.chroma(a[:,visible]))]:
            output[name]=group(b)
        rows[key]=dict(rgba_sha256=records[0]['rgba_sha256'],**output)
        print(model,power,key,'parity and forecast ratio',*[round(output[q]['alternating_fraction'],4) for q in ('rgb','colour')],round(output['rgb']['forward_corrected_sq']/output['rgb']['forward_sq'],4),flush=True)
    return dict(power=int(power),model=model,methods=rows,wall=int(visible.sum()),script=g.build.sha(Path(__file__)))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('lab',type=Path)
    p.add_argument('model',choices=g.MODELS)
    p.add_argument('power',choices=('1','2','3'))
    a=p.parse_args()
    value=run(a.lab.resolve(),a.model,a.power,{'1':['v3','chime'],'2':['v3','aralik'],'3':['v3','spar','pergel']}[a.power])
    g.w.save(D/f'projection-{a.model}-{a.power}.json',value)
