"""Fixed grayscale regression, including values before clamping. No model selection here."""
from pathlib import Path
import numpy as np
from game.proof import codes
from identity import sha
import subprocess as sp
def probe(model,exe):
    w=h=48
    a=np.zeros((h,w,3),'f')+.1
    a[:,24:]=.8
    raw=sp.check_output([exe,model,'48','48','layers'],input=a.tobytes())
    data=np.frombuffer(raw,'<f')
    y=data[-3*w*h:].reshape(a.shape)
    d=data[-6*w*h:-3*w*h].reshape(a.shape)
    z=d+a
    if not np.isfinite(data).all() or not np.array_equal(z.clip(0,1),y):raise ValueError('pre-clamp mismatch')
    neutral=np.max(abs(z-a))
    return dict(model=sha(model),pre_max=float(z.max()),pre_min=float(z.min()),white=int((y==1).all(-1).sum()),
          black=int((y==0).all(-1).sum()),max_error=float(neutral),spread=float(np.ptp(z,axis=-1).max()),
          samples={str(i):dict(delta=d[24,i].tolist(),pre=z[24,i].tolist(),rgb=y[24,i].tolist(),
              code=codes(y)[24,i].tolist()) for i in (16,22,23,24,25,32)},passed=bool(neutral<=.001 and np.ptp(z,axis=-1).max()<=.001))

def run(data,out,steps=400):
    import fit2,spatial,torch
    from identity import ROOT,atomic,digest
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    ident=digest(b''.join((data/k/'manifest.json').read_bytes() for k in ('train','dev')))
    if ident!=__import__('identity').read(ROOT/'evidence/training.json')['s32-391']['data_id']:raise ValueError('ray2')
    train,dev=[fit2.dataset(data,s) for s in ['train','dev']]
    out.mkdir(exist_ok=False)
    exe=ROOT/'.work/build/g2cpu'
    base=ROOT/'models/s32.g2'
    report={'s32':probe(base,exe)}
    # Identical supervised image sequence and initialization, separate Adam state.
    for name,weight in [('continued',0.),('n32',1.)]:
        torch.manual_seed(391)
        rng=np.random.default_rng(391)
        model=spatial.decode(base.read_bytes()).train()
        opt=torch.optim.Adam(model.parameters(),lr=.0004)
        log=[]
        numbers=[]
        for step in range(1,steps+1):
            x,t,mask,age=fit2.sample(train,rng,False)
            numbers.append(digest(x.numpy().tobytes()))
            a=torch.full((4,3,24,24),.1)
            a[0,:,:,12:]=.8
            a[1,:,:12,:]=.8
            a[2]=torch.linspace(.01,.99,24)
            a[3]=float((step%100+.5)/100)
            opt.zero_grad()
            loss,_=fit2.objective(model(x),t,mask,age,'')
            z=model(a)-a
            reg=z.abs().mean()+.5*(z-z.mean(1,keepdim=True)).abs().mean()
            total=loss+weight*reg
            total.backward()
            norm=torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
            opt.step()
            if step==1 or step%40==0:
                log.append(dict(step=step,objective=total.item(),neutral=reg.item(),gradient=float(norm),
                                dev=fit2.validation(model,dev)))
        path=out/(name+'.g2')
        spatial.export(model,path)
        report[name]=dict(probe(path,exe),curve=log,data=ident,order=digest(''.join(numbers).encode()),seed=391,
                          lr=.0004,optimizer='Adam (new)',steps=steps)
    if report['continued']['order']!=report['n32']['order']:raise ValueError('sample order')
    atomic(out/'report.json',report)
    return report
if __name__=='__main__':
    import game_deps as g,sys
    results=run(*[g.private(p) for p in sys.argv[1:]])
    for k,v in results.items():print(k,v['max_error'],v['white'],v['spread'],v.get('curve',[{}])[-1])
