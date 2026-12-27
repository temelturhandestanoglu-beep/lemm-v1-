"""Local input continuity vs spread from an earlier answer intervention. No rerender."""
from pathlib import Path
import argparse,json,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
import stripe
import graph as g
from graph import require as check
S=D.parent/'stages42'

def delta(x):
    u=np.abs(x)
    peak=u.max(axis=-1)
    return dict(n=int(peak.size),changed=int(np.count_nonzero(peak)),over1=int((peak>1).sum()),
                over2=int((peak>2).sum()),max=float(peak.max()),mae=float(np.mean(u,dtype='f8')))

def analyse(source,other,a,b):
    check(source.shape==other.shape==(9,3,320,320,4) and a.shape==b.shape==(8,320,320,3),'shape')
    signals=('P','H','N')
    out=[]
    for t in range(3,8):
        # Uniformly exclude the entire 0..191 left field in every frame.
        fields=((source[t+1,:,:,192:,:3].astype('f4')-other[t+1,:,:,192:,:3].astype('f4'))*255)
        image=a[t,:,192:].astype('i4')-b[t,:,192:].astype('i4')
        item={k:delta(f) for k,f in zip(signals,fields,strict=True)}
        identical=(fields[:2]==0).all(axis=(0,3))
        changed=(fields[2]!=0).any(axis=-1)
        item.update(t=t,slot=t%2,Y=delta(image),same_local_inputs=int(identical.sum()),
                    N_changes_same_local_inputs=int((identical&changed).sum()))
        out.append(item)
    return out

def run(lab,model):
    file=S/(model+'-3-v3.json')
    score=g.load(file)
    audit=g.load(D/'audit42.json')['models'][model]
    check(g.w.sha(file)==audit['upstream_sha256'],'upstream binding')
    observed=[]
    for tag,trial in zip('ab',score['trials'],strict=True):
        f=lab/('batch/trace42_'+model+'3'+tag)
        check(g.load(f/'record.json')==trial,'changed evidence')
        traces=[];images=[]
        for name in ('answer','event'):
            capture=f/(name+'.rgba.fp16')
            rgba=f/(name+'.rgba')
            row=trial['rows'][name]
            check(capture.stat().st_size==9*3*320*320*8 and g.w.sha(capture)==row['trace']
                  and g.w.sha(rgba)==row['rgba_sha256'],'capture mismatch')
            traces.append(np.memmap(capture,'<f2','r',shape=(9,3,320,320,4)))
            images.append(stripe.read_rgba(rgba)[0])
        observed.append(analyse(*traces,*images))
    check(observed[0]==observed[1],'different repeated measures')
    return dict(upstream=g.w.sha(file),rows=observed[0])

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('lab',type=Path)
    a=p.parse_args()
    records={m:run(a.lab,m) for m in ('small','silver')}
    g.w.save(D/'far.json',dict(script=g.w.sha(Path(__file__)),audit=g.w.sha(D/'audit42.json'),
                             x=[192,319],y=[0,319],models=records))
    for key,result in records.items():
        for r in result['rows']:
            print(key,r['t'],[r[i]['changed'] for i in ('P','H','N','Y')],r['N_changes_same_local_inputs'],
                  r['Y']['over1'],r['Y']['max'],round(r['Y']['mae'],4))
