"""Diagnostic factorial design. Mixed precision cells do not rank candidate models."""
import numpy as np
import fit2,score32,learn32,recovery32
from identity import sha,candidate,WORK,atomic

def evaluate(root,name):
    fn=score32.functions()[name]
    rows={}
    for path in learn32.paths(root,'dev'):
        d=fit2.npz(path)
        x,t,m=d['x'],d['t'],~d['hud']
        r=rows[path.stem]={}
        for a,src in [('float',x),('input8',score32.rgb8(x))]:
            raw=fn(src)
            for b,y in [('float',raw),('output8',score32.rgb8(raw))]:
                e=abs(y-t)[m].mean(1)
                r[a+'_'+b]=dict(mae=float(e.mean()),p95=float(np.percentile(e,95)),n=len(e),
                    effect=float(abs(y-src)[m].mean()),changed=float((abs(y-src).max(-1)[m]>1e-6).mean()))
    diffs={}
    for left,right in [('input8_float','float_float'),('float_output8','float_float'),
                       ('input8_output8','input8_float'),('input8_output8','float_float')]:
        diffs[left+' minus '+right]=score32.stats({k:v[left]['mae']-v[right]['mae'] for k,v in rows.items()})
    return dict(dev=sha(root/'dev/manifest.json'),model=candidate(name)[0]['sha256'],rows=rows,deltas=diffs)
if __name__=='__main__':
    root=recovery32.data_home()
    recovery32.prepare(root)
    atomic(WORK/'encoding.json',evaluate(root,'g32'))
