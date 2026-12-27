"""Verify sensitivity after the range limiter and FP16 -> RGB8 with fixed P shifts."""
from pathlib import Path
import runpy
import sys
import json
import numpy as np
import sensitivity as s
from summary import D,sha,read,write

boost=runpy.run_path(str(D.parent/'koruma/quiet/quiet.py'))['boost']
def code(z):
    return np.rint(z.astype(np.float16).astype(float)*255.)

def hue(z):
    return z[...,(0,2)]-z[...,1:2]

def selected(doc):
    plans={f'{mode}/{k}':seq[-1]for mode,record in doc['modes'].items()
           for k,seq in record['fits'].items() if seq[-1]['passed'] and (k!='44' or mode=='opponent')}
    return plans

def inputs():
    return {**s.inputs(),**{f:sha(D/f)for f in ('sensitivity_end.py','evidence/sensitivity.json','../koruma/quiet/quiet.py')}}

def run(folder):
    data=read('sensitivity')
    s.verify(data)
    plans=selected(data)
    weights=np.array([r['weights']for r in plans.values()]).T
    labels='pre prelight post postlight rounded new pre_new raw_gt1 post_gt1 prelight_gt1'.split()
    recorded={}
    for style in s.calibration.STYLES:
        totals={k:np.zeros(len(plans))for k in labels}
        squares=np.zeros((len(plans),4))
        num=stable=interior=0
        source=s.calibration.read(folder,style,json.loads((D.parent/'koruma/pins.json').read_text()))
        pos=np.indices((108,108))
        inside=((pos>=1)&(pos<107)).all(0).ravel()
        for tile in range(32):
            x,p,q,n1,n3=(v.reshape(32,-1,3)[tile]/255. for v in source)
            def predict(p):
                values=(s.design(x,p,q)@weights).transpose(0,2,1)
                base=q[:,None,:]
                result=base+s.limit(base,values)
                ctrl=q+boost(*(z.reshape(108,108,3)for z in(x,p,q))).reshape(-1,3)
                return base+values,result,code(ctrl)
            y0,z0,v0=predict(p)
            for i,ref in enumerate((n1,x,q,n3)):
                squares[:,i]+=((z0-ref[:,None,:])**2).sum((0,2))
            for channel in range(3):
                for step in (-1.,1.):
                    u=p.copy()
                    u[:,channel]+=step/255.
                    ok=(u[:,channel]>=0.)&(u[:,channel]<=1.)
                    y,z,v=predict(np.clip(u,0.,1.))
                    clean=ok&inside&(np.max(abs(hue(v)-hue(v0)),axis=-1)==0.)
                    num+=int(ok.sum())
                    interior+=int((inside&ok).sum())
                    stable+=int(clean.sum())
                    for tag,diff in [('pre',(y-y0)*255.),('post',(z-z0)*255.)]:
                        totals[tag]+=(hue(diff[ok])**2).sum((0,2))*.5
                        totals[tag+'light']+=(diff[ok].mean(-1)**2).sum(0)
                    raw=abs(hue(y[clean]-y0[clean])*255.).max(-1)
                    limited=abs(hue(z[clean]-z0[clean])*255.).max(-1)
                    change=abs(hue(code(z[clean])-code(z0[clean]))).max(-1)
                    totals['new']+=(change>1.).sum(0)
                    totals['rounded']+=(change**2).sum(0)
                    totals['raw_gt1']+=(raw>1.+1.e-10).sum(0)
                    totals['post_gt1']+=(limited>1.+1.e-10).sum(0)
                    totals['prelight_gt1']+=(abs((y[clean]-y0[clean]).mean(-1)*255.)>1.+1.e-10).sum(0)
                    # Count quantisation-only steps without storage value clipping.
                    totals['pre_new']+=(abs(hue(code(y[clean])-code(y0[clean]))).max(-1)>1.).sum(0)
        recorded[style]=dict(n=num,interior=interior,stable=stable,squares=squares.tolist(),
                             totals={k:v.tolist()for k,v in totals.items()})
        print(style,num,stable,totals['new'].astype(int).tolist(),flush=True)
    return dict(inputs=inputs(),phase=0,tiles=96,names=list(plans),runs=recorded)

def summarize(doc):
    ref=read('sensitivity')
    plans=selected(ref)
    assert doc['inputs']==inputs() and doc['names']==list(plans)
    assert doc['tiles']==96 and doc['phase']==0 and tuple(doc['runs'])==s.calibration.STYLES
    records=doc['runs'].values()
    n=sum(r['n']for r in records)
    assert n==ref['changes']
    final=np.sqrt(sum(np.array(r['squares'])for r in records)/(3*ref['pixels']))*255.
    out={}
    counts=('new','raw_gt1','post_gt1','prelight_gt1','pre_new')
    total=sum(r['stable']for r in records)
    for i,(name,row) in enumerate(plans.items()):
        np.testing.assert_allclose(final[i],row['final'],rtol=0.,atol=1.e-9)
        fields=out[name]={}
        for k in next(iter(records))['totals']:
            val=sum(r['totals'][k][i]for r in records)
            if k in counts:
                assert 0<=val<=total and val==int(val)
                fields[k]=int(val)
            else:fields[k]=float(np.sqrt(val/(total if k=='rounded' else n)))
        np.testing.assert_allclose([fields['pre'],fields['prelight']],row['sensitivity'],rtol=0.,atol=1.e-7)
    return dict(comparisons=n,interior=sum(r['interior']for r in records),stable=total,methods=out)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)>1:
        a=run(Path(sys.argv[1]))
        a['summary']=summarize(a)
        write('sensitivity_end',a)
    doc=read('sensitivity_end')
    summary=summarize(doc)
    assert summary==doc['summary']
    for name,r in summary['methods'].items():
        print(name,*[round(r[k],6)for k in ('pre','post','postlight','new','pre_new','post_gt1','prelight_gt1')])
