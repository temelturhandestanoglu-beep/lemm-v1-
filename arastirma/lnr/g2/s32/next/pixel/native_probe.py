"""Adaptive open search at native sampling density. Local windows, never an exam."""
import torch,json,os
import numpy as np
from pathlib import Path
from field import stage,probe
from pnet import features,r,load,WORK,HERE
from pbank import tag,sha
from game.proof import codes,floats
from train import record
from challenge import weights
from sealed import digest
from integrity import must

NAMES=('p07m','p17','p18','p19-02','p19-11')
def window(i,k,width,anchor):
    spec=probe.recipe('dev',i)
    height=width*9//16
    j=int(np.clip(round(anchor[1]*height),54,height-54))
    l=int(np.clip(round(anchor[0]*width),54,width-54))
    x,y=stage._view(spec,k,width,height,j-54,j+54,stage.H/height)
    d=stage._shade(spec,k,x[:,l-54:l+54],y[:,l-54:l+54],stage.SWITCHES)
    return d,[l,j]
def choose(i,k):
    d=stage.frame('dev',i,k)
    # Development target may rank diagnostic crops. No fitting or inference access.
    e=abs(d['t']-d['x']).mean(-1)
    e[:23]=e[-23:]=0;e[:,:24]=0;e[:,-24:]=0
    y,x=np.unravel_index(e.argmax(),e.shape)
    return [(int(x)+.5)/e.shape[1],(int(y)+.5)/e.shape[0]]
@torch.no_grad()
def measure(i,k,models):
    rows=[]
    anchor=choose(i,k)
    core=np.s_[30:-30,30:-30]
    for w in (320,1920,2560):
        d,pos=window(i,k,w,anchor)
        t=d['t'][core]
        stable=~d['changed'][core]
        for signal in ('fp32','srgb8'):
            x=np.stack([d['x'],d['x0']])
            if signal=='srgb8':x=floats(codes(x))
            q=features(r.tensor(x)).permute(0,2,3,1)
            z=dict(X=x)
            for name,m in models.items():
                y=(x+m.parts(q)['delta'].numpy()).clip(0,1)
                z[name]=floats(codes(y)) if signal=='srgb8' else y
            row={}
            for key,v in z.items():
                y,y0=v[0][core],v[1][core]
                e=abs(y-t)
                row[key]=dict(mae=float(e.mean()),p95=float(np.quantile(e,.95)),
                     tie=float(abs(y-y0)[stable].mean()) if stable.sum()>=64 else None,
                     changed=int(np.any(codes(y)!=codes(x[0][core]),-1).sum()))
            rows.append(dict(width=w,center=pos,signal=signal,input=sha(x.tobytes()),
                        target=sha(t.tobytes()),n=int(stable.sum()),results=row))
    return rows

def advance(one=False):
    torch.set_num_threads(1)
    models={k:load(weights(k)) for k in NAMES}
    files={k:tag(weights(k)) for k in NAMES}
    source={k:tag(HERE/k) for k in ('native_probe.py','pnet.py')}
    source['stage']=tag(HERE.parent/'field/stage.py')
    root=WORK/'native'
    root.mkdir(exist_ok=True)
    actions=[]
    # First pass spans all independent open profiles. Prioritize failed profiles
    # by their worst resolution, then move to a distinct motion phase.
    risks={i:0 for i in range(8)}
    for k in (0,10,12,17):
        for i in sorted(risks,key=lambda i:(-risks[i],i)):
            recipe=dict(source=source,weights=files,split='dev',profile=probe.FAMILIES['dev'][i],tick=k,
                device='cpu',precision=['fp32','srgb8'],core=48,margin=30,initial='frozen',trainable=[],
                aim='locate worst native signal regression and stationary change')
            task=digest(recipe)
            p=root/(task+'.json')
            archive=HERE/'native'/p.name
            if archive.exists():p=archive
            if p.exists():
                item=json.loads(p.read_bytes())
                must(item['recipe']==recipe and item['task']==task and digest(item['rows'])==item['checksum'],'probe')
            else:
                rows=measure(i,k,models)
                item=dict(task=task,recipe=recipe,rows=rows,checksum=digest(rows),exam=False)
                record(p,item)
                actions.append(dict(profile=recipe['profile'],tick=k,task=task))
            risks[i]=max(r['results'][n]['mae']-r['results']['X']['mae'] for n in models for r in item['rows'])
            if actions and actions[-1]['task']==task:
                actions[-1].update(worst=risks[i],status='KALDI' if risks[i]>.001 else 'BELİRSİZ')
                if one:return actions
    return actions
