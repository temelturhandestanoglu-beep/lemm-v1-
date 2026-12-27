"""Counterfactual CPU test of chroma quantization. No product or GPU changes."""
import os,sys,json,runpy,tempfile,hashlib
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import transfer
TARGETS=('arc','span','grad','track','secant')

def joint(z,weights):
    # Round the R-G and B-G coordinates first. Choose the nearest feasible
    # green level given the two rounded differences and the selected cost.
    s=z*255.
    offsets=np.rint(s-s[...,1:2])
    g=np.rint((s-offsets)@weights)
    g=np.clip(g,-offsets.min(-1),255.-offsets.max(-1))
    return (offsets+g[...,None])/255.

def pic(*args,**kwargs):
    measurements=transfer.pic(*args,**kwargs)
    choices={'shield':measurements['shield']}
    for key in TARGETS:
        z=measurements[key]
        choices[key]=z
        choices[key+'_rgb']=joint(z,np.ones(3)/3.)
        choices[key+'_luma']=joint(z,np.array([.2126,.7152,.0722]))
    return choices

def collect(tmp,prior):
    files=['izlek/unseen.py','izlek/stage.py','omuz/candidates.py','omuz/filament.py',
           'omuz/transverse.py','eksen/oblique.py','bagimsiz/directional.py','koruma/quiet/quiet.py']
    files+=['izlek/evidence/'+k+'.json' for k in ('filament','transverse','oblique')]
    for k in files:
        path=tmp/k
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_bytes(transfer.upstream(k,prior['sha256'][path.name]))
    old=sys.argv
    try:
        sys.argv=['unseen.py','--root',str(tmp),'--candidate',str(D/'quant.py'),'--out',str(tmp/'result.json')]
        runpy.run_path(str(tmp/'izlek/unseen.py'),run_name='__main__')
    finally:sys.argv=old
    return json.loads((tmp/'result.json').read_text())

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    prior=json.loads(transfer.upstream('izlek/evidence/unseen.json',transfer.RECORD))
    archive=json.loads((D/'evidence/transfer.json').read_text())
    assert archive['local_sha256']==transfer.provenance()
    with tempfile.TemporaryDirectory() as t: results=collect(Path(t),prior)
    assert results['bank']==archive['bank']
    for mode in ('normal','isolated'):
        assert results[mode]['cases']==2304
        for ref in ('hue','empty'):
            k='fp16_rgb8/'+ref
            for m in ['V3','shield',*TARGETS]:
                a=archive['names'].index(m)
                b=results['names'].index(m)
                for field,values in archive[mode][k].items():
                    if isinstance(values,list):
                        assert values[a]==results[mode][k][field][b],(mode,k,m,field)
    # Quantized candidates are not comparable in the raw branch of the test.
    out=dict(sha256=results['sha256'],names=results['names'],modes={mode:{ref:results[mode]['fp16_rgb8/'+ref]
             for ref in ('hue','empty')} for mode in ('normal','isolated')})
    (D/'evidence/quant.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
