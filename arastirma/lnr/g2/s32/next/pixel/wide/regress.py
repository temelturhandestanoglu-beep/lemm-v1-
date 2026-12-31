"""Full open paired rows with a unique readout and independent frozen trunk."""
import json,torch,numpy as np
from pathlib import Path
from assess import quick
from . import learn
from pnet import r,WORK,HERE,load
from pbank import tag
from integrity import must
from sealed import digest

@torch.no_grad()
def forward(m,x,F,w):
    result=[]
    for f in F:
        g=learn.T3(f[...,:3].permute(0,3,1,2).contiguous()).permute(0,2,3,1)
        u=(learn.descriptor(f,g)@f.new_tensor(w)).clip(0,1)
        v=m.parts(f)['delta']
        d=((m.parts(g)['delta']-v)@v.new_tensor(r.REC))*u
        result.append((f[...,:3]+v)+d[...,None])
    return torch.cat(result).clip(0,1).numpy()

def run(gate):
    params=json.loads(gate.read_bytes())
    must(params['recipe']['body']==tag(learn.P17) and params['task']==digest(params['recipe']),'weights')
    m=load(learn.P17)
    w=params['weights']
    groups={};panels={};files={}
    for domain,mode,key,family,noise,ids,scene,refs,f,g in quick.prepare():
        y=forward(m,scene.x,f,w)
        y0=forward(m,scene.x0,g,w)
        if key not in groups:
            ref=np.concatenate([learn.predict(m,scene.x[i:i+len(t)],w)
                        for i,t in zip(np.cumsum([0]+[len(q) for q in f[:-1]]),f)])
            must(np.array_equal(ref,y),'forward')
        z,z0=quick.m.code(y,mode),quick.m.code(y0,mode)
        rows=groups.setdefault(key,{})
        rows[family]=dict(refs,Y=scene.score(z,z0))
        files[domain]=ids
        if len(rows)==len(ids):
            panel=quick.summarize(rows,domain,noise)
            panel.update(rows={k:dict(Y=v['Y']) for k,v in rows.items()})
            panels[key]=panel
            print(key,panel['summary']['Y']['values']['all']['mean'],panel['flags']['joint'],len(panel['flags']['trails']),flush=True)
    must(len(panels)==4,'panels')
    return dict(regression_only=True,sets=panels,files=files,gate=tag(gate),trunk=tag(learn.P17),
                 source=tag(HERE/'wide/regress.py'),task=params['task'],accepted=False)
if __name__=='__main__':
    quick.base.save(WORK/'wide/p20-open.json.gz',run(WORK/'wide/gate.json'))
