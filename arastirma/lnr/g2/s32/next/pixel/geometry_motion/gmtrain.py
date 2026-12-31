"""Deterministic CPU training and development-only selection."""
import argparse,contextlib,io,os,random,json
from pathlib import Path
import torch
import numpy as np
import train
import gmnet as g, gmbank

def key(d):return gmbank.digest(json.dumps(d,sort_keys=True,allow_nan=False).encode())

def config(name,flags=3,**kw):
    return dict(dict(name=name,flags=flags,seed=391,steps=400,hidden=12,radius=0,tail=0.,camera=False,
                     scratch=False,lr=.003,body=.00035,trust=0.,stone=.55,metal=.45,exposure=0.,skip=''),**kw)

def prepare(q,c):
    geom=q[...,39:51] if c['camera'] else q[...,27:39]
    u=geom.clone()
    if not c['flags']&1:
        u[...,:4]=0
        u[...,7]=0
    if not c['flags']&2:
        u[...,4:7]=0
        u[...,8]=0
    if c['flags']&7!=7:u[...,9:11]=0
    if c['radius']:u[...,11]=q[...,51+(30,60,90,180).index(c['radius'])]
    return q[...,:27],u

def run(m,s,c,log=False):
    q=torch.cat([s['f'][:,None],s['twin'][:,None],s['hist'][...,:55]],1)
    f,u=prepare(q,c)
    if not log:
        # Same corruption for both twins. Never create validity from missing inputs.
        mask=torch.rand(len(q),1,1)
        u[...,:7]*=torch.where(mask<.04,mask*15+.65,1.)
        u[...,:7]+=torch.randn_like(u[:,:1,:7])*.003*(mask<.1)*(u[...,:7]!=0)
        u[...,:4]*=mask>.025
        u[...,7:8]*=mask>.025
        u[...,4:7]*=(mask<.025)|(mask>.05)
        u[...,8:9]*=(mask<.025)|(mask>.05)
        u[...,9:]*=mask>.05
    raw=f[...,:3]+m.delta(f,u)
    rgb=raw.clamp(0,1)
    y,y0=rgb[:,0],rgb[:,1]
    e=y-s['t']
    mae=e.abs().mean(-1)
    err=e-(y0-s['t0'])
    signed=(err*s['u']).sum(-1)
    wt=s['wt']
    total=wt.sum(1)
    diff=rgb[:,2:]-s['hist'][...,55:]
    jump=(e-(diff*wt.unsqueeze(-1)).sum(1)/total.clamp_min(1e-5)[:,None]).abs().mean(-1)
    age=s['age']
    surface=s['mat']
    terms={}
    def add(name,weight,z,mask=None):
        if mask is not None:z=z[mask]
        if not z.numel() or name==c['skip']:return
        terms[name]=(weight,z.mean(),z)
    add('radiance',1,(e.square()+1e-6).sqrt().mean(-1))
    add('clip',.2,(raw[:,0]-y).abs().mean(-1))
    add('twins',1,err.abs().mean(-1),s['stable']>0)
    add('light42',.45,(mae-s['limits'][:,0]).relu(),s['limits'][:,0]<1)
    add('surface52',c['metal'],(mae-s['limits'][:,2]).relu(),(s['limits'][:,2]<1)&(surface==4))
    add('stone32',c['stone'],(mae-s['limits'][:,3]).relu(),(s['limits'][:,3]<1)&(surface==5))
    add('forward50',1.5,(signed-s['limits'][:,4]).relu(),age>0)
    add('reverse52',1.5,(-signed-s['limits'][:,5]).relu(),age>0)
    add('temporal',.4,jump,total>.98)
    add('jump23',.35,jump,(total>.98)&(age==3))
    if c['tail']:
        rev=(-signed).relu()
        add('early',c['tail'],rev,age==2)
        add('bidir',c['tail'],signed.abs(),age>0)
        add('orthogonal',.25*c['tail'],(err-signed[:,None]*s['u']).abs().mean(-1),age>0)
        bad=rev[age==2]
        if len(bad):add('upper',c['tail']*.25,bad.topk(max(1,len(bad)//8)).values)
        means=[rev[(age==2)&(s['family']==a)].mean() for a in torch.unique(s['family'][age==2])]
        if means:add('worst',c['tail']*.25,torch.stack(means).max()[None])
    if c['trust']:add('weak',c['trust'],mae,(s['t']-f[:,0,:3]).abs().mean(-1)<.01)
    if c['exposure']:add('surfaces',c['exposure'],mae,(surface==4)|(surface==5))
    return terms

def gradients(m,terms):
    groups=[list(m.rgb.parameters()),list(m.branch.parameters())]
    def stats(t):
        w,v,z=t
        params=groups[0]+groups[1]
        grads=torch.autograd.grad(v*w,params,retain_graph=True,allow_unused=True)
        def norm(a):return float(sum((x**2).sum() for x in a if x is not None).sqrt())
        i=len(groups[0])
        return dict(mean=v.item(),weight=w,n=z.numel(),active=int((z.detach()!=0).sum()),
                    rgb=norm(grads[:i]),geometry=norm(grads[i:]))
    return {k:stats(t) for k,t in terms.items()}

@torch.no_grad()
def evaluate(m,s,c,meta):
    def output(q):
        f,u=prepare(q,c)
        return (f[...,:3]+m.delta(f,u)).clamp(0,1)
    y,y0=output(s['f']),output(s['twin'])
    err=(y-s['t']).abs().mean(-1)
    signed=((y-y0-(s['t']-s['t0']))*s['u']).sum(-1)
    age=s['age']
    vals={}
    rows=[]
    for i,r in enumerate(meta['families']):
        choose=s['family']==i
        def mean(a,mask):
            b=a[choose&mask]
            return dict(n=len(b),value=b.mean().item() if len(b) else None)
        row={k:mean(err,b) for k,b in dict(all=choose,edge=s['edge']>0,object=s['independent']>0,
                  moving=s['moving']>0,metal=s['mat']==4,stone=s['mat']==5).items()}
        for k,b in [('1',age==1),('2',age==2),('36',(age>=3)&(age<=6)),('7p',age>=7)]:
            row['forward'+k]=mean(signed.relu(),b)
            row['reverse'+k]=mean((-signed).relu(),b)
        rows.append(dict(name=r['family'],domain=r['domain'],metrics=row))
    for domain in ('ray','light','field'):
        for k in rows[0]['metrics']:
            a=[r['metrics'][k]['value'] for r in rows if r['domain']==domain and r['metrics'][k]['n']]
            if a:vals[domain+'_'+k]=float(np.mean(a))
    return dict(summary=vals,rows=rows)

def fit(c,train_set,dev_set,stop=None,folder=None):
    data,meta=train_set
    folder=folder or g.WORK/'runs'/c['name']
    folder.mkdir(exist_ok=True,parents=True)
    recipe=dict(args=c,train=meta['sha'],dev=dev_set[1]['sha'],parent=g.PARENT_SHA,source=meta['source'],
                trainer=g.sha(__file__),format=g.sha(g.HERE/'gmformat.py'),threads=1,torch=str(torch.__version__))
    task=key(recipe)
    final=folder/'done.json'
    weights=folder/'model.lnr'
    if final.exists():
        row=json.loads(final.read_bytes())
        if row['task']!=task or key(row['recipe'])!=task or g.sha(weights)!=row['model']:raise ValueError('stale completion')
        if row['dev']!=evaluate(g.load(weights),dev_set[0],c,dev_set[1]):raise ValueError('development mismatch')
        return row
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)
    seed=c['seed']
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    gen=torch.Generator().manual_seed(391)
    m=g.Net(c['flags'],c['radius'],c['hidden'],c['scratch'])
    optimizer=torch.optim.Adam([dict(params=m.branch.parameters(),lr=c['lr']),
                                dict(params=m.rgb.parameters(),lr=c['body'])])
    sched=torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,c['steps'])
    state=folder/'state.pt'
    logs=[]
    start=0
    if state.exists():
        o=torch.load(state,weights_only=True,map_location='cpu')
        if o['task']!=task:raise ValueError('restart recipe')
        start=o['step']
        logs=o['logs']
        m.load_state_dict(o['model'])
        optimizer.load_state_dict(o['optimizer'])
        sched.load_state_dict(o['schedule'])
        torch.set_rng_state(o['torch'])
        gen.set_state(o['sampler'])
        random.setstate(o['random'])
        np.random.set_state(('MT19937',np.array(o['np'][0],dtype='uint32'),*o['np'][1:]))
    for i in range(start,stop or c['steps']):
        idx=torch.randint(len(data['f']),(384,),generator=gen)
        batch={k:t[idx] for k,t in data.items()}
        terms=run(m,batch,c)
        optimizer.zero_grad(set_to_none=True)
        loss=sum(w*v for w,v,_ in terms.values())
        if not torch.isfinite(loss):raise ValueError('nonfinite loss')
        if i in (0,1,99,399,c['steps']-1):
            logs.append(dict(step=i+1,value=loss.item(),terms=gradients(m,terms)))
        loss.backward()
        if i<100 and not c['scratch']:
            for p in m.rgb.parameters():p.grad=None
        torch.nn.utils.clip_grad_norm_(m.parameters(),1.)
        optimizer.step()
        sched.step()
        if (i+1)%100==0 or i+1==stop:
            buf=io.BytesIO()
            ns=np.random.get_state()
            torch.save(dict(task=task,step=i+1,logs=logs,model=m.state_dict(),optimizer=optimizer.state_dict(),
                            schedule=sched.state_dict(),sampler=gen.get_state(),torch=torch.get_rng_state(),
                            np=(ns[1].tolist(),*ns[2:]),random=random.getstate()),buf)
            train.write(state,buf.getvalue())
    if stop and stop<c['steps']:return dict(step=stop,task=task)
    train.write(weights,g.encode(m))
    dev=evaluate(g.load(weights),dev_set[0],c,dev_set[1])
    row=dict(task=task,recipe=recipe,model=g.sha(weights),resume=start,log=logs,dev=dev)
    train.record(final,row)
    return row

def summary(row):
    return {k:round(v,7) for k,v in row['dev']['summary'].items() if k in ('ray_all','ray_moving','ray_metal','ray_stone',
            'light_all','light_reverse2','light_forward2','field_all','field_edge')}

def initial():
    return [config('D05'),config('D01',0),config('D02',1),config('D03',2),config('D04',3,camera=True),
            config('D06',7),config('D07',7,tail=1.),config('D07local',15,tail=1.),
            *[config('D08r'+str(r),15,tail=1.,radius=r) for r in (30,60,90,180)],
            config('D09',15,tail=1.,hidden=8)]

if __name__=='__main__':
    tr,dev=map(gmbank.bank,('train','dev'))
    for c in initial():
        out=fit(c,tr,dev)
        print(c['name'],summary(out),flush=True)
