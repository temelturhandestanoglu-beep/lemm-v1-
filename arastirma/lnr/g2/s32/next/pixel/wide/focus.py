"""Revisit the unresolved P17 support transition with P20 and a fixed-gate control."""
import json,torch,numpy as np
from field import probe
from pnet import WORK,HERE,load
from pbank import tag,sha
from . import learn
from train import record
from integrity import must
from sealed import digest
from game.proof import codes,floats
from reach import choose
GATE=HERE/'wide/gate.json'
def evaluate(model,params,i,scale):
    y,x=(np.indices((204,204),dtype='d')-101.5)/scale
    rows={}
    for kind in ('cue','decoy'):
        d=probe._render(probe.recipe('dev',i),x,y,kind)
        t=d['t'][:,94:110,94:110]
        for signal in ('fp32','srgb8'):
            a=d['x'] if signal=='fp32' else floats(codes(d['x']))
            q,local,wide=learn.parts(model,a)
            gate=(q@q.new_tensor(params)).clip(0,1)
            fixed=gate.mean((1,2),keepdims=True)
            panel=dict(input=sha(a.tobytes()),target=sha(t.tobytes()),n=256)
            for n,w in [('p17',0.),('p20',gate),('constant',fixed),('full',1.)]:
                b=(local+(wide*w)[...,None]).clip(0,1).numpy()[:,94:110,94:110]
                if signal=='srgb8':b=floats(codes(b))
                panel[n]=dict(mae=float(abs(b-t).mean()),delta=float(abs((b[1]-b[0])-(t[1]-t[0])).mean()))
            rows[kind+'-'+signal]=panel
    return rows

def advance(one=False):
    torch.set_num_threads(1)
    m=load(learn.P17)
    params=json.loads(GATE.read_bytes())
    must(params['recipe']['body']==tag(learn.P17) and params['recipe']['source']==tag(HERE/'wide/learn.py'),'readout')
    folder=WORK/'focus'
    folder.mkdir(parents=True,exist_ok=True)
    history=[{} for _ in range(8)]
    seen=set()
    for root in [HERE/'focus',folder]:
        for f in root.glob('*.json'):
            job=json.loads(f.read_bytes())
            r=job['recipe']
            must(f.stem==digest(r) and r['study']==tag(HERE/'wide/focus.py') and r['gate']==tag(GATE)
                 and job['checksum']==digest(job['scores']),'record')
            if f.stem in seen:continue
            seen.add(f.stem)
            history[r['index']][r['scale']]=job['risk']
    result=[]
    for _ in range(1 if one else 8):
        open_cases=[i for i,v in enumerate(history) if choose(v)!=None]
        if not open_cases:break
        i=min(open_cases,key=lambda j:(len(history[j]),-max(history[j].values(),default=0),j))
        scale=choose(history[i])
        recipe=dict(aim='separate useful light response from remote occluder error',split='dev',index=i,
             scale=scale,profile=probe.FAMILIES['dev'][i],source=params['recipe'],study=tag(HERE/'wide/focus.py'),
             gate=tag(GATE),device='CPU',precision=['fp32','srgb8'],trainable=[],core=16,margin=94)
        task=digest(recipe)
        must(task not in seen,'duplicate')
        scores=evaluate(m,params['weights'],i,scale)
        risk=max(v['p20']['delta']-v['p17']['delta'] for v in scores.values())
        record(folder/(task+'.json'),dict(recipe=recipe,scores=scores,checksum=digest(scores),risk=risk,
                        accepted=False))
        history[i][scale]=risk
        result.append(dict(task=task,index=i,scale=scale,worst=risk,status='KALDI' if risk>.001 else 'BELİRSİZ'))
    return result
