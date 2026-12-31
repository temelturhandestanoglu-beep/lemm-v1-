"""Matched initialization, order and budget on the original ray2 training domain."""
import json,sys
import numpy as np
import torch
import spatial,fit2,learn32,start
import radiance as r

def trial(key,train,dev,out,seed=391):
    rng=np.random.default_rng(seed)
    torch.manual_seed(seed)
    s=spatial.decode((r.ROOT/'models/s32.g2').read_bytes())
    m=s if key=='rgb' else r.Dual('guard' if key=='random' else key).init(
        spatial.Net(32) if key=='random' else s)
    init=[x.detach().clone() for x in m.parameters()]
    g=spatial.tensor(start.grey()[0])
    delta=float((s(g)-m(g)).abs().max().detach())
    if key=='split':assert delta<1e-6
    opt=torch.optim.Adam(m.parameters(),lr=.0003)
    log=[]
    for i in range(401):
        if i in [0,50,200,400]:
            log.append([i,*[float(np.mean(fit2.validation(m,z))) for z in dev],start.diagnose(m)])
        if i==400:break
        x,t,mask,age=fit2.sample(train,rng,False)
        opt.zero_grad()
        y=m(x)
        loss,info=fit2.objective(y,t,mask,age,'')
        # Identical targets, neutral plateau identity and preclip loss across arms.
        gray=torch.linspace(.03,.96,24).view(1,1,1,-1).expand(1,3,12,-1)
        if i%2:gray=gray.round()*.68+.12
        loss=loss+.045*(m(gray)-gray).abs().mean()
        loss.backward()
        opt.step()
    data=dict(key=key,seed=seed,equivalence=delta,curve=log,loss=info,
              changed=[int((p!=q).sum()) for p,q in zip(init,m.parameters())])
    if key=='guard':
        raw=r.encode(m)
        data['sha256']=spatial.sha(raw)
        (out/'pilot.lnr').write_bytes(raw)
    torch.save(m.state_dict(),out/(key+'.pt'))
    (out/(key+'.json')).write_text(json.dumps(data,indent=2))
    print(key,log[-1],flush=True)

def run(keys):
    ray=r.ROOT/'.work/scene2/.work'
    light=r.ROOT/'.work/s32-probe/light/data'
    train=fit2.dataset(ray,'train')
    dev=[fit2.dataset(ray,'dev'),learn32.load_data(learn32.paths(light,'dev'))]
    out=r.WORK/'pilot'
    out.mkdir(exist_ok=True)
    for k in keys:trial(k,train,dev,out)

if __name__=='__main__':run(sys.argv[1:] or ['guard','rgb','split','light','color','random'])
