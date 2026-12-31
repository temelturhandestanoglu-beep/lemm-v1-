"""Foreground sensitivity refit by an exact, regularized additive RGB solve on train.

No chain of students at inference. Both output biases and three rows of each
head absorb the same delta, preserving the learned spatial gate and free path.
"""
import json,torch,numpy as np
import gallery,pnet,train,ptrain,challenge
from ptrain import WORK,HERE,key,sha,tag
from game.proof import codes,floats
from pnet import r,features,load
from integrity import must

@torch.no_grad()
def design(m,x):
    f=features(r.tensor(x)).permute(0,2,3,1)
    hidden=m.b(m.a(f[...,:24]).relu()).relu()
    a=torch.cat([hidden,torch.ones_like(hidden[...,:1])],-1)*f[...,24:25]
    return a.double(),(m.parts(f)['delta']+f[...,:3]).double()

@torch.no_grad()
def bank():
    # Paired open training surfaces in two sensor spaces. No target from dev.
    p=challenge.weights('p07m');m=load(p)
    rows={}
    keys={}
    def add(k,A,t):
        a=A.reshape(-1,25);b=t.reshape(-1,3)
        if len(a)==0:return
        z=torch.cat([a,b],-1)
        if k not in rows:rows[k]=torch.zeros(28,28,dtype=torch.float64)
        rows[k].add_(z.T@z)
        keys[k]=keys.get(k,0)+len(z)
    for i in range(8):
        for t in (0,5):
            d=gallery.panel('train',i,k=t,h=72,w=108)
            z=np.stack([d['x'],d['x0']])
            for x in (z,floats(codes(z))):
                a,out=design(m,x)
                y=torch.from_numpy(d['t']).double()
                stable=d['stable']
                add('stable',(a[0]-a[1])[stable],(out[1]-out[0])[stable])
                add('foreground',a[0][~stable],(y-out[0])[~stable])
                for j,k in enumerate(gallery.LABELS):
                    u=stable&(d['mat']==j)
                    add(k,a[0][u],(y-out[0])[u])
    return {k:z/keys[k] for k,z in rows.items()}

def select(previous):
    # Each round introduces a physical constraint selected by the largest
    # remaining regression against X, then the largest neutral error.
    used=set(previous.get('active',[]))
    if 'stable' not in used:return 'stable'
    scores=previous['errors']
    fresh=sorted(set(scores)-used)
    return max(fresh,key=lambda k:scores[k]) if fresh else None

@torch.no_grad()
def evaluate(m):
    scores={}
    for i in range(8):
        d=gallery.panel('dev',i,k=5,h=72,w=108)
        x=np.stack([d['x'],d['x0']])
        a,o=design(m,x)
        stable=d['stable']
        e=(o[0].clamp(0,1)-torch.from_numpy(d['t'])).abs().mean(-1).numpy()
        orig=abs(d['x']-d['t']).mean(-1)
        error=e-orig
        def add(k,v):scores.setdefault(k,[]).append(float(v))
        add('stable',(o[0]-o[1]).abs()[stable].mean())
        add('foreground',error[~stable].mean())
        for j,k in enumerate(gallery.LABELS):add(k,error[stable&(d['mat']==j)].mean())
    return {k:float(np.mean(v)) for k,v in scores.items()}

def solve(rows,active):
    gram=sum(rows[k] for k in active)/len(active)
    ridge=.012*torch.eye(25,dtype=torch.float64)
    lhs=gram[:25,:25]+ridge
    rhs=gram[:25,25:]
    w=torch.linalg.solve(lhs,rhs)
    residual=float((lhs@w-rhs).abs().max())
    must(residual<1.e-10,'normal equations')
    return w,residual

def apply(m,w):
    l=w@w.new_tensor(r.REC)
    channels=torch.stack([l,w[:,0]-l,w[:,2]-l])
    with torch.no_grad():
        for start in (0,3):
            m.out.weight[start:start+3].add_(channels[:,:-1].float())
            m.out.bias[start:start+3].add_(channels[:,-1].float())
    return m

def advance(one=False,budget=2):
    ptrain.setup(391)
    prev={'active':[]}
    events=[];matrices=None
    while len(events)<budget:
        chosen=select(prev)
        if chosen is None:break
        active=prev['active']+[chosen]
        name='p19-'+str(len(active)).zfill(2)
        root=WORK/'runs'/name
        exported=HERE/'evidence'/(name+'-decision.json')
        proof=exported if exported.exists() else root/'decision.json'
        path=challenge.weights('p07m')
        source={'receiver.py':tag(HERE/'receiver.py'),'gallery.py':tag(HERE/'gallery.py'),'pnet.py':tag(HERE/'pnet.py')}
        if proof.exists():
            prev=json.loads(proof.read_bytes())
            trainfile=proof.with_name(name+'.json') if exported.exists() else root/'training.json'
            doc=json.loads(trainfile.read_bytes())
            must(prev['active']==active and prev['sha256']==tag(challenge.weights(name))==doc['sha256']
                 and doc['task']==prev['task']==key(doc['recipe']) and doc['recipe']['source']==source
                 and doc['recipe']['parent']==tag(path),'receiver identity')
            continue
        if matrices is None:matrices=bank()
        samples={k:sha(matrices[k].numpy().tobytes()) for k in active}
        recipe=dict(source=source,parent=tag(path),device='cpu-fp64 solve, fp32 inference',torch=str(torch.__version__),
              args=dict(active=active,seed=391,steps=1,version=20,width=24,ridge=.012),
              optimizer='single normal-equation solve',trainable=['out[0:6]'],measure='gallery.dev paired RGB',
              format='LNG3',data=key(samples),split='train')
        w,residual=solve(matrices,active)
        m=apply(load(path),w)
        raw=pnet.encode(m)
        y=evaluate(pnet.decode(raw))
        before=prev.get('errors') or evaluate(load(path))
        root.mkdir(exist_ok=True,parents=True)
        record=dict(model=name,sha256=sha(raw),task=key(recipe),active=active,errors=y,before=before,
                 status='KALDI' if max(y.values())>.001 else 'BELİRSİZ',accepted=False)
        train.write(root/'model.lnr',raw)
        train.record(root/'training.json',dict(name=name,task=key(recipe),recipe=recipe,sha256=sha(raw),
                     steps=1,log=[dict(step=1,max_residual=residual)],accepted=False))
        train.record(root/'decision.json',record)
        prev=record
        events.append(record)
        if one:break
    return events
