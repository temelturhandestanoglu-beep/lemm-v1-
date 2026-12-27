"""Measure the cost of chromatic direction protection at full and partial confidence."""
import sys,json
from pathlib import Path
import numpy as np
from summary import D,read,write,sha
import quantguard as qg
import supportenergy as old
import calibration as c

NAMES=qg.NAMES
CONDITIONS=('full','fake_0','fake_1')
FIELDS=('X','Q','N1','N3','N3_colour','N3_detail','shift','live_Q')

def sources():
    return {**c.sources(),**qg.sources(),**{f:sha(D/f) for f in (
        'quantenergy.py','supportenergy.py','evidence/energy_support.json','share.py','evidence/quantguard.json')}}

def summarize(data):
    assert data['inputs']==sources() and data['tiles']==96 and data['phase']==0
    result={}
    for tag in CONDITIONS:
        output=result[tag]={}
        for n in NAMES:
            cols=[data['styles'][s][tag][n]for s in c.STYLES]
            r=output[n]={k:float(np.sqrt(np.mean([v[k]**2 for v in cols])))for k in FIELDS}
            for f in FIELDS:assert np.isfinite(r[f])
            if tag=='full':
                assert r['shift']==0.
                r['fits']=r['N1']<=7.46 and r['X']>=14.03 and r['Q']>=1.94
    return result

def run(folder):
    records=read('energy_support')
    pins=json.loads((D.parent/'koruma/pins.json').read_text())
    doc=dict(inputs=sources(),tiles=96,phase=0,styles={})
    for style in c.STYLES:
        original=next(z['support']for z in records['groups']if z['phase']==0 and z['style']==style)
        x,p,q,n1,n3=[t.reshape(32,108,108,3)/255. for t in c.read(folder,style,pins)]
        rgb=x,p,q
        rows=doc['styles'][style]={}
        for tag in CONDITIONS:
            index=0 if tag=='full' else int(tag[-1])
            live=rgb if tag=='full' else old.fake(rgb,index)
            out=qg.observe(*(v.reshape(-1,3) for v in live),index,0. if tag=='full' else .5)
            answers=out.transpose(1,0,2).reshape(4,*x.shape)
            if tag=='full':full=answers
            for name,y,z in zip(NAMES,answers,full,strict=True):
                _,v=old.measured(y,dict(X=x,Q=q,N1=n1,N3=n3),p,z,live)
                rows.setdefault(tag,{})[name]=v
                if name=='mica':
                    for f in v:assert abs(v[f]-original[tag][name][f])<1.e-10,(style,tag,f)
        print(style,flush=True)
    doc['summary']=summarize(doc)
    return doc

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:write('quantenergy',run(Path(sys.argv[1])))
    doc=read('quantenergy')
    assert doc['summary']==summarize(doc)
    for k,a in doc['summary'].items():
        for n,r in a.items():print(k,n,*[round(r[t],5)for t in FIELDS],r.get('fits',''))
