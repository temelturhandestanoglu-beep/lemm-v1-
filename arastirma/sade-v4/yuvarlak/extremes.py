"""Numerical probes at full strength. Every value is a code, prior to colour management."""
from pathlib import Path
import numpy as np,json
from candidates import pic
D=Path(__file__).resolve().parent
def probe(x,p,q,**kw):
    def col(v):return np.broadcast_to(np.array(v,dtype=float),(1,1,3))/255.
    u,a,b=map(col,(x,p,q))
    for k in ('past','raw_now'):
        if k in kw:kw[k]=col(kw[k])
    return {m:y[0,0]*255. for m,y in pic(u,a,b,a-u,u,**kw).items()}
def quant(z):return np.rint(z.astype(np.float16).astype(float)*255.)
def run():
    black=probe(28,10,0,gap=1.)
    red=lambda r,t:probe((r,100,100),(r,106,106),(r,112,112),gap=t)
    a,b,c,d=red(0,0.),red(1,0.),red(0,1.),red(1,1.)
    white=probe(220,220,252,slot=1,gap=1.)
    raw=probe(5,0,5,past=-9,raw_now=-9)
    clipped=probe(5,0,5,past=-5,raw_now=-5)
    tab={}
    for m in black:
        tab[m]=dict(black=black[m][0],cross=float(abs(a[m]-b[m])[1]),cross_gap=float(abs(c[m]-d[m])[1]),
                    white=white[m][0],half=float(np.float16(white[m][0]/255.))*255.,
                    white8=int(quant(white[m]/255.)[0]),same_past=clipped[m][0],
                    clip_past=raw[m][0],clip_change=abs(raw[m][0]-clipped[m][0]))
    assert tab['bridge']['black']>1.7 and tab['layer']['cross_gap']>5.
    assert tab['layer']['white8']==255 and tab['bridge']['clip_change']>5.
    for m in ('guarded','signedfix'):
        v=tab[m]
        assert max(v[k]for k in ('black','cross','cross_gap','clip_change'))==0 and v['white8']==254
    # Sweep the neutral darkening response, all x=1..28, including q clamped at black.
    x=np.arange(1,29,dtype=float)[:,None,None]+np.zeros((1,29,3))
    p=np.maximum(x-np.arange(29,dtype=float)[None,:,None],0)
    q=np.maximum(p+.60*(p-x),0.)
    all_y=pic(x/255.,p/255.,q/255.,(p-x)/255.,x/255.,gap=1.)
    for m,y in all_y.items():
        tab[m]['turn']=int(((y[...,0]*255.>q[...,0]+1e-8)&(p[...,0]<x[...,0])).sum())
        if m in ('guarded','signedfix'):assert tab[m]['turn']==0
    return tab
if __name__=='__main__':
    data=run()
    for m in ('layer','bridge','guarded','signedfix'):print(m,data[m])
    (D/'evidence/extremes.json').write_text(json.dumps(data,allow_nan=False)+'\n')
