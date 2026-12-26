"""Temporal stress on real before-frame texture. Never treat the outputs as motion or NVIDIA ground truth."""
from pathlib import Path
import sys,json,argparse,hashlib
from PIL import Image
D0=Path(__file__).resolve().parent
sys.path.insert(0,str(D0.parent/"denge"))
import flicker_cpu as f
import numpy as np
D=Path(__file__).resolve().parent
root=Path(sys.argv[1])
pins=json.loads((root/'sources.json').read_text())
assert pins['revision']=='4999b78c9c47ab0ee1b6763bf5f4dafdb86fbbc5'
f.init(argparse.Namespace(lab=D.parent/'isik',candidate=D/"candidates.py",batch="with_control"))
f.selfcheck()
assert (f.q.W,f.q.H)==(88,46)
fn=f.field
def now(label,i,event):
    _,off,dx=fn(label,i,event)
    pos=16+off
    left=int(np.floor(pos));alpha=pos-left
    x=tile[:,left:left+88]*(1-alpha)+tile[:,left+1:left+89]*alpha
    assert x.shape==(46,88,3)
    if event and i in (-2,-1):x=.6+.25*x
    return x,off,dx
f.field=now
inputs=[v for v in pins['files'] if '__before_full.jpg' in v['path']]
assert len(inputs)==5
labels=['hold','integer','pan38','brake','flashA','moving']
coords={};scores={}
for v in inputs:
    path=root/v['path']
    assert hashlib.sha256(path.read_bytes()).hexdigest()==v['sha256']
    with Image.open(path) as im:
        assert im.size==(1920,1080) and im.mode=='RGB'
        pixels=np.asarray(im)
    # Non-overlapping tiles inside a 60-px margin. Pick p20 and p50 by input luminance only.
    pool=sorted((float((pixels[y:y+46,x:x+128]@np.array([.25,.5,.25])).mean()),x,y)
        for y in range(60,1080-60-45,46) for x in range(60,1920-60-127,128))
    assert len(pool)==280
    for pct in (20,50):
        level,x,y=pool[round((len(pool)-1)*pct/100)]
        tile=pixels[y:y+46,x:x+128].astype(float)/255.
        ident=path.parent.name+str(pct)
        coords[ident]=dict(x=x,y=y,mean=level,quantile=pct)
        print(ident,x,y,round(level,2),flush=True)
        cur=scores[ident]={}
        for label in labels:
            key='paired' if label in f.PULSES else 'three'
            allcases=[f.run(label,model,p)[key] for model in f.q.MODELS for p in (0,1)]
            cur[label]={c:np.mean([z[c] for z in allcases],axis=0).tolist() for c in allcases[0]}
            if label in ('hold','integer'):assert max(cur[label]['step'])<1e-9
assert len(coords)==10
out={}
for label in labels:
    out[label]={key:np.mean([row[label][key] for row in scores.values()],axis=0).tolist() for key in scores[ident][label]}
    print(label,'away',np.round(out[label]['away'],6))
res=dict(inputs=inputs,coords=coords,names=f.names,mean=out,per_tile=scores,
         counts={'steps':10*4*(4*30+2*24),'transitions':10*4*(4*23+2*5),'pixels':928,'pairs':80,'streams':160})
(D/'evidence/realtex.json').write_text(json.dumps(res,allow_nan=False)+'\n')
